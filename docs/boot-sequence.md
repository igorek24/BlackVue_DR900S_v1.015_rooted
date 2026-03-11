# Boot Sequence — BlackVue DR900S-2CH

## Overview

The DR900S uses a BusyBox init system with sequential init script execution. The boot process flows from U-Boot → Linux kernel → BusyBox init → init scripts → main application.

## U-Boot (Bootloader)

- **Version:** U-Boot 2010.06 (HiSilicon fork)
- **SPI NAND** boot with DDR training
- Loads `uImage` (Linux 3.18.20) to `0x85008000`
- Passes kernel command line with `ip=` network config and `hbtype=` power state

## Kernel

- **Linux 3.18.20** (ARMv5TE, Hi3559 SoC)
- Mounts root filesystem from NAND
- Starts BusyBox init via `/sbin/init`

## Init System

### `/etc/inittab`

```
::sysinit:/etc/init.d/rcS
::respawn:/sbin/getty -L ttyS000 115200 vt100 -n root -I "Auto login as root ..."
::restart:/sbin/init
::ctrlaltdel:/sbin/reboot
::shutdown:/bin/umount -a -r
::shutdown:/sbin/swapoff -a
```

### `/etc/fstab`

```
proc    /proc   proc    defaults    0   0
sysfs   /sys    sysfs   defaults    0   0
tmpfs   /dev    tmpfs   defaults    0   0
```

## Init Scripts (Execution Order)

### S00devs — Device Node Creation

```sh
mknod /dev/console c 5 1
mknod /dev/ttyAMA0 c 204 64
mknod /dev/ttyAMA1 c 204 65
mknod /dev/ttyS000 c 204 64
mknod /dev/null c 1 3
```

### S01udev — Device Manager

```sh
mkdir /dev/pts
mount -t devpts devpts /dev/pts
mkdir -p /dev/.udev
udevd --daemon
udevadm trigger
```

### S02urandom — Random Seed Initialization

Seeds `/dev/urandom` from `/etc/random-seed` for entropy. This script is present in the DR900S but not in the DR750S.

### S10mpp — HiSilicon Media Platform Modules

```sh
# Core SoC drivers
insmod hi_osal.ko
insmod hi3559_base.ko
insmod hi3559_sys.ko

# Graphics and display
insmod hi3559_tde.ko        # Two-Dimensional Engine
insmod hifb.ko              # Framebuffer (8100KB VRAM, PAL)

# GPIO and storage
insmod hi_gpio.ko
insmod mmc_core.ko
insmod mmc_block.ko
insmod himciv200.ko          # HiSilicon MMC controller

# Inter-processor communication
/komod/ipcm
```

**MMZ Configuration:** Media Memory Zone at `0xBE100000`, 31 MB.

### S80network — Network Configuration

Parses `ip=` parameter from `/proc/cmdline` (format: `ip=ipaddr:bootp:gateway:netmask:hostname:netdev:autoconf`). Always brings up loopback.

### S90hibernate — Power State Handler

Registers PM callback (`/root/pm_callback`). Checks for `hbtype=snap` in cmdline for snapshot hibernation.

### S95telnet — Telnet Server *(added by rooting mod)*

```sh
#!/bin/sh
/usr/sbin/telnetd -l /bin/sh -p 8023
```

The **only modification** to the stock firmware.

## Post-Init: rcS Tail

After all init scripts:
1. **`/komod/ipcm`** — Inter-Processor Communication Manager
2. **`sharefs &`** — Shared filesystem daemon (background)

## Main Application Startup (`/etc/profile`)

The shell profile runs additional setup and launches `main_app`:

```sh
insmod /komod/hi3559_wdt.ko          # Watchdog timer
mount -t tmpfs tmpfs /mnt/tmpdir     # Temp directory
mknod /dev/wifi_evt c 250 0          # WiFi event device
insmod /komod/wifi_evt.ko            # WiFi event driver
/res/System/wifi_installer           # Load WiFi drivers (8821au.ko)
ifconfig wlan0 up                    # Bring up AP interface
ifconfig wlan1 up                    # Bring up station interface
cd /res/System
./main_app &                         # Launch main application
```

## main_app Startup

Once running, `main_app` handles:

1. **SD card mount** — `/dev/mmcblk0p1` → `/app/sd` (FAT32)
2. **WiFi AP** — Generates `/tmp/rtl_hostapd.conf`, runs `do_ap.sh wlan0`:
   - Sets `wlan0` IP to 10.99.77.1
   - Starts `hostapd` (WPA2-PSK)
   - Starts `udhcpd` (DHCP: 10.99.77.20-40)
   - Starts `boa` web server (port 80)
3. **WiFi Station** — Connects `wlan1` via `wpa_supplicant` (if cloud enabled)
4. **LiteOS** — Mounts 16 MB tmpfs at `/liteos/pic`, initializes ISP pipeline on slave core
5. **Recording** — Starts video capture via HiSilicon MPP
6. **Cloud** — Connects to `blackvuecloud.com` via HTTPS
7. **GPS** — Time sync, speed monitoring, location embedding

## Boot Sequence Diagram

```
Power On
  │
  ├─ U-Boot 2010.06
  │   ├─ DDR training
  │   ├─ SPI NAND init
  │   └─ Load uImage → 0x85008000
  │
  ├─ Linux 3.18.20
  │   ├─ ARM init
  │   ├─ Mount root from NAND
  │   └─ Start /sbin/init (BusyBox)
  │
  ├─ BusyBox init
  │   └─ ::sysinit:/etc/init.d/rcS
  │       ├─ mount -a (fstab)
  │       ├─ S00devs     → /dev nodes
  │       ├─ S01udev     → udev daemon
  │       ├─ S02urandom  → RNG seed
  │       ├─ S10mpp      → Hi3559 drivers + MMC
  │       ├─ S80network  → loopback + optional static IP
  │       ├─ S90hibernate → PM callback
  │       ├─ S95telnet   → telnetd :8023 (MOD)
  │       ├─ ipcm        → master↔slave IPC
  │       └─ sharefs &   → storage daemon
  │
  ├─ /etc/profile (triggered by getty)
  │   ├─ hi3559_wdt.ko  → watchdog
  │   ├─ wifi_evt.ko    → WiFi events
  │   ├─ wifi_installer → load 8821au.ko
  │   ├─ ifconfig wlan0/1 up
  │   └─ main_app &
  │
  ├─ main_app
  │   ├─ SD card mount (/app/sd)
  │   ├─ WiFi AP (wlan0, 10.99.77.1)
  │   │   ├─ hostapd (WPA2)
  │   │   ├─ udhcpd
  │   │   └─ Boa HTTP :80
  │   ├─ WiFi Station (wlan1, optional)
  │   ├─ LiteOS init (slave core ISP)
  │   ├─ Recording start (UHD/FHD)
  │   ├─ GPS init
  │   └─ Cloud connect
  │
  └─ getty (serial console, ttyS000, 115200)
      └─ Auto-login root shell
```

## Timing

- U-Boot → kernel: ~2-3 seconds
- Kernel → init scripts complete: ~5-8 seconds
- WiFi AP available: ~10-15 seconds after power on
- Telnet available: immediately after WiFi AP is up
- Recording starts: ~15-20 seconds after power on
