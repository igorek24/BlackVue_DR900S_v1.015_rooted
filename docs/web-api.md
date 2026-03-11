# Web Server & API Reference — BlackVue DR900S-2CH

## Local Web Server (Boa)

### Configuration

The Boa HTTP server is launched when WiFi AP mode starts, via `do_ap.sh`:

```bash
$RUNPATH/boa -c $RUNPATH/www -f /tmp/boa.conf
```

`main_app` dynamically generates `/tmp/boa.conf` at runtime with these directives:

| Directive | Value |
|---|---|
| Port | 80 |
| User | root |
| Group | root |
| ServerName | DR900S |
| DocumentRoot | /res/System/www |
| DirectoryIndex | index.html |
| CGIPath | /res/System/www |
| ScriptAlias | /cgi-bin/ /res/System/www/ |
| MimeTypes | /etc/mime.types |
| AuthType | None (default) |
| AuthUserFile | /app/sd/BlackVue/Config/config.ini |
| ErrorLog | /var/log/error_log |
| AccessLog | /var/log/access_log |
| KeepAliveMax | 1000 |
| KeepAliveTimeout | 10 |
| DefaultType | text/plain |
| SinglePostLimit | 100000000 (100 MB) |
| AddType | application/x-httpd-cgi cgi |

**Note:** The boa binary identifies as `Server: DR750S-2CH` — the server identity string is hardcoded from the shared codebase and was not updated for the DR900S.

### Web Root Layout

```
/res/System/www/
├── index.html                          # "<html><body><H1>BlackVue</H1><br></body></html>"
├── blackvue_live.cgi                   # Live MJPEG video stream (14 KB)
├── blackvue_livedata.cgi               # Live GPS + G-sensor JSON (12 KB)
├── blackvue_vod.cgi                    # Video on demand file listing (10 KB)
├── upload.cgi                          # File upload handler (13 KB)
├── Config → /app/sd/BlackVue/Config    # Symlink to SD card
└── Record → /app/sd/BlackVue/Record    # Symlink to SD card
```

### Authentication

Boa supports HTTP Basic and Digest authentication. Credentials are read from `config.ini` fields `web_id` and `web_pw`. The default configuration ships with `AuthType None` (no authentication required).

When enabled:
- **Basic:** `WWW-Authenticate: Basic realm="..."`
- **Digest:** `WWW-Authenticate: Digest realm="..."`
- Password decryption: `DecryptPasswd` function in boa (passwords may be obfuscated in config.ini)
- Returns `401 Unauthorized` on failure

Internal functions: `ProcessBasicAuth`, `ProcessDigestAuth`, `SetAuthType`, `OpenAuthUserFile`, `WriteAuthHeader`

### HTTP Features

- HTTP/0.9, HTTP/1.0, HTTP/1.1
- Range requests (`206 Partial Content`, `Accept-Ranges: bytes`, `Content-Range: bytes`)
- Multipart byte ranges (`Content-Type: multipart/byteranges; boundary=THIS_STRING_SEPARATES`)
- Keep-Alive connections (max 1000, timeout 10s)
- Access control (allow/deny by IP)
- Virtual hosts
- CGI/1.1
- ConcealServerIdentity option

### Supported HTTP Status Codes

`200`, `200 OK-GUNZIP`, `204`, `206`, `301`, `302`, `304`, `400`, `401`, `403`, `404`, `411`, `412`, `414`, `416`, `500`, `501`, `502`, `503`, `505`

---

## CGI Endpoints

### GET /blackvue_live.cgi — Live Video Stream

Returns an MJPEG video stream from the front or rear camera.

**Parameters:**

| Parameter | Source | Values | Default |
|---|---|---|---|
| `direction` | Query string | `F` (front), `R` (rear) | Front |

**Response:**

```http
Content-Type: multipart/x-mixed-replace; boundary=--ptaboundary

--ptaboundary
Content-Type: Image/jpeg
Content-Length: <size>

<JPEG frame data>

--ptaboundary
Content-Type: Image/jpeg
...
```

