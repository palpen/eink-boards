# Four-button controls

The Inky Impression 5.7-inch buttons use BCM GPIO 5, 6, 16, and 24, corresponding to A, B, C, and D. This integration uses the existing Pi driver and `RPi.GPIO`; it adds no Python dependencies to the Mac.

| Button | Action |
| --- | --- |
| A | Ask the Mac for fresh calendar data and return to today's postcard when it arrives. |
| B | Show tomorrow's full-screen agenda, with all-day entries, up to four timed events, and an overflow count. |
| C | Return to today's weather/calendar postcard, including its daily quote when appropriate. |
| D | Show the last successful postcard update, recorded source fetch times, Mac connection status, and automatic refresh interval. |

Today and Tomorrow are cached images. They and Status work without an active Mac connection once a valid bundle has arrived. Old calendar images are not relabeled for a new date: at midnight the listener waits for a bundle for the new local day. A fresh calendar fetch requires the publisher Mac to be awake, logged in, and reachable. A request can wait up to 24 hours; expired requests are discarded. A normal scheduled update also releases an outstanding refresh request when its data is newer than the request.

The existing panel lock and 180-second cooldown apply to **all** screen changes. The most recent button selection wins while waiting or refreshing. The GPIO listener keeps reading buttons during the roughly 30-second screen update. Holding a button does not repeatedly activate it. The selected view remains active across scheduled updates and listener restarts until A or C returns to today.

## Security and data flow

The Mac opens all network connections, using SSH with the existing pinned Pi host key. It caches two validated, indexed 600 × 448 PNGs through a separate forced-command control key and checks for button requests every five seconds. Its scheduler continues to run every 30 minutes by default. No new network port or incoming service is added on either device, and the Pi receives no calendar feed credentials or credentials for signing into the Mac.

The original image-only key remains restricted to `receiver/receive.py`. The **separate** control key is restricted to `receiver/control.py` with OpenSSH `restrict`; it can only cache two images or poll/acknowledge a button request. It cannot start a shell, forward ports, select a file path, or submit commands. Both keys stay private on the Mac. The Pi listener runs as the existing non-root Pi user and is denied IP sockets by its service configuration.

Control messages have size and time limits, duplicate JSON fields and non-finite numbers are rejected, and actions/identifiers are checked against a fixed schema. Replies are capped at 8 KiB. Acknowledgments remove only the matching request, so a newer press cannot be accidentally cleared. Calendar fetching is limited to once per 180 seconds for button-enabled publishing, including across restarts; the panel separately enforces its own cooldown. Neither timer is bypassed by a button press.

This limits feature access; it does not prevent a compromised Pi from attacking unrelated services already exposed on the LAN. Keep both systems patched and avoid public router forwarding. Images and source timestamps are private: the Pi retains at most the current and previous image bundle, plus its existing prepared image and palette preview. Calendar titles and locations visible in those images can be read by anyone with access to the Pi account or the physical screen.

## Installation

This optional installer assumes a trusted owner who already administers the Pi, controls the checkout and home directory, and has the display libraries available to system Python. It runs with root privileges and writes into that owner’s home. The [fresh-install guide](PI-RECOVERY.md) uses a dedicated unprivileged display account and a virtual environment. Leave button polling disabled on that setup.

**Installing the Pi listener requires administrator access to that Pi. The existing display-only key cannot install code. Do not weaken that key, put a Mac administrator key on the Pi, or change the working memory card merely to enable these controls.** Preparation does not enable polling or alter the existing display schedule.

On the Mac, from the app checkout, use the existing project Python and the display's configured name:

```sh
.venv/bin/python scripts/prepare_buttons.py --target desk-display
```

This creates a dedicated private key in `.secrets/` and `.state/pi-button-install.zip`. The archive contains source code, these instructions, and the **public** control key only. It excludes the Mac's private keys, calendar URLs, local configuration, events, logs, and Git history.

Once a trusted administrator or local terminal is available on the Pi, transfer the archive through that trusted route. Back up the working app directory before extracting it over the existing Pi app. For an app at `/home/pi/toronto-postcard` owned by `pi`:

```sh
cd /home/pi
cp -a toronto-postcard toronto-postcard.before-buttons
cd toronto-postcard
unzip /path/to/pi-button-install.zip
sudo /usr/bin/python3 scripts/install_pi_buttons.py --user pi --public-key-file button-control.pub
sudo systemctl status postcard-buttons.service
```

Use the real existing directory and non-root owner. The installer checks dependencies, backs up authorized keys, preserves the image-only key, adds the new restricted public key, and installs the local button service. It does not reconfigure networking, SPI, I2C, or the screen driver. Review startup errors through `journalctl -u postcard-buttons.service`; a missing GPIO module, fonts, group/device permission, or incorrect app ownership must be corrected before activation.

On the Mac, verify the installed control command **and live listener heartbeat** before switching that target to cached view publishing:

```sh
.venv/bin/python scripts/prepare_buttons.py --target desk-display --activate
.venv/bin/python scripts/install_mac.py
```

The verification sets `buttons_enabled` and `control_identity_file` only after the Pi passes. The installer preserves the publisher label and installs a separate `local.toronto-postcard.buttons` LaunchAgent for outbound polling. No incoming Mac service is enabled. Other displays without `buttons_enabled` keep their original image-only delivery.

After the first bundle arrives and the panel cooldown allows it, press B, C, D, then A. Allow three minutes between physical view changes, and wait for the screen update to finish. Test a press during cooldown to confirm the last selection appears afterward. Confirm that D's timestamps reflect real delivery and fetch times; a status redraw must not claim that calendar data was fetched again.

## Diagnostics and rollback

Mac `.state/status.json` uses `cached` for a successful button image upload; this means the Pi received the images, not that a screen refresh has finished. `.state/button-worker.json` records the Pi's latest actual displayed view/hash/completion time, last successful connection, and transport failure class. On the Pi, `.state/last-display.json` remains hardware delivery truth; `.state/button-postcard.json` tracks the last successful Today/Tomorrow update independently of status redraws. `.state/button-listener.json` records the listener heartbeat. Mac worker logs are in the existing private log directory.

To return a device to the original setup, set its `buttons_enabled` to `false` in the Mac's private configuration and rerun `scripts/install_mac.py`. That unloads the button worker when no enabled devices use it. Then stop the Pi button service:

```sh
sudo systemctl disable --now postcard-buttons.service
```

The original restricted image key and normal scheduled publisher still work. An administrator may remove only the authorized-key line ending `postcard-button-control` to revoke the new key, retaining other keys. Keep backups private. If source rollback is needed, use the pre-install app backup. No memory-card replacement or OS reset is part of this installation.
