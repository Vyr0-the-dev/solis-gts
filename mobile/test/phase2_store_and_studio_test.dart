import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/domain/models/qcy_store_models.dart';
import 'package:solis_gts/domain/watchface/depth_watchface_compiler.dart';
import 'package:solis_gts/domain/watchface/watchface_binary.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('QcyStoreModels parsing', () {
    test('Parses official WA22GTSA_35572 store catalog JSON cleanly', () {
      final catalog = QcyStoreCatalog.fromJson({
        'fetchedAtMs': 1795345000000,
        'styles': [
          {'styleType': 0, 'styleName': 'All'},
          {'styleType': 1, 'styleName': 'Modern and simple'},
        ],
        'dials': [
          {
            'id': 7487,
            'name': 'Bright moon in the sky',
            'preview': 'http://qcyimg.qcymall.com/watch_png_test.png',
            'url': 'http://qcyimg.qcymall.com/watch_bin_test.bin',
            'fileSize': '478.77KB   ',
            'downloads': 4856,
            'styleType': 1,
            'styleName': 'Modern simple',
            'resolution': '240*280',
          },
        ],
      });

      expect(catalog.styles.length, equals(2));
      expect(catalog.dials.length, equals(1));
      expect(catalog.dials.first.id, equals(7487));
      expect(catalog.dials.first.fileSizeLabel, equals('478.77KB'));
      expect(catalog.dials.first.downloads, equals(4856));
    });
  });

  group('DepthWatchfaceCompiler (On-Device Pro RLE .bin generator)', () {
    late Uint8List syntheticBg;
    late Uint8List syntheticPortraitMask;

    setUp(() {
      const w = DepthWatchfaceCompiler.screenW;
      const h = DepthWatchfaceCompiler.screenH;
      syntheticBg = Uint8List(w * h * 4);
      syntheticPortraitMask = Uint8List(w * h);

      for (var y = 0; y < h; y++) {
        for (var x = 0; x < w; x++) {
          final o = (y * w + x) * 4;
          syntheticBg[o] = (20 + (y * 30) ~/ h).clamp(0, 255);
          syntheticBg[o + 1] = (28 + (x * 20) ~/ w).clamp(0, 255);
          syntheticBg[o + 2] = (54 + (y * 40) ~/ h).clamp(0, 255);
          syntheticBg[o + 3] = 255;

          final dx = x - 120;
          final dy = y - 140;
          if (dx * dx + dy * dy <= 55 * 55 || (y >= 165 && x >= 55 && x <= 185)) {
            syntheticPortraitMask[y * w + x] = 240;
            syntheticBg[o] = y < 110 ? 0 : 185;
            syntheticBg[o + 1] = y < 110 ? 0 : 140;
            syntheticBg[o + 2] = y < 110 ? 0 : 120;
          }
        }
      }
    });

    for (final style in DepthFontStyle.values) {
      test('Compiles valid hardware-RLE Type 49 watchface for style=$style', () async {
        final compiled = await DepthWatchfaceCompiler.compile(
          bgRgba: syntheticBg,
          fgMask: syntheticPortraitMask,
          snNo: 0x00F10001 + style.index,
          config: DepthStudioConfig(
            name: 'Test $style',
            fontStyle: style,
            clockColor: const Color(0xFFFF3B1F),
            enableDepthLayer: true,
            clockTopY: 46,
            maskThreshold: 140,
            showDate: true,
            showBattery: true,
          ),
        );

        expect(compiled.hasDepthOverlay, isTrue);
        expect(compiled.depthBoxWidth, greaterThan(20));
        expect(compiled.depthBoxHeight, greaterThan(20));
        expect(compiled.binBytes.length, lessThan(compiled.rawSizeBytes));
        expect(compiled.binBytes.length, lessThan(WatchfaceBinary.maxFileSize));

        final validation = WatchfaceBinary.validate(compiled.binBytes);
        expect(validation.isValid, isTrue, reason: 'Errors: ${validation.errors}');
        expect(validation.header!.isCompressed, isTrue);
        expect(validation.header!.snNo, equals(0x00F10001 + style.index));
        expect(validation.entries.any((e) => e.typeId == 49), isTrue);
        expect(validation.entries.any((e) => e.typeId == 4), isTrue);
        expect(validation.entries.any((e) => e.typeId == 5), isTrue);
        expect(validation.entries.any((e) => e.typeId == 10), isTrue);
        expect(validation.entries.any((e) => e.typeId == 17), isTrue);
      });
    }

    test('Compiles photo-free Analog Hands (Types 1/2/3) + Roman Numerals + Santos R=38 Bezel', () async {
      final compiled = await DepthWatchfaceCompiler.compile(
        snNo: 0x00F10099,
        config: const DepthStudioConfig(
          name: 'Santos Horology Pro',
          backgroundPreset: StudioBackgroundPreset.washiPaper,
          bezelStyle: StudioBezelStyle.santosScrews,
          layout: StudioClockLayout.analog,
          analogStyle: StudioAnalogStyle.skeleton,
          dialNumerals: StudioDialNumerals.roman,
          fontStyle: DepthFontStyle.serif,
          clockColor: Color(0xFF193773),
          accentColor: Color(0xFFFF3B1F),
          enableDepthLayer: false,
          clockTopY: 48,
          maskThreshold: 140,
          showDate: true,
          complications: [
            StudioComplication.battery,
            StudioComplication.steps,
            StudioComplication.heartRate,
          ],
          complicationStyle: StudioComplicationStyle.glassPill,
        ),
      );
      final validation = WatchfaceBinary.validate(compiled.binBytes);
      expect(validation.isValid, isTrue, reason: 'Errors: ${validation.errors}');
      expect(validation.entries.any((e) => e.typeId == 1), isTrue);
      expect(validation.entries.any((e) => e.typeId == 2), isTrue);
      expect(validation.entries.any((e) => e.typeId == 3), isTrue);
      expect(validation.entries.any((e) => e.typeId == 12), isTrue);
      expect(validation.entries.any((e) => e.typeId == 19), isTrue);
      expect(validation.entries.any((e) => e.typeId == 25), isTrue);
      expect(validation.entries.any((e) => e.typeId == 33), isTrue);
    });

    test('Compiles Multi-Frame 2 Hz (500 ms) Animated GIF + 16-Bit Pixel-Art + Split-Tone Digits + 4 Complications', () async {
      const w = DepthWatchfaceCompiler.screenW;
      const h = DepthWatchfaceCompiler.screenH;
      final gifFrames = List<Uint8List>.generate(6, (f) {
        final frame = Uint8List(w * h * 4);
        for (var y = 0; y < h; y++) {
          for (var x = 0; x < w; x++) {
            final o = (y * w + x) * 4;
            frame[o] = ((x + f * 24) & 0xFF);
            frame[o + 1] = ((y + f * 16) & 0xFF);
            frame[o + 2] = 64;
            frame[o + 3] = 255;
          }
        }
        return frame;
      });

      final compiled = await DepthWatchfaceCompiler.compile(
        bgFramesRgba: gifFrames,
        snNo: 0x00F100C1,
        config: const DepthStudioConfig(
          name: 'Animated Pixel GIF',
          backgroundPreset: StudioBackgroundPreset.photo,
          imageFilter: StudioImageFilter.pixelArt16Bit,
          bezelStyle: StudioBezelStyle.tacticalBrackets,
          layout: StudioClockLayout.stacked,
          fontStyle: DepthFontStyle.pixelArt,
          digitTreatment: StudioDigitTreatment.splitTone,
          clockColor: Color(0xFFFFF3D1),
          minuteColor: Color(0xFFFF8A2B),
          accentColor: Color(0xFFF0442C),
          enableDepthLayer: false,
          clockTopY: 42,
          maskThreshold: 140,
          showDate: true,
          showLiveSeconds: true,
          complications: [
            StudioComplication.battery,
            StudioComplication.steps,
            StudioComplication.heartRate,
            StudioComplication.weather,
          ],
          complicationStyle: StudioComplicationStyle.tacticalBox,
        ),
      );

      expect(compiled.frameCount, greaterThan(1));
      expect(compiled.binBytes.length, lessThan(WatchfaceBinary.maxFileSize));
      final validation = WatchfaceBinary.validate(compiled.binBytes);
      expect(validation.isValid, isTrue, reason: 'Errors: ${validation.errors}');
      final bgEntry = validation.entries.firstWhere((e) => e.typeId == 17);
      expect(bgEntry.animationCnt, equals(compiled.frameCount));
      expect(bgEntry.animationTime, equals(500));

      // Split-tone HH vs MM must have distinct non-shared addresses
      final hourEntry = validation.entries.firstWhere((e) => e.typeId == 4);
      final minEntry = validation.entries.firstWhere((e) => e.typeId == 5);
      expect(hourEntry.picStartAddr, isNot(equals(minEntry.picStartAddr)));
    });

    test('Compiles all 6 Quick Pro Templates (including Outline & 2Hz Ambient FX) cleanly under 1 MiB', () async {
      for (final tpl in StudioQuickTemplate.values) {
        final cfg = DepthStudioConfig.fromQuickTemplate(tpl);
        final compiled = await DepthWatchfaceCompiler.compile(
          snNo: 0x00F10100 + tpl.index,
          config: cfg,
        );
        expect(compiled.binBytes.length, lessThan(WatchfaceBinary.maxFileSize));
        final validation = WatchfaceBinary.validate(compiled.binBytes);
        expect(validation.isValid, isTrue, reason: 'Template $tpl failed: ${validation.errors}');
        if (cfg.ambientEffect != StudioAmbientEffect.none) {
          final bgEntry = validation.entries.firstWhere((e) => e.typeId == 17);
          expect(bgEntry.animationCnt, equals(6));
          expect(bgEntry.animationTime, equals(500));
        }
      }
    });

    test('Compiles Stacked Layout with Live Seconds (Type 6 + Type 29 tick trigger) & Weather', () async {
      final compiled = await DepthWatchfaceCompiler.compile(
        snNo: 0x00F1009A,
        config: const DepthStudioConfig(
          name: 'AMOLED Stacked Live',
          backgroundPreset: StudioBackgroundPreset.amoledBlack,
          layout: StudioClockLayout.stacked,
          fontStyle: DepthFontStyle.dotMatrix,
          clockSize: StudioClockSize.large,
          clockColor: Color(0xFFF5F6F8),
          accentColor: Color(0xFFFF3B1F),
          enableDepthLayer: false,
          clockTopY: 40,
          maskThreshold: 140,
          showDate: true,
          showLiveSeconds: true,
          complications: [
            StudioComplication.weather,
            StudioComplication.calories,
          ],
        ),
      );
      final validation = WatchfaceBinary.validate(compiled.binBytes);
      expect(validation.isValid, isTrue, reason: 'Errors: ${validation.errors}');
      expect(validation.entries.any((e) => e.typeId == 6), isTrue);
      expect(validation.entries.any((e) => e.typeId == 29), isTrue);
      expect(validation.entries.any((e) => e.typeId == 21), isTrue);
      expect(validation.entries.any((e) => e.typeId == 22), isTrue);
      expect(validation.entries.any((e) => e.typeId == 30), isTrue);
    });

    test('Compiles custom Canvas Editor positions & continuous scales with safe 240x280 clamping', () async {
      final compiled = await DepthWatchfaceCompiler.compile(
        snNo: 0x00F1009B,
        config: const DepthStudioConfig(
          name: 'Custom Freeform Canvas',
          backgroundPreset: StudioBackgroundPreset.midnightIndigo,
          layout: StudioClockLayout.sideBySide,
          fontStyle: DepthFontStyle.grotesk,
          clockColor: Color(0xFFF5F6F8),
          accentColor: Color(0xFFFF3B1F),
          enableDepthLayer: false,
          clockTopY: 168,
          clockCenterX: 132,
          clockScale: 0.72,
          maskThreshold: 140,
          showDate: true,
          datePlacement: StudioElementPlacement(centerX: 120, topY: 120, scale: 1.25),
          showLiveSeconds: true,
          secondsPlacement: StudioElementPlacement(centerX: 205, topY: 22, scale: 1.35),
          complications: [
            StudioComplication.battery,
            StudioComplication.steps,
            StudioComplication.heartRate,
          ],
          complicationPlacements: {
            StudioComplication.battery: StudioElementPlacement(centerX: 40, topY: 20, scale: 1.2),
            StudioComplication.steps: StudioElementPlacement(centerX: 120, topY: 230, scale: 0.85),
            StudioComplication.heartRate: StudioElementPlacement(centerX: 200, topY: 230, scale: 1.15),
          },
        ),
      );
      final validation = WatchfaceBinary.validate(compiled.binBytes);
      expect(validation.isValid, isTrue, reason: 'Errors: ${validation.errors}');
      for (final e in validation.entries) {
        expect(e.x, greaterThanOrEqualTo(0));
        expect(e.y, greaterThanOrEqualTo(0));
        expect(e.x, lessThan(240));
        expect(e.y, lessThan(280));
      }
      final hourEntry = validation.entries.firstWhere((e) => e.typeId == 4);
      final dateEntry = validation.entries.firstWhere((e) => e.typeId == 13);
      expect(hourEntry.y, greaterThanOrEqualTo(160));
      expect(dateEntry.y, equals(120));
    });

    test('Sweeping max scales across all 4 layouts never throws ArgumentError (grey-screen regression)', () {
      for (final layout in StudioClockLayout.values) {
        for (final scale in [0.55, 1.0, 1.35, 1.45, 2.0]) {
          final cfg = DepthStudioConfig(
            name: 'Sweep',
            backgroundPreset: StudioBackgroundPreset.photo,
            layout: layout,
            fontStyle: DepthFontStyle.grotesk,
            clockColor: const Color(0xFFFFFFFF),
            enableDepthLayer: true,
            clockTopY: 180,
            clockCenterX: 120,
            clockScale: scale,
            maskThreshold: 140,
            showDate: true,
            datePlacement: const StudioElementPlacement(centerX: 120, topY: 14, scale: 1.45),
            showLiveSeconds: true,
            secondsPlacement: const StudioElementPlacement(centerX: 120, topY: 200, scale: 1.65),
            complications: const [
              StudioComplication.battery,
              StudioComplication.steps,
              StudioComplication.heartRate,
              StudioComplication.weather,
            ],
          );
          final clock = DepthWatchfaceCompiler.resolveClockBox(cfg);
          expect(clock.bandX, greaterThanOrEqualTo(0));
          expect(clock.bandX + clock.bandW, lessThanOrEqualTo(240));
          expect(clock.bandY, greaterThanOrEqualTo(0));
          expect(clock.bandY + clock.bandH, lessThanOrEqualTo(280));
          final sec = DepthWatchfaceCompiler.resolveSecondsBox(cfg);
          expect(sec.x + sec.totalW, lessThanOrEqualTo(240));
          final dt = DepthWatchfaceCompiler.resolveDateBox(cfg);
          expect(dt.x + dt.totalW, lessThanOrEqualTo(240));
        }
      }
    });

    test('transformPhotoAndMask zooms & pans photo and ML Kit mask synchronously', () {
      const w = DepthWatchfaceCompiler.screenW;
      const h = DepthWatchfaceCompiler.screenH;
      final bg = Uint8List(w * h * 4);
      final mask = Uint8List(w * h);
      for (var y = 130; y < 150; y++) {
        for (var x = 110; x < 130; x++) {
          final idx = y * w + x;
          bg[idx * 4] = 255;
          bg[idx * 4 + 3] = 255;
          mask[idx] = 255;
        }
      }
      final (outBg, outMask) = DepthWatchfaceCompiler.transformPhotoAndMask(
        bgRgba: bg,
        fgMask: mask,
        zoom: 2.0,
        offsetX: 20.0,
        offsetY: -10.0,
      );
      const shiftedIdx = 130 * w + 140;
      expect(outBg[shiftedIdx * 4], greaterThan(240));
      expect(outMask[shiftedIdx], greaterThan(240));
    });

    test('Compiles ALL 10 Hardware Telemetry Widgets + Numeric Slash Date + Custom Seconds simultaneously under 34-entry limit', () async {
      final compiled = await DepthWatchfaceCompiler.compile(
        snNo: 0x00F10300,
        config: const DepthStudioConfig(
          name: 'Full 10 Telemetry Studio v3',
          backgroundPreset: StudioBackgroundPreset.amoledBlack,
          bezelStyle: StudioBezelStyle.minuteTrack,
          layout: StudioClockLayout.sideBySide,
          fontStyle: DepthFontStyle.mono,
          colonStyle: StudioColonStyle.centerDot,
          clockColor: Color(0xFFF5F6F8),
          accentColor: Color(0xFFF0442C),
          enableDepthLayer: false,
          clockTopY: 56,
          clockScale: 0.90,
          maskThreshold: 140,
          showDate: true,
          dateFormat: StudioDateFormat.numericSlash,
          dateFontStyle: DepthFontStyle.dotMatrix,
          dateColor: Color(0xFFE8B959),
          dateContainerStyle: StudioComplicationStyle.glassPill,
          showLiveSeconds: true,
          secondsFontStyle: DepthFontStyle.pixelArt,
          secondsColor: Color(0xFFF0442C),
          secondsContainerStyle: StudioComplicationStyle.tacticalBox,
          complications: StudioComplication.values,
          complicationSpecs: {
            StudioComplication.heartRate: StudioComplicationSpec(
              layoutMode: ComplicationLayoutMode.iconLeft,
              iconVariant: ComplicationIconVariant.technical,
              containerStyle: StudioComplicationStyle.circularPod,
              fontStyle: DepthFontStyle.mono,
              valueColor: Color(0xFFFFFFFF),
              accentColor: Color(0xFFFF375F),
              livePulseIcon: true,
            ),
            StudioComplication.stepGoalGauge: StudioComplicationSpec(
              iconVariant: ComplicationIconVariant.classic,
              containerStyle: StudioComplicationStyle.minimal,
              accentColor: Color(0xFF2AD882),
            ),
          },
        ),
      );

      expect(compiled.binBytes.length, lessThan(WatchfaceBinary.maxFileSize));
      final validation = WatchfaceBinary.validate(compiled.binBytes);
      expect(validation.isValid, isTrue, reason: 'Errors: ${validation.errors}');
      expect(validation.entries.length, lessThanOrEqualTo(34));

      // Verify all disjoint hardware sprite types exist cleanly in the compiled binary!
      const expectedTypes = [
        4, 5, // HH, MM
        6, 29, // Live seconds + continuous refresh trigger
        8, // Battery Bar (5 frames)
        9, // Bluetooth Link (2 frames)
        10, 17, // Preview + Background
        11, 13, 14, // Numeric slash date (MM / DD)
        16, // AM/PM (4 frames)
        18, 19, // Live pulsing PPG heart icon + BPM digits
        20, 21, 22, // 16-frame Weather icon + Temp + Unit
        25, // Steps
        30, // Calories
        32, // 11-frame Step Goal Gauge
        33, 34, // Battery % + symbol
        47, 48, // Distance + KM/MI unit
      ];
      for (final t in expectedTypes) {
        expect(
          validation.entries.any((e) => e.typeId == t),
          isTrue,
          reason: 'Missing expected hardware sprite Type $t in 10-widget Studio v3 compile!',
        );
      }

      expect(validation.entries.firstWhere((e) => e.typeId == 8).animationCnt, equals(5));
      expect(validation.entries.firstWhere((e) => e.typeId == 9).animationCnt, equals(2));
      expect(validation.entries.firstWhere((e) => e.typeId == 16).animationCnt, equals(4));
      expect(validation.entries.firstWhere((e) => e.typeId == 20).animationCnt, equals(16));
      expect(validation.entries.firstWhere((e) => e.typeId == 32).animationCnt, equals(11));
      expect(validation.entries.firstWhere((e) => e.typeId == 48).animationCnt, equals(4));
    });
  });
}
