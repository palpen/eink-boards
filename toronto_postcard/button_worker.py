"""Mac-only SSH polling. The Pi never receives a credential for the Mac."""

import argparse
import fcntl
import json
import os
import sys
import time
from pathlib import Path

from .configuration import load_config
from .controls import read_json, validate_reply
from .publisher import run as publish, ssh_command
from .sources import atomic_json
from .transport import exchange

POLL_SECONDS = 5
REFRESH_SECONDS = 180


def step(config_path, now=None):
    now = time.time() if now is None else now
    config = load_config(config_path)
    root = config_path.resolve().parent
    state = root / config.get('state_dir', '.state')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    record_path = state / 'button-worker.json'
    records = read_json(record_path)
    for target in config.get('targets', []):
        if not target.get('enabled', True) or not target.get('buttons_enabled'):
            continue
        # A target moved to another host must not inherit an acknowledgment nonce.
        identity = '|'.join((target['name'], target['host'], target['user'], str(target.get('port', 22))))
        record = records.setdefault(identity, {})
        try:
            command = ssh_command(target, root, control=True)
            query = {'operation': 'poll'}
            if record.get('ack_id'):
                query['ack_id'] = record['ack_id']
            reply = validate_reply(exchange(command, json.dumps(query).encode(), timeout=15), now)
            record.update(last_seen=now, status='reachable', display=reply.get('display'))
            record.pop('error', None)
            request = reply['request']
            if request and request['id'] != record.get('ack_id'):
                if request['action'] != 'refresh':
                    record['ack_id'] = request['id']
                elif not 0 <= now - record.get('last_refresh_attempt', 0) < REFRESH_SECONDS:
                    # Persist before fetching. Restarting the worker cannot bypass the limit.
                    record['last_refresh_attempt'] = now
                    atomic_json(record_path, records)
                    result = publish(config_path, target_names={target['name']})
                    if result == 0:
                        record['ack_id'] = request['id']
            atomic_json(record_path, records)
        except Exception as exc:
            error = type(exc).__name__
            if record.get('error') != error:
                print(target['name'] + ' control: ' + error, flush=True)
            record.update(status='unavailable', error=error)
            atomic_json(record_path, records)
    return records


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    root = args.config.resolve().parent
    config = load_config(args.config)
    state = root / config.get('state_dir', '.state')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state / 'button-worker.lock').open('a') as instance:
        try:
            fcntl.flock(instance, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('The button worker is already running')
        while True:
            step(args.config)
            if args.once:
                return
            time.sleep(POLL_SECONDS)


if __name__ == '__main__':
    main()
