import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import 'crc32.dart';
import 'rle_codec.dart';
import 'watchface_binary.dart';

/// Human-readable metadata for every QCY Watch GTS (`WA22GTSA`) hardware sprite type.
class GtsWidgetTypeInfo {
  const GtsWidgetTypeInfo({
    required this.typeId,
    required this.nameTr,
    required this.nameEn,
    required this.category,
    required this.defaultFrames,
    this.isAnalogHand = false,
    this.isBackground = false,
    this.isNumeric14 = false,
  });

  final int typeId;
  final String nameTr;
  final String nameEn;
  final String category; // 'bg', 'hand', 'time', 'date', 'health', 'misc'
  final int defaultFrames;
  final bool isAnalogHand;
  final bool isBackground;
  final bool isNumeric14;
}

const Map<int, GtsWidgetTypeInfo> kGtsWidgetTypes = {
  1: GtsWidgetTypeInfo(typeId: 1, nameTr: 'Akrep (Saat İbresi)', nameEn: 'Hour Hand', category: 'hand', defaultFrames: 1, isAnalogHand: true),
  2: GtsWidgetTypeInfo(typeId: 2, nameTr: 'Yelkovan (Dakika İbresi)', nameEn: 'Minute Hand', category: 'hand', defaultFrames: 1, isAnalogHand: true),
  3: GtsWidgetTypeInfo(typeId: 3, nameTr: 'Saniye İbresi', nameEn: 'Second Hand', category: 'hand', defaultFrames: 1, isAnalogHand: true),
  4: GtsWidgetTypeInfo(typeId: 4, nameTr: 'Saat (HH)', nameEn: 'Hour Digits (HH)', category: 'time', defaultFrames: 14, isNumeric14: true),
  5: GtsWidgetTypeInfo(typeId: 5, nameTr: 'Dakika (MM)', nameEn: 'Minute Digits (MM)', category: 'time', defaultFrames: 14, isNumeric14: true),
  6: GtsWidgetTypeInfo(typeId: 6, nameTr: 'Saniye (SS)', nameEn: 'Second Digits (SS)', category: 'time', defaultFrames: 14, isNumeric14: true),
  10: GtsWidgetTypeInfo(typeId: 10, nameTr: 'Galeri Önizleme', nameEn: 'Gallery Preview', category: 'bg', defaultFrames: 1, isBackground: true),
  11: GtsWidgetTypeInfo(typeId: 11, nameTr: 'Ay (Rakam 01–12)', nameEn: 'Month Digits', category: 'date', defaultFrames: 14, isNumeric14: true),
  12: GtsWidgetTypeInfo(typeId: 12, nameTr: 'Ay Adı (OCA–ARA)', nameEn: 'Month Name', category: 'date', defaultFrames: 24),
  13: GtsWidgetTypeInfo(typeId: 13, nameTr: 'Gün (01–31)', nameEn: 'Day Digits', category: 'date', defaultFrames: 14, isNumeric14: true),
  15: GtsWidgetTypeInfo(typeId: 15, nameTr: 'Haftanın Günü (PAZ–CMT)', nameEn: 'Weekday', category: 'date', defaultFrames: 14),
  16: GtsWidgetTypeInfo(typeId: 16, nameTr: 'ÖÖ / ÖS (AM / PM)', nameEn: 'AM / PM', category: 'time', defaultFrames: 2),
  17: GtsWidgetTypeInfo(typeId: 17, nameTr: 'Arka Plan / Animasyon', nameEn: 'Background / Anim', category: 'bg', defaultFrames: 1, isBackground: true),
  19: GtsWidgetTypeInfo(typeId: 19, nameTr: 'Nabız (BPM)', nameEn: 'Heart Rate', category: 'health', defaultFrames: 14, isNumeric14: true),
  20: GtsWidgetTypeInfo(typeId: 20, nameTr: 'Canlı Hava Durumu İkonu', nameEn: 'Weather Icon', category: 'health', defaultFrames: 16),
  21: GtsWidgetTypeInfo(typeId: 21, nameTr: 'Sıcaklık / Mesafe', nameEn: 'Temp / Distance', category: 'health', defaultFrames: 14, isNumeric14: true),
  22: GtsWidgetTypeInfo(typeId: 22, nameTr: 'Sıcaklık Birimi (°C/°F)', nameEn: 'Temp Unit', category: 'health', defaultFrames: 2),
  24: GtsWidgetTypeInfo(typeId: 24, nameTr: 'Dekoratif / Animasyon Katmanı', nameEn: 'Overlay / Anim', category: 'misc', defaultFrames: 1),
  25: GtsWidgetTypeInfo(typeId: 25, nameTr: 'Adım Sayısı', nameEn: 'Steps', category: 'health', defaultFrames: 14, isNumeric14: true),
  29: GtsWidgetTypeInfo(typeId: 29, nameTr: 'Saniye / İmleç Tetikleyici', nameEn: 'Blink / Trigger', category: 'misc', defaultFrames: 2),
  30: GtsWidgetTypeInfo(typeId: 30, nameTr: 'Kalori (Kcal)', nameEn: 'Calories', category: 'health', defaultFrames: 14, isNumeric14: true),
  32: GtsWidgetTypeInfo(typeId: 32, nameTr: 'Pil İkonu / Çubuğu', nameEn: 'Battery Icon', category: 'health', defaultFrames: 6),
  33: GtsWidgetTypeInfo(typeId: 33, nameTr: 'Pil Yüzdesi (Rakam)', nameEn: 'Battery Digits', category: 'health', defaultFrames: 14, isNumeric14: true),
  34: GtsWidgetTypeInfo(typeId: 34, nameTr: 'Yüzde İşareti (%)', nameEn: 'Percent Sign (%)', category: 'health', defaultFrames: 1),
  49: GtsWidgetTypeInfo(typeId: 49, nameTr: 'Derinlik Ön Plan Maskesi', nameEn: 'Depth Foreground', category: 'misc', defaultFrames: 1),
  51: GtsWidgetTypeInfo(typeId: 51, nameTr: 'Üst Animasyon Katmanı', nameEn: 'Top Animation Overlay', category: 'misc', defaultFrames: 1),
  57: GtsWidgetTypeInfo(typeId: 57, nameTr: 'Saat Onlar Basamağı (H1)', nameEn: 'Hour Tens (H1)', category: 'time', defaultFrames: 14, isNumeric14: true),
  58: GtsWidgetTypeInfo(typeId: 58, nameTr: 'Saat Birler Basamağı (H2)', nameEn: 'Hour Ones (H2)', category: 'time', defaultFrames: 14, isNumeric14: true),
  59: GtsWidgetTypeInfo(typeId: 59, nameTr: 'Dakika Onlar Basamağı (M1)', nameEn: 'Minute Tens (M1)', category: 'time', defaultFrames: 14, isNumeric14: true),
  60: GtsWidgetTypeInfo(typeId: 60, nameTr: 'Dakika Birler Basamağı (M2)', nameEn: 'Minute Ones (M2)', category: 'time', defaultFrames: 14, isNumeric14: true),
};

