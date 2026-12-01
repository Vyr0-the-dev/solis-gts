import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/data/repositories/watch_repository.dart';
import 'package:solis_gts/data/services/local_database_service.dart';
import 'package:solis_gts/data/services/native_ble_service.dart';
import 'package:solis_gts/data/services/native_health_service.dart';
import 'package:solis_gts/data/services/native_settings_service.dart';
import 'package:solis_gts/data/services/native_smart_service.dart';
import 'package:solis_gts/data/services/native_studio_service.dart';
import 'package:solis_gts/data/services/open_meteo_service.dart';
import 'package:solis_gts/data/services/qcy_store_service.dart';
import 'package:solis_gts/data/services/watchface_catalog_service.dart';
import 'package:solis_gts/domain/watchface/depth_watchface_compiler.dart';
import 'package:solis_gts/ui/core/solis_theme.dart';
import 'package:solis_gts/ui/features/watchfaces/depth_studio_view.dart';
import 'package:solis_gts/ui/features/watchfaces/studio_canvas_editor_view.dart';

Future<void> _loadRealSolisFonts() async {
  final jakarta = FontLoader('PlusJakartaSans');
  for (final f in [
    'assets/fonts/PlusJakartaSans-Regular.ttf',
    'assets/fonts/PlusJakartaSans-Medium.ttf',
    'assets/fonts/PlusJakartaSans-SemiBold.ttf',
    'assets/fonts/PlusJakartaSans-Bold.ttf',
    'assets/fonts/PlusJakartaSans-ExtraBold.ttf',
  ]) {
    final bytes = await File(f).readAsBytes();
    jakarta.addFont(Future.value(ByteData.sublistView(bytes)));
  }
  await jakarta.load();

  final mono = FontLoader('JetBrainsMono');
  for (final f in [
    'assets/fonts/JetBrainsMono-Regular.ttf',
    'assets/fonts/JetBrainsMono-SemiBold.ttf',
    'assets/fonts/JetBrainsMono-Bold.ttf',
  ]) {
    final bytes = await File(f).readAsBytes();
    mono.addFont(Future.value(ByteData.sublistView(bytes)));
  }
  await mono.load();

  final matFontFile =
      File('C:/src/flutter/bin/cache/artifacts/material_fonts/MaterialIcons-Regular.otf');
  if (matFontFile.existsSync()) {
    final matIcons = FontLoader('MaterialIcons');
    final bytes = await matFontFile.readAsBytes();
    matIcons.addFont(Future.value(ByteData.sublistView(bytes)));
    await matIcons.load();
  }
}

SolisWatchController _createTestController() {
  return SolisWatchController(
    bleService: NativeBleService(),
    dbService: LocalDatabaseService(),
    catalogService: WatchfaceCatalogService(),
    storeService: QcyStoreService(),
    studioService: NativeStudioService(),
    smartService: NativeSmartService(),
    weatherService: OpenMeteoService(),
    healthService: NativeHealthService(),
    settingsService: NativeSettingsService(),
  );
}

Future<void> _saveScreenshot(WidgetTester tester, GlobalKey key, String path) async {
  await tester.runAsync(() async {
    final boundary = key.currentContext!.findRenderObject()! as RenderRepaintBoundary;
    final img = await boundary.toImage(pixelRatio: 2.2);
    final bd = await img.toByteData(format: ui.ImageByteFormat.png);
    img.dispose();
    if (bd != null) {
      final f = File(path);
      f.parent.createSync(recursive: true);
      await f.writeAsBytes(bd.buffer.asUint8List(), flush: true);
    }
  });
}

