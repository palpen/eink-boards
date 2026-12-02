#!/usr/bin/env python3
"""Install/update this checkout's launchd publisher as the logged-in Mac user."""

import argparse
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'local.eink-boards.publisher'
LEGACY_LABEL = 'local.toronto-postcard.publisher'
BUTTON_LABEL = 'local.toronto-postcard.buttons'
sys.path.insert(0, str(ROOT))

from toronto_postcard.configuration import (BOARDS, DEFAULT_BOARD, LITERARY_CLOCK,
                                            literary_clock_slots, load_config, publisher_interval)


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


def publisher_jobs(config, settings, python, home, logs):
    clock_slots = literary_clock_slots(settings)
    split = bool(settings.get('publisher_intervals_seconds')) or clock_slots is not None
    jobs = {}
    for board in BOARDS if split else (None,):
        primary = board in (None, DEFAULT_BOARD)
        label = LABEL if primary else LABEL + '.' + board
        args = [str(python), '-m', 'toronto_postcard.publisher', '--config', str(config)]
        if split:
            args.extend(('--board', board))
        stem = 'publisher' if primary else 'publisher-' + board
        jobs[label] = {'Label': label, 'ProgramArguments': args, 'WorkingDirectory': str(home),
            'StartInterval': publisher_interval(settings, board), 'RunAtLoad': True,
            'ProcessType': 'Background', 'Umask': 0o077,
            'StandardOutPath': str(logs / (stem + '.log')),
            'StandardErrorPath': str(logs / (stem + '-error.log')),
            'EnvironmentVariables': {'PYTHONUNBUFFERED': '1', 'PYTHONPATH': str(ROOT)}}
        if board == LITERARY_CLOCK and clock_slots is not None:
            del jobs[label]['StartInterval']
            jobs[label]['RunAtLoad'] = False
            jobs[label]['StartCalendarInterval'] = [
                {'Hour': minute // 60, 'Minute': minute % 60} for minute in clock_slots]
    return jobs


def describe_schedule(job):
    if 'StartInterval' in job:
        return f"every {job['StartInterval'] / 60:g} minutes"
    times = job['StartCalendarInterval']
    first, second, last = times[0], times[1], times[-1]
    step = (second['Hour'] - first['Hour']) * 60 + second['Minute'] - first['Minute']
    return (f"every {step} minutes from {first['Hour']:02d}:{first['Minute']:02d} "
            f"through {last['Hour']:02d}:{last['Minute']:02d} local time")


def replace_publisher_jobs(folder, config, domain, jobs, state):
    labels = [LABEL] + [LABEL + '.' + board for board in BOARDS if board != DEFAULT_BOARD]
    paths = {label: folder / (label + '.plist') for label in labels}
    saved = {}
    for label, path in paths.items():
        if path.is_file():
            saved[label] = path.read_bytes()
            previous = plistlib.loads(saved[label])
            args = previous.get('ProgramArguments', [])
            if (previous.get('Label') != label or len(args) not in (5, 7)
                    or args[1:4] != ['-m', 'toronto_postcard.publisher', '--config']
                    or Path(args[4]).resolve() != config.resolve()):
                raise SystemExit(f'{path} belongs to a different installation')
    active = set()
    for label in labels:
        result = subprocess.run(['launchctl', 'print', domain + '/' + label], capture_output=True)
        if result.returncode == 0:
            if label not in saved:
                raise SystemExit(f'{label} is loaded but its LaunchAgent file is missing')
            active.add(label)
        elif result.returncode != 113 and b'Could not find service' not in result.stderr:
            result.check_returncode()
    unchanged = {label for label in active & jobs.keys() if plistlib.loads(saved[label]) == jobs[label]}
    if unchanged == jobs.keys() == saved.keys():
        return
    stopped, attempted = set(), set()
    try:
        for label in (label for label in labels if label in active and label not in unchanged):
            subprocess.run(['launchctl', 'bootout', domain + '/' + label], check=True)
            stopped.add(label)
        # No prior layout-specific hash should suppress the first refresh after a switch.
        (state / 'delivered.json').unlink(missing_ok=True)
        for label, job in jobs.items():
            if label in unchanged:
                continue
            write_plist(paths[label], plistlib.dumps(job))
            attempted.add(label)
            subprocess.run(['launchctl', 'bootstrap', domain, str(paths[label])], check=True)
        for label in saved.keys() - jobs.keys():
            paths[label].unlink()
    except (OSError, subprocess.CalledProcessError, KeyboardInterrupt):
        for label in attempted:
            subprocess.run(['launchctl', 'bootout', domain + '/' + label], capture_output=True)
        for label in attempted | (saved.keys() - jobs.keys()):
            if label in saved:
                write_plist(paths[label], saved[label])
            else:
                paths[label].unlink(missing_ok=True)
        for label in (label for label in labels if label in stopped):
            result = subprocess.run(['launchctl', 'bootstrap', domain, str(paths[label])], capture_output=True)
            if result.returncode:
                print(f'Could not restart {label}; rerun the installer after checking launchd.', file=sys.stderr)
        raise


def write_plist(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.eink-', delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(data)
            handle.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Show the planned jobs without touching launchd')
    args = parser.parse_args(argv if argv is not None else [])
    os.umask(0o077)
    config = ROOT / 'config.json'
    if not config.is_file():
        raise SystemExit('Create config.json before installing the publisher')
    settings = load_config(config)
    state = ROOT / settings.get('state_dir', '.state')
    home = Path.home()
    logs = home / 'Library/Logs/eink-boards'
    python = ROOT / '.venv/bin/python'
    jobs = publisher_jobs(config, settings, python, home, logs)
    if args.dry_run:
        for label, job in jobs.items():
            scope = job['ProgramArguments'][-1] if len(job['ProgramArguments']) == 7 else 'all layouts'
            print(f"{label}: {scope} {describe_schedule(job)}")
        return
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not python.is_file():
        raise SystemExit('Create .venv and install this project first')
    path = home / 'Library/LaunchAgents' / (LABEL + '.plist')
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
    if migrating and len(jobs) > 1:
        raise SystemExit('Finish the existing checkout migration on one schedule before enabling per-publisher intervals')
    enabled = {t['name'] for t in settings.get('targets', []) if t.get('enabled', True)}
    if migrating and not enabled:
        raise SystemExit('Enable a Pi target to verify delivery before migration')
    logs.mkdir(parents=True, exist_ok=True, mode=0o700)
    job = jobs[LABEL]
    interval = job['StartInterval']
    domain = 'gui/' + str(os.getuid())
    log = logs / 'publisher.log'
    if migrating:
        log.touch(exist_ok=True)
        offset = log.stat().st_size
    if len(jobs) > 1 or any(path.with_name(label + '.plist').is_file() for label in
                            (LABEL + '.' + board for board in BOARDS if board != DEFAULT_BOARD)):
        replace_publisher_jobs(path.parent, config, domain, jobs, state)
    else:
        subprocess.run(['launchctl', 'bootout', domain + '/' + LABEL], capture_output=True)
        path.write_bytes(plistlib.dumps(job))
        subprocess.run(['launchctl', 'bootstrap', domain, str(path)], check=True)
    for label, spec in jobs.items():
        print(f"Installed {label} ({describe_schedule(spec)} while this user is logged in)", flush=True)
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
    main(sys.argv[1:])