GtsWidgetTypeInfo describeGtsType(int typeId) {
  return kGtsWidgetTypes[typeId] ??
      GtsWidgetTypeInfo(
        typeId: typeId,
        nameTr: 'Özel Katman (Tip $typeId)',
        nameEn: 'Custom Layer (Type $typeId)',
        category: 'misc',
        defaultFrames: 1,
      );
}

enum BinaryHandStyle { dauphine, sword, baton, needle, skeleton }
enum BinaryFontStyle { grotesk, mono, serif, condensed, rounded }

class LayerColorGrade {
  const LayerColorGrade({
    this.brightness = 0.0, // -0.6 .. +0.6
    this.contrast = 1.0, // 0.4 .. 2.0
    this.saturation = 1.0, // 0.0 .. 2.0
    this.hueShift = 0.0, // -180 .. +180
    this.tintColor,
    this.tintStrength = 0.0, // 0.0 .. 1.0
    this.darkenOverlay = 0.0, // 0.0 .. 0.85 (primarily for background AMOLED contrast)
    this.vignette = 0.0, // 0.0 .. 0.85
  });

  final double brightness;
  final double contrast;
  final double saturation;
  final double hueShift;
  final Color? tintColor;
  final double tintStrength;
  final double darkenOverlay;
  final double vignette;

  bool get isIdentity =>
      brightness.abs() < 0.005 &&
      (contrast - 1.0).abs() < 0.005 &&
      (saturation - 1.0).abs() < 0.005 &&
      hueShift.abs() < 0.5 &&
      (tintColor == null || tintStrength < 0.005) &&
      darkenOverlay < 0.005 &&
      vignette < 0.005;

  LayerColorGrade copyWith({
    double? brightness,
    double? contrast,
    double? saturation,
    double? hueShift,
    Color? tintColor,
    bool clearTint = false,
    double? tintStrength,
    double? darkenOverlay,
    double? vignette,
  }) {
    return LayerColorGrade(
      brightness: brightness ?? this.brightness,
      contrast: contrast ?? this.contrast,
      saturation: saturation ?? this.saturation,
      hueShift: hueShift ?? this.hueShift,
      tintColor: clearTint ? null : (tintColor ?? this.tintColor),
      tintStrength: clearTint ? 0.0 : (tintStrength ?? this.tintStrength),
      darkenOverlay: darkenOverlay ?? this.darkenOverlay,
      vignette: vignette ?? this.vignette,
    );
  }
}

/// Editable in-memory representation of a single hardware entry inside a QCY Watch GTS `.bin`.
class EditableWatchfaceLayer {
  EditableWatchfaceLayer({
    required this.typeId,
    required this.width,
    required this.height,
    required this.x,
    required this.y,
    required this.animationTime,
    required this.pad7,
    required this.rawFramesRgba,
    this.visible = true,
    this.grade = const LayerColorGrade(),
    this.flipH = false,
    this.flipV = false,
  }) : assert(pad7.length == 7);

  int typeId;
  int width;
  int height;
  int x;
  int y;
  int animationTime;
  Uint8List pad7;
  /// Base decoded RGBA8888 frames (`width * height * 4` bytes each).
  /// Non-background layers have alpha=0 where RGB565 == 0x0000 colorkey.
  List<Uint8List> rawFramesRgba;
  bool visible;
  LayerColorGrade grade;
  bool flipH;
  bool flipV;

  GtsWidgetTypeInfo get info => describeGtsType(typeId);
  bool get isOpaqueBackground => typeId == 17 || typeId == 10;
  bool get isAnalogHand => typeId == 1 || typeId == 2 || typeId == 3;
  int get frameCount => rawFramesRgba.length;

  int get pivotY {
    final p = pad7[5];
    if (p > 0 && p < height) return p;
    return (height * 0.82).round().clamp(1, math.max(1, height - 1));
  }
  set pivotY(int value) {
    final clamped = value.clamp(0, math.max(0, height - 1)).toInt();
    pad7[4] = height.clamp(0, 255);
    pad7[5] = clamped;
    pad7[6] = width.clamp(0, 255);
  }

  /// Display bounding rectangle on the 240x280 screen for hit-testing & selection box.
  Rect displayBounds() {
    if (isOpaqueBackground) {
      return const Rect.fromLTWH(0, 0, 240, 280);
    }
    if (isAnalogHand) {
      final r = math.max(24.0, height.toDouble());
      return Rect.fromCenter(center: Offset(x.toDouble(), y.toDouble()), width: r * 1.4, height: r * 1.4)
          .intersect(const Rect.fromLTWH(0, 0, 240, 280));
    }
    final mult = switch (typeId) {
      4 || 5 || 6 || 11 || 13 => 2,
      19 || 33 => 3,
      30 => 4,
      25 => 5,
      _ => 1,
    };
    return Rect.fromLTWH(x.toDouble(), y.toDouble(), (width * mult).toDouble(), height.toDouble());
  }

