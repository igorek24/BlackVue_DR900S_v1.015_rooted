# Firmware Analysis — BlackVue DR900S-2CH v1.015

## Firmware Package Structure

The firmware update is distributed as a directory tree placed on a FAT32 SD card:

```
BlackVue/
├── Config/
│   ├── config.ini              # Device configuration (80 settings)
│   └── version.bin             # Firmware version metadata
├── Record/                     # Empty (required by update process)
└── System/
    ├── new_upgrade             # Flashing tool (ARM ELF, 104,924 bytes)
    ├── new_upgrade.sue         # Flashing tool checksum (12 bytes)
    └── upgrade/
        ├── boot_DR900S         # Bootloader (277,912 bytes)
        ├── boot_DR900S.sue
        ├── uImage_DR900S       # Linux kernel (2,822,972 bytes)
        ├── uImage_DR900S.sue
        ├── media_DR900S.bin    # Media app for slave core (2,749,746 bytes)
        ├── media_DR900S.bin.sue
        ├── patch_DR900S.bin    # Root filesystem (35,576,393 bytes compressed)
        └── patch_DR900S.bin.sue
```

## Firmware Components

### version.bin

INI-format metadata:

```ini
[firmware]
version = 1.015
model = 900S2
language = English
[config]
version = 1.071
```

The `model = 900S2` string is used as the salt in .sue checksum computation.

### new_upgrade — Flashing Tool

| Property | Value |
|---|---|
| Format | ELF 32-bit LSB, ARM EABI5 |
| Size | 104,924 bytes |
| Linkage | Dynamically linked, interpreter /lib/ld-linux.so.3 |
| Stripped | Yes |

Identical binary to the DR750S new_upgrade. Validates .sue checksums for all firmware components, then flashes them to NAND partitions using `flash_eraseall` and `nandwrite`.

### boot_DR900S — Bootloader

| Property | Value |
|---|---|
| Format | ARM machine code (raw binary) |
| Size | 277,912 bytes |
| Type | U-Boot 2010.06 (HiSilicon fork) |
| Features | SPI NAND, DDR training, MMC support |

### uImage_DR900S — Linux Kernel

| Property | Value |
|---|---|
| Format | u-boot legacy uImage |
| Kernel | Linux 3.18.20 |
| Architecture | ARM |
| Compression | None (uncompressed) |
| Size | 2,822,972 bytes (2,822,908 payload) |
| Load address | 0x85008000 |
| Entry point | 0x85008000 |
| Build date | Fri Feb 5 01:30:09 2021 |

### media_DR900S.bin — Media Application

| Property | Value |
|---|---|
| Format | Custom header + gzip |
| Size | 2,749,746 bytes compressed |
| Header | `"f_)\x00PSu\x00gziphead"` (16 bytes) followed by standard gzip |

Runs on the slave core under HiSilicon's LiteOS. Handles video encoding/decoding via the HiSilicon MPP (Media Processing Platform). Contains ISP configuration for the image sensors.

### patch_DR900S.bin — Root Filesystem

| Property | Value |
|---|---|
| Format | gzip-compressed GNU tar archive |
| Compressed size | 35,576,393 bytes (~34 MB) |
| Uncompressed size | ~60 MB |
| Total files | 793 |
| Build date | Fri Nov 19 04:21:38 2021 |

## Root Filesystem Structure

