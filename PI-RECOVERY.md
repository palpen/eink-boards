# Reboot or rebuild a Raspberry Pi display

For a working board, use the reboot instructions below. For a new or replacement card, follow steps 1–5, skipping the backup for a blank card. Imaging erases the selected card. The Mac keeps publishing to other displays.

The examples use hostname `kitchen-frame` and administrator `boardadmin`. Substitute your chosen names throughout, including in the SSH shortcut. **Mac** commands run in the publisher checkout. **Pi** commands run in the board’s administrator shell.

## Reboot a working board

**Mac** — connect using the SSH shortcut configured for that board.

```sh
ssh kitchen-frame
```

**Pi** — check the name before restarting. Enter that board’s administrator password if prompted.

```sh
hostname
sudo reboot
```

SSH disconnects during a reboot. Keep power connected, wait a few minutes, then run this on the **Mac**. Expect the correct hostname, a recent boot time and an active SSH service. The e-ink panel can keep showing its last image throughout.

```sh
ssh kitchen-frame 'hostname; uptime -s; systemctl is-active ssh'
```

## 1. Back up an existing card

Power down the Pi with `sudo poweroff` if reachable. Disconnect power before removing the microSD card. If you have a spare card, you can keep the original untouched and write the new installation to the spare.

**Mac** — insert the original card. Use `diskutil list external physical` to identify it by capacity and partitions. Finder may show only the small FAT boot volume. Back up the **whole external disk**, including the Linux partition. Replace `/dev/diskN` below with the identified disk and check it again if you reconnect the reader.

```sh
board=kitchen-frame
card=/dev/diskN
umask 077
mkdir -p "$HOME/Pi Backups"
backup="$HOME/Pi Backups/$board-$(date +%Y%m%d-%H%M%S).dmg"
diskutil list "$card"
diskutil unmountDisk "$card" &&
  hdiutil create -srcdevice "$card" -format UDZO "$backup" &&
  hdiutil verify "$backup"
```

Wait for a valid checksum. Run `hdiutil attach -readonly -nomount "$backup"`, inspect the **newly attached image disk** with `diskutil list`, and compare its total size and both partitions to the card. Detach the image disk with `hdiutil detach /dev/diskM`. Keep the backup private. It may contain Wi-Fi credentials, SSH identities and calendar images.

## 2. Write Raspberry Pi OS and configure access

**Mac** — set the hostname in your shell. Use an administrator key for setup and a separate restricted display key for unattended publishing. The commands below create missing keys and reuse existing keys when rebuilding the same board. Keep both private keys on the publisher Mac.

```sh
board=kitchen-frame
mkdir -p -m 700 "$HOME/.ssh" .secrets
test -e "$HOME/.ssh/$board-admin" ||
  ssh-keygen -t ed25519 -f "$HOME/.ssh/$board-admin" -C "$board admin"
test -e ".secrets/$board-display" ||
  ssh-keygen -t ed25519 -N '' -f ".secrets/$board-display" -C "$board image delivery"
```

Select the actual Pi model and intended removable card. The tested Zero W v1.1 and 5.7-inch Inky Impression use **Raspberry Pi OS Lite (32-bit), Trixie**. Set the hostname, administrator username and password, timezone, Wi-Fi country, network name and password. The original Zero W needs a **2.4 GHz** network that permits connections from the Mac. Enable key-only SSH for the administrator using `~/.ssh/kitchen-frame-admin.pub` (substitute your board name). Save the administrator password for `sudo`.

