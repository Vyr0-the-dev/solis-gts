> [!WARNING]
> **ARCHIVED / SUPERSEDED (2026-11-22):** Historical milestone tracker containing outdated chip/uRPC hypotheses. Use [README.md](../../README.md), [SPEC.md](../../SPEC.md), and [docs/HARDWARE_AND_PROTOCOL.md](../HARDWARE_AND_PROTOCOL.md) instead.

# Operation GTS — QCY Watch GTS (WA22GTSA) Master Plan v4

> **BÜYÜK GÜNCELLEME (v4):** Firmware QCY API'sinden guest token ile başarıyla indirildi!
> Chip: **Realtek RTL8773E** (RT-Thread/MicroPython değil!), SDK: **UTE/Yucheng**

---

## 0. Durum

| Alan        | Değer                                                       |
| ----------- | ----------------------------------------------------------- |
| Hedef cihaz | QCY Watch GTS, WA22GTSA                                     |
| Chip        | Realtek RTL8773E (BLE 5.3 SoC)                              |
| OS          | Realtek proprieter RTOS (RT-Thread değil!)                  |
| Firmware    | **İNDİRİLDİ** — `firmware_downloaded.bin` (1.7 MB)          |
| Versiyon    | RH303LDV002985 (build 2023/02/06)                           |
| SDK         | UTE/Yucheng (EastApex protokolü)                            |
| Guest Token | `https://appcontent.qcy.com/user/touristMode` → JWT scope=8 |

---

## 1. Başarılanlar ✅

- [x] Guest token ile QCY API auth
- [x] Firmware URL: `http://qcyimg.qcymall.com/watch_bin_c2d787dbc064147b5abf6788615d0e6a_1678243603980.bin`
- [x] Firmware indirme (1,748,504 bytes)
- [x] Chip/OS tespiti: Realtek RTL8773E
- [x] Eski RT-Thread/MicroPython hipotezi çürütüldü
- [x] OOB read vulnerability confirmed (watchface pic_start_addr)
- [x] Watchface upload çalışıyor (identity roundtrip)
- [x] BLE handshake (bind + time sync)
- [x] d0ff partition map dump
- [x] Kadran Studio X (Rust/Tauri) analizi
- [x] APK reverse engineering (jadx)

---

## 2. Sıradaki

### Öncelik 1: Firmware Reverse Engineering ✅

- [x] ARM Thumb code analizi — 869 bölge, 86.6KB kod
- [x] AVRCP müzik kontrol state machine bulundu (0x19096)
- [x] Müzik dispatch haritası: cmd2=play/pause, cmd3=next, cmd4=prev
- [x] **Ana dispatcher bulundu (0x18192)** — 3 katmanlı mimari
- [x] **Tüm çağrı zinciri haritalandı** — BLE → UI Dispatch → State Setter → Audio
- [x] Ghidra import hazır (base 0x00000000)
- [ ] LittleFS image'lerini extract et (compressed/encrypted)
- [ ] struct[4] function pointer hedefini bul (ses çıkış driver'ı)

### Öncelik 2: BLE Command Dispatch 🔴

- [x] AVRCP string'leri ve handler'ları lokasyonları
- [x] 3 katmanlı dispatch: UI(0x18192) → AVRCP(0x1911e) → Core(0x19096)
- [ ] Phone-side AVRCP opcode → internal cmd çevirisi
- [ ] BLE write callback → URPC dispatch mapping (ROM)

### Öncelik 3: Daha Yeni Firmware Tara

- API her zaman 002985 dönüyor — daha yeni versiyon yok
- OOB read vuln alternatif firmware dump yolu olabilir

### Öncelik 4: OOB Read Vulnerability Geliştirme

- pic_start_addr ile flash okuma çalışıyor
- Görüntü yakalama pipeline'ını iyileştir

---

## 3. Anahtar Dosyalar

| Dosya                           | Açıklama                                      |
| ------------------------------- | --------------------------------------------- |
| `firmware_downloaded.bin`       | İndirilen firmware (1.7 MB, RTL8773E)         |
| `tools/qcy_api.py`              | QCY API client (guest token + firmware check) |
| `tools/craft_oob_watchface.py`  | OOB read watchface payload generator          |
| `tools/sweep_oob.py`            | Batch OOB sweep (35 payloads)                 |
| `tools/watchface_studio.py`     | Watchface extract/build/upload                |
| `recon/en_prod_0.0.0.1.88.json` | QCY product catalog                           |
| `recon/logcat.txt`              | Telefon logcat dump                           |