  /// Returns graded & flipped RGBA8888 bytes for frame [index].
  Uint8List renderedFrameRgba(int index) {
    final base = rawFramesRgba[index.clamp(0, rawFramesRgba.length - 1)];
    if (grade.isIdentity && !flipH && !flipV) {
      return base;
    }
    final out = Uint8List(base.length);
    final w = width;
    final h = height;
    final cx = (w - 1) * 0.5;
    final cy = (h - 1) * 0.5;
    final maxR = math.sqrt(cx * cx + cy * cy).clamp(1.0, 1000.0);

    final tint = grade.tintColor;
    final tStr = tint != null ? grade.tintStrength.clamp(0.0, 1.0) : 0.0;
    final tr = tint != null ? (tint.r * 255.0) : 0.0;
    final tg = tint != null ? (tint.g * 255.0) : 0.0;
    final tb = tint != null ? (tint.b * 255.0) : 0.0;
    final hasHueSat = grade.hueShift.abs() >= 0.5 || (grade.saturation - 1.0).abs() >= 0.005;

    for (var py = 0; py < h; py++) {
      final sy = flipV ? (h - 1 - py) : py;
      for (var px = 0; px < w; px++) {
        final sx = flipH ? (w - 1 - px) : px;
        final si = (sy * w + sx) * 4;
        final di = (py * w + px) * 4;
        final a = base[si + 3];
        if (!isOpaqueBackground && a < 12) {
          out[di] = 0;
          out[di + 1] = 0;
          out[di + 2] = 0;
          out[di + 3] = 0;
          continue;
        }
        var r = base[si].toDouble();
        var g = base[si + 1].toDouble();
        var b = base[si + 2].toDouble();

        // Contrast & brightness
        r = ((r - 128.0) * grade.contrast + 128.0) + grade.brightness * 255.0;
        g = ((g - 128.0) * grade.contrast + 128.0) + grade.brightness * 255.0;
        b = ((b - 128.0) * grade.contrast + 128.0) + grade.brightness * 255.0;
        r = r.clamp(0.0, 255.0);
        g = g.clamp(0.0, 255.0);
        b = b.clamp(0.0, 255.0);

        if (hasHueSat) {
          final hsv = HSVColor.fromColor(Color.fromARGB(255, r.round(), g.round(), b.round()));
          final shifted = HSVColor.fromAHSV(
            1.0,
            (hsv.hue + grade.hueShift) % 360.0 < 0
                ? ((hsv.hue + grade.hueShift) % 360.0) + 360.0
                : (hsv.hue + grade.hueShift) % 360.0,
            (hsv.saturation * grade.saturation).clamp(0.0, 1.0),
            hsv.value,
          ).toColor();
          r = shifted.r * 255.0;
          g = shifted.g * 255.0;
          b = shifted.b * 255.0;
        }

        if (tStr > 0.005) {
          // Luminance-preserving tint so shading/highlights survive recoloring cleanly!
          final lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0;
          final lit = 0.28 + 0.72 * lum;
          r = r * (1.0 - tStr) + (tr * lit) * tStr;
          g = g * (1.0 - tStr) + (tg * lit) * tStr;
          b = b * (1.0 - tStr) + (tb * lit) * tStr;
        }

        if (isOpaqueBackground) {
          if (grade.darkenOverlay > 0.005) {
            final k = 1.0 - grade.darkenOverlay;
            r *= k;
            g *= k;
            b *= k;
          }
          if (grade.vignette > 0.005) {
            final dx = px - cx;
            final dy = py - cy;
            final dist = math.sqrt(dx * dx + dy * dy) / maxR;
            final v = (1.0 - grade.vignette * math.pow(dist, 2.0)).clamp(0.0, 1.0);
            r *= v;
            g *= v;
            b *= v;
          }
        }

        var ri = r.round().clamp(0, 255);
        var gi = g.round().clamp(0, 255);
        var bi = b.round().clamp(0, 255);
        // Protect non-background visible pixels from collapsing into RGB565 0x0000 colorkey!
        if (!isOpaqueBackground && (ri >> 3) == 0 && (gi >> 2) == 0 && (bi >> 3) == 0) {
          ri = 16;
          gi = 16;
          bi = 20;
        }
        out[di] = ri;
        out[di + 1] = gi;
        out[di + 2] = bi;
        out[di + 3] = isOpaqueBackground ? 255 : 255;
      }
    }
    return out;
  }

  /// Resamples all frames to a new `(newW, newH)` cleanly while preserving colorkey alpha.
  void resizeFrames(int newW, int newH) {
    final tw = newW.clamp(2, 240);
    final th = newH.clamp(2, 280);
    if (tw == width && th == height) return;
    final oldW = width;
    final oldH = height;
    final resized = <Uint8List>[];
    for (final src in rawFramesRgba) {
      resized.add(_bilinearResizeRgba(src, oldW, oldH, tw, th, opaque: isOpaqueBackground));
    }
    if (isAnalogHand && oldH > 0) {
      final scaledPivot = (pivotY * th / oldH).round().clamp(0, th - 1);
      width = tw;
      height = th;
      pivotY = scaledPivot;
    } else {
      width = tw;
      height = th;
    }
    rawFramesRgba = resized;
  }

  EditableWatchfaceLayer deepCopy({int? newTypeId}) {
    return EditableWatchfaceLayer(
      typeId: newTypeId ?? typeId,
      width: width,
      height: height,
      x: x,
      y: y,
      animationTime: animationTime,
      pad7: Uint8List.fromList(pad7),
      rawFramesRgba: [for (final f in rawFramesRgba) Uint8List.fromList(f)],
      visible: visible,
      grade: grade,
      flipH: flipH,
      flipV: flipV,
    );
  }
}

/// Complete editable QCY Watch GTS watchface binary document.
class EditableWatchfaceDoc {
  EditableWatchfaceDoc({
    required this.name,
    required this.snNo,
    required this.screenType,
    required this.hasBg,
    required this.isValidFlag,
    required this.compressionMode,
    required this.tail4,
    required this.layers,
  });

  String name;
  int snNo;
  int screenType;
  int hasBg;
  int isValidFlag;
  int compressionMode;
  Uint8List tail4; // Header bytes 20..23
  List<EditableWatchfaceLayer> layers;

  String get snNoHex => '0x${snNo.toRadixString(16).toUpperCase().padLeft(8, '0')}';

  bool get hasAnimation =>
      layers.any((l) => l.visible && (l.typeId == 17 || l.typeId == 24 || l.typeId == 29 || l.typeId == 51) && l.frameCount > 1);

