# RH303LDV002985 Firmware Web/API Research

Date: 2026-06-08

Goal: Research firmware string `RH303LDV002985` / `RH303LD` / `V002985` externally, with extra attention to Chinese/QCY/UTE sources, and re-check the live QCY firmware API.

## Short conclusion

`RH303LDV002985` itself is not broadly indexed on the public web. The most useful external hit is `V002985` in QCY Brasil support responses, where QCY support tells users to update GTS firmware to `V002985` through the QCY app.

The live QCY firmware API still confirms `002985` as the current available firmware for the QCY Watch GTS catalog entry:

- `modelId=35572`
- `flagId=21020`
- `type=2`
- `versionName=Watch GTS`
- returned firmware: `002985`
- firmwareId: `144`
- firmware URL: `http://qcyimg.qcymall.com/watch_bin_c2d787dbc064147b5abf6788615d0e6a_1678243603980.bin`

When the API is queried with `currentVersion=002985` or higher, it returns `data=null`, which means no newer update is currently offered for that model entry.

## Live API re-check

Guest token endpoint still works with APK-style headers:

```text
GET https://appcontent.qcy.com/user/touristMode
Headers:
  User-Agent: okhttp/4.9.0
  lang: en
  country: US
  sys_: android
  app_version: 4.0.7_715
```

Result:

```text
code=200
success=true
token_prefix=23654312_eyJ0eXAiO...
```

Firmware query:

```text
GET https://api.watch.qcy.com/public/getFirmwareVersion
  ?flagId=21020
  &modelId=35572
  &type=2
  &currentVersion=0.0.0.1
  &versionName=Watch GTS
```

Result:

```json
{
  "code": 200,
  "success": true,
  "data": {
    "firmwareId": 144,
    "modelId": 35572,
    "flagId": 21020,
    "currentVersion": "002985",
    "versionName": "Watch GTS",
    "firmwareUrl": "http://qcyimg.qcymall.com/watch_bin_c2d787dbc064147b5abf6788615d0e6a_1678243603980.bin",
    "state": 0,
    "type": 2,
    "upgradeType": 0,
    "skip": 0,
    "createDate": 1678150299000,
    "updateDate": 1678243610000,
    "ptime": "2023-03-07 08:51:39",
    "deleted": 0,
    "warnmsg": "For a stable system, some use data will be deleted after the update and such data cannot recover, still update?"
  }
}
```

Variant checks:

| modelId | currentVersion | versionName | Result |
|---:|---|---|---|
| 35572 | `0.0.0.1` | `Watch GTS` | returns `002985` |
| 35572 | `002984` | `Watch GTS` | returns `002985` |
| 35572 | `002985` | `Watch GTS` | `data=null` |
| 35572 | `002986` | `Watch GTS` | `data=null` |
| 35569 | `0.0.0.1` | `Watch GTS` | `data=null` |
| 35572 | `0.0.0.1` | `QCY Watch GTS` | returns `002985` |
| 35572 | `0.0.0.1` | `QCY GTS S2` | returns `002985` |

Interpretation:

- `modelId=35572` is the correct firmware catalog entry for our GTS/GTS S2 family.
- `modelId=35569` does not currently return this update.
- `versionName` is not strict; `Watch GTS`, `QCY Watch GTS`, and `QCY GTS S2` all map to the same firmware when `modelId=35572`.
- `002985` is treated as current/latest by the API.

## Firmware URL status

HEAD request:

```text
URL: http://qcyimg.qcymall.com/watch_bin_c2d787dbc064147b5abf6788615d0e6a_1678243603980.bin
Status: 200
Content-Length: 1748504
Content-Type: application/octet-stream
Last-Modified: Wed, 08 Mar 2023 02:46:46 GMT
```

Local copies match the known hash:

| File | Length | MD5 | SHA256 |
|---|---:|---|---|
| `backup/firmware_RH303LDV002985_0b58f170.bin` | 1,748,504 | `0b58f17019bd1c1d3a8fbfae20e6d0cc` | `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d` |
| `firmware/firmware_downloaded.bin` | 1,748,504 | `0b58f17019bd1c1d3a8fbfae20e6d0cc` | `c6a360cd47c1492c30bd38783676a2b4bd41e56482624819e73dc2487912f13d` |

## Public web findings

### `RH303LDV002985`

Searches for the full string returned no useful public hits outside our local project context.

### `RH303LD`

Searches for `RH303LD`, including Chinese terms such as `固件`, `手表`, and `宇程`, returned no useful public hits.

### `V002985`

QCY Brasil support response references firmware `V002985` for GTS:

- User complaint: GPS distance wrong.
- QCY support response: update firmware in the QCY app, with GTS connected, selecting firmware updates; the support text names `V002985`.

This is the best public confirmation that `002985` is a real app-visible/support-visible GTS firmware version, not only a local extraction label.

### Related black-screen history

QCY Brasil support pages also show a GTS firmware black-screen incident around late 2023:

- One user reports that after a firmware update, the screen no longer turned on.
- QCY Brasil responds on 2023-12-18 that a new GTS firmware update was released to fix the black-screen issue.
- Another user report names a problematic update as `V005792`; after it, the display went black and the app reportedly showed `V000000`.

Hypothesis:

- `V005792` may have been a bad or withdrawn GTS firmware train.
- `V002985` may be a stable/recovery/current firmware train served by the API afterward.
- This needs confirmation from official app captures or archived API responses; do not assume version numbers are monotonic across all regional catalog entries.

## Chinese-source search result

Searches using Chinese-focused terms did not find public indexed references:

- `RH303LDV002985`
- `RH303LD 固件`
- `RH303LD 手表 固件`
- `QCY V002985 固件`
- `watch_bin_c2d787dbc064147b5abf6788615d0e6a`
- `site:cn RH303LD`

Interpretation:

- The firmware is likely distributed by QCY API/CDN rather than public forum posts or public vendor firmware pages.
- The useful China-side path is not generic web search; it is QCY app/API traffic, QCY CDN URLs, and APK catalog endpoints.

## Next useful work

1. Query QCY product catalog for all watch models and find neighboring model IDs around `35572`.
2. Search app/logcat/API responses for any firmware versions besides `002985`, especially `005792`.
3. Archive the current firmware API JSON response with timestamp.
4. Try regional header variants (`country=BR`, `CN`, `JP`, `TR`) and compare firmware responses.
5. Inspect official app firmware-update UI/logcat while connected to the watch.
6. Search by CDN hash and timestamp periodically; currently the exact URL is not indexed.

## External sources

- QCY Brasil complaint mentioning `Firmware V002985`: https://www.reclameaqui.com.br/qcy-brasil/gps-nao-marca-quilometragem-correta_OUyLis9rHq-3Vn2r/
- QCY Brasil black-screen firmware fix response: https://www.reclameaqui.com.br/qcy-brasil/qcy-watch-gts-nao-liga-mais_vIYyriSTPjA1Thud/
- QCY Brasil report mentioning problematic `V005792`: https://www.reclameaqui.com.br/qcy-brasil/atualizei-meu-qcy-gts-e-ele-deu-pane_0gYJDszb88uxMYcn/
- QCY firmware API: https://api.watch.qcy.com/public/getFirmwareVersion
- QCY guest token API: https://appcontent.qcy.com/user/touristMode
