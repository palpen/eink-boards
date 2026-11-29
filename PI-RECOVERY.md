# Reboot or rebuild a Raspberry Pi display

For a new Pi, follow [Install the OS and log in over SSH](#install-the-os-and-log-in-over-ssh). For a card containing data you want to keep, [back it up](#1-back-up-an-existing-card) before imaging. A working board can use the [reboot instructions](#reboot-a-working-board).

## Install the OS and log in over SSH

1. On the Mac, open Raspberry Pi Imager. For board0 choose **Raspberry Pi Zero W** and the official **Raspberry Pi OS Lite (32-bit)**. Eject and disconnect other removable drives. In **Storage**, insert the intended microSD, select the device that appears, and confirm its capacity. Writing the image erases the entire selected device.
2. In **Customisation**, set the hostname and login username (board0 uses `eink-board0` for both), a password, and your Wi-Fi country, network name and password. The Zero W needs a 2.4 GHz network reachable from the Mac.
3. Under **Remote Access**, enable **SSH**, choose **public key authentication**, and supply the Mac administrator’s public key. For board0, copy it from the project checkout with `pbcopy < .secrets/eink-board0-admin.pub`. For another board, use its administrator’s public key.
4. Write the image and wait for verification to succeed. Eject the card if Imager has not already done so. Insert it in the unpowered Pi, connect power at **PWR IN**, and leave the card in place. First boot can take several minutes.
5. From the Mac project checkout, log in. Substitute the identity file, user and hostname you chose for a different board.

   ```sh
   ssh -o IdentitiesOnly=yes -i .secrets/eink-board0-admin eink-board0@eink-board0.local
   ```

   On first connection, SSH asks whether to trust the host key. A fresh installation generates a new host key. If SSH warns that a saved key changed, verify the new fingerprint at the Pi console with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` before replacing the old entry. If the hostname fails to resolve, look up the Pi’s address in the router and use it in place of `eink-board0.local`.

At the Pi shell, run `hostname` and `cloud-init status --wait --long`. OS setup is complete when you see the configured board name and cloud-init reports `status: done` with no errors. Keep the Pi powered while first-boot setup runs. [Raspberry Pi Imager guide](https://www.raspberrypi.com/documentation/computers/imager.html)

## Optional display provisioning and recovery

The remaining procedures cover backups, independently pinned host keys, and installing a display receiver for the Mac publisher.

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

For a running Pi, issue `sudo poweroff` over SSH or at the local console. Wait for shutdown to finish before disconnecting power and removing the card. If SSH drops unexpectedly or the Pi’s state is unclear, leave it powered and check the console for the final halt or power-down message. A lost SSH connection or a dark activity LED alone cannot confirm shutdown. If you have a spare card, you can keep the original untouched and write the new installation to the spare.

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

## 2. Prepare Raspberry Pi OS and configure access

For a full display rebuild with independently verified host keys, choose a method before flashing. Use the [personalized one-insertion image](#personalized-image-for-one-card-insertion) for headless setup and whenever the card needs to stay in the Pi after its first insertion. With a local console, you can [verify a stock image at the Pi](#stock-image-with-a-local-console). Use the [stock headless method](#stock-image-without-a-monitor) when the person handling the card agrees to return it to the Mac after first boot.

**Mac** — set the hostname in your shell. Use an administrator key for setup and a separate restricted display key for unattended publishing. The commands below create missing keys and reuse existing keys when rebuilding the same board. Keep both private keys on the publisher Mac.

```sh
board=kitchen-frame
mkdir -p -m 700 "$HOME/.ssh" .secrets
test -e "$HOME/.ssh/$board-admin" ||
  ssh-keygen -t ed25519 -f "$HOME/.ssh/$board-admin" -C "$board admin"
test -e ".secrets/$board-display" ||
  ssh-keygen -t ed25519 -N '' -f ".secrets/$board-display" -C "$board image delivery"
```

Identify the card in Imager using the [storage selection step](#install-the-os-and-log-in-over-ssh). The tested Zero W v1.1 and 5.7-inch Inky Impression use **Raspberry Pi OS Lite (32-bit), Trixie**. Set the hostname, administrator username and password, timezone, Wi-Fi country, network name and password. The original Zero W needs a **2.4 GHz** network that permits connections from the Mac. Enable key-only SSH for the administrator using `~/.ssh/kitchen-frame-admin.pub` (substitute your board name). Save the administrator password for `sudo`.

Include these settings when preparing the personalized image. For either stock method, apply them in Raspberry Pi Imager. When your chosen method calls for first boot, insert the safely ejected card in the unpowered Pi. Use the Zero W’s outer micro-USB port marked **PWR IN**. [Raspberry Pi Imager instructions](https://www.raspberrypi.com/documentation/computers/getting-started.html#install-using-imager)

## 3. Verify the new Pi’s identity and save an SSH shortcut

The SSH host key identifies the Pi to the Mac. Each method below produces a verified public key in `~/.ssh/$board-known-hosts.new` for the shared SSH shortcut.

### Personalized image for one card insertion

Prepare a private copy of the stock image for this board in a Linux VM or an offline editor that can write ext4. Keep the image and temporary files private to this installation because they contain the board’s SSH host private key and Wi-Fi settings.

1. Generate a unique Ed25519 **host** key pair for this installation. Save its public key on the Mac in `$HOME/.ssh/$board-known-hosts.new` as one line containing `<board>.local ssh-ed25519 <public-key-data>`.
2. Install the host pair in the image’s Linux partition at `/etc/ssh/ssh_host_ed25519_key` and `/etc/ssh/ssh_host_ed25519_key.pub`. Set both to `root:root`, with modes `0600` and `0644`, respectively. Set `ssh_deletekeys: false` in `/etc/cloud/cloud.cfg.d/99-board-host-key.cfg`. In the October 2026 Trixie image, also mask `regenerate_ssh_host_keys.service` with `systemctl --root="$rootfs" mask regenerate_ssh_host_keys.service`, where `rootfs` is the mounted guest root. In an offline ext4 editor, create the equivalent symlink from `/etc/systemd/system/regenerate_ssh_host_keys.service` to `/dev/null` inside the image. Use `ssh-keygen -y` to derive the public key from the installed private key, then compare its fingerprint with the Mac pin before flashing. [Cloud-init SSH configuration](https://docs.cloud-init.io/en/latest/reference/modules.html#ssh)
3. Apply the settings from step 2 in the image’s `bootfs` first-boot files. If reusing `user-data` from a stock headless setup, remove the command that exports `board-host.pub` and the `power_state` block so the Pi stays running. For a display that should set itself up on first boot, enable I²C and SPI and add `dtoverlay=spi0-0cs` in the `[all]` section of `bootfs/config.txt`. Stage `receiver/receive.py`, the display **public** key, and a first-boot installer for the packages, driver and restricted account in [step 4](#4-restore-the-display-receiver). Enable administrator SSH independently of the receiver installer so you can diagnose it over the network. [Raspberry Pi OS first-boot configuration](https://www.raspberrypi.com/news/cloud-init-on-raspberry-pi-os/)
4. [Save the SSH shortcut](#save-the-ssh-shortcut) on the Mac before the Pi’s first boot. If the receiver is staged for automatic setup, also [configure its Mac publisher target](#5-connect-the-mac-publisher-and-verify-a-real-refresh).
5. Save the image before opening it in Imager. In a VM, cleanly unmount the image’s boot and root partitions and detach the image. In an offline editor, save and close it. Wait for these operations to succeed so pending writes reach the image file.
6. Select **Use custom** in Raspberry Pi Imager and flash the prepared image to the identified card. Wait for verification to succeed. On the Mac, read back `bootfs` and check that `kernel.img`, `cmdline.txt`, and the first-boot settings match the image you prepared. Safely eject the card, insert it in the unpowered Pi, and power it on. Leave the card in the Pi for the [first SSH check](#verify-the-first-boot-over-ssh) and any further receiver setup.

### Stock image with a local console

Write and verify the image, then boot the Pi. At its console, run `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. On the Mac, collect the candidate key and print its fingerprint.

```sh
ssh-keyscan -t ed25519 "$board.local" > "$HOME/.ssh/$board-known-hosts.new" &&
  ssh-keygen -lf "$HOME/.ssh/$board-known-hosts.new"
```

Compare the fingerprints. If they match, continue at [Save the SSH shortcut](#save-the-ssh-shortcut).

### Stock image without a monitor

Use this method only when you can observe shutdown completing, for example on an available serial console. The Pi exports its public host key to the card and requests a one-time shutdown. For ordinary headless OS and SSH setup, [leave the card in the Pi](#install-the-os-and-log-in-over-ssh).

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
2. Safely eject the card, insert it in the unpowered Pi, and start it. The automatic shutdown runs only if the host-key file exists and contains data. Wait for the final halt or power-down message before disconnecting power. If you cannot confirm shutdown, leave the card in place and check the Pi at its console. Once shutdown is confirmed, disconnect power, return the card to the Mac, and read the **public** key from it.
   ```sh
   ssh-keygen -lf /Volumes/bootfs/board-host.pub &&
     awk -v host="$board.local" '$1=="ssh-ed25519" {print host, $1, $2}' \
       /Volumes/bootfs/board-host.pub > "$HOME/.ssh/$board-known-hosts.new"
   ```
   If the file is missing, check first-boot setup before proceeding. [Save the SSH shortcut](#save-the-ssh-shortcut), then eject the card and power the Pi back on. The cloud-init power-off action runs once per instance. [cloud-init power control](https://docs.cloud-init.io/en/latest/reference/modules.html#power-state-change)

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

Inspect the shortcut’s effective settings on the Mac. This check works with the Pi still powered off. Confirm the hostname, administrator, identity file, pinned known-hosts file and strict host-key checking. Check that the pin is recorded for the Pi’s hostname.

```sh
ssh -G -T "$board" | grep -E '^(hostname|user|identityfile|identitiesonly|stricthostkeychecking|userknownhostsfile) '
ssh-keygen -F "$board.local" -f "$HOME/.ssh/$board-known-hosts" -l
```

### Verify the first boot over SSH

Once the Pi is powered on, test the shortcut from the Mac with the card in the Pi. Expect your chosen account and hostname, an active SSH service, and completed first-boot configuration. Wi-Fi and name resolution can become available a few minutes before SSH.

```sh
ssh "$board" 'whoami; hostname; uptime -s; systemctl is-active ssh; cloud-init status --wait --long'
```

## 4. Restore the display receiver

Use these instructions for the **600 × 448 Inky Impression 5.7-inch**. If the personalized image staged an automatic installation, wait for it to finish before you [check the panel](#check-the-panel). For manual setup or recovery, use the verified administrator SSH connection with the card in the Pi. The [optional button installer](BUTTONS.md#installation) requires the older owner-managed setup with system Python.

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

After the Pi boots and the receiver is ready, run the scheduled job from the Mac and watch the publisher log. For the first hardware check, wait for a fresh `displayed` result with a refresh duration for this target. If the result is `unchanged`, wait for the next changed postcard. Check the next scheduled delivery as well. [Publisher commands and log](README.md#operations)

## When a Pi disappears

- **No router entry** — check power, the current 2.4 GHz network credentials, and whether first boot has finished. Intermittent green LED activity on a Zero W can be normal during startup.
- **Router sees the Pi** — on the Mac, try `dns-sd -G v4v6 "$board.local"` (Control-C to stop), then `nc -vz "$board.local" 22`. If the name fails to resolve, set `address` to the board’s current IP from the router and use the SSH shortcut below. `HostKeyAlias` keeps the check against the pinned hostname.

  ```sh
  ssh -o "HostName=$address" -o "HostKeyAlias=$board.local" "$board"
  ```

  A refused connection means the address answered while SSH was unavailable. A timeout leaves the cause open.
- **SSH works, display is stale** — check the publisher’s latest target result, the virtual-environment interpreter in the forced command, and the panel detection test above. The receiver has a three-minute refresh cooldown.
- **Repeated outages** — on the Pi, use `sudo journalctl --list-boots` and, if retained, `sudo journalctl -k -b -1` to look for wireless, storage or power errors around the failure. `vcgencmd get_throttled` reports flags for the current boot. A successful reboot or refresh alone cannot establish what caused an earlier freeze.
