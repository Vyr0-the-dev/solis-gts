# WA22GTSA Web Research

Date: 2026-06-08

Goal: Search external/non-local sources for QCY Watch GTS / WA22GTSA identity, specs, manuals, seller aliases, and clues relevant to reverse engineering.

## Main identity

The model code `WA22GTSA` maps primarily to:

- QCY Watch GTS
- QCY GTS Smart Call Watch
- QCY GTS S2 / Watch GTS S2 in many reseller listings

Common barcode / EAN seen in European and Turkish listings:

- `6957141407950`

Manufacturer from manuals:

- Dongguan Hele Electronics Co., Ltd.
- Address shown in manuals: No. 325 Yuehui Rd, Daojiao Town, Dongguan City, Guangdong Province, China.

## Confirmed matching specs for our 240x280 watch

Multiple sources agree on the following for the GTS / GTS S2 / WA22GTSA variant:

- Display: 1.85 inch TFT
- Resolution: 240x280
- Battery: 3.7V / 280mAh Li-ion
- Dimensions: 43.7 x 36.4 x 12mm
- Weight: about 40g with strap, 18.3g body-only in some seller listings
- Strap width: 22mm
- Charging: magnetic pogo pins
- App: QCY APP
- Water rating: IPX8
- Sensors: heart rate, SpO2, accelerometer, gyroscope
- Calling/audio: marketed as smart call / Bluetooth calling watch
- Watch faces: 100+ and custom watch face support in seller listings
- Sports modes: 100+

Bluetooth is inconsistent across sources:

- Japanese official/distributor manual says Bluetooth 5.2.
- Many Brazilian/Turkish/EU seller listings say Bluetooth 5.0.
- This likely reflects marketing/spec drift or regional listing reuse. It does not change our local BLE findings.

## Useful external clues

### QCY QR/app pairing endpoints

The English/Turkish manuals expose QCY's instruction and QR app links:

- `https://instruction.watch.qcy.com/?pk=ReQ62C8BF1`
- `https://qr.watch.qcy.com/qcy/?pk=ReQ63E8AF1&mac=xxx`

These are useful for app/download/pairing research. The `mac=xxx` shape confirms the watch QR flow can carry a MAC-like parameter.

### Product and naming aliases

External listings use these aliases:

- `QCY Watch GTS`
- `QCY Watch GTS S2`
- `QCY GTS S2`
- `QCY GTS Smart Call Watch`
- sometimes incorrectly mixed with `QCY Watch GS S6`

The GS S6 listings are suspicious for our project because several list:

- 2.02 inch display
- 320x385 resolution
- 300mAh battery
- sometimes `WA23S6A`

Those do not match our 240x280 WA22GTSA watchface target. Treat `GS S6 + WA22GTSA` pages as reseller/catalog contamination unless confirmed by firmware/app data.

### Certification / marketplace notes

Some Brazilian marketplace pages list ANATEL certificate numbers, but the numbers are not reliable model identifiers:

- `134912103372` appears on unrelated QCY earbuds and marketplace accessories too.
- `215142303372` appears tied to GS S6 / `WA23S6A` pages.

Do not use those marketplace ANATEL fields as authoritative WA22GTSA evidence without checking the regulator record directly.

## Reverse-engineering impact

What this changes:

- Confirms our local screen target: 240x280 for WA22GTSA / GTS / GTS S2.
- Confirms QCY app and QR pairing flow are the public pairing path.
- Gives an EAN (`6957141407950`) to search for more regional stock photos, manuals, packaging, and possibly app catalog metadata.
- Confirms this is marketed as Bluetooth calling/music capable, supporting our AVRCP/HFP/audio-profile research.

What this does not reveal:

- No public firmware files found by `WA22GTSA` search alone.
- No public GitHub/BLE reverse-engineering repo specifically for WA22GTSA found in this quick pass.
- No confirmed FCC/pinout/UART teardown found by model code alone.
- No evidence that uRPC/FAL is public or accessible from user-facing docs.

## Next searches worth doing

Search terms:

- `6957141407950 firmware`
- `6957141407950 apk`
- `QCY GTS S2 firmware`
- `QCY Watch GTS teardown`
- `QCY GTS S2 teardown`
- `QCY Watch GTS black screen firmware`
- `ReQ63E8AF1`
- `qr.watch.qcy.com qcy mac`

Practical next step:

- Use the `pk=ReQ63E8AF1` QR flow and our actual MAC to inspect any app/deep-link behavior from the phone side.
- Search official app storage/logcat for `WA22GTSA`, `6957141407950`, `ReQ62C8BF1`, and `ReQ63E8AF1`.

## Sources

- Japanese Mirise manual / spec PDF: https://gigaplus.makeshop.jp/Mirise/pdf/gts.pdf
- QCY Turkey GTS manual: https://www.qcyturkiye.com.tr/Data/EditorFiles/gts-watch.pdf
- Manuals+ English manual: https://manuals.plus/qcy/gts-smart-call-watch-manual
- Magazine Luiza GTS S2 listing: https://www.magazineluiza.com.br/relogio-smartwatch-qcy-watch-gts-s2-bluetooth-5-0-ipx8-preto/p/eg40990630/te/smtw/
- MetroMart Georgia GTS S2 listing: https://metromart.ge/shop/product/142833-Smartwatch-QCY-GTS-S2-WA22GTSA-Black-19327
- GSMnet Romania GTS S2 listing: https://www.gsmnet.ro/wearables-smartwatch/smartwatch-qcy-gts-s2-negru-wa22gtsa
- QCY Brazil GS S6 page, suspicious alias contamination: https://www.qcybrasil.com/produtos/smartwatch-qcy-gs-s6/
