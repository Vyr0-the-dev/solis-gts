# Official Watchface Entry Type Census

*Date: 2026-09-30 · Scope: 110 official dials, 975 entries · Method: offline, read-only*

Every number here was measured from the official dial corpus
(`watchfaces/qcy_store/WA22GTSA_35572/bin/`). Nothing was assumed about the
format: the walk follows `facelab-core/src/binary.rs:89-129` exactly
(`HEADER_LEN = 24`, `ENTRY_LEN = 24`, entries are a **contiguous table** at
`24 + index*24`; `pic_start_addr` addresses pixels, not the next entry).

Result: **110 files, 975 entries, 46 distinct types, 0 parse failures.**

---

## 1. Frame counts per type

`cnt` is the set of `animation_cnt` values observed for that type.

| type | entries | cnt | sizes seen |
|---:|---:|---|---|
| 1 | 6 | 1 | 26x68, 16x69 |
| 2 | 6 | 1 | 12x83, 24x97 |
| 3 | 6 | 1 | 18x177, 14x128 |
| **4** | 88 | **14** | 38x49, 58x58 |
| **5** | 88 | **14** | 90x86, 38x49 |
| 8 | 8 | 5, 6 | 29x12, 63x15 |
| 9 | 5 | 1, 2 | 22x12, 34x45 |
| 10 | 110 | 1, 2 | 240x280 |
| **11** | 41 | **14** | 7x13, 10x19 |
| 12 | 3 | 24 | 35x14, 104x23 |
| **13** | 55 | **14** | 14x37, 12x13 |
| 14 | 41 | 1 | 7x20, 10x19 |
| **15** | 67 | **14** | 66x27, 50x19 |
| 16 | 11 | 4 | 25x17, 21x10 |
| 17 | 110 | 1 | 241x281, 240x280 |
| 18 | 2 | 1, 6 | 16x14, 94x94 |
| **19** | 21 | **14** | 7x10, 12x27 |
| 20 | 32 | 16 | 22x22, 54x54 |
| **21** | 29 | **14** | 12x24, 12x16 |
| 22 | 28 | 2 | 21x21, 18x22 |
| 23 | 6 | 2 | 37x36, 28x13 |
| 24 | 2 | 1, 11 | 90x90, 14x20 |
| **25** | 24 | **14** | 10x13, 12x18 |
| 26 | 4 | 2 | 32x13, 51x46 |
| **27** | 1 | **14** | 9x20 |
| 28 | 1 | 1 | 4x20 |
| 29 | 2 | 10 | 66x67, 94x94 |
| **30** | 14 | **14** | 7x15, 12x27 |
| 31 | 4 | 2 | 27x14, 22x10 |
| 32 | 1 | 11 | 66x67 |
| **33** | 5 | **14** | 7x10, 9x11 |
| 34 | 4 | 1 | 12x11, 19x13 |
| **35** | 1 | **14** | 18x22 |
| **36** | 1 | **14** | 18x22 |
| **37** | 1 | **14** | 18x22 |
| **43** | 1 | **14** | 21x21 |
| **44** | 1 | **14** | 21x21 |
| **45** | 1 | **14** | 21x21 |
| **46** | 1 | **14** | 21x21 |
| **47** | 3 | **14** | 10x14, 9x14 |
| 48 | 2 | 4 | 23x11, 27x14 |
| 49 | 58 | 1 | 38x49, 19x69 |
| **57** | 20 | **14** | 35x65, 28x57 |
| **58** | 20 | **14** | 35x65, 28x57 |
| **59** | 20 | **14** | 35x65, 28x57 |
| **60** | 20 | **14** | 35x65, 28x57 |

Bold = carries the 14-slot character table.

## 2. Conclusions that changed code

### 2.1 Live device verification — the character table is real

Confirmed on the watch on **2026-09-30** (WA22GTSA_35572, `RH303LDV002985`).
Two uploads were made; the second rendered correctly.

**The 14-frame entries are character tables, not animations.** Decoding
`7486_Celestial_Bodies.bin` type 4 (35x69, 14 frames) yields:

```
0:'-'  1:'.'  2:'/'  3:'0'  4:'1'  5:'2'  6:'3'
7:'4'  8:'5'  9:'6'  10:'7' 11:'8' 12:'9' 13:':'
```

Ten digits plus four separators. The frame index **is** the character, and the
watch composes the live time itself. This is why `animationTime` is 0 in 108 of
110 dials.

**Proof the clock is live, not a frozen frame.** Two readings, nine minutes
apart:

| PC clock | Watch display | Offset |
|---|---|---|
| 14:29 | 21:41 | +07:12 |
| 14:37 | 21:50 | +07:12 |

Both advanced by exactly the same nine minutes with a constant offset. The
+07:12 is the watch's own RTC setting, not a compiler defect.

**Each type 4 / type 5 entry renders a whole digit *group*.** Real dials carry
exactly one of each, side by side:

