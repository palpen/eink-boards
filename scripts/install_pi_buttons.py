#!/usr/bin/env python3
"""Install locally on the Pi using administrator access, preserving image-only SSH."""

import argparse
import os
import pwd
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'postcard-buttons.service'


def public_key(path):
    parts = path.read_text().strip().split()
    if len(parts) < 2 or parts[0] != 'ssh-ed25519' or not re.fullmatch(r'[A-Za-z0-9+/]{60,100}={0,2}', parts[1]):
        raise ValueError('Use the dedicated Ed25519 control PUBLIC key')
    return ' '.join(parts[:2])


def authorized_keys(existing, key, command):
    managed = 'postcard-button-control'
    result = []
    for line in existing.splitlines():
        if line.endswith(' ' + managed):
            continue
        if key in line:
            raise ValueError('Control key already has a different role; generate a dedicated key')
        result.append(line)
    result.append('restrict,command="' + command + '" ' + key + ' ' + managed)
    return '\n'.join(result) + '\n'


def unit(root, user, home):
    # Network access is unnecessary for GPIO, cached images, and status rendering.
    writable = [str(root / '.state')]
    if (home / 'eink-frame').is_dir():
        writable.append(str(home / 'eink-frame'))
    return '\n'.join([
        '[Unit]', 'Description=Postcard e-ink buttons and cached views',
        'After=local-fs.target', '', '[Service]', 'Type=simple', 'User=' + user,
        'WorkingDirectory=' + str(root), 'ExecStart=/usr/bin/python3 ' + str(root / 'receiver/buttons.py'),
        'Environment=PYTHONUNBUFFERED=1', 'UMask=0077', 'Restart=on-failure', 'RestartSec=5',
        'NoNewPrivileges=true', 'PrivateTmp=true', 'ProtectSystem=strict', 'ProtectHome=read-only',
        'ReadWritePaths=' + ' '.join(writable), 'RestrictAddressFamilies=AF_UNIX',
        'ProtectKernelTunables=true', 'ProtectControlGroups=true', 'RestrictSUIDSGID=true',
        '', '[Install]', 'WantedBy=multi-user.target', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--user', required=True, help='Existing non-root Pi account that owns the app')
    parser.add_argument('--public-key-file', required=True, type=Path)
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit('Run locally through sudo or an administrator terminal; the display-only SSH key cannot install this')
    account = pwd.getpwnam(args.user)
    if account.pw_uid == 0 or not re.fullmatch(r'[a-z_][a-z0-9_-]*', args.user):
        raise ValueError('Use an existing non-root Pi account')
    # Plain safe paths also keep systemd and the fixed SSH command unambiguous.
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+', str(ROOT)):
        raise ValueError('Install the app at an absolute path without spaces or shell characters')
    if ROOT.stat().st_uid != account.pw_uid:
        raise ValueError('The app checkout must belong to the selected Pi account')
    home = Path(account.pw_dir)
    key = public_key(args.public_key_file)
    state = ROOT / '.state'
    state.mkdir(exist_ok=True, mode=0o700)
    os.chown(state, account.pw_uid, account.pw_gid)
    backup = state / 'button-install-backup'
    backup.mkdir(exist_ok=True, mode=0o700)
    os.chown(backup, account.pw_uid, account.pw_gid)
    ssh = home / '.ssh'
    ssh.mkdir(exist_ok=True, mode=0o700)
    os.chown(ssh, account.pw_uid, account.pw_gid)
    path = ssh / 'authorized_keys'
    existing = path.read_text() if path.exists() else ''
    content = authorized_keys(existing, key, '/usr/bin/python3 ' + str(ROOT / 'receiver/control.py'))
    # Check the existing driver, Pillow, fonts and GPIO access as the service user.
    code = ("import sys;sys.path.insert(0,sys.argv[1]);import RPi.GPIO as g;"
            "from receiver.receive import validate;from toronto_postcard.render import font;font('sans',16);"
            "g.setmode(g.BCM);pins=[5,6,16,24];"
            "[(g.setup(p,g.IN,pull_up_down=g.PUD_UP),g.input(p)) for p in pins];g.cleanup(pins)")
    subprocess.run(['runuser', '-u', args.user, '--', '/usr/bin/python3', '-c', code, str(ROOT)], check=True)
    if not (backup / 'authorized_keys.before-buttons').exists():
        (backup / 'authorized_keys.before-buttons').write_text(existing)
        os.chmod(backup / 'authorized_keys.before-buttons', 0o600)
        os.chown(backup / 'authorized_keys.before-buttons', account.pw_uid, account.pw_gid)
    temporary = ssh / 'authorized_keys.buttons.tmp'
    temporary.write_text(content)
    os.chmod(temporary, 0o600)
    os.chown(temporary, account.pw_uid, account.pw_gid)
    temporary.replace(path)
    service = Path('/etc/systemd/system') / LABEL
    if service.exists() and not (backup / LABEL).exists():
        (backup / LABEL).write_bytes(service.read_bytes())
    service.write_text(unit(ROOT, args.user, home))
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'enable', LABEL], check=True)
    subprocess.run(['systemctl', 'restart', LABEL], check=True)
    print('Buttons installed. The existing display-only key was preserved. Enable this target on the Mac next.')


if __name__ == '__main__':
    main()
