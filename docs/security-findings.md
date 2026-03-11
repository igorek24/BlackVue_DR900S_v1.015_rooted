# Security Findings — BlackVue DR900S-2CH

## Summary

The BlackVue DR900S-2CH firmware (v1.015) contains several security weaknesses typical of embedded IoT devices. These findings are documented for educational purposes and to highlight areas where the manufacturer could improve security.

## Critical Findings

### 1. No Firmware Signing — Only CRC Integrity Check

**Severity:** Critical

The `.sue` integrity files use a **custom CRC32** (polynomial `0xC385B254`) with a model string salt (`900S2`). This is:
- **Not cryptographic** — CRC32 is a checksum, not a signature
- **Fully deterministic** — no secret key involved
- **Trivially reproducible** — anyone can generate valid `.sue` files

**Impact:** Arbitrary firmware modifications can be flashed to the device with valid checksums. A proper fix would require RSA or ECDSA signatures verified against a public key burned into the SoC's OTP memory.

### 2. Root Password — Weak MD5crypt Hash

**Severity:** High

```
root:$1$$qRPK7m23GJusamGpoGLby/:0:0::/root:/bin/sh
```

- Hash algorithm: MD5crypt (`$1$`)
- Salt: **empty** (the `$$` indicates no salt)
- This is a well-known hash — the password is trivially crackable
- MD5crypt is deprecated and considered insecure even with proper salts

**Impact:** If any service exposes a login prompt, the root password provides no meaningful protection.

### 3. Serial Console — Unauthenticated Root Auto-Login

**Severity:** High (requires physical access)

From `/etc/inittab`:
```
::respawn:/sbin/getty -L ttyS000 115200 vt100 -n root -I "Auto login as root ..."
```

- UART: `ttyS000` at **115200 baud**
- Flags: `-n root` = auto-login as root, no password prompt
- Anyone with physical access to the UART pins gets immediate root shell

**Impact:** Physical access to the PCB provides full system access.

### 4. WiFi AP Credentials in Plaintext

**Severity:** Medium

WiFi AP SSID and password stored in plaintext in `BlackVue/Config/config.ini` on the SD card:

```ini
[Wifi]
ap_ssid=BlackVue_XXXXXX
ap_pw=plaintext_password
```

Station WiFi credentials (for cloud connectivity) also in plaintext:
```ini
[Cloud]
sta_ssid=HomeRouter
sta_pw=router_password_in_plaintext
```

**Impact:** Anyone with access to the SD card can read WiFi credentials.

### 5. Obsolete OpenSSL

**Severity:** Medium

The firmware ships with **two versions** of OpenSSL:
- `libssl.so.1.0.0` / `libcrypto.so.1.0.0` — OpenSSL 1.0.0 (EOL 2015, numerous CVEs)
- `libssl.so.1.1` / `libcrypto.so.1.1` — OpenSSL 1.1

**Impact:** SSL/TLS connections may be vulnerable to known attacks depending on which library is used at runtime.

### 6. Obsolete glibc

**Severity:** Low-Medium

```
glibc 2.20 (2014.11 build)
```

glibc 2.20 was released in 2014 and contains known vulnerabilities including potential buffer overflows in DNS resolution and locale handling.

### 7. Web Server Without Authentication

**Severity:** Medium

The Boa HTTP server on port 80 serves:
- Live video stream (`blackvue_live.cgi`)
- Live telemetry data (`blackvue_livedata.cgi`)
- Video on demand (`blackvue_vod.cgi`)
- File upload endpoint (`upload.cgi`)
- SD card browsing via symlinks (`/Config/`, `/Record/`)

The `boa` binary supports HTTP Basic/Digest auth with credentials from `config.ini` (`web_id`/`web_pw`), but the default configuration has empty credentials.

**Impact:** Anyone connected to the WiFi AP can view live camera feeds, download recordings, and upload configuration files.

### 8. Upload CGI Accepts Firmware Updates

**Severity:** Medium

