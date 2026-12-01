import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import 'crc32.dart';
import 'rle_codec.dart';
import 'watchface_binary.dart';

enum DepthFontStyle {
  grotesk,
  serif,
  dotMatrix,
  mono,
  thin,
  pixelArt,
}

enum StudioBackgroundPreset {
  photo,
  amoledBlack,
  emeraldFume,
  midnightIndigo,
  crimsonEmber,
  washiPaper,
  brushedTitanium,
  carbonWeave,
  sunburstSlate,
  cyberGrid,
  sakuraNight,
}

enum StudioImageFilter {
  natural,
  pixelArt16Bit,
  editorialNoir,
  cyberpunkNeon,
  warmCinema,
}

enum StudioAmbientEffect {
  none,
  sakuraPetals,
  campfireEmbers,
  starfieldTwinkle,
  cyberScanSweep,
}

enum StudioBezelStyle {
  none,
  hairlineRim,
  santosScrews,
  minuteTrack,
  tacticalBrackets,
}

enum StudioDigitTreatment {
  solid,
  outline,
  splitTone,
  softGlow,
}

enum StudioColonStyle {
  colon,
  centerDot,
  verticalBar,
  hidden,
}

enum StudioClockLayout {
  sideBySide,
  stacked,
  editorialLeft,
  analog,
}

enum StudioAnalogStyle {
  sword,
  baton,
  minimal,
  skeleton,
  breguet,
  pilot,
  diver,
}

enum StudioDialNumerals {
  ticks,
  roman,
  arabic,
  hoursOnly,
  none,
}

enum StudioClockSize {
  small,
  medium,
  large,
}

enum StudioDateFormat {
  weekdayDayMonth, // SUN · 22 NOV (Types 15 + 13 + 12)
  dayMonth, // 22 NOV (Types 13 + 12)
  weekdayDay, // SUN · 22 (Types 15 + 13)
  numericSlash, // 11 / 22 (Types 11 + 14 + 13)
  dayOnlyWindow, // 22 (Type 13 horological date window)
}

/// All 10 verified QCY Watch GTS (`RH303LDV002985`) hardware telemetry & status widgets!
/// Uses disjoint firmware `type_id`s so ALL 10 can be placed simultaneously on a single watchface!
enum StudioComplication {
  battery, // Types 33 + 34 (84%)
  steps, // Type 25 (8420)
  heartRate, // Type 19 + optional live Type 18 (72 BPM)
  calories, // Type 30 (412 KCAL)
  weather, // Types 20 + 21 + 22 (16-icon Weather + 22°C/°F)
  distance, // Types 47 + 48 (6.42 KM/MI)
  batteryBar, // Type 8 (5-stage dynamic hardware Battery Bar/Gauge)
  stepGoalGauge, // Type 32 (11-stage 0..100% dynamic Step Goal Ring/Bar)
  bluetooth, // Type 9 (2-frame dynamic Bluetooth Link Indicator)
  amPm, // Type 16 (4-frame dynamic 12h AM/PM Indicator)
}

enum StudioComplicationStyle {
  minimal,
  glassPill,
  tacticalBox,
  circularPod,
  underlineAccent,
}

enum ComplicationLayoutMode {
  iconTop,
  iconLeft,
  labelTop,
  valueOnly,
}

enum ComplicationIconVariant {
  classic,
  modernOutline,
  technical,
  minimalBadge,
}

/// Per-telemetry-widget customization spec (layout, icon variant, container, font, colors).
class StudioComplicationSpec {
  const StudioComplicationSpec({
    this.layoutMode = ComplicationLayoutMode.iconTop,
    this.iconVariant = ComplicationIconVariant.classic,
    this.containerStyle,
    this.fontStyle,
    this.valueColor,
    this.accentColor,
    this.livePulseIcon = false,
  });

  final ComplicationLayoutMode layoutMode;
  final ComplicationIconVariant iconVariant;
  final StudioComplicationStyle? containerStyle; // null = inherit global complicationStyle
  final DepthFontStyle? fontStyle; // null = mono
  final Color? valueColor; // null = auto contrast on background
  final Color? accentColor; // null = global accentColor
  final bool livePulseIcon; // For HR: enables Type 18 animated sensor icon

  StudioComplicationSpec copyWith({
    ComplicationLayoutMode? layoutMode,
    ComplicationIconVariant? iconVariant,
    StudioComplicationStyle? containerStyle,
    bool clearContainerStyle = false,
    DepthFontStyle? fontStyle,
    bool clearFontStyle = false,
    Color? valueColor,
    bool clearValueColor = false,
    Color? accentColor,
    bool clearAccentColor = false,
    bool? livePulseIcon,
  }) {
    return StudioComplicationSpec(
      layoutMode: layoutMode ?? this.layoutMode,
      iconVariant: iconVariant ?? this.iconVariant,
      containerStyle: clearContainerStyle ? null : (containerStyle ?? this.containerStyle),
      fontStyle: clearFontStyle ? null : (fontStyle ?? this.fontStyle),
      valueColor: clearValueColor ? null : (valueColor ?? this.valueColor),
      accentColor: clearAccentColor ? null : (accentColor ?? this.accentColor),
      livePulseIcon: livePulseIcon ?? this.livePulseIcon,
    );
  }
}

enum StudioQuickTemplate {
  editorialDepth,
  pixelCampfire,
  santosLuxury,
  nothingCyber,
  hollowNeon,
  sakuraRonin,
}

/// Free-form 240x280 watch-pixel placement & continuous scale for any watchface element.
class StudioElementPlacement {
  const StudioElementPlacement({
    required this.centerX,
    required this.topY,
    this.scale = 1.0,
  });

  final int centerX;
  final int topY;
  final double scale;

  StudioElementPlacement copyWith({
    int? centerX,
    int? topY,
    double? scale,
  }) {
    return StudioElementPlacement(
      centerX: centerX ?? this.centerX,
      topY: topY ?? this.topY,
      scale: scale ?? this.scale,
    );
  }
}

class ResolvedClockBox {
  const ResolvedClockBox({
    required this.isAnalog,
    required this.digitW,
    required this.digitH,
    required this.fontSize,
    required this.hourX,
    required this.hourY,
    required this.minX,
    required this.minY,
    required this.colonX,
    required this.colonW,
    required this.bandX,
    required this.bandY,
    required this.bandW,
    required this.bandH,
    required this.analogCx,
    required this.analogCy,
    required this.analogRadius,
    required this.scale,
  });

  final bool isAnalog;
  final int digitW;
  final int digitH;
  final double fontSize;
  final int hourX;
  final int hourY;
  final int minX;
  final int minY;
  final int colonX;
  final int colonW;
  final int bandX;
  final int bandY;
  final int bandW;
  final int bandH;
  final int analogCx;
  final int analogCy;
  final double analogRadius;
  final double scale;

  int get centerX => bandX + bandW ~/ 2;
}

class ResolvedSecondsBox {
  const ResolvedSecondsBox({
    required this.x,
    required this.y,
    required this.digitW,
    required this.digitH,
    required this.scale,
  });

  final int x;
  final int y;
  final int digitW;
  final int digitH;
  final double scale;

  int get totalW => digitW * 2;
  int get totalH => digitH;
  int get centerX => x + totalW ~/ 2;
}

class ResolvedDateBox {
  const ResolvedDateBox({
    required this.x,
    required this.y,
    required this.totalW,
    required this.height,
    required this.weekdayX,
    required this.dayX,
    required this.monthX,
    required this.dot1X,
    required this.dot2X,
    required this.dotY,
    required this.wordW,
    required this.digitW,
    required this.scale,
    required this.format,
  });

  final int x;
  final int y;
  final int totalW;
  final int height;
  final int weekdayX;
  final int dayX;
  final int monthX;
  final int dot1X;
  final int dot2X;
  final int dotY;
  final int wordW;
  final int digitW;
  final double scale;
  final StudioDateFormat format;

  int get centerX => x + totalW ~/ 2;
}

class ResolvedComplicationBox {
  const ResolvedComplicationBox({
    required this.complication,
    required this.centerX,
    required this.topY,
    required this.headerY,
    required this.valueY,
    required this.digitW,
    required this.digitH,
    required this.headerH,
    required this.boxW,
    required this.boxH,
    required this.scale,
    required this.layoutMode,
  });

  final StudioComplication complication;
  final int centerX;
  final int topY;
  final int headerY;
  final int valueY;
  final int digitW;
  final int digitH;
  final int headerH;
  final int boxW;
  final int boxH;
  final double scale;
  final ComplicationLayoutMode layoutMode;

  int get labelY => headerY;
  int get labelH => headerH;
  int get leftX => (centerX - boxW ~/ 2).clamp(2, DepthWatchfaceCompiler.screenW - boxW - 2);
}

class DepthStudioConfig {
  const DepthStudioConfig({
    required this.name,
    required this.fontStyle,
    required this.clockColor,
    required this.enableDepthLayer,
    required this.clockTopY,
    required this.maskThreshold,
    this.backgroundPreset = StudioBackgroundPreset.photo,
    this.imageFilter = StudioImageFilter.natural,
    this.ambientEffect = StudioAmbientEffect.none,
    this.bezelStyle = StudioBezelStyle.none,
    this.digitTreatment = StudioDigitTreatment.solid,
    this.colonStyle = StudioColonStyle.colon,
    this.layout = StudioClockLayout.sideBySide,
    this.analogStyle = StudioAnalogStyle.sword,
    this.dialNumerals = StudioDialNumerals.ticks,
    this.clockSize = StudioClockSize.medium,
    this.minuteColor,
    this.secondHandColor,
    this.accentColor = const Color(0xFFFF3B1F),
    this.bgDimming = 0.12,
    this.bgContrast = 1.0,
    this.bgVignette = 0.16,
    this.showDate = true,
    this.dateFormat = StudioDateFormat.weekdayDayMonth,
    this.dateFontStyle = DepthFontStyle.grotesk,
    this.dateColor,
    this.dateContainerStyle = StudioComplicationStyle.minimal,
    this.showBattery = true,
    this.showLiveSeconds = false,
    this.secondsFontStyle,
    this.secondsColor,
    this.secondsContainerStyle = StudioComplicationStyle.minimal,
    this.showAnalogTicks = true,
    this.complications = const [StudioComplication.battery],
    this.complicationStyle = StudioComplicationStyle.minimal,
    this.complicationSpecs = const {},
    this.clockCenterX,
    this.clockScale,
    this.analogCenterY = 140,
    this.secondsPlacement,
    this.datePlacement = const StudioElementPlacement(centerX: 120, topY: 14, scale: 1.0),
    this.complicationPlacements = const {},
    this.photoZoom = 1.0,
    this.photoOffsetX = 0.0,
    this.photoOffsetY = 0.0,
  });

  final String name;
  final DepthFontStyle fontStyle;
  final Color clockColor;
  final Color? minuteColor;
  final Color? secondHandColor;
  final Color accentColor;
  final bool enableDepthLayer;
  final int clockTopY; // 8..210
  final int maskThreshold; // 50..235
  final StudioBackgroundPreset backgroundPreset;
  final StudioImageFilter imageFilter;
  final StudioAmbientEffect ambientEffect;
  final StudioBezelStyle bezelStyle;
  final StudioDigitTreatment digitTreatment;
  final StudioColonStyle colonStyle;
  final StudioClockLayout layout;
  final StudioAnalogStyle analogStyle;
  final StudioDialNumerals dialNumerals;
  final StudioClockSize clockSize;
  final double bgDimming;
  final double bgContrast;
  final double bgVignette;

  // Independent Date Layer properties
  final bool showDate;
  final StudioDateFormat dateFormat;
  final DepthFontStyle dateFontStyle;
  final Color? dateColor;
  final StudioComplicationStyle dateContainerStyle;

  // Independent Seconds Layer properties
  final bool showBattery;
  final bool showLiveSeconds;
  final DepthFontStyle? secondsFontStyle;
  final Color? secondsColor;
  final StudioComplicationStyle secondsContainerStyle;

  final bool showAnalogTicks;

  // All 10 Telemetry Widgets supported simultaneously!
  final List<StudioComplication> complications;
  final StudioComplicationStyle complicationStyle;
  final Map<StudioComplication, StudioComplicationSpec> complicationSpecs;

  final int? clockCenterX;
  final double? clockScale;
  final int analogCenterY;
  final StudioElementPlacement? secondsPlacement;
  final StudioElementPlacement datePlacement;
  final Map<StudioComplication, StudioElementPlacement> complicationPlacements;
  final double photoZoom;
  final double photoOffsetX;
  final double photoOffsetY;

  Color get effectiveMinuteColor => minuteColor ?? accentColor;
  Color get effectiveSecondHandColor => secondHandColor ?? accentColor;
  Color get effectiveSecondsColor => secondsColor ?? accentColor;
  DepthFontStyle get effectiveSecondsFont =>
      secondsFontStyle ??
      switch (fontStyle) {
        DepthFontStyle.dotMatrix => DepthFontStyle.dotMatrix,
        DepthFontStyle.pixelArt => DepthFontStyle.pixelArt,
        _ => DepthFontStyle.mono,
      };

  StudioComplicationSpec specFor(StudioComplication comp) =>
      complicationSpecs[comp] ?? const StudioComplicationSpec();

  StudioComplicationStyle containerStyleFor(StudioComplication comp) =>
      complicationSpecs[comp]?.containerStyle ?? complicationStyle;

  bool get isAnimated => ambientEffect != StudioAmbientEffect.none;

  double get effectiveClockScale {
    if (clockScale != null) return clockScale!.clamp(0.55, 1.45);
    return switch (clockSize) {
      StudioClockSize.small => 0.84,
      StudioClockSize.medium => 1.0,
      StudioClockSize.large => 1.12,
    };
  }

  /// Up to ALL 10 distinct hardware telemetry widgets simultaneously (zero artificial 3-4 cap!).
  List<StudioComplication> get effectiveComplications {
    if (complications.isNotEmpty) {
      final unique = <StudioComplication>[];
      for (final c in complications) {
        if (!unique.contains(c)) unique.add(c);
      }
      return unique;
    }
    return showBattery ? const [StudioComplication.battery] : const [];
  }

  static DepthStudioConfig fromQuickTemplate(StudioQuickTemplate template) {
    return switch (template) {
      StudioQuickTemplate.editorialDepth => const DepthStudioConfig(
          name: 'Editorial Studio',
          backgroundPreset: StudioBackgroundPreset.emeraldFume,
          layout: StudioClockLayout.stacked,
          fontStyle: DepthFontStyle.grotesk,
          digitTreatment: StudioDigitTreatment.softGlow,
          bezelStyle: StudioBezelStyle.hairlineRim,
          clockSize: StudioClockSize.large,
          clockColor: Color(0xFFF5F6F8),
          accentColor: Color(0xFFF0442C),
          enableDepthLayer: true,
          clockTopY: 46,
          maskThreshold: 140,
          bgDimming: 0.14,
          showDate: true,
          showLiveSeconds: true,
          secondsContainerStyle: StudioComplicationStyle.glassPill,
          complications: [
            StudioComplication.battery,
            StudioComplication.steps,
            StudioComplication.heartRate,
          ],
          complicationStyle: StudioComplicationStyle.glassPill,
        ),
      StudioQuickTemplate.pixelCampfire => const DepthStudioConfig(
          name: '16-Bit Ember RPG',
          backgroundPreset: StudioBackgroundPreset.crimsonEmber,
          imageFilter: StudioImageFilter.pixelArt16Bit,
          ambientEffect: StudioAmbientEffect.campfireEmbers,
          bezelStyle: StudioBezelStyle.tacticalBrackets,
          layout: StudioClockLayout.sideBySide,
          fontStyle: DepthFontStyle.pixelArt,
          digitTreatment: StudioDigitTreatment.splitTone,
          clockSize: StudioClockSize.medium,
          clockColor: Color(0xFFFFF3D1),
          minuteColor: Color(0xFFFF8A2B),
          accentColor: Color(0xFFFF5A36),
          enableDepthLayer: false,
          clockTopY: 56,
          maskThreshold: 140,
          showDate: true,
          showLiveSeconds: true,
          complications: [
            StudioComplication.batteryBar,
            StudioComplication.steps,
            StudioComplication.heartRate,
            StudioComplication.calories,
          ],
          complicationStyle: StudioComplicationStyle.tacticalBox,
        ),
      StudioQuickTemplate.santosLuxury => const DepthStudioConfig(
          name: 'Santos Horology',
          backgroundPreset: StudioBackgroundPreset.washiPaper,
          bezelStyle: StudioBezelStyle.santosScrews,
          layout: StudioClockLayout.analog,
          analogStyle: StudioAnalogStyle.sword,
          dialNumerals: StudioDialNumerals.roman,
          showAnalogTicks: true,
          fontStyle: DepthFontStyle.serif,
          clockColor: Color(0xFF193773),
          accentColor: Color(0xFFC2362B),
          enableDepthLayer: false,
          clockTopY: 48,
          maskThreshold: 140,
          showDate: true,
          dateFormat: StudioDateFormat.dayOnlyWindow,
          dateContainerStyle: StudioComplicationStyle.tacticalBox,
          datePlacement: StudioElementPlacement(centerX: 120, topY: 196, scale: 1.05),
          complications: [StudioComplication.battery, StudioComplication.steps],
          complicationStyle: StudioComplicationStyle.minimal,
        ),
      StudioQuickTemplate.nothingCyber => const DepthStudioConfig(
          name: 'Monolith Telemetry',
          backgroundPreset: StudioBackgroundPreset.amoledBlack,
          bezelStyle: StudioBezelStyle.minuteTrack,
          layout: StudioClockLayout.editorialLeft,
          fontStyle: DepthFontStyle.dotMatrix,
          digitTreatment: StudioDigitTreatment.splitTone,
          clockSize: StudioClockSize.medium,
          clockColor: Color(0xFFF5F6F8),
          minuteColor: Color(0xFFF0442C),
          accentColor: Color(0xFFF0442C),
          enableDepthLayer: false,
          clockTopY: 48,
          maskThreshold: 140,
          showDate: true,
          showLiveSeconds: true,
          secondsContainerStyle: StudioComplicationStyle.tacticalBox,
          complications: [
            StudioComplication.weather,
            StudioComplication.stepGoalGauge,
            StudioComplication.battery,
            StudioComplication.distance,
          ],
          complicationStyle: StudioComplicationStyle.glassPill,
        ),
      StudioQuickTemplate.hollowNeon => const DepthStudioConfig(
          name: 'Cyber Hollow 2Hz',
          backgroundPreset: StudioBackgroundPreset.cyberGrid,
          ambientEffect: StudioAmbientEffect.cyberScanSweep,
          bezelStyle: StudioBezelStyle.tacticalBrackets,
          layout: StudioClockLayout.stacked,
          fontStyle: DepthFontStyle.grotesk,
          digitTreatment: StudioDigitTreatment.outline,
          clockSize: StudioClockSize.large,
          clockColor: Color(0xFF38BDF8),
          accentColor: Color(0xFFF0442C),
          enableDepthLayer: false,
          clockTopY: 44,
          maskThreshold: 140,
          showDate: true,
          showLiveSeconds: false,
          complications: [
            StudioComplication.bluetooth,
            StudioComplication.batteryBar,
            StudioComplication.heartRate,
            StudioComplication.steps,
          ],
          complicationStyle: StudioComplicationStyle.tacticalBox,
        ),
      StudioQuickTemplate.sakuraRonin => const DepthStudioConfig(
          name: 'Sakura Nocturne',
          backgroundPreset: StudioBackgroundPreset.sakuraNight,
          ambientEffect: StudioAmbientEffect.sakuraPetals,
          bezelStyle: StudioBezelStyle.hairlineRim,
          layout: StudioClockLayout.stacked,
          fontStyle: DepthFontStyle.serif,
          digitTreatment: StudioDigitTreatment.softGlow,
          clockSize: StudioClockSize.medium,
          clockColor: Color(0xFFFFF5F7),
          accentColor: Color(0xFFFF8FAB),
          enableDepthLayer: true,
          clockTopY: 46,
          maskThreshold: 140,
          showDate: true,
          showLiveSeconds: true,
          complications: [
            StudioComplication.weather,
            StudioComplication.battery,
            StudioComplication.steps,
          ],
          complicationStyle: StudioComplicationStyle.circularPod,
        ),
    };
  }

  DepthStudioConfig resetPlacements() {
    return copyWith(
      clockTopY: 48,
      clearClockCenterX: true,
      clearClockScale: true,
      analogCenterY: 140,
      clearSecondsPlacement: true,
      datePlacement: const StudioElementPlacement(centerX: 120, topY: 14, scale: 1.0),
      complicationPlacements: const {},
      photoZoom: 1.0,
      photoOffsetX: 0.0,
      photoOffsetY: 0.0,
    );
  }