void main() {
  const outDir =
      'C:/Users/feaz/.gemini/antigravity/brain/1d3e2567-0e4d-4657-8bef-1a023722cd20/scratch';

  setUpAll(() async {
    await _loadRealSolisFonts();
  });

  test('All 7 Horological Analog Hand Styles produce distinct non-identical pixel silhouettes',
      () async {
    const w = 23;
    const h = 92;
    const pivot = 72;
    final sprites = <StudioAnalogStyle, Uint8List>{};
    for (final st in StudioAnalogStyle.values) {
      sprites[st] = await DepthWatchfaceCompiler.renderAnalogHandRgba(
        width: w,
        height: h,
        pivotY: pivot,
        style: st,
        color: const Color(0xFFE8B959),
        accentColor: const Color(0xFFF0442C),
        isSecond: false,
      );
    }

    final styles = StudioAnalogStyle.values;
    expect(styles.length, equals(7));
    for (var i = 0; i < styles.length; i++) {
      for (var j = i + 1; j < styles.length; j++) {
        final a = sprites[styles[i]]!;
        final b = sprites[styles[j]]!;
        var diffPixels = 0;
        for (var p = 0; p < w * h; p++) {
          final o = p * 4;
          if ((a[o] - b[o]).abs() > 12 ||
              (a[o + 1] - b[o + 1]).abs() > 12 ||
              (a[o + 2] - b[o + 2]).abs() > 12 ||
              (a[o + 3] - b[o + 3]).abs() > 12) {
            diffPixels++;
          }
        }
        expect(
          diffPixels,
          greaterThan(25),
          reason: '${styles[i]} vs ${styles[j]} must have unmistakably distinct hand silhouettes!',
        );
      }
    }

    // Verify Skeleton hand has a TRUE hollow transparent interior cutout at mid-blade (cx=11, y=42)!
    const midIdx = (42 * w + 11) * 4 + 3;
    expect(sprites[StudioAnalogStyle.skeleton]![midIdx], equals(0));
    expect(sprites[StudioAnalogStyle.sword]![midIdx], equals(255));
    expect(sprites[StudioAnalogStyle.baton]![midIdx], equals(255));
  });

  testWidgets('Renders 7-way side-by-side live Analog Hand comparison sheet', (tester) async {
    await tester.binding.setSurfaceSize(const Size(920, 220));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final key = GlobalKey();

    await tester.pumpWidget(
      RepaintBoundary(
        key: key,
        child: MaterialApp(
          debugShowCheckedModeBanner: false,
          theme: SolisTheme.build(),
          home: Scaffold(
            backgroundColor: SolisColors.canvasBlack,
            body: Padding(
              padding: const EdgeInsets.all(10),
              child: Row(
                children: [
                  for (final item in [
                    (StudioAnalogStyle.sword, 'Kılıç'),
                    (StudioAnalogStyle.baton, 'Baton'),
                    (StudioAnalogStyle.skeleton, 'İskelet'),
                    (StudioAnalogStyle.breguet, 'Breguet'),
                    (StudioAnalogStyle.pilot, 'Pilot'),
                    (StudioAnalogStyle.diver, 'Diver'),
                    (StudioAnalogStyle.minimal, 'Minimal'),
                  ])
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 3),
                        child: Column(
                          children: [
                            Expanded(
                              child: ClipRRect(
                                borderRadius: BorderRadius.circular(18),
                                child: LiveStudioWatchCanvas(
                                  bgImage: null,
                                  fgImage: null,
                                  fgTintImage: null,
                                  isSegmenting: false,
                                  isTr: true,
                                  config: DepthStudioConfig(
                                    name: item.$2,
                                    backgroundPreset: StudioBackgroundPreset.amoledBlack,
                                    bezelStyle: StudioBezelStyle.hairlineRim,
                                    layout: StudioClockLayout.analog,
                                    analogStyle: item.$1,
                                    dialNumerals: StudioDialNumerals.roman,
                                    fontStyle: DepthFontStyle.serif,
                                    clockColor: const Color(0xFFE8B959),
                                    accentColor: const Color(0xFFF0442C),
                                    enableDepthLayer: false,
                                    clockTopY: 48,
                                    maskThreshold: 140,
                                    showDate: false,
                                    complications: const [],
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(height: 5),
                            Text(
                              item.$2,
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 200));
    await _saveScreenshot(tester, key, '$outDir/v3_analog_7hands_comparison.png');
  });

  testWidgets(
      'DepthStudioView v3.0 switches contextual dropdown inspectors per element and manages all 10 hardware telemetry widgets',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(411, 880));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    final controller = _createTestController();
    addTearDown(controller.dispose);
    final rootKey = GlobalKey();

    await tester.pumpWidget(
      RepaintBoundary(
        key: rootKey,
        child: MaterialApp(
          debugShowCheckedModeBanner: false,
          theme: SolisTheme.build(),
          home: DepthStudioView(controller: controller),
        ),
      ),
    );
    await tester.pump();
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 120)));
    await tester.pump(const Duration(milliseconds: 300));

    // 1. Default layer is 'Saat (Ana Kadran)' with clean Dropdown controls + sticky 'Derle & Yükle'
    expect(find.text('Saat (Ana Kadran)'), findsWidgets);
    expect(find.text('Derle & Yükle'), findsOneWidget);
    expect(find.text('Veri (3/10)'), findsOneWidget);
    await _saveScreenshot(tester, rootKey, '$outDir/v3_clock_inspector.png');

    // 2. Switch Active Layer Dropdown to 'Canlı Saniye (SS)' (while in Digital mode) -> verify Seconds-only options!
    await tester.tap(find.text('Saat (Ana Kadran)').first);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    await tester.tap(find.text('Canlı Saniye (SS)'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Canlı Akan Saniye (Donanım Type 6)'), findsOneWidget);
    await _saveScreenshot(tester, rootKey, '$outDir/v3_seconds_inspector.png');

    // Switch back to 'Saat (Ana Kadran)' -> open Clock Layout Dropdown -> select 'Analog Saat (İbreler)'!
    await tester.tap(find.text('Canlı Saniye (SS)').first);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    await tester.tap(find.text('Saat (Ana Kadran)'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));

    await tester.tap(find.text('Üst Üste (10 / 24)'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Saat Düzenini Seç'), findsOneWidget);
    expect(find.text('Analog Saat (İbreler)'), findsOneWidget);
    await _saveScreenshot(tester, rootKey, '$outDir/v3_dropdown_sheet.png');

    await tester.tap(find.text('Analog Saat (İbreler)'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Kılıç (Santos / Dauphine)'), findsOneWidget);
    await _saveScreenshot(tester, rootKey, '$outDir/v3_clock_analog_inspector.png');

    // 3. Switch Active Layer Dropdown to 'Tarih & Takvim' -> verify Date-only options!
    await tester.tap(find.text('Saat (Ana Kadran)').first);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    await tester.tap(find.text('Tarih & Takvim'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Tarih & Takvim Katmanı'), findsOneWidget);
    expect(find.text('Tam Tarih (SUN · 22 NOV)'), findsOneWidget);
    await _saveScreenshot(tester, rootKey, '$outDir/v3_date_inspector.png');

    // 4. Open '+ Veri (3/10)' Telemetry Component Manager Sheet -> Enable ALL 10 Hardware Widgets!
    await tester.tap(find.text('Veri (3/10)'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Telemetri & Donanım Bileşenleri'), findsOneWidget);
    expect(find.text('Tümünü Ekle'), findsOneWidget);

    await tester.tap(find.text('Tümünü Ekle'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.textContaining('10/10 aktif'), findsOneWidget);
    await _saveScreenshot(tester, rootKey, '$outDir/v3_telemetry_sheet_10of10.png');

    // Close Telemetry Manager Sheet via barrier tap at top, verify 'Veri (10/10)' badge!
    await tester.tapAt(const Offset(200, 40));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Veri (10/10)'), findsOneWidget);

    // 5. Switch Active Layer Dropdown to 'Nabız (BPM)' -> verify dedicated Telemetry Inspector!
    await tester.tap(find.text('Tarih & Takvim').first);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    await tester.scrollUntilVisible(
      find.text('Nabız (BPM)'),
      120,
      scrollable: find.byType(Scrollable).last,
    );
    await tester.pump(const Duration(milliseconds: 150));
    await tester.tap(find.text('Nabız (BPM)'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 350));
    expect(find.text('Tümüne Kopyala'), findsOneWidget);
    expect(find.text('İkon Üstte · Değer Altta'), findsOneWidget);
    await _saveScreenshot(tester, rootKey, '$outDir/v3_hr_telemetry_inspector.png');
  });
}
