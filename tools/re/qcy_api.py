"""QCY API client for firmware download.
Tries to authenticate and download firmware from QCY servers.
"""
import requests
import json
import sys
import os

# Known endpoints from APK decompilation
WATCH_API = "https://api.watch.qcy.com/"
USER_API = "https://appcontent.qcy.com/"

# Our watch params (from product catalog)
VENDOR_ID = 35569   # also 35572
FLAGE_ID = 21020
WATCH_MODEL = "WA22GTSA"
DEVICE_NAME = "QCY Watch GTS-2810"

def try_guest_token():
    """Try the guest/tourist mode endpoint to get a token without login."""
    url = USER_API + "user/touristMode"
    print(f"[*] Trying guest token: GET {url}")
    try:
        r = requests.get(url, timeout=15, 
            headers={"User-Agent": "okhttp/4.9.0", "Connection": "close"})
        print(f"    Status: {r.status_code}")
        print(f"    Body: {r.text[:500]}")
        if r.status_code == 200:
            data = r.json()
            if "token" in data or "data" in data:
                return data
        return None
    except Exception as e:
        print(f"    Error: {e}")
        return None

def login_anonymous():
    """Try anonymous login endpoint if it exists."""
    urls = [
        USER_API + "user/anonymousLogin",
        USER_API + "user/guestLogin",
        USER_API + "user/tourist",
        USER_API + "user/touristLogin",
    ]
    for url in urls:
        print(f"[*] Trying: POST {url}")
        try:
            r = requests.post(url, timeout=15,
                headers={"User-Agent": "okhttp/4.9.0", "Content-Type": "application/json"},
                json={})
            print(f"    Status: {r.status_code}, Body: {r.text[:300]}")
            if r.status_code == 200:
                try:
                    data = r.json()
                    if "token" in data or "data" in data:
                        return data
                except: pass
        except Exception as e:
            print(f"    Error: {e}")
    return None

def check_firmware(token, vendor_id=VENDOR_ID, flage_id=FLAGE_ID, current_version="VP60"):
    """Check for firmware updates using the token."""
    url = WATCH_API + "public/getFirmwareVersion"
    params = {
        "flagId": flage_id,
        "modelId": vendor_id,
        "type": 2,
        "currentVersion": current_version,
        "versionName": DEVICE_NAME,
    }
    print(f"\n[*] Checking firmware: GET {url}")
    print(f"    Params: {params}")
    try:
        r = requests.get(url, params=params, timeout=15,
            headers={
                "User-Agent": "okhttp/4.9.0",
                "Authorization": f"Bearer {token}",
                "Connection": "close",
            })
        print(f"    Status: {r.status_code}")
        print(f"    Body: {r.text[:1000]}")
        if r.status_code == 200:
            return r.json()
        return None
    except Exception as e:
        print(f"    Error: {e}")
        return None

def check_firmware_noauth():
    """Try firmware check without token (various header tricks)."""
    url = WATCH_API + "public/getFirmwareVersion"
    params = {
        "flagId": FLAGE_ID,
        "modelId": VENDOR_ID,
        "type": 2,
        "currentVersion": "VP60",
        "versionName": DEVICE_NAME,
    }
    headers_list = [
        {"User-Agent": "okhttp/4.9.0"},
        {"User-Agent": "okhttp/4.9.0", "Authorization": "Bearer null"},
        {"User-Agent": "okhttp/4.9.0", "Authorization": "Bearer undefined"},
        {"User-Agent": "okhttp/4.9.0", "Authorization": ""},
        {"User-Agent": "okhttp/4.9.0", "X-Requested-With": "com.qcymall.googleearphonesetup"},
    ]
    for h in headers_list:
        print(f"\n[*] Trying no-auth with headers: {h}")
        try:
            r = requests.get(url, params=params, timeout=15, headers=h)
            print(f"    Status: {r.status_code}, Body: {r.text[:300]}")
        except Exception as e:
            print(f"    Error: {e}")