  /// Unpacks ANY valid QCY Watch GTS `.bin` (raw or RLE) into a fully editable layer document.
  static EditableWatchfaceDoc fromBinBytes(Uint8List data, {required String name}) {
    final val = WatchfaceBinary.validate(data);
    final header = val.header;
    if (header == null) {
      throw FormatException('Invalid watchface binary: ${val.errors.join("; ")}');
    }

    final view = ByteData.sublistView(data);
    final layers = <EditableWatchfaceLayer>[];
    var offset = RleCodec.headerSize;

    while (offset + RleCodec.entrySize <= data.length) {
      final typeId = view.getUint16(offset, Endian.little);
      if (typeId == 0) break;
      final w = view.getUint16(offset + 2, Endian.little);
      final picStart = view.getUint32(offset + 4, Endian.little);
      final h = view.getUint16(offset + 8, Endian.little);
      final x = view.getUint16(offset + 10, Endian.little);
      final y = view.getUint16(offset + 12, Endian.little);
      final animTime = view.getUint16(offset + 14, Endian.little);
      final animCnt = data[offset + 16];
      final pad7 = Uint8List.fromList(data.sublist(offset + 17, offset + 24));
      offset += RleCodec.entrySize;

      // Skip Type 10 preview during editing — it is auto-regenerated from the live canvas on compile!
      if (typeId == 10) continue;

      final framesCount = animCnt > 0 ? animCnt : 1;
      final usesRle = header.isCompressed && RleCodec.isCompressedTypeId(typeId);
      final isOpaque = typeId == 17;
      final decodedFrames = <Uint8List>[];
      var cursor = picStart;

      for (var f = 0; f < framesCount; f++) {
        Uint8List rgb565;
        if (usesRle) {
          final dec = RleCodec.decodeFrameRle(data, cursor, w, h);
          rgb565 = dec.pixels;
          cursor += dec.bytesConsumed;
        } else {
          final rawLen = w * h * 2;
          rgb565 = Uint8List.sublistView(data, cursor, cursor + rawLen);
          cursor += rawLen;
        }
        decodedFrames.add(_rgb565BeToEditableRgba(rgb565, w, h, opaque: isOpaque));
      }

      layers.add(
        EditableWatchfaceLayer(
          typeId: typeId,
          width: w,
          height: h,
          x: x,
          y: y,
          animationTime: animTime,
          pad7: pad7,
          rawFramesRgba: decodedFrames,
        ),
      );
    }

    // Ensure a Type 17 background always exists so canvas never crashes
    if (!layers.any((l) => l.typeId == 17)) {
      final blackBg = Uint8List(240 * 280 * 4);
      for (var i = 3; i < blackBg.length; i += 4) {
        blackBg[i] = 255;
      }
      layers.insert(
        0,
        EditableWatchfaceLayer(
          typeId: 17,
          width: 240,
          height: 280,
          x: 0,
          y: 0,
          animationTime: 0,
          pad7: Uint8List(7),
          rawFramesRgba: [blackBg],
        ),
      );
    }

    return EditableWatchfaceDoc(
      name: name,
      snNo: header.snNo,
      screenType: header.screenType,
      hasBg: 1,
      isValidFlag: header.isValid,
      compressionMode: 2,
      tail4: Uint8List.fromList(data.sublist(20, 24)),
      layers: layers,
    );
  }

  /// Renders a pixel-exact `240x280` RGBA8888 live preview composite with simulated time/metrics.
  Uint8List renderCompositeRgba({
    int hour = 10,
    int minute = 9,
    int second = 36,
    int month = 5,
    int day = 8,
    int weekday = 4, // 0=SUN..6=SAT
    int steps = 10452,
    int heartRate = 72,
    int calories = 428,
    int battery = 88,
    int animTick = 0,
    int? highlightTypeId,
  }) {
    const W = 240;
    const H = 280;
    final canvas = Uint8List(W * H * 4);
    for (var i = 3; i < canvas.length; i += 4) {
      canvas[i] = 255;
    }

    // 1. Background Type 17 first
    final bgLayer = layers.cast<EditableWatchfaceLayer?>().firstWhere(
          (l) => l != null && l.typeId == 17 && l.visible,
          orElse: () => null,
        );
    if (bgLayer != null && bgLayer.rawFramesRgba.isNotEmpty) {
      final fi = bgLayer.frameCount > 1 ? (animTick % bgLayer.frameCount) : 0;
      final bgRgba = bgLayer.renderedFrameRgba(fi);
      _blitOverlay(canvas, W, H, bgRgba, bgLayer.width, bgLayer.height, bgLayer.x, bgLayer.y, opaque: true);
    }

    // 2. Non-hand, non-bg, non-foreground overlays
    for (final l in layers) {
      if (!l.visible || l.typeId == 17 || l.typeId == 10 || l.isAnalogHand || l.typeId == 49 || l.typeId == 51) continue;
      if (l.rawFramesRgba.isEmpty) continue;
      _paintWidgetLayer(
        canvas,
        W,
        H,
        l,
        hour: hour,
        minute: minute,
        second: second,
        month: month,
        day: day,
        weekday: weekday,
        steps: steps,
        heartRate: heartRate,
        calories: calories,
        battery: battery,
        animTick: animTick,
      );
    }

    // 3. Depth foreground (Type 49) if present
    for (final l in layers) {
      if (!l.visible || l.typeId != 49 || l.rawFramesRgba.isEmpty) continue;
      final fg = l.renderedFrameRgba(0);
      _blitOverlay(canvas, W, H, fg, l.width, l.height, l.x, l.y, opaque: false);
    }

    // 4. Topmost animation overlay (Type 51) if present — draws OVER Type 49
    for (final l in layers) {
      if (!l.visible || l.typeId != 51 || l.rawFramesRgba.isEmpty) continue;
      final fi = l.frameCount > 1 ? (animTick % l.frameCount) : 0;
      final fg51 = l.renderedFrameRgba(fi);
      _blitOverlay(canvas, W, H, fg51, l.width, l.height, l.x, l.y, opaque: false);
    }

    // 5. Analog hands (Hour 1 -> Minute 2 -> Second 3)
    for (final handType in const [1, 2, 3]) {
      final l = layers.cast<EditableWatchfaceLayer?>().firstWhere(
            (e) => e != null && e.typeId == handType && e.visible,
            orElse: () => null,
          );
      if (l == null || l.rawFramesRgba.isEmpty) continue;
      final angleDeg = switch (handType) {
        1 => ((hour % 12) + minute / 60.0) * 30.0,
        2 => (minute + second / 60.0) * 6.0,
        _ => second * 6.0,
      };
      final handRgba = l.renderedFrameRgba(0);
      _blitRotatedHand(canvas, W, H, handRgba, l.width, l.height, l.x, l.y, l.pivotY, angleDeg);
    }

    return canvas;
  }