**Error:** Returns `Status: 404 Not Found` with HTML body if the stream is unavailable.

**Implementation:** Reads JPEG frames from shared memory (shmget/shmat) populated by `main_app`. Calls `SetRearConnection` to activate the rear camera stream when `direction=R`.

**Example:**
```bash
# View front camera stream (UHD/4K)
curl http://10.99.77.1/cgi-bin/blackvue_live.cgi

# View rear camera stream (FHD)
curl http://10.99.77.1/cgi-bin/blackvue_live.cgi?direction=R

# Open in VLC
vlc http://10.99.77.1/cgi-bin/blackvue_live.cgi
```

---

### GET /blackvue_livedata.cgi — Live Sensor Data

Returns real-time GPS coordinates and G-sensor (accelerometer) readings as JSON.

**Response:**

```http
Content-Type: application/json
Content-Length: <size>
```

**JSON format (streaming, repeated):**
```json
{"GPS":{"LATITUDE":37.4056, "LONGITUDE":-122.0775}}
{"3G":{"FrontRear":0, "LeftRight":0, "UpperLower":0}}
```

In streaming mode uses `Content-Type: application/json; boundary=--ptaboundary`.

**Implementation:** Reads from shared memory populated by the GPS and accelerometer drivers.

**Example:**
```bash
curl http://10.99.77.1/cgi-bin/blackvue_livedata.cgi
```

---

### GET /blackvue_vod.cgi — Video On Demand File Listing

Lists recorded video files available for download from the SD card.

**Response:**

```http
Content-Type: text/html
```

**Body format:**
```
v:1.00
n:/Record/20211119_120000_NF.mp4,s:52428800
n:/Record/20211119_120000_NR.mp4,s:26214400
n:/Record/20211119_120100_NF.mp4,s:52428800
...
```

Each line: `n:<path>,s:<size_bytes>`

**Downloading files:**
```bash
# List available recordings
curl http://10.99.77.1/cgi-bin/blackvue_vod.cgi

# Download a specific recording
curl -O http://10.99.77.1/Record/20211119_120000_NF.mp4
```

**File naming convention:**
- `NF`/`NR` = Normal recording (Front/Rear)
- `EF`/`ER` = Event recording (Front/Rear)
- `PF`/`PR` = Parking recording (Front/Rear)
- `MF`/`MR` = Manual recording (Front/Rear)

---

### POST /upload.cgi — File Upload

Accepts file uploads for configuration, version metadata, or firmware.

**Request:**

```http
POST /cgi-bin/upload.cgi HTTP/1.1
Content-Type: multipart/form-data; boundary=<boundary>
```

**Form fields:**

| Field | Type | Values |
|---|---|---|
| `FileType` | select | `config`, `version`, `fwupgrade` |
| `FileData` | file | The file to upload |

**Upload targets:**

| FileType | Written To |
|---|---|
| `config` | `/app/sd/BlackVue/Config/config.ini` |
| `version` | `/app/sd/BlackVue/Config/version.bin` |
| `fwupgrade` | `/app/sd/fwupgrade.tgz` |

Calls `sync` after writing to flush to SD card.

**Example:**
```bash
# Upload a modified config
curl -F "FileType=config" -F "FileData=@config.ini" http://10.99.77.1/cgi-bin/upload.cgi

# Upload firmware (combined with lack of signing = remote root)
curl -F "FileType=fwupgrade" -F "FileData=@fwupgrade.tgz" http://10.99.77.1/cgi-bin/upload.cgi
```

---

### Direct File Access via Symlinks

The SD card contents are served directly by Boa through symlinks:

```bash
# Browse config files
curl http://10.99.77.1/Config/config.ini
curl http://10.99.77.1/Config/version.bin

# Browse and download recordings
curl http://10.99.77.1/Record/
```

---

## FOTA Local Protocol

The device supports a local command protocol (over WiFi direct) for device management:

