#!/usr/bin/env python3
"""GPIO buttons and cached views; no network client, listener, or Mac credentials."""

import fcntl
import hashlib
import io
import json
import os
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from receiver.control import locked
from receiver.receive import MAX_BYTES, atomic_json, receive
from toronto_postcard.controls import ACTIONS, read_json, timestamp, token
from toronto_postcard.render import render_status

PINS = {5: 'refresh', 6: 'tomorrow', 16: 'today', 24: 'status'}


def record_button(state, action, now=None):
    if action not in ACTIONS:
        raise ValueError('Unknown button')
    now = time.time() if now is None else now
    with locked(state, 'button-request'):
        last = read_json(state / 'button-request.json')
        if last.get('action') == action and 0 <= now - last['created_at'] < 1:
            return last
        request = {'id': uuid.uuid4().hex, 'action': action, 'created_at': now}
        mode = {'view': 'today' if action == 'refresh' else action,
                'request_id': request['id'], 'requested_at': now, 'wait_for_refresh': action == 'refresh'}
        atomic_json(state / 'button-view.json', mode)
        atomic_json(state / 'button-request.json', request)
        return request


def _date(value, zone):
    try:
        return timestamp(value).astimezone(zone) if value else None
    except (ValueError, TypeError):
        return None


def tick(state, now=None, display=receive):
    """Render only when a request, cached bundle, date, or connection state changes."""
    wall = time.time() if now is None else now
    with locked(state, 'button-bundle'):
        bundle = read_json(state / 'button-bundle.json')
        info = bundle.get('info', {})
        zone = ZoneInfo(info.get('timezone', 'America/Toronto'))
        current = datetime.fromtimestamp(wall, zone)
        mode = read_json(state / 'button-view.json', {'view': 'today'})
        view = mode.get('view', 'today')
        if view not in ('today', 'tomorrow', 'status'):
            raise ValueError('Unknown view')
        last_seen = read_json(state / 'mac-seen.json').get('timestamp')
        seen = datetime.fromtimestamp(last_seen, zone) if last_seen is not None else None
        reachable = seen is not None and 0 <= wall - last_seen <= 60
        revision = [view, mode.get('request_id'), bundle.get('id'), current.date().isoformat()]
        if view == 'status':
            revision.append(reachable)
        previous = read_json(state / 'button-display.json')
        hardware = read_json(state / 'last-display.json')
        if previous.get('revision') == revision and previous.get('sha256') == hardware.get('sha256'):
            return {'status': 'unchanged'}
        postcard_path = state / 'button-postcard.json'
        postcard = read_json(postcard_path)
        if not postcard and hardware.get('completed_at'):
            postcard = hardware
            atomic_json(postcard_path, postcard)
        if view == 'status':
            image = render_status(current, info, _date(postcard.get('completed_at'), zone), seen)
            stream = io.BytesIO()
            image.save(stream, format='PNG')
            payload = stream.getvalue()
        else:
            # Never present yesterday's today/tomorrow image as current calendar data.
            if not bundle or bundle.get('date') != current.date().isoformat():
                return {'status': 'waiting-for-cache'}
            if mode.get('wait_for_refresh') and timestamp(bundle['generated_at']).timestamp() < mode['requested_at']:
                return {'status': 'waiting-for-refresh'}
            bundle_id = token(bundle['id'])
            path = state / 'button-images' / bundle_id / (view + '.png')
            with path.open('rb') as source:
                payload = source.read(MAX_BYTES + 1)
    result = display(payload)
    if result['status'] in ('displayed', 'unchanged'):
        digest = hashlib.sha256(payload).hexdigest()
        completed = result.get('completed_at') or hardware.get('completed_at') or current.isoformat()
        record = {'view': view, 'revision': revision, 'sha256': digest, 'completed_at': completed}
        atomic_json(state / 'button-display.json', record)
        if view != 'status' and result['status'] == 'displayed':
            atomic_json(state / 'button-postcard.json', record)
    return result


def main():
    os.umask(0o077)
    state = ROOT / '.state'
    state.mkdir(exist_ok=True, mode=0o700)
    with (state / 'button-daemon.lock').open('a') as instance:
        try:
            fcntl.flock(instance, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('The button listener is already running')
        import RPi.GPIO as GPIO
        GPIO.setmode(GPIO.BCM)

        def pressed(pin):
            try:
                record_button(state, PINS[pin])
            except Exception as exc:
                print('Button request failed: ' + type(exc).__name__, flush=True)

        try:
            for pin in PINS:
                GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            stop = threading.Event()

            def listen():
                # Read the input levels in a separate thread while a full panel
                # refresh blocks. This also avoids legacy sysfs edge permissions.
                previous = {pin: GPIO.input(pin) for pin in PINS}
                last_press = {pin: 0.0 for pin in PINS}
                try:
                    while not stop.wait(0.025):
                        for pin in PINS:
                            value = GPIO.input(pin)
                            instant = time.monotonic()
                            if not value and previous[pin] and instant - last_press[pin] >= 0.25:
                                pressed(pin)
                                last_press[pin] = instant
                            previous[pin] = value
                except Exception as exc:
                    print('GPIO input failed: ' + type(exc).__name__, flush=True)
                    stop.set()

            listener = threading.Thread(target=listen, daemon=True)
            listener.start()
            print('Buttons ready: A refresh, B tomorrow, C today, D status', flush=True)
            last_error = None
            last_status = None
            last_heartbeat = 0
            while not stop.is_set():
                try:
                    result = tick(state)
                    if result['status'] != last_status or time.monotonic() - last_heartbeat >= 30:
                        atomic_json(state / 'button-listener.json', {'status': result['status'], 'checked_at': time.time()})
                        last_status = result['status']
                        last_heartbeat = time.monotonic()
                    last_error = None
                except Exception as exc:
                    error = type(exc).__name__
                    if error != last_error:
                        print('Button display failed: ' + error, flush=True)
                    last_error = error
                time.sleep(1)
            raise RuntimeError('GPIO input stopped')
        finally:
            if 'stop' in locals():
                stop.set()
            if 'listener' in locals():
                listener.join(timeout=1)
            # Clean up only the button inputs; never reset the panel's SPI/I2C pins.
            GPIO.cleanup(list(PINS))


if __name__ == '__main__':
    main()