```
/
├── app/
│   ├── bootapp                 # Boot init script (himm register writes)
│   └── sd/                     # SD card mount point
├── bin/
│   ├── busybox                 # BusyBox multi-call binary (859 KB)
│   └── [applets]               # Symlinks: sh, ls, cat, mount, etc.
├── dev/                        # Device nodes (populated at boot)
├── etc/
│   ├── passwd                  # root:$1$$qRPK7m23GJusamGpoGLby/
│   ├── inittab                 # BusyBox init config
│   ├── fstab                   # proc, sysfs, tmpfs
│   ├── profile                 # Shell startup — loads modules, starts main_app
│   ├── udhcpd.conf            # DHCP server config (10.99.77.20-40)
│   └── init.d/
│       ├── rcS                 # Main init script
│       ├── S00devs             # Device node creation
│       ├── S01udev             # Udev daemon
│       ├── S02urandom          # Random seed initialization
│       ├── S10mpp              # HiSilicon kernel module loading
│       ├── S80network          # Network configuration
│       └── S90hibernate        # Power state handler
├── fcam2hdmi                   # Front camera HDMI output (180 KB, NOT stripped)
├── rcam2hdmi                   # Rear camera HDMI output (180 KB, NOT stripped)
├── komod/                      # Kernel modules (47 .ko files)
│   ├── hi_osal.ko              # HiSilicon OS abstraction
│   ├── hi3559_base.ko          # SoC base
│   ├── hi3559_sys.ko           # SoC system
│   ├── hi3559_tde.ko           # 2D graphics engine
│   ├── hifb.ko                 # Framebuffer
│   ├── hi_gpio.ko              # GPIO
│   ├── hi3559_wdt.ko           # Watchdog timer
│   ├── mmc_core.ko             # MMC/SD core
│   ├── mmc_block.ko            # MMC block device
│   ├── himciv200.ko            # HiSilicon MMC controller
│   ├── 8188eu.ko               # Realtek RTL8188EU WiFi (1 MB)
│   ├── 8821au.ko               # Realtek RTL8821AU WiFi (2.1 MB)
│   ├── 8814au.ko               # Realtek RTL8814AU WiFi
│   ├── wifi_evt.ko             # WiFi event driver
│   ├── rtc-pcf8563.ko          # PCF8563 I2C RTC
│   ├── load_module             # Module loader script
│   └── [USB, tunnel, xfrm modules...]
├── lib/                        # Shared libraries (90 files)
│   ├── libc-2.20-2014.11.so    # glibc 2.20
│   ├── libcrypto.so.1.0.0      # OpenSSL 1.0.0 (1.5 MB)
│   ├── libcrypto.so.1.1        # OpenSSL 1.1 (1.8 MB)
│   ├── libssl.so.1.0.0         # OpenSSL 1.0.0 SSL
│   ├── libssl.so.1.1           # OpenSSL 1.1 SSL
│   ├── libcurl.so.4.5.0        # cURL (370 KB)
│   ├── libevent-2.1.so.6       # libevent (405 KB)
│   ├── libnl-3.so              # Netlink
│   └── libz.so.1.2.11          # zlib
├── liteos/                     # LiteOS co-processor files
│   ├── config.cfg              # ISP/streaming config
│   ├── image/                  # Sensor calibration data
│   │   └── shading_*.bin       # Lens shading tables
│   └── pic/                    # tmpfs mount for ISP
├── res/
│   ├── System/
│   │   ├── main_app            # Main application (4.2 MB, stripped)
│   │   ├── boa                 # Web server (342 KB, NOT stripped)
│   │   ├── do_system           # IPC command executor (9.8 KB, NOT stripped)
│   │   ├── do_ap.sh            # WiFi AP startup script
│   │   ├── do_iwlist.sh        # WiFi scanning script
│   │   ├── wifi_installer      # WiFi driver loader (11 KB)
│   │   ├── fat32chid.sh        # FAT32 partition type setter
│   │   ├── system_language     # "English"
│   │   └── www/
│   │       ├── index.html
│   │       ├── blackvue_live.cgi    # Live video streaming
│   │       ├── blackvue_livedata.cgi # Live GPS + G-sensor JSON
│   │       ├── blackvue_vod.cgi     # Video on demand
│   │       ├── upload.cgi           # File upload handler
│   │       ├── Config → /app/sd/BlackVue/Config
│   │       └── Record → /app/sd/BlackVue/Record
│   ├── default/
│   │   └── default_sd.tgz      # Default SD card archive
│   └── voices/                 # Voice prompts (14 languages)
│       └── [CHN|DUT|ENG|FIN|FRE|GER|IDN|ITA|JPN|NOR|POL|SPN|THA|VNM]/
│           └── WOMAN/*.wav
├── root/
│   ├── pm_callback             # Power management handler
│   └── .profile
├── sbin/
│   └── [BusyBox applets]       # init, getty, ifconfig, route, reboot, etc.
└── usr/
    ├── bin/                    # BusyBox applets
    └── sbin/
        ├── hostapd             # WiFi AP daemon (3.1 MB, NOT stripped)
        ├── hostapd_cli         # hostapd CLI
        ├── wpa_supplicant      # WiFi client
        ├── wpa_cli             # WPA CLI
        ├── wpa_passphrase      # WPA passphrase tool
        ├── iw                  # Modern WiFi config (583 KB)
        ├── iwconfig            # Legacy WiFi config
        ├── iwlist              # WiFi scan
        ├── fsck.fat            # FAT filesystem check
        ├── mkfs.fat            # FAT filesystem format
        ├── telnetd → busybox   # Telnet daemon (already present!)
        ├── ftpd → busybox      # FTP daemon
        ├── httpd → busybox     # BusyBox HTTP daemon
        ├── udhcpd → busybox    # DHCP server
        ├── crond → busybox     # Cron daemon
        └── dnsd → busybox      # DNS daemon
```

