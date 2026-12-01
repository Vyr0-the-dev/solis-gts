# QCY Kadran Designer

Windows arayüzünü başlatmak için:

```bat
Kadran Designer.bat
```

Bu dosya PySide6 ile native Windows masaüstü arayüzü açar.

Uygulama `tools/watchface_studio.py` çekirdeğini kullanır. Yani mevcut çözülmüş QCY Watch GTS formatı, RGB565 dönüşümü, 164 piksellik donanımsal kaydırma, `.bin` derleme ve BLE OTA yükleme akışı aynı kalır.

## Neler var?

- 240x280 canlı kadran önizlemesi.
- Katman listesi, katman kopyalama, sıralama ve silme.
- Görsel/frame importu.
- Saat, dakika, ayraç, pil, adım, tarih, kalp atışı, hava durumu ve serbest `type` kodu alanları.
- Seçili katmanı canvas üzerinde sürükleyerek konumlandırma.
- Text/icon frame üretimi.
- `watchface.json` açma/indirme.
- Yeni `.bin` build alma.
- BLE tarama ve saate yükleme.

## Not

Saatin canlı veriyi hangi frame setiyle göstereceğini firmware içindeki `type` kodu belirler. Bilinen QCY/Minimalist kodları ön tanımlı seçilebilir; bilinmeyen alanlar için `Serbest layer` seçip hex `type` kodunu elle yazabilirsin.