  /// Compiles the edited document into a 100% hardware-valid QCY Watch GTS RLE `.bin` + preview RGBA.
  ({Uint8List binBytes, Uint8List previewRgba, WatchfaceValidationResult validation}) compileToBin() {
    final previewRgba = renderCompositeRgba();

    // Build final entry list: Type 10 preview + all visible layers (strictly ascending unique typeId)
    final byType = <int, EditableWatchfaceLayer>{};
    for (final l in layers) {
      if (!l.visible || l.typeId == 10 || l.rawFramesRgba.isEmpty) continue;
      byType[l.typeId] = l;
    }
    byType[10] = EditableWatchfaceLayer(
      typeId: 10,
      width: 240,
      height: 280,
      x: 0,
      y: 0,
      animationTime: 0,
      pad7: Uint8List(7),
      rawFramesRgba: [previewRgba],
    );

    final sortedTypes = byType.keys.toList()..sort();
    final tableBytes = sortedTypes.length * RleCodec.entrySize;
    final pixelStart = RleCodec.headerSize + tableBytes + RleCodec.separatorSize;

    final entryHeaders = BytesBuilder(copy: false);
    final pixelPayloads = BytesBuilder(copy: false);
    var cursor = pixelStart;

    for (final tid in sortedTypes) {
      final layer = byType[tid]!;
      final usesRle = RleCodec.isCompressedTypeId(tid);
      final encodedFrames = BytesBuilder(copy: false);

      for (var fi = 0; fi < layer.frameCount; fi++) {
        final rgba = layer.renderedFrameRgba(fi);
        final rgb565 = _rgbaToRgb565Be(rgba, layer.width, layer.height, opaque: layer.isOpaqueBackground);
        if (usesRle) {
          encodedFrames.add(RleCodec.encodeFrameRle(rgb565, layer.width, layer.height));
        } else {
          encodedFrames.add(rgb565);
        }
      }

      final payloadBytes = encodedFrames.toBytes();
      final rec = ByteData(RleCodec.entrySize);
      rec.setUint16(0, tid, Endian.little);
      rec.setUint16(2, layer.width, Endian.little);
      rec.setUint32(4, cursor, Endian.little);
      rec.setUint16(8, layer.height, Endian.little);
      rec.setUint16(10, layer.x.clamp(0, 240), Endian.little);
      rec.setUint16(12, layer.y.clamp(0, 280), Endian.little);
      rec.setUint16(14, layer.animationTime.clamp(0, 65535), Endian.little);
      rec.setUint8(16, layer.frameCount.clamp(1, 255));
      for (var k = 0; k < 7; k++) {
        rec.setUint8(17 + k, layer.pad7[k]);
      }
      entryHeaders.add(rec.buffer.asUint8List());
      pixelPayloads.add(payloadBytes);
      cursor += payloadBytes.length;
    }

    final bodyBuilder = BytesBuilder(copy: false)
      ..add(entryHeaders.toBytes())
      ..add(const [0, 0])
      ..add(pixelPayloads.toBytes());
    final body = bodyBuilder.toBytes();
    final crc = Crc32.compute(body, 0);

    final hdr = ByteData(RleCodec.headerSize);
    hdr.setUint32(0, snNo, Endian.little);
    hdr.setUint32(4, body.length, Endian.little);
    hdr.setUint32(8, crc, Endian.little);
    hdr.setUint16(12, 240, Endian.little);
    hdr.setUint16(14, 280, Endian.little);
    hdr.setUint8(16, screenType);
    hdr.setUint8(17, 1); // has_bg = 1
    hdr.setUint8(18, isValidFlag);
    hdr.setUint8(19, 2); // RLE mode = 2
    for (var k = 0; k < 4; k++) {
      hdr.setUint8(20 + k, tail4[k]);
    }

    final fullBytes = Uint8List(RleCodec.headerSize + body.length);
    fullBytes.setRange(0, RleCodec.headerSize, hdr.buffer.asUint8List());
    fullBytes.setRange(RleCodec.headerSize, fullBytes.length, body);

    final validation = WatchfaceBinary.validate(fullBytes);
    return (binBytes: fullBytes, previewRgba: previewRgba, validation: validation);
  }

  /// Generates a complete fresh sprite set for any numeric/weekday/month/AM-PM/percent layer!
  static Future<List<Uint8List>> rasterizeTextFrames({
    required int typeId,
    required int width,
    required int height,
    required Color fillColor,
    required BinaryFontStyle fontStyle,
    double fontScale = 0.84,
    double strokeWidth = 0.0,
    Color strokeColor = const Color(0xFF141418),
    double glowRadius = 0.0,
    Color? glowColor,
    bool italic = false,
  }) async {
    final labels = _labelsForType(typeId);
    final frames = <Uint8List>[];
    final fontFamily = switch (fontStyle) {
      BinaryFontStyle.mono => 'monospace',
      BinaryFontStyle.serif => 'serif',
      _ => null,
    };
    final fontWeight = switch (fontStyle) {
      BinaryFontStyle.condensed => FontWeight.w800,
      BinaryFontStyle.rounded => FontWeight.w600,
      BinaryFontStyle.mono => FontWeight.w700,
      _ => FontWeight.w700,
    };

    for (final text in labels) {
      final recorder = ui.PictureRecorder();
      final c = Canvas(recorder, Rect.fromLTWH(0, 0, width.toDouble(), height.toDouble()));
      final baseSize = (height * fontScale).clamp(8.0, 220.0);

      void drawText(TextStyle style) {
        final tp = TextPainter(
          text: TextSpan(text: text, style: style),
          textDirection: TextDirection.ltr,
          maxLines: 1,
        )..layout();
        // Auto-fit horizontally if glyph is wider than frame box
        final scaleX = tp.width > (width - 2) ? (width - 2) / tp.width : 1.0;
        final scaleY = tp.height > (height - 2) ? (height - 2) / tp.height : 1.0;
        final s = math.min(scaleX, scaleY);
        c.save();
        c.translate(width / 2.0, height / 2.0);
        if (italic) {
          c.transform(Float64List.fromList([
            1, 0, 0, 0,
            -0.16, 1, 0, 0,
            0, 0, 1, 0,
            0, 0, 0, 1,
          ]));
        }
        c.scale(s, s);
        tp.paint(c, Offset(-tp.width / 2.0, -tp.height / 2.0));
        c.restore();
      }

      if (glowRadius > 0.2) {
        drawText(
          TextStyle(
            fontFamily: fontFamily,
            fontSize: baseSize,
            fontWeight: fontWeight,
            foreground: Paint()
              ..color = (glowColor ?? fillColor).withValues(alpha: 0.85)
              ..maskFilter = MaskFilter.blur(BlurStyle.normal, glowRadius),
          ),
        );
      }
      if (strokeWidth > 0.2) {
        drawText(
          TextStyle(
            fontFamily: fontFamily,
            fontSize: baseSize,
            fontWeight: fontWeight,
            foreground: Paint()
              ..style = PaintingStyle.stroke
              ..strokeWidth = strokeWidth * 2
              ..strokeJoin = StrokeJoin.round
              ..color = strokeColor,
          ),
        );
      }
      drawText(
        TextStyle(
          fontFamily: fontFamily,
          fontSize: baseSize,
          fontWeight: fontWeight,
          color: fillColor,
        ),
      );

      final pic = recorder.endRecording();
      final img = await pic.toImage(width, height);
      final bd = await img.toByteData(format: ui.ImageByteFormat.rawRgba);
      img.dispose();
      pic.dispose();
      final raw = bd!.buffer.asUint8List();
      frames.add(_thresholdColorkeyRgba(raw, alphaCutoff: 76));
    }
    return frames;
  }