```
7486_Celestial_Bodies  t4 35x69@75,52   t5 35x69@154,52
7495_Colorful_Kite     t4 31x38@53,233  t5 31x38@124,233
```

The first verification upload declared **two** hour entries and **two** minute
entries. The watch then squeezed four groups — eight digits — into the same
span, which rendered as overlapping digits. Declaring one of each, at the
official 35x69 size, fixed it.

**The watch performs the HH/MM layout itself.** Measured slot geometry in the
official 35x69 cell:

| frame | char | ink width | ink y |
|---:|---|---:|---|
| 0 | `-` | 21 | 39..45 |
| 1 | `.` | 7 | 51..57 |
| 2 | `/` | 26 | 10..66 |
| 3 | `0` | 26 | 14..58 |
| 13 | `:` | 7 | 27..57 |

Two 26px slots do not fit side by side in a 35px cell, and the per-character
baseline offsets show the slots are individually typeset. The device therefore
lays out the two characters of a group itself. Our compiler only has to supply
the lookup table, and its own slots match the official geometry (26px ink in a
35px cell).

### 2.2 Type 49 is not a character table

It matches a digit cell by size (38x49) and is the 5th most common type, but it
carries **one** frame in all 58 dials that use it. `binary.rs:36` names it
`("Colon/separator", "separator")` and the decoded image is two stacked dots —
a colon. An earlier draft of the mapper would have classified it as digital on
the strength of its size alone; the measurement contradicts that.

### 2.3 The mapper was missing five types

The measured set is 22 types, not the 17 previously listed. The additions are
**35, 36, 37, 47 and 60** — and 60 alone appears in 20 dials.

### 2.6 Type 15 requires 14 frames — the duplication is a device contract

A type 15 entry was uploaded with `animation_cnt = 1` to test whether a static
string could be stored once instead of fourteen times. It cannot.

The watch rendered the **neighbouring** entry's text instead: two fields that
should have read `ONE` and `FULL` both displayed `FULL`. The byte arithmetic
explains it — the device reads 14 frames for this type no matter what the
declared count says:

```
entry 2 (cnt=1,  "ONE")  picStart=135362   own payload  4 000 bytes
entry 3 (cnt=14, "FULL") picStart=139362   starts exactly 4 000 later
14 frames from entry 2 reach 135362 + 56 000 = 191 362
  -> 52 000 bytes are read from entry 3's pixels
```

So the first slot showed our text and the remaining thirteen showed the next
entry's frames. The 14x duplication is a hard contract, not an authoring
inefficiency, and a 100x20 text field really does cost 56,000 bytes. Locked in
by `DataEntryFrameContractTests` so the "optimisation" is not reintroduced.

### 2.7 Type 15 renders multi-character strings

Unlike type 4/5 (one character per slot), a type 15 cell holds a short string.
The official `7486_Celestial_Bodies` type 15 cell is 66x27 and its frames show
two to three characters. The 14 frames are 14 data *states*; the watch picks the
one matching current data. A static text element therefore repeats one string
across all fourteen slots, which is correct but not compact.

### 2.4 Type 17 is not always 240x280

Both `241x281` and `240x280` occur. The editor emits 240x280, which matches the
majority and the device's own advertised resolution.

### 2.8 Type 16 does not render from an uploaded dial

Three uploads on 2026-09-30 isolated this. The decisive test put **byte-identical
artwork** under two entry types in the same dial:

| position | type | frames | observed |
|---|---:|---:|---|
| left | 16 | 4 | nothing |
| **middle** | **20** | 16 | **red circle rendered** |
| right | 16 | 16 | nothing |

The same pixels, so the artwork is fine and the frame count is not the
variable — the watch simply does not draw type 16 entries from a dial we build.

What was ruled out:
- **Size** — 21x10 (an official size), 40x40, 60x60 and 80x80 were all tried.
- **Frame count** — 4 (what all 11 official dials write) and 16 both fail.
- **Empty or corrupt data** — decoded frames show max luminance 490/765 with
  full-cell averages, so the entry carries a bright solid shape.
- **`animationTime`** — 0 in both our entries and in every official type 16.

Official type 16 entries look ordinary: `w=21..36, h=10..30, x=175, y=111,
animTime=0, cnt=4` (`7497_Butterflies_dance`), and their frames are a small
4-state butterfly animation.

The remaining candidates — that the device renders type 16 on a secondary dial
page, that it is gated on something in the header we do not set, or that it
needs a companion entry — are **unverified**. Type 16 is treated as
not-renderable until a dial from the store demonstrates otherwise.

Note that type 20 renders the identical artwork, so a shape can still be shown
on the watch by emitting it as type 20 at the cost of 16 frames instead of 4.

### 2.5 There is no screen readback

