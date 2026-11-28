#!/usr/bin/env python3
"""Create a dedicated control key and a source-only Pi installation archive."""

import argparse
import os
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from toronto_postcard.configuration import load_config
from toronto_postcard.publisher import ssh_command
from toronto_postcard.controls import validate_reply
from toronto_postcard.transport import exchange
from toronto_postcard.sources import atomic_json
import time

FILES = ['BUTTONS.md', 'receiver/receive.py', 'receiver/control.py', 'receiver/buttons.py',
         'toronto_postcard/__init__.py', 'toronto_postcard/controls.py', 'toronto_postcard/render.py',
         'toronto_postcard/model.py', 'toronto_postcard/quotes.py', 'scripts/install_pi_buttons.py']


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True)
    parser.add_argument('--activate', action='store_true', help='Verify the installed Pi control key before enabling Mac polling')
    args = parser.parse_args()
    config_path = ROOT / 'config.json'
    config = load_config(config_path)
    target = next((t for t in config['targets'] if t['name'] == args.target), None)
    if target is None:
        raise SystemExit('Unknown configured display')
    key = ROOT / '.secrets' / (args.target + '-control')
    key.parent.mkdir(exist_ok=True, mode=0o700)
    if not key.exists():
        subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key), '-C', 'postcard-button-control'], check=True)
    target['control_identity_file'] = str(key.relative_to(ROOT))
    if args.activate:
        # This authenticates only the installed forced command and never invokes a shell.
        reply = validate_reply(exchange(ssh_command(target, ROOT, control=True), b'{"operation":"poll"}'), time.time())
        listener = reply.get('listener')
        if not listener or not -60 <= time.time() - listener['checked_at'] <= 90:
            raise SystemExit('The Pi control key works, but the button listener is not running. Check its service before activation.')
        target['buttons_enabled'] = True
        atomic_json(config_path, config)
        print('Pi control verified. Run scripts/install_mac.py with the project Python to start polling.')
        return
    state = ROOT / config.get('state_dir', '.state')
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    archive = state / 'pi-button-install.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for filename in FILES:
            bundle.write(ROOT / filename, filename)
        bundle.write(Path(str(key) + '.pub'), 'button-control.pub')
    print('Prepared ' + str(archive))
    print('It contains source and the PUBLIC control key only. The private key stays on the Mac.')
    print('Install this archive locally on the Pi before using --activate. Config remains unchanged.')


if __name__ == '__main__':
    main()