  /// Generates a crisp anti-aliased analog hand (`Type 1/2/3`) in any of 5 horological styles!
  static Future<({Uint8List rgba, int width, int height, int pivotY})> rasterizeHandFrame({
    required BinaryHandStyle style,
    required int lengthUp,
    required int tailDown,
    required int halfWidth,
    required Color fillColor,
    required Color accentColor,
    Color outlineColor = const Color(0xFF16181E),
  }) async {
    final w = math.max(8, (halfWidth + 3) * 2).clamp(8, 64);
    final h = (lengthUp + tailDown + 6).clamp(16, 250);
    final pivY = (lengthUp + 3).clamp(4, h - 4);
    final cx = w / 2.0;
    final py = pivY.toDouble();
    const tipY = 3.0;
    final botY = (pivY + tailDown).toDouble();
    final hw = halfWidth.toDouble();

    final recorder = ui.PictureRecorder();
    final c = Canvas(recorder, Rect.fromLTWH(0, 0, w.toDouble(), h.toDouble()));
    final outlinePaint = Paint()..color = outlineColor..style = PaintingStyle.fill;
    final fillPaint = Paint()..color = fillColor..style = PaintingStyle.fill;
    final accentPaint = Paint()..color = accentColor..style = PaintingStyle.fill;

    switch (style) {
      case BinaryHandStyle.dauphine:
        final midY = py - lengthUp * 0.14;
        final full = Path()
          ..moveTo(cx, tipY)
          ..lineTo(cx + hw, midY)
          ..lineTo(cx + hw * 0.45, botY)
          ..lineTo(cx - hw * 0.45, botY)
          ..lineTo(cx - hw, midY)
          ..close();
        c.drawPath(full, outlinePaint);
        final leftFacet = Path()
          ..moveTo(cx, tipY + 1.5)
          ..lineTo(cx, botY - 1)
          ..lineTo(cx - hw * 0.35, botY - 1)
          ..lineTo(cx - math.max(1.5, hw - 1.2), midY)
          ..close();
        final rightFacet = Path()
          ..moveTo(cx, tipY + 1.5)
          ..lineTo(cx + math.max(1.5, hw - 1.2), midY)
          ..lineTo(cx + hw * 0.35, botY - 1)
          ..lineTo(cx, botY - 1)
          ..close();
        c.drawPath(leftFacet, fillPaint);
        c.drawPath(rightFacet, accentPaint);
      case BinaryHandStyle.sword:
        final shoulderY = tipY + lengthUp * 0.22;
        final body = Path()
          ..moveTo(cx, tipY)
          ..lineTo(cx + hw, shoulderY)
          ..lineTo(cx + hw * 0.72, botY)
          ..lineTo(cx - hw * 0.72, botY)
          ..lineTo(cx - hw, shoulderY)
          ..close();
        c.drawPath(body, outlinePaint);
        final inner = Path()
          ..moveTo(cx, tipY + 2)
          ..lineTo(cx + hw * 0.78, shoulderY)
          ..lineTo(cx + hw * 0.52, botY - 1.5)
          ..lineTo(cx - hw * 0.52, botY - 1.5)
          ..lineTo(cx - hw * 0.78, shoulderY)
          ..close();
        c.drawPath(inner, fillPaint);
        c.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTRB(cx - hw * 0.32, shoulderY + 3, cx + hw * 0.32, py - 8),
            Radius.circular(hw * 0.3),
          ),
          accentPaint,
        );
      case BinaryHandStyle.baton:
        c.drawRRect(
          RRect.fromRectAndRadius(Rect.fromLTRB(cx - hw, tipY, cx + hw, botY), Radius.circular(hw)),
          outlinePaint,
        );
        c.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTRB(cx - math.max(1.2, hw - 1.3), tipY + 1.3, cx + math.max(1.2, hw - 1.3), botY - 1.3),
            Radius.circular(hw),
          ),
          fillPaint,
        );
      case BinaryHandStyle.needle:
        final nw = math.max(1.1, hw * 0.45);
        c.drawRect(Rect.fromLTRB(cx - nw, tipY, cx + nw, botY), fillPaint);
        c.drawCircle(Offset(cx, botY - 3), math.max(2.2, nw * 1.9), fillPaint);
      case BinaryHandStyle.skeleton:
        final body = Path()
          ..moveTo(cx, tipY)
          ..lineTo(cx + hw, tipY + lengthUp * 0.28)
          ..lineTo(cx + hw * 0.65, botY)
          ..lineTo(cx - hw * 0.65, botY)
          ..lineTo(cx - hw, tipY + lengthUp * 0.28)
          ..close();
        c.drawPath(
          body,
          Paint()
            ..color = fillColor
            ..style = PaintingStyle.stroke
            ..strokeWidth = 2.4
            ..strokeJoin = StrokeJoin.round,
        );
        c.drawLine(Offset(cx, tipY + 3), Offset(cx, tipY + lengthUp * 0.28), accentPaint..strokeWidth = 2.0);
    }

    // Center hub pinion
    final hubR = math.max(3.2, hw * 0.85);
    c.drawCircle(Offset(cx, py), hubR, outlinePaint);
    c.drawCircle(Offset(cx, py), math.max(1.8, hubR - 1.4), accentPaint);

    final pic = recorder.endRecording();
    final img = await pic.toImage(w, h);
    final bd = await img.toByteData(format: ui.ImageByteFormat.rawRgba);
    img.dispose();
    pic.dispose();
    return (
      rgba: _thresholdColorkeyRgba(bd!.buffer.asUint8List(), alphaCutoff: 80),
      width: w,
      height: h,
      pivotY: pivY,
    );
  }

  /// Decodes any PNG/JPEG file bytes into a cover-cropped `240x280` opaque RGBA frame.
  static Future<Uint8List> decodeCoverImageToRgba(Uint8List imageBytes, {int targetW = 240, int targetH = 280}) async {
    final codec = await ui.instantiateImageCodec(imageBytes);
    final frame = await codec.getNextFrame();
    final src = frame.image;
    final recorder = ui.PictureRecorder();
    final c = Canvas(recorder, Rect.fromLTWH(0, 0, targetW.toDouble(), targetH.toDouble()));
    final scale = math.max(targetW / src.width, targetH / src.height);
    final dw = src.width * scale;
    final dh = src.height * scale;
    final ox = (targetW - dw) / 2.0;
    final oy = (targetH - dh) / 2.0;
    c.drawImageRect(
      src,
      Rect.fromLTWH(0, 0, src.width.toDouble(), src.height.toDouble()),
      Rect.fromLTWH(ox, oy, dw, dh),
      Paint()..filterQuality = FilterQuality.high,
    );
    final pic = recorder.endRecording();
    final outImg = await pic.toImage(targetW, targetH);
    final bd = await outImg.toByteData(format: ui.ImageByteFormat.rawRgba);
    src.dispose();
    outImg.dispose();
    pic.dispose();
    return Uint8List.fromList(bd!.buffer.asUint8List());
  }

  /// Encodes `240x280` RGBA8888 preview bytes to PNG bytes for `preview.png`.
  static Future<Uint8List> encodeRgbaToPng(Uint8List rgba, int width, int height) async {
    final completer = Completer<ui.Image>();
    ui.decodeImageFromPixels(rgba, width, height, ui.PixelFormat.rgba8888, completer.complete);
    final img = await completer.future;
    final bd = await img.toByteData(format: ui.ImageByteFormat.png);
    img.dispose();
    return bd!.buffer.asUint8List();
  }

  static List<String> _labelsForType(int typeId) {
    if (typeId == 15) {
      const d = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
      return [...d, ...d];
    }
    if (typeId == 12) {
      const m = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
      return [...m, ...m];
    }
    if (typeId == 16) return const ['AM', 'PM'];
    if (typeId == 34) return const ['%'];
    if (typeId == 29) return const ['_', ' '];
    return const ['-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':'];
  }
}

