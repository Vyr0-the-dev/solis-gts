# Operation GTS — Araştırma Günlüğü

> Bu dosya, projenin başından itibaren tüm bulguları, hipotez kırılmalarını ve dönüm noktalarını kaydeder. **Sonunda makale + video bu dosyadan üretilecek.** Her giriş tarih/aşama etiketli, kanıt-temelli.

---

## Entry 001 — Başlangıç hipotezi (T-0)
**Hedef:** QCY Watch GTS (WA22GTSA, V002985) için custom OTA pipeline.

**İlk varsayımlar (Master Plan v1):**
- SoC: JieLi JL7012 (Pi32v2)
- Protokol: JieLi RCSP, "pass" handshake (Quarkslab AC6958 bulgusuna göre)
- Şifreleme: 16-bit LFSR root key (0x170f / 0x980F)
- Paketleme: `.ufw` (`isd_download.exe` + `ufw_maker.exe`)
- Brick riski: Yüksek (UART recovery → IPX8 kaybı)

**Makale için not:** Bu varsayımlar GERÇEK DIŞI çıktı. Yanlışlama süreci makalenin "twist" omurgası olacak — okuyucu da bizimle birlikte hipotezleri yıkmalı.

---

## Entry 002 — APK ele geçirildi (T+1, Sprint 01 / T1)
**Aksiyon:** ADB ile QCY app `base.apk` çekildi.

```
Paket: com.qcymall.googleearphonesetup
APK boyut: 74,412,748 byte (74.4 MB)
SHA256: (kayıt: recon/qcy_apk/qcy_base.apk)
Cihaz: Samsung S20 FE / Android 13 (RF8TA115VVA)
```

**Sürpriz:** Tek `base.apk`, split APK yok. 74 MB tek parça için olağandışı büyük.

**Makale için not:** Boyut çok büyüktü çünkü içinde **tam bir Python sistemi** vardı. Bu detay görsel olarak zip yapı diyagramıyla anlatılmalı.

---

## Entry 003 — APK içeriği = MEGA REVEAL (T+1, hâlâ T1)
**Aksiyon:** APK = ZIP. .NET ZipFile ile açıldı.

**Bulgular (sürpriz seviyesi: 10/10):**

```
qcy_unzipped/
├── assets/
│   ├── python/
│   │   ├── urpc/        ← Micro RPC framework (RT-Thread!)
│   │   │   ├── src/urpc.py, urpc_utils.py, ffi.py
│   │   │   ├── services/
│   │   │   │   ├── file.py    (fs_read, fs_write, fs_continue_write, mkdir, lsdir, statdir, crc32, remove)
│   │   │   │   ├── fal.py     (FLASH ABSTRACTION LAYER!)
│   │   │   │   ├── sal.py     (Storage Abstraction Layer)
│   │   │   │   ├── sfud.py    (Serial Flash Universal Driver)
│   │   │   │   ├── shell.py   (komut yürütme!)
│   │   │   │   ├── device.py  (cihaz bilgisi)
│   │   │   │   ├── app.py     (app yönetimi)
│   │   │   │   ├── log.py     (log okuma)
│   │   │   │   └── httpclient.py
│   │   │   └── server/service_status_manage.py
│   │   ├── mcf/          ← Device-to-Device packet framing
│   │   ├── ubjson/       ← Universal Binary JSON
│   │   ├── wearable/     ← Cihaz uygulama mantığı
│   │   │   ├── boot/, ota/, dial/, files/, system_data.py, path.py
│   │   │   └── ota/      (V1Load, V2Load, CheckUpgrade, FALUpgrade, FileUpgrade, ...)
│   │   └── utils/
│   ├── dial/             ← Watch face .webp dosyaları
│   ├── DialCustom/       ← Custom dial framework
│   └── sounds/bootanim*.raw
├── eastapex_s8800_c8801.proto   ← BLE protobuf #1
├── eastapex_s8800_c8802.proto   ← BLE protobuf #2
├── eastapex_s8800_c8803.proto   ← BLE protobuf #3
├── eastapex_s8800_c8804.proto   ← BLE protobuf #4
└── eastapex_s8800_c9901.proto   ← BLE protobuf #5 (data history?)
```

**Kritik gözlemler:**
1. `Copyright (c) 2020, RT-Thread Development Team, Apache 2.0` — Cihaz JieLi DEĞİL, **RT-Thread + MicroPython** çalıştırıyor.
2. `.py` ve `.pyc` her ikisi de mevcut — **kaynak kodu açık**, decompile gerekmiyor.
3. `fal.py` doğrudan flash partition I/O sunuyor — **`.ufw` paketleme tamamen gereksiz**.

**Hipotez kırılmaları:**
| Eski varsayım | Gerçek |
|---|---|
| JieLi JL7012 SoC | RT-Thread destekli ARM Cortex-M / RISC-V (kesin SoC daha sonra) |
| Pi32v2 toolchain | Gerek yok, MicroPython modülleri kullanılıyor |
| `.ufw` + LFSR + ufw_maker | Düz dosya sistemi, partition-level RPC |
| RCSP "pass" handshake | uRPC `_link_up` + `_dev_info` + `_ping` sequence |
| BLE GATT custom | BLE service `0x8800`, char `0x8801` (eastapex protobuf) |
| Brick riski yüksek | Düşük — partition-bazlı yazım, RPC connection-level |

**Makale için not:** Bu entry "moment of truth" sahnesi. Yanlış hipotezleri sıralayan bir tablo + APK içinde Python klasörünü gören "wait, what?" reaksiyon kesiti video için ideal.

---

## Entry 004 — Protokol katmanları (T+1)
**Aksiyon:** `urpc.py` + `eastapex_s8800_c8801.proto` + `fal.py` okundu.

**Stack (aşağıdan yukarı):**
```
┌──────────────────────────────────────┐
│ Application: wearable.* modules      │  ← Python apps cihazda
├──────────────────────────────────────┤
│ Services: file, fal, sal, shell ...  │  ← uRPC services
├──────────────────────────────────────┤
│ uRPC: svc_register / exec_svc / ffi  │  ← Micro RPC core
├──────────────────────────────────────┤
│ MCF / D2D: packet framing            │  ← RT-Thread MCF middleware
├──────────────────────────────────────┤
│ BLE GATT: service 0x8800, char 8801+ │  ← Transport
└──────────────────────────────────────┘
```

**uRPC bağlantı sequence'i (urpc.py:78-83):**
```python
exec_ffi_func(daemon_id=1, "_link_up", need_ack=False, need_rsp=True, timeout=2, retry=1)
exec_svc(daemon_id, "_link_up2", json.dumps({"version": UDBD_SERVER_VER_NUM}), ...)
```
Üç sistem servisi her zaman izinli (henüz bağlanmadan): `_link_up`, `_ping`, `_dev_info`.

**uRPC paket formatı (`__gen_pkt`):**
```
payload = svc_name (utf8) + 0x00 + ver (1B) + input_bytes
```

**FFI çağrı sequence'i (fal.py:46-52 örneği):**
```python
fal_probe("download"):
  Arg(U8|ARRAY, "download\0").to_bytes()  →
  exec_ffi_func(daemon_id, "fal_partition_find", [arg]) →
  uRPC svc "ffi" çağrısı →
  D2D pkt → BLE write
```