The `upload.cgi` endpoint accepts three file types:
- `config` → overwrites `Config/config.ini`
- `version` → overwrites `Config/version.bin`
- `fwupgrade` → writes `fwupgrade.tgz`

Combined with the lack of firmware signing, this could allow remote firmware modification via the WiFi AP.

### 9. Cloud Token Exposure

**Severity:** Low-Medium

Cloud authentication uses PSN (Product Serial Number) + DevToken:
```
[D -> S] Login(PSN[%s], DevToken[%s])
```

Tokens are transmitted over HTTPS but visible in debug logs and memory. Cloud endpoints include:
- `https://api.blackvuecloud.com/BCS/send_alarm.php`
- `https://api.blackvuecloud.com/BCS/fota_dstatus_update.php`
- `https://gateway.blackvuecloud.com/CloudSetting/UpdateCloudHTTPNotificationSetting`

Station passwords are logged in debug output:
```
Station PassWord 1 Diff [Server :%s | Device :%s]
```

### 10. Shell Command Injection Vectors

**Severity:** Low (requires WiFi AP access + specific config)

The `main_app` constructs shell commands with user-controlled data via the `do_system` IPC relay:
```c
iwconfig wlan1 essid %s    // station SSID passed to system()
rm -rf %s                  // path interpolation
cp %s %s                   // path interpolation
echo "%s" >> /res/System/CLD_FOTA_ID
```

The `do_system` binary receives commands via SysV message queues (`msgrcv`) and executes them with `system()`. If crafted data reaches `msgsnd` in main_app, arbitrary command execution is possible.

**Impact:** A crafted SSID in `config.ini` (via upload CGI or SD card) could execute arbitrary commands.

### 11. Alpha/Staging Cloud Endpoint in Production

**Severity:** Low

The production binary contains a staging cloud endpoint:
```
https://alpha-gateway.blackvuecloud.com/CloudSetting/UpdateCloudHTTPNotificationSetting
```

**Impact:** If the device ever connects to this endpoint, it could be redirected or manipulated via the staging infrastructure, which may have weaker security controls.

## Attack Surface Summary

| Vector | Access Required | Difficulty | Impact |
|---|---|---|---|
| Firmware modification via SD card | Physical (SD card) | Low | Full system compromise |
| Root shell via serial UART | Physical (PCB) | Low | Full system compromise |
| Root shell via telnetd (modified FW) | WiFi AP | Low | Full system compromise |
| Live video via web server | WiFi AP | Low | Privacy violation |
| Config upload via web server | WiFi AP | Low | Device reconfiguration |
| Firmware upload via web server | WiFi AP | Low | Full system compromise |
| WiFi credential theft | Physical (SD card) | Low | Network access |
| Shell injection via crafted SSID | WiFi AP + config upload | Medium | Command execution |
| Shell injection via do_system IPC | Code execution in main_app | High | Command execution |
| Cloud token interception | Network (HTTPS MitM) | High | Cloud account access |

## Recommendations for Manufacturer

1. **Implement firmware signing** with RSA/ECDSA and hardware-backed key storage
2. **Remove or protect serial console** — require authentication or disable in production
3. **Encrypt WiFi credentials** on the SD card
4. **Update OpenSSL and glibc** to current maintained versions
5. **Add authentication** to all web server endpoints (enforce non-empty defaults)
6. **Sanitize shell command inputs** — use `execv()` instead of `system()` with string interpolation
7. **Remove do_system relay** — direct `execv()` calls are safer than IPC message queues to `system()`
8. **Use bcrypt/scrypt** instead of MD5crypt for password hashing
9. **Enable HTTPS** on the local web server (even with a self-signed certificate)
10. **Disable unused services** — telnetd, ftpd, httpd (BusyBox) are present but typically unused
11. **Remove staging endpoints** from production binaries
12. **Strip debug symbols** from fcam2hdmi, rcam2hdmi, boa, and do_system binaries
13. **Don't log credentials** — remove station password diff messages from debug output