// -----------------------------------------------------------------------------
// Low-level RGB565 / Compositor / Resampler helpers
// -----------------------------------------------------------------------------

Uint8List _rgb565BeToEditableRgba(Uint8List rgb565, int w, int h, {required bool opaque}) {
  final out = Uint8List(w * h * 4);
  for (var i = 0; i < w * h; i++) {
    final hi = rgb565[i * 2];
    final lo = rgb565[i * 2 + 1];
    final v = (hi << 8) | lo;
    final o = i * 4;
    if (!opaque && v == 0) {
      out[o] = 0;
      out[o + 1] = 0;
      out[o + 2] = 0;
      out[o + 3] = 0;
    } else {
      final r5 = (v >> 11) & 0x1F;
      final g6 = (v >> 5) & 0x3F;
      final b5 = v & 0x1F;
      out[o] = (r5 * 255 + 15) ~/ 31;
      out[o + 1] = (g6 * 255 + 31) ~/ 63;
      out[o + 2] = (b5 * 255 + 15) ~/ 31;
      out[o + 3] = 255;
    }
  }
  return out;
}

Uint8List _rgbaToRgb565Be(Uint8List rgba, int w, int h, {required bool opaque}) {
  final out = Uint8List(w * h * 2);
  for (var i = 0; i < w * h; i++) {
    final o = i * 4;
    final a = rgba[o + 3];
    if (!opaque && a < 48) {
      out[i * 2] = 0;
      out[i * 2 + 1] = 0;
    } else {
      var r = rgba[o];
      var g = rgba[o + 1];
      var b = rgba[o + 2];
      var v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3);
      if (!opaque && v == 0) {
        v = ((16 >> 3) << 11) | ((16 >> 2) << 5) | (20 >> 3);
      }
      out[i * 2] = (v >> 8) & 0xFF;
      out[i * 2 + 1] = v & 0xFF;
    }
  }
  return out;
}

