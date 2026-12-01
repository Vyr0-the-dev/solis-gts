# QCY Watch GTS Kadran Tasarım ve Geliştirme Rehberi

Bu rehber, QCY Watch GTS (ve benzeri Yucheng SDK tabanlı) akıllı saatleri için özel kadranlar tasarlarken ve derlerken uyulması gereken teknik standartları, dosya yapılarını ve donanımsal kuralları içerir.

---

## 1. Kadran İkili Dosya (Binary - `.bin`) Yapısı

Kadran dosyaları 24 baytlık bir genel başlık (header), ardından gelen 24 baytlık katman yapı tanımları (entries), `\x00\x00` ayırıcı baytı ve en son katmanların ham piksel verilerinden (pixel data) oluşur.

```
+---------------------------------------------------------+
| Genel Başlık (Header - 24 Bayt)                         |
+---------------------------------------------------------+
| Katman Tanımları (Entries - Her biri 24 Bayt)           |
| ...                                                     |
+---------------------------------------------------------+
| Ayırıcı Bayt (\x00\x00)                                 |
+---------------------------------------------------------+
| Ham Piksel Verileri (Sequential RGB565)                 |
+---------------------------------------------------------+
```

### 1.1. Genel Başlık (Header) Yapısı (24 Bayt)

Başlık, tüm kadranın temel özelliklerini tanımlar:

