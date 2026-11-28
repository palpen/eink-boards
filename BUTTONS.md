# Four-button controls

The optional controls use the Inky Impression 5.7-inch buttons A–D on BCM GPIO 5, 6, 16 and 24 respectively. The Pi uses its existing display driver and `RPi.GPIO`.

| Button | Action |
| --- | --- |
| A | Ask the Mac for fresh calendar data and return to today's postcard when it arrives. |
| B | Show tomorrow's full-screen agenda, with all-day entries, up to four timed events, and an overflow count. |
| C | Return to today's weather/calendar postcard, including its daily quote when appropriate. |
| D | Show the last successful postcard update, recorded source fetch times, Mac connection status, and automatic refresh interval. |

Today, Tomorrow and Status work offline once a valid bundle has arrived. At midnight the listener waits for images for the new local day. Button A requires the publisher Mac to be awake, logged in and reachable. The request expires after 24 hours or clears when a scheduled update brings newer data.

All screen changes share the 180-second panel cooldown. During cooldown or a roughly 30-second refresh, the listener remembers the most recent selection. Holding a button counts as one press. The selected view persists across scheduled updates and listener restarts until A or C returns to Today.

## Security and data flow

The Mac uploads two validated, indexed 600 × 448 PNGs to the Pi and polls for requests every five seconds over SSH using the pinned host key. The image key runs only `receiver/receive.py`. A separate control key runs only `receiver/control.py` with OpenSSH `restrict` to cache images or poll and acknowledge requests. Both private keys stay on the Mac. The non-root Pi listener has no IP socket access.

The control protocol checks actions and identifiers, rejects duplicate JSON fields and non-finite numbers, limits message size and duration, and caps replies at 8 KiB. An acknowledgment clears only its matching request. Button-enabled calendar fetches have a separate 180-second cooldown that persists across restarts.

The Pi retains the current and previous bundles, their source timestamps, the prepared image and its palette preview. Anyone with access to the Pi account or physical screen can read the calendar information visible there.

## Installation

This installer runs as root and writes to the existing non-root owner’s checkout and home directory. It requires administrator access and display libraries installed for system Python. Leave polling disabled on fresh installations that use the dedicated display account and virtual environment. [Fresh-install guide](PI-RECOVERY.md#4-restore-the-display-receiver)

On the Mac, prepare the archive for the target’s configured name. Polling begins only after activation.

```sh
.venv/bin/python scripts/prepare_buttons.py --target desk-display
```

The private control key stays in `.secrets/`. Transfer `.state/pi-button-install.zip` over your administrator connection. It contains the source, these instructions and the public control key.

On the Pi, back up the existing app before extracting the archive. This example assumes `pi` owns `/home/pi/toronto-postcard`. Substitute the actual owner and directory.

```sh
cd /home/pi
cp -a toronto-postcard toronto-postcard.before-buttons
cd toronto-postcard
unzip /path/to/pi-button-install.zip
sudo /usr/bin/python3 scripts/install_pi_buttons.py --user pi --public-key-file button-control.pub
sudo systemctl status postcard-buttons.service
```

The installer checks dependencies, backs up authorized keys, adds the restricted control key and installs the listener. If startup fails, inspect `journalctl -u postcard-buttons.service` for missing GPIO modules, fonts, device permissions or incorrect ownership.

On the Mac, activate the target. Activation verifies the control command and a live listener heartbeat before saving `buttons_enabled` and `control_identity_file`.

```sh
.venv/bin/python scripts/prepare_buttons.py --target desk-display --activate
.venv/bin/python scripts/install_mac.py
```

The Mac installer starts the outbound polling agent `local.toronto-postcard.buttons`. After the first bundle arrives, press B, C, D and A, allowing three minutes between screen changes. During cooldown, check that the last selection wins. Redrawing Status should preserve the original delivery and fetch times.

## Diagnostics and rollback

| Location | What it confirms |
| --- | --- |
| Mac `.state/status.json` | `cached` means the Pi received the bundle. |
| Mac `.state/button-worker.json` | Last reported view, displayed hash, completion time, last connection and transport failures. |
| Pi `.state/last-display.json` | Completed hardware refresh. |
| Pi `.state/button-postcard.json` | Last successful Today/Tomorrow update, independent of Status redraws. |
| Pi `.state/button-listener.json` | Listener heartbeat. |

Mac worker logs are under `~/Library/Logs/eink-boards/`.

To return a device to the original setup, set its `buttons_enabled` to `false` in the Mac's private configuration and rerun `scripts/install_mac.py`. That unloads the button worker when no enabled devices use it. Then stop the Pi button service:

```sh
sudo systemctl disable --now postcard-buttons.service
```

To revoke the control key, remove only the authorized-key line ending in `postcard-button-control`. Keep the image-delivery key for scheduled publishing. If the source also needs to be rolled back, restore the private pre-install app backup.