| Command | Description |
|---|---|
| `GET_APLIST` | List available WiFi APs |
| `GET_FWVERSION` | Get firmware version |
| `GET_INFO` | Get device information |
| `GET_TIME` | Get current time |
| `SET_CONFIG` | Set configuration values |
| `SET_MANUAL_REC` | Toggle manual recording |
| `SET_SD_FORMAT` | Format SD card |
| `SET_TIME` | Set device time |
| `UPLOAD_FIRMWARE` | Upload firmware file |
| `REDY_UPGRADE` | Signal ready for firmware upgrade |
| `RESTART` | Restart the device |

Cloud FOTA downloads firmware to `/app/sd/fwupgrade.tgz`, extracts via `tar -zxvf /app/sd/fwupgrade.tgz -C /app/sd/BlackVue`, validates CRC, and reports progress via `/BCS/fota_dstatus_update.php`.

---

## Streaming Protocols

### HTTP MJPEG Streaming

- Via `/blackvue_live.cgi` (see above)
- Hisilicon HTTP Streaming Media Server (embedded)
- Stream URL pattern: `http://<ip>/livestream/<stream_id>`
- Stream name format: `livestream/%d%d`

### RTSP

Server: `Hisilicon RTSP Streaming Media Server/1.0.0`

**Methods:** OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN, SET_PARAMETER, GET_PARAMETER

**SDP:**
```
o=StreamingServer 3331435948 1116907222000 IN IP4 <ip>
```

**Video codecs:**
- H.264: `a=rtpmap:<pt> H264/90000`
- H.265/HEVC: `a=rtpmap:<pt> H265/90000`

**Audio codecs:**
- AAC: `a=rtpmap:<pt> MPEG4-GENERIC/<rate>/<channels>` with `a=fmtp:<pt> streamtype=5;profile-level-id=1;mode=AAC-hbr`
- G.726: `a=rtpmap:<pt> G726-<bitrate>/8000/<channels>`
- G.711: `a=rtpmap:<pt> PCMA/8000/<channels>` / `PCMU`

**Transport:**
- UDP: `Transport: RTP/AVP;unicast;client_port=<p>-<p>;server_port=<p>-<p>;ssrc=<id>;mode="PLAY"`
- TCP: `Transport: RTP/AVP/TCP;unicast;interleaved=<ch>-<ch>;ssrc=<id>;mode="PLAY"`

### RTMP (Cloud Streaming)

Used for live streaming and VOD via BlackVue Cloud (connects to `pitta.blackvuecloud.com`).

**Protocol variants:** rtmp, rtmps, rtmpe, rtmpt, rtmpte, rtmpts

**Client identification:** `Genuine Adobe Flash Player 001`

**NetStream commands:** Play, Publish, Pause, Seek, Stop, UnpublishNotify

**Events:**

| Event | Description |
|---|---|
| `RTMP_EVT_DO_PLAY` | Start live playback |
| `RTMP_EVT_DO_PUBLISH` | Start publishing stream |
| `RTMP_EVT_LIVEDIRECTION` | Switch front/rear camera |
| `RTMP_EVT_GET_GPS_DATA` | Retrieve GPS data |
| `RTMP_EVT_GET_VOD_FILE` | Request VOD file |
| `RTMP_EVT_GET_VOD_LIST` | List VOD files |
| `RTMP_EVT_UPLOAD_FILE` | Upload file to cloud |
| `RTMP_EVT_CLOUD_FOTA` | Cloud firmware update |

**Two-way audio:** Supported via `TWOWAY_AUDIO` module.

### Video Stream Types (Internal)

| Stream | Description |
|---|---|
| `VIDEO_STREAM_MAIN_F` | Front camera, main (UHD) |
| `VIDEO_STREAM_MAIN_R` | Rear camera, main (FHD) |
| `VIDEO_STREAM_SUB_F` | Front camera, sub/thumbnail |
| `VIDEO_STREAM_SUB_R` | Rear camera, sub/thumbnail |

