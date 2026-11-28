#!/usr/bin/env python3
"""Dedicated forced SSH command: poll/ack buttons or cache two validated PNGs."""

import base64
import fcntl
import json
import os
import shutil
import signal
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from receiver.receive import MAX_BYTES, atomic_json, validate
from toronto_postcard.controls import (MAX_MESSAGE, VERSION, decode, fields, read_json,
                                     timestamp, token, validate_info, validate_request)


@contextmanager
def locked(state, name):
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state / (name + '.lock')).open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def read_message(stream):
    def expired(unused_signum, unused_frame):
        raise TimeoutError('Control upload timed out')
    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(15)
    try:
        return decode(stream.read(MAX_MESSAGE + 1), MAX_MESSAGE)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def poll(state, message, now):
    fields(message, ('operation',), ('ack_id',))
    ack = message.get('ack_id')
    if ack is not None:
        token(ack)
    with locked(state, 'button-request'):
        path = state / 'button-request.json'
        request = read_json(path)
        if request:
            try:
                validate_request(request, now)
            except ValueError:
                request = {}
                path.unlink(missing_ok=True)
        if request and request['id'] == ack:
            path.unlink(missing_ok=True)
            request = {}
    atomic_json(state / 'mac-seen.json', {'timestamp': now})
    display = read_json(state / 'button-display.json')
    if display:
        display = {key: display[key] for key in ('view', 'completed_at', 'sha256')}
    bundle = read_json(state / 'button-bundle.json')
    return {'version': VERSION, 'status': 'ok', 'request': request or None,
            'display': display or None, 'bundle_id': bundle.get('id'),
            'listener': read_json(state / 'button-listener.json') or None}


def publish(state, message, now):
    fields(message, ('operation', 'date', 'generated_at', 'info', 'images'))
    day = date.fromisoformat(message['date'])
    generated = timestamp(message['generated_at'])
    info = validate_info(message['info'])
    from zoneinfo import ZoneInfo
    if generated.astimezone(ZoneInfo(info['timezone'])).date() != day:
        raise ValueError('Calendar date mismatch')
    if not -60 <= now - generated.timestamp() <= 86400:
        raise ValueError('Expired image bundle')
    fields(message['images'], ('today', 'tomorrow'))
    images = {}
    for view, encoded in message['images'].items():
        if not isinstance(encoded, str) or len(encoded) > (MAX_BYTES + 2) // 3 * 4:
            raise ValueError('Invalid cached image size')
        payload = base64.b64decode(encoded, validate=True)
        validate(payload)
        images[view] = payload
    bundle_id = uuid.uuid4().hex
    manifest = {'id': bundle_id, 'date': day.isoformat(), 'generated_at': generated.isoformat(), 'info': info}
    with locked(state, 'button-bundle'):
        parent = state / 'button-images'
        parent.mkdir(exist_ok=True, mode=0o700)
        folder = parent / bundle_id
        folder.mkdir(mode=0o700)
        try:
            for view, payload in images.items():
                (folder / (view + '.png')).write_bytes(payload)
            previous = read_json(state / 'button-bundle.json').get('id')
            atomic_json(state / 'button-bundle.json', manifest)
            # Retain one prior bundle for rollback, without accumulating calendar history.
            for path in parent.iterdir():
                if path.is_dir() and path.name not in (bundle_id, previous):
                    token(path.name)
                    shutil.rmtree(path)
        except Exception:
            # A published manifest must never be left pointing at a removed folder.
            if read_json(state / 'button-bundle.json').get('id') != bundle_id:
                shutil.rmtree(folder)
            raise
    atomic_json(state / 'mac-seen.json', {'timestamp': now})
    return {'version': VERSION, 'status': 'cached', 'bundle_id': bundle_id}


def handle(message, state, now=None):
    os.umask(0o077)
    now = time.time() if now is None else now
    operation = message.get('operation')
    # Serialize SSH instances and all shared metadata, independent of shell arguments.
    with locked(state, 'button-control'):
        if operation == 'poll':
            return poll(state, message, now)
        if operation == 'publish':
            return publish(state, message, now)
        raise ValueError('Unsupported control operation')


def main():
    # SSH_ORIGINAL_COMMAND and all client arguments are deliberately ignored.
    try:
        result = handle(read_message(sys.stdin.buffer), ROOT / '.state')
        print(json.dumps(result), flush=True)
        return 0
    except Exception as exc:
        print(json.dumps({'version': VERSION, 'status': 'error', 'error': type(exc).__name__}), flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
