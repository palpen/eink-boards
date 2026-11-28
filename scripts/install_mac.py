#!/usr/bin/env python3
"""Install/update this checkout's launchd publisher as the logged-in Mac user."""

import json
import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'local.eink-boards.publisher'
LEGACY_LABEL = 'local.toronto-postcard.publisher'
BUTTON_LABEL = 'local.toronto-postcard.buttons'
sys.path.insert(0, str(ROOT))

from toronto_postcard.configuration import load_config


def confirmed_delivery(line, enabled):
    try:
        targets = json.loads(line)['targets']
        confirmed = {t['name'] for t in targets if t['status'] in ('displayed', 'cached')}
        return bool(enabled) and enabled == confirmed
    except (ValueError, KeyError, TypeError):
        return False


def wait_for_delivery(log, offset, enabled, timeout):
    deadline = time.monotonic() + timeout
    print(f'Waiting for a new Pi acknowledgment in {log}', flush=True)
    with log.open('rb') as stream:
        stream.seek(offset)
        while time.monotonic() < deadline:
            start = stream.tell()
            line = stream.readline()
            if line.endswith(b'\n'):
                if confirmed_delivery(line, enabled):
                    print(line.decode().strip(), flush=True)
                    return
                continue
            stream.seek(start)
            time.sleep(1)
    raise SystemExit(f'No confirmed delivery. Inspect {log} and rerun the installer.')


def old_checkout_link():
    link = ROOT.with_name('eink-calendar-weather-board')
    return link if link.is_symlink() and link.resolve() == ROOT else None


def main():
    os.umask(0o077)
    config = ROOT / 'config.json'
    if not config.is_file():
        raise SystemExit('Create config.json before installing the publisher')
    settings = load_config(config)
    interval = settings.get('publish_interval_seconds', 1800)
    state = ROOT / settings.get('state_dir', '.state')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    python = ROOT / '.venv/bin/python'
    if not python.is_file():
        raise SystemExit('Create .venv and install this project first')
    path = Path.home() / 'Library/LaunchAgents' / (LABEL + '.plist')
    path.parent.mkdir(exist_ok=True)
    legacy = path.with_name(LEGACY_LABEL + '.plist')
    has_legacy = legacy.is_file()
    if has_legacy:
        old = plistlib.loads(legacy.read_bytes())
        args = old.get('ProgramArguments', [])
        if (old.get('Label') != LEGACY_LABEL or len(args) != 5
                or args[1:4] != ['-m', 'toronto_postcard.publisher', '--config']
                or Path(args[-1]).resolve() != config):
            raise SystemExit(f'{legacy} belongs to a different installation')
    migrating = has_legacy or old_checkout_link() is not None
    enabled = {t['name'] for t in settings.get('targets', []) if t.get('enabled', True)}
    if migrating and not enabled:
        raise SystemExit('Enable a Pi target to verify delivery before migration')
    logs = Path.home() / 'Library/Logs/eink-boards'
    logs.mkdir(parents=True, exist_ok=True, mode=0o700)
    job = {'Label': LABEL, 'ProgramArguments': [str(python), '-m', 'toronto_postcard.publisher',
            '--config', str(config)], 'WorkingDirectory': str(Path.home()), 'StartInterval': interval,
           'RunAtLoad': True, 'ProcessType': 'Background', 'Umask': 0o077,
           'StandardOutPath': str(logs / 'publisher.log'), 'StandardErrorPath': str(logs / 'publisher-error.log'),
           'EnvironmentVariables': {'PYTHONUNBUFFERED': '1', 'PYTHONPATH': str(ROOT)}}
    domain = 'gui/' + str(os.getuid())
    subprocess.run(['launchctl', 'bootout', domain + '/' + LABEL], capture_output=True)
    path.write_bytes(plistlib.dumps(job))
    log = logs / 'publisher.log'
    if migrating:
        log.touch(exist_ok=True)
        offset = log.stat().st_size
    subprocess.run(['launchctl', 'bootstrap', domain, str(path)], check=True)
    print(f'Installed {LABEL} (every {interval / 60:g} minutes while this user is logged in)', flush=True)
    legacy_service = domain + '/' + LEGACY_LABEL
    if migrating:
        try:
            wait_for_delivery(log, offset, enabled, interval + 300)
        except (SystemExit, KeyboardInterrupt, OSError):
            if has_legacy and subprocess.run(['launchctl', 'print', legacy_service], capture_output=True).returncode == 0:
                subprocess.run(['launchctl', 'bootout', domain + '/' + LABEL], check=True)
                path.unlink()
                print(f'Kept {LEGACY_LABEL} and removed the unverified replacement')
            raise
    button_path = path.with_name(BUTTON_LABEL + '.plist')
    if any(t.get('buttons_enabled') and t.get('enabled', True) for t in settings.get('targets', [])):
        button_job = dict(job)
        button_job.pop('StartInterval')
        button_job.update(Label=BUTTON_LABEL, KeepAlive=True, ThrottleInterval=10,
            ProgramArguments=[str(python), '-m', 'toronto_postcard.button_worker', '--config', str(config)],
            StandardOutPath=str(logs / 'buttons.log'), StandardErrorPath=str(logs / 'buttons-error.log'))
        button_path.write_bytes(plistlib.dumps(button_job))
        subprocess.run(['launchctl', 'bootout', domain + '/' + BUTTON_LABEL], capture_output=True)
        subprocess.run(['launchctl', 'bootstrap', domain, str(button_path)], check=True)
        print('Installed button polling (outbound SSH only; no listening port)')
    elif button_path.is_file():
        subprocess.run(['launchctl', 'bootout', domain + '/' + BUTTON_LABEL], capture_output=True)
        button_path.unlink()

    if has_legacy:
        probe = subprocess.run(['launchctl', 'print', legacy_service], capture_output=True)
        if probe.returncode == 0:
            subprocess.run(['launchctl', 'bootout', legacy_service], check=True)
        elif b'Could not find service' not in probe.stderr:
            probe.check_returncode()
        legacy.unlink()
        print(f'Retired {LEGACY_LABEL}')
    link = old_checkout_link()
    if migrating and link is not None:
        link.unlink()
        print(f'Removed verified checkout symlink {link}')


if __name__ == '__main__':
    main()
