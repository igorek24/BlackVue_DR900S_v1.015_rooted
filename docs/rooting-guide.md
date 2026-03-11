# Rooting Guide — BlackVue DR900S-2CH

Step-by-step instructions for building a modified firmware from scratch that enables root shell access over the WiFi access point.

## Prerequisites

- Linux system (any distro)
- Python 3.6+
- `tar`, `gzip`, standard command-line tools
- The stock firmware package (`dr900s-2ch-v1.015-eng` or similar)
- A microSD card (FAT32 formatted)

Optional (for deeper analysis):
- `arm-linux-gnu-objdump` (from `binutils-arm-linux-gnu`)
- `strings`, `file`, `xxd`, `readelf`

## Method Overview

The modification adds a single init script (`/etc/init.d/S95telnet`) to the root filesystem that starts `telnetd` on port 8023 at boot. The `telnetd` binary already exists in the stock firmware as a BusyBox applet — it was simply never started.

After modification, a new `.sue` checksum is generated using the reverse-engineered algorithm. No other firmware component is modified.

**Important:** The DR900S uses **little-endian** .sue encoding (unlike the DR750S which uses big-endian).

## Step-by-Step

### 1. Extract the Root Filesystem

The rootfs is `patch_DR900S.bin` — a gzip-compressed GNU tar archive.

```bash
# Decompress
cp BlackVue/System/upgrade/patch_DR900S.bin /tmp/patch.gz
cd /tmp && gunzip patch.gz

# Verify it's a tar
file /tmp/patch
# Expected: POSIX tar archive (GNU)

# Extract
mkdir -p /tmp/fw_mod
tar xf /tmp/patch -C /tmp/fw_mod/

# Verify
ls /tmp/fw_mod/
# Expected: app bin boot dev etc fcam2hdmi home init komod lib
#           linuxrc liteos lost+found mkimg.rootfs mknod_console
#           mnt nfsroot opt proc rcam2hdmi res root sbin share
#           sys tmp usr var
```

### 2. Add the Telnet Init Script

```bash
cat > /tmp/fw_mod/etc/init.d/S95telnet << 'EOF'
#!/bin/sh
# Start telnetd for remote root access via WiFi AP
/usr/sbin/telnetd -l /bin/sh -p 8023
EOF

chmod +x /tmp/fw_mod/etc/init.d/S95telnet
```

**Why port 8023?** Port 23 (standard telnet) might conflict with other services. Port 8023 is high enough to avoid conflicts and easy to remember.

**Why `-l /bin/sh`?** This tells telnetd to spawn `/bin/sh` directly for each connection, bypassing login authentication. The dashcam has no multi-user concept.

### 3. Repack the Root Filesystem

```bash
cd /tmp/fw_mod
tar cf /tmp/patch_modified.tar --format=gnu .
gzip -n -9 /tmp/patch_modified.tar
mv /tmp/patch_modified.tar.gz /tmp/patch_DR900S.bin
```

Flags explained:
- `--format=gnu` — match the original tar format
- `gzip -n` — don't store original filename/timestamp in gzip header
- `-9` — maximum compression

### 4. Generate the .sue Checksum

```bash
python3 tools/generate_sue.py /tmp/patch_DR900S.bin /tmp/patch_DR900S.bin.sue
```

Or manually in Python:

```python
import struct

POLY = 0xC385B254
TABLE = []
for i in range(256):
    val = i
    for j in range(8):
        if val & 1:
            val = (val >> 1) ^ POLY
        else:
            val >>= 1
    TABLE.append(val)

def crc32(data, prev=0):
    crc = prev ^ 0xFFFFFFFF
    for b in data:
        crc = TABLE[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF

data = open('/tmp/patch_DR900S.bin', 'rb').read()
file_crc = crc32(data)
model_crc = crc32(b'900S2', file_crc)
final_crc = crc32(struct.pack('<I', file_crc), model_crc)

# DR900S uses LITTLE-ENDIAN .sue format
sue = struct.pack('<III', file_crc, model_crc, final_crc)
open('/tmp/patch_DR900S.bin.sue', 'wb').write(sue)
```

### 5. Assemble the Firmware Package