**Eastapex protobuf** (`eastapex_s8800_c8801.proto`):
- 65 mesaj id (id=1 yanıt, id=2 generic read, id=3..65 spesifik komutlar)
- BLE üzerinden direkt protobuf serileştirme (bunun uRPC ile ilişkisi henüz net değil — paralel kanal mı yoksa uRPC üstünde mi?)
- Komut örnekleri: `ud8801_watch_info` (id=3), `ud8801_sync_time` (id=5), `ud8801_dev_ops` (id=12: factory reset/reboot/shutdown), `ud8801_watchface` (id=33), `ud8801_proj_settings` (id=44, 64 özellik flag'i)
- Bizim cihazda `proj_settings` 64 özelliğin hangileri açık → bu cihazın kapasitesini anlamak için altın

**Makale için not:** Bu mimari diyagramı + sequence diyagramı makalede kritik bir bölüm. RT-Thread'in açık kaynak olması da büyük artı (kaynak referansı: github.com/RT-Thread/rt-thread).

---

## Entry 005 — FAL servis = direkt flash erişimi (T+1)
**Aksiyon:** `fal.py` tam okundu.

**Sunulan operasyonlar:**
| Fonksiyon | İşlev | Tehlike |
|---|---|---|
| `fal_probe(name)` | Partition'ı isimle bul | Yok |
| `fal_read_data(part, addr, size)` | Ham byte oku | Yok — istediğimiz |
| `fal_read_file(...)` | Aynısı, dosyaya | Yok |
| `fal_write_data(part, addr, data)` | Ham byte yaz | YÜKSEK — yanlış partition = brick |
| `fal_write_file(part, addr, file_path)` | Yerel dosyayı yaz | YÜKSEK |
| `fal_erase(part, addr, size)` | Sektör sil | KRİTİK — boot partition silmek = ölüm |
| `fal_erase_data(...)` | Aynı, biraz farklı API | KRİTİK |
| `fal_crc32_calculate(part, addr, size)` | Doğrulama | Yok |
| `fal_write_local_file(file, part, offset)` | Cihazdaki yerel dosyayı partition'a yaz | YÜKSEK |

**Block size:** 512 byte (uRPC `block_size`). Daha büyük transferler chunk'lara bölünüyor.

**Strateji çıktısı:** Sprint 01'de **sadece read kullan**. Write/erase ancak FW dump tam alındıktan ve roundtrip identity testi geçtikten sonra.

**Makale için not:** "Why this is dangerous" sayfası — yanlış offset = bricklenmiş cihaz. Read-only mod ilk kademe.

---

## Entry 006 — Açık sorular (T+1, kapatılmamış)
1. **Cihaz gerçek SoC'si nedir?** RT-Thread destekli (Cortex-M veya RISC-V). `device.py` servisi sorgulanca öğrenilir, fakat fiziksel cihaz teardown'ı hâlâ kesin yanıt için tek yol.
2. **Eastapex protobuf vs uRPC:** İki ayrı BLE kanalı mı (8800/8801 = protobuf, başka char = uRPC)? Yoksa protobuf, uRPC üstüne wrap mı? `assets/python/wearable/` modüllerini takip edince anlaşılır.
3. **uRPC için authentication var mı?** `_link_up` herhangi bir secret/challenge-response içeriyor mu? `urpc.py:exec_link_up`'ı tetikleyen üst katmanı (mcf init, daemon kurulumu) okumamız lazım.
4. **Cihaz dinamik service registration mı kabul ediyor?** Eğer `svc_register` BLE üzerinden çağrılabilirse, **shell servisi üstünden custom Python kodu enjekte etmek** mümkün olabilir (Track B'nin nirvanası).
5. **Partition haritası:** Hangi partition'lar var? `bootloader`, `app`, `dial`, `download`, `params`, `factory`? `fal_probe` her partition adını bulur, ama isimleri önce öğrenmek gerek (`wearable/ota/FALUpgrade.py` muhtemelen bu listeyi sabitliyor).

---

## Entry 007 — Plan revizyonu (gelecek, T+1)
- PLAN.md → v3: RT-Thread/uRPC mimarisine göre yeniden
- SPRINT-01 → tamamen değişiyor:
  - T1 ✅ tamamlandı (APK çekildi, içerik analiz edildi)
  - T2 → "BLE HCI snoop" yerine **uRPC client implementasyonu** (kaynak kodu zaten elde, snoop sadece protobuf encoding'i doğrulamak için)
  - T3 → Python ortamı + protobuf compiler + bleak (Python BLE)
  - T4 → "stok .ufw indir" yerine **`fal_read` ile tüm partition'ları dump et**
  - T5, T6, T8 → SİLİNDİ (LFSR/ufw paketleme gereksiz)
  - T7 → "tek byte mod" → "tek partition byte modify"
  - T9 → "Flutter flasher" → MUHTEMELEN GEREK YOK; CLI Python aracı ilk versiyon için yeter
  - T10a/T10b → korunur (identity roundtrip → modified write)
  - T11 → korunur (rollback testi)

---

## Entry 008 — Shell Access ve Dosya Sistemi (T+1)
**Aksiyon:** `shell.py` ve `file.py` incelendi.

**Bulgular (Shell):**
- `shell.py` servisi üzerinden cihazın içindeki RT-Thread komut satırına (msh) doğrudan erişilebiliyor!
- `shell_exec(cmd)` fonksiyonu, gönderilen string komutunu `msh_exec` FFI çağrısı ile cihazda çalıştırıyor. 
- Bu durum, sisteme tam erişim (RCE - Remote Code Execution) anlamına geliyor. Saat, BLE üzerinden açık bir terminal sunuyor!

**Bulgular (Dosya Sistemi & OTA Mekaniği):**
- `file.py` servisi, uzak dosya sistemi üzerinde tam yetki veriyor: `fs_read`, `fs_write`, `fs_mkdir`, `fs_rename`, `fs_remove`, `fs_sha1`.
- Cihaza firmware yükleme işlemi (`FALUpgrade.py` ve `file.py` birlikte) aslında cihazın içine yeni dosyanın `fs_write` (veya parçalı `fs_continue_write`) ile aktarılıp, sonrasında `fal.py` üzerinden lokal dosyanın flash partition'a kopyalanmasından (`fal_write_local_file`) ibaret.
- Dosya transferlerinde `zlib` sıkıştırma desteği var, veriler chunk'lar halinde (genelde ~454 byte block size) gönderiliyor.

**Makale için not:** "Açık bir komut satırı mı? BLE üzerinden RCE mi?!" bölümü, bir güvenlik ve hacking makalesi/videosu için muazzam bir "wow" faktörü. Bir akıllı saatin sadece veri kabul etmekle kalmayıp, root shell benzeri bir yapı sunması anlatım için müthiş bir zirve.

---

## Entry 009 — The Protocol Decoded (T+1)
**Aksiyon:** 5 adet `eastapex` BLE Protobuf dosyası tam olarak analiz edildi.

**Bulgular (Protobuf Protokolü):**
- **BLE Kanalları:** Servis `0x8800`.
  - `0x8801`: Telefon → Saat (Ana komut kanalı)
  - `0x8802`: Saat → Telefon (Küçük veri kanalı)
  - `0x8803`: Saat → Telefon (Büyük veri kanalı - sağlık geçmişi)
  - `0x8804`: Telefon → Saat (Genişletilmiş komutlar)
  - `0x9900/0x9901`: OTA kanalı
- **Özellik Bayrakları (Feature Flags):** Saat 64 farklı özellik flag'ini (`proj_settings`) telefona bildiriyor. Bu sayede uygulamanın hangi özellikleri (ör. Stres takibi, SpO2) göstereceği belirleniyor.
- **Sağlık/Spor Desteği:** 185 farklı spor türü ve 78 farklı uygulamanın bildirim desteği var.
- **Güvenlik Zafiyetleri:** 
  - Eşleşme (Binding) sadece `user_id` string'ine dayanıyor, kriptografik challenge-response yok.
  - Bilek kilit parolası plaintext olarak iletiliyor (`id=65, pwd string`).
  - BLE üzerinden tek komutla ("ops=0") kullanıcı onaysız Factory Reset veya Reboot atılabiliyor!
  - OTA paketleri sadece CRC-16 ile doğrulanıyor, kriptografik imza (signature) yok.
  - Hata logları (`log_data`) dışarıya açık.

**Makale için not:** "Açık bir kitap gibi okunabilen protokol" teması çok uygun. Cihazın hiçbir şifreleme kullanmaması, "IoT cihazlarında güvenlik eksikliği" ana fikrini güçlendiriyor. İlgili detaylı analiz `eastapex_protocol.md` artifact'ine kaydedildi.

---

## Entry 010 — The Fake Protocol & Yucheng SDK Keşfi (T+2)
**Aksiyon:** Python BLE script'leri ile cihaza bağlanma ve Eastapex protokolünü (26 02 00 vb.) test etme denemeleri.

**Bulgular (Yepyeni Bir SDK):**
- Cihazla bağlantı kurup Eastapex protobuf komutlarını (`com.qcteam.bt`) gönderdiğimizde saat hiçbir tepki vermedi. Aksine `C6 FD` (Gelen Arama) komutu saatin ekranını "::::::" şeklinde glitche soktu.
- Analizi derinleştirdiğimizde, QCY uygulamasının içinde **birden fazla OEM SDK'sı** barındırdığını fark ettik. QCY Watch GTS aslında **Yucheng (UTE) SDK** (`com.yc.pedometer.sdk`) kullanıyordu!
- **Handshake Bypass:** Yucheng SDK, BLE bağlantısı kurulur kurulmaz katı bir handshake bekliyor.
  1. `33 01` (Ignore Bind) gönderilir. Saat `33 04 01` döner.
  2. `A3 [Yıl] [Ay] [Gün] [Saat] [Dakika] [Saniye] 00` ile zaman senkronizasyonu yapılır.
  - Bu iki adım yapılmadan saat tüm komutları reddediyor. Bunları gönderdiğimiz an saat tamamen açıldı ve tüm komutlarımıza cevap vermeye başladı!

**Bulgular (OTA Kadran Protokolü):**
- Kadran (Watch Face) yükleme sistemi `0x26` (38) komut seti üzerine kurulu.
- `26 02` ile cihaza yükleme başlatılıyor.
- Kadranın `.bin` dosyası `0x27` ön eki ve 16-bit sequence numarasıyla (`27 [Seq_H] [Seq_L] [Payload]`) 240 byte'lık chunklar halinde gönderiliyor.
- Her 4096 byte'ta saatten bir `26 03 04` ACK bekleniyor.
- `26 03 00` ile yükleme tamamlanıyor.

**Makale için not:** "Aha!" anı. QCY uygulamasının bir Frankenstein olduğu ve içinde birden fazla saat markasının kodunu taşıdığını keşfetmemiz harika bir twist.

---

## Entry 011 — İlk Kan: Orijinal Kadran Dosyasına Ulaşmak (T+2)
**Aksiyon:** ADB kullanılarak kullanıcının telefonunun hafızası tarandı.

**Bulgular:**
- QCY uygulamasının (`com.qcymall.googleearphonesetup`) `/sdcard/Android/data/.../files/` dizininde, sunucudan indirilmiş olan `.bin` formatında orijinal saat kadranları bulundu (`Minimalist.bin`, `Glorious Desert.bin` vb.).
- `Minimalist.bin` (361 KB) başarıyla PC'ye çekildi.
- Header analizi (`fd f2 50 01...`) ile dosyanın resim boyutlarını ve renk paletlerini içerdiği görüldü.
- Bu adım, kendi açık kaynak kadran tasarım (Watch Face Editor) projemizi başlatmamız için gereken son veri noktasıydı! Artık animasyonlu ve dinamik kadranlar üretmek için `.bin` yapısını çözebiliriz.

---

## Entry 012 — Kadran Studio X & Gerçek Cihaz Testleri (T+4, Sprint 03)
**Aksiyon:** `kadran-studio-x` projesi analiz edildi, Python BLE araçlarıyla gerçek cihaz üzerinde kapsamlı testler yapıldı.

### Arkaplan: Kadran Studio X
- Kadran Studio X, Tauri v2 + Rust + React ile yazılmış bir watchface IDE.
- Arkasında M10 planlama dokümanları (@plans/ klasörü) var: product vision, binary reverse engineering spec, BLE/OTA protocol, safety policy.
- Rust backend `btleplug` ile native BLE, Python sidecar yerine doğrudan Rust'ta OTA state machine implementasyonu.
- Kod durumu: M2 (binary parse/decompile), M4 (compile/CRC fix), M5 (inspector), M7 (OTA commands scaffolding) tamamlanmış.

### BLE Keşif Testleri (Gerçek Cihaz, 6 Haziran 2026 02:30+)

#### Cihaz Bilgileri (GATT Read)
```
Device Name:    QCY Watch GTS-2810
MAC:            78:02:B7:E1:28:10
Battery:        43% (GATT 2A19 üzerinden okundu)
Ekran:          240×280 LCD/IPS
BLE Chipset:    Actions/JieLi (vendor BLE)
```

#### GATT Servisleri (Full Map)
```
000055ff-... ──── Yucheng uRPC kanalı
  ├── 000033f1 → TX (Write, WriteWithoutResponse)
  └── 000033f2 → RX (Notify) ← ACK'ler buradan geliyor!

000056ff-... ──── Yucheng OTA kanalı
  ├── 000034f1 → TX (Write) ← OTA komutları + dial data buradan
  └── 000034f2 → RX (Notify)

000060ff-... ──── Goodix/FN-Link DFU (şifreli)
000061ff-... ──── Goodix/FN-Link DFU devamı
000002fd-... ──── Encrypted (şifreli) kanal → pairing gerektiriyor
  ├── 0000fd03 → Encrypted write
  └── 0000fd04 → Encrypted notify ✓ (subscription başarılı)
0000d0ff-... ──── Proprietery (10+ karakteristik)
6287-...    ──── Proprietery
0000180f-... ──── Battery Service → 2a19 (read)
00001800/1801 ─── Generic Access
```

#### OTA Handshake Testi (BAŞARILI)
```
TX → 33 01                  (Bind)
RX ← 33 04 01               ✓ Bind ACK
TX → A3 1A 06 06 02 2D 03 00 (Time sync)
RX ← A3 1A 06 06 02 2D 03 00 ✓ Echo ACK
TX → 26 02 00               (Start OTA / Version query?)
RX ← 26 02                  ✓ Start ACK
RX ← 26 03 04               ✓ Sector/Finish ACK
```

#### Pairing & Şifreleme Testi (BAŞARILI)
- Windows BLE pairing zaten var (cihaz önceden eşleştirilmiş).
- `fd04` encrypted karakteristiğine subscribe olma işlemi başarılı!
- Bu, uRPC için şifreli kanalın kullanılabileceği anlamına geliyor.

#### uRPC Denemeleri (KISMİ)
- Python uRPC client (bleak + MCF link layer) başarıyla bağlanıyor.
- OTA bind handshake tamam.
- MCF/D2D frame'ler watch'a gönderiliyor (`FC 00 1D 01 00 01 ...` prefix).
- Watch heartbeat (`E5 11 00 xx`) düzenli olarak geliyor.
- **FFI _link_up ve svc_dial_info çağrıları timeout alıyor** → watch'un uRPC daemon'ına dışarıdan (BLE üzerinden) erişim mümkün değil.
- Muhtemel sebep: uRPC yalnızca watch içi Python process'leri için (telefon tarafından install edilen APK Python modülleri watch'un içinde calisirken kullanılıyor).

#### Yeni Geliştirilen Python Test Araçları
| Araç | Amaç | Durum |
|------|------|-------|
| `test_read_device_info.py` | GATT read: name, appearance, battery | ✅ Çalışıyor |
| `test_device_info_full.py` | OTA handshake + full GATT device info | ✅ Çalışıyor |
| `test_urpc_readonly.py` | uRPC dial list + df + ls | ❌ Timeout (internal protocol) |
| `test_urpc_direct.py` | _dev_info FFI bypass denemesi | ❌ Timeout |

### APK Jadx Analizi (Sprint 03)
- **Main package:** `com.qcymall.earphonesetup`
- **BLE SDK:** `com.szabh.smable3` (SmaBle3) + `com.bestmafen.baseble`
- **DFU:** `com.szabh.androiddfu` (Goodix OTA)
- **Firmware:** `com.szabh.androidblesdk3.firmware` (custom firmware OTA protocol)
- Watch bu uygulama üzerinden firmware güncellemesi alıyor (Goodix DFU + OTA).
- Kadran yükleme ise Watchface Studio / DialManager protokolü üzerinden yapılıyor (Yucheng OTA komutları).

### Binary Format (M10 .bin)
```
24B Header:
  0-3:   SN (hex, e.g. "baf55001")
  4-7:   payload_size (LE u32) = file_size - 24
  8-11:  CRC32 (LE u32) of data[24:]
  12-13: width (LE u16, = 240)
  14-15: height (LE u16, = 280)
  16:    screen_type (0=LCD, 1=AMOLED)
  17:    has_bg (1)
  18:    is_valid (255)
  19-23: header_tail (e.g. "00ffffffff")

24B Entry:
  0-1:   type_id (LE u16)
  2-3:   width (LE u16)
  4-7:   pic_start_addr (LE u32, absolute file offset)
  8-9:   height (LE u16)
  10-11: x (LE u16)
  12-13: y (LE u16)
  14-15: animation_time (LE u16)
  16:    animation_cnt (byte)
  17-23: padding (zeros)

Pixel Data:
  - Big-endian RGB565, row-by-row, uncompressed
  - frame_size = width × height × 2
```

**Layer Type Registry** (kadran-studio-x plans/03'ten):
| ID | Anlam | Frame Sayısı |
|----|-------|------------|
| 1,2,3 | Analog ibre | 1 |
| 4 | Saat hanesi (HH) | 14 |
| 5 | Dakika hanesi (MM) | 14 |
| 8 | Pil seviyesi | 5-6 |
| 10 | Galeri önizleme | 1 |
| 11/13 | Ay/Gün | 14 |
| 14 | Ay-Gün ayracı | 1 |
| 15 | Haftanın günü | 14 |
| 16 | AM/PM | 4 |
| 17 | Arka plan | 1 |
| 19 | Adım sayısı | 14 |
| 20 | Hava durumu | 16 |
| 21 | Sıcaklık | 14 |
| 25 | Nabız | 14 |
| 30 | Kalori | 14 |
| 33 | Pil yüzdesi | 14 |
| 49 | Saat ayracı (:) | 1 |

**Not:** Entry'ler artan tür ID'sine göre sıralanmalı, aksi takdirde watch donabilir!

### Güvenlik & Sağlık Uyarıları (Güncellendi)
- [x] **fd04 encrypted kanal** pairing doğrulandı → uRPC potansiyel olarak bu kanal üzerinden denenebilir
- [x] **OTA Upload** sadece Bind + Time Sync sonrası çalışır
- [x] Watch sürekli heartbeat (`E5 11 00 xx`) gönderiyor → bağlantı canlılık kontrolü
- [x] Python `watchface_studio.py` PIL kurulumu tamam → artık extract/build/upload çalışır durumda
- [x] **Telefon Bluetooth'u kapatılmalı** yoksa watch PC'ye görünmez
- [ ] **Sıradaki: watchface upload test** (küçük bir .bin ile, slow mode açık)

### Bilinmeyenler / Gelecek Çalışma
1. uRPC'ye BLE üzerinden erişim neden çalışmıyor? → watch içinde ayrı bir process'te mi?
2. Kadran Studio X Rust BLE (`btleplug`) native connect/test edilebilir mi?
3. Goodix DFU kanalı (60ff/61ff) ne işe yarıyor? Firmware upgrade için mi?
4. Watch face `.bin` upload testi → gerçek cihazda dene, sonucu gör.
5. Python tools'daki `reboot_cmd` ve `msh_exec` test edilmemiş durumda → dikkatle yaklaş.

---

## Makale İskeleti (Taslak v0)

### Bölüm 1 — Açılış / Beklenti
"$25'lık bir akıllı saatin içinde tam bir Python OS olduğunu fark ettiğimde..."
- Hedef cihaz tanıtımı, fiyat, beklenen mimari (sıradan JieLi BT chip)
- Custom firmware projesi neden başladı

### Bölüm 2 — Yanlış Yola Sapış (İlk Hipotez)
- JieLi RCSP varsayımı, Quarkslab kanıtı, neden mantıklı görünüyordu
- Master Plan v1 + v2'nin özeti
- "Kontrolden önce inan, ama sonra doğrula" dersi

### Bölüm 3 — APK'nın İçinde Bulduğum Şey
- Tek base.apk, 74 MB → "neden bu kadar büyük?"
- ZIP açma → Python klasörü → uRPC keşfi
- RT-Thread copyright satırı: aydınlanma anı

### Bölüm 4 — Mimari ve Protokol Analizi
- Stack: BLE → MCF/D2D → uRPC → 9 servis → wearable apps
- Eastapex Protobuf: 5 kanallı, 65 komutlu ama sıfır kriptografiye sahip haberleşme kanalı.
- Güvenlik zafiyetleri: Plaintext şifreler, uzaktan factory reset, imzasız OTA.
- FAL servisi = flash power tool

### Bölüm 5 — Sıfırdan Custom Client
- Python `bleak` ile BLE bağlantısı
- MCF/D2D paket çerçeveleme
- uRPC `_link_up` sequence
- İlk başarılı `_dev_info` çağrısı (ekran görüntüsü)

### Bölüm 6 — Açık Shell ve RCE (Remote Code Execution)
- Sadece bir dosya yöneticisi değil, `shell.py` üzerinden çalışan canlı bir msh (Micro Shell) keşfi.
- Saatin komut satırına uzaktan komut gönderme (`shell_exec("ps")` vs).
- BLE üzerinden RCE'nin "wow" faktörü.

### Bölüm 7 — Firmware Dump
- `fal_probe` ile partition listesi
- `fal_read_data` ile ham flash okuma
- Sonuç: tüm partition'lar dosya olarak elde
- Tehlikeli alan: yazma operasyonları

### Bölüm 8 — Identity Roundtrip
- Stok partition'ı oku → aynısını geri yaz → cihaz hâlâ çalışıyor mu?
- Tek-cihaz disiplini

### Bölüm 9 — Custom Mod
- Watch face / lokalizasyon string mod (Track A)
- Sonuç ekranı

### Bölüm 10 — Sonuç
- Modern IoT cihazları beklediğinizden çok daha "computer-like" olabilir
- Açık kaynak RT-Thread + Python = saat aslında bir Linux gibi
- Sonraki adımlar: Track B, kendi servislerimizi register etmek

---

**Makale & video kaynak materyali çek listesi (her T tamamlandığında güncelle):**
- [x] APK ekran görüntüsü, klasör ağacı (Entry 003)
- [x] uRPC + FAL kaynak kodu alıntıları (Entry 004, 005)
- [x] Mimari stack diyagramı taslağı (Entry 004)
- [x] Shell / RCE bulgusu kod blokları (Entry 008)
- [x] Eastapex Protobuf analizi ve güvenlik zafiyetleri tablosu (Entry 009)
- [x] Yucheng SDK Handshake Bypass ve OTA Protokolü analizi (Entry 010)
- [x] Orijinal `.bin` saat kadranı dosyasının ADB ile elde edilmesi (Entry 011)
- [x] Gerçek cihaz BLE testleri: scan, GATT, handshake, pairing (Entry 012)
- [x] Kadran Studio X projesi analizi (Entry 012)
- [x] M10 binary format detaylandırması (Entry 012)
- [x] Python test tool'ları seti (Entry 012)
- [x] APK Jadx tersine mühendislik: BLE SDK katmanları (Entry 012)
- [x] İlk başarılı watchface upload testi (Entry 013)
- [x] Identity roundtrip CRC32 match (0x55B90569) (Entry 013)
- [x] Battery GATT service SAHTE okuma keşfi (Entry 013)
- [x] Proprietary d0ff/ffe0/fff4 partition map dump (Entry 013)
- [ ] BLE bağlantı + ilk başarılı `_link_up` log/screencast
- [ ] `msh_exec("ps")` çıktısının screencast'i
- [ ] `fal_probe` ile partition listesi ekran çıktısı
- [ ] Stok partition dump dosyaları (boyut tablosu)
- [ ] Custom mod görsel kanıtı (modifiye string ekran fotoğrafı)

---

## Entry 013 — Deep Service Exploration & First Watchface Upload (T+4, Sprint 03 devamı)
**Aksiyon:** Gerçek cihaz üzerinde kapsamlı GATT okuma, proprietary servislerin dump edilmesi, ve ilksuccessful watchface upload.

### Battery GATT Service SAHTE Okuma (KRİTİK BULGU)
GATT Battery Level (0x2A19)_characteristic'i her okumada **100%** dönüyor (5 kez ardarda okundu, hep 100). Ancak gerçek şarj **%36**!

**Anlamı:** Watch firmware'i GATT Battery Service'e sabit bir değer (`100 = 0x64`) yazıyor. Gerçek batarya durumu yalnızca uRPC `wearable.settings` veya proprietary kanal (`d0ff/ffe0`) üzerinden okunabilir.

**Makale için not:** "IoT cihazlarında GATT standardı neden ihlal edilir" tartışması için mükemmel örnek.

### Proprietary d0ff Service Full Dump
```
Service: 0000d0ff-3c17-d293-8e48-14fe2e4da212

ffd2: MAC Storage
  Hex: 7802b7e128107802b7e12810 (12 bytes)
  ASCII: x...(.x...(
  Analiz: Watch MAC adresi (78:02:B7:E1:28:10) iki kez tekrar edilmiş
  → Little-endian format: 78:02:B7:E1:28:10

fff1: Firmware/Hardware Info
  Hex: 0b011d00510100f70000000000 (13 bytes)
  Olası çözüm: Firmware versiyonu veya donanım revisyonu
  → Daha fazla analiz gerekiyor (byte-level interpretation)

ffe0: Partition Map / Memory Descriptor
  Hex (62 bytes): 000a902701000000912702301400932740102075
                  9427190100019527190100019727103d68009627
                  000000009827000000009c2702b018009d270260
  Pattern: Her entry `XX 27` prefix'li (0x27 = descriptor header?)
  Olası çözüm: Flash partition haritası (partition ID, base address, size)
  → "27" sabit prefix, önceki byte partition ID (90=boot?, 91-9d=app partitions?)
  → 3d6800 = 0x003d6800 = 4,024,320 bytes → ~3.84 MB (app partition boyutu?)
  → 6800 = 0x006800 = 26,624 bytes → ~26 KB (params partition?)

fff3: Simple Config
  Hex: 14 00 (2 bytes)
  → 0x0014 = 20 decimal. Muhtemelen partition sayısı veya descriptor count.

fff4: Detailed Partition Descriptors
  Hex (55 bytes): 09912700200000932700f01400942700000200
                  952700000600972700a00000962700200000
                  9827002003009c2700a001009d2700900200
  → ffe0 ile aynı partition descriptor formatında, farklı bir görünüm
```

### Watchface Upload Testi (İLK BAŞARILI!)
```
Adımlar:
1. Minimalist.bin extract → 38 PNG + watchface.json
2. watchface.json → watchface_studio.py build → minimalist_rebuilt.bin
3. CRC32 check: Stored=0x55B90569, Computed=0x55B90569 ✓ IDENTICAL
4. Upload: 361,472 bytes → 1,507 packets → 100% sectors ACK'd
5. Finish: 26 03 00 → 26 03 04 ACK → "Watchface successfully loaded and activated!"
6. Post-upload check: Watch is ALIVE, GATT reads work, battery still fake 100%
```

**Tehlike analizi:** Bu test tamamen güvenliydi — ayni dosyayı geri yüklüyoruz (identity roundtrip). Brick riski yok.

### 6287 Service
```
Service: 00006287-3c17-d293-8e48-14fe2e4da212
  Char 6387: write-without-response (DFU komutları için)
  Char 6487: notify + write (DFU yanıt kanalı)
→ Bu channel muhtemelen Goodix firmware update DFU kanalı
→ Okuma yapılamıyor, sadece write/notify var
```

### Encrypted FD Service
```
Service: 000002fd-3c17-d293-8e48-14fe2e4da212
  Char fd03: write-without-response + write (şifreli komut kanalı)
  Char fd04: notify (şifreli yanıt kanalı)
→ Pairing başarılı, subscribe çalışyor
→ MCF _ping gönderildi ama yanıt gelmedi
→ Bu kanal muhtemelen Yucheng SDK'nın kendi şifreli iletişim kanalı
```

### Makale için not (Entry 013)
Bu entry'nin en güçlü hikayesi: "Watch, GATT standart battery service'e yalan söylüyor ama proprietary kanallarda gerçeği saklıyor." Bu, IoT cihazlarında standardizasyon eksikliğinin ve proprietary lock-in'in somut bir kanıtı. identity roundtrip ise "cihaz bozulmadı" kanıtı olarak makalenin en gergin anlarından biri.

### Güvenlik & Sağlık Uyarıları (Güncellendi Entry 013)
- [x] **GATT Battery Service SAHTE** — 100% görünüyor ama gerçek 36%
- [x] **ffd2 = MAC storage** — cihaz bilgisi d0ff servisinde
- [x] **ffe0 = partition map** — flash haritası okunabiliyor (read-only)
- [x] **Watchface upload = başarılı** — identity roundtrip, brick riski yok
- [x] **fd04 encrypted kanal aktif** — pairing sonrası subscribe çalışıyor
- [x] **6287 = Goodix DFU** — firmware update kanalı (write-only)

---

## Entry 014 — Partition Map & Firmware Decode (T+4, Sprint 03 sonu)
**Aksiyon:** d0ff servisinden okunan ham verilerin detaylı decode'u.

### fff3 = Partition Count
```
Raw: 14 00
LE uint16: 20
→ Cihazda toplam 20 partition var (ama sadece 9'u d0ff servisinde gösteriliyor)
```

### fff4 = Partition Size Descriptors (detaylı)
Format: `[partition_id] [27] [4 byte LE size]`
Her biri 6 byte.

| Partition ID | Hex | Boyut (bytes) | Boyut (human) | Olası Ad |
|---|---|---|---|---|
| 91 | 0x91 | 0x00002000 | 8 KB | bootloader config / params |
| 93 | 0x93 | 0x0014f000 | 1.37 MB | app firmware (büyük partition) |
| 94 | 0x94 | 0x00020000 | 128 KB | app resources / font |
| 95 | 0x95 | 0x00060000 | 384 KB | dial resource |
| 97 | 0x97 | 0x0000a000 | 40 KB | params / settings |
| 96 | 0x96 | 0x00002000 | 8 KB | factory defaults |
| 98 | 0x98 | 0x00032000 | 200 KB | OTA staging area |
| 9c | 0x9c | 0x0001a000 | 104 KB | user data / downloaded dials |
| 9d | 0x9d | 0x00029000 | 164 KB | filesystem root |

**Toplam:** ~2.5 MB. (Kalan 11 partition muhtemelen bootloader, bootloader config, kernel, vb. sistem partition'ları)

### fff1 = Firmware/Hardware Info
```
Raw: 0b 01 1d 00 51 01 00 f7 00 00 00 00 00 (13 bytes)

Analiz:
  [0]  0x0B = 11  → Versiyon Major? veya hardware ID?
  [1]  0x01 = 1   → Versiyon Minor?
  [2]  0x1D = 29  → Build/patch?
  [4]  0x51 = 81  → Screen width (81×4=324? veya 81 piksel?)
  [7]  0xF7 = 247 → RAM boyutu (247×4KB = 988KB?)
  
  Olası firmware versiyonu: 11.1.29
  Olası hardware: build 81, RAM ~247 blocks
```

### ffe0 = Extended Partition Map (62 byte)
Format: `00 0a` (header: 10 partition) + her biri `[id] [27] [4 byte flags/addr]`
10 partition entry'si, her biri 6 byte.

### Makale için not (Entry 014)
"Watch'ın içinde 20 partition var ama uygulama sadece 9'unu gösteriyor" — bu, kapalı bir sistemdeki katmanlı güvenliğin bir örneği. Boot partition'lar ve sistem partition'ları gizli tutuluyor. firmware decode ise "cihazın beyni ne boyutta" sorusunu cevaplıyor: ~1.3MB'app + ~384KB dial + ~200KB OTA staging.

---

## Entry 015 — BLE Firmware Extraction Dead End (T+5, Sprint 03)
**Aksiyon:** Live test with corrected bind tool + MCF probe on all channels.

### Test Setup
- **Araç:** `bind_and_fal.py` (düzeltilmiş versiyon)
- **Düzeltmeler:**
  - TX: 34f1 (OTA) — eski kod 33f1 kullanıyordu
  - RX: sender.uuid ile tag belirleme — eski kod sender string sanıyordu
  - Bind: `33 01` — eski kod `33 02 01 <uid>` kullanıyordu
  - `response=False` — GATT write için doğru parametre

### Step 1 — Bind Workflow (BAŞARILI ✅)
| Komut | Yanıt | Anlamı |
|-------|-------|--------|
| `33 01` | `33 04 01` | Bind accepted |
| `A3 [ts]` | Echo ACK | Time sync accepted |
| `26 01` | `26 01 ff ff ff ff 00 f0 01 18 01 00 10 00 00 02 01 00 00 00` | Flash info (19B) |
| `AF AA` | `af aa 02 00 00 00 00 00 00 00 00 00 00 00 00 80 00 e4 f3 ff` | Capabilities |
| `BE 01` | `be 01 9a 60 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00` | Features |
| `44 0F` | `44 0f 01 01 00 04 56 50 36 30` | Firmware: **VP60** |
| `26 02 00` | `26 02` | Device version ACK |
| `26 03 00` | `26 03 01` | Battery (0x01=%1?) |

### Step 2 — MCF Probe (BAŞARISIZ ❌)
MCF/D2D `_ping`, `_dev_info`, `_link_up`, `fal_partition_find` denendi:
- **33f1 (uRPC)**: `_link_up` → `a2 3e 01` hata, diğerleri silent
- **34f1 (OTA)**: Tüm MCF silent
- **6101 (Data)**: Tüm MCF silent (önceki testlerden)
- **fd03 (Encrypted)**: Silent (önceki testlerden)

### Firmware Extraction Araştırması
Tüm BLE yolları tek tek analiz edildi ve hepsi çıkmaz:

| Yöntem | Neden çalışmaz |
|--------|---------------|
| **uRPC/MCF/D2D** | `_link_up` timeout — uRPC sadece watch içi process'ler için |
| **FAL partition read** | uRPC üstünden çalışır — aynı dead path |
| **File read (open/read_by_offset)** | uRPC FFI gerektirir — aynı dead path |
| **Eastapex 8800 debug mem read (id=35)** | uRPC üstünden çalışır — aynı dead path |
| **Goodix DFU (6287)** | Encrypted, sadece write — no response |
| **Encrypted fd03** | Bilinmeyen şifreleme anahtarları |
| **d0ff ffd1 write** | Hiçbir komut formatı data döndürmüyor |
| **Yucheng OTA 26-family** | Write-only protocol — read komutu yok |

### Kalan Opsiyonlar (Fiziksel)
1. **JTAG/SWD**: PCB test noktalarından flash okuma (IPX8 kırılır)
2. **SPI flash**: Harici flash chip varsa probelama
3. **UART boot console**: RT-Thread debug serial çıktısı
4. **Official firmware update interception**: QCY app'in download ettiği firmware dosyasını yakalama
5. **Başka cihazdan firmware**: Aynı SoC'li başka cihazın sızdırılmış firmware'i

### Önemli Dosya Değişiklikleri
- `tools/bind_and_fal.py` — Tamamen düzeltildi (TX/RX/bind/response)
- `tools/test_mcf_probe.py` — Yeni eklendi (MCF probe script, çalışmazsa silinecek)

---

## Entry 016 — Firmware QCY API'den Direkt İndirme (T+6, BÜYÜK BREAKTHROUGH)
**Aksiyon:** QCY API'sine guest token ile erişip firmware dosyasını indirme.

### Arkaplan
- Daha önce firmware API'si `https://api.watch.qcy.com/public/getFirmwareVersion` çağrıldığında 401 "Illegal access" dönüyordu.
- JWT token gerektiği düşünülüyordu ve APK'dan token çıkarma deneniyordu.
- Guest mode endpoint (`user/touristMode`) keşfedildi (HTTPApi.java:974)
- Guest mode hiçbir header olmadan çağrılınca 400 dönüyordu, doğru header'larla çağrılınca **200 + JWT token** döndü!

### Guest Token Alma
```python
# Gerekli headerlar:
headers = {
    'User-Agent': 'okhttp/4.9.0',  # veya 'Android-XT-Water-Phone'
    'lang': 'en',
    'country': 'US', 
    'sys_': 'android',
    'app_version': '4.0.7_715',
}
# GET https://appcontent.qcy.com/user/touristMode
# Response: {"code":200,"data":{"token":"23630864_eyJ0eXAiOiJ..."}}
```

### Firmware API Keşfi
- İlk denemede `vendorId=35569, flagId=21020` ile API 500 "Please check version" döndü
- İkinci denemede doğru vendorId **35572** kullanıldı:
  - `flagId=21020, modelId=35572, type=2, currentVersion=0.0.0.1, versionName=Watch GTS`
  - → **200 OK!** firmwareUrl döndü!

### İndirilen Firmware Bilgileri
| Özellik | Değer |
|---------|-------|
| **URL** | `http://qcyimg.qcymall.com/watch_bin_c2d787dbc064147b5abf6788615d0e6a_1678243603980.bin` |
| **Boyut** | 1,748,504 byte (1.7 MB) |
| **Chip** | Realtek RTL8773E |
| **Model** | RH303LD |
| **Versiyon** | 002985 (API'deki `currentVersion` alanı) |
| **Build** | 2023/02/06 |
| **SDK** | UTE/Yucheng (proprietary) |
| **OTA Format** | Realtek OTA paketi (header: 474df493) |
| **MD5** | 0b58f17019bd1c1d3a8fbfae20e6d0cc |
| **SHA256** | c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d |

### Kritik Düzeltmeler
1. **RT-Thread + MicroPython varsayımı YANLIŞTI.** Firmware'de RT-Thread, MicroPython, FreeRTOS, LVGL *hiçbiri* bulunamadı. Gerçek: **Realtek RTL8773E** proprieter RTOS + UTE GUI.
2. APK içindeki Python dosyaları (`assets/python/`) **watch firmware'inin değil**, telefon uygulamasının kendi iç işlemleri için.
3. Firmware `44 0F` komutundan gelen "VP60" string'i yanıltıcıydı — gerçek firmware versiyonu **"002985"**.
4. QCY ürün kataloğunda iki GTS girişi var: `vendorId=35569` (data:null, firmware yok) ve `vendorId=35572` (firmware linki döndü).

### Başarılanlar
- [x] Guest token ile QCY API'sine erişim (JWT scope=8)
- [x] Firmware URL'sinin başarıyla alınması
- [x] Firmware dosyasının indirilmesi (1.7 MB)
- [x] Chip/OS tespiti: Realtek RTL8773E
- [x] Eski RT-Thread/MicroPython hipotezinin çürütülmesi

### Kalan İşler / Yeni Yön
1. Firmware reverse engineering: partition yapısı, dosya sistemi (LittleFS), BLE stack
2. APK'daki `assets/python/` dosyalarının analizi (bunlar phone-side scripting)
3. OOB read vulnerability belki de firmware dump için alternatif yol olabilir (fiziksel erişim olmadan)
4. Daha yeni firmware versiyonu var mı kontrolü (currentVersion=002985 dışındaki versiyonlar)
5. Firmware'den özel stringlerin/BLE komutlarının çıkarılması

---

## Entry 017 — Music Control RE: AVRCP Passthrough State Machine Found (T+?)

**MUSIC CONTROL BULUNDU —** AVRCP passthrough state machine ve dispatch fonksiyonları ARM Thumb kodunda tespit edildi.

### AVRCP Passthrough State Machine

İki ana fonksiyon keşfedildi:

1. **Core handler @ `0x019096`** — state machine geçişlerini doğrular:
   ```
   ldrb r1, [r5, #0x10]    ; current state yükle
   cmp r1, r4               ; argümanla karşılaştır
   bne exit                 ; eşleşmezse çık
   cmp r1, #2 → handler_2
   cmp r1, #4 → handler_4
   cmp r1, #3 → handler_3
   ```

2. **State setter/dispatcher @ `0x01911e`** — yeni state atar ve dispatch eder:
   ```
   push {r3-r7, lr}
   ldr r5, [pc, #0x3c]      ; global struct pointer
   mov r4, r0               ; r4 = command argümanı
   strb r4, [r5, #0x10]     ; state = cmd
   cmp r4, #2 → play/pause handler
   cmp r4, #4 → prev handler
   cmp r4, #3 → next handler
   ```

### Dispatch Tablosu

| Cmd | Hex | Handler | Olası İşlev |
|-----|-----|---------|-------------|
| 2 | 0x02 | `0x02a668` | **PLAY/PAUSE** — audio func (0x190ms), 0x709ea, 0x70174, 0x7021c |
| 4 | 0x04 | `0x02a698` | **PREVIOUS** — audio func (0xC8ms), sonra 7021c reset |
| 3 | 0x03 | `0x02a6b0` | **NEXT** — flag +0x11b=1, +0x11c=0, call 0x6ffb8 |

### Notlar
- **Cmd 2 handler @ 0x2a668**: `r0=2, r1=0x190` ile function pointer call (blx r2, r2=[r0+4]), ardından 0x709ea, 0x70174 çağrıları. Bu PLAY/PAUSE toggle olabilir.
- **Cmd 4 handler @ 0x2a698**: `r0=7, r1=0xC8` ile function pointer call. Parametreler 0x190=400, 0xC8=200 (muhtemelen milisaniye).
- **Cmd 3 handler @ 0x2a6b0**: Sadece flag set + `0x6ffb8` çağrısı (daha basit, "next track" sinyali).
- **Global struct** `r5` at +0x10 state byte'ı, +0x1 ve +0x11b/+0x11c flagleri tutuyor.
- Bu cmd'ler (2,3,4) **standard AVRCP opcode'ları DEĞİL** (0x44=PLAY, 0x4B=NEXT vs). Bir çevrim katmanı olmalı (muhtemelen phone-side URPC → watch-side dispatch).

### Bulunamayanlar
- BLE GATT characteristic dispatch table (muhtemelen ROM'da)
- URPC service→method tablosu (watch-side handler registration)
- Telifon tarafındaki AVRCP opcode→internal cmd çevirisi

---

## Entry 018 — FULL MUSIC CONTROL CHAIN MAPPED (T+?)

**TAM ÇAĞRI ZİNCİRİ BULUNDU** — Python/capstone ile BL (Branch-and-Link) taraması sonucu tüm müzik kontrol katmanları haritalandı.

### 3 Katmanlı Müzik Kontrol Mimarisi

```
BLE GATT Write (0xFFF1)  ← Phone'dan gelen URPC paketi
    ↓
[ROM] BLE Write Callback → URPC Service Dispatch
    ↓
Katman 3: Yüksek Seviye UI Dispatch @ 0x18192
  switch(r0):
    1=STOP, 2=VOL+, 3=TRACK_INFO, 4=REPEAT_MODE
    5-7=EQ, 0xD=PLAY/PAUSE, 0xE/F=other
    ↓
Katman 2: AVRCP State Setter @ 0x1911e
  0=RESET, 1=STOP?, 2=PLAY/PAUSE, 3=NEXT, 4=PREV
    ↓
Katman 1: AVRCP Core Handler @ 0x19096
  State machine validator (current_state != arg → exit)
    ↓
Audio Subsystem (0x2a668, 0x2a6b0, 0x2a698)
  BLX r2 ile function pointer call (r0=cmd_id, r1=delay_ms)
```

### Ana Dispatcher @ 0x18192 (Yeni Keşif)

```
0x18192: push.w {r4-r11, lr}
0x18196: ldr.w sb, [pc, #0x250]     ; global struct
0x1819e: strb.w r0, [sb]             ; save cmd
0x181a2: cmp r0, #1 → beq 0x181ce   ; STOP
0x181a6: cmp r0, #2 → beq 0x181e8   ; VOL+
0x181aa: cmp r0, #3 → beq 0x181f0   ; TRACK INFO
0x181ae: cmp r0, #4 → beq 0x1820e   ; REPEAT MODE
0x181b2: cmp r0, #5 → beq 0x1821e   ; EQ SET
0x181b6: cmp r0, #0xd → beq 0x18272 ; PLAY/PAUSE
0x181ba: cmp r0, #0xe → beq 0x181c6 ; MODE
0x181be: cmp r0, #0xf → beq 0x1829c ; MODE
0x181c2: cmp r0, #0x10 → bne exit   ; MODE

; case 1 (STOP): flag→clear, r0=0 → state_setter(0)
0x181ce: strb.w r5, [sb, #0x54]
0x181d2: mov.w r0, #0
0x181d6: cbz r1, #0x181e2     ; if r1==0 goto core_handler(0)
0x181d8: bl #0x1911e          ; else state_setter(0)
0x181dc: bl #0x2a6d4          ; → 0x2a6d4 helper
0x181e2: bl #0x19096          ; core_handler(0)
```

Bu dispatcher'ın callers'ları:
- `0x18404`: STOP (r0=1, r1=1)
- `0x18470`: VOL+ (r0=4-5, r1=1)
- `0x18482`: MODE (r0=6-7, r1=1)
- `0x184c0`: TOGGLE (r0=0xF, r1=0/1)

### AVRCP State Setter Callers (Kaç farklı yerden çağrıldığı)

| Address | r0 (cmd) | Bağlam |
|---------|----------|--------|
| 0x013dfe | 2 | **PLAY/PAUSE** — `adr r0, "..."` + bl 0x2d392 (log) → movs r0, #2 → bl 0x1911e |
| 0x014cfa | 1 | **STOP?** — aynı desen |
| 0x0153c8 | 3 | **NEXT** — aynı desen |
| 0x0181d8 | 0 | **RESET** — dispatcher 0x18192 içinden (cbz r1 branch) |
| 0x01cf76 | 0 | **RESET** |
| 0x021880 | 0 | **RESET** |
| 0x02534c | 0 | **RESET** |
| 0x0253a2 | 0 | **RESET** |
| 0x0256b2 | 4 | **PREV** |
| 0x0383b6 | 0 | **RESET** (tail call b.w) |

### AVRCP Core Handler Callers

| Address | r0 (cmd) | Bağlam |
|---------|----------|--------|
| 0x013f9a | 2 | PLAY/PAUSE |
| 0x014c7c | 1 | STOP? |
| 0x015416 | 3 | NEXT |
| 0x0181e2 | 0 | dispatcher 0x18192 içinden |
| 0x0185a4 | 0 | |
| 0x01cf7e | 0 | |
| 0x025368 | 0 | |
| 0x025c56 | 4 | PREV |
| 0x03157e | 0 | |

### Komutlar ve Anlamları

**Katman 3 (UI Dispatch @ 0x18192):**
| ID | Anlam | Action |
|----|-------|--------|
| 1 | STOP | Clear flags → state_setter(0)/core_handler(0) |
| 2 | VOL+ | Struct clear + return 0x34 (52) |
| 3 | TRACK INFO | Update metadata (0x28bee, 0x28a98) |
| 4 | REPEAT MODE | Toggle repeat mode |
| 5 | EQ SET | Complex EQ computation |
| 0xD (13) | PLAY/PAUSE | Save state, volume/timeout logic |
| 0xE-0x10 | Other | Misc modes |

**Katman 2 (AVRCP Passthrough @ 0x1911e):**
| ID | AVRCP Karşılığı | Watch Action |
|----|-----------------|--------------|
| 0 | RESET | State machine sıfırla |
| 1 | STOP? | Muhtemelen STOP |
| 2 | PLAY/PAUSE | Kod 0x190ms=400 ile audio call |
| 3 | NEXT | Flag set + 0x6ffb8 signal |
| 4 | PREV | Kod 0xC8=200 ile audio call |

### Teknik Detay: Ses Sistemi Çağrısı

Cmd 2 (PLAY/PAUSE) handler @ 0x2a668:
```
ldr r0, [pc, #0x160]    ; global
subs r0, r0, #4         ; struct_ptr = global - 4
mov.w r1, #0x190         ; param = 400 (ms?)
ldr r0, [r0]            ; dereference
ldr r2, [r0, #4]        ; func_ptr = struct[4]
movs r0, #2              ; cmd_id = 2
blx r2                   ; → call func(r0=2, r1=400)
bl #0x709ea              ; audio chain init
bl #0x70174              ; audio chain step 2
bl #0x7021c              ; audio chain reset
```

### Bulgular
- Müzik kontrolü **3 katmanlı**: UI Dispatch → AVRCP State Setter → Core Handler
- Ses sistemi **function pointer** üzerinden çağrılıyor (struct[4] = ses çıkış fonksiyonu)
- Parametre 0x190=400 ve 0xC8=200 muhtemelen **milisaniye cinsinden bekleme süreleri** (AVRCP passthrough duration)
- Telefon tarafı AVRCP opcode'larını (0x44=PLAY, 0x4B=NEXT) internal cmd'lere (2,3,4) çeviriyor

### Kalan Bilinmeyenler
- BLE characteristic write → URPC dispatch arası (ROM'da)
- Katman 3 dispatch (0x18192) → Katman 2 (0x1911e) arası cmd dönüşüm tablosu
- struct[4]'teki function pointer nereyi işaret ediyor? (ses çıkış driver'ı)