| Offset (Bayt) | Boyut (Bayt) | Tip | Açıklama |
|---|---|---|---|
| `0 - 3` | 4 | Hex | Seri Numarası (SN No, örn: `baf55001` veya `00000000`) |
| `4 - 7` | 4 | 32-bit LE | Payload Boyutu (Dosya boyutu - 24 baytlık header) |
| `8 - 11` | 4 | 32-bit LE | CRC32 Checksum (24. bayttan dosyanın sonuna kadar olan kısmın CRC32'si) |
| `12 - 13` | 2 | 16-bit LE | Ekran Genişliği (Piksel cinsinden, QCY Watch GTS için `240`) |
| `14 - 15` | 2 | 16-bit LE | Ekran Yükseklikleri (Piksel cinsinden, QCY Watch GTS için `280`) |
| `16` | 1 | Byte | Ekran Tipi (TFT/IPS için `0`, AMOLED için `1`) |
| `17` | 1 | Byte | Arka Plan Var mı? (Her zaman `1` / Aktif arka plan içerir) |
| `18` | 1 | Byte | Geçerlilik Baytı (Her zaman `255` veya `1`) |
| `19 - 23` | 5 | Padding | Kuyruk dolgusu (Örn: `00ffffffff`) |

### 1.2. Katman Tanım Bloğu (Entry) Yapısı (24 Bayt)

Her görsel bileşen (saat, tarih, adımlar, arka plan vb.) başlığın hemen ardından gelen 24 baytlık bir girdi ile tanımlanır:

| Offset (Bayt) | Boyut (Bayt) | Tip | Açıklama |
|---|---|---|---|
| `0 - 1` | 2 | 16-bit LE | Katman Tipi ID'si (Bkz. Bölüm 2) |
| `2 - 3` | 2 | 16-bit LE | Katman Genişliği (Bileşenin tek bir çerçevesinin piksel genişliği) |
| `4 - 7` | 4 | 32-bit LE | Piksel Başlangıç Adresi (Dosya başlangıcına göre mutlak offset) |
| `8 - 9` | 2 | 16-bit LE | Katman Yükseklikleri (Bileşenin tek bir çerçevesinin piksel yüksekliği) |
| `10 - 11` | 2 | 16-bit LE | Ekranda Yerleşim X Koordinatı |
| `12 - 13` | 2 | 16-bit LE | Ekranda Yerleşim Y Koordinatı |
| `14 - 15` | 2 | 16-bit LE | Animasyon Hızı (Milisaniye cinsinden, animasyonlu değilse `0`) |
| `16` | 1 | Byte | Animasyon Kare Sayısı (Toplam görsel kare sayısı, en az `1`) |
| `17 - 23` | 7 | Padding | `00000000000000` (Sıfır dolgusu) |

---

## 2. Donanımsal Kurallar ve Sınırlamalar

> [!IMPORTANT]
> ### 2.1. Katman Sıralama Kuralı (Ascending Sort Order)
> Saat firmware'inin kadranı başarılı bir şekilde okuyup ekrana çizebilmesi için, **katman tanımları (entries) katman tipi ID'sine göre küçükten büyüğe (artan sırada) sıralanmış olmalıdır**.
> Sıralanmamış bir katman dizilimi saatin kilitlenmesine, kadrandaki bazı ögelerin görünmemesine veya cihazın yeniden başlamasına neden olabilir.
> 
> *Doğru Sıralama Örneği:*
> `4` (Saat hanesi) < `5` (Dakika hanesi) < `10` (Önizleme) < `17` (Arka plan) < `49` (İki nokta ayırıcı)

### 2.2. Görüntü Kodlama Biçimi (RGB565)
- Tüm resimler **uncompressed 16-bit RGB565 Big-Endian** formatında paketlenir.
- Piksel başına 2 bayt harcanır. Satır satır (row-by-row) sırayla yazılır.
- Donanımsal kaydırma (1D hardware wrap-around shift) **kullanılmaz**. Resimler düz matris olarak paketlenmelidir.

---

## 3. Katman Tipi ID ve Görsel Sayı Haritalaması

Yucheng SDK'da her bileşenin atanmış bir ID'si ve bu bileşenin beklediği belirli sayıda görsel kare (frame) sayısı vardır.

### 3.1. Katman Tipleri

| ID (Desimal) | ID (Hex) | Katman Adı | Kare Sayısı | Açıklama |
|---|---|---|---|---|
| `1` | `0x0001` | Akrep (Hour Hand) | 1 | Analog saat ibresi. |
| `2` | `0x0002` | Yelkovan (Min Hand) | 1 | Analog saat ibresi. |
| `3` | `0x0003` | Saniye (Sec Hand) | 1 | Analog saat ibresi. |
| `4` | `0x0004` | Saat Hanesi (HH) | 14 | Dijital saat gösterimi için ilk 2 hane. |
| `5` | `0x0005` | Dakika Hanesi (MM) | 14 | Dijital dakika gösterimi için son 2 hane. |
| `8` | `0x0008` | Pil İkonu / Progress Bar | 5 veya 6 | Pil doluluk durumuna göre seçilen kare. |
| `10` | `0x000A` | Galeri Önizleme Resmi | 1 | QCY mobil uygulamasında görünen 240x280 tam ekran önizleme. |
| `11` | `0x000B` | Ay Basamağı (Month Num) | 14 | Tarih için ay değeri hanesi. |
| `13` | `0x000D` | Gün Basamağı (Day Num) | 14 | Tarih için gün değeri hanesi. |
| `14` | `0x000E` | Ay-Gün Ayracı | 1 | Tarih basamakları arasındaki nokta, çizgi vb. |
| `15` | `0x000F` | Haftanın Günü (Weekday) | 14 | Dil seçimine göre gün adı. |
| `16` | `0x0010` | AM/PM Göstergesi | 4 | Saat dilimi göstergesi (Örn: AM, PM). |
| `17` | `0x0011` | Aktif Arka Plan (Active BG) | 1 | Kadranın arkasında sürekli duran 240x280 görsel. |
| `19` | `0x0013` | Adım Sayısı (Steps) | 14 | Günlük adım sayısı basamakları. |
| `20` | `0x0014` | Hava Durumu İkonu | 16 | Duruma göre seçilen hava durumu görseli. |
| `21` | `0x0015` | Sıcaklık Derecesi (Temp) | 14 | Hava sıcaklığı değeri basamakları. |
| `22` | `0x0016` | Celsius Simgesi (°C) | 1 | Derece birimi. |
| `25` | `0x0019` | Nabız Sayısı (Heart Rate) | 14 | Anlık nabız basamakları. |
| `30` | `0x001E` | Kalori (Calories) | 14 | Yakılan kalori basamakları. |
| `33` | `0x0021` | Pil Yüzdesi Sayısı | 14 | Pilin yüzdesel basamakları. |
| `34` | `0x0022` | Yüzde Simgesi (%) | 1 | Pil birimi. |
| `49` | `0x0031` | Saat Ayracı (İki Nokta) | 1 | Dijital saat ortasındaki `:` karakteri. |

---

## 4. Özel Karakter ve Kare Eşleşmeleri (Frame Mappings)

### 4.1. Birleşik Karakter Kümesi (14 Kare)
Dijital sayılar ve metinlerden oluşan tüm katmanlar (Saat `4`, Dakika `5`, Ay `11`, Gün `13`, Adım `19`, Nabız `25`, Kalori `30`, Sıcaklık `21`, Pil Yüzdesi `33`) **tam olarak 14 kare** içermelidir. Bu karelerin indeks haritalaması şöyledir:

- **0:** Eksi İşareti (`-`)
- **1:** Ondalık Noktası (`.`)
- **2:** Bölü İşareti (`/`)
- **3:** Sıfır (`0`)
- **4:** Bir (`1`)
- **5:** İki (`2`)
- **6:** Üç (`3`)
- **7:** Dört (`4`)
- **8:** Beş (`5`)
- **9:** Altı (`6`)
- **10:** Yedi (`7`)
- **11:** Sekiz (`8`)
- **12:** Dokuz (`9`)
- **13:** İki Nokta Üst Üste (`:`)

### 4.2. Haftanın Günü (Weekday - 14 Kare)
Haftanın günü katmanı (`15` / `0x000F`), saatin sistem diline göre otomatik olarak gün adını göstermesi için 14 kareden oluşur:
- **0 - 6:** Çince / Yerelleştirilmiş Gün İkonları (Pazartesi'den Pazar'a)
- **7 - 13:** İngilizce Gün İkonları (Pazartesi'den Pazar'a: `MON`, `TUE`, `WED`, `THU`, `FRI`, `SAT`, `SUN`)

### 4.3. AM/PM İkonu (4 Kare)
12 saatlik zaman dilimi göstergesi (`16` / `0x0010`) hem dil hem durum için 4 kare barındırır:
- **0:** Çince AM (上午)
- **1:** Çince PM (下午)
- **2:** İngilizce AM
- **3:** İngilizce PM

### 4.4. Hava Durumu İkonu (16 Kare)
Hava durumu göstergesi (`20` / `0x0014`), Protobuf protokolünden gelen hava durum durumlarına göre eşleşen 16 kareden oluşur:
- **0:** Güneşli / Açık (Clear)
- **1:** Çok Bulutlu / Bulutlu (Cloudy)
- **2:** Kapalı / Kasvetli (Gloomy)
- **3:** Çiseleyen Yağmur (Drizzle)
- **4:** Sağanak Yağış (Moderate Rain)
- **5:** Gök Gürültülü Sağanak Yağış (Thunderstorm)
- **6:** Şiddetli Yağmur (Heavy Rain)
- **7:** Karla Karışık Yağmur (Sleet)
- **8:** Hafif Kar Yağışı (Light Snow)
- **9:** Orta Şiddette Kar Yağışı (Moderate Snow)
- **10:** Yoğun Kar Yağışı (Heavy Snow)
- **11:** Kasırga / Rüzgarlı (Typhoon)
- **12:** Tozlu (Dust)
- **13:** Kum Fırtınası (Sandstorm)
- **14:** Sisli (Fog)
- **15:** Puslu (Haze)

### 4.5. Pil Seviyesi (5 veya 6 Kare)
Pil seviyesi katmanı (`8` / `0x0008`) ya 5 kare ya da 6 kare kullanır:
- *5 Kare Haritalaması:* 0-20% (Kırmızı), 21-40% (Turuncu), 41-60% (Sarı), 61-80% (Açık Yeşil), 81-100% (Yeşil doluluk).
- *6 Kare Haritalaması:* Yukarıdaki 5 seviyeye ek olarak **6. kare (İndeks 5) aktif şarj olma** animasyonunu/ikonunu temsil eder.

---

## 5. Analog Saat Tasarım Kuralları

Analog kadran tasarlarken ibrelerin dönüş mekanizması tamamen donanımsaldır. Tasarımcıların şu kurallara uyması gerekir:

1. **Tam Simetri:** İbre görselleri (`type0001`, `type0002`, `type0003`) kendi dikey ve yatay akslarında ortalanmış olmalıdır.
2. **Rotasyon Ekseni:** Saat firmware'i, ibreyi **kendi görselinin tam merkez noktası** (`genişlik/2`, `yükseklik/2`) etrafında döndürür. Bu yüzden dönüş ekseni (mil yuvası) tam olarak PNG dosyasının merkezinde yer almalıdır.
3. **Başlangıç Yönü:** İbreler varsayılan olarak **tam yukarıyı (saat 12 yönünü)** gösterecek şekilde çizilmelidir.
4. **Ekrana Yerleşim:** İbre katmanlarının `pos_x` and `pos_y` koordinatları, ibrelerin ekran üzerindeki dönüş eksenini (saatin kadran merkezini, örn: `120, 140`) tanımlar. Tüm ibre katmanları aynı `(pos_x, pos_y)` koordinatına yerleştirilmelidir.
