"""Publish each enabled device’s selected board; launchd schedules refreshes."""

import argparse
import base64
import fcntl
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

from .configuration import (BOARDS, DEFAULT_BOARD, LITERARY_CLOCK, LITERARY_WEATHER, literary_clock_slots,
                            load_config, publisher_interval)
from .literary_clock import clock_phase, render_good_night, render_literary_clock
from .literary_weather import match_weather, render_literary_weather
from .render import render, render_tomorrow
from .sources import atomic_json, load_calendar, load_weather
from .controls import VERSION, decode, fields, token, timestamp, read_json
from .transport import exchange


IMAGE_DELIVERY_TIMEOUT = 110


def ssh_command(target, root, control=False):
    for field in ('host', 'user'):
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+', target[field]) or target[field].startswith('-'):
            raise ValueError('Unsafe SSH ' + field)
    port = int(target.get('port', 22))
    if not 1 <= port <= 65535:
        raise ValueError('Invalid SSH port')
    # Keep image delivery independent of administrator SSH aliases and sessions.
    return ['ssh', '-F', '/dev/null', '-T', '-p', str(port),
            '-o', 'ClearAllForwardings=yes', '-o', 'ForwardAgent=no', '-o', 'ForwardX11=no',
            '-o', 'PermitLocalCommand=no', '-o', 'ControlPath=none', '-o', 'IdentityAgent=none',
            '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
            '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=30', '-o', 'ConnectionAttempts=2',
            '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=2',
            '-o', 'UserKnownHostsFile=' + str(root / target['known_hosts_file']),
            '-i', str(root / target['control_identity_file' if control else 'identity_file']),
            target['user'] + '@' + target['host'], 'control' if control else 'receive']


def _png(image):
    stream = io.BytesIO()
    image.save(stream, format='PNG')
    return stream.getvalue()


def source_stamp(state, filename, status, now, numeric=False):
    if status not in ('live', 'cached'):
        return None
    value = read_json(state / filename, limit=32 * 1024 * 1024).get('fetched_at')
    if value is None:
        return None
    stamp = datetime.fromtimestamp(value, now.tzinfo) if numeric else timestamp(value)
    return stamp.isoformat()


def _postcard(config, root, state, now, buttons, current_weather):
    payloads = {} if buttons else None
    if buttons:
        events, calendar_status = load_calendar(config, root, state, now, payloads=payloads)
    else:
        events, calendar_status = load_calendar(config, root, state, now)
    weather, weather_status = current_weather()
    image = render(now, events, weather, calendar_status, weather_status, config.get('city', 'Toronto'))
    payload = _png(image)
    bundle_message = None
    if buttons:
        tomorrow_events, tomorrow_status = load_calendar(config, root, state, now,
                                    day=now.date() + timedelta(days=1), payloads=payloads)
        tomorrow_stamp = source_stamp(state, 'calendar-tomorrow.json', tomorrow_status, now)
        tomorrow_image = render_tomorrow(now, tomorrow_events, tomorrow_status,
                                       timestamp(tomorrow_stamp) if tomorrow_stamp else None)
        info = {'timezone': config.get('timezone', 'America/Toronto'), 'calendar': calendar_status,
                'tomorrow_calendar': tomorrow_status, 'weather': weather_status,
                'calendar_fetched_at': source_stamp(state, 'calendar.json', calendar_status, now),
                'tomorrow_fetched_at': tomorrow_stamp,
                'weather_fetched_at': source_stamp(state, 'weather.json', weather_status, now, numeric=True),
                'publish_interval_seconds': publisher_interval(config, DEFAULT_BOARD)}
        bundle_message = json.dumps({'operation': 'publish', 'date': now.date().isoformat(),
            'generated_at': now.isoformat(), 'info': info,
            'images': {'today': base64.b64encode(payload).decode('ascii'),
                       'tomorrow': base64.b64encode(_png(tomorrow_image)).decode('ascii')}}).encode()
    return payload, bundle_message, {
        'calendar': calendar_status, 'weather': weather_status, 'event_count': len(events),
    }


def _save_preview(state, name, payload):
    temporary = state / (name + '.png.tmp')
    temporary.write_bytes(payload)
    temporary.replace(state / (name + '.png'))


