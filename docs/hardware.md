# Hardware Platform — BlackVue DR900S-2CH

## System-on-Chip

| Property | Value |
|---|---|
| **SoC** | HiSilicon Hi3559 |
| **Architecture** | ARM, dual-core (master + slave) |
| **ISA** | ARMv5TE (ARM926EJ-S — based on compiler flags) |
| **Endianness** | Little-endian |
| **Toolchain** | HiSilicon v600 GCC 4.9.4 (arm-hisiv600-linux-gnueabi) |
| **Kernel** | Linux 3.18.20 |
| **MMZ Base** | 0xBE100000 (31 MB reserved for media memory zone) |
| **Kernel Load** | 0x85008000 |

The Hi3559 is a dual-core design:
- **Master core** runs Linux + main_app (dashcam logic, WiFi, cloud, recording management)
- **Slave core** runs HiSilicon LiteOS with media_app (video encoding, ISP pipeline, sensor control)

Inter-processor communication uses HiSilicon's IPCM via `hi_ipcm.ko` and `net_ipcm.ko` kernel modules.

## LiteOS Co-Processor

The DR900S has an explicit `/liteos/` directory (not present in the DR750S), revealing the slave core configuration:

```
/liteos/
├── config.cfg          # ISP/streaming configuration
│   - Port 4321: PQ Control Server
│   - Port 2333: PQ Stream Server
│   - ISP enabled, 3A (Auto Focus/Iris/Exposure) enabled
│   - RamFS at pic/ directory
├── image/
│   ├── shading_1m.bin   # Lens shading calibration (1m focus)
│   ├── shading_2m.bin   # Lens shading calibration (2m focus)
│   ├── shading_8m.bin
│   ├── shading_12m.bin
│   └── shading_16m.bin
└── pic/                 # tmpfs mount (16 MB) for ISP frames
```

## Image Sensors

| Position | Sensor | Resolution | Evidence |
|---|---|---|---|
| Front | Sony (likely IMX) | UHD (4K / 3840x2160) | Referenced in main_app video mode strings |
| Rear | Sony IMX290 | FHD (1920x1080) | Referenced in media_app slave code |

The DR900S supports multiple video mode combinations:
- UHD-FHD (4K front + 1080p rear)
- UHD-OFF (4K front only)
- FHD-FHD (1080p front + 1080p rear)
- FHD-OFF (1080p front only)

### Video Capabilities
- HiSilicon MPP (Media Processing Platform) V1.0.0.0 B010
- H.264 and H.265 (HEVC) video codecs
- MP4 muxer/demuxer: HIBERRY MW Version 1.0.0
- Audio: MP3 encoding via libmp3lame
- WDR (Wide Dynamic Range) and HDR modes
- Scene auto-exposure with separate front/rear AE tables
- Sensor hot-plug detection for rear camera

### HDMI Output

The DR900S includes HDMI output capability (not present in DR750S):
- `fcam2hdmi` (180 KB) — Front camera to HDMI converter
- `rcam2hdmi` (180 KB) — Rear camera to HDMI converter
- Both binaries include debug symbols (not stripped)

## WiFi

Two WiFi interfaces:

| Interface | Chip | Driver | Band | Usage |
|---|---|---|---|---|
| `wlan0` | **Realtek RTL8821AU** | `8821au.ko` (2.1 MB) | 5 GHz / dual-band | WiFi AP mode |
| `wlan1` | **Realtek RTL8188EU** | `8188eu.ko` (1 MB) | 2.4 GHz | WiFi Station mode |

An additional `8814au.ko` driver is present for the Realtek RTL8814AU (802.11ac 3x3 MIMO), though it's unclear if this chip is present on all board revisions.

### WiFi AP Mode (wlan0)
- IP: **10.99.77.1**
- Managed by `hostapd` with config at `/tmp/rtl_hostapd.conf`
- WPA2-PSK authentication
- DHCP server: `udhcpd` (range 10.99.77.20–10.99.77.40, lease 10 days)
- Web server: Boa on port 80
- Startup script: `/res/System/do_ap.sh wlan0`
- Best channel selection via `/proc/net/rtl8821au/wlan0/best_channel`
- WiFi band configurable (2.4/5 GHz)

