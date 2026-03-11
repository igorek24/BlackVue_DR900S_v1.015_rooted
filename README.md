# BlackVue DR900S-2CH Firmware Analysis & Root Access

Reverse engineering documentation and rooting tools for the **BlackVue DR900S-2CH** dashcam, firmware version **1.015** (English).

## Quick Start — Root Access via WiFi AP

1. Copy the `BlackVue/` directory to a FAT32 microSD card
2. Insert the SD card into the dashcam and power on
3. Wait for the "System upgrade" voice prompt (~1-2 minutes)
4. After reboot, connect to the dashcam's WiFi AP
5. `telnet 10.99.77.1 8023` → root shell

See **[Rooting Guide](docs/rooting-guide.md)** for building the modified firmware from scratch.

## Repository Structure

```
├── README.md                  # This file
├── BlackVue/                  # Ready-to-flash modified firmware
│   ├── Config/
│   │   ├── config.ini         # Default configuration
│   │   └── version.bin        # Firmware version metadata
│   ├── Record/                # Empty (required by update process)
│   └── System/
│       ├── new_upgrade        # Flashing tool (unmodified)
│       ├── new_upgrade.sue    # Flashing tool checksum
│       └── upgrade/
│           ├── boot_DR900S      + .sue    # Bootloader (unmodified)
│           ├── uImage_DR900S    + .sue    # Kernel (unmodified)
│           ├── media_DR900S.bin + .sue    # Media app (unmodified)
│           ├── patch_DR900S.bin           # Root filesystem (MODIFIED)
│           └── patch_DR900S.bin.sue       # Regenerated checksum
├── docs/
│   ├── firmware-analysis.md   # Detailed firmware structure analysis
│   ├── hardware.md            # SoC, sensors, WiFi, storage, peripherals
│   ├── boot-sequence.md       # Init system, kernel modules, service startup
│   ├── sue-algorithm.md       # Reverse-engineered checksum algorithm
│   ├── rooting-guide.md       # Step-by-step firmware modification
│   └── security-findings.md   # Security audit with severity ratings
├── tools/
│   └── generate_sue.py        # .sue checksum generator for DR900S
└── patches/
    └── S95telnet              # The telnetd init script (the only change)
```

## What Was Modified

**One file added** to the stock root filesystem:

```
/etc/init.d/S95telnet
```

This 3-line shell script starts the stock BusyBox `telnetd` on port 8023 at boot. No other firmware component was modified. The `.sue` checksum was regenerated using the reverse-engineered algorithm.

## Key Findings Summary

| Finding | Details |
|---|---|
| **SoC** | HiSilicon Hi3559, dual-core ARM (ARMv5TE) + LiteOS co-processor |
| **Kernel** | Linux 3.18.20 |
| **Firmware signing** | None — custom CRC32 only (polynomial `0xC385B254`, model salt `900S2`) |
| **Root password** | MD5crypt with empty salt — trivially crackable |
| **Serial console** | Auto-login root on ttyS000 @ 115200 baud |
| **WiFi AP** | 10.99.77.1, Realtek RTL8821AU (5GHz) + RTL8188EU (2.4GHz) |
| **Web server** | Boa HTTP on port 80 — live video, VOD, upload CGI |
| **Upload CGI** | Accepts config, version.bin, and firmware uploads |
| **OpenSSL** | Ships with both 1.0.0 (EOL) and 1.1 |
| **glibc** | 2.20 (2014.11 build) |
| **Video** | UHD (4K) front + FHD rear, HiSilicon MPP |
| **LiteOS** | Co-processor runs HiSilicon LiteOS for ISP/media pipeline |
| **.sue format** | Little-endian (differs from DR750S which uses big-endian) |

## Differences from DR750S

| Aspect | DR750S | DR900S |
|---|---|---|
| Model string | `750S2` | `900S2` |
| .sue byte order | Big-endian | **Little-endian** |
| Video resolution | FHD front + FHD rear | **UHD (4K) front** + FHD rear |
| Rootfs size | ~29 MB compressed | ~35 MB compressed |
| Total files in rootfs | 1180 | 793 |
| Init scripts | 6 (S00-S90) | 7 (S00-S90, includes S02urandom) |
| LiteOS co-processor | Not visible | **Explicit /liteos/ directory** |
| HDMI output binaries | Not present | **fcam2hdmi, rcam2hdmi** (with debug symbols) |
| `do_system` helper | Not identified | **Present** — IPC command relay via `system()` |
| `new_upgrade` binary | Same 104,924 bytes | Same 104,924 bytes |
| Bootloader | Same U-Boot 2010.06 | Same U-Boot 2010.06 |
| Kernel | Same Linux 3.18.20 | Same Linux 3.18.20 |

## Documentation

- **[Firmware Analysis](docs/firmware-analysis.md)** — File formats, NAND layout, rootfs structure, config.ini, web server, cloud endpoints
- **[Hardware](docs/hardware.md)** — SoC, image sensors, WiFi, storage, USB gadget, GPIO, LiteOS
- **[Boot Sequence](docs/boot-sequence.md)** — Init system, kernel modules, service startup order
- **[SUE Algorithm](docs/sue-algorithm.md)** — Reverse-engineered checksum with disassembly evidence
- **[Rooting Guide](docs/rooting-guide.md)** — Step-by-step firmware modification instructions
- **[Security Findings](docs/security-findings.md)** — 11 security findings with severity ratings
- **[Web Server & API](docs/web-api.md)** — Boa HTTP server, CGI endpoints, cloud API, streaming protocols

## Disclaimer

This research is for **educational and authorized security testing purposes only**. Modifying device firmware may void your warranty. The security findings are documented to help the manufacturer improve their products. Always obtain proper authorization before modifying devices you do not own.