def _clock_skip_reason(now, slots, frame_phase):
    phase = clock_phase(now, slots)
    if 'quiet-hours' in (phase, frame_phase):
        return 'quiet-hours'
    minute = now.hour * 60 + now.minute
    if phase != frame_phase or slots[-2] < minute < slots[-1]:
        # A late daytime refresh could put the panel in cooldown for the bedtime slot.
        return 'waiting-for-slot'
    if (slots.stop - minute) * 60 - now.second <= IMAGE_DELIVERY_TIMEOUT:
        return 'window-ending'
    return None


def run(config_path, push=True, target_names=None, *, board_scope=None):
    os.umask(0o077)
    root = config_path.resolve().parent
    config = load_config(config_path)
    state = root / config.get('state_dir', '.state')
    if board_scope is not None and board_scope not in BOARDS:
        raise ValueError('Unknown publisher board')
    if board_scope not in (None, DEFAULT_BOARD):
        state = state / 'publishers' / board_scope
    selected = [t for t in config.get('targets', [])
                if (target_names is None or t['name'] in target_names)
                and (board_scope is None or t.get('board', DEFAULT_BOARD) == board_scope)]
    enabled = [t for t in selected if t.get('enabled', True)]
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state / 'publisher.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another refresh is already running', flush=True)
            return 75
        zone = ZoneInfo(config.get('timezone', 'America/Toronto'))
        now = datetime.now(zone)
        clock_slots = literary_clock_slots(config)
        phase = clock_phase(now, clock_slots)
        buttons = any(t.get('buttons_enabled') for t in enabled)
        if buttons and push:
            attempts = state / 'button-fetch-attempt.json'
            last_attempt = read_json(attempts).get('timestamp', 0)
            if 0 <= now.timestamp() - last_attempt < 180:
                print('Button data refresh is waiting for its cooldown', flush=True)
                return 75
            atomic_json(attempts, {'timestamp': now.timestamp()})
        boards = dict.fromkeys(t.get('board', DEFAULT_BOARD) for t in enabled)
        # Preserve the original default preview even on a fresh no-device setup,
        # but never fetch private feeds for a literary-only run.
        if not push and not boards:
            boards[board_scope or DEFAULT_BOARD] = None
        frames, errors = {}, {}
        status = {'last_run': now.isoformat(), 'calendar': 'not-used', 'weather': 'not-used',
                  'event_count': 0, 'targets': [], 'boards': {}}
        bundle_message = None
        rotation_file = state / 'weather-passage-history.json'
        rotation = None

        @cache
        def current_weather():
            return load_weather(config, state, now)

        for board in boards:
            try:
                detail = {}
                if board == DEFAULT_BOARD:
                    payload, bundle_message, postcard_status = _postcard(
                        config, root, state, now, buttons, current_weather)
                    status.update(postcard_status)
                elif board == LITERARY_WEATHER:
                    weather, weather_status = current_weather()
                    rotation = read_json(rotation_file, limit=256 * 1024)
                    reading = match_weather(weather, now, config.get('latitude', 43.6532), rotation)
                    payload = _png(render_literary_weather(reading, weather, weather_status))
                    status['weather'] = weather_status
                    detail = {'weather': weather_status, 'condition': reading.label}
                    if weather:
                        detail['observed_at'] = reading.time.isoformat()
                    if reading.passage:
                        detail['source'] = reading.passage.source
                elif phase == 'quiet-hours':
                    status['boards'][board] = {'status': 'quiet-hours'}
                    continue
                elif phase == 'good-night':
                    payload = _png(render_good_night(now.date(), clock_slots.start))
                else:
                    payload = _png(render_literary_clock(now))
                digest = hashlib.sha256(payload).hexdigest()
                _save_preview(state, board, payload)
                frames[board] = payload, digest
                status['boards'][board] = {'image_sha256': digest, 'preview': board + '.png', **detail}
                if board == LITERARY_CLOCK:
                    status['boards'][board]['frame'] = phase
            except Exception as exc:
                errors[board] = type(exc).__name__
                status['boards'][board] = {'error': errors[board]}
        primary = frames.get(DEFAULT_BOARD) or next(iter(frames.values()), None)
        if primary:
            _save_preview(state, 'latest', primary[0])
            status['image_sha256'] = primary[1]
        failures = 0
        delivered_file = state / 'delivered.json'
        # A display can change layouts. With isolated publisher state, only the
        # receiver knows which frame is on it; never skip based on an old local hash.
        use_local_cache = (board_scope is None and clock_slots is None
                           and not config.get('publisher_intervals_seconds'))
        delivered = json.loads(delivered_file.read_text()) if use_local_cache and delivered_file.is_file() else {}
        for target in selected:
            name = target['name']
            board = target.get('board', DEFAULT_BOARD)
            delivery_key = '|'.join([name, target['host'], target['user'], str(target.get('port', 22))])
            result = {'name': name, 'board': board}
            payload, digest = frames.get(board, (None, None))
            # A shared run can spend time sending another board before reaching the clock.
            skip_reason = None
            if push and board == LITERARY_CLOCK and clock_slots is not None:
                skip_reason = _clock_skip_reason(datetime.now(zone), clock_slots, phase)
            if not target.get('enabled', True):
                result['status'] = 'disabled'
            elif skip_reason or (board == LITERARY_CLOCK and phase == 'quiet-hours'):
                result['status'] = skip_reason or 'quiet-hours'
            elif board in errors:
                result.update(status='error', error=errors[board])
                failures += 1
            elif not push:
                result['status'] = 'preview-only'
            elif delivered.get(delivery_key) == digest and not target.get('buttons_enabled'):
                result['status'] = 'unchanged'
            else:
                try:
                    if target.get('buttons_enabled'):
                        ack = decode(exchange(ssh_command(target, root, control=True), bundle_message))
                        fields(ack, ('version', 'status', 'bundle_id'))
                        if type(ack['version']) is not int or ack['version'] != VERSION or ack['status'] != 'cached':
                            raise ValueError('Image bundle was not acknowledged')
                        token(ack['bundle_id'])
                        result.update(status='cached', bundle_id=ack['bundle_id'])
                        status['targets'].append(result)
                        continue
                    command = ssh_command(target, root)
                    response = subprocess.run(command, input=payload, capture_output=True,
                                              timeout=IMAGE_DELIVERY_TIMEOUT, check=True)
                    ack = json.loads(response.stdout)
                    if ack.get('status') not in ('displayed', 'unchanged') or ack.get('sha256') != digest:
                        raise ValueError('Receiver did not acknowledge this image')
                    if use_local_cache:
                        delivered[delivery_key] = digest
                        atomic_json(delivered_file, delivered)
                    result['status'] = ack['status']
                    result['refresh_seconds'] = ack.get('refresh_seconds')
                except Exception as exc:
                    # Isolate target failures so an offline Pi cannot block the others.
                    result['status'] = 'error'
                    result['error'] = type(exc).__name__
                    if isinstance(exc, subprocess.CalledProcessError):
                        result['exit_code'] = exc.returncode
                        # SSH sees only the receiver and image, never calendar feed credentials.
                        if exc.stderr:
                            result['ssh_error'] = exc.stderr.decode(errors='replace').strip()[-1000:]
                        try:
                            ack = json.loads(exc.stdout)
                            if ack.get('status') in ('busy', 'cooldown', 'error'):
                                result['receiver_status'] = ack['status']
                            if re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', ack.get('error', '')):
                                result['receiver_error'] = ack['error']
                        except (ValueError, TypeError, AttributeError):
                            pass
                    failures += 1
            status['targets'].append(result)
        if rotation and any(t['board'] == LITERARY_WEATHER and t['status'] in ('displayed', 'unchanged')
                            for t in status['targets']):
            atomic_json(rotation_file, rotation)
        atomic_json(state / 'status.json', status)
        print(json.dumps(status), flush=True)
        return 1 if failures or errors else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--preview-only', action='store_true')
    parser.add_argument('--board', choices=BOARDS, help='Only run the publisher for this layout')
    parser.add_argument('--literary-preview', type=Path, metavar='PNG',
                        help='Write an offline literary-clock PNG without loading config or sending to a Pi')
    parser.add_argument('--at', metavar='ISO_DATETIME',
                        help='Timezone-aware preview time, e.g. 2026-11-30T18:00:00-05:00')
    args = parser.parse_args()
    if args.literary_preview and (args.config or args.preview_only or args.board):
        parser.error('--literary-preview cannot be combined with --config, --preview-only or --board')
    if not args.literary_preview and (not args.config or args.at):
        parser.error('use --config for publishing, or --literary-preview with optional --at')
    try:
        if args.literary_preview:
            now = (datetime.fromisoformat(args.at) if args.at else
                   datetime.now(ZoneInfo('America/Toronto')))
            args.literary_preview.write_bytes(_png(render_literary_clock(now)))
            print(args.literary_preview)
            return 0
        return run(args.config, not args.preview_only, board_scope=args.board)
    except Exception as exc:
        print('Publisher failed: ' + type(exc).__name__, file=sys.stderr, flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