Uint8List _thresholdColorkeyRgba(Uint8List raw, {int alphaCutoff = 76}) {
  final out = Uint8List(raw.length);
  for (var i = 0; i < raw.length; i += 4) {
    final a = raw[i + 3];
    if (a < alphaCutoff) {
      out[i] = 0;
      out[i + 1] = 0;
      out[i + 2] = 0;
      out[i + 3] = 0;
    } else {
      var r = raw[i];
      var g = raw[i + 1];
      var b = raw[i + 2];
      if ((r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) {
        r = 16;
        g = 16;
        b = 20;
      }
      out[i] = r;
      out[i + 1] = g;
      out[i + 2] = b;
      out[i + 3] = 255;
    }
  }
  return out;
}

Uint8List _bilinearResizeRgba(Uint8List src, int sw, int sh, int dw, int dh, {required bool opaque}) {
  final out = Uint8List(dw * dh * 4);
  for (var y = 0; y < dh; y++) {
    final sy = (y + 0.5) * sh / dh - 0.5;
    final y0 = sy.floor().clamp(0, sh - 1);
    final y1 = (y0 + 1).clamp(0, sh - 1);
    final fy = (sy - y0).clamp(0.0, 1.0);
    for (var x = 0; x < dw; x++) {
      final sx = (x + 0.5) * sw / dw - 0.5;
      final x0 = sx.floor().clamp(0, sw - 1);
      final x1 = (x0 + 1).clamp(0, sw - 1);
      final fx = (sx - x0).clamp(0.0, 1.0);

      final i00 = (y0 * sw + x0) * 4;
      final i10 = (y0 * sw + x1) * 4;
      final i01 = (y1 * sw + x0) * 4;
      final i11 = (y1 * sw + x1) * 4;

      final w00 = (1 - fx) * (1 - fy);
      final w10 = fx * (1 - fy);
      final w01 = (1 - fx) * fy;
      final w11 = fx * fy;

      final a = src[i00 + 3] * w00 + src[i10 + 3] * w10 + src[i01 + 3] * w01 + src[i11 + 3] * w11;
      final di = (y * dw + x) * 4;
      if (!opaque && a < 110) {
        out[di] = 0;
        out[di + 1] = 0;
        out[di + 2] = 0;
        out[di + 3] = 0;
      } else {
        final denom = math.max(1.0, a);
        final r = ((src[i00] * src[i00 + 3] * w00 +
                    src[i10] * src[i10 + 3] * w10 +
                    src[i01] * src[i01 + 3] * w01 +
                    src[i11] * src[i11 + 3] * w11) /
                denom)
            .round()
            .clamp(0, 255);
        final g = ((src[i00 + 1] * src[i00 + 3] * w00 +
                    src[i10 + 1] * src[i10 + 3] * w10 +
                    src[i01 + 1] * src[i01 + 3] * w01 +
                    src[i11 + 1] * src[i11 + 3] * w11) /
                denom)
            .round()
            .clamp(0, 255);
        final b = ((src[i00 + 2] * src[i00 + 3] * w00 +
                    src[i10 + 2] * src[i10 + 3] * w10 +
                    src[i01 + 2] * src[i01 + 3] * w01 +
                    src[i11 + 2] * src[i11 + 3] * w11) /
                denom)
            .round()
            .clamp(0, 255);
        out[di] = (!opaque && (r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) ? 16 : r;
        out[di + 1] = (!opaque && (r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) ? 16 : g;
        out[di + 2] = (!opaque && (r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) ? 20 : b;
        out[di + 3] = 255;
      }
    }
  }
  return out;
}

void _blitOverlay(Uint8List dst, int dw, int dh, Uint8List src, int sw, int sh, int ox, int oy, {required bool opaque}) {
  for (var y = 0; y < sh; y++) {
    final dy = oy + y;
    if (dy < 0 || dy >= dh) continue;
    for (var x = 0; x < sw; x++) {
      final dx = ox + x;
      if (dx < 0 || dx >= dw) continue;
      final si = (y * sw + x) * 4;
      if (!opaque && src[si + 3] < 48) continue;
      final di = (dy * dw + dx) * 4;
      dst[di] = src[si];
      dst[di + 1] = src[si + 1];
      dst[di + 2] = src[si + 2];
      dst[di + 3] = 255;
    }
  }
}

void _blitRotatedHand(
  Uint8List dst,
  int dw,
  int dh,
  Uint8List hand,
  int hw,
  int hh,
  int cx,
  int cy,
  int pivotY,
  double angleDeg,
) {
  final rad = angleDeg * math.pi / 180.0;
  final cosA = math.cos(rad);
  final sinA = math.sin(rad);
  final hcx = hw / 2.0;
  final hcy = pivotY.toDouble();

  final maxR = math.max(pivotY, hh - pivotY) + hw;
  final minX = (cx - maxR).clamp(0, dw - 1);
  final maxX = (cx + maxR).clamp(0, dw - 1);
  final minY = (cy - maxR).clamp(0, dh - 1);
  final maxY = (cy + maxR).clamp(0, dh - 1);

  for (var dy = minY; dy <= maxY; dy++) {
    final relY = dy - cy;
    for (var dx = minX; dx <= maxX; dx++) {
      final relX = dx - cx;
      final sx = (relX * cosA + relY * sinA + hcx).round();
      final sy = (-relX * sinA + relY * cosA + hcy).round();
      if (sx < 0 || sx >= hw || sy < 0 || sy >= hh) continue;
      final si = (sy * hw + sx) * 4;
      if (hand[si + 3] < 48) continue;
      final di = (dy * dw + dx) * 4;
      dst[di] = hand[si];
      dst[di + 1] = hand[si + 1];
      dst[di + 2] = hand[si + 2];
      dst[di + 3] = 255;
    }
  }
}

void _paintWidgetLayer(
  Uint8List dst,
  int dw,
  int dh,
  EditableWatchfaceLayer l, {
  required int hour,
  required int minute,
  required int second,
  required int month,
  required int day,
  required int weekday,
  required int steps,
  required int heartRate,
  required int calories,
  required int battery,
  required int animTick,
}) {
  void drawDigitSeq(List<int> digits, {int startX = -1}) {
    final x0 = startX >= 0 ? startX : l.x;
    for (var i = 0; i < digits.length; i++) {
      final fi = (3 + digits[i]).clamp(0, l.frameCount - 1);
      final rgba = l.renderedFrameRgba(fi);
      _blitOverlay(dst, dw, dh, rgba, l.width, l.height, x0 + i * l.width, l.y, opaque: false);
    }
  }

  switch (l.typeId) {
    case 4:
      drawDigitSeq([hour ~/ 10, hour % 10]);
    case 5:
      drawDigitSeq([minute ~/ 10, minute % 10]);
    case 6:
      drawDigitSeq([second ~/ 10, second % 10]);
    case 11:
      drawDigitSeq([month ~/ 10, month % 10]);
    case 13:
      drawDigitSeq([day ~/ 10, day % 10]);
    case 57:
      drawDigitSeq([hour ~/ 10]);
    case 58:
      drawDigitSeq([hour % 10]);
    case 59:
      drawDigitSeq([minute ~/ 10]);
    case 60:
      drawDigitSeq([minute % 10]);
    case 12:
      final idx = (month - 1).clamp(0, l.frameCount - 1);
      _blitOverlay(dst, dw, dh, l.renderedFrameRgba(idx), l.width, l.height, l.x, l.y, opaque: false);
    case 15:
      // Frame 7..13 is English SUN..SAT on QCY GTS (0..6 Chinese or duplicate)
      final baseIdx = l.frameCount >= 14 ? 7 + (weekday % 7) : (weekday % l.frameCount);
      _blitOverlay(dst, dw, dh, l.renderedFrameRgba(baseIdx), l.width, l.height, l.x, l.y, opaque: false);
    case 16:
      final idx = (hour >= 12 ? 1 : 0).clamp(0, l.frameCount - 1);
      _blitOverlay(dst, dw, dh, l.renderedFrameRgba(idx), l.width, l.height, l.x, l.y, opaque: false);
    case 19:
      final s = heartRate.toString();
      final digs = [for (final c in s.codeUnits) (c - 48).clamp(0, 9)];
      final padX = l.x + ((3 - digs.length) * l.width) ~/ 2;
      drawDigitSeq(digs, startX: padX);
    case 25:
      final s = steps.toString();
      final digs = [for (final c in s.codeUnits) (c - 48).clamp(0, 9)];
      final padX = l.x + ((5 - digs.length) * l.width) ~/ 2;
      drawDigitSeq(digs, startX: padX);
    case 30:
      final s = calories.toString();
      final digs = [for (final c in s.codeUnits) (c - 48).clamp(0, 9)];
      final padX = l.x + ((4 - digs.length) * l.width) ~/ 2;
      drawDigitSeq(digs, startX: padX);
    case 33:
      final s = battery.clamp(0, 100).toString();
      final digs = [for (final c in s.codeUnits) (c - 48).clamp(0, 9)];
      final padX = l.x + (3 - digs.length) * l.width;
      drawDigitSeq(digs, startX: padX);
    case 32:
      final idx = ((battery / 100.0) * (l.frameCount - 1)).round().clamp(0, l.frameCount - 1);
      _blitOverlay(dst, dw, dh, l.renderedFrameRgba(idx), l.width, l.height, l.x, l.y, opaque: false);
    default:
      final fi = l.frameCount > 1 ? (animTick % l.frameCount) : 0;
      _blitOverlay(dst, dw, dh, l.renderedFrameRgba(fi), l.width, l.height, l.x, l.y, opaque: false);
  }
}