def check_firmware_post():
    """Try POST instead of GET for firmware check."""
    url = WATCH_API + "public/getFirmwareVersion"
    data = {
        "flagId": FLAGE_ID,
        "modelId": VENDOR_ID,
        "type": 2,
        "currentVersion": "VP60",
        "versionName": DEVICE_NAME,
    }
    print(f"\n[*] Trying POST: {url}")
    try:
        r = requests.post(url, json=data, timeout=15,
            headers={"User-Agent": "okhttp/4.9.0", "Content-Type": "application/json"})
        print(f"    Status: {r.status_code}, Body: {r.text[:500]}")
    except Exception as e:
        print(f"    Error: {e}")

def try_ute_api():
    """Try the vendor's (UTE Tech) firmware update API - this might be unauthenticated."""
    urls = [
        ("https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getBtVersionUpdate", 
         {"bt_version": "VP60", "type": "watch"}),
        ("https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getBtUIVersionUpdate",
         {"bt_version": "VP60", "type": "watch"}),
        ("https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getWatchs", {}),
        ("https://www.ute-tech.com.cn/ci-yc/index.php/api/client/getWatchZips", {}),
    ]
    for url, params in urls:
        print(f"\n[*] Trying UTE API: {url}")
        try:
            r = requests.get(url, params=params, timeout=15,
                headers={"User-Agent": "okhttp/4.9.0"})
            print(f"    Status: {r.status_code}, Body: {r.text[:500]}")
        except Exception as e:
            print(f"    Error: {e}")

def try_login_register():
    """Try app registration/login endpoints to get a token."""
    # Try creating a guest/quick account
    url = USER_API + "user/register/doRegister"
    payload = {
        "username": f"gts_dump_{hash(str(os.urandom(8)))}@temp.com",
        "password": "test123456",
        "type": "2",  # email
    }
    print(f"\n[*] Trying registration: POST {url}")
    try:
        r = requests.post(url, json=payload, timeout=15,
            headers={"User-Agent": "okhttp/4.9.0", "Content-Type": "application/json"})
        print(f"    Status: {r.status_code}, Body: {r.text[:500]}")
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"    Error: {e}")
    return None

def main():
    print("=" * 60)
    print("QCY API Firmware Extraction Tool")
    print("=" * 60)
    print(f"Watch: {DEVICE_NAME} ({WATCH_MODEL})")
    print(f"Vendor ID: {VENDOR_ID}, Flage ID: {FLAGE_ID}")
    print()

    # Step 1: Try guest/tourist token
    guest = try_guest_token()
    if guest:
        print(f"\n[+] Guest token obtained!")
        token = guest.get("token") or guest.get("data", {}).get("token", "")
        if token:
            print(f"    Token: {token[:50]}...")
            fw = check_firmware(token)
            if fw:
                save_firmware(fw)
            return
    
    # Step 2: Try anonymous login
    anon = login_anonymous()
    
    # Step 3: Try registration
    reg = try_login_register()
    if reg:
        token = reg.get("token") or reg.get("data", {}).get("token", "")
        if token:
            print(f"\n[+] Registration token: {token[:50]}...")
            fw = check_firmware(token)
            if fw:
                save_firmware(fw)
            return

    # Step 4: Try without auth (various methods)
    check_firmware_noauth()
    check_firmware_post()
    
    # Step 5: Try UTE vendor API
    try_ute_api()

def save_firmware(data):
    """Save firmware version data and download URL."""
    print(f"\n[+] Firmware data received!")
    print(json.dumps(data, indent=2))
    
    fw_url = None
    if isinstance(data, dict):
        fw_url = data.get("firmwareUrl") or data.get("data", {}).get("firmwareUrl", "")
    
    if fw_url:
        print(f"\n[+] Firmware URL: {fw_url}")
        print("[*] Downloading firmware...")
        try:
            r = requests.get(fw_url, timeout=120)
            if r.status_code == 200:
                fname = "downloaded_firmware.bin"
                with open(fname, 'wb') as f:
                    f.write(r.content)
                print(f"[+] Saved {len(r.content)} bytes to {fname}")
        except Exception as e:
            print(f"    Download error: {e}")

if __name__ == "__main__":
    main()