**Choose one method in step 3 before writing the card.** For a stock image, apply these settings in Raspberry Pi Imager. For a personalized image, include them during image preparation. At first boot, insert the safely ejected card in the unpowered Pi. Use the Zero W’s outer micro-USB port marked **PWR IN**. [Raspberry Pi Imager instructions](https://www.raspberrypi.com/documentation/computers/getting-started.html#install-using-imager)

## 3. Verify the new Pi’s identity and save an SSH shortcut

The SSH host key identifies the Pi to the Mac. Each method below produces a verified public key in `~/.ssh/$board-known-hosts.new` for the shared SSH shortcut.

### Personalized image for one card insertion

This option requires preparing a board-specific image yourself in a Linux VM or an offline editor that can write ext4. Keep the resulting image private to this installation.

1. Generate a unique Ed25519 **host** key pair for this installation. Save its public key on the Mac in `$HOME/.ssh/$board-known-hosts.new` as one line containing `<board>.local ssh-ed25519 <public-key-data>`.
2. Place the host private and public keys at `/etc/ssh/ssh_host_ed25519_key` and `/etc/ssh/ssh_host_ed25519_key.pub` in the image. Set ownership to `root:root` and modes to `0600` and `0644`, respectively. In the clean image, set `ssh_deletekeys: false` in `/etc/cloud/cloud.cfg.d/99-board-host-key.cfg`. The October 2026 Trixie image also ships `regenerate_ssh_host_keys.service`. For this per-board image, mask that unit in the mounted Linux root with `systemctl --root="$rootfs" mask regenerate_ssh_host_keys.service`, where `rootfs` is the guest root mount point. Check that the installed key’s fingerprint matches the Mac pin before flashing. [Cloud-init SSH configuration](https://docs.cloud-init.io/en/latest/reference/modules.html#ssh)
3. Configure first boot with the settings from step 2 and leave the Pi running for SSH. For an unattended Inky installation, also stage `receiver/receive.py`, the display **public** key and a first-boot installer for the interfaces, packages and restricted account in step 4. Enable administrator SSH independently so you can diagnose installer errors. [Raspberry Pi OS first-boot configuration](https://www.raspberrypi.com/news/cloud-init-on-raspberry-pi-os/)
4. Flash and verify the image, move the card to the Pi and power it on. Continue at [Save the SSH shortcut](#save-the-ssh-shortcut). You can also install the receiver later over SSH with the card in place.

### Stock image with a local console

Write and verify the image, then boot the Pi. At its console, run `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. On the Mac, collect the candidate key and print its fingerprint.

```sh
ssh-keyscan -t ed25519 "$board.local" > "$HOME/.ssh/$board-known-hosts.new" &&
  ssh-keygen -lf "$HOME/.ssh/$board-known-hosts.new"
```

Compare the fingerprints. If they match, continue at [Save the SSH shortcut](#save-the-ssh-shortcut).

### Stock image without a monitor

The Pi exports its public host key to the card and requests a one-time shutdown. Return the card to the Mac after this first boot to collect the key.

1. Write and verify the stock image. Before starting the Pi, open `user-data` on the card’s `bootfs` volume on the Mac (reconnect the reader if Imager ejected it). Preserve the existing Imager configuration. Append the following item **inside the existing** `runcmd:` list, aligned with its other items. If the list is absent, create it. Add `power_state` at the top level, only once.
   ```yaml
   runcmd:
     # Keep existing entries here, including SSH enablement.
     - [cp, /etc/ssh/ssh_host_ed25519_key.pub, /boot/firmware/board-host.pub]
   power_state:
     mode: poweroff
     delay: now
     condition: [test, -s, /boot/firmware/board-host.pub]
   ```
2. Eject the card, start the Pi and allow first boot to finish and shut down. Disconnect power and return the card to the Mac. Read the **public** key from the physical card.
   ```sh
   ssh-keygen -lf /Volumes/bootfs/board-host.pub &&
     awk -v host="$board.local" '$1=="ssh-ed25519" {print host, $1, $2}' \
       /Volumes/bootfs/board-host.pub > "$HOME/.ssh/$board-known-hosts.new"
   ```
   If the file is missing, check first-boot setup before proceeding. Eject the card and power the Pi back on. The cloud-init power-off action runs once per instance. [cloud-init power control](https://docs.cloud-init.io/en/latest/reference/modules.html#power-state-change)

### Save the SSH shortcut

**Mac** — after verifying the new key, save it. Keep any previous pin with the old board’s backup if you may roll back.

```sh
ssh-keygen -lf "$HOME/.ssh/$board-known-hosts.new" &&
  mv "$HOME/.ssh/$board-known-hosts.new" "$HOME/.ssh/$board-known-hosts"
```

Add the following board-specific entry to `~/.ssh/config`, using your chosen name throughout. For a rebuild, update the existing entry. Set the config file’s permissions to `600`.

```sshconfig
Host kitchen-frame
    HostName kitchen-frame.local
    User boardadmin
    IdentityFile ~/.ssh/kitchen-frame-admin
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    UserKnownHostsFile ~/.ssh/kitchen-frame-known-hosts
```

Test the shortcut from the Mac. Expect your chosen account and hostname, an active SSH service, and completed first-boot configuration. Wi-Fi and name resolution can become available a few minutes before SSH.

```sh
ssh "$board" 'whoami; hostname; uptime -s; systemctl is-active ssh; cloud-init status --wait --long'
```

## 4. Restore the display receiver

Use these instructions for the **600 × 448 Inky Impression 5.7-inch**. If your personalized image already installed the receiver, display key and driver, go directly to [Check the panel](#check-the-panel). The [optional button installer](BUTTONS.md#installation) requires the older owner-managed setup with system Python.

**Mac** — transfer the receiver and display public key through the verified administrator connection.

```sh
scp receiver/receive.py "${board}:receive.py"
scp ".secrets/$board-display.pub" "${board}:display.pub"
ssh "$board"
```

**Pi** — enable the hardware interfaces and install the driver from the same release used in the verified rebuild.

```sh
sudo raspi-config nonint do_i2c 0
sudo raspi-config nonint do_spi 0
grep -qxF 'dtoverlay=spi0-0cs' /boot/firmware/config.txt ||
  printf '\n[all]\ndtoverlay=spi0-0cs\n' | sudo tee -a /boot/firmware/config.txt
sudo apt-get update
sudo apt-get install -y avahi-daemon python3-venv python3-pil python3-numpy python3-spidev python3-smbus2 python3-libgpiod
sudo install -d /opt/eink-board/receiver
sudo install -m 755 ~/receive.py /opt/eink-board/receiver/receive.py
sudo python3 -m venv --system-site-packages /opt/eink-board/venv
sudo /opt/eink-board/venv/bin/pip install 'gpiodevice==0.1.0' 'inky==2.7.0'
```

On the **fresh OS**, create the unprivileged display account and restrict its key to running the receiver. These commands create a new authorized-keys file. If updating an existing receiver, preserve its other authorized keys.

```sh
sudo useradd --user-group --create-home --groups gpio,spi,i2c --shell /bin/sh einkdisplay
sudo install -d -m 700 -o einkdisplay -g einkdisplay /home/einkdisplay/.ssh /opt/eink-board/.state
{ printf '%s ' 'restrict,command="/opt/eink-board/venv/bin/python /opt/eink-board/receiver/receive.py"'; cat ~/display.pub; } > ~/display-authorized-key
sudo install -m 600 -o einkdisplay -g einkdisplay ~/display-authorized-key /home/einkdisplay/.ssh/authorized_keys
sudo reboot
```

### Check the panel

**Mac** — after startup, check the driver and panel as the display account. Expect `inky.inky_uc8159 (600, 448)`.

```sh
ssh -t "$board" "sudo -u einkdisplay -H /opt/eink-board/venv/bin/python -c 'from inky.auto import auto; d=auto(); print(type(d).__module__, d.resolution)'"
```

[Pimoroni Inky driver and hardware setup](https://github.com/pimoroni/inky)

## 5. Connect the Mac publisher and verify a real refresh

**Mac** — from the publisher checkout, copy the verified pin into its private settings and list its current targets.

```sh
install -m 600 "$HOME/.ssh/$board-known-hosts" ".secrets/$board-known-hosts"
.venv/bin/python -m toronto_postcard.devices --config config.json list
```

For a **new display**, add one target.

```sh
.venv/bin/python -m toronto_postcard.devices --config config.json add \
  --name "$board" --host "$board.local" --user einkdisplay \
  --identity-file ".secrets/$board-display" --known-hosts-file ".secrets/$board-known-hosts"
```

For a **rebuilt display**, edit only its existing target in private `config.json`. Keep its display label, set the new hostname, user and key paths as above, and leave button polling disabled for this image-only setup. The target label can differ from the Pi’s hostname.

Run the scheduled job from the Mac and watch the publisher log. For the first hardware check, wait for a fresh `displayed` result with a refresh duration for this target. If the result is `unchanged`, wait for the next changed postcard. Check the next scheduled delivery as well. [Publisher commands and log](README.md#operations)

## When a Pi disappears

- **No router entry** — check power, the current 2.4 GHz network credentials, and whether first boot has finished. Intermittent green LED activity on a Zero W can be normal during startup.
- **Router sees the Pi** — on the Mac, try `dns-sd -G v4v6 "$board.local"` (Control-C to stop), then `nc -vz "$board.local" 22`. If the name fails to resolve, set `address` to the board’s current IP from the router and use the SSH shortcut below. `HostKeyAlias` keeps the check against the pinned hostname.

  ```sh
  ssh -o "HostName=$address" -o "HostKeyAlias=$board.local" "$board"
  ```

  A refused connection means the address answered while SSH was unavailable. A timeout leaves the cause open.
- **SSH works, display is stale** — check the publisher’s latest target result, the virtual-environment interpreter in the forced command, and the panel detection test above. The receiver has a three-minute refresh cooldown.
- **Repeated outages** — on the Pi, use `sudo journalctl --list-boots` and, if retained, `sudo journalctl -k -b -1` to look for wireless, storage or power errors around the failure. `vcgencmd get_throttled` reports flags for the current boot. A successful reboot or refresh alone cannot establish what caused an earlier freeze.