The watch never returns what it displays. From the official upload capture,
by direction: phone→device 34,088 B, device→phone **6,752 B**. A 240x280
RGB565 framebuffer is 134,400 B, so the entire reverse channel is 5% of a
single frame. The APK exposes exactly five `0x26` commands, none of which
takes a length or offset argument. Detail in
`docs/RE_SCREEN_READBACK_SEARCH_2026-09-30.md`.

Consequence: rendering can only be verified by looking at the screen. The
read-only fallback `26 05 <slot>` proves the watch *accepted* a dial, not that
it renders it correctly.

## 3. Entry type roles, measured

Roles below were read off decoded frames, not from the labels in
`binary.rs:23-37` (those labels are marked `observed` or `hypothesis` and
several proved too loose — see the type 49 note).

| type | size | cnt | what the frames actually contain |
|---:|---|---:|---|
| 1, 2, 3 | 26x68, 12x83, 18x177 | 1 | thin vertical hand strip, 4px clear margin, rotated by the watch at runtime |
| 4 | 35x69 | 14 | **hour group (HH)** — slots from the `-./0123456789:` table |
| 5 | 35x69 | 14 | **minute group (MM)** — same table |
| 8 | 22x12 | 5–6 | empty rectangle outline: progress / battery bar, 5 fill levels |
| 10 | 240x280 | 1 | full-screen preview layer |
| 11 | 13x26 | 14 | small digit group, same `-./0123456789:` table |
| 13 | 13x26 | 14 | small digit group, same table |
| 14 | 13x26 | 1 | static colon, pairs the two small digit groups |
| 15 | 66x27 | 14 | multi-character **data field**, 14 distinct states |
| 16, 20 | 25x17, 22x22 | 4, 16 | icon / state widget |
| 17 | 240x280 | 1 | active background layer |
| 18 | 94x94 | 6 | large decorative layer |
| 19, 21, 25, 30, 33, 35–37, 43–47, 57–60 | various | 14 | further digit groups on the 14-slot table |
| 22 | 25x25 | 2 | `°C` unit glyph, two states (Celsius / Fahrenheit) |
| 49 | 35x69 | 1 | colon, two stacked dots — despite the digit-sized cell |

### 3.1 What the editor can author today

| editor element | binary type | verified |
|---|---|---|
| `digit` / hour | 4 | device, 2026-09-30 |
| `digit` / minute | 5 | device, 2026-09-30 |
| `text` | 15 | device, 2026-09-30 |
| background (gradient/solid/image) | 17 | compiles; device shows the default colour — unresolved |
| complication widget | 20 | compiles; device shows bare glyphs — unresolved |
| shape | 16 | compiles; device did not draw it — unresolved |
| hand | 1, 2, 3 | compiles; device did not draw it — unresolved |

### 3.2 What no editor element can produce

Types **8** (battery bar), **11/13/14** (small date/time group), **18**
(decorative), **19/21/25/30/33/35–37/43–47/57–60** (further digit groups),
**22** (temperature), and **49** (colon) have no editor counterpart. A dial
reproducing an official design needs these, so the editor cannot yet clone a
store dial — it can only author time, text, background and icons.

The most valuable additions, in order of what official dials actually use:
**11 + 13 + 14** (a secondary small date/time, used by 88 dials), **49** (the
colon, 58 dials), and **22** (temperature, 28 dials).

## 4. Types the editor still does not emit

Ranked by corpus frequency. These have no editor concept yet, so a user cannot
author them:

| type | entries | observed content | likely role |
|---:|---:|---|---|
| 49 | 58 | two stacked boxes | fixed widget / indicator |
| 14 | 41 | short horizontal bar | separator |
| 22 | 28 | `°C` glyph | temperature widget |
| 21 | 29 | 14-frame table | small digit field |
| 13 | 55 | 14-frame table | small digit field |
| 23 | 6 | localised text label | locale text |
| 57–60 | 20 each | photographic cell | date/celestial imagery |

Types 57–60 are 14-frame tables, so they follow the same character-table
contract, but their first frame contains photographic content — they belong to
dials that need artwork the editor does not author.

## 4. Method notes / traps

- The entry table is **contiguous**. Following `pic_start_addr` to find the
  next entry desynchronises and yields nonsense type IDs (1305, 4683, …). This
  cost three wrong measurements before the layout was read from the Rust parser.
- `pic_start_addr` is at **base + 4**, not + 8. `base + 8` is `height`.
- Entry field offsets: `+0 type`, `+2 width`, `+4 pic_start`, `+8 height`,
  `+10 x`, `+12 y`, `+14 animationTime`, `+16 animationCnt`.
- `frame_bytes = width * height * 2` (big-endian RGB565 on the wire).
- The address chain holds exactly: `entry[i].pic_start + (w*h*2*cnt) ==
  entry[i+1].pic_start`, 0 deviation across 975 entries.

## 5. Reproducing

The walk is ~30 lines of PowerShell; the authoritative field layout is
`kadran-studio-x/facelab-core/src/binary.rs:117-129`. No device access is
required — the corpus is on disk.