---

## BlackVue Cloud API

All cloud communication uses HTTPS. The device authenticates with its PSN (Product Serial Number) and a device token.

### Cloud Hosts

| Host | Purpose |
|---|---|
| `api.blackvuecloud.com` | Primary REST API |
| `pitta.blackvuecloud.com` | RTMP streaming / file upload |
| `gateway.blackvuecloud.com` | Settings sync gateway |
| `alpha-gateway.blackvuecloud.com` | Staging/alpha gateway (left in production) |
| `%s.blackvuecloud.com` | Dynamic subdomain pattern |

### REST Endpoints

#### Device Login
```
POST /device/device_login2.php?psn=<PSN>&device_token=<token>
POST /device/device_login2.php?mac=<MAC>&device_token=<token>
```

Returns `bcsToken` and `secureToken` for subsequent API calls.

#### GPS Update
```
POST /device/device_gps_update2.php?psn=<PSN>&lat=<lat>&lon=<lon>&speed=<speed>&alt=<alt>&gps_time=<epoch>
```

#### Push Alarm
```
POST https://api.blackvuecloud.com/BCS/send_alarm.php
```

Request body:
```json
{
  "psn": "<PSN>",
  "device_token": "<token>",
  "event_type": "<type>",
  "param1": "<param>",
  "prev_event_type": "<prev_type>",
  "gps_time": <epoch>
}
```

#### FOTA Status Update
```
POST https://api.blackvuecloud.com/BCS/fota_dstatus_update.php

Body: psn=<PSN>&device_token=<token>&update_percentage=<pct>&fotaid=<id>
```

#### Driving Info Update
```
POST /BCS/driving_info_update.php
```

#### S3 File Upload
```
POST /device/s3_upload.php?psn=<PSN>
POST /pitta/fileupload?psn=<PSN>
```

#### Mode Change
```
POST /device/change_mode.php?psn=<PSN>
```

#### Cloud Settings Sync

**Upload settings:**
```
POST https://gateway.blackvuecloud.com/CloudSetting/UpdateCloudHTTPNotificationSetting
```

Request body:
```json
{
  "PSN": "<PSN>",
  "DeviceToken": "<token>",
  "SettingVersion": "<version>",
  "FirmwareLanguage": "<lang>",
  "FirmwareVersion": "<ver>",
  "CurrentDate": "YYYY-MM-DD HH:MM:SS",
  "CloudSettings": [
    {"section_name": "Tab1", "section_info": {...}},
    {"section_name": "Tab2", "section_info": {...}},
    {"section_name": "Tab3", "section_info": {...}},
    {"section_name": "Wifi", "section_info": {...}},
    {"section_name": "Cloud", "section_info": {...}}
  ]
}
```

#### Live Streaming
```
/live?psn=<PSN>&cur_ssid=<ssid>
```

### Cloud Event/Alarm Types

**Driving events:**
- `ALARM_EVENT` — driving impact
- `ALARM_SPEED` — speed alert
- `ALARM_ACCELERATION` — harsh acceleration
- `ALARM_HARSHBRAKING` — harsh braking
- `ALARM_SHARPTURN` — sharp turn
- `ALARM_MANUAL` — manual trigger

**Parking events:**
- `ALARM_PARK_EVENT` — parking impact
- `ALARM_PARK_MOTION` — parking motion detection
- `ALARM_PARK_IN` — entered parking mode
- `ALARM_PARK_OUT` — exited parking mode

**Geofence events:**
- `GEOFENCE_ENTERING`, `GEOFENCE_EXITING`, `GEOFENCE_PASSING`

**System events:**
- `ALARM_SETTING_SAVED`

### Recording File Types (Cloud Upload)