```bash
# Create the SD card directory structure
mkdir -p /tmp/firmware/BlackVue/Config
mkdir -p /tmp/firmware/BlackVue/Record
mkdir -p /tmp/firmware/BlackVue/System/upgrade

# Copy stock files that don't change
STOCK="path/to/original/BlackVue"
cp "$STOCK/Config/config.ini"         /tmp/firmware/BlackVue/Config/
cp "$STOCK/Config/version.bin"        /tmp/firmware/BlackVue/Config/
cp "$STOCK/System/new_upgrade"        /tmp/firmware/BlackVue/System/
cp "$STOCK/System/new_upgrade.sue"    /tmp/firmware/BlackVue/System/
cp "$STOCK/System/upgrade/boot_DR900S"*     /tmp/firmware/BlackVue/System/upgrade/
cp "$STOCK/System/upgrade/media_DR900S"*    /tmp/firmware/BlackVue/System/upgrade/
cp "$STOCK/System/upgrade/uImage_DR900S"*   /tmp/firmware/BlackVue/System/upgrade/

# Copy modified rootfs + new checksum
cp /tmp/patch_DR900S.bin      /tmp/firmware/BlackVue/System/upgrade/
cp /tmp/patch_DR900S.bin.sue  /tmp/firmware/BlackVue/System/upgrade/
```

### 6. Flash the Firmware

1. Format a microSD card as **FAT32**
   ```bash
   # Example (adjust device name!)
   sudo mkfs.fat -F 32 -n BLACKVUE /dev/sdX1
   ```
2. Mount the SD card and copy the firmware:
   ```bash
   cp -r /tmp/firmware/BlackVue /mnt/sdcard/
   ```
3. Safely eject the SD card
4. Insert into the dashcam
5. Power on the dashcam
6. Wait for the "System upgrade" voice prompt and the LED pattern indicating flashing
7. The dashcam will reboot automatically when done (~1-2 minutes)

### 7. Connect

After the dashcam boots normally:

1. Connect to the dashcam's WiFi AP
2. Run: `telnet 10.99.77.1 8023`
3. You should see a `#` root prompt

```
$ telnet 10.99.77.1 8023
Trying 10.99.77.1...
Connected to 10.99.77.1.
Escape character is '^]'.

/ #
/ # whoami
root
/ # uname -a
Linux (none) 3.18.20 #1 SMP Fri Feb 5 10:30:09 CST 2021 armv7l GNU/Linux
/ # cat /proc/cpuinfo
...
```

## Alternative Modifications

### Start telnetd only when a trigger file exists on SD card

More conservative approach — telnetd only starts if a specific file is present:

```sh
#!/bin/sh
if [ -f /app/sd/ENABLE_TELNET ]; then
    /usr/sbin/telnetd -l /bin/sh -p 8023
fi
```

To enable: `touch /path/to/sdcard/ENABLE_TELNET`
To disable: remove the file and reboot.

### Add SSH instead of Telnet

The stock firmware doesn't include an SSH server, but you could cross-compile `dropbear` for ARM and add it to the rootfs. This is more involved but provides encrypted connections.

### Enable the serial console without hardware access

The stock firmware already has auto-login root on the serial console (ttyS000 at 115200 baud). If you have physical access to the UART pins, no firmware modification is needed.

## Reverting to Stock Firmware

Simply flash the original unmodified firmware using the same SD card method. The stock `patch_DR900S.bin` and `patch_DR900S.bin.sue` will overwrite the modified rootfs.

## Troubleshooting

### Firmware update doesn't start
- Ensure the SD card is FAT32 with label `BLACKVUE`
- Verify the directory structure: `BlackVue/System/upgrade/` must exist
- Check that all `.sue` files are present and match their data files
- Try a different SD card (some cards aren't recognized)

### Telnet connection refused
- Ensure you're connected to the dashcam's WiFi AP (not your home network)
- Verify the IP: `ping 10.99.77.1`
- Check the port: `telnet 10.99.77.1 8023` (not port 23)
- WiFi might take 10-15 seconds to become available after boot

### Dashcam won't boot after flashing
- The modification only touches the rootfs — bootloader and kernel are unchanged
- If something went wrong, reflash with stock firmware
- In worst case, the serial console (ttyS000 @ 115200) provides boot diagnostics

### "version_miss" or "model_info_different" voice prompt
- The `version.bin` file must match the firmware being flashed
- Use the `version.bin` from the same firmware package