## Configuration File (config.ini)

80 settings across 5 sections:

### [Tab1] — Recording Settings (25 settings)
| Setting | Default | Description |
|---|---|---|
| ImageSetting | 0 | Resolution preset |
| VideoQuality | 0 | Video bitrate quality |
| NightVision | 1 | Night vision mode |
| VCodecType | 0 | Video codec (H.264/H.265) |
| HDR | 0 | High dynamic range |
| FrontRotate | 0 | Front camera rotation |
| RearRotate | 0 | Rear camera rotation |
| RecordTime | 1 | Recording segment length |
| AutoParking | 2 | Auto parking mode detection |
| VoiceRecord | 1 | Audio recording |
| LockEvent | 0 | Lock event files |
| GpsSync | 1 | GPS time synchronization |
| UseGpsInfo | 1 | Embed GPS data in recordings |

### [Tab2] — Sensor Settings (9 settings)
G-sensor sensitivity for normal driving (1-3) and parking mode (1-3), plus motion detection sensitivity and region masks.

### [Tab3] — LED, Voice & Alerts (24 settings)
LED indicators, voice prompt toggles per event type, volume (0-7), speed alerts, scheduled reboot, acceleration/braking/turn events.

### [Wifi] — WiFi Settings (5 settings)
| Setting | Default | Description |
|---|---|---|
| ap_ssid | (empty) | WiFi AP SSID |
| ap_pw | (empty) | WiFi AP password (plaintext) |
| onstart | 0 | WiFi on at boot |
| WifiSleepMode | 1 | WiFi sleep timer |
| WiFiBand | 0 | WiFi frequency band |

### [Cloud] — Cloud Settings (9 settings)
Cloud service toggle, up to 3 station WiFi credentials (all plaintext), cloud setting version.

## Web Server (Boa)

### CGI Endpoints

| Endpoint | Function |
|---|---|
| `blackvue_live.cgi` | Live video stream from camera |
| `blackvue_livedata.cgi` | Real-time GPS/G-sensor data as JSON |
| `blackvue_vod.cgi` | Browse and download recorded video files |
| `upload.cgi` | Upload files — accepts `config`, `version`, or `fwupgrade` types |

### Live Data Format

```json
{"GPS":{"LATITUDE":37.4056,"LONGITUDE":-122.0775}}
{"3G":{"FrontRear":1, ...}}
```

### Upload CGI File Types

| Type | Target Path |
|---|---|
| `config` | `/app/sd/BlackVue/Config/config.ini` |
| `version` | `/app/sd/BlackVue/Config/version.bin` |
| `fwupgrade` | `/app/sd/fwupgrade.tgz` |

### Authentication

Boa supports HTTP Basic and Digest authentication. Credentials are read from `config.ini` fields `web_id` and `web_pw`. Default configuration has empty credentials (no authentication).

### SD Card Symlinks

The web server exposes the SD card via symlinks in the www directory:
- `Config → /app/sd/BlackVue/Config`
- `Record → /app/sd/BlackVue/Record`

## Cloud Endpoints

```
https://api.blackvuecloud.com/BCS/send_alarm.php
https://api.blackvuecloud.com/BCS/fota_dstatus_update.php
https://gateway.blackvuecloud.com/CloudSetting/UpdateCloudHTTPNotificationSetting
https://alpha-gateway.blackvuecloud.com/CloudSetting/UpdateCloudHTTPNotificationSetting
```

Device login: `/device/device_login2.php?psn=<serial>&device_token=<token>`

Dynamic URL format: `https://%s.blackvuecloud.com/BCS/...`

## do_system — IPC Command Executor

A notable helper binary (`/res/System/do_system`, 9.8 KB, not stripped) acts as a relay between `main_app` and the shell. `main_app` sends commands via SysV message queues (`msgsnd`), and `do_system` receives them (`msgrcv`) and executes them with `system()`. This is the primary mechanism for `main_app` to run shell commands.

## Voice Prompts

14 languages supported: Chinese, Dutch, English, Finnish, French, German, Indonesian, Italian, Japanese, Norwegian, Polish, Spanish, Thai, Vietnamese.

All voice prompts are female (WOMAN directory) and include WiFi status, parking mode, recording events, system upgrade notifications, and error conditions.

## NAND Flash Layout

Same as DR750S — 4 MTD partitions:
- `mtd1` — Bootloader (boot_DR900S)
- `mtd2` — Kernel (uImage_DR900S)
- `mtd3` — Media app (media_DR900S.bin)
- Rootfs — patch_DR900S.bin (extracted to root filesystem area)
