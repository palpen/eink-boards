# Reboot or rebuild a Raspberry Pi display

Use a **reboot** for a working board that needs a restart. Use a **fresh installation** when replacing its card, recovering a broken OS, or setting up another Pi. Reinstalling erases the selected card. The Mac keeps publishing for the other boards.

This guide uses the fictional hostname `kitchen-frame`. Give each Pi its own name, administrator key, display key, and publisher target. Commands labelled **Mac** run from the publisher’s project folder. Commands labelled **Pi** run in its administrator shell.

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

1. On the Mac, set the board name in this shell and create an administrator key for it. On a rebuild, reuse its existing administrator key if you still control it. Keep the private key on the Mac.
   ```sh
   board=kitchen-frame
   ssh-keygen -t ed25519 -f "$HOME/.ssh/$board-admin" -C "$board admin"
   ```
2. Open Raspberry Pi Imager. Select the **actual hardware model** and the intended removable card. The tested Raspberry Pi Zero W v1.1 with the 5.7-inch Inky Impression uses **Raspberry Pi OS Lite (32-bit), Trixie**. Select a compatible OS for other hardware.
3. In OS customisation, set a unique hostname such as `kitchen-frame`, your timezone and Wi-Fi country, and the **current** Wi-Fi name and password. The original Zero W needs a **2.4 GHz** network that allows communication with the publisher Mac.
4. Create the administrator account `boardadmin` and save its password in your password manager for `sudo`. Enable SSH with public-key authentication and select **this board’s** `~/.ssh/kitchen-frame-admin.pub`. Leave the separate display-delivery key for step 4.
5. Write the card and let Imager verify it. For a Zero W, insert the card with power disconnected and use the outer micro-USB port marked **PWR IN**. If you have no console, prepare the host-key export below **before the first boot**.

