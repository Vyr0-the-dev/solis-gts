# Operation GTS — READ BEFORE START

**Proje:** QCY Watch GTS (WA22GTSA) tersine mühendislik
**Cihaz MAC:** `78:02:B7:E1:28:10`
**Chip:** Realtek RTL8773E (UTE/Yucheng SDK)
**Firmware:** ✅ İNDİRİLDİ — `firmware_downloaded.bin`

---

## Ne Yapıldı (Mevcut Durum)

| Test                                                  | Durum |
| ----------------------------------------------------- | ----- |
| APK reverse engineering (jadx)                        | ✅    |
| BLE bağlantı + GATT servis haritası                   | ✅    |
| OTA Handshake (Bind `33 01` + Time Sync)              | ✅    |
| Watchface upload (identity roundtrip)                 | ✅    |
| OOB read vulnerability (pic_start_addr)               | ✅    |
| d0ff partition map dump                               | ✅    |
| QCY API firmware download (guest token)               | ✅    |
| Chip/OS tespiti (RTL8773E, RT-Thread değil!)          | ✅    |
| AVRCP müzik kontrol state machine (0x19096)           | ✅    |
| Müzik dispatch: cmd2=play/pause, cmd3=next, cmd4=prev | ✅    |
| Ghidra import hazırlığı                               | ✅    |

---

## Firmware Bilgileri

| Özellik  | Değer                               |
| -------- | ----------------------------------- |
| Chip     | Realtek RTL8773E                    |
| Versiyon | RH303LDV002985                      |
| Build    | 2023/02/06                          |
| Boyut    | 1,748,504 bytes (1.7 MB)            |
| Format   | Realtek OTA paketi (474df493 magic) |
| SDK      | UTE/Yucheng (EastApex protokolü)    |
| MD5      | 0b58f17019bd1c1d3a8fbfae20e6d0cc    |

---

## API Anahtarları

| Endpoint                         | Token                  |
| -------------------------------- | ---------------------- |
| `appcontent.qcy.com` (user/auth) | Guest JWT scope=8      |
| `api.watch.qcy.com` (firmware)   | Guest JWT scope=8      |
| Guest token endpoint             | `GET user/touristMode` |

**Gerekli header'lar:**

```
User-Agent: okhttp/4.9.0
lang: en
country: US
sys_: android
app_version: 4.0.7_715
Authorization: Bearer <token>
```

**Firmware sorgulama:**

```
GET public/getFirmwareVersion
  ?flagId=21020
  &modelId=35572
  &type=2
  &currentVersion=002985
  &versionName=Watch GTS
```

---

## Araçlar (tools/)

| Araç                     | Ne İşe Yarar                                     |
| ------------------------ | ------------------------------------------------ |
| `qcy_api.py`             | QCY API client (guest token + firmware download) |
| `watchface_studio.py`    | Watchface extract/build/upload                   |
| `craft_oob_watchface.py` | OOB read payload generator                       |
| `sweep_oob.py`           | Batch OOB sweep generator                        |
| `bind_and_fal.py`        | BLE handshake + OTA bind                         |

---

## Firmware Extraction Yöntemi (Adım Adım)

1. **Guest token al:** `GET https://appcontent.qcy.com/user/touristMode`
   - Header: `User-Agent: okhttp/4.9.0`, `lang: en`, `country: US`, `sys_: android`, `app_version: 4.0.7_715`
   - Response: `{"data":{"token":"<JWT>"}}`
   - JWT scope=8 (guest yetkisi) firmware API'si için yeterli!

2. **Firmware sorgula:** `GET https://api.watch.qcy.com/public/getFirmwareVersion`
   - Query: `flagId=21020&modelId=35572&type=2&currentVersion=0.0.0.1&versionName=Watch GTS`
   - Header: Bearer token + yukarıdaki header'lar
   - Response: `{"data":{"firmwareUrl":"http://qcyimg.qcymall.com/watch_bin_<hash>_<timestamp>.bin"}}`

3. **Firmware indir:** URL'den direkt HTTP GET ile ~1.7 MB .bin dosyası

## Önemli Notlar

- **Eski RT-Thread/MicroPython varsayımı YANLIŞ.** Gerçek: Realtek RTL8773E proprieter RTOS
- APK içindeki Python dosyaları phone-side scripting, watch firmware'i değil
- `44 0F` komutundan gelen "VP60" yanıltıcı — gerçek versiyon "002985"
- UTE/Yucheng SDK EastApex protokolünü kullanıyor
- uRPC watch internal — BLE'den erişilemez
- FAL servisi BLE'ye açık değil
- **Daha yeni firmware yok** — API'deki en güncel versiyon 002985
- **Yedek:** `backup/firmware_RH303LDV002985_0b58f170.bin` + zip

## AVRCP Music Control (Güncel RE Bulgusu)

### 3 Katmanlı Mimarı

```
Katman 3: UI Dispatch @ 0x18192  (12 cmd: STOP, VOL+, TRACK, PLAY/PAUSE...)
Katman 2: State Setter @ 0x1911e (5 cmd: RESET, STOP, PLAY, NEXT, PREV)
Katman 1: Core Handler @ 0x19096 (state machine validator)
```

| Katman | Address | Cmd IDs       | Function                       |
| ------ | ------- | ------------- | ------------------------------ |
| UI     | 0x18192 | 1-7, 0xD-0x10 | Watch face UI button handler   |
| AVRCP  | 0x1911e | 0-4           | BLE passthrough state machine  |
| Core   | 0x19096 | 0-4           | State transition validator     |
| PLAY   | 0x2a668 | 2             | Audio call(400ms) + init chain |
| NEXT   | 0x2a6b0 | 3             | Flag set + signal 0x6ffb8      |
| PREV   | 0x2a698 | 4             | Audio call(200ms) + reset      |

Cmd mapping: Phone AVRCP opcode (0x44=PLAY, 0x4B=NEXT, 0x4C=PREV) → Phone translates to internal IDs (2,3,4) → sent via BLE URPC → watch dispatcher → audio subsystem.

## Ghidra Import

Import `firmware_downloaded.bin` as Raw Binary:

- Base: `0x00000000`, Arch: ARM v7-M Thumb
- Main code: 0x2CA0-0x096200
- More code: 0x120000-0x12BE00
- Entry points: 0x18192 (UI dispatch), 0x19096 (AVRCP core), 0x1911e (state setter)