### WiFi Station Mode (wlan1)
- Managed by `wpa_supplicant` (drivers: nl80211 or wext)
- Used for BlackVue Cloud connectivity
- Supports up to 3 saved networks
- WiFi scanning via `iwlist wlan1 scan` (parsed by `do_iwlist.sh`)
- DHCP client: `udhcpc`
- Survey info via `/proc/net/rtl8821au/wlan1/survey_info`

### WiFi Event System
- Kernel module: `wifi_evt.ko`
- Device node: `/dev/wifi_evt` (major 250, minor 0)
- Loaded by `wifi_installer` binary
- Provides WiFi state change notifications to main_app

## Storage

### NAND Flash
- Controller: HiSilicon `himciv200` (via `himciv200.ko`)
- Block layer: `mmc_core.ko` + `mmc_block.ko`
- 4 MTD partitions — bootloader, kernel, media app, additional data
- NAND tools available: `flash_eraseall`, `nandwrite`, `nanddump`

### SD Card
- Device: `/dev/mmcblk0` (partition `/dev/mmcblk0p1`)
- Mount point: `/app/sd`
- Filesystem: FAT32 (label `BLACKVUE`, cluster size 128 sectors)
- Formatting: `mkfs.fat %s -n BLACKVUE -s 128`

### USB Gadget
Supports USB gadget modes for PC connectivity:
- **Mass Storage** (`g_mass_storage.ko`) — expose SD card as USB drive
- **RNDIS Network** (`usb_f_rndis.ko`, `u_ether.ko`) — USB ethernet adapter
- **Multi-function** (`g_multi.ko`) — combined mass storage + network
- **Serial** (`usb_f_acm.ko`, `u_serial.ko`) — USB serial port

## GPIO
- Driver: `hi_gpio.ko`
- Device: `/dev/hi_gpio`
- Used for: hardware version detection, LED control, button input, sensor hot-plug

## RTC (Real-Time Clock)
- Chip: **PCF8563** (NXP)
- Interface: I2C (bus 2, device `/dev/i2c-2`)
- Driver: `rtc-pcf8563.ko`
- Used for timekeeping when GPS is unavailable

## Peripherals

### LEDs
Multiple indicator LEDs controlled via GPIO:
- Recording LED, Normal mode LED, Parking mode LED, Rear LED, WiFi LED

### Audio
- Built-in speaker for voice prompts (14 languages)
- Microphone for audio recording
- Volume control (0-7 levels)
- HiSilicon Audio AI with VQE (Voice Quality Enhancement)

### G-Sensor (Accelerometer)
- 3-axis accelerometer for impact/event detection
- Separate sensitivity settings for normal driving and parking modes
- Triggers: event recording, harsh braking, sharp turns, acceleration events

### GPS
- Built-in GPS receiver
- Time synchronization from satellites
- Speed data (km/h and mph)
- Location data embedded in recordings
- Speed alert functionality
- NTP fallback: `ntp.kornet.net`

## Watchdog Timer
- Module: `hi3559_wdt.ko`
- Loaded in `/etc/profile` during boot
- Prevents system hangs by rebooting if main_app becomes unresponsive

## Compiler and Build Environment

```
Toolchain: HiSilicon_v600_20170615
Compiler: GCC 4.9.4 20150629 (prerelease)
Target: arm-hisiv600-linux-gnueabi
Arch flags: -march=armv5te -mcpu=arm926ej-s
Install path: /opt/hisi-linux/x86-arm/arm-hisiv600-linux/
glibc: 2.20-2014.11
Build host: /home/sjkim/sjkim/DR900S/trunk/references/dv_reference/product/hi3559/
```

The firmware was developed by Pittasoft (BlackVue manufacturer) using HiSilicon's official SDK and cross-compilation toolchain. The build path references a DR900S-specific trunk directory.