  DepthStudioConfig copyWith({
    String? name,
    DepthFontStyle? fontStyle,
    Color? clockColor,
    Color? minuteColor,
    bool clearMinuteColor = false,
    Color? secondHandColor,
    bool clearSecondHandColor = false,
    Color? accentColor,
    bool? enableDepthLayer,
    int? clockTopY,
    int? maskThreshold,
    StudioBackgroundPreset? backgroundPreset,
    StudioImageFilter? imageFilter,
    StudioAmbientEffect? ambientEffect,
    StudioBezelStyle? bezelStyle,
    StudioDigitTreatment? digitTreatment,
    StudioColonStyle? colonStyle,
    StudioClockLayout? layout,
    StudioAnalogStyle? analogStyle,
    StudioDialNumerals? dialNumerals,
    StudioClockSize? clockSize,
    double? bgDimming,
    double? bgContrast,
    double? bgVignette,
    bool? showDate,
    StudioDateFormat? dateFormat,
    DepthFontStyle? dateFontStyle,
    Color? dateColor,
    bool clearDateColor = false,
    StudioComplicationStyle? dateContainerStyle,
    bool? showBattery,
    bool? showLiveSeconds,
    DepthFontStyle? secondsFontStyle,
    bool clearSecondsFontStyle = false,
    Color? secondsColor,
    bool clearSecondsColor = false,
    StudioComplicationStyle? secondsContainerStyle,
    bool? showAnalogTicks,
    List<StudioComplication>? complications,
    StudioComplicationStyle? complicationStyle,
    Map<StudioComplication, StudioComplicationSpec>? complicationSpecs,
    int? clockCenterX,
    bool clearClockCenterX = false,
    double? clockScale,
    bool clearClockScale = false,
    int? analogCenterY,
    StudioElementPlacement? secondsPlacement,
    bool clearSecondsPlacement = false,
    StudioElementPlacement? datePlacement,
    Map<StudioComplication, StudioElementPlacement>? complicationPlacements,
    double? photoZoom,
    double? photoOffsetX,
    double? photoOffsetY,
  }) {
    return DepthStudioConfig(
      name: name ?? this.name,
      fontStyle: fontStyle ?? this.fontStyle,
      clockColor: clockColor ?? this.clockColor,
      minuteColor: clearMinuteColor ? null : (minuteColor ?? this.minuteColor),
      secondHandColor: clearSecondHandColor ? null : (secondHandColor ?? this.secondHandColor),
      accentColor: accentColor ?? this.accentColor,
      enableDepthLayer: enableDepthLayer ?? this.enableDepthLayer,
      clockTopY: clockTopY ?? this.clockTopY,
      maskThreshold: maskThreshold ?? this.maskThreshold,
      backgroundPreset: backgroundPreset ?? this.backgroundPreset,
      imageFilter: imageFilter ?? this.imageFilter,
      ambientEffect: ambientEffect ?? this.ambientEffect,
      bezelStyle: bezelStyle ?? this.bezelStyle,
      digitTreatment: digitTreatment ?? this.digitTreatment,
      colonStyle: colonStyle ?? this.colonStyle,
      layout: layout ?? this.layout,
      analogStyle: analogStyle ?? this.analogStyle,
      dialNumerals: dialNumerals ?? this.dialNumerals,
      clockSize: clockSize ?? this.clockSize,
      bgDimming: bgDimming ?? this.bgDimming,
      bgContrast: bgContrast ?? this.bgContrast,
      bgVignette: bgVignette ?? this.bgVignette,
      showDate: showDate ?? this.showDate,
      dateFormat: dateFormat ?? this.dateFormat,
      dateFontStyle: dateFontStyle ?? this.dateFontStyle,
      dateColor: clearDateColor ? null : (dateColor ?? this.dateColor),
      dateContainerStyle: dateContainerStyle ?? this.dateContainerStyle,
      showBattery: showBattery ?? this.showBattery,
      showLiveSeconds: showLiveSeconds ?? this.showLiveSeconds,
      secondsFontStyle: clearSecondsFontStyle ? null : (secondsFontStyle ?? this.secondsFontStyle),
      secondsColor: clearSecondsColor ? null : (secondsColor ?? this.secondsColor),
      secondsContainerStyle: secondsContainerStyle ?? this.secondsContainerStyle,
      showAnalogTicks: showAnalogTicks ?? this.showAnalogTicks,
      complications: complications ?? this.complications,
      complicationStyle: complicationStyle ?? this.complicationStyle,
      complicationSpecs: complicationSpecs ?? this.complicationSpecs,
      clockCenterX: clearClockCenterX ? null : (clockCenterX ?? this.clockCenterX),
      clockScale: clearClockScale ? null : (clockScale ?? this.clockScale),
      analogCenterY: analogCenterY ?? this.analogCenterY,
      secondsPlacement: clearSecondsPlacement ? null : (secondsPlacement ?? this.secondsPlacement),
      datePlacement: datePlacement ?? this.datePlacement,
      complicationPlacements: complicationPlacements ?? this.complicationPlacements,
      photoZoom: photoZoom ?? this.photoZoom,
      photoOffsetX: photoOffsetX ?? this.photoOffsetX,
      photoOffsetY: photoOffsetY ?? this.photoOffsetY,
    );
  }
}

class CompiledDepthWatchface {
  const CompiledDepthWatchface({
    required this.snNo,
    required this.snNoHex,
    required this.binBytes,
    required this.rawSizeBytes,
    required this.previewRgba,
    required this.hasDepthOverlay,
    required this.depthBoxWidth,
    required this.depthBoxHeight,
    this.frameCount = 1,
  });

  final int snNo;
  final String snNoHex;
  final Uint8List binBytes;
  final int rawSizeBytes;
  final Uint8List previewRgba;
  final bool hasDepthOverlay;
  final int depthBoxWidth;
  final int depthBoxHeight;
  final int frameCount;
}

/// Comprehensive Studio v3.0 On-Device QCY Watch GTS (`240x280`, RLE `header[19]=2`) Compiler.
class DepthWatchfaceCompiler {
  static const int screenW = 240;
  static const int screenH = 280;
  static const double hardwareCornerRadius = 38.0;

  static const int digitW = 44;
  static const int digitH = 74;

  static const List<String> digit14Chars = [
    '-', '.', '/', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', ':',
  ];
  static const List<String> weekday14Labels = [
    'SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT',
    'SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT',
  ];
  static const List<String> month24Labels = [
    'JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC',
    'JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC',
  ];

  static const List<Color> paletteSwatches = [
    Color(0xFFF5F6F8),
    Color(0xFFF0442C),
    Color(0xFFE8B959),
    Color(0xFF38BDF8),
    Color(0xFF28C780),
    Color(0xFFFF8FAB),
    Color(0xFFFF8A2B),
    Color(0xFFB8C0CE),
    Color(0xFF6366F1),
    Color(0xFF193773),
  ];

  static const List<Color> accentSwatches = [
    Color(0xFFF0442C),
    Color(0xFFE8B959),
    Color(0xFF38BDF8),
    Color(0xFF28C780),
    Color(0xFFFF8FAB),
    Color(0xFFFF8A2B),
    Color(0xFFF5F6F8),
    Color(0xFFA855F7),
  ];

  static const List<int> _bayer4x4 = [
    0, 8, 2, 10,
    12, 4, 14, 6,
    3, 11, 1, 9,
    15, 7, 13, 5,
  ];

  static Future<List<Uint8List>> decodeAnimatedFramesRgba(
    Uint8List fileBytes, {
    int maxFrames = 8,
  }) async {
    final codec = await ui.instantiateImageCodec(fileBytes);
    try {
      final total = math.max(1, codec.frameCount);
      final targetCount = math.min(total, maxFrames.clamp(1, 10));
      final wantedIndices = <int>{};
      for (var i = 0; i < targetCount; i++) {
        wantedIndices.add(((i * total) / targetCount).floor().clamp(0, total - 1));
      }

      final framesOut = <Uint8List>[];
      for (var idx = 0; idx < total; idx++) {
        final frameInfo = await codec.getNextFrame();
        final srcImg = frameInfo.image;
        if (wantedIndices.contains(idx)) {
          final rgba = await _cropUiImageToWatchRgba(srcImg);
          framesOut.add(rgba);
        }
        srcImg.dispose();
        if (framesOut.length >= wantedIndices.length) break;
      }
      return framesOut;
    } finally {
      codec.dispose();
    }
  }

