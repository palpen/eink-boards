# E-Ink Boards

Toronto Postcard, Literary Clock and Literary Weather are layouts for the **Pimoroni Inky Impression 5.7-inch, seven-color, 600 × 448** display. The Mac fetches the data, keeps the calendar credentials, and sends rendered images to each Raspberry Pi over SSH.

[Set up the Mac publisher](#set-up-a-publisher-on-another-mac) · [Prepare a new Pi](#prepare-a-new-pi) · [Reboot a working Pi](PI-RECOVERY.md#reboot-a-working-board) · [Optional four-button controls](BUTTONS.md)

## Runtime behavior

- The Mac publishes at login and every **30 minutes** by default while the user is logged in and the Mac is awake. The panel holds its last image between updates. The service runs independently of Codex.
- The postcard shows Toronto’s skyline, current conditions and hourly forecasts from Open-Meteo, and today’s calendar. A red marker identifies the next event and an ongoing event is labeled NOW. Weather comes from forecast models. [Open-Meteo documentation](https://open-meteo.com/en/docs)
- The agenda fits two all-day entries and four ongoing or upcoming timed events. It handles recurring events and exceptions, overnight events and Toronto daylight-saving changes. Setting a feed’s owner email filters out declined invitations. Long titles wrap to two lines, and an overflow count covers remaining events.
- When no timed events remain, the postcard shows a quote and its author alongside the date and all-day entries. Each local day selects one of ten quotes in a repeating cycle. A new timed event replaces the quote on the next refresh. An unavailable calendar shows a warning.
- During network failures the Mac can use today’s calendar cache for up to 24 hours and weather data for up to six hours. The postcard labels cached or unavailable sources and shows the local render time. An optional calendar snapshot expires at midnight and gives way to live or cached feed data once configured.
- The publisher and receiver skip identical images. The receiver checks the panel driver and resolution, uses its seven-color palette directly, and enforces a 180-second cooldown. SSH allows two connection attempts of up to 30 seconds each. Failed targets are retried on the next run independently of other displays.

## Project layout

`toronto_postcard/` fetches, renders and publishes the postcard. `scripts/install_mac.py` installs its LaunchAgent, `local.eink-boards.publisher`. `requirements.lock.txt` pins the publisher dependencies and `tests/` covers calendar, rendering and delivery behavior.

The Pi runs `receiver/receive.py` as a restricted SSH command. It supports the original Python 3.9 / Inky 1.3.2 installation and the fresh-install guide’s Inky 2.7.0 environment.

### Assign layouts per display

Existing targets continue to use **toronto-postcard** (calendar, weather, and the daily quote). A target can opt into **literary-clock**, an offline clock face inspired by [the Author Clock](https://www.nordstrom.com/s/literary-clock-by-author-clock/8630231). It highlights the exact local minute in a book passage and credits the author and book. It never substitutes a nearby minute or an unrelated quote. The checkout on the Mac has a private, 1,440-entry corpus. Without the local corpus, only the built-in sample minutes show quotes; other minutes render a blank frame. The layout shows only the quote, author and book, with the exact time highlighted within the quote. Quote text scales to fit the panel.

Preview a matching excerpt without reading your calendar, loading config, or connecting to a Pi:

```sh
.venv/bin/python -m toronto_postcard.publisher --literary-preview /tmp/literary-clock.png --at 2026-11-30T18:00:00-05:00
open /tmp/literary-clock.png
```

To switch one display on the publisher Mac, substitute its name from the first command:

```sh
.venv/bin/python -m toronto_postcard.devices --config config.json list
.venv/bin/python -m toronto_postcard.devices --config config.json set-board desk-display literary-clock
```

Use `set-board desk-display toronto-postcard` to switch it back. The scheduled publisher picks up the choice on its next run, with no Pi reinstall. The default schedule is 30 minutes; the panel enforces a three-minute refresh cooldown, so this is not a minute-by-minute clock. The literary layout currently uses normal image delivery and does not support the postcard’s Today/Tomorrow buttons. The private corpus, `data/literary-clock-local.json`, is excluded from Git so third-party excerpts are not published with the code. It is a JSON array ordered from 00:00 to 23:59; each row has `minute`, `before`, `time_words`, `after`, `author`, `book`, and an HTTPS `source`. Catalog sources include [LitClock](https://github.com/kapoorankush/litclock/blob/master/NOTICE.md) and [Literature Clock](https://github.com/cdmoro/literature-clock/blob/main/THIRD_PARTY_NOTICES.md), with targeted replacements from book editions and publisher previews. The compilation license does not clear every included book excerpt for redistribution. Keep the corpus and its rendered frames private. It does not use the commercial Author Clock database.

### Literary Weather

**literary-weather** pairs current weather at the configured coordinates with a passage from a classic book. The passage fills the upper part of the display. The author and book sit above the divider, aligned right. Below it, the condition and temperature share a row with the local reading date and time on the right. The built-in [passage catalogue](toronto_postcard/weather_passages.py) links every excerpt to its chapter. Only the weather feed needs network access.

The publisher checks precipitation and fog first. On a fair day, wind of 25 km/h or more, warm humid air (at least 20°C and 70% humidity), or dry air (30% humidity or less) can take precedence over the sky. Reported snowfall at 0–2°C is labeled **Likely wet snow**. Simultaneous liquid precipitation and snowfall are labeled **Rain and snow**. Each fresh reading draws from passages that fit the condition, season, daylight, temperature, wind and precipitation intensity. The publisher remembers displayed passages separately for each weather type. It chooses the most specific unseen match first, then returns to the least recently shown eligible passage. Retrying the same reading keeps its quote. Previews and failed deliveries do not consume a turn. Seasons follow the configured hemisphere. [Open-Meteo weather variables](https://open-meteo.com/en/docs)

Preview it on the Mac, even before assigning a display:

```sh
.venv/bin/python -m toronto_postcard.publisher --config config.json --board literary-weather --preview-only
open .state/publishers/literary-weather/literary-weather.png
```

To browse every passage by weather and season, build the gallery with simulated readings:

```sh
.venv/bin/python scripts/preview_literary_weather.py
open .state/previews/literary-weather/index.html
```

To assign an image-only display, use `set-board desk-display literary-weather` with the device command above. If you already use separate publisher schedules, rerun `.venv/bin/python scripts/install_mac.py` once to register the new layout's job. It inherits the global refresh interval unless you set `publisher_intervals_seconds.literary-weather`.

Each selected layout renders once. Only the postcard reads calendars. The postcard and Literary Weather share a weather reading when run together. A cached reading retains its timestamp and is labeled on the frame. When the weather cache expires during an outage, Literary Weather displays **Weather unavailable**. Previews use the board name as the PNG filename in the publisher’s state directory. The shared publisher’s `latest.png` favors the postcard when selected.

## Set up a publisher on another Mac

Use Python 3.11 or newer, Git and a logged-in macOS account. Homebrew can supply Python. Rendering uses macOS system fonts or, on Linux, `fonts-dejavu-core`.

```sh
git clone https://github.com/palpen/eink-boards.git
cd eink-boards
python3 -m venv .venv
.venv/bin/python -m pip --isolated install --upgrade "pip>=26.2.1"
.venv/bin/python -m pip --isolated install --require-hashes -r requirements.lock.txt
cp config.example.json config.json
mkdir -m 700 .secrets
chmod 600 config.json
```

In the new `config.json`, replace the sample target with an existing display’s settings or start with an empty `targets` list until you register a Pi. Give each calendar feed its own `url_file` under `.secrets/` containing its private HTTPS iCal subscription URL. For Google Calendar, open **Settings → Integrate calendar → Secret address in iCal format**. [Google Calendar instructions](https://support.google.com/calendar/answer/37648)

To keep the URL out of shell history, run the one-time setup form from a computer with trusted SSH access to the publisher Mac.

```sh
python3 scripts/setup_feed.py --host PUBLISHER_SSH_ALIAS --destination /absolute/path/to/eink-boards/.secrets/personal-calendar-url
```

Open the printed localhost address and paste the private calendar link into the password field. After the form saves it, preview the postcard and install the scheduled job on the publisher Mac.

```sh
chmod 600 .secrets/personal-calendar-url
.venv/bin/python -m toronto_postcard.publisher --config config.json --preview-only
.venv/bin/python scripts/install_mac.py
```

When migrating the existing Mac checkout, run the installer from `eink-boards` with the old checkout symlink in place. It starts the new job on the configured schedule and watches its own log for a fresh Pi acknowledgment from every enabled target. After confirmation it unloads the old publisher, removes its plist, and removes the old checkout symlink. The existing Pi receiver accepts the same image format.

On recent macOS versions, allow **Python** under **System Settings → Privacy & Security → Local Network**. A missing permission can produce `No route to host` from launchd even when manual SSH works. Once a target is configured, check delivery from the scheduled job. [Publisher operations](#operations) · [Apple’s local network privacy guide](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy)

## Prepare a new Pi

Use Raspberry Pi Imager to write the official **Raspberry Pi OS Lite (32-bit)** image for the Zero W, configure Wi-Fi, and enable SSH with the public key you’ll use to administer the Pi from your Mac. Log in over SSH and run `hostname` to confirm you reached the intended board. Let `cloud-init status --wait` finish on the Pi before rebooting or shutting it down. [Install the OS and log in over SSH](PI-RECOVERY.md#install-the-os-and-log-in-over-ssh)

### Lessons from a Pi Zero W that failed on its second boot

Imager verified the write, and the Pi joined Wi-Fi and exported its SSH host key on first boot. After the second power-up, SSH was unreachable. A read-only comparison with the original image found a damaged `kernel.img` and misplaced blocks in both `bootfs/cmdline.txt` and Linux’s `/var/lib/dpkg`. The cause and timing of the corruption remain unknown.

- **Reserve the full-card write test for suspect media.** If the card has an installation you want to preserve or diagnose, verify a whole-card backup on another disk before erasing it. Use a single empty volume spanning the card. The small `bootfs` partition covers only part of it. Give `f3write` the mount path of the empty volume so it fills that volume. Safely eject and reinsert the card, confirm its mount path, and run `f3read` there. If it reports errors, repeat with a known-good reader before installing the OS. [F3 usage guide](https://fight-flash-fraud.readthedocs.io/en/latest/usage.html)
- **Check what survived the write.** When checking suspect media after reinsertion or collecting the stock image’s host key, compare `bootfs/kernel.img` with the same file in the exact image written. Confirm `cmdline.txt` is one readable line containing `root=`. First boot can change the root partition ID.
- **Verify the next boot over SSH.** Use the pinned host key to check the hostname, boot time, SSH service and cloud-init status. LED activity alone cannot confirm shutdown. If boot files are damaged, preserve the card, inspect both partitions read-only and rebuild on tested media. [Pi connection troubleshooting](PI-RECOVERY.md#when-a-pi-disappears)

## Manage devices and the refresh interval

Use the configured target name when managing devices from the publisher checkout.

```sh
.venv/bin/python -m toronto_postcard.devices --config config.json list
.venv/bin/python -m toronto_postcard.devices --config config.json disable kitchen-display
.venv/bin/python -m toronto_postcard.devices --config config.json enable kitchen-display
.venv/bin/python -m toronto_postcard.devices --config config.json set-host kitchen-display NEW_PI_ADDRESS
```

Target changes in `config.json` take effect on the next run. When changing a target’s address, add the new host or IP to its known-hosts file using its verified public key. See the [example configuration](config.example.json) for target fields and the [registration instructions](PI-RECOVERY.md#5-connect-the-mac-publisher-and-verify-a-real-refresh) to add a Pi.

`publish_interval_seconds` sets the launchd schedule (default 1800, minimum 180). Rerun `.venv/bin/python scripts/install_mac.py` after changing the interval. `weather_refresh_seconds` independently controls weather cache reuse and defaults to 1800.

### Run publishers on independent schedules

In the same `config.json`, set `board` on each target and add these top-level settings, for example:

```json
{
  "publish_interval_seconds": 1800,
  "publisher_intervals_seconds": {
    "toronto-postcard": 1800,
    "literary-clock": 300
  }
}
```

A nonempty `publisher_intervals_seconds` creates a separate LaunchAgent for each layout, with the global interval as the fallback for any layout not listed. Each job reads the current targets and publishes only to its own enabled displays. Each interval must be an integer of at least 180 seconds; use 300 seconds or more for the Literary Clock to leave room for the panel cooldown. A job with no enabled targets does not fetch sources or deliver anything. The jobs can run simultaneously: they have separate locks, status, and previews. The postcard keeps `.state/status.json` and `publisher.log` for existing controls. Literary Clock uses `.state/publishers/literary-clock/status.json` and `publisher-literary-clock.log`. Paths under `.state` follow your configured `state_dir`.

```sh
.venv/bin/python scripts/install_mac.py --dry-run
.venv/bin/python scripts/install_mac.py
.venv/bin/python -m toronto_postcard.publisher --config config.json --board literary-clock --preview-only
```

The dry run lists planned jobs without installing or refreshing anything. Omit `--preview-only` to publish that layout once. Use `local.eink-boards.publisher.literary-clock` for `launchctl print`, `kickstart`, or `bootout` on the Literary Clock job. To restore one shared schedule, remove the per-layout intervals and any clock waking hours, then rerun the installer. Finish any migration from the old checkout on one shared schedule first.

### Literary Clock waking hours

To run the clock every five minutes during the day, add these top-level fields to the publisher's private `config.json` and rerun `.venv/bin/python scripts/install_mac.py`.

```json
{
  "publisher_intervals_seconds": {"literary-clock": 300},
  "literary_clock_waking_hours": {"start": "06:30", "end": "23:00"}
}
```

The clock uses local wall-clock slots. Set the Mac and publisher to the same time zone. In this example, the first book passage appears at the 6:30 a.m. refresh. The 10:55 p.m. slot sends **Good night**, an attributed nighttime passage, and the date and time of the next morning's refresh. Fifteen book excerpts rotate by local date. The panel holds that image overnight. A late wake or manual run during quiet hours skips delivery, including when publishing both layouts together. If the Mac or Pi misses bedtime entirely, the panel holds its last successful frame until morning.

The postcard keeps its own schedule. Remove `literary_clock_waking_hours` and reinstall to restore overnight clock refreshes.

## Operations

On the Mac, trigger the scheduled job and watch its log. Look for a new timestamp and the intended target, then press Control-C.

```sh
launchctl kickstart "gui/$(id -u)/local.eink-boards.publisher"
tail -f "$HOME/Library/Logs/eink-boards/publisher.log"
```

For an image-only target, `displayed` with a refresh duration confirms a panel update. `unchanged` means the image was skipped. For a button-enabled target, `cached` confirms bundle delivery. [Button display diagnostics](BUTTONS.md#diagnostics-and-rollback)

| Task | Command on the publisher Mac |
| --- | --- |
| Run once in the foreground | `.venv/bin/python -m toronto_postcard.publisher --config config.json` |
| Read the last result and errors by target | `cat .state/status.json` |
| Inspect the job and its last exit code | `launchctl print "gui/$(id -u)/local.eink-boards.publisher"` |
| Stop the job, including before switching to another artwork tool | `launchctl bootout "gui/$(id -u)/local.eink-boards.publisher"` |
| Start it again | `.venv/bin/python scripts/install_mac.py` |

A successful job exits with code `0`. Private background logs are under `~/Library/Logs/eink-boards/` and can be rotated while the job is stopped. On the Pi, the receiver records the displayed hash and completion time in `.state/last-display.json` and the driver’s pigment preview in `.state/palette-preview.png`. If the display account has an artwork helper in `~/eink-frame`, both tools share its lock and cooldown.

To redraw the last prepared image on a fresh installation, run the following in an administrator shell on the Pi. It uses the display account and its installed driver. On an older installation, use the receiver’s deployed account, interpreter and paths. The `--force` flag skips the duplicate check and still respects validation, the lock and cooldown.

```sh
sudo -u einkdisplay -H sh -c 'cd /opt/eink-board && venv/bin/python receiver/receive.py --force < .state/prepared.png'
```

## Version control and updates

Release reviewed changes from `main` in [palpen/eink-boards](https://github.com/palpen/eink-boards). Run the behavior tests before updating, install receiver changes over a trusted administrator connection, and verify a display refresh. CI tests synthetic data and audits the locked publisher dependencies.

```sh
.venv/bin/python -m unittest discover -s tests -v
git bundle create eink-boards.bundle main
```

Export only the reviewed `main` history. Other local refs can contain private deployment details. Keep configuration, credentials, logs and rendered calendar images out of Git and release bundles. [Security and private data](SECURITY.md)