[Official Raspberry Pi Imager instructions](https://www.raspberrypi.com/documentation/computers/getting-started.html#install-using-imager)

## 3. Verify the new Pi’s identity and save an SSH shortcut

A fresh OS generates a new SSH host key. A reused hostname or a matching router entry alone cannot verify that key.

**With a local console**, run `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the Pi. On the Mac, save the candidate public key with `ssh-keyscan -t ed25519 "$board.local" > "$HOME/.ssh/$board-known-hosts.new"`. Compare its fingerprint using `ssh-keygen -lf "$HOME/.ssh/$board-known-hosts.new"`. Only continue if the fingerprints match.

**Without a monitor**, use Trixie’s first-boot configuration to return the public key on the physical card:

1. Reinsert the newly imaged card in the Mac. In the `bootfs` volume, open `user-data` with a plain-text editor. Preserve the existing Imager configuration. Append the following item **inside the existing** `runcmd:` list, aligned with its other items. If the list is absent, create it. Add `power_state` at the top level, only once.
   ```yaml
   runcmd:
     # Keep existing entries here, including SSH enablement.
     - [cp, /etc/ssh/ssh_host_ed25519_key.pub, /boot/firmware/board-host.pub]
   power_state:
     mode: poweroff
     delay: now
     condition: [test, -s, /boot/firmware/board-host.pub]
   ```
2. Eject the card, start the Pi and allow first boot to finish and shut down. Disconnect power and return the card to the Mac. Read the **public** key from the physical card:
   ```sh
   ssh-keygen -lf /Volumes/bootfs/board-host.pub &&
     awk -v host="$board.local" '$1=="ssh-ed25519" {print host, $1, $2}' \
       /Volumes/bootfs/board-host.pub > "$HOME/.ssh/$board-known-hosts.new"
   ```
   If the file is missing, check first-boot setup before proceeding. Eject the card and power the Pi back on. The cloud-init power-off action runs once per instance. [Raspberry Pi cloud-init guide](https://www.raspberrypi.com/news/cloud-init-on-raspberry-pi-os/) · [cloud-init power control](https://docs.cloud-init.io/en/latest/reference/modules.html#power-state-change)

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

Test with `ssh "$board" 'whoami; hostname; systemctl is-active ssh'`. On first boot, Wi-Fi and the hostname can appear before SSH accepts connections. Allow several minutes and check `cloud-init status --wait` after connecting.

## 4. Restore the display receiver

These instructions cover the **600 × 448 Inky Impression 5.7-inch** image receiver. Set up each new board from its own account and keys. Optional button controls use a different installer and runtime.

**Mac** — from this repository, create a dedicated display key on first setup. On a rebuild reuse that board’s existing restricted key if appropriate. Transfer only the receiver and public key through the verified administrator connection.

```sh
mkdir -p .secrets
ssh-keygen -t ed25519 -N '' -f ".secrets/$board-display" -C "$board image delivery"
scp receiver/receive.py "$board:receive.py"
scp ".secrets/$board-display.pub" "$board:display.pub"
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

On the **fresh OS**, create the unprivileged display account and give its key only the receiver command. The administrator key remains separate. On an existing installation, preserve its authorized keys and add only the intended restricted entry.

```sh
sudo useradd --user-group --create-home --groups gpio,spi,i2c --shell /bin/sh einkdisplay
sudo install -d -m 700 -o einkdisplay -g einkdisplay /home/einkdisplay/.ssh /opt/eink-board/.state
{ printf '%s ' 'restrict,command="/opt/eink-board/venv/bin/python /opt/eink-board/receiver/receive.py"'; cat ~/display.pub; } > ~/display-authorized-key
sudo install -m 600 -o einkdisplay -g einkdisplay ~/display-authorized-key /home/einkdisplay/.ssh/authorized_keys
sudo reboot
```

**Mac** — reconnect after startup and check the actual driver and panel. Expect `inky.inky_uc8159 (600, 448)`.

```sh
ssh "$board" "/opt/eink-board/venv/bin/python -c 'from inky.auto import auto; d=auto(); print(type(d).__module__, d.resolution)'"
```

[Pimoroni Inky driver and hardware setup](https://github.com/pimoroni/inky)

## 5. Connect the Mac publisher and verify a real refresh

**Mac** — from the publisher checkout, copy the verified pin into its private settings and list its current targets.

```sh
install -m 600 "$HOME/.ssh/$board-known-hosts" ".secrets/$board-known-hosts"
.venv/bin/python -m toronto_postcard.devices --config config.json list
```

For a **new display**, add one target:

```sh
.venv/bin/python -m toronto_postcard.devices --config config.json add \
  --name "$board" --host "$board.local" --user einkdisplay \
  --identity-file ".secrets/$board-display" --known-hosts-file ".secrets/$board-known-hosts"
```

For a **rebuilt display**, edit only its existing target in private `config.json`. Keep its display label, set the new hostname, user and key paths as above, and leave button polling disabled for this image-only setup. The target label can differ from the Pi’s hostname.

```sh
launchctl kickstart "gui/$(id -u)/local.toronto-postcard.publisher"
tail -f "$HOME/Library/Logs/toronto-postcard/publisher.log"
```

Wait for a **new timestamp** and the intended target. `displayed` with a refresh duration means the receiver completed the panel update. `unchanged` means the image was skipped; wait for a changed postcard to confirm a hardware refresh. Press Control-C to stop watching the log. Check the next scheduled update as well.

## When a Pi disappears

- **No router entry** — check power, the current 2.4 GHz network credentials, and whether first boot has finished. Intermittent green LED activity on a Zero W can be normal during startup.
- **Router sees the Pi** — on the Mac, try `dns-sd -G v4v6 "$board.local"` (Control-C to stop), then `nc -vz "$board.local" 22`. A refused connection means the address answered but SSH was unavailable at that moment. A timeout has several possible causes.
- **SSH works, display is stale** — check the publisher’s latest target result, the virtual-environment interpreter in the forced command, and the panel detection test above. The receiver has a three-minute refresh cooldown.
- **Repeated outages** — on the Pi, use `sudo journalctl --list-boots` and, if retained, `sudo journalctl -k -b -1` to look for wireless, storage or power errors around the failure. `vcgencmd get_throttled` reports flags for the current boot. A successful reboot or refresh alone cannot establish what caused an earlier freeze.