  static Future<Uint8List> _cropUiImageToWatchRgba(ui.Image src) async {
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder, const Rect.fromLTWH(0, 0, screenW * 1.0, screenH * 1.0));
    canvas.drawRect(
      const Rect.fromLTWH(0, 0, screenW * 1.0, screenH * 1.0),
      Paint()..color = Colors.black,
    );
    final srcW = src.width.toDouble();
    final srcH = src.height.toDouble();
    final scale = math.max(screenW / srcW, screenH / srcH);
    final drawW = srcW * scale;
    final drawH = srcH * scale;
    final dx = (screenW - drawW) / 2.0;
    final dy = (screenH - drawH) / 2.0;
    canvas.drawImageRect(
      src,
      Rect.fromLTWH(0, 0, srcW, srcH),
      Rect.fromLTWH(dx, dy, drawW, drawH),
      Paint()..filterQuality = FilterQuality.medium,
    );
    final pic = recorder.endRecording();
    final outImg = await pic.toImage(screenW, screenH);
    final bd = await outImg.toByteData(format: ui.ImageByteFormat.rawRgba);
    outImg.dispose();
    pic.dispose();
    return Uint8List.fromList(bd!.buffer.asUint8List());
  }

  static Uint8List generatePresetBackgroundRgba(StudioBackgroundPreset preset) {
    final out = Uint8List(screenW * screenH * 4);
    const cx = screenW / 2.0;
    const cy = screenH / 2.0;
    final maxDist = math.sqrt(cx * cx + cy * cy);

    for (var y = 0; y < screenH; y++) {
      final ny = y / (screenH - 1);
      for (var x = 0; x < screenW; x++) {
        final dx = x - cx;
        final dy = y - cy;
        final radial = (math.sqrt(dx * dx + dy * dy) / maxDist).clamp(0.0, 1.0);
        var r = 0;
        var g = 0;
        var b = 0;

        switch (preset) {
          case StudioBackgroundPreset.photo:
          case StudioBackgroundPreset.amoledBlack:
            r = 0;
            g = 0;
            b = 0;
            break;
          case StudioBackgroundPreset.emeraldFume:
            final glow = math.pow(1.0 - radial, 1.7).toDouble();
            r = (6 + 18 * glow).round();
            g = (18 + 68 * glow).round();
            b = (20 + 62 * glow).round();
            break;
          case StudioBackgroundPreset.midnightIndigo:
            final glow = math.pow(1.0 - radial, 1.5).toDouble();
            r = (8 + 20 * glow).round();
            g = (12 + 34 * glow).round();
            b = (26 + 82 * glow).round();
            break;
          case StudioBackgroundPreset.crimsonEmber:
            final glow = math.pow(1.0 - radial, 2.0).toDouble();
            r = (14 + 92 * glow).round();
            g = (8 + 18 * glow).round();
            b = (10 + 14 * glow).round();
            break;
          case StudioBackgroundPreset.washiPaper:
            final shade = 1.0 - 0.14 * ny;
            final grain = (((x * 19 + y * 37) ^ (x * y)) & 7) - 3;
            r = (230 * shade + grain).round().clamp(0, 255);
            g = (224 * shade + grain).round().clamp(0, 255);
            b = (212 * shade + grain).round().clamp(0, 255);
            break;
          case StudioBackgroundPreset.brushedTitanium:
            final base = 36 - (18 * ny);
            final streak = (math.sin(y * 1.45) * 3.0).round();
            r = (base + streak).round().clamp(0, 255);
            g = (base + 3 + streak).round().clamp(0, 255);
            b = (base + 8 + streak).round().clamp(0, 255);
            break;
          case StudioBackgroundPreset.carbonWeave:
            final cell = ((x ~/ 4) + (y ~/ 4)) & 1;
            final sub = ((x & 3) + (y & 3));
            final weave = cell == 0 ? (14 + sub * 2) : (8 + (6 - sub).abs() * 2);
            final vig = 1.0 - 0.35 * radial * radial;
            r = (weave * vig).round().clamp(0, 255);
            g = ((weave + 2) * vig).round().clamp(0, 255);
            b = ((weave + 6) * vig).round().clamp(0, 255);
            break;
          case StudioBackgroundPreset.sunburstSlate:
            final angle = math.atan2(dy, dx);
            final sheen = 0.5 + 0.5 * math.cos(angle * 2.0 - 0.65);
            final micro = 0.5 + 0.5 * math.sin(angle * 48.0);
            final v = (18 + 30 * sheen * (1.0 - 0.38 * radial) + 4 * micro).round();
            r = (v * 0.92).round().clamp(0, 255);
            g = v.clamp(0, 255);
            b = (v * 1.18).round().clamp(0, 255);
            break;
          case StudioBackgroundPreset.cyberGrid:
            r = (4 + 12 * (1.0 - ny)).round();
            g = (9 + 18 * (1.0 - radial)).round();
            b = (18 + 36 * (1.0 - radial)).round();
            if (x % 24 == 0 || y % 24 == 16) {
              final boost = y > 150 ? 34 : 18;
              r = (r + 4).clamp(0, 255);
              g = (g + boost).clamp(0, 255);
              b = (b + boost + 14).clamp(0, 255);
            }
            break;
          case StudioBackgroundPreset.sakuraNight:
            final sky = 1.0 - ny;
            final moon = math.pow(1.0 - radial, 2.2).toDouble();
            r = (14 + 28 * sky + 36 * moon).round().clamp(0, 255);
            g = (10 + 14 * sky + 18 * moon).round().clamp(0, 255);
            b = (24 + 44 * sky + 34 * moon).round().clamp(0, 255);
            break;
        }

        final o = (y * screenW + x) * 4;
        out[o] = r;
        out[o + 1] = g;
        out[o + 2] = b;
        out[o + 3] = 255;
      }
    }
    return out;
  }

  static Uint8List applyImageFilter(
    Uint8List srcRgba,
    StudioImageFilter filter, {
    double contrast = 1.0,
  }) {
    if (filter == StudioImageFilter.natural && (contrast - 1.0).abs() < 0.01) {
      return Uint8List.fromList(srcRgba);
    }

    final out = Uint8List(screenW * screenH * 4);
    final cFactor = contrast.clamp(0.75, 1.55);

    if (filter == StudioImageFilter.pixelArt16Bit) {
      const block = 2;
      final effC = (cFactor * 1.12).clamp(0.85, 1.65);
      for (var by = 0; by < screenH; by += block) {
        for (var bx = 0; bx < screenW; bx += block) {
          var sr = 0;
          var sg = 0;
          var sb = 0;
          var cnt = 0;
          for (var dy = 0; dy < block && by + dy < screenH; dy++) {
            for (var dx = 0; dx < block && bx + dx < screenW; dx++) {
              final o = ((by + dy) * screenW + (bx + dx)) * 4;
              sr += srcRgba[o];
              sg += srcRgba[o + 1];
              sb += srcRgba[o + 2];
              cnt++;
            }
          }
          var r = sr / cnt;
          var g = sg / cnt;
          var b = sb / cnt;
          r = (r - 128.0) * effC + 128.0;
          g = (g - 128.0) * effC + 128.0;
          b = (b - 128.0) * effC + 128.0;
          final luma = 0.299 * r + 0.587 * g + 0.114 * b;
          r = luma + (r - luma) * 1.26;
          g = luma + (g - luma) * 1.26;
          b = luma + (b - luma) * 1.26;

          final bayerIdx = (((by ~/ block) & 3) * 4) + ((bx ~/ block) & 3);
          final dither = (_bayer4x4[bayerIdx] - 7.5) * 2.1;
          final qr = (((r + dither).clamp(0.0, 255.0) / 16.0).round() * 16).clamp(0, 255);
          final qg = (((g + dither).clamp(0.0, 255.0) / 16.0).round() * 16).clamp(0, 255);
          final qb = (((b + dither).clamp(0.0, 255.0) / 16.0).round() * 16).clamp(0, 255);

          for (var dy = 0; dy < block && by + dy < screenH; dy++) {
            for (var dx = 0; dx < block && bx + dx < screenW; dx++) {
              final o = ((by + dy) * screenW + (bx + dx)) * 4;
              out[o] = qr;
              out[o + 1] = qg;
              out[o + 2] = qb;
              out[o + 3] = 255;
            }
          }
        }
      }
      return out;
    }

    for (var i = 0; i < screenW * screenH; i++) {
      final o = i * 4;
      var r = (srcRgba[o] - 128.0) * cFactor + 128.0;
      var g = (srcRgba[o + 1] - 128.0) * cFactor + 128.0;
      var b = (srcRgba[o + 2] - 128.0) * cFactor + 128.0;

      switch (filter) {
        case StudioImageFilter.natural:
        case StudioImageFilter.pixelArt16Bit:
          break;
        case StudioImageFilter.editorialNoir:
          final luma = 0.299 * r + 0.587 * g + 0.114 * b;
          final sCurve = ((luma - 128.0) * 1.22 + 124.0).clamp(0.0, 255.0);
          r = sCurve;
          g = sCurve;
          b = (sCurve * 1.03).clamp(0.0, 255.0);
          break;
        case StudioImageFilter.cyberpunkNeon:
          final luma = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0;
          r = r * 0.88 + (luma > 0.5 ? 36 * (luma - 0.5) : -12 * (0.5 - luma));
          g = g * 0.94 + (luma < 0.55 ? 16 * (0.55 - luma) : 6);
          b = b * 1.12 + 24;
          break;
        case StudioImageFilter.warmCinema:
          final luma = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0;
          r = r * 1.09 + 14 * luma;
          g = g * 1.01 + 4 * luma;
          b = b * 0.88 + 10 * (1.0 - luma);
          break;
      }

      out[o] = r.round().clamp(0, 255);
      out[o + 1] = g.round().clamp(0, 255);
      out[o + 2] = b.round().clamp(0, 255);
      out[o + 3] = 255;
    }
    return out;
  }

  static void paintAmbientEffectCanvas(
    Canvas canvas,
    Size size,
    StudioAmbientEffect effect, {
    required int frameIndex,
    required int frameCount,
    required Color accentColor,
  }) {
    if (effect == StudioAmbientEffect.none) return;
    final sx = size.width / screenW;
    final sy = size.height / screenH;
    final phase = (frameIndex % math.max(1, frameCount)) / math.max(1, frameCount);

    switch (effect) {
      case StudioAmbientEffect.none:
        return;

      case StudioAmbientEffect.sakuraPetals:
        final petalPaint = Paint()..style = PaintingStyle.fill;
        for (var i = 0; i < 18; i++) {
          final seedX = ((i * 53 + 19) % 216) + 12.0;
          final basePhase = (i * 0.173 + phase) % 1.0;
          final py = -10.0 + basePhase * (screenH + 20.0);
          final sway = math.sin((basePhase * 2 * math.pi) + i * 1.3) * 14.0;
          final px = (seedX + sway - basePhase * 22.0 + screenW) % screenW;
          petalPaint.color = (i % 4 == 0 ? const Color(0xFFFFE4EC) : const Color(0xFFFF8FAB))
              .withValues(alpha: i % 3 == 0 ? 0.88 : 0.62);
          canvas.save();
          canvas.translate(px * sx, py * sy);
          canvas.rotate(basePhase * math.pi * 2.0 + i * 0.7);
          canvas.drawOval(
            Rect.fromCenter(
              center: Offset.zero,
              width: (i % 3 == 0 ? 6.2 : 4.6) * sx,
              height: (i % 3 == 0 ? 3.4 : 2.6) * sy,
            ),
            petalPaint,
          );
          canvas.restore();
        }
        break;

      case StudioAmbientEffect.campfireEmbers:
        final glowPaint = Paint()
          ..shader = RadialGradient(
            center: const Alignment(0.0, 0.95),
            radius: 0.72,
            colors: [
              const Color(0xFFFF6B1A).withValues(alpha: 0.16 + 0.06 * math.sin(phase * 2 * math.pi)),
              Colors.transparent,
            ],
          ).createShader(Rect.fromLTWH(0, 0, size.width, size.height));
        canvas.drawRect(Rect.fromLTWH(0, 0, size.width, size.height), glowPaint);

        final sparkPaint = Paint()..style = PaintingStyle.fill;
        for (var i = 0; i < 20; i++) {
          final p = (i * 0.137 + phase) % 1.0;
          final py = screenH - 12.0 - p * (screenH * 0.78);
          final startX = 30.0 + ((i * 47) % 180);
          final px = startX + math.sin(p * math.pi * 2 + i) * 11.0;
          final fade = (1.0 - p).clamp(0.15, 1.0);
          sparkPaint.color = (i.isEven ? const Color(0xFFFFD166) : const Color(0xFFFF5A26))
              .withValues(alpha: 0.88 * fade);
          final r = ((i % 3 == 0 ? 2.4 : 1.7) * fade).clamp(1.0, 3.0);
          canvas.drawRect(
            Rect.fromCenter(
              center: Offset(px * sx, py * sy),
              width: r * 2 * sx,
              height: r * 2 * sy,
            ),
            sparkPaint,
          );
        }
        break;

      case StudioAmbientEffect.starfieldTwinkle:
        final starPaint = Paint()..style = PaintingStyle.fill;
        for (var i = 0; i < 28; i++) {
          final px = 14.0 + ((i * 67 + 11) % 212);
          final py = 14.0 + ((i * 89 + 23) % 252);
          final wave = 0.5 + 0.5 * math.sin((phase * 2 * math.pi) + i * 1.9);
          starPaint.color = (i % 5 == 0 ? accentColor : const Color(0xFFEFF6FF))
              .withValues(alpha: 0.25 + 0.75 * wave);
          canvas.drawCircle(Offset(px * sx, py * sy), (i % 4 == 0 ? 1.8 : 1.15) * sx, starPaint);
        }
        break;

      case StudioAmbientEffect.cyberScanSweep:
        final linePaint = Paint()
          ..color = accentColor.withValues(alpha: 0.08)
          ..strokeWidth = 1.0 * sy;
        for (var y = 6; y < screenH; y += 6) {
          canvas.drawLine(Offset(0, y * sy), Offset(size.width, y * sy), linePaint);
        }
        final beamY = (18.0 + phase * (screenH - 36.0)) * sy;
        final beamRect = Rect.fromLTWH(0, beamY - 14 * sy, size.width, 28 * sy);
        canvas.drawRect(
          beamRect,
          Paint()
            ..shader = LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                Colors.transparent,
                accentColor.withValues(alpha: 0.26),
                Colors.transparent,
              ],
            ).createShader(beamRect),
        );
        canvas.drawLine(
          Offset(10 * sx, beamY),
          Offset(size.width - 10 * sx, beamY),
          Paint()
            ..color = accentColor.withValues(alpha: 0.70)
            ..strokeWidth = 1.3 * sy,
        );
        break;
    }
  }

  static void paintBezelCanvas(
    Canvas canvas,
    Size size,
    StudioBezelStyle style, {
    required Color primaryColor,
    required Color accentColor,
    required bool isLightCanvas,
  }) {
    if (style == StudioBezelStyle.none) return;
    final sx = size.width / screenW;
    final sy = size.height / screenH;
    final s = math.min(sx, sy);

    switch (style) {
      case StudioBezelStyle.none:
        return;

      case StudioBezelStyle.hairlineRim:
        final outer = RRect.fromRectAndRadius(
          Rect.fromLTWH(4.5 * sx, 4.5 * sy, size.width - 9.0 * sx, size.height - 9.0 * sy),
          Radius.circular(34.0 * s),
        );
        final inner = RRect.fromRectAndRadius(
          Rect.fromLTWH(8.5 * sx, 8.5 * sy, size.width - 17.0 * sx, size.height - 17.0 * sy),
          Radius.circular(30.0 * s),
        );
        canvas.drawRRect(
          outer,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.3 * s
            ..color = accentColor.withValues(alpha: 0.68),
        );
        canvas.drawRRect(
          inner,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 0.9 * s
            ..color = primaryColor.withValues(alpha: isLightCanvas ? 0.24 : 0.22),
        );
        break;

      case StudioBezelStyle.santosScrews:
        final outer = RRect.fromRectAndRadius(
          Rect.fromLTWH(2.5 * sx, 2.5 * sy, size.width - 5.0 * sx, size.height - 5.0 * sy),
          Radius.circular(36.0 * s),
        );
        final inner = RRect.fromRectAndRadius(
          Rect.fromLTWH(13.0 * sx, 13.0 * sy, size.width - 26.0 * sx, size.height - 26.0 * sy),
          Radius.circular(26.0 * s),
        );
        final bandPath = Path()
          ..fillType = PathFillType.evenOdd
          ..addRRect(outer)
          ..addRRect(inner);
        canvas.drawPath(
          bandPath,
          Paint()
            ..shader = LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: isLightCanvas
                  ? const [Color(0xFFD8DCE4), Color(0xFF9EA6B5), Color(0xFFCBD1DC)]
                  : const [Color(0xFF3E4452), Color(0xFF1D2028), Color(0xFF323846)],
            ).createShader(Rect.fromLTWH(0, 0, size.width, size.height)),
        );
        canvas.drawRRect(
          outer,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.1 * s
            ..color = Colors.white.withValues(alpha: 0.34),
        );
        canvas.drawRRect(
          inner,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.2 * s
            ..color = Colors.black.withValues(alpha: 0.55),
        );
        const screws = <(double, double, double)>[
          (42, 7.8, 0.45),
          (198, 7.8, -0.35),
          (42, 272.2, -0.55),
          (198, 272.2, 0.40),
          (7.8, 62, 0.80),
          (232.2, 62, -0.70),
          (7.8, 218, -0.25),
          (232.2, 218, 0.65),
        ];
        for (final sc in screws) {
          final c = Offset(sc.$1 * sx, sc.$2 * sy);
          canvas.drawCircle(
            c,
            3.1 * s,
            Paint()..color = isLightCanvas ? const Color(0xFF7B8394) : const Color(0xFF565E70),
          );
          canvas.drawCircle(
            c,
            2.4 * s,
            Paint()..color = isLightCanvas ? const Color(0xFFE6E9F0) : const Color(0xFF9AA3B5),
          );
          final dx = math.cos(sc.$3) * 2.1 * s;
          final dy = math.sin(sc.$3) * 2.1 * s;
          canvas.drawLine(
            c - Offset(dx, dy),
            c + Offset(dx, dy),
            Paint()
              ..color = const Color(0xFF1A1D24)
              ..strokeWidth = 1.0 * s,
          );
        }
        break;

      case StudioBezelStyle.minuteTrack:
        final trackRRect = RRect.fromRectAndRadius(
          Rect.fromLTWH(5.5 * sx, 5.5 * sy, size.width - 11.0 * sx, size.height - 11.0 * sy),
          Radius.circular(33.0 * s),
        );
        canvas.drawRRect(
          trackRRect,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 0.9 * s
            ..color = primaryColor.withValues(alpha: 0.25),
        );
        final metrics = (Path()..addRRect(trackRRect)).computeMetrics().first;
        final totalLen = metrics.length;
        for (var i = 0; i < 60; i++) {
          final tangent = metrics.getTangentForOffset((i / 60.0) * totalLen);
          if (tangent == null) continue;
          final isFive = i % 5 == 0;
          final inward = Offset(-tangent.vector.dy, tangent.vector.dx);
          canvas.drawLine(
            tangent.position,
            tangent.position + inward * ((isFive ? 5.8 : 2.8) * s),
            Paint()
              ..color = isFive ? accentColor : primaryColor.withValues(alpha: 0.42)
              ..strokeWidth = (isFive ? 1.8 : 1.0) * s
              ..strokeCap = StrokeCap.round,
          );
        }
        break;

      case StudioBezelStyle.tacticalBrackets:
        final bracketPaint = Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.0 * s
          ..strokeCap = StrokeCap.round
          ..color = accentColor.withValues(alpha: 0.88);
        final r = 32.0 * s;
        final padX = 6.0 * sx;
        final padY = 6.0 * sy;
        final w = size.width;
        final h = size.height;

        canvas.drawArc(Rect.fromLTWH(padX, padY, r * 2, r * 2), math.pi, math.pi / 2, false, bracketPaint);
        canvas.drawArc(Rect.fromLTWH(w - padX - r * 2, padY, r * 2, r * 2), -math.pi / 2, math.pi / 2, false, bracketPaint);
        canvas.drawArc(Rect.fromLTWH(w - padX - r * 2, h - padY - r * 2, r * 2, r * 2), 0, math.pi / 2, false, bracketPaint);
        canvas.drawArc(Rect.fromLTWH(padX, h - padY - r * 2, r * 2, r * 2), math.pi / 2, math.pi / 2, false, bracketPaint);

        final notchPaint = Paint()
          ..color = primaryColor.withValues(alpha: 0.48)
          ..strokeWidth = 1.4 * s
          ..strokeCap = StrokeCap.round;
        canvas.drawLine(Offset(w / 2 - 10 * sx, padY), Offset(w / 2 + 10 * sx, padY), notchPaint);
        canvas.drawLine(Offset(w / 2 - 10 * sx, h - padY), Offset(w / 2 + 10 * sx, h - padY), notchPaint);
        canvas.drawLine(Offset(padX, h / 2 - 10 * sy), Offset(padX, h / 2 + 10 * sy), notchPaint);
        canvas.drawLine(Offset(w - padX, h / 2 - 10 * sy), Offset(w - padX, h / 2 + 10 * sy), notchPaint);
        break;
    }
  }

  /// Paints any container frame (`glassPill`, `tacticalBox`, `circularPod`, `underlineAccent`) around a watch rect!
  static void paintBoxContainerCanvas(
    Canvas canvas,
    Rect watchRect,
    StudioComplicationStyle style, {
    required double scaleToCanvas,
    required Color accentColor,
    required bool isLightCanvas,
  }) {
    if (style == StudioComplicationStyle.minimal) return;
    final rect = Rect.fromLTWH(
      (watchRect.left - 5) * scaleToCanvas,
      (watchRect.top - 4) * scaleToCanvas,
      (watchRect.width + 10) * scaleToCanvas,
      (watchRect.height + 8) * scaleToCanvas,
    );

    switch (style) {
      case StudioComplicationStyle.minimal:
        return;

      case StudioComplicationStyle.glassPill:
        final rrect = RRect.fromRectAndRadius(rect, Radius.circular(11.0 * scaleToCanvas));
        canvas.drawRRect(
          rrect,
          Paint()..color = isLightCanvas ? const Color(0x240F172A) : const Color(0xB811131A),
        );
        canvas.drawRRect(
          rrect,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.0 * scaleToCanvas
            ..color = accentColor.withValues(alpha: 0.50),
        );
        break;

      case StudioComplicationStyle.tacticalBox:
        final cut = 4.8 * scaleToCanvas;
        final p = Path()
          ..moveTo(rect.left + cut, rect.top)
          ..lineTo(rect.right - cut, rect.top)
          ..lineTo(rect.right, rect.top + cut)
          ..lineTo(rect.right, rect.bottom - cut)
          ..lineTo(rect.right - cut, rect.bottom)
          ..lineTo(rect.left + cut, rect.bottom)
          ..lineTo(rect.left, rect.bottom - cut)
          ..lineTo(rect.left, rect.top + cut)
          ..close();
        canvas.drawPath(
          p,
          Paint()..color = isLightCanvas ? const Color(0x2810141D) : const Color(0xCC0D0F15),
        );
        canvas.drawPath(
          p,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.15 * scaleToCanvas
            ..color = accentColor.withValues(alpha: 0.75),
        );
        canvas.drawLine(
          Offset(rect.left + cut + 4 * scaleToCanvas, rect.top + 1.2 * scaleToCanvas),
          Offset(rect.right - cut - 4 * scaleToCanvas, rect.top + 1.2 * scaleToCanvas),
          Paint()
            ..color = accentColor
            ..strokeWidth = 1.8 * scaleToCanvas,
        );
        break;

      case StudioComplicationStyle.circularPod:
        final r = math.max(rect.width, rect.height) * 0.52;
        final center = rect.center;
        canvas.drawCircle(
          center,
          r,
          Paint()..color = isLightCanvas ? const Color(0x220F172A) : const Color(0xBE0E1017),
        );
        canvas.drawCircle(
          center,
          r,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 1.1 * scaleToCanvas
            ..color = accentColor.withValues(alpha: 0.62),
        );
        canvas.drawCircle(
          center,
          r - 2.6 * scaleToCanvas,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 0.6 * scaleToCanvas
            ..color = Colors.white.withValues(alpha: 0.14),
        );
        break;

      case StudioComplicationStyle.underlineAccent:
        canvas.drawLine(
          Offset(rect.left + 3 * scaleToCanvas, rect.bottom - 1.0 * scaleToCanvas),
          Offset(rect.right - 3 * scaleToCanvas, rect.bottom - 1.0 * scaleToCanvas),
          Paint()
            ..color = accentColor.withValues(alpha: 0.85)
            ..strokeWidth = 1.8 * scaleToCanvas
            ..strokeCap = StrokeCap.round,
        );
        break;
    }
  }

  static void paintComplicationContainerCanvas(
    Canvas canvas,
    ResolvedComplicationBox box,
    StudioComplicationStyle style, {
    required double scaleToCanvas,
    required Color accentColor,
    required bool isLightCanvas,
  }) {
    paintBoxContainerCanvas(
      canvas,
      Rect.fromLTWH(
        box.leftX.toDouble(),
        box.topY.toDouble(),
        box.boxW.toDouble(),
        box.boxH.toDouble(),
      ),
      style,
      scaleToCanvas: scaleToCanvas,
      accentColor: accentColor,
      isLightCanvas: isLightCanvas,
    );
  }

  /// Shared crisp vector icon & gauge renderer for all 10 telemetry widgets & all 4 icon variants!
  static void paintTelemetryIconCanvas(
    Canvas canvas,
    Rect bounds,
    StudioComplication comp,
    ComplicationIconVariant variant,
    Color color,
  ) {
    final cx = bounds.center.dx;
    final cy = bounds.center.dy;
    final r = math.min(bounds.width, bounds.height) * 0.44;
    final stroke = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = (r * 0.28).clamp(1.1, 2.2)
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final fill = Paint()
      ..color = color
      ..style = PaintingStyle.fill;

    switch (comp) {
      case StudioComplication.battery:
      case StudioComplication.batteryBar:
        if (variant == ComplicationIconVariant.modernOutline ||
            variant == ComplicationIconVariant.technical) {
          // Lightning bolt
          final bolt = Path()
            ..moveTo(cx + r * 0.18, cy - r)
            ..lineTo(cx - r * 0.55, cy + r * 0.08)
            ..lineTo(cx + r * 0.02, cy + r * 0.08)
            ..lineTo(cx - r * 0.18, cy + r)
            ..lineTo(cx + r * 0.55, cy - r * 0.08)
            ..lineTo(cx - r * 0.02, cy - r * 0.08)
            ..close();
          canvas.drawPath(bolt, variant == ComplicationIconVariant.modernOutline ? stroke : fill);
        } else if (variant == ComplicationIconVariant.minimalBadge) {
          canvas.drawCircle(Offset(cx, cy), r * 0.72, stroke);
          canvas.drawCircle(Offset(cx, cy), r * 0.34, fill);
        } else {
          // Classic horizontal battery cell
          final body = RRect.fromRectAndRadius(
            Rect.fromCenter(center: Offset(cx - r * 0.1, cy), width: r * 1.55, height: r * 0.96),
            Radius.circular(r * 0.22),
          );
          canvas.drawRRect(body, stroke);
          canvas.drawRect(
            Rect.fromCenter(center: Offset(cx + r * 0.82, cy), width: r * 0.22, height: r * 0.44),
            fill,
          );
          canvas.drawRect(
            Rect.fromLTWH(cx - r * 0.68, cy - r * 0.26, r * 0.85, r * 0.52),
            fill,
          );
        }
        break;

      case StudioComplication.heartRate:
        if (variant == ComplicationIconVariant.technical) {
          // Crisp ECG waveform
          final ecg = Path()
            ..moveTo(cx - r, cy + r * 0.1)
            ..lineTo(cx - r * 0.45, cy + r * 0.1)
            ..lineTo(cx - r * 0.2, cy - r * 0.85)
            ..lineTo(cx + r * 0.18, cy + r * 0.85)
            ..lineTo(cx + r * 0.45, cy - r * 0.2)
            ..lineTo(cx + r, cy - r * 0.2);
          canvas.drawPath(ecg, stroke);
        } else if (variant == ComplicationIconVariant.minimalBadge) {
          // Medical cross
          canvas.drawRect(Rect.fromCenter(center: Offset(cx, cy), width: r * 0.5, height: r * 1.6), fill);
          canvas.drawRect(Rect.fromCenter(center: Offset(cx, cy), width: r * 1.6, height: r * 0.5), fill);
        } else {
          // Heart (filled for classic, stroked for modernOutline)
          final heart = Path()
            ..moveTo(cx, cy + r * 0.86)
            ..cubicTo(cx - r * 1.15, cy + r * 0.15, cx - r * 0.95, cy - r * 0.85, cx, cy - r * 0.28)
            ..cubicTo(cx + r * 0.95, cy - r * 0.85, cx + r * 1.15, cy + r * 0.15, cx, cy + r * 0.86)
            ..close();
          canvas.drawPath(heart, variant == ComplicationIconVariant.modernOutline ? stroke : fill);
        }
        break;

      case StudioComplication.steps:
      case StudioComplication.stepGoalGauge:
        if (variant == ComplicationIconVariant.technical) {
          // Target rings
          canvas.drawCircle(Offset(cx, cy), r * 0.92, stroke);
          canvas.drawCircle(Offset(cx, cy), r * 0.42, fill);
        } else if (variant == ComplicationIconVariant.modernOutline) {
          // Forward chevron double arrow
          final p = Path()
            ..moveTo(cx - r * 0.55, cy - r * 0.7)
            ..lineTo(cx + r * 0.05, cy)
            ..lineTo(cx - r * 0.55, cy + r * 0.7)
            ..moveTo(cx + r * 0.05, cy - r * 0.7)
            ..lineTo(cx + r * 0.65, cy)
            ..lineTo(cx + r * 0.05, cy + r * 0.7);
          canvas.drawPath(p, stroke);
        } else {
          // Dual footsteps
          canvas.drawOval(
            Rect.fromCenter(center: Offset(cx - r * 0.36, cy + r * 0.2), width: r * 0.58, height: r * 1.05),
            fill,
          );
          canvas.drawOval(
            Rect.fromCenter(center: Offset(cx + r * 0.36, cy - r * 0.2), width: r * 0.58, height: r * 1.05),
            fill,
          );
        }
        break;

      case StudioComplication.calories:
        if (variant == ComplicationIconVariant.technical) {
          // Thermal diamond
          final d = Path()
            ..moveTo(cx, cy - r)
            ..lineTo(cx + r * 0.8, cy)
            ..lineTo(cx, cy + r)
            ..lineTo(cx - r * 0.8, cy)
            ..close();
          canvas.drawPath(d, stroke);
          canvas.drawCircle(Offset(cx, cy), r * 0.3, fill);
        } else {
          // Flame silhouette
          final flame = Path()
            ..moveTo(cx, cy - r)
            ..cubicTo(cx + r * 0.95, cy - r * 0.25, cx + r * 0.85, cy + r * 0.85, cx, cy + r)
            ..cubicTo(cx - r * 0.85, cy + r * 0.85, cx - r * 0.95, cy - r * 0.25, cx, cy - r)
            ..close();
          canvas.drawPath(flame, variant == ComplicationIconVariant.modernOutline ? stroke : fill);
        }
        break;

      case StudioComplication.distance:
        if (variant == ComplicationIconVariant.technical) {
          // Compass needle
          final compP = Path()
            ..moveTo(cx + r * 0.75, cy - r * 0.75)
            ..lineTo(cx + r * 0.18, cy + r * 0.18)
            ..lineTo(cx - r * 0.75, cy + r * 0.75)
            ..lineTo(cx - r * 0.18, cy - r * 0.18)
            ..close();
          canvas.drawPath(compP, stroke);
        } else {
          // Location pin
          canvas.drawCircle(Offset(cx, cy - r * 0.22), r * 0.56, stroke);
          final pin = Path()
            ..moveTo(cx - r * 0.48, cy + r * 0.05)
            ..lineTo(cx, cy + r * 0.95)
            ..lineTo(cx + r * 0.48, cy + r * 0.05);
          canvas.drawPath(pin, stroke);
        }
        break;

      case StudioComplication.weather:
        // Sun + cloud
        canvas.drawCircle(Offset(cx - r * 0.25, cy - r * 0.22), r * 0.46, fill);
        final cloud = RRect.fromRectAndRadius(
          Rect.fromCenter(center: Offset(cx + r * 0.18, cy + r * 0.26), width: r * 1.35, height: r * 0.72),
          Radius.circular(r * 0.36),
        );
        canvas.drawRRect(cloud, Paint()..color = Colors.white);
        break;

      case StudioComplication.bluetooth:
        final bt = Path()
          ..moveTo(cx - r * 0.42, cy - r * 0.48)
          ..lineTo(cx + r * 0.42, cy + r * 0.48)
          ..lineTo(cx, cy + r * 0.95)
          ..lineTo(cx, cy - r * 0.95)
          ..lineTo(cx + r * 0.42, cy - r * 0.48)
          ..lineTo(cx - r * 0.42, cy + r * 0.48);
        canvas.drawPath(bt, stroke);
        break;

      case StudioComplication.amPm:
        canvas.drawCircle(Offset(cx, cy), r * 0.78, stroke);
        canvas.drawLine(Offset(cx, cy), Offset(cx, cy - r * 0.48), stroke);
        canvas.drawLine(Offset(cx, cy), Offset(cx + r * 0.38, cy), stroke);
        break;
    }
  }

  /// Paints dynamic `Type 8` (5-level Battery Bar) frame `levelIndex` in `0..4`.
  static void paintBatteryBarFrameCanvas(
    Canvas canvas,
    Size size,
    int levelIndex, // 0..4
    ComplicationIconVariant variant,
    Color activeColor,
    Color trackColor,
  ) {
    final fillCount = (levelIndex + 1).clamp(1, 5);
    final w = size.width;
    final h = size.height;

    if (variant == ComplicationIconVariant.modernOutline) {
      // Continuous capsule bar
      final outer = RRect.fromRectAndRadius(
        Rect.fromLTWH(1, h * 0.22, w - 2, h * 0.56),
        Radius.circular(h * 0.28),
      );
      canvas.drawRRect(outer, Paint()..color = trackColor);
      final ratio = fillCount / 5.0;
      final inner = RRect.fromRectAndRadius(
        Rect.fromLTWH(2, h * 0.28, (w - 4) * ratio, h * 0.44),
        Radius.circular(h * 0.22),
      );
      canvas.drawRRect(
        inner,
        Paint()..color = levelIndex == 0 ? const Color(0xFFE5484D) : activeColor,
      );
      return;
    }

    // 5 crisp segmented tactical power cells
    const segs = 5;
    const gap = 2.0;
    final segW = (w - 4.0 - gap * (segs - 1)) / segs;
    final segH = h * 0.62;
    final top = (h - segH) / 2.0;
    for (var i = 0; i < segs; i++) {
      final lit = i < fillCount;
      final c = !lit
          ? trackColor
          : (levelIndex == 0 ? const Color(0xFFE5484D) : activeColor);
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromLTWH(2.0 + i * (segW + gap), top, segW, segH),
          const Radius.circular(2.0),
        ),
        Paint()..color = c,
      );
    }
  }

  /// Paints dynamic `Type 32` (11-level `0%..100%` Step Goal Gauge) frame `stepIndex` in `0..10`.
  static void paintStepGoalFrameCanvas(
    Canvas canvas,
    Size size,
    int stepIndex, // 0..10
    ComplicationIconVariant variant,
    Color activeColor,
    Color trackColor,
  ) {
    final ratio = (stepIndex / 10.0).clamp(0.0, 1.0);
    final w = size.width;
    final h = size.height;

    if (variant == ComplicationIconVariant.technical || variant == ComplicationIconVariant.modernOutline) {
      // 10-segment horizontal telemetry bar
      const segs = 10;
      const gap = 1.5;
      final segW = (w - 4.0 - gap * (segs - 1)) / segs;
      final segH = h * 0.48;
      final top = (h - segH) / 2.0;
      for (var i = 0; i < segs; i++) {
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTWH(2.0 + i * (segW + gap), top, segW, segH),
            const Radius.circular(1.5),
          ),
          Paint()..color = i < stepIndex ? activeColor : trackColor,
        );
      }
      return;
    }

    // Circular Activity Ring (`Type 32`)
    final center = Offset(w / 2.0, h / 2.0);
    final r = math.min(w, h) * 0.40;
    final sw = (r * 0.30).clamp(2.6, 4.8);
    canvas.drawCircle(
      center,
      r,
      Paint()
        ..color = trackColor
        ..style = PaintingStyle.stroke
        ..strokeWidth = sw,
    );
    if (ratio > 0.01) {
      canvas.drawArc(
        Rect.fromCircle(center: center, radius: r),
        -math.pi / 2.0,
        math.pi * 2.0 * ratio,
        false,
        Paint()
          ..color = activeColor
          ..style = PaintingStyle.stroke
          ..strokeWidth = sw
          ..strokeCap = StrokeCap.round,
      );
    }
    paintTelemetryIconCanvas(
      canvas,
      Rect.fromCircle(center: center, radius: r * 0.56),
      StudioComplication.steps,
      ComplicationIconVariant.classic,
      activeColor,
    );
  }

  /// Paints dynamic `Type 20` (16-condition Weather Icon) frame `condIndex` in `0..15`.
  static void paintWeatherConditionCanvas(
    Canvas canvas,
    Size size,
    int condIndex,
    Color sunColor,
    Color cloudColor,
  ) {
    final cx = size.width / 2.0;
    final cy = size.height / 2.0;
    final r = math.min(size.width, size.height) * 0.38;

    if (condIndex == 0) {
      // Clear Sun
      canvas.drawCircle(Offset(cx, cy), r * 0.62, Paint()..color = sunColor);
      final rayP = Paint()
        ..color = sunColor
        ..strokeWidth = 1.5
        ..strokeCap = StrokeCap.round;
      for (var i = 0; i < 8; i++) {
        final a = i * math.pi / 4.0;
        canvas.drawLine(
          Offset(cx + math.cos(a) * r * 0.82, cy + math.sin(a) * r * 0.82),
          Offset(cx + math.cos(a) * r * 1.12, cy + math.sin(a) * r * 1.12),
          rayP,
        );
      }
      return;
    }

    if (condIndex == 1) {
      canvas.drawCircle(Offset(cx - r * 0.32, cy - r * 0.28), r * 0.48, Paint()..color = sunColor);
    }

    // Cloud base for cloudy/rain/storm/snow/fog
    final cloudRect = RRect.fromRectAndRadius(
      Rect.fromCenter(center: Offset(cx, cy - r * 0.08), width: r * 1.65, height: r * 0.86),
      Radius.circular(r * 0.43),
    );
    canvas.drawRRect(cloudRect, Paint()..color = cloudColor);
    canvas.drawCircle(Offset(cx - r * 0.24, cy - r * 0.36), r * 0.46, Paint()..color = cloudColor);

    if (condIndex >= 3 && condIndex <= 5) {
      // Rain / Storm drops
      final dropP = Paint()
        ..color = const Color(0xFF38BDF8)
        ..strokeWidth = 1.5
        ..strokeCap = StrokeCap.round;
      canvas.drawLine(Offset(cx - r * 0.35, cy + r * 0.5), Offset(cx - r * 0.5, cy + r * 0.92), dropP);
      canvas.drawLine(Offset(cx + r * 0.25, cy + r * 0.5), Offset(cx + r * 0.1, cy + r * 0.92), dropP);
    } else if (condIndex == 6 || condIndex == 7) {
      // Snow dots
      final snowP = Paint()..color = Colors.white;
      canvas.drawCircle(Offset(cx - r * 0.3, cy + r * 0.72), 1.6, snowP);
      canvas.drawCircle(Offset(cx + r * 0.3, cy + r * 0.72), 1.6, snowP);
    }
  }

  static Future<CompiledDepthWatchface> compile({
    Uint8List? bgRgba,
    List<Uint8List>? bgFramesRgba,
    Uint8List? fgMask,
    required DepthStudioConfig config,
    required int snNo,
  }) async {
    final hasGifFrames = bgFramesRgba != null &&
        bgFramesRgba.isNotEmpty &&
        bgFramesRgba.every((f) => f.length == screenW * screenH * 4);
    final usePhoto = config.backgroundPreset == StudioBackgroundPreset.photo &&
        (hasGifFrames || (bgRgba != null && bgRgba.length == screenW * screenH * 4));

    final rawSourceFrames = <Uint8List>[];
    if (usePhoto) {
      if (hasGifFrames) {
        for (final f in bgFramesRgba) {
          rawSourceFrames.add(Uint8List.fromList(f));
        }
      } else {
        rawSourceFrames.add(Uint8List.fromList(bgRgba!));
      }
    } else {
      rawSourceFrames.add(generatePresetBackgroundRgba(config.backgroundPreset));
    }

    var mask = (usePhoto &&
            rawSourceFrames.length == 1 &&
            fgMask != null &&
            fgMask.length == screenW * screenH)
        ? fgMask
        : Uint8List(screenW * screenH);

    final needsTransform = usePhoto &&
        ((config.photoZoom - 1.0).abs() > 0.005 ||
            config.photoOffsetX.abs() > 0.25 ||
            config.photoOffsetY.abs() > 0.25);
    if (needsTransform) {
      for (var i = 0; i < rawSourceFrames.length; i++) {
        final transformed = transformPhotoAndMask(
          bgRgba: rawSourceFrames[i],
          fgMask: i == 0 ? mask : Uint8List(screenW * screenH),
          zoom: config.photoZoom,
          offsetX: config.photoOffsetX,
          offsetY: config.photoOffsetY,
        );
        rawSourceFrames[i] = transformed.$1;
        if (i == 0) mask = transformed.$2;
      }
    }

    final ambientActive = config.ambientEffect != StudioAmbientEffect.none;
    final targetFrameCount = rawSourceFrames.length > 1
        ? rawSourceFrames.length
        : (ambientActive ? 6 : 1);

    final activeComplications = config.effectiveComplications;
    final isLightCanvas = !usePhoto && config.backgroundPreset == StudioBackgroundPreset.washiPaper;
    final primaryTextOnBg = isLightCanvas ? const Color(0xFF181C24) : const Color(0xFFF2F4F8);
    final mutedTextOnBg = isLightCanvas ? const Color(0xFF565E6E) : const Color(0xFF9AA2B2);

    final clockBox = resolveClockBox(config);
    final dateBox = config.showDate ? resolveDateBox(config) : null;
    final secBox = (config.showLiveSeconds && !clockBox.isAnalog) ? resolveSecondsBox(config) : null;

    // 1. Build filtered + dimmed + ambient + container frames + bezel background stack
    final bgFrames = <Uint8List>[];
    for (var fIdx = 0; fIdx < targetFrameCount; fIdx++) {
      final src = rawSourceFrames[fIdx % rawSourceFrames.length];
      final filtered = applyImageFilter(src, config.imageFilter, contrast: config.bgContrast);
      final graded = _gradeBackground(
        filtered,
        dimming: usePhoto ? config.bgDimming.clamp(0.0, 0.72) : 0.0,
        vignetteStrength: config.bgVignette.clamp(0.0, 0.85),
        topShadow: config.showDate && !isLightCanvas,
        bottomShadow: activeComplications.isNotEmpty && !isLightCanvas,
      );

      final recorder = ui.PictureRecorder();
      final canvas = Canvas(recorder, const Rect.fromLTWH(0, 0, screenW * 1.0, screenH * 1.0));
      var drewCanvasLayer = false;

      if (ambientActive) {
        drewCanvasLayer = true;
        paintAmbientEffectCanvas(
          canvas,
          const Size(screenW * 1.0, screenH * 1.0),
          config.ambientEffect,
          frameIndex: fIdx,
          frameCount: targetFrameCount,
          accentColor: config.accentColor,
        );
      }

      if (dateBox != null && config.dateContainerStyle != StudioComplicationStyle.minimal) {
        drewCanvasLayer = true;
        paintBoxContainerCanvas(
          canvas,
          Rect.fromLTWH(
            dateBox.x.toDouble(),
            dateBox.y.toDouble(),
            dateBox.totalW.toDouble(),
            dateBox.height.toDouble(),
          ),
          config.dateContainerStyle,
          scaleToCanvas: 1.0,
          accentColor: config.dateColor ?? config.accentColor,
          isLightCanvas: isLightCanvas,
        );
      }

      if (secBox != null && config.secondsContainerStyle != StudioComplicationStyle.minimal) {
        drewCanvasLayer = true;
        paintBoxContainerCanvas(
          canvas,
          Rect.fromLTWH(
            secBox.x.toDouble(),
            secBox.y.toDouble(),
            secBox.totalW.toDouble(),
            secBox.totalH.toDouble(),
          ),
          config.secondsContainerStyle,
          scaleToCanvas: 1.0,
          accentColor: config.effectiveSecondsColor,
          isLightCanvas: isLightCanvas,
        );
      }

      for (var cIdx = 0; cIdx < activeComplications.length; cIdx++) {
        final comp = activeComplications[cIdx];
        final cStyle = config.containerStyleFor(comp);
        if (cStyle != StudioComplicationStyle.minimal) {
          drewCanvasLayer = true;
          final cBox = resolveComplicationBox(config, comp, cIdx, activeComplications.length);
          final spec = config.specFor(comp);
          paintComplicationContainerCanvas(
            canvas,
            cBox,
            cStyle,
            scaleToCanvas: 1.0,
            accentColor: spec.accentColor ?? config.accentColor,
            isLightCanvas: isLightCanvas,
          );
        }
      }

      if (config.bezelStyle != StudioBezelStyle.none) {
        drewCanvasLayer = true;
        paintBezelCanvas(
          canvas,
          const Size(screenW * 1.0, screenH * 1.0),
          config.bezelStyle,
          primaryColor: config.clockColor,
          accentColor: config.accentColor,
          isLightCanvas: isLightCanvas,
        );
      }

      if (drewCanvasLayer) {
        await _compositeCanvasOverRgba(graded, recorder);
      } else {
        recorder.endRecording().dispose();
      }
      bgFrames.add(graded);
    }

    final staticBgDecorRgba = Uint8List(screenW * screenH * 4);
    final referenceBgRgba = bgFrames.first;
    final entries = <_PackEntry>[];
    final previewOps = <void Function(Uint8List)>[];

    // 2. Clock Layer (Analog `Types 1/2/3` OR Digital `Types 4/5` + `Type 6/29` + `Type 49`)
    _DepthOverlaySlice? depthOverlay;

    if (config.layout == StudioClockLayout.analog) {
      final aScale = clockBox.scale;
      if (config.showAnalogTicks && config.dialNumerals != StudioDialNumerals.none) {
        await _drawAnalogDialIndices(
          staticBgDecorRgba,
          tickColor: config.clockColor,
          accentColor: config.accentColor,
          numerals: config.dialNumerals,
          cx: clockBox.analogCx.toDouble(),
          cy: clockBox.analogCy.toDouble(),
          radiusScale: aScale,
        );
      }

      final dialCenterMatte = _sampleRegionAverageColor(
        referenceBgRgba,
        (clockBox.analogCx - 36).clamp(0, screenW - 1),
        (clockBox.analogCy - 36).clamp(0, screenH - 1),
        72,
        72,
      );

      final hourW = (21 * aScale).round().clamp(13, 27);
      final hourH = (76 * aScale).round().clamp(40, 110);
      final hourPivot = (58 * aScale).round().clamp(28, hourH - 8);

      final minW = (19 * aScale).round().clamp(11, 25);
      final minH = (106 * aScale).round().clamp(52, 148);
      final minPivot = (86 * aScale).round().clamp(40, minH - 8);

      final secW = (13 * aScale).round().clamp(9, 19);
      final secH = (116 * aScale).round().clamp(56, 162);
      final secPivot = (92 * aScale).round().clamp(42, secH - 8);

      final hourHand = await renderAnalogHandRgba(
        width: hourW,
        height: hourH,
        pivotY: hourPivot,
        style: config.analogStyle,
        color: config.clockColor,
        accentColor: config.accentColor,
        matteBg: dialCenterMatte,
        isSecond: false,
      );
      final minHand = await renderAnalogHandRgba(
        width: minW,
        height: minH,
        pivotY: minPivot,
        style: config.analogStyle,
        color: config.minuteColor ??
            (config.digitTreatment == StudioDigitTreatment.splitTone
                ? config.effectiveMinuteColor
                : config.clockColor),
        accentColor: config.accentColor,
        matteBg: dialCenterMatte,
        isSecond: false,
      );
      final secHand = await renderAnalogHandRgba(
        width: secW,
        height: secH,
        pivotY: secPivot,
        style: config.analogStyle,
        color: config.effectiveSecondHandColor,
        accentColor: config.clockColor,
        matteBg: dialCenterMatte,
        isSecond: true,
      );

      entries.add(_PackEntry(
        typeId: 1,
        width: hourW,
        height: hourH,
        x: clockBox.analogCx,
        y: clockBox.analogCy,
        animCnt: 1,
        pivotY: hourPivot,
        payload: _rgbaToRgb565Be(hourHand, preserveColorkeyZero: true),
      ));
      entries.add(_PackEntry(
        typeId: 2,
        width: minW,
        height: minH,
        x: clockBox.analogCx,
        y: clockBox.analogCy,
        animCnt: 1,
        pivotY: minPivot,
        payload: _rgbaToRgb565Be(minHand, preserveColorkeyZero: true),
      ));
      entries.add(_PackEntry(
        typeId: 3,
        width: secW,
        height: secH,
        x: clockBox.analogCx,
        y: clockBox.analogCy,
        animCnt: 1,
        pivotY: secPivot,
        payload: _rgbaToRgb565Be(secHand, preserveColorkeyZero: true),
      ));

      previewOps.add((canvasRgba) {
        _drawRotatedHandPreview(canvasRgba, hourHand, hourW, hourH, hourPivot, -55.0, clockBox.analogCx, clockBox.analogCy);
        _drawRotatedHandPreview(canvasRgba, minHand, minW, minH, minPivot, 62.0, clockBox.analogCx, clockBox.analogCy);
        _drawRotatedHandPreview(canvasRgba, secHand, secW, secH, secPivot, 148.0, clockBox.analogCx, clockBox.analogCy);
      });
    } else {
      final metrics = clockBox;
      final clockMatte = _sampleRegionAverageColor(
        referenceBgRgba,
        metrics.bandX,
        metrics.bandY,
        metrics.bandW,
        metrics.bandH,
      );

      final hourDigitFrames = <Uint8List>[];
      for (final ch in digit14Chars) {
        hourDigitFrames.add(
          await _renderGlyphRgba(
            text: ch,
            width: metrics.digitW,
            height: metrics.digitH,
            style: config.fontStyle,
            fontSize: metrics.fontSize,
            fgColor: config.clockColor,
            matteBg: clockMatte,
            alphaCutoff: 74,
            treatment: config.digitTreatment,
          ),
        );
      }
      final hourDigits565 = _packFramesToRgb565(hourDigitFrames);

      final isSplitTone = config.digitTreatment == StudioDigitTreatment.splitTone &&
          config.effectiveMinuteColor.toARGB32() != config.clockColor.toARGB32();

      List<Uint8List> minDigitFrames = hourDigitFrames;
      Uint8List minDigits565 = hourDigits565;
      if (isSplitTone) {
        minDigitFrames = <Uint8List>[];
        for (final ch in digit14Chars) {
          minDigitFrames.add(
            await _renderGlyphRgba(
              text: ch,
              width: metrics.digitW,
              height: metrics.digitH,
              style: config.fontStyle,
              fontSize: metrics.fontSize,
              fgColor: config.effectiveMinuteColor,
              matteBg: clockMatte,
              alphaCutoff: 74,
              treatment: StudioDigitTreatment.solid,
            ),
          );
        }
        minDigits565 = _packFramesToRgb565(minDigitFrames);
      }

      if (config.layout == StudioClockLayout.sideBySide &&
          config.colonStyle != StudioColonStyle.hidden &&
          metrics.colonW > 0) {
        final colonChar = switch (config.colonStyle) {
          StudioColonStyle.colon => ':',
          StudioColonStyle.centerDot => '·',
          StudioColonStyle.verticalBar => '|',
          StudioColonStyle.hidden => '',
        };
        final colonRgba = await _renderGlyphRgba(
          text: colonChar,
          width: metrics.colonW,
          height: metrics.digitH,
          style: config.fontStyle,
          fontSize: metrics.fontSize * 0.84,
          fgColor: config.accentColor,
          matteBg: clockMatte,
          alphaCutoff: 74,
          treatment: config.digitTreatment == StudioDigitTreatment.outline
              ? StudioDigitTreatment.outline
              : StudioDigitTreatment.solid,
        );
        _blitColorkeyRgba(
          staticBgDecorRgba,
          screenW,
          screenH,
          colonRgba,
          metrics.colonW,
          metrics.digitH,
          metrics.colonX,
          metrics.hourY,
        );
      }

      entries.add(_PackEntry(
        typeId: 4,
        width: metrics.digitW,
        height: metrics.digitH,
        x: metrics.hourX,
        y: metrics.hourY,
        animCnt: 14,
        payload: hourDigits565,
        shareKey: isSplitTone ? null : 'hero_digits',
      ));
      entries.add(_PackEntry(
        typeId: 5,
        width: metrics.digitW,
        height: metrics.digitH,
        x: metrics.minX,
        y: metrics.minY,
        animCnt: 14,
        payload: minDigits565,
        shareKey: isSplitTone ? null : 'hero_digits',
      ));

      previewOps.add((canvasRgba) {
        _blitColorkeyRgba(canvasRgba, screenW, screenH, hourDigitFrames[4], metrics.digitW, metrics.digitH, metrics.hourX, metrics.hourY);
        _blitColorkeyRgba(canvasRgba, screenW, screenH, hourDigitFrames[3], metrics.digitW, metrics.digitH, metrics.hourX + metrics.digitW, metrics.hourY);
        _blitColorkeyRgba(canvasRgba, screenW, screenH, minDigitFrames[5], metrics.digitW, metrics.digitH, metrics.minX, metrics.minY);
        _blitColorkeyRgba(canvasRgba, screenW, screenH, minDigitFrames[7], metrics.digitW, metrics.digitH, metrics.minX + metrics.digitW, metrics.minY);
      });

      // Independent Live Seconds Layer (`Type 6` + `Type 29` trigger)
      if (secBox != null) {
        final secMatte = _sampleRegionAverageColor(referenceBgRgba, secBox.x, secBox.y, secBox.totalW, secBox.totalH);
        final secFrames = <Uint8List>[];
        for (final ch in digit14Chars) {
          secFrames.add(
            await _renderGlyphRgba(
              text: ch,
              width: secBox.digitW,
              height: secBox.digitH,
              style: config.effectiveSecondsFont,
              fontSize: secBox.digitH * 0.82,
              fgColor: config.effectiveSecondsColor,
              matteBg: secMatte,
              alphaCutoff: 76,
            ),
          );
        }
        entries.add(_PackEntry(
          typeId: 6,
          width: secBox.digitW,
          height: secBox.digitH,
          x: secBox.x,
          y: secBox.y,
          animCnt: 14,
          payload: _packFramesToRgb565(secFrames),
        ));
        entries.add(_PackEntry(
          typeId: 29,
          width: 2,
          height: 2,
          x: 0,
          y: 0,
          animTime: 500,
          animCnt: 2,
          payload: Uint8List(16),
        ));
        previewOps.add((canvasRgba) {
          _blitColorkeyRgba(canvasRgba, screenW, screenH, secFrames[6], secBox.digitW, secBox.digitH, secBox.x, secBox.y);
          _blitColorkeyRgba(canvasRgba, screenW, screenH, secFrames[11], secBox.digitW, secBox.digitH, secBox.x + secBox.digitW, secBox.y);
        });
      }

      if (config.enableDepthLayer && usePhoto && rawSourceFrames.length == 1) {
        depthOverlay = _extractDepthOverlay(
          photoRgba: referenceBgRgba,
          fgMask: mask,
          bandYStart: math.max(0, metrics.bandY - 4),
          bandYEnd: math.min(screenH, metrics.bandY + metrics.bandH + 4),
          threshold: config.maskThreshold,
        );
        if (depthOverlay != null) {
          final slice = depthOverlay;
          entries.add(_PackEntry(
            typeId: 49,
            width: slice.width,
            height: slice.height,
            x: slice.x,
            y: slice.y,
            animCnt: 1,
            payload: _rgbaToRgb565Be(slice.rgba, preserveColorkeyZero: true),
          ));
        }
      }
    }

    // 3. Independent Multi-Format Date Layer (`Types 15/13/12/11/14`)
    if (dateBox != null) {
      final dateMatte = _sampleRegionAverageColor(
        referenceBgRgba,
        dateBox.x,
        dateBox.y,
        dateBox.totalW,
        dateBox.height,
      );
      final dateFg = config.dateColor ?? primaryTextOnBg;
      final dotR = (2 * dateBox.scale).round().clamp(1, 3);

      final dayFrames = <Uint8List>[];
      for (final ch in digit14Chars) {
        dayFrames.add(
          await _renderGlyphRgba(
            text: ch,
            width: dateBox.digitW,
            height: dateBox.height,
            style: config.dateFontStyle,
            fontSize: 13.2 * dateBox.scale,
            fgColor: dateFg,
            matteBg: dateMatte,
            alphaCutoff: 76,
          ),
        );
      }
      final day565 = _packFramesToRgb565(dayFrames);

      entries.add(_PackEntry(
        typeId: 13,
        width: dateBox.digitW,
        height: dateBox.height,
        x: dateBox.dayX,
        y: dateBox.y,
        animCnt: 14,
        payload: day565,
        shareKey: 'date_digits',
      ));

      if (dateBox.format == StudioDateFormat.numericSlash) {
        entries.add(_PackEntry(
          typeId: 11,
          width: dateBox.digitW,
          height: dateBox.height,
          x: dateBox.weekdayX,
          y: dateBox.y,
          animCnt: 14,
          payload: day565,
          shareKey: 'date_digits',
        ));
        final slashW = (8 * dateBox.scale).round().clamp(6, 14);
        final slashRgba = await _renderGlyphRgba(
          text: '/',
          width: slashW,
          height: dateBox.height,
          style: config.dateFontStyle,
          fontSize: 12.5 * dateBox.scale,
          fgColor: config.accentColor,
          matteBg: dateMatte,
          alphaCutoff: 76,
        );
        entries.add(_PackEntry(
          typeId: 14,
          width: slashW,
          height: dateBox.height,
          x: dateBox.dot1X - slashW ~/ 2,
          y: dateBox.y,
          animCnt: 1,
          payload: _rgbaToRgb565Be(slashRgba, preserveColorkeyZero: true),
        ));
        previewOps.add((canvasRgba) {
          _blitColorkeyRgba(canvasRgba, screenW, screenH, dayFrames[4], dateBox.digitW, dateBox.height, dateBox.weekdayX, dateBox.y);
          _blitColorkeyRgba(canvasRgba, screenW, screenH, dayFrames[4], dateBox.digitW, dateBox.height, dateBox.weekdayX + dateBox.digitW, dateBox.y);
          _blitColorkeyRgba(canvasRgba, screenW, screenH, slashRgba, slashW, dateBox.height, dateBox.dot1X - slashW ~/ 2, dateBox.y);
          _blitColorkeyRgba(canvasRgba, screenW, screenH, dayFrames[5], dateBox.digitW, dateBox.height, dateBox.dayX, dateBox.y);
          _blitColorkeyRgba(canvasRgba, screenW, screenH, dayFrames[5], dateBox.digitW, dateBox.height, dateBox.dayX + dateBox.digitW, dateBox.y);
        });
      } else {
        if (dateBox.format == StudioDateFormat.weekdayDayMonth ||
            dateBox.format == StudioDateFormat.weekdayDay) {
          _drawSmallDot(staticBgDecorRgba, dateBox.dot1X, dateBox.dotY, dotR, config.accentColor);
          final weekdayFrames = <Uint8List>[];
          for (final label in weekday14Labels) {
            weekdayFrames.add(
              await _renderGlyphRgba(
                text: label,
                width: dateBox.wordW,
                height: dateBox.height,
                style: config.dateFontStyle,
                fontSize: 12.2 * dateBox.scale,
                fgColor: dateFg,
                matteBg: dateMatte,
                alphaCutoff: 76,
              ),
            );
          }
          entries.add(_PackEntry(
            typeId: 15,
            width: dateBox.wordW,
            height: dateBox.height,
            x: dateBox.weekdayX,
            y: dateBox.y,
            animCnt: 14,
            payload: _packFramesToRgb565(weekdayFrames),
          ));
          previewOps.add((canvasRgba) {
            _blitColorkeyRgba(canvasRgba, screenW, screenH, weekdayFrames[7], dateBox.wordW, dateBox.height, dateBox.weekdayX, dateBox.y);
          });
        }

        if (dateBox.format == StudioDateFormat.weekdayDayMonth ||
            dateBox.format == StudioDateFormat.dayMonth) {
          _drawSmallDot(staticBgDecorRgba, dateBox.dot2X, dateBox.dotY, dotR, config.accentColor);
          final monthFrames = <Uint8List>[];
          for (final label in month24Labels) {
            monthFrames.add(
              await _renderGlyphRgba(
                text: label,
                width: dateBox.wordW,
                height: dateBox.height,
                style: config.dateFontStyle,
                fontSize: 12.2 * dateBox.scale,
                fgColor: dateFg,
                matteBg: dateMatte,
                alphaCutoff: 76,
              ),
            );
          }
          entries.add(_PackEntry(
            typeId: 12,
            width: dateBox.wordW,
            height: dateBox.height,
            x: dateBox.monthX,
            y: dateBox.y,
            animCnt: 24,
            payload: _packFramesToRgb565(monthFrames),
          ));
          previewOps.add((canvasRgba) {
            _blitColorkeyRgba(canvasRgba, screenW, screenH, monthFrames[22], dateBox.wordW, dateBox.height, dateBox.monthX, dateBox.y);
          });
        }

        previewOps.add((canvasRgba) {
          _blitColorkeyRgba(canvasRgba, screenW, screenH, dayFrames[5], dateBox.digitW, dateBox.height, dateBox.dayX, dateBox.y);
          _blitColorkeyRgba(canvasRgba, screenW, screenH, dayFrames[5], dateBox.digitW, dateBox.height, dateBox.dayX + dateBox.digitW, dateBox.y);
        });
      }
    }

    // 4. All 10 Independent Telemetry & Hardware Gauge Widgets!
    if (activeComplications.isNotEmpty) {
      final count = activeComplications.length;
      for (var i = 0; i < count; i++) {
        final comp = activeComplications[i];
        final spec = config.specFor(comp);
        final cBox = resolveComplicationBox(config, comp, i, count);
        final compMatte = _sampleRegionAverageColor(
          referenceBgRgba,
          cBox.leftX,
          cBox.topY,
          cBox.boxW,
          cBox.boxH,
        );
        final valFg = spec.valueColor ?? primaryTextOnBg;
        final accFg = spec.accentColor ?? config.accentColor;
        final compFont = spec.fontStyle ??
            (config.fontStyle == DepthFontStyle.pixelArt
                ? DepthFontStyle.pixelArt
                : DepthFontStyle.mono);

        // Dedicated non-numeric dynamic hardware sprites (`batteryBar` Type 8, `stepGoalGauge` Type 32, `bluetooth` Type 9, `amPm` Type 16)
        if (comp == StudioComplication.batteryBar) {
          final bw = cBox.boxW;
          final bh = cBox.boxH;
          final frames = <Uint8List>[];
          for (var lvl = 0; lvl < 5; lvl++) {
            frames.add(
              await _renderCanvasSpriteRgba(
                width: bw,
                height: bh,
                matteBg: compMatte,
                paintFn: (c, sz) => paintBatteryBarFrameCanvas(
                  c,
                  sz,
                  lvl,
                  spec.iconVariant,
                  accFg,
                  mutedTextOnBg.withValues(alpha: 0.35),
                ),
              ),
            );
          }
          entries.add(_PackEntry(
            typeId: 8,
            width: bw,
            height: bh,
            x: cBox.leftX,
            y: cBox.topY,
            animCnt: 5,
            payload: _packFramesToRgb565(frames),
          ));
          previewOps.add((canvasRgba) {
            _blitColorkeyRgba(canvasRgba, screenW, screenH, frames[3], bw, bh, cBox.leftX, cBox.topY);
          });
          continue;
        }

        if (comp == StudioComplication.stepGoalGauge) {
          final gw = cBox.boxW;
          final gh = cBox.boxH;
          final frames = <Uint8List>[];
          for (var st = 0; st <= 10; st++) {
            frames.add(
              await _renderCanvasSpriteRgba(
                width: gw,
                height: gh,
                matteBg: compMatte,
                paintFn: (c, sz) => paintStepGoalFrameCanvas(
                  c,
                  sz,
                  st,
                  spec.iconVariant,
                  accFg,
                  mutedTextOnBg.withValues(alpha: 0.30),
                ),
              ),
            );
          }
          entries.add(_PackEntry(
            typeId: 32,
            width: gw,
            height: gh,
            x: cBox.leftX,
            y: cBox.topY,
            animCnt: 11,
            payload: _packFramesToRgb565(frames),
          ));
          previewOps.add((canvasRgba) {
            _blitColorkeyRgba(canvasRgba, screenW, screenH, frames[7], gw, gh, cBox.leftX, cBox.topY);
          });
          continue;
        }

        if (comp == StudioComplication.bluetooth) {
          final bw = cBox.boxW;
          final bh = cBox.boxH;
          final connectedSprite = await _renderCanvasSpriteRgba(
            width: bw,
            height: bh,
            matteBg: compMatte,
            paintFn: (c, sz) => paintTelemetryIconCanvas(
              c,
              Rect.fromLTWH(0, 0, sz.width, sz.height),
              StudioComplication.bluetooth,
              spec.iconVariant,
              accFg,
            ),
          );
          final disconnectedSprite = await _renderCanvasSpriteRgba(
            width: bw,
            height: bh,
            matteBg: compMatte,
            paintFn: (c, sz) => paintTelemetryIconCanvas(
              c,
              Rect.fromLTWH(0, 0, sz.width, sz.height),
              StudioComplication.bluetooth,
              spec.iconVariant,
              mutedTextOnBg.withValues(alpha: 0.45),
            ),
          );
          entries.add(_PackEntry(
            typeId: 9,
            width: bw,
            height: bh,
            x: cBox.leftX,
            y: cBox.topY,
            animCnt: 2,
            payload: _packFramesToRgb565([connectedSprite, disconnectedSprite]),
          ));
          previewOps.add((canvasRgba) {
            _blitColorkeyRgba(canvasRgba, screenW, screenH, connectedSprite, bw, bh, cBox.leftX, cBox.topY);
          });
          continue;
        }

        if (comp == StudioComplication.amPm) {
          final aw = cBox.boxW;
          final ah = cBox.boxH;
          final amSprite = await _renderGlyphRgba(
            text: 'AM',
            width: aw,
            height: ah,
            style: compFont,
            fontSize: 11.5 * cBox.scale,
            fgColor: accFg,
            matteBg: compMatte,
            alphaCutoff: 76,
          );
          final pmSprite = await _renderGlyphRgba(
            text: 'PM',
            width: aw,
            height: ah,
            style: compFont,
            fontSize: 11.5 * cBox.scale,
            fgColor: valFg,
            matteBg: compMatte,
            alphaCutoff: 76,
          );
          entries.add(_PackEntry(
            typeId: 16,
            width: aw,
            height: ah,
            x: cBox.leftX,
            y: cBox.topY,
            animCnt: 4,
            payload: _packFramesToRgb565([amSprite, pmSprite, amSprite, pmSprite]),
          ));
          previewOps.add((canvasRgba) {
            _blitColorkeyRgba(canvasRgba, screenW, screenH, amSprite, aw, ah, cBox.leftX, cBox.topY);
          });
          continue;
        }

        // Numeric telemetry widgets (`battery`, `steps`, `heartRate`, `calories`, `distance`, `weather`)
        final smallDigitW = cBox.digitW;
        final smallDigitH = cBox.digitH;
        final compDigits = <Uint8List>[];
        for (final ch in digit14Chars) {
          compDigits.add(
            await _renderGlyphRgba(
              text: ch,
              width: smallDigitW,
              height: smallDigitH,
              style: compFont,
              fontSize: (count >= 4 ? 11.8 : 12.8) * cBox.scale,
              fgColor: valFg,
              matteBg: compMatte,
              alphaCutoff: 76,
            ),
          );
        }
        final compDigits565 = _packFramesToRgb565(compDigits);
        final shareKey =
            'comp_digits_${smallDigitW}x${smallDigitH}_${compFont.index}_${valFg.toARGB32()}_${compMatte.toARGB32()}';

        // Render Header Icon OR Text Label OR Dynamic `Type 18` / `Type 20` sprite!
        final iconSize = (13 * cBox.scale).round().clamp(10, 20);
        int valueAreaCenterX = cBox.centerX;
        if (spec.layoutMode == ComplicationLayoutMode.iconLeft) {
          valueAreaCenterX = cBox.centerX + (iconSize ~/ 2) + 2;
        }

        if (spec.layoutMode == ComplicationLayoutMode.labelTop) {
          final labelStr = switch (comp) {
            StudioComplication.battery => 'BAT',
            StudioComplication.steps => 'STP',
            StudioComplication.heartRate => 'BPM',
            StudioComplication.calories => 'KCAL',
            StudioComplication.distance => 'DIST',
            StudioComplication.weather => 'TMP',
            _ => '',
          };
          final labelW = (38 * cBox.scale).round().clamp(26, 56);
          final labelRgba = await _renderGlyphRgba(
            text: labelStr,
            width: labelW,
            height: cBox.headerH,
            style: DepthFontStyle.grotesk,
            fontSize: 9.0 * cBox.scale,
            fgColor: accFg,
            matteBg: compMatte,
            alphaCutoff: 74,
          );
          _blitColorkeyRgba(
            staticBgDecorRgba,
            screenW,
            screenH,
            labelRgba,
            labelW,
            cBox.headerH,
            (cBox.centerX - labelW ~/ 2).clamp(2, screenW - labelW - 2),
            cBox.headerY,
          );
        } else if (spec.layoutMode == ComplicationLayoutMode.iconTop ||
            spec.layoutMode == ComplicationLayoutMode.iconLeft) {
          final iconX = spec.layoutMode == ComplicationLayoutMode.iconLeft
              ? cBox.leftX + 2
              : (cBox.centerX - iconSize ~/ 2).clamp(2, screenW - iconSize - 2);
          final iconY = spec.layoutMode == ComplicationLayoutMode.iconLeft
              ? (cBox.topY + (cBox.boxH - iconSize) ~/ 2).clamp(2, screenH - iconSize - 2)
              : cBox.headerY;

          if (comp == StudioComplication.weather) {
            // Real 16-frame hardware `Type 20` dynamic weather icon!
            final wFrames = <Uint8List>[];
            for (var cond = 0; cond < 16; cond++) {
              wFrames.add(
                await _renderCanvasSpriteRgba(
                  width: iconSize,
                  height: iconSize,
                  matteBg: compMatte,
                  paintFn: (c, sz) => paintWeatherConditionCanvas(
                    c,
                    sz,
                    cond,
                    accFg,
                    valFg,
                  ),
                ),
              );
            }
            entries.add(_PackEntry(
              typeId: 20,
              width: iconSize,
              height: iconSize,
              x: iconX,
              y: iconY,
              animCnt: 16,
              payload: _packFramesToRgb565(wFrames),
            ));
            previewOps.add((canvasRgba) {
              _blitColorkeyRgba(canvasRgba, screenW, screenH, wFrames[1], iconSize, iconSize, iconX, iconY);
            });
          } else if (comp == StudioComplication.heartRate && spec.livePulseIcon) {
            // Optional live `Type 18` pulsing PPG heart sprite!
            final h1 = await _renderCanvasSpriteRgba(
              width: iconSize,
              height: iconSize,
              matteBg: compMatte,
              paintFn: (c, sz) => paintTelemetryIconCanvas(
                c,
                Rect.fromLTWH(0, 0, sz.width, sz.height),
                comp,
                spec.iconVariant,
                accFg,
              ),
            );
            final h2 = await _renderCanvasSpriteRgba(
              width: iconSize,
              height: iconSize,
              matteBg: compMatte,
              paintFn: (c, sz) => paintTelemetryIconCanvas(
                c,
                Rect.fromLTWH(1.5, 1.5, sz.width - 3, sz.height - 3),
                comp,
                spec.iconVariant,
                accFg.withValues(alpha: 0.72),
              ),
            );
            entries.add(_PackEntry(
              typeId: 18,
              width: iconSize,
              height: iconSize,
              x: iconX,
              y: iconY,
              animTime: 250,
              animCnt: 2,
              payload: _packFramesToRgb565([h1, h2]),
            ));
            previewOps.add((canvasRgba) {
              _blitColorkeyRgba(canvasRgba, screenW, screenH, h1, iconSize, iconSize, iconX, iconY);
            });
          } else {
            final iconSprite = await _renderCanvasSpriteRgba(
              width: iconSize,
              height: iconSize,
              matteBg: compMatte,
              paintFn: (c, sz) => paintTelemetryIconCanvas(
                c,
                Rect.fromLTWH(0, 0, sz.width, sz.height),
                comp,
                spec.iconVariant,
                accFg,
              ),
            );
            _blitColorkeyRgba(
              staticBgDecorRgba,
              screenW,
              screenH,
              iconSprite,
              iconSize,
              iconSize,
              iconX,
              iconY,
            );
          }
        }

        switch (comp) {
          case StudioComplication.battery:
            final pctW = (11 * cBox.scale).round().clamp(8, 16);
            final totalW = smallDigitW * 3 + pctW + 1;
            final xStart = (valueAreaCenterX - totalW ~/ 2).clamp(2, screenW - totalW - 2);
            final pctRgba = await _renderGlyphRgba(
              text: '%',
              width: pctW,
              height: smallDigitH,
              style: DepthFontStyle.grotesk,
              fontSize: 11.0 * cBox.scale,
              fgColor: accFg,
              matteBg: compMatte,
              alphaCutoff: 76,
            );
            entries.add(_PackEntry(
              typeId: 33,
              width: smallDigitW,
              height: smallDigitH,
              x: xStart,
              y: cBox.valueY,
              animCnt: 14,
              payload: compDigits565,
              shareKey: shareKey,
            ));
            entries.add(_PackEntry(
              typeId: 34,
              width: pctW,
              height: smallDigitH,
              x: (xStart + smallDigitW * 3 + 1).clamp(2, screenW - pctW - 2),
              y: cBox.valueY,
              animCnt: 1,
              payload: _rgbaToRgb565Be(pctRgba, preserveColorkeyZero: true),
            ));
            previewOps.add((canvasRgba) {
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[11], smallDigitW, smallDigitH, xStart + smallDigitW ~/ 2, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[7], smallDigitW, smallDigitH, xStart + smallDigitW + smallDigitW ~/ 2, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, pctRgba, pctW, smallDigitH, xStart + smallDigitW * 3 + 1, cBox.valueY);
            });
            break;

          case StudioComplication.steps:
            final valW = smallDigitW * 5;
            final xStart = (valueAreaCenterX - valW ~/ 2).clamp(2, screenW - valW - 2);
            entries.add(_PackEntry(
              typeId: 25,
              width: smallDigitW,
              height: smallDigitH,
              x: xStart,
              y: cBox.valueY,
              animCnt: 14,
              payload: compDigits565,
              shareKey: shareKey,
            ));
            previewOps.add((canvasRgba) {
              final sx = xStart + smallDigitW ~/ 2;
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[11], smallDigitW, smallDigitH, sx, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[7], smallDigitW, smallDigitH, sx + smallDigitW, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[5], smallDigitW, smallDigitH, sx + smallDigitW * 2, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[3], smallDigitW, smallDigitH, sx + smallDigitW * 3, cBox.valueY);
            });
            break;

          case StudioComplication.heartRate:
            final valW = smallDigitW * 3;
            final xStart = (valueAreaCenterX - valW ~/ 2).clamp(2, screenW - valW - 2);
            entries.add(_PackEntry(
              typeId: 19,
              width: smallDigitW,
              height: smallDigitH,
              x: xStart,
              y: cBox.valueY,
              animCnt: 14,
              payload: compDigits565,
              shareKey: shareKey,
            ));
            previewOps.add((canvasRgba) {
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[10], smallDigitW, smallDigitH, xStart + smallDigitW ~/ 2, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[5], smallDigitW, smallDigitH, xStart + smallDigitW + smallDigitW ~/ 2, cBox.valueY);
            });
            break;

          case StudioComplication.calories:
            final valW = smallDigitW * 4;
            final xStart = (valueAreaCenterX - valW ~/ 2).clamp(2, screenW - valW - 2);
            entries.add(_PackEntry(
              typeId: 30,
              width: smallDigitW,
              height: smallDigitH,
              x: xStart,
              y: cBox.valueY,
              animCnt: 14,
              payload: compDigits565,
              shareKey: shareKey,
            ));
            previewOps.add((canvasRgba) {
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[7], smallDigitW, smallDigitH, xStart + smallDigitW ~/ 2, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[4], smallDigitW, smallDigitH, xStart + smallDigitW + smallDigitW ~/ 2, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[5], smallDigitW, smallDigitH, xStart + smallDigitW * 2 + smallDigitW ~/ 2, cBox.valueY);
            });
            break;

          case StudioComplication.distance:
            final unitW = (20 * cBox.scale).round().clamp(14, 28);
            final totalW = smallDigitW * 4 + unitW + 1;
            final xStart = (valueAreaCenterX - totalW ~/ 2).clamp(2, screenW - totalW - 2);
            final kmRgba = await _renderGlyphRgba(
              text: 'KM',
              width: unitW,
              height: smallDigitH,
              style: DepthFontStyle.grotesk,
              fontSize: 9.8 * cBox.scale,
              fgColor: accFg,
              matteBg: compMatte,
              alphaCutoff: 76,
            );
            final miRgba = await _renderGlyphRgba(
              text: 'MI',
              width: unitW,
              height: smallDigitH,
              style: DepthFontStyle.grotesk,
              fontSize: 9.8 * cBox.scale,
              fgColor: accFg,
              matteBg: compMatte,
              alphaCutoff: 76,
            );
            entries.add(_PackEntry(
              typeId: 47,
              width: smallDigitW,
              height: smallDigitH,
              x: xStart,
              y: cBox.valueY,
              animCnt: 14,
              payload: compDigits565,
              shareKey: shareKey,
            ));
            entries.add(_PackEntry(
              typeId: 48,
              width: unitW,
              height: smallDigitH,
              x: (xStart + smallDigitW * 4 + 1).clamp(2, screenW - unitW - 2),
              y: cBox.valueY,
              animCnt: 4,
              payload: _packFramesToRgb565([kmRgba, miRgba, kmRgba, miRgba]),
            ));
            previewOps.add((canvasRgba) {
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[9], smallDigitW, smallDigitH, xStart, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[1], smallDigitW, smallDigitH, xStart + smallDigitW, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[7], smallDigitW, smallDigitH, xStart + smallDigitW * 2, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, kmRgba, unitW, smallDigitH, xStart + smallDigitW * 4 + 1, cBox.valueY);
            });
            break;

          case StudioComplication.weather:
            final degW = (16 * cBox.scale).round().clamp(12, 22);
            final totalW = smallDigitW * 2 + degW + 1;
            final xStart = (valueAreaCenterX - totalW ~/ 2).clamp(2, screenW - totalW - 2);
            final degC = await _renderGlyphRgba(
              text: '°C',
              width: degW,
              height: smallDigitH,
              style: DepthFontStyle.grotesk,
              fontSize: 11.0 * cBox.scale,
              fgColor: accFg,
              matteBg: compMatte,
              alphaCutoff: 76,
            );
            final degF = await _renderGlyphRgba(
              text: '°F',
              width: degW,
              height: smallDigitH,
              style: DepthFontStyle.grotesk,
              fontSize: 11.0 * cBox.scale,
              fgColor: accFg,
              matteBg: compMatte,
              alphaCutoff: 76,
            );
            entries.add(_PackEntry(
              typeId: 21,
              width: smallDigitW,
              height: smallDigitH,
              x: xStart,
              y: cBox.valueY,
              animCnt: 14,
              payload: compDigits565,
              shareKey: shareKey,
            ));
            entries.add(_PackEntry(
              typeId: 22,
              width: degW,
              height: smallDigitH,
              x: (xStart + smallDigitW * 2 + 1).clamp(2, screenW - degW - 2),
              y: cBox.valueY,
              animCnt: 2,
              payload: _packFramesToRgb565([degC, degF]),
            ));
            previewOps.add((canvasRgba) {
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[5], smallDigitW, smallDigitH, xStart, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, compDigits[5], smallDigitW, smallDigitH, xStart + smallDigitW, cBox.valueY);
              _blitColorkeyRgba(canvasRgba, screenW, screenH, degC, degW, smallDigitH, xStart + smallDigitW * 2 + 1, cBox.valueY);
            });
            break;

          case StudioComplication.batteryBar:
          case StudioComplication.stepGoalGauge:
          case StudioComplication.bluetooth:
          case StudioComplication.amPm:
            break;
        }
      }
    }

    for (final frame in bgFrames) {
      _blitColorkeyRgba(frame, screenW, screenH, staticBgDecorRgba, screenW, screenH, 0, 0);
    }

    final previewRgba = Uint8List.fromList(bgFrames.first);
    for (final op in previewOps) {
      op(previewRgba);
    }
    if (depthOverlay != null) {
      _blitColorkeyRgba(
        previewRgba,
        screenW,
        screenH,
        depthOverlay.rgba,
        depthOverlay.width,
        depthOverlay.height,
        depthOverlay.x,
        depthOverlay.y,
      );
    }

    entries.add(_PackEntry(
      typeId: 10,
      width: screenW,
      height: screenH,
      x: 0,
      y: 0,
      animCnt: 1,
      payload: _rgbaToRgb565Be(previewRgba, preserveColorkeyZero: false),
    ));

    var activeBgFrames = List<Uint8List>.from(bgFrames);
    late Uint8List rawBin;
    late Uint8List rleBin;

    while (true) {
      final candidateEntries = List<_PackEntry>.from(entries);
      final bgPayloadBuilder = BytesBuilder(copy: false);
      for (final f in activeBgFrames) {
        bgPayloadBuilder.add(_rgbaToRgb565Be(f, preserveColorkeyZero: false));
      }
      candidateEntries.add(_PackEntry(
        typeId: 17,
        width: screenW,
        height: screenH,
        x: 0,
        y: 0,
        animTime: activeBgFrames.length > 1 ? 500 : 0,
        animCnt: activeBgFrames.length,
        payload: bgPayloadBuilder.takeBytes(),
      ));
      candidateEntries.sort((a, b) => a.typeId.compareTo(b.typeId));

      rawBin = _packRawWatchface(candidateEntries, snNo);
      rleBin = RleCodec.compressWatchfaceBin(rawBin, compressionMode: 2);

      if (rleBin.length <= WatchfaceBinary.maxFileSize - 16384 || activeBgFrames.length <= 1) {
        break;
      }
      final nextCount = math.max(1, activeBgFrames.length - 2);
      final reduced = <Uint8List>[];
      for (var i = 0; i < nextCount; i++) {
        reduced.add(activeBgFrames[((i * activeBgFrames.length) / nextCount).floor()]);
      }
      activeBgFrames = reduced;
    }

    final check = WatchfaceBinary.validate(rleBin);
    if (!check.isValid) {
      throw StateError('Compiled studio dial failed validation: ${check.errors.join("; ")}');
    }

    return CompiledDepthWatchface(
      snNo: snNo,
      snNoHex: check.header!.snNoHex,
      binBytes: rleBin,
      rawSizeBytes: rawBin.length,
      previewRgba: previewRgba,
      hasDepthOverlay: depthOverlay != null,
      depthBoxWidth: depthOverlay?.width ?? 0,
      depthBoxHeight: depthOverlay?.height ?? 0,
      frameCount: activeBgFrames.length,
    );
  }

  static Future<Uint8List> _renderCanvasSpriteRgba({
    required int width,
    required int height,
    required Color matteBg,
    required void Function(Canvas canvas, Size size) paintFn,
  }) async {
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder, Rect.fromLTWH(0, 0, width.toDouble(), height.toDouble()));
    paintFn(canvas, Size(width.toDouble(), height.toDouble()));
    final pic = recorder.endRecording();
    final img = await pic.toImage(width, height);
    final bd = await img.toByteData(format: ui.ImageByteFormat.rawRgba);
    img.dispose();
    pic.dispose();
    final src = bd!.buffer.asUint8List();
    final out = Uint8List(width * height * 4);
    final br = (matteBg.r * 255.0).round();
    final bg = (matteBg.g * 255.0).round();
    final bb = (matteBg.b * 255.0).round();
    for (var i = 0; i < width * height; i++) {
      final o = i * 4;
      final a = src[o + 3];
      if (a < 76) continue;
      final t = a / 255.0;
      final sr = (src[o] / t).clamp(0.0, 255.0);
      final sg = (src[o + 1] / t).clamp(0.0, 255.0);
      final sb = (src[o + 2] / t).clamp(0.0, 255.0);
      var r = (br + (sr - br) * t).round().clamp(0, 255);
      var g = (bg + (sg - bg) * t).round().clamp(0, 255);
      var b = (bb + (sb - bb) * t).round().clamp(0, 255);
      if ((r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) b = 8;
      out[o] = r;
      out[o + 1] = g;
      out[o + 2] = b;
      out[o + 3] = 255;
    }
    return out;
  }

  static Future<void> _compositeCanvasOverRgba(
    Uint8List dstRgba,
    ui.PictureRecorder recorder,
  ) async {
    final pic = recorder.endRecording();
    final img = await pic.toImage(screenW, screenH);
    final bd = await img.toByteData(format: ui.ImageByteFormat.rawRgba);
    img.dispose();
    pic.dispose();
    final overlay = bd!.buffer.asUint8List();
    for (var i = 0; i < screenW * screenH; i++) {
      final o = i * 4;
      final a = overlay[o + 3];
      if (a == 0) continue;
      final t = a / 255.0;
      dstRgba[o] = (dstRgba[o] * (1.0 - t) + overlay[o] * t).round().clamp(0, 255);
      dstRgba[o + 1] = (dstRgba[o + 1] * (1.0 - t) + overlay[o + 1] * t).round().clamp(0, 255);
      dstRgba[o + 2] = (dstRgba[o + 2] * (1.0 - t) + overlay[o + 2] * t).round().clamp(0, 255);
      dstRgba[o + 3] = 255;
    }
  }

  static (Uint8List, Uint8List) transformPhotoAndMask({
    required Uint8List bgRgba,
    required Uint8List fgMask,
    required double zoom,
    required double offsetX,
    required double offsetY,
  }) {
    final z = zoom.clamp(0.50, 4.0);
    final outRgba = Uint8List(screenW * screenH * 4);
    final outMask = Uint8List(screenW * screenH);
    const cx = screenW / 2.0;
    const cy = screenH / 2.0;

    for (var dy = 0; dy < screenH; dy++) {
      final sy = (dy - cy - offsetY) / z + cy;
      if (sy < 0 || sy > screenH - 1) {
        for (var dx = 0; dx < screenW; dx++) {
          outRgba[(dy * screenW + dx) * 4 + 3] = 255;
        }
        continue;
      }
      final y0 = sy.floor();
      final y1 = math.min(screenH - 1, y0 + 1);
      final fy = sy - y0;

      for (var dx = 0; dx < screenW; dx++) {
        final sx = (dx - cx - offsetX) / z + cx;
        final dstIdx = dy * screenW + dx;
        final doff = dstIdx * 4;
        if (sx < 0 || sx > screenW - 1) {
          outRgba[doff + 3] = 255;
          continue;
        }
        final x0 = sx.floor();
        final x1 = math.min(screenW - 1, x0 + 1);
        final fx = sx - x0;

        final i00 = y0 * screenW + x0;
        final i10 = y0 * screenW + x1;
        final i01 = y1 * screenW + x0;
        final i11 = y1 * screenW + x1;

        final w00 = (1.0 - fx) * (1.0 - fy);
        final w10 = fx * (1.0 - fy);
        final w01 = (1.0 - fx) * fy;
        final w11 = fx * fy;

        for (var c = 0; c < 3; c++) {
          final v = bgRgba[i00 * 4 + c] * w00 +
              bgRgba[i10 * 4 + c] * w10 +
              bgRgba[i01 * 4 + c] * w01 +
              bgRgba[i11 * 4 + c] * w11;
          outRgba[doff + c] = v.round().clamp(0, 255);
        }
        outRgba[doff + 3] = 255;

        final mv = fgMask[i00] * w00 + fgMask[i10] * w10 + fgMask[i01] * w01 + fgMask[i11] * w11;
        outMask[dstIdx] = mv.round().clamp(0, 255);
      }
    }
    return (outRgba, outMask);
  }

  static Uint8List buildForegroundCutoutRgba({
    required Uint8List bgRgba,
    required Uint8List fgMask,
    required int threshold,
  }) {
    final out = Uint8List(screenW * screenH * 4);
    for (var i = 0; i < screenW * screenH; i++) {
      final m = fgMask[i];
      if (m < threshold) continue;
      final o = i * 4;
      out[o] = bgRgba[o];
      out[o + 1] = bgRgba[o + 1];
      out[o + 2] = bgRgba[o + 2];
      final alpha = m >= threshold + 24 ? 255 : (((m - threshold) / 24.0) * 255).round().clamp(0, 255);
      out[o + 3] = alpha;
    }
    return out;
  }

  static int _safeClampInt(int value, int minVal, int maxVal) {
    if (minVal >= maxVal) return minVal;
    return value.clamp(minVal, maxVal);
  }

  static ResolvedClockBox resolveClockBox(DepthStudioConfig config) {
    final scale = config.effectiveClockScale;
    if (config.layout == StudioClockLayout.analog) {
      final radius = (104.0 * scale).clamp(52.0, 114.0);
      final rInt = radius.round();
      final cx = _safeClampInt(config.clockCenterX ?? 120, rInt + 2, screenW - rInt - 2);
      final cy = _safeClampInt(config.analogCenterY, rInt + 2, screenH - rInt - 2);
      return ResolvedClockBox(
        isAnalog: true,
        digitW: 0,
        digitH: 0,
        fontSize: 0,
        hourX: cx - rInt,
        hourY: cy - rInt,
        minX: cx - rInt,
        minY: cy - rInt,
        colonX: 0,
        colonW: 0,
        bandX: _safeClampInt(cx - rInt, 2, screenW - 2),
        bandY: _safeClampInt(cy - rInt, 2, screenH - 2),
        bandW: _safeClampInt(rInt * 2, 40, screenW - 4),
        bandH: _safeClampInt(rInt * 2, 40, screenH - 4),
        analogCx: cx,
        analogCy: cy,
        analogRadius: radius,
        scale: scale,
      );
    }

    if (config.layout == StudioClockLayout.stacked ||
        config.layout == StudioClockLayout.editorialLeft) {
      final isLeft = config.layout == StudioClockLayout.editorialLeft;
      final baseW = isLeft ? 46 : 52;
      final baseH = isLeft ? 68 : 74;
      final dw = (baseW * scale).round().clamp(24, 72);
      final dh = (baseH * scale).round().clamp(36, 108);
      final gap = (isLeft ? 4 : 6);
      final totalW = dw * 2;
      final totalH = dh * 2 + gap;
      final defaultCx = isLeft ? (18 + dw) : (screenW ~/ 2);
      final cx = _safeClampInt(config.clockCenterX ?? defaultCx, totalW ~/ 2 + 2, screenW - totalW ~/ 2 - 2);
      final startX = _safeClampInt(cx - totalW ~/ 2, 2, screenW - totalW - 2);
      final y0 = _safeClampInt(config.clockTopY, 4, screenH - totalH - 4);
      return ResolvedClockBox(
        isAnalog: false,
        digitW: dw,
        digitH: dh,
        fontSize: dh * 0.90,
        hourX: startX,
        hourY: y0,
        minX: startX,
        minY: y0 + dh + gap,
        colonX: 0,
        colonW: 0,
        bandX: startX,
        bandY: y0,
        bandW: totalW,
        bandH: totalH,
        analogCx: 120,
        analogCy: 140,
        analogRadius: 104.0,
        scale: scale,
      );
    }

    final dw = (44 * scale).round().clamp(22, 52);
    final dh = (74 * scale).round().clamp(36, 108);
    final colonW = config.colonStyle == StudioColonStyle.hidden
        ? (8 * scale).round().clamp(4, 12)
        : (22 * scale).round().clamp(12, 24);
    final totalW = dw * 4 + colonW;
    final cx = _safeClampInt(config.clockCenterX ?? 120, totalW ~/ 2 + 2, screenW - totalW ~/ 2 - 2);
    final startX = _safeClampInt(cx - totalW ~/ 2, 2, screenW - totalW - 2);
    final y0 = _safeClampInt(config.clockTopY, 4, screenH - dh - 4);
    return ResolvedClockBox(
      isAnalog: false,
      digitW: dw,
      digitH: dh,
      fontSize: dh * 0.88,
      hourX: startX,
      hourY: y0,
      colonX: startX + dw * 2,
      colonW: colonW,
      minX: startX + dw * 2 + colonW,
      minY: y0,
      bandX: startX,
      bandY: y0,
      bandW: totalW,
      bandH: dh,
      analogCx: 120,
      analogCy: 140,
      analogRadius: 104.0,
      scale: scale,
    );
  }

  static ResolvedSecondsBox resolveSecondsBox(DepthStudioConfig config) {
    final p = config.secondsPlacement;
    final sScale = (p?.scale ?? 1.0).clamp(0.60, 1.75);
    final secW = (14 * sScale).round().clamp(9, 25);
    final secH = (22 * sScale).round().clamp(14, 40);
    final totalW = secW * 2;
    final clock = resolveClockBox(config);

    final placeRightOfMinutes = config.layout == StudioClockLayout.editorialLeft ||
        config.layout == StudioClockLayout.stacked;
    final defaultCx = placeRightOfMinutes
        ? (clock.minX + clock.digitW * 2 + 10 + secW)
        : clock.centerX;
    final defaultY = config.layout == StudioClockLayout.editorialLeft
        ? (clock.minY + clock.digitH - secH - 4)
        : (config.layout == StudioClockLayout.stacked
            ? (clock.minY + ((clock.digitH - secH) ~/ 2))
            : math.min(screenH - secH - 6, clock.bandY + clock.bandH + 6));

    final cx = _safeClampInt(p?.centerX ?? defaultCx, totalW ~/ 2 + 2, screenW - totalW ~/ 2 - 2);
    final x = _safeClampInt(cx - totalW ~/ 2, 2, screenW - totalW - 2);
    final y = _safeClampInt(p?.topY ?? defaultY, 4, screenH - secH - 4);

    return ResolvedSecondsBox(x: x, y: y, digitW: secW, digitH: secH, scale: sScale);
  }

  static ResolvedDateBox resolveDateBox(DepthStudioConfig config) {
    final p = config.datePlacement;
    final dScale = p.scale.clamp(0.65, 1.50);
    final wordW = (38 * dScale).round().clamp(26, 54);
    final digitW = (10 * dScale).round().clamp(7, 15);
    final h = (16 * dScale).round().clamp(11, 25);
    final gap = (12 * dScale).round().clamp(8, 18);

    int totalW;
    switch (config.dateFormat) {
      case StudioDateFormat.weekdayDayMonth:
        totalW = wordW + gap + digitW * 2 + gap + wordW;
        break;
      case StudioDateFormat.dayMonth:
        totalW = digitW * 2 + gap + wordW;
        break;
      case StudioDateFormat.weekdayDay:
        totalW = wordW + gap + digitW * 2;
        break;
      case StudioDateFormat.numericSlash:
        totalW = digitW * 2 + gap + digitW * 2;
        break;
      case StudioDateFormat.dayOnlyWindow:
        totalW = digitW * 2 + 4;
        break;
    }

    final defaultY = config.bezelStyle == StudioBezelStyle.santosScrews && p.topY < 18 ? 19 : p.topY;
    final cx = _safeClampInt(p.centerX, totalW ~/ 2 + 2, screenW - totalW ~/ 2 - 2);
    final x = _safeClampInt(cx - totalW ~/ 2, 2, screenW - totalW - 2);
    final y = _safeClampInt(defaultY, 4, screenH - h - 4);

    int weekdayX = x;
    int dot1X = x;
    int dayX = x;
    int dot2X = x;
    int monthX = x;

    switch (config.dateFormat) {
      case StudioDateFormat.weekdayDayMonth:
        weekdayX = x;
        dot1X = weekdayX + wordW + gap ~/ 2;
        dayX = weekdayX + wordW + gap;
        dot2X = dayX + digitW * 2 + gap ~/ 2;
        monthX = dayX + digitW * 2 + gap;
        break;
      case StudioDateFormat.dayMonth:
        dayX = x;
        dot2X = dayX + digitW * 2 + gap ~/ 2;
        monthX = dayX + digitW * 2 + gap;
        break;
      case StudioDateFormat.weekdayDay:
        weekdayX = x;
        dot1X = weekdayX + wordW + gap ~/ 2;
        dayX = weekdayX + wordW + gap;
        break;
      case StudioDateFormat.numericSlash:
        weekdayX = x;
        dot1X = weekdayX + digitW * 2 + gap ~/ 2;
        dayX = weekdayX + digitW * 2 + gap;
        break;
      case StudioDateFormat.dayOnlyWindow:
        dayX = x + 2;
        break;
    }

    return ResolvedDateBox(
      x: x,
      y: y,
      totalW: totalW,
      height: h,
      weekdayX: weekdayX,
      dayX: dayX,
      monthX: monthX,
      dot1X: dot1X,
      dot2X: dot2X,
      dotY: y + h ~/ 2,
      wordW: wordW,
      digitW: digitW,
      scale: dScale,
      format: config.dateFormat,
    );
  }

  /// Collision-free smart coordinate resolver for up to ALL 10 simultaneous Telemetry Widgets!
  static ResolvedComplicationBox resolveComplicationBox(
    DepthStudioConfig config,
    StudioComplication comp,
    int slotIndex,
    int slotCount,
  ) {
    final p = config.complicationPlacements[comp];
    final spec = config.specFor(comp);
    final cScale = (p?.scale ?? 1.0).clamp(0.65, 1.55);
    final baseDigitW = slotCount >= 4 ? 8 : (slotCount == 3 ? 9 : 10);
    final digitW = (baseDigitW * cScale).round().clamp(6, 15);
    final digitH = (14 * cScale).round().clamp(10, 23);
    final headerH = (12 * cScale).round().clamp(9, 18);
    final gap = (3 * cScale).round().clamp(2, 6);

    int boxW;
    int boxH;
    if (comp == StudioComplication.batteryBar) {
      boxW = (44 * cScale).round().clamp(30, 68);
      boxH = (16 * cScale).round().clamp(12, 26);
    } else if (comp == StudioComplication.stepGoalGauge) {
      final isBar = spec.iconVariant == ComplicationIconVariant.technical ||
          spec.iconVariant == ComplicationIconVariant.modernOutline;
      boxW = isBar ? (50 * cScale).round().clamp(34, 76) : (32 * cScale).round().clamp(22, 48);
      boxH = isBar ? (16 * cScale).round().clamp(12, 26) : (32 * cScale).round().clamp(22, 48);
    } else if (comp == StudioComplication.bluetooth) {
      boxW = (18 * cScale).round().clamp(14, 28);
      boxH = (18 * cScale).round().clamp(14, 28);
    } else if (comp == StudioComplication.amPm) {
      boxW = (26 * cScale).round().clamp(20, 38);
      boxH = (16 * cScale).round().clamp(12, 24);
    } else {
      final rawValW = switch (comp) {
        StudioComplication.battery => digitW * 3 + (11 * cScale).round().clamp(8, 16) + 2,
        StudioComplication.steps => digitW * 5,
        StudioComplication.heartRate => digitW * 3,
        StudioComplication.calories => digitW * 4,
        StudioComplication.distance => digitW * 4 + (20 * cScale).round().clamp(14, 28) + 2,
        StudioComplication.weather => digitW * 2 + (16 * cScale).round().clamp(12, 22) + 2,
        _ => digitW * 3,
      };
      if (spec.layoutMode == ComplicationLayoutMode.iconLeft) {
        boxW = (rawValW + headerH + 6).clamp(40, 108);
        boxH = math.max(digitH, headerH) + 4;
      } else if (spec.layoutMode == ComplicationLayoutMode.valueOnly) {
        boxW = rawValW.clamp(30, 96);
        boxH = digitH + 2;
      } else {
        boxW = rawValW.clamp(34, 96);
        boxH = headerH + gap + digitH;
      }
    }

    // Smart auto-slots safe inside R=38px rounded-square corners for 1..10 active widgets!
    final (int defaultCx, int defaultTopY) = _defaultSlotPosition(slotIndex, slotCount, comp);
    final safeTopY = config.bezelStyle == StudioBezelStyle.santosScrews && p == null && defaultTopY > 228
        ? 226
        : defaultTopY;

    final cx = _safeClampInt(p?.centerX ?? defaultCx, boxW ~/ 2 + 6, screenW - boxW ~/ 2 - 6);
    final topY = _safeClampInt(p?.topY ?? safeTopY, 4, screenH - boxH - 6);
    final valueY = (spec.layoutMode == ComplicationLayoutMode.iconLeft ||
            spec.layoutMode == ComplicationLayoutMode.valueOnly)
        ? _safeClampInt(topY + (boxH - digitH) ~/ 2, 4, screenH - digitH - 4)
        : _safeClampInt(topY + headerH + gap, 4, screenH - digitH - 4);

    return ResolvedComplicationBox(
      complication: comp,
      centerX: cx,
      topY: topY,
      headerY: topY,
      valueY: valueY,
      digitW: digitW,
      digitH: digitH,
      headerH: headerH,
      boxW: boxW,
      boxH: boxH,
      scale: cScale,
      layoutMode: spec.layoutMode,
    );
  }

  static (int, int) _defaultSlotPosition(int idx, int total, StudioComplication comp) {
    // Status badges default cleanly near top shoulders when multiple widgets are active
    if (total > 4 && comp == StudioComplication.bluetooth) return (36, 16);
    if (total > 4 && comp == StudioComplication.amPm) return (204, 16);

    if (total == 1) return (120, 234);
    if (total == 2) return (idx == 0 ? 68 : 172, 232);
    if (total == 3) {
      const xs = [48, 120, 192];
      return (xs[idx.clamp(0, 2)], 232);
    }
    if (total == 4) {
      return (idx.isEven ? 68 : 172, idx < 2 ? 200 : 238);
    }
    if (total <= 6) {
      const xs = [48, 120, 192];
      return (xs[idx % 3], idx < 3 ? 196 : 238);
    }
    // 7..10 widgets: top telemetry band + 2 bottom rows
    const grid = <(int, int)>[
      (48, 166),
      (120, 166),
      (192, 166),
      (48, 202),
      (120, 202),
      (192, 202),
      (68, 240),
      (172, 240),
      (38, 38),
      (202, 38),
    ];
    return grid[idx.clamp(0, grid.length - 1)];
  }

  static Future<void> _drawAnalogDialIndices(
    Uint8List dstRgba, {
    required Color tickColor,
    required Color accentColor,
    required StudioDialNumerals numerals,
    double cx = screenW / 2.0,
    double cy = screenH / 2.0,
    double radiusScale = 1.0,
  }) async {
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder, Rect.fromLTWH(0, 0, screenW.toDouble(), screenH.toDouble()));

    final majorPaint = Paint()
      ..color = tickColor
      ..strokeWidth = (2.5 * radiusScale).clamp(1.4, 3.5)
      ..strokeCap = StrokeCap.round;
    final accentPaint = Paint()
      ..color = accentColor
      ..strokeWidth = (3.1 * radiusScale).clamp(1.8, 4.2)
      ..strokeCap = StrokeCap.round;
    final minorPaint = Paint()
      ..color = tickColor.withValues(alpha: 0.42)
      ..strokeWidth = (1.15 * radiusScale).clamp(0.8, 1.8)
      ..strokeCap = StrokeCap.round;

    final rOuter = (102.0 * radiusScale).clamp(52.0, 114.0);
    for (var i = 0; i < 60; i++) {
      final isHour = i % 5 == 0;
      if (!isHour && numerals == StudioDialNumerals.hoursOnly) continue;
      final isCardinal = i % 15 == 0;
      if (isCardinal && (numerals == StudioDialNumerals.roman || numerals == StudioDialNumerals.arabic)) {
        continue;
      }
      final angle = (i * 6.0 - 90.0) * math.pi / 180.0;
      final rInner = isCardinal ? rOuter * 0.84 : (isHour ? rOuter * 0.89 : rOuter * 0.95);
      canvas.drawLine(
        Offset(cx + math.cos(angle) * rInner, cy + math.sin(angle) * rInner),
        Offset(cx + math.cos(angle) * rOuter, cy + math.sin(angle) * rOuter),
        isCardinal ? accentPaint : (isHour ? majorPaint : minorPaint),
      );
    }

    if (numerals == StudioDialNumerals.roman || numerals == StudioDialNumerals.arabic) {
      final labels = numerals == StudioDialNumerals.roman
          ? const [('XII', -90.0), ('III', 0.0), ('VI', 90.0), ('IX', 180.0)]
          : const [('12', -90.0), ('3', 0.0), ('6', 90.0), ('9', 180.0)];
      final rText = rOuter * 0.78;
      for (final item in labels) {
        final rad = item.$2 * math.pi / 180.0;
        final tp = TextPainter(
          text: TextSpan(
            text: item.$1,
            style: TextStyle(
              color: item.$1 == 'XII' || item.$1 == '12' ? accentColor : tickColor,
              fontSize: (14.5 * radiusScale).clamp(10.0, 19.0),
              fontWeight: FontWeight.w700,
              fontFamily: numerals == StudioDialNumerals.roman ? 'serif' : 'PlusJakartaSans',
              height: 1.0,
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(
          canvas,
          Offset(cx + math.cos(rad) * rText - tp.width / 2.0, cy + math.sin(rad) * rText - tp.height / 2.0),
        );
      }
    }

    final picture = recorder.endRecording();
    final image = await picture.toImage(screenW, screenH);
    final bd = await image.toByteData(format: ui.ImageByteFormat.rawRgba);
    image.dispose();
    picture.dispose();
    final overlay = bd!.buffer.asUint8List();
    for (var i = 0; i < screenW * screenH; i++) {
      final o = i * 4;
      if (overlay[o + 3] < 64) continue;
      var r = overlay[o];
      var g = overlay[o + 1];
      var b = overlay[o + 2];
      if ((r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) b = 8;
      dstRgba[o] = r;
      dstRgba[o + 1] = g;
      dstRgba[o + 2] = b;
      dstRgba[o + 3] = 255;
    }
  }

  /// 7 Distinct Horological Hand Profiles (`Sword`, `Baton`, `Skeleton`, `Breguet`, `Pilot`, `Diver`, `Minimal`)!
  static void paintHorologicalHandCanvas(
    Canvas canvas, {
    required double width,
    required double height,
    required double pivotY,
    required StudioAnalogStyle style,
    required Color color,
    required Color accentColor,
    required bool isSecond,
    bool antiAlias = true,
  }) {
    final cx = width / 2.0;
    final fillPaint = Paint()
      ..color = color
      ..style = PaintingStyle.fill
      ..isAntiAlias = antiAlias;
    final lightFacet = Color.lerp(color, Colors.white, 0.24)!;
    final darkFacet = Color.lerp(color, Colors.black, 0.22)!;
    final lumeColor = color.computeLuminance() > 0.72
        ? Color.lerp(accentColor, Colors.white, 0.35)!
        : const Color(0xFFF6F9F0);

    if (isSecond) {
      final needlePaint = Paint()
        ..color = color
        ..strokeWidth = (width * 0.13).clamp(1.4, 2.2)
        ..strokeCap = StrokeCap.round
        ..isAntiAlias = antiAlias;
      canvas.drawLine(Offset(cx, 2.0), Offset(cx, height - 4.0), needlePaint);

      if (style == StudioAnalogStyle.sword || style == StudioAnalogStyle.pilot) {
        final tailDiamond = Path()
          ..moveTo(cx, pivotY + 3.0)
          ..lineTo(cx + width * 0.24, (pivotY + height) * 0.52)
          ..lineTo(cx, height - 1.5)
          ..lineTo(cx - width * 0.24, (pivotY + height) * 0.52)
          ..close();
        canvas.drawPath(tailDiamond, fillPaint);
      } else if (style == StudioAnalogStyle.diver) {
        // Diver luminous lollipop near the tip!
        final lolliCy = pivotY * 0.32;
        canvas.drawCircle(Offset(cx, lolliCy), (width * 0.26).clamp(2.6, 4.4), fillPaint);
        canvas.drawCircle(Offset(cx, lolliCy), (width * 0.14).clamp(1.3, 2.4), Paint()..color = lumeColor);
      } else if (style == StudioAnalogStyle.skeleton || style == StudioAnalogStyle.breguet) {
        final ringCenter = Offset(cx, style == StudioAnalogStyle.breguet ? pivotY * 0.30 : height - 6.0);
        final ringR = (width * 0.24).clamp(2.4, 4.2);
        final ringPath = Path()
          ..fillType = PathFillType.evenOdd
          ..addOval(Rect.fromCircle(center: ringCenter, radius: ringR))
          ..addOval(Rect.fromCircle(center: ringCenter, radius: ringR * 0.50));
        canvas.drawPath(ringPath, fillPaint);
      } else {
        canvas.drawCircle(Offset(cx, height - 5.0), (width * 0.20).clamp(2.0, 3.4), fillPaint);
      }
      canvas.drawCircle(Offset(cx, pivotY), (width * 0.24).clamp(2.6, 3.8), fillPaint);
      return;
    }

    switch (style) {
      case StudioAnalogStyle.sword:
        final bellyY = pivotY * 0.56;
        final halfBlade = (width * 0.44).clamp(4.8, 11.5);
        final collarHalf = (width * 0.13).clamp(1.6, 3.2);
        final tailFlair = (width * 0.23).clamp(2.6, 5.5);
        final tailMidY = pivotY + (height - pivotY) * 0.62;
        final leftP = Path()
          ..moveTo(cx, 1.5)
          ..lineTo(cx - halfBlade, bellyY)
          ..lineTo(cx - collarHalf, pivotY)
          ..lineTo(cx - tailFlair, tailMidY)
          ..lineTo(cx, height - 1.5)
          ..close();
        final rightP = Path()
          ..moveTo(cx, 1.5)
          ..lineTo(cx + halfBlade, bellyY)
          ..lineTo(cx + collarHalf, pivotY)
          ..lineTo(cx + tailFlair, tailMidY)
          ..lineTo(cx, height - 1.5)
          ..close();
        canvas.drawPath(leftP, Paint()..color = lightFacet..isAntiAlias = antiAlias);
        canvas.drawPath(rightP, Paint()..color = darkFacet..isAntiAlias = antiAlias);
        canvas.drawCircle(Offset(cx, pivotY), (width * 0.22).clamp(3.2, 5.0), fillPaint);
        break;

      case StudioAnalogStyle.baton:
        final halfW = (width * 0.27).clamp(3.0, 6.8);
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTRB(cx - halfW, 3.5, cx + halfW, height - 4.0),
            Radius.circular((halfW * 0.45).clamp(1.2, 2.8)),
          ),
          fillPaint,
        );
        final lumeHalf = (halfW * 0.46).clamp(1.2, 3.0);
        if (pivotY > 18) {
          canvas.drawRRect(
            RRect.fromRectAndRadius(
              Rect.fromLTRB(cx - lumeHalf, 8.0, cx + lumeHalf, pivotY - 7.0),
              const Radius.circular(1.2),
            ),
            Paint()..color = lumeColor..isAntiAlias = antiAlias,
          );
        }
        canvas.drawCircle(Offset(cx, pivotY), (halfW * 1.15).clamp(3.6, 5.6), fillPaint);
        break;

      case StudioAnalogStyle.skeleton:
        final halfW = (width * 0.37).clamp(4.0, 9.0);
        final cutHalfW = (halfW * 0.52).clamp(1.8, 4.6);
        final tipBaseY = (pivotY * 0.28).clamp(10.0, 26.0);
        final windowBottomY = math.max(tipBaseY + 4.0, pivotY - 6.5);
        final skeletonPath = Path()
          ..fillType = PathFillType.evenOdd
          ..moveTo(cx, 1.5)
          ..lineTo(cx + halfW, tipBaseY)
          ..lineTo(cx + halfW * 0.84, pivotY + 2.0)
          ..lineTo(cx + halfW * 0.55, height - 3.0)
          ..lineTo(cx - halfW * 0.55, height - 3.0)
          ..lineTo(cx - halfW * 0.84, pivotY + 2.0)
          ..lineTo(cx - halfW, tipBaseY)
          ..close()
          ..addRRect(
            RRect.fromRectAndRadius(
              Rect.fromLTRB(cx - cutHalfW, tipBaseY + 2.0, cx + cutHalfW, windowBottomY),
              const Radius.circular(1.8),
            ),
          );
        canvas.drawPath(skeletonPath, fillPaint);
        final tipLume = Path()
          ..moveTo(cx, 4.2)
          ..lineTo(cx + cutHalfW * 0.8, tipBaseY - 2.0)
          ..lineTo(cx - cutHalfW * 0.8, tipBaseY - 2.0)
          ..close();
        canvas.drawPath(tipLume, Paint()..color = lumeColor..isAntiAlias = antiAlias);
        final hubPath = Path()
          ..fillType = PathFillType.evenOdd
          ..addOval(Rect.fromCircle(center: Offset(cx, pivotY), radius: (width * 0.24).clamp(3.6, 5.4)))
          ..addOval(Rect.fromCircle(center: Offset(cx, pivotY), radius: (width * 0.10).clamp(1.4, 2.2)));
        canvas.drawPath(hubPath, fillPaint);
        break;

      case StudioAnalogStyle.breguet:
        final shaftHalf = (width * 0.11).clamp(1.2, 2.4);
        final pommeCy = (pivotY * 0.30).clamp(12.0, 28.0);
        final outerR = (width * 0.35).clamp(4.0, 8.2);
        final holeR = outerR * 0.54;
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTRB(cx - shaftHalf, pommeCy + outerR - 1.0, cx + shaftHalf, height - 3.0),
            const Radius.circular(1.2),
          ),
          fillPaint,
        );
        final tipNeedle = Path()
          ..moveTo(cx, 1.5)
          ..lineTo(cx + shaftHalf * 1.15, pommeCy - outerR + 1.5)
          ..lineTo(cx - shaftHalf * 1.15, pommeCy - outerR + 1.5)
          ..close();
        canvas.drawPath(tipNeedle, fillPaint);
        final pommePath = Path()
          ..fillType = PathFillType.evenOdd
          ..addOval(Rect.fromCircle(center: Offset(cx, pommeCy), radius: outerR))
          ..addOval(Rect.fromCircle(center: Offset(cx, pommeCy - outerR * 0.14), radius: holeR));
        canvas.drawPath(pommePath, fillPaint);
        canvas.drawCircle(Offset(cx, pivotY), (width * 0.21).clamp(3.2, 4.8), fillPaint);
        break;

      case StudioAnalogStyle.pilot:
        // Aviation Flieger Cathedral lozenge with segmented lume windows!
        final halfW = (width * 0.38).clamp(4.2, 9.2);
        final shoulderY = pivotY * 0.24;
        final pilotOuter = Path()
          ..moveTo(cx, 1.5)
          ..lineTo(cx + halfW, shoulderY)
          ..lineTo(cx + halfW * 0.52, pivotY)
          ..lineTo(cx + halfW * 0.36, height - 2.5)
          ..lineTo(cx - halfW * 0.36, height - 2.5)
          ..lineTo(cx - halfW * 0.52, pivotY)
          ..lineTo(cx - halfW, shoulderY)
          ..close();
        canvas.drawPath(pilotOuter, Paint()..color = darkFacet..isAntiAlias = antiAlias);
        final innerLume = Path()
          ..moveTo(cx, 5.0)
          ..lineTo(cx + halfW * 0.62, shoulderY + 1.5)
          ..lineTo(cx + halfW * 0.32, pivotY - 6.0)
          ..lineTo(cx - halfW * 0.32, pivotY - 6.0)
          ..lineTo(cx - halfW * 0.62, shoulderY + 1.5)
          ..close();
        canvas.drawPath(innerLume, Paint()..color = lumeColor..isAntiAlias = antiAlias);
        // Cathedral cross-bar
        canvas.drawLine(
          Offset(cx - halfW * 0.58, pivotY * 0.48),
          Offset(cx + halfW * 0.58, pivotY * 0.48),
          Paint()..color = darkFacet..strokeWidth = 2.0,
        );
        canvas.drawCircle(Offset(cx, pivotY), (width * 0.23).clamp(3.4, 5.2), fillPaint);
        break;

      case StudioAnalogStyle.diver:
        // Bold Submariner / Broad-Arrow Diver hand with circular Tri-Star medallion + arrow tip!
        final shaftHalf = (width * 0.20).clamp(2.2, 4.8);
        final arrowHalf = (width * 0.42).clamp(4.6, 10.0);
        final medCy = pivotY * 0.36;
        final medR = (width * 0.34).clamp(3.8, 8.0);
        canvas.drawRect(Rect.fromLTRB(cx - shaftHalf, medCy, cx + shaftHalf, height - 3.5), fillPaint);
        final arrow = Path()
          ..moveTo(cx, 1.5)
          ..lineTo(cx + arrowHalf, medCy - medR * 0.35)
          ..lineTo(cx - arrowHalf, medCy - medR * 0.35)
          ..close();
        canvas.drawPath(arrow, fillPaint);
        canvas.drawCircle(Offset(cx, medCy), medR, fillPaint);
        canvas.drawCircle(Offset(cx, medCy), medR * 0.62, Paint()..color = lumeColor..isAntiAlias = antiAlias);
        canvas.drawCircle(Offset(cx, pivotY), (width * 0.24).clamp(3.5, 5.4), fillPaint);
        break;

      case StudioAnalogStyle.minimal:
        final wireHalf = (width * 0.095).clamp(1.1, 2.0);
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromLTRB(cx - wireHalf, 4.0, cx + wireHalf, pivotY + 5.0),
            Radius.circular(wireHalf),
          ),
          fillPaint,
        );
        canvas.drawCircle(Offset(cx, pivotY), (width * 0.18).clamp(2.8, 4.0), fillPaint);
        break;
    }
  }

  static Future<Uint8List> renderAnalogHandRgba({
    required int width,
    required int height,
    required int pivotY,
    required StudioAnalogStyle style,
    required Color color,
    Color accentColor = const Color(0xFFF0442C),
    Color matteBg = const Color(0xFF101218),
    required bool isSecond,
  }) async {
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder, Rect.fromLTWH(0, 0, width.toDouble(), height.toDouble()));
    paintHorologicalHandCanvas(
      canvas,
      width: width.toDouble(),
      height: height.toDouble(),
      pivotY: pivotY.toDouble(),
      style: style,
      color: color,
      accentColor: accentColor,
      isSecond: isSecond,
      antiAlias: true,
    );
    final picture = recorder.endRecording();
    final image = await picture.toImage(width, height);
    final bd = await image.toByteData(format: ui.ImageByteFormat.rawRgba);
    image.dispose();
    picture.dispose();
    final raw = bd!.buffer.asUint8List();
    final out = Uint8List(width * height * 4);
    final br = (matteBg.r * 255.0).round();
    final bg = (matteBg.g * 255.0).round();
    final bb = (matteBg.b * 255.0).round();

    for (var i = 0; i < width * height; i++) {
      final o = i * 4;
      final a = raw[o + 3];
      if (a < 105) continue;
      final t = a / 255.0;
      final sr = (raw[o] / t).clamp(0.0, 255.0);
      final sg = (raw[o + 1] / t).clamp(0.0, 255.0);
      final sb = (raw[o + 2] / t).clamp(0.0, 255.0);
      var r = (br + (sr - br) * t).round().clamp(0, 255);
      var g = (bg + (sg - bg) * t).round().clamp(0, 255);
      var b = (bb + (sb - bb) * t).round().clamp(0, 255);
      if ((r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) b = 8;
      out[o] = r;
      out[o + 1] = g;
      out[o + 2] = b;
      out[o + 3] = 255;
    }
    return out;
  }

  static void _drawRotatedHandPreview(
    Uint8List dst,
    Uint8List handRgba,
    int hw,
    int hh,
    int pivotY,
    double degrees,
    int centerX,
    int centerY,
  ) {
    final rad = degrees * math.pi / 180.0;
    final cosA = math.cos(rad);
    final sinA = math.sin(rad);
    final pivotX = hw / 2.0;
    for (var sy = 0; sy < hh; sy++) {
      for (var sx = 0; sx < hw; sx++) {
        final so = (sy * hw + sx) * 4;
        if (handRgba[so + 3] == 0) continue;
        final rx = sx - pivotX;
        final ry = sy - pivotY;
        final tx = (centerX + rx * cosA - ry * sinA).round();
        final ty = (centerY + rx * sinA + ry * cosA).round();
        if (tx < 0 || tx >= screenW || ty < 0 || ty >= screenH) continue;
        final doff = (ty * screenW + tx) * 4;
        dst[doff] = handRgba[so];
        dst[doff + 1] = handRgba[so + 1];
        dst[doff + 2] = handRgba[so + 2];
        dst[doff + 3] = 255;
      }
    }
  }

  static Uint8List _packRawWatchface(List<_PackEntry> entries, int snNo) {
    const headerLen = RleCodec.headerSize;
    const entryLen = RleCodec.entrySize;
    const sepLen = RleCodec.separatorSize;
    final pixelBase = headerLen + entries.length * entryLen + sepLen;
    var currentAddr = pixelBase;
    final sharedAddr = <String, int>{};
    final entryTable = BytesBuilder(copy: false);
    final payload = BytesBuilder(copy: false);

    for (final e in entries) {
      int addr;
      if (e.shareKey != null && sharedAddr.containsKey(e.shareKey)) {
        addr = sharedAddr[e.shareKey]!;
      } else {
        addr = currentAddr;
        payload.add(e.payload);
        currentAddr += e.payload.length;
        if (e.shareKey != null) {
          sharedAddr[e.shareKey!] = addr;
        }
      }

      final rec = Uint8List(entryLen);
      final view = ByteData.sublistView(rec);
      view.setUint16(0, e.typeId, Endian.little);
      view.setUint16(2, e.width, Endian.little);
      view.setUint32(4, addr, Endian.little);
      view.setUint16(8, e.height, Endian.little);
      view.setUint16(10, e.x, Endian.little);
      view.setUint16(12, e.y, Endian.little);
      view.setUint16(14, e.animTime, Endian.little);
      rec[16] = e.animCnt;
      if (e.typeId >= 1 && e.typeId <= 3) {
        rec[21] = e.height & 0xFF;
        rec[22] = e.pivotY & 0xFF;
        rec[23] = e.width & 0xFF;
      }
      entryTable.add(rec);
    }

    final bodyBuilder = BytesBuilder(copy: false);
    bodyBuilder.add(entryTable.takeBytes());
    bodyBuilder.add(Uint8List(sepLen));
    bodyBuilder.add(payload.takeBytes());
    final body = bodyBuilder.takeBytes();

    final header = Uint8List(headerLen);
    final hView = ByteData.sublistView(header);
    hView.setUint32(0, snNo, Endian.little);
    hView.setUint32(4, body.length, Endian.little);
    hView.setUint32(8, Crc32.compute(body), Endian.little);
    hView.setUint16(12, screenW, Endian.little);
    hView.setUint16(14, screenH, Endian.little);
    header[16] = 1;
    header[17] = 1;
    header[18] = 0xFF;
    header[19] = 0;
    header[20] = 0xFF;
    header[21] = 0xFF;
    header[22] = 0xFF;
    header[23] = 0xFF;

    final full = Uint8List(headerLen + body.length);
    full.setRange(0, headerLen, header);
    full.setRange(headerLen, full.length, body);
    return full;
  }

  static Uint8List _gradeBackground(
    Uint8List srcRgba, {
    required double dimming,
    required double vignetteStrength,
    required bool topShadow,
    required bool bottomShadow,
  }) {
    final out = Uint8List.fromList(srcRgba);
    final baseKeep = (1.0 - dimming).clamp(0.25, 1.0);
    const cx = screenW / 2.0;
    const cy = screenH / 2.0;
    final maxR = math.sqrt(cx * cx + cy * cy);

    for (var y = 0; y < screenH; y++) {
      final yf = y / (screenH - 1);
      var edgeShadow = 0.0;
      if (topShadow && yf < 0.22) {
        final t = 1.0 - (yf / 0.22);
        edgeShadow = math.max(edgeShadow, 0.44 * t * t);
      }
      if (bottomShadow && yf > 0.74) {
        final t = (yf - 0.74) / 0.26;
        edgeShadow = math.max(edgeShadow, 0.62 * t * t);
      }
      final dy = y - cy;
      for (var x = 0; x < screenW; x++) {
        final dx = x - cx;
        final rNorm = math.sqrt(dx * dx + dy * dy) / maxR;
        final radVig = vignetteStrength * math.pow(rNorm, 2.2).toDouble();
        final keep = (baseKeep * (1.0 - math.max(edgeShadow, radVig))).clamp(0.0, 1.0);
        if (keep >= 0.999) continue;
        final o = (y * screenW + x) * 4;
        out[o] = (out[o] * keep).round();
        out[o + 1] = (out[o + 1] * keep).round();
        out[o + 2] = (out[o + 2] * keep).round();
      }
    }
    return out;
  }

  static Color _sampleRegionAverageColor(
    Uint8List rgba,
    int rx,
    int ry,
    int rw,
    int rh,
  ) {
    var sumR = 0;
    var sumG = 0;
    var sumB = 0;
    var count = 0;
    final xEnd = math.min(screenW, rx + rw);
    final yEnd = math.min(screenH, ry + rh);
    for (var y = math.max(0, ry); y < yEnd; y += 2) {
      for (var x = math.max(0, rx); x < xEnd; x += 2) {
        final o = (y * screenW + x) * 4;
        sumR += rgba[o];
        sumG += rgba[o + 1];
        sumB += rgba[o + 2];
        count++;
      }
    }
    if (count == 0) return const Color(0xFF101218);
    return Color.fromARGB(255, sumR ~/ count, sumG ~/ count, sumB ~/ count);
  }

  static Future<Uint8List> _renderGlyphRgba({
    required String text,
    required int width,
    required int height,
    required DepthFontStyle style,
    required double fontSize,
    required Color fgColor,
    required Color matteBg,
    required int alphaCutoff,
    StudioDigitTreatment treatment = StudioDigitTreatment.solid,
  }) async {
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder, Rect.fromLTWH(0, 0, width.toDouble(), height.toDouble()));

    if (style == DepthFontStyle.dotMatrix) {
      _paintDotMatrixGlyph(canvas, text, width.toDouble(), height.toDouble(), fgColor);
    } else if (style == DepthFontStyle.pixelArt) {
      _paintPixelArtGlyph(
        canvas,
        text,
        width.toDouble(),
        height.toDouble(),
        fgColor,
        outlineOnly: treatment == StudioDigitTreatment.outline,
      );
    } else {
      final (family, weight) = switch (style) {
        DepthFontStyle.serif => ('serif', FontWeight.w700),
        DepthFontStyle.grotesk => ('PlusJakartaSans', FontWeight.w800),
        DepthFontStyle.mono => ('JetBrainsMono', FontWeight.w700),
        DepthFontStyle.thin => ('PlusJakartaSans', FontWeight.w400),
        DepthFontStyle.dotMatrix => ('PlusJakartaSans', FontWeight.w700),
        DepthFontStyle.pixelArt => ('JetBrainsMono', FontWeight.w700),
      };

      if (treatment == StudioDigitTreatment.outline) {
        final strokeW = (fontSize * 0.055).clamp(1.8, 3.8);
        final tpStroke = TextPainter(
          text: TextSpan(
            text: text,
            style: TextStyle(
              fontSize: fontSize,
              fontWeight: weight,
              fontFamily: family,
              height: 1.0,
              foreground: Paint()
                ..style = PaintingStyle.stroke
                ..strokeWidth = strokeW
                ..strokeJoin = StrokeJoin.round
                ..color = fgColor,
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        tpStroke.paint(canvas, Offset((width - tpStroke.width) / 2.0, (height - tpStroke.height) / 2.0));
      } else {
        if (treatment == StudioDigitTreatment.softGlow) {
          final tpShadow = TextPainter(
            text: TextSpan(
              text: text,
              style: TextStyle(
                color: const Color(0xFF0A0B10),
                fontSize: fontSize,
                fontWeight: weight,
                fontFamily: family,
                height: 1.0,
                shadows: const [
                  Shadow(color: Color(0xE606070B), offset: Offset(0, 2.0), blurRadius: 4.5),
                ],
              ),
            ),
            textDirection: TextDirection.ltr,
          )..layout();
          tpShadow.paint(canvas, Offset((width - tpShadow.width) / 2.0, (height - tpShadow.height) / 2.0 + 1.0));
        }

        final tp = TextPainter(
          text: TextSpan(
            text: text,
            style: TextStyle(
              color: fgColor,
              fontSize: fontSize,
              fontWeight: weight,
              fontFamily: family,
              height: 1.0,
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(canvas, Offset((width - tp.width) / 2.0, (height - tp.height) / 2.0));
      }
    }

    final picture = recorder.endRecording();
    final image = await picture.toImage(width, height);
    final byteData = await image.toByteData(format: ui.ImageByteFormat.rawRgba);
    image.dispose();
    picture.dispose();

    final src = byteData!.buffer.asUint8List();
    final out = Uint8List(width * height * 4);
    final br = (matteBg.r * 255.0).round();
    final bg = (matteBg.g * 255.0).round();
    final bb = (matteBg.b * 255.0).round();

    for (var i = 0; i < width * height; i++) {
      final o = i * 4;
      final alpha = src[o + 3];
      if (alpha < alphaCutoff) continue;
      final t = alpha / 255.0;
      final sr = (src[o] / t).clamp(0.0, 255.0);
      final sg = (src[o + 1] / t).clamp(0.0, 255.0);
      final sb = (src[o + 2] / t).clamp(0.0, 255.0);
      var r = (br + (sr - br) * t).round().clamp(0, 255);
      var g = (bg + (sg - bg) * t).round().clamp(0, 255);
      var b = (bb + (sb - bb) * t).round().clamp(0, 255);
      if ((r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) {
        b = 8;
      }
      out[o] = r;
      out[o + 1] = g;
      out[o + 2] = b;
      out[o + 3] = 255;
    }
    return out;
  }

  static void _paintDotMatrixGlyph(Canvas canvas, String ch, double w, double h, Color color) {
    const patterns = <String, List<String>>{
      '0': ['01110', '10001', '10011', '10101', '11001', '10001', '01110'],
      '1': ['00100', '01100', '00100', '00100', '00100', '00100', '01110'],
      '2': ['01110', '10001', '00001', '00110', '01000', '10000', '11111'],
      '3': ['01110', '10001', '00001', '00110', '00001', '10001', '01110'],
      '4': ['00010', '00110', '01010', '10010', '11111', '00010', '00010'],
      '5': ['11111', '10000', '11110', '00001', '00001', '10001', '01110'],
      '6': ['00110', '01000', '10000', '11110', '10001', '10001', '01110'],
      '7': ['11111', '00001', '00010', '00100', '01000', '01000', '01000'],
      '8': ['01110', '10001', '10001', '01110', '10001', '10001', '01110'],
      '9': ['01110', '10001', '10001', '01111', '00001', '00010', '01100'],
      ':': ['00000', '00100', '00100', '00000', '00100', '00100', '00000'],
      '·': ['00000', '00000', '00000', '00100', '00000', '00000', '00000'],
      '|': ['00100', '00100', '00100', '00100', '00100', '00100', '00100'],
      '-': ['00000', '00000', '00000', '11111', '00000', '00000', '00000'],
      '.': ['00000', '00000', '00000', '00000', '00000', '00100', '00100'],
      '/': ['00001', '00010', '00010', '00100', '01000', '01000', '10000'],
    };
    final grid = patterns[ch] ?? patterns['-']!;
    final paint = Paint()..color = color;
    final cell = math.min((w - 6) / 5.0, (h - 10) / 7.0);
    final startX = (w - cell * 5.0) / 2.0;
    final startY = (h - cell * 7.0) / 2.0;
    final r = cell * 0.40;
    for (var row = 0; row < 7; row++) {
      for (var col = 0; col < 5; col++) {
        if (grid[row][col] == '1') {
          canvas.drawCircle(
            Offset(startX + col * cell + cell / 2, startY + row * cell + cell / 2),
            r,
            paint,
          );
        }
      }
    }
  }

  static void paintPixelArtTextCanvas(
    Canvas canvas,
    String text,
    double w,
    double h,
    Color color, {
    bool outlineOnly = false,
  }) {
    if (text.isEmpty) return;
    final charW = w / text.length;
    for (var i = 0; i < text.length; i++) {
      canvas.save();
      canvas.translate(i * charW, 0);
      _paintPixelArtGlyph(canvas, text[i], charW, h, color, outlineOnly: outlineOnly);
      canvas.restore();
    }
  }

  static void _paintPixelArtGlyph(
    Canvas canvas,
    String ch,
    double w,
    double h,
    Color color, {
    bool outlineOnly = false,
  }) {
    const patterns = <String, List<String>>{
      '0': ['011110', '110011', '110011', '110111', '111011', '110011', '110011', '110011', '011110'],
      '1': ['001100', '011100', '111100', '001100', '001100', '001100', '001100', '001100', '111111'],
      '2': ['011110', '110011', '000011', '000110', '001100', '011000', '110000', '110011', '111111'],
      '3': ['011110', '110011', '000011', '001110', '000011', '000011', '000011', '110011', '011110'],
      '4': ['000110', '001110', '011110', '110110', '110110', '111111', '000110', '000110', '000110'],
      '5': ['111111', '110000', '110000', '111110', '000011', '000011', '000011', '110011', '011110'],
      '6': ['001110', '011000', '110000', '111110', '110011', '110011', '110011', '110011', '011110'],
      '7': ['111111', '110011', '000011', '000110', '001100', '001100', '011000', '011000', '011000'],
      '8': ['011110', '110011', '110011', '011110', '110011', '110011', '110011', '110011', '011110'],
      '9': ['011110', '110011', '110011', '110011', '011111', '000011', '000011', '000110', '011100'],
      ':': ['000000', '000000', '001100', '001100', '000000', '001100', '001100', '000000', '000000'],
      '·': ['000000', '000000', '000000', '000000', '001100', '001100', '000000', '000000', '000000'],
      '|': ['001100', '001100', '001100', '001100', '001100', '001100', '001100', '001100', '001100'],
      '-': ['000000', '000000', '000000', '000000', '111111', '000000', '000000', '000000', '000000'],
      '.': ['000000', '000000', '000000', '000000', '000000', '000000', '000000', '001100', '001100'],
      '/': ['000011', '000011', '000110', '001100', '001100', '011000', '110000', '110000', '000000'],
    };
    final grid = patterns[ch] ?? patterns['-']!;
    final cell = math.max(1.0, math.min((w - 4) / 6.0, (h - 6) / 9.0).floorToDouble());
    final startX = ((w - cell * 6.0) / 2.0).roundToDouble();
    final startY = ((h - cell * 9.0) / 2.0).roundToDouble();

    final shadowPaint = Paint()
      ..color = const Color(0xFF0A0B10)
      ..isAntiAlias = false;
    final fillPaint = Paint()
      ..color = color
      ..style = outlineOnly ? PaintingStyle.stroke : PaintingStyle.fill
      ..strokeWidth = outlineOnly ? 1.2 : 0
      ..isAntiAlias = false;

    for (var row = 0; row < 9; row++) {
      for (var col = 0; col < 6; col++) {
        if (grid[row][col] == '1') {
          final rect = Rect.fromLTWH(startX + col * cell, startY + row * cell, cell, cell);
          if (!outlineOnly && cell >= 3) {
            canvas.drawRect(rect.shift(const Offset(1, 1)), shadowPaint);
          }
          canvas.drawRect(rect, fillPaint);
        }
      }
    }
  }

  static _DepthOverlaySlice? _extractDepthOverlay({
    required Uint8List photoRgba,
    required Uint8List fgMask,
    required int bandYStart,
    required int bandYEnd,
    required int threshold,
  }) {
    var minX = screenW;
    var maxX = -1;
    var minY = screenH;
    var maxY = -1;
    for (var y = bandYStart; y < bandYEnd; y++) {
      for (var x = 10; x < screenW - 10; x++) {
        if (fgMask[y * screenW + x] >= threshold) {
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
        }
      }
    }
    if (maxX < minX || maxY < minY) return null;
    final w = maxX - minX + 1;
    final h = maxY - minY + 1;
    if (w < 4 || h < 4) return null;

    final out = Uint8List(w * h * 4);
    var opaqueCount = 0;
    for (var dy = 0; dy < h; dy++) {
      final sy = minY + dy;
      for (var dx = 0; dx < w; dx++) {
        final sx = minX + dx;
        if (fgMask[sy * screenW + sx] < threshold) continue;
        final so = (sy * screenW + sx) * 4;
        final doff = (dy * w + dx) * 4;
        var r = photoRgba[so];
        var g = photoRgba[so + 1];
        var b = photoRgba[so + 2];
        if ((r >> 3) == 0 && (g >> 2) == 0 && (b >> 3) == 0) b = 8;
        out[doff] = r;
        out[doff + 1] = g;
        out[doff + 2] = b;
        out[doff + 3] = 255;
        opaqueCount++;
      }
    }
    if (opaqueCount < 24) return null;
    return _DepthOverlaySlice(x: minX, y: minY, width: w, height: h, rgba: out);
  }

  static Uint8List _packFramesToRgb565(List<Uint8List> rgbaFrames) {
    final builder = BytesBuilder(copy: false);
    for (final frame in rgbaFrames) {
      builder.add(_rgbaToRgb565Be(frame, preserveColorkeyZero: true));
    }
    return builder.takeBytes();
  }

  static Uint8List _rgbaToRgb565Be(
    Uint8List rgba, {
    required bool preserveColorkeyZero,
  }) {
    final pxCount = rgba.length ~/ 4;
    final out = Uint8List(pxCount * 2);
    for (var i = 0; i < pxCount; i++) {
      final o = i * 4;
      if (preserveColorkeyZero && rgba[o + 3] == 0) {
        out[i * 2] = 0;
        out[i * 2 + 1] = 0;
        continue;
      }
      final r = rgba[o];
      final g = rgba[o + 1];
      final b = rgba[o + 2];
      var val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3);
      if (preserveColorkeyZero && val == 0) val = 0x0001;
      out[i * 2] = (val >> 8) & 0xFF;
      out[i * 2 + 1] = val & 0xFF;
    }
    return out;
  }

  static void _blitColorkeyRgba(
    Uint8List dst,
    int dstW,
    int dstH,
    Uint8List src,
    int srcW,
    int srcH,
    int dstX,
    int dstY,
  ) {
    for (var sy = 0; sy < srcH; sy++) {
      final ty = dstY + sy;
      if (ty < 0 || ty >= dstH) continue;
      for (var sx = 0; sx < srcW; sx++) {
        final tx = dstX + sx;
        if (tx < 0 || tx >= dstW) continue;
        final so = (sy * srcW + sx) * 4;
        if (src[so + 3] == 0) continue;
        final doff = (ty * dstW + tx) * 4;
        dst[doff] = src[so];
        dst[doff + 1] = src[so + 1];
        dst[doff + 2] = src[so + 2];
        dst[doff + 3] = 255;
      }
    }
  }

  static void _drawSmallDot(Uint8List dst, int cx, int cy, int r, Color c) {
    final cr = (c.r * 255.0).round();
    final cg = (c.g * 255.0).round();
    final cb = (c.b * 255.0).round();
    for (var dy = -r; dy <= r; dy++) {
      for (var dx = -r; dx <= r; dx++) {
        if (dx * dx + dy * dy > r * r) continue;
        final x = cx + dx;
        final y = cy + dy;
        if (x < 0 || x >= screenW || y < 0 || y >= screenH) continue;
        final o = (y * screenW + x) * 4;
        dst[o] = cr;
        dst[o + 1] = cg;
        dst[o + 2] = cb;
        dst[o + 3] = 255;
      }
    }
  }
}

class _PackEntry {
  const _PackEntry({
    required this.typeId,
    required this.width,
    required this.height,
    required this.x,
    required this.y,
    required this.animCnt,
    required this.payload,
    this.animTime = 0,
    this.pivotY = 0,
    this.shareKey,
  });

  final int typeId;
  final int width;
  final int height;
  final int x;
  final int y;
  final int animTime;
  final int animCnt;
  final int pivotY;
  final Uint8List payload;
  final String? shareKey;
}

class _DepthOverlaySlice {
  const _DepthOverlaySlice({
    required this.x,
    required this.y,
    required this.width,
    required this.height,
    required this.rgba,
  });

  final int x;
  final int y;
  final int width;
  final int height;
  final Uint8List rgba;
}
