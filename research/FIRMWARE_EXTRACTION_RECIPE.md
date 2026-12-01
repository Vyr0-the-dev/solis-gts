# QCY Watch GTS Firmware Extraction Recipe

## Overview
QCY Watch GTS firmware can be downloaded directly from QCY's API using a guest JWT token — no login required.

## Prerequisites
- Python with `requests` library
- Internet connection

## Step 1: Get Guest Token

```python
import requests

headers = {
    "User-Agent": "okhttp/4.9.0",
    "lang": "en",
    "country": "US",
    "sys_": "android",
    "app_version": "4.0.7_715",
}

r = requests.get("https://appcontent.qcy.com/user/touristMode", headers=headers)
data = r.json()
token = data["data"]["token"]
print(f"Token: {token}")
```

## Step 2: Query Firmware Version

```python
params = {
    "flagId": 21020,
    "modelId": 35572,    # QCY Watch GTS
    "type": 2,           # firmware type
    "currentVersion": "0.0.0.1",  # any valid version string
    "versionName": "Watch GTS",
}

headers["Authorization"] = f"Bearer {token}"
r = requests.get(
    "https://api.watch.qcy.com/public/getFirmwareVersion",
    params=params,
    headers=headers,
)
data = r.json()
fw_url = data["data"]["firmwareUrl"]
fw_version = data["data"]["currentVersion"]
print(f"Firmware URL: {fw_url}")
print(f"Version: {fw_version}")
```

## Step 3: Download Firmware

```python
r = requests.get(fw_url)
with open("firmware_downloaded.bin", "wb") as f:
    f.write(r.content)
print(f"Downloaded {len(r.content)} bytes")
```

## Known Firmware

| File | Size | MD5 |
|------|------|-----|
| `firmware_RH303LDV002985.bin` | 1,748,504 | `0b58f17019bd1c1d3a8fbfae20e6d0cc` |

## Product Catalog Entry
- `vendorId=35572` (product catalog entry for QCY Watch GTS)
- `flageId=21020`
- The catalog also has `vendorId=35569` (another GTS variant, no update available)

## Notes
- Token scope=8 (guest) is sufficient for firmware API — no user login needed
- API always returns version 002985 regardless of `currentVersion` parameter
- Build date: 2023/02/06
- Chip: Realtek RTL8773E
- SDK: UTE/Yucheng