| Type | Description |
|---|---|
| `NORMAL_RECORDING_FILE` | Normal driving recording |
| `ACCELERATION_EVENT_FILE` | Acceleration event |
| `HARSHBRAKING_EVENT_FILE` | Harsh braking event |
| `MANUAL_EVENT_FILE` | Manual recording |
| `PARKING_EVENT_FILE` | Parking impact event |
| `PARKING_TIMELAPS_FILE` | Parking timelapse |
| `SEN_3G_EVENT_FILE` | G-sensor event (driving) |
| `SEN_3G_PARK_EVENT_FILE` | G-sensor event (parking) |
| `SHARPTURN_EVENT_FILE` | Sharp turn event |
| `SPEED_EVENT_FILE` | Speed event |

### JSON Response Formats

**File listing response (cloud):**
```json
{
  "resultcode": "<code>",
  "message": "Success",
  "filelist": [
    {"filename": "<name>", "current": <n>, "total": <n>, "type": "<type>"}
  ]
}
```

**Remove list response:**
```json
{
  "resultcode": "<code>",
  "message": "Success",
  "removelist": [
    {"filename": "<name>", "type": "<type>"}
  ]
}
```

**Device info embedded in MP4 copyright atom:**
```json
{"model":"DR900S-2CH","ver":1.015,"lang":"English","direct":1,"psn":"<PSN>","temp":25,"GPS":1}
```

---

## Network Configuration

### Ports

| Port | Service | Protocol |
|---|---|---|
| 80 | Boa HTTP server | TCP |
| Dynamic | RTSP server | TCP |
| Dynamic | HTTP streaming server | TCP |
| Dynamic | RTMP (cloud) | TCP |
| Dynamic | WAS (cloud) | TCP |
| Dynamic | Upload (cloud) | TCP |
| 443 | HTTPS (cloud API) | TCP |
| 4321 | PQ Control Server (LiteOS) | TCP |
| 2333 | PQ Stream Server (LiteOS) | TCP |

### DNS Servers (Hardcoded Fallbacks)

```
8.8.8.8
8.26.56.26
164.124.101.2
168.126.63.1
208.67.222.222
210.220.163.82
```

### WiFi AP Network

- Interface: `wlan0`
- IP: `10.99.77.1`
- DHCP range: `10.99.77.20` – `10.99.77.40`
- Lease time: 864000 seconds (~10 days)
- DNS: `8.8.8.8`
- Security: WPA2-PSK (CCMP)
- Authentication: `auth_alg=SHARED`

### Configuration Files

| Path | Purpose |
|---|---|
| `/app/sd/BlackVue/Config/config.ini` | Main device configuration |
| `/app/sd/BlackVue/Config/version.bin` | Firmware version info |
| `/app/sd/BlackVue/Config/defaultApInfo.conf` | Default AP settings |
| `/app/sd/cloud_number.csv` | Cloud account binding (PSN) |
| `/tmp/boa.conf` | Boa web server config (runtime generated) |
| `/tmp/rtl_hostapd.conf` | hostapd config (runtime generated) |
| `/tmp/wpa.conf` | WPA supplicant config (runtime generated) |
| `/tmp/s3_config.bin` | S3 upload configuration |
| `/res/cloud.conf` | Cloud server configuration |
| `/res/cloud_upload_list.conf` | Upload queue |
| `/res/System/old_noti_config.ini` | Notification config |

---

## do_system — IPC Command Relay

The DR900S includes a `do_system` binary (9.8 KB, not stripped, source: `do_system.c`) that acts as a shell command relay. `main_app` sends commands via SysV message queues (`msgsnd`), and `do_system` receives them with `msgrcv` and passes them to `system()`.

This is the primary mechanism by which `main_app` executes shell commands, including:
- `killall -9 hostapd`
- `killall -9 wpa_supplicant`
- `rm -rf %s`
- `cp %s %s`
- `echo "%s" >> /res/System/CLD_FOTA_ID`
- `mv /res/System/CLD_FOTA_START /res/System/%s`

**Security implication:** Any code path in `main_app` that reaches `msgsnd` with attacker-influenced data could achieve arbitrary command execution through this relay.
