import 'dart:async';
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../domain/watchface/depth_watchface_compiler.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

/// Identifies any independently selectable & customizable watchface layer in Studio v3.
class StudioLayerTarget {
  const StudioLayerTarget.backdrop()
      : kind = 'backdrop',
        complication = null;
  const StudioLayerTarget.photo()
      : kind = 'photo',
        complication = null;
  const StudioLayerTarget.clock()
      : kind = 'clock',
        complication = null;
  const StudioLayerTarget.seconds()
      : kind = 'seconds',
        complication = null;
  const StudioLayerTarget.date()
      : kind = 'date',
        complication = null;
  const StudioLayerTarget.complication(StudioComplication comp)
      : kind = 'comp',
        complication = comp;

  final String kind; // backdrop, photo, clock, seconds, date, comp
  final StudioComplication? complication;

  static String complicationTitle(StudioComplication c, bool isTr) => switch (c) {
        StudioComplication.battery => isTr ? 'Pil Yüzdesi (%)' : 'Battery %',
        StudioComplication.batteryBar => isTr ? 'Pil Seviye Çubuğu (T8)' : 'Battery Bar (T8)',
        StudioComplication.steps => isTr ? 'Adım Sayısı' : 'Steps',
        StudioComplication.stepGoalGauge => isTr ? 'Adım Hedef Halkası (T32)' : 'Step Goal Gauge',
        StudioComplication.heartRate => isTr ? 'Nabız (BPM)' : 'Heart Rate (BPM)',
        StudioComplication.calories => isTr ? 'Kalori (KCAL)' : 'Calories (KCAL)',
        StudioComplication.distance => isTr ? 'Mesafe (KM/MI)' : 'Distance (KM/MI)',
        StudioComplication.weather => isTr ? 'Hava & Sıcaklık (°C)' : 'Weather & Temp',
        StudioComplication.bluetooth => isTr ? 'Bluetooth Durumu (T9)' : 'Bluetooth Link',
        StudioComplication.amPm => isTr ? '12s AM / PM (T16)' : 'AM / PM Badge',
      };

  static IconData complicationIcon(StudioComplication c) => switch (c) {
        StudioComplication.battery => Icons.battery_charging_full_rounded,
        StudioComplication.batteryBar => Icons.linear_scale_rounded,
        StudioComplication.steps => Icons.directions_walk_rounded,
        StudioComplication.stepGoalGauge => Icons.donut_large_rounded,
        StudioComplication.heartRate => Icons.favorite_rounded,
        StudioComplication.calories => Icons.local_fire_department_rounded,
        StudioComplication.distance => Icons.place_rounded,
        StudioComplication.weather => Icons.wb_sunny_rounded,
        StudioComplication.bluetooth => Icons.bluetooth_connected_rounded,
        StudioComplication.amPm => Icons.schedule_rounded,
      };

  String label(bool isTr) => switch (kind) {
        'backdrop' => isTr ? 'Zemin & Çerçeve' : 'Backdrop & Bezel',
        'photo' => isTr ? 'Medya Konumu' : 'Media Pan/Zoom',
        'clock' => isTr ? 'Saat (Ana Kadran)' : 'Clock (Main)',
        'seconds' => isTr ? 'Canlı Saniye (SS)' : 'Live Seconds (SS)',
        'date' => isTr ? 'Tarih & Takvim' : 'Date & Calendar',
        'comp' => complicationTitle(complication!, isTr),
        _ => kind,
      };

  IconData get icon => switch (kind) {
        'backdrop' => Icons.wallpaper_rounded,
        'photo' => Icons.photo_size_select_large_rounded,
        'clock' => Icons.access_time_filled_rounded,
        'seconds' => Icons.timer_rounded,
        'date' => Icons.calendar_today_rounded,
        'comp' => switch (complication!) {
            StudioComplication.battery => Icons.battery_charging_full_rounded,
            StudioComplication.batteryBar => Icons.linear_scale_rounded,
            StudioComplication.steps => Icons.directions_walk_rounded,
            StudioComplication.stepGoalGauge => Icons.donut_large_rounded,
            StudioComplication.heartRate => Icons.favorite_rounded,
            StudioComplication.calories => Icons.local_fire_department_rounded,
            StudioComplication.distance => Icons.place_rounded,
            StudioComplication.weather => Icons.wb_sunny_rounded,
            StudioComplication.bluetooth => Icons.bluetooth_connected_rounded,
            StudioComplication.amPm => Icons.schedule_rounded,
          },
        _ => Icons.layers_rounded,
      };

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is StudioLayerTarget && other.kind == kind && other.complication == complication;

  @override
  int get hashCode => Object.hash(kind, complication);
}

/// Option descriptor for `SolisDropdownField<T>`.
class SolisDropdownItem<T> {
  const SolisDropdownItem({
    required this.value,
    required this.label,
    this.subtitle,
    this.icon,
    this.leading,
  });

  final T value;
  final String label;
  final String? subtitle;
  final IconData? icon;
  final Widget? leading;
}

/// Machined Obsidian Dropdown Box (`[ İkon  Seçili Değer        ▾ ]`) that opens a crisp
/// scrollable `SolisGlassSheetFrame` option list — replacing cluttered chip walls!
class SolisDropdownField<T> extends StatelessWidget {
  const SolisDropdownField({
    super.key,
    this.label,
    required this.sheetTitle,
    required this.value,
    required this.items,
    required this.onChanged,
    this.compact = false,
  });

  final String? label;
  final String sheetTitle;
  final T value;
  final List<SolisDropdownItem<T>> items;
  final ValueChanged<T> onChanged;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final current = items.where((e) => e.value == value).firstOrNull ?? items.first;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (label != null) ...[
          Text(
            label!,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              color: SolisColors.inkSecondary,
              fontSize: 11.5,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 5),
        ],
        GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTap: () => _openPickerSheet(context),
          child: Container(
            height: compact ? 40 : 44,
            padding: const EdgeInsets.symmetric(horizontal: 11),
            decoration: BoxDecoration(
              color: SolisColors.surfaceElevated,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: SolisColors.borderStrong, width: 1.0),
            ),
            child: Row(
              children: [
                if (current.leading != null) ...[
                  current.leading!,
                  const SizedBox(width: 8),
                ] else if (current.icon != null) ...[
                  Icon(current.icon, size: 16, color: SolisColors.vermilionBright),
                  const SizedBox(width: 8),
                ],
                Expanded(
                  child: Text(
                    current.label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      color: Colors.white,
                      fontSize: compact ? 12.2 : 12.8,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -0.15,
                    ),
                  ),
                ),
                const SizedBox(width: 4),
                const Icon(
                  Icons.keyboard_arrow_down_rounded,
                  size: 19,
                  color: SolisColors.inkSecondary,
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  Future<void> _openPickerSheet(BuildContext context) async {
    HapticFeedback.selectionClick();
    final picked = await showModalBottomSheet<T>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        final maxH = MediaQuery.of(ctx).size.height * 0.64;
        return SolisGlassSheetFrame(
          padding: EdgeInsets.fromLTRB(
            18,
            12,
            18,
            MediaQuery.of(ctx).padding.bottom + 18,
          ),
          child: ConstrainedBox(
            constraints: BoxConstraints(maxHeight: maxH),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 38,
                    height: 4.5,
                    decoration: BoxDecoration(
                      color: SolisColors.surfaceHighest,
                      borderRadius: BorderRadius.circular(999),
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                Text(sheetTitle, style: Theme.of(ctx).textTheme.titleMedium),
                const SizedBox(height: 10),
                Flexible(
                  child: ListView.separated(
                    shrinkWrap: true,
                    itemCount: items.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 6),
                    itemBuilder: (ctx, idx) {
                      final item = items[idx];
                      final selected = item.value == value;
                      return GestureDetector(
                        behavior: HitTestBehavior.opaque,
                        onTap: () {
                          HapticFeedback.selectionClick();
                          Navigator.pop(ctx, item.value);
                        },
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                          decoration: BoxDecoration(
                            color: selected
                                ? SolisColors.selectionSurface
                                : SolisColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(13),
                            border: Border.all(
                              color: selected ? SolisColors.vermilion : SolisColors.borderStrong,
                              width: selected ? 1.3 : 1.0,
                            ),
                          ),
                          child: Row(
                            children: [
                              if (item.leading != null) ...[
                                item.leading!,
                                const SizedBox(width: 10),
                              ] else if (item.icon != null) ...[
                                Icon(
                                  item.icon,
                                  size: 18,
                                  color: selected
                                      ? SolisColors.vermilionBright
                                      : SolisColors.inkSecondary,
                                ),
                                const SizedBox(width: 10),
                              ],
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      item.label,
                                      style: TextStyle(
                                        color: selected ? Colors.white : SolisColors.inkPrimary,
                                        fontSize: 13.2,
                                        fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
                                      ),
                                    ),
                                    if (item.subtitle != null) ...[
                                      const SizedBox(height: 1.5),
                                      Text(
                                        item.subtitle!,
                                        style: const TextStyle(
                                          color: SolisColors.inkSecondary,
                                          fontSize: 11.2,
                                        ),
                                      ),
                                    ],
                                  ],
                                ),
                              ),
                              if (selected)
                                const Icon(
                                  Icons.check_circle_rounded,
                                  size: 18,
                                  color: SolisColors.vermilionBright,
                                ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
    if (picked != null && picked != value) {
      onChanged(picked);
    }
  }
}

/// Miniature vector preview of any `StudioAnalogStyle` hand (`Sword`, `Baton`, `Skeleton`, `Breguet`, `Pilot`, `Diver`, `Minimal`).
class HorologicalHandMiniIcon extends StatelessWidget {
  const HorologicalHandMiniIcon({
    super.key,
    required this.style,
    required this.color,
    required this.accentColor,
    this.size = 28,
  });

  final StudioAnalogStyle style;
  final Color color;
  final Color accentColor;
  final double size;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _HorologicalHandMiniPainter(
          style: style,
          color: color,
          accentColor: accentColor,
        ),
      ),
    );
  }
}

class _HorologicalHandMiniPainter extends CustomPainter {
  const _HorologicalHandMiniPainter({
    required this.style,
    required this.color,
    required this.accentColor,
  });

  final StudioAnalogStyle style;
  final Color color;
  final Color accentColor;

  @override
  void paint(Canvas canvas, Size size) {
    final cx = size.width * 0.42;
    final cy = size.height * 0.68;
    canvas.save();
    canvas.translate(cx, cy);
    canvas.rotate(34 * math.pi / 180.0);
    const hw = 14.0;
    const hh = 32.0;
    const pivot = 25.0;
    final scale = (size.height / 34.0).clamp(0.65, 1.35);
    canvas.scale(scale, scale);
    canvas.translate(-hw / 2.0, -pivot);
    DepthWatchfaceCompiler.paintHorologicalHandCanvas(
      canvas,
      width: hw,
      height: hh,
      pivotY: pivot,
      style: style,
      color: color,
      accentColor: accentColor,
      isSecond: false,
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _HorologicalHandMiniPainter old) =>
      old.style != style || old.color != color || old.accentColor != accentColor;
}

/// Miniature vector preview of any Telemetry Complication Icon Variant!
class TelemetryMiniIcon extends StatelessWidget {
  const TelemetryMiniIcon({
    super.key,
    required this.complication,
    required this.variant,
    required this.color,
    this.size = 20,
  });

  final StudioComplication complication;
  final ComplicationIconVariant variant;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(
        painter: _TelemetryMiniIconPainter(
          complication: complication,
          variant: variant,
          color: color,
        ),
      ),
    );
  }
}

class _TelemetryMiniIconPainter extends CustomPainter {
  const _TelemetryMiniIconPainter({
    required this.complication,
    required this.variant,
    required this.color,
  });

  final StudioComplication complication;
  final ComplicationIconVariant variant;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    if (complication == StudioComplication.batteryBar) {
      DepthWatchfaceCompiler.paintBatteryBarFrameCanvas(
        canvas,
        size,
        3,
        variant,
        color,
        Colors.white.withValues(alpha: 0.25),
      );
      return;
    }
    if (complication == StudioComplication.stepGoalGauge) {
      DepthWatchfaceCompiler.paintStepGoalFrameCanvas(
        canvas,
        size,
        7,
        variant,
        color,
        Colors.white.withValues(alpha: 0.22),
      );
      return;
    }
    if (complication == StudioComplication.weather) {
      DepthWatchfaceCompiler.paintWeatherConditionCanvas(
        canvas,
        size,
        1,
        color,
        Colors.white,
      );
      return;
    }
    DepthWatchfaceCompiler.paintTelemetryIconCanvas(
      canvas,
      Rect.fromLTWH(0, 0, size.width, size.height),
      complication,
      variant,
      color,
    );
  }

  @override
  bool shouldRepaint(covariant _TelemetryMiniIconPainter old) =>
      old.complication != complication || old.variant != variant || old.color != color;
}

/// Shared 1:1 WYSIWYG `240x280` watchface canvas used identically by BOTH
/// `DepthStudioView` and `StudioCanvasEditorView`.
class LiveStudioWatchCanvas extends StatelessWidget {
  const LiveStudioWatchCanvas({
    super.key,
    required this.bgImage,
    required this.fgImage,
    required this.fgTintImage,
    required this.config,
    required this.isSegmenting,
    required this.isTr,
    this.animTick = 0,
    this.selectedLayer,
    this.showGrid = false,
    this.snapXActive = false,
    this.snapYActive = false,
  });

  final ui.Image? bgImage;
  final ui.Image? fgImage;
  final ui.Image? fgTintImage;
  final DepthStudioConfig config;
  final bool isSegmenting;
  final bool isTr;
  final int animTick;
  final StudioLayerTarget? selectedLayer;
  final bool showGrid;
  final bool snapXActive;
  final bool snapYActive;

  static Rect? resolveLayerRectWatchPx(DepthStudioConfig config, StudioLayerTarget? target) {
    if (target == null || target.kind == 'backdrop') return null;
    if (target.kind == 'photo') {
      return const Rect.fromLTWH(
        4,
        4,
        DepthWatchfaceCompiler.screenW - 8,
        DepthWatchfaceCompiler.screenH - 8,
      );
    }
    if (target.kind == 'clock') {
      final b = DepthWatchfaceCompiler.resolveClockBox(config);
      return Rect.fromLTWH(
        b.bandX.toDouble(),
        b.bandY.toDouble(),
        b.bandW.toDouble(),
        b.bandH.toDouble(),
      );
    }
    if (target.kind == 'seconds' &&
        config.showLiveSeconds &&
        config.layout != StudioClockLayout.analog) {
      final b = DepthWatchfaceCompiler.resolveSecondsBox(config);
      return Rect.fromLTWH(
        b.x.toDouble(),
        b.y.toDouble(),
        b.totalW.toDouble(),
        b.totalH.toDouble(),
      );
    }
    if (target.kind == 'date' && config.showDate) {
      final b = DepthWatchfaceCompiler.resolveDateBox(config);
      return Rect.fromLTWH(
        b.x.toDouble(),
        b.y.toDouble(),
        b.totalW.toDouble(),
        b.height.toDouble(),
      );
    }
    if (target.kind == 'comp' && target.complication != null) {
      final comps = config.effectiveComplications;
      final idx = comps.indexOf(target.complication!);
      if (idx < 0) return null;
      final b = DepthWatchfaceCompiler.resolveComplicationBox(
        config,
        comps[idx],
        idx,
        comps.length,
      );
      return Rect.fromLTWH(
        b.leftX.toDouble(),
        b.topY.toDouble(),
        b.boxW.toDouble(),
        b.boxH.toDouble(),
      );
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    if (isSegmenting) {
      return Container(
        color: Colors.black,
        alignment: Alignment.center,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const SolisLoadingIndicator(radius: 11, color: SolisColors.vermilion),
            const SizedBox(height: 10),
            Text(
              isTr ? 'İşleniyor...' : 'Processing...',
              textAlign: TextAlign.center,
              style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11),
            ),
          ],
        ),
      );
    }

    final isLight = config.backgroundPreset == StudioBackgroundPreset.washiPaper;
    final inkPrimary = isLight ? const Color(0xFF181C24) : const Color(0xFFF2F4F8);
    final activeComps = config.effectiveComplications;
    final clockBox = DepthWatchfaceCompiler.resolveClockBox(config);
    final secBox = config.showLiveSeconds && config.layout != StudioClockLayout.analog
        ? DepthWatchfaceCompiler.resolveSecondsBox(config)
        : null;
    final dateBox = config.showDate ? DepthWatchfaceCompiler.resolveDateBox(config) : null;
    final liveSecVal = ((38 + (animTick ~/ 2)) % 60).toString().padLeft(2, '0');

    return LayoutBuilder(
      builder: (context, constraints) {
        final s = constraints.maxWidth / DepthWatchfaceCompiler.screenW;
        final isPhoto = config.backgroundPreset == StudioBackgroundPreset.photo;
        final photoMatrix = Matrix4.translationValues(
          config.photoOffsetX * s,
          config.photoOffsetY * s,
          0,
        )..scaleByDouble(config.photoZoom, config.photoZoom, 1.0, 1.0);

        Widget wrapPhotoTransform(Widget child) {
          if (!isPhoto) return child;
          return Transform(
            alignment: Alignment.center,
            transform: photoMatrix,
            child: child,
          );
        }

        final filterQuality = config.imageFilter == StudioImageFilter.pixelArt16Bit
            ? FilterQuality.none
            : FilterQuality.medium;

        return Stack(
          fit: StackFit.expand,
          clipBehavior: Clip.hardEdge,
          children: [
            Container(color: Colors.black),

            if (bgImage != null)
              wrapPhotoTransform(
                RawImage(image: bgImage, fit: BoxFit.cover, filterQuality: filterQuality),
              ),

            if (isPhoto && config.bgDimming > 0)
              Container(color: Colors.black.withValues(alpha: config.bgDimming.clamp(0.0, 0.72))),

            if (config.bgVignette > 0.01)
              DecoratedBox(
                decoration: BoxDecoration(
                  gradient: RadialGradient(
                    radius: 0.86,
                    colors: [
                      Colors.transparent,
                      Colors.black.withValues(alpha: (config.bgVignette * 0.72).clamp(0.0, 0.75)),
                    ],
                  ),
                ),
              ),

            if (!isLight)
              DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    stops: const [0.0, 0.22, 0.74, 1.0],
                    colors: [
                      config.showDate ? const Color(0x70000000) : Colors.transparent,
                      Colors.transparent,
                      Colors.transparent,
                      activeComps.isNotEmpty ? const Color(0x9A000000) : Colors.transparent,
                    ],
                  ),
                ),
              ),

            // Shared Ambient 2Hz + Date/Seconds/Complication Containers + R=38px Bezel Layer
            IgnorePointer(
              child: CustomPaint(
                painter: _StudioDecorLayerPainter(
                  config: config,
                  animTick: animTick,
                  isLightCanvas: isLight,
                ),
              ),
            ),

            // Independent Multi-Format Date Layer
            if (dateBox != null) _buildDateWidget(dateBox, s, inkPrimary),

            // Clock Layer (7 Horological Analog Profiles OR Digital)
            if (clockBox.isAnalog)
              CustomPaint(
                painter: _AnalogPreviewPainter(
                  handColor: config.clockColor,
                  minuteHandColor: config.minuteColor ??
                      (config.digitTreatment == StudioDigitTreatment.splitTone
                          ? config.effectiveMinuteColor
                          : config.clockColor),
                  secondHandColor: config.effectiveSecondHandColor,
                  accentColor: config.accentColor,
                  style: config.analogStyle,
                  numerals: config.dialNumerals,
                  showTicks: config.showAnalogTicks,
                  cxRatio: clockBox.analogCx / DepthWatchfaceCompiler.screenW,
                  cyRatio: clockBox.analogCy / DepthWatchfaceCompiler.screenH,
                  radiusScale: clockBox.scale,
                ),
              )
            else
              ..._buildDigitalClockWidgets(clockBox, s),

            // Independent Live Seconds Layer (`Type 6`)
            if (secBox != null)
              Positioned(
                left: secBox.x * s,
                top: secBox.y * s,
                width: secBox.totalW * s,
                height: secBox.totalH * s,
                child: FittedBox(
                  fit: BoxFit.contain,
                  child: _buildSecondsGlyph(liveSecVal, secBox),
                ),
              ),

            // All 10 Independent Telemetry & Hardware Gauge Widgets!
            for (var i = 0; i < activeComps.length; i++)
              _buildComplicationWidget(
                DepthWatchfaceCompiler.resolveComplicationBox(
                  config,
                  activeComps[i],
                  i,
                  activeComps.length,
                ),
                s,
                inkPrimary,
              ),

            if (!clockBox.isAnalog && config.enableDepthLayer && fgImage != null)
              IgnorePointer(
                child: wrapPhotoTransform(
                  RawImage(image: fgImage, fit: BoxFit.cover, filterQuality: filterQuality),
                ),
              ),

            if (!clockBox.isAnalog && fgTintImage != null)
              IgnorePointer(child: wrapPhotoTransform(RawImage(image: fgTintImage, fit: BoxFit.cover))),

            if (showGrid || snapXActive || snapYActive || selectedLayer != null)
              IgnorePointer(
                child: CustomPaint(
                  painter: _CanvasEditorOverlayPainter(
                    showGrid: showGrid,
                    snapXActive: snapXActive,
                    snapYActive: snapYActive,
                    selectedRectWatchPx: resolveLayerRectWatchPx(config, selectedLayer),
                  ),
                ),
              ),
          ],
        );
      },
    );
  }

  Widget _buildDateWidget(ResolvedDateBox dateBox, double s, Color defaultInk) {
    final fg = config.dateColor ?? defaultInk;
    final family = switch (config.dateFontStyle) {
      DepthFontStyle.serif => 'serif',
      DepthFontStyle.mono || DepthFontStyle.pixelArt => SolisTheme.monoFamily,
      _ => SolisTheme.fontFamily,
    };
    final textStyle = TextStyle(
      color: fg,
      fontFamily: family,
      fontSize: 11.5 * dateBox.scale * s,
      fontWeight: FontWeight.w700,
      height: 1.0,
    );

    final children = switch (dateBox.format) {
      StudioDateFormat.weekdayDayMonth => <Widget>[
          Text('SUN', style: textStyle),
          _dot(config.accentColor, s * dateBox.scale),
          Text('22', style: textStyle),
          _dot(config.accentColor, s * dateBox.scale),
          Text('NOV', style: textStyle),
        ],
      StudioDateFormat.dayMonth => <Widget>[
          Text('22', style: textStyle),
          _dot(config.accentColor, s * dateBox.scale),
          Text('NOV', style: textStyle),
        ],
      StudioDateFormat.weekdayDay => <Widget>[
          Text('SUN', style: textStyle),
          _dot(config.accentColor, s * dateBox.scale),
          Text('22', style: textStyle),
        ],
      StudioDateFormat.numericSlash => <Widget>[
          Text('11', style: textStyle),
          Text(' / ', style: textStyle.copyWith(color: config.accentColor)),
          Text('22', style: textStyle),
        ],
      StudioDateFormat.dayOnlyWindow => <Widget>[
          Text('22', style: textStyle),
        ],
    };

    return Positioned(
      left: dateBox.x * s,
      top: dateBox.y * s,
      width: dateBox.totalW * s,
      height: dateBox.height * s,
      child: FittedBox(
        fit: BoxFit.scaleDown,
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (var i = 0; i < children.length; i++) ...[
              if (i > 0) SizedBox(width: 4 * s * dateBox.scale),
              children[i],
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildSecondsGlyph(String text, ResolvedSecondsBox secBox) {
    final font = config.effectiveSecondsFont;
    final color = config.effectiveSecondsColor;
    if (font == DepthFontStyle.dotMatrix) {
      return DotMatrixDisplay(
        text: text,
        dotSize: 1.9 * secBox.scale,
        color: color,
      );
    }
    if (font == DepthFontStyle.pixelArt) {
      return SizedBox(
        width: secBox.totalW.toDouble(),
        height: secBox.totalH.toDouble(),
        child: CustomPaint(
          painter: _PixelArtTextPainter(text: text, color: color, outlineOnly: false),
        ),
      );
    }
    final family = switch (font) {
      DepthFontStyle.serif => 'serif',
      DepthFontStyle.grotesk || DepthFontStyle.thin => SolisTheme.fontFamily,
      _ => SolisTheme.monoFamily,
    };
    return Text(
      text,
      style: TextStyle(
        color: color,
        fontSize: secBox.digitH * 0.86,
        fontWeight: font == DepthFontStyle.thin ? FontWeight.w400 : FontWeight.w700,
        fontFamily: family,
        height: 1.0,
      ),
    );
  }

  List<Widget> _buildDigitalClockWidgets(ResolvedClockBox box, double s) {
    final (family, weight) = switch (config.fontStyle) {
      DepthFontStyle.serif => ('serif', FontWeight.w700),
      DepthFontStyle.grotesk => (SolisTheme.fontFamily, FontWeight.w800),
      DepthFontStyle.mono => (SolisTheme.monoFamily, FontWeight.w700),
      DepthFontStyle.thin => (SolisTheme.fontFamily, FontWeight.w400),
      DepthFontStyle.dotMatrix => (SolisTheme.fontFamily, FontWeight.w700),
      DepthFontStyle.pixelArt => (SolisTheme.monoFamily, FontWeight.w700),
    };

    final minColor = config.digitTreatment == StudioDigitTreatment.splitTone
        ? config.effectiveMinuteColor
        : config.clockColor;

    Widget pairBox(String digits, int x, int y, Color digitColor) {
      final isOutline = config.digitTreatment == StudioDigitTreatment.outline;
      final isGlow = config.digitTreatment == StudioDigitTreatment.softGlow;

      Widget inner;
      if (config.fontStyle == DepthFontStyle.dotMatrix) {
        inner = DotMatrixDisplay(text: digits, dotSize: box.digitH / 11.5, color: digitColor);
      } else if (config.fontStyle == DepthFontStyle.pixelArt) {
        inner = SizedBox(
          width: (box.digitW * 2).toDouble(),
          height: box.digitH.toDouble(),
          child: CustomPaint(
            painter: _PixelArtTextPainter(text: digits, color: digitColor, outlineOnly: isOutline),
          ),
        );
      } else if (isOutline) {
        inner = Text(
          digits,
          style: TextStyle(
            fontSize: box.fontSize,
            fontWeight: weight,
            fontFamily: family,
            height: 0.94,
            letterSpacing: 1.0,
            foreground: Paint()
              ..style = PaintingStyle.stroke
              ..strokeWidth = (box.fontSize * 0.055).clamp(1.8, 3.8)
              ..strokeJoin = StrokeJoin.round
              ..color = digitColor,
          ),
        );
      } else {
        inner = Text(
          digits,
          style: TextStyle(
            color: digitColor,
            fontSize: box.fontSize,
            fontWeight: weight,
            fontFamily: family,
            height: 0.94,
            letterSpacing: 1.0,
            shadows: isGlow
                ? const [Shadow(color: Color(0xE606070B), offset: Offset(0, 2.5), blurRadius: 6)]
                : null,
          ),
        );
      }

      return Positioned(
        left: x * s,
        top: y * s,
        width: (box.digitW * 2) * s,
        height: box.digitH * s,
        child: FittedBox(fit: BoxFit.contain, child: inner),
      );
    }

    final colonChar = switch (config.colonStyle) {
      StudioColonStyle.colon => ':',
      StudioColonStyle.centerDot => '·',
      StudioColonStyle.verticalBar => '|',
      StudioColonStyle.hidden => '',
    };

    return [
      pairBox('10', box.hourX, box.hourY, config.clockColor),
      if (config.layout == StudioClockLayout.sideBySide &&
          config.colonStyle != StudioColonStyle.hidden &&
          box.colonW > 0)
        Positioned(
          left: box.colonX * s,
          top: box.hourY * s,
          width: box.colonW * s,
          height: box.digitH * s,
          child: FittedBox(
            fit: BoxFit.contain,
            child: config.fontStyle == DepthFontStyle.pixelArt
                ? SizedBox(
                    width: box.colonW.toDouble(),
                    height: box.digitH.toDouble(),
                    child: CustomPaint(
                      painter: _PixelArtTextPainter(
                        text: colonChar,
                        color: config.accentColor,
                        outlineOnly: config.digitTreatment == StudioDigitTreatment.outline,
                      ),
                    ),
                  )
                : config.fontStyle == DepthFontStyle.dotMatrix
                    ? DotMatrixDisplay(
                        text: colonChar,
                        dotSize: box.digitH / 11.5,
                        color: config.accentColor,
                      )
                    : Text(
                        colonChar,
                        style: TextStyle(
                          color: config.accentColor,
                          fontFamily: family,
                          fontSize: box.fontSize * 0.84,
                          fontWeight: FontWeight.w800,
                          height: 0.94,
                        ),
                      ),
          ),
        ),
      pairBox('24', box.minX, box.minY, minColor),
    ];
  }

  Widget _buildComplicationWidget(
    ResolvedComplicationBox box,
    double s,
    Color defaultInk,
  ) {
    final comp = box.complication;
    final spec = config.specFor(comp);
    final valFg = spec.valueColor ?? defaultInk;
    final accFg = spec.accentColor ?? config.accentColor;

    // Dedicated visual gauge/status widgets
    if (comp == StudioComplication.batteryBar ||
        comp == StudioComplication.stepGoalGauge ||
        comp == StudioComplication.bluetooth) {
      return Positioned(
        left: box.leftX * s,
        top: box.topY * s,
        width: box.boxW * s,
        height: box.boxH * s,
        child: CustomPaint(
          painter: _TelemetryMiniIconPainter(
            complication: comp,
            variant: spec.iconVariant,
            color: accFg,
          ),
        ),
      );
    }

    if (comp == StudioComplication.amPm) {
      return Positioned(
        left: box.leftX * s,
        top: box.topY * s,
        width: box.boxW * s,
        height: box.boxH * s,
        child: FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            'AM',
            style: SolisTheme.mono(
              size: 11.5 * box.scale,
              weight: FontWeight.w700,
              color: accFg,
            ),
          ),
        ),
      );
    }

    final (lbl, val) = switch (comp) {
      StudioComplication.battery => ('BAT', '84%'),
      StudioComplication.steps => ('STP', '8420'),
      StudioComplication.heartRate => ('BPM', '72'),
      StudioComplication.calories => ('KCAL', '412'),
      StudioComplication.distance => ('DIST', '6.4 KM'),
      StudioComplication.weather => ('TMP', '22°C'),
      _ => ('', ''),
    };

    final compFont = spec.fontStyle ??
        (config.fontStyle == DepthFontStyle.pixelArt ? DepthFontStyle.pixelArt : DepthFontStyle.mono);
    final valFamily = switch (compFont) {
      DepthFontStyle.serif => 'serif',
      DepthFontStyle.grotesk || DepthFontStyle.thin => SolisTheme.fontFamily,
      _ => SolisTheme.monoFamily,
    };

    final valueWidget = Text(
      val,
      style: TextStyle(
        color: valFg,
        fontFamily: valFamily,
        fontSize: 12.6 * box.scale,
        fontWeight: FontWeight.w700,
        height: 1.0,
        fontFeatures: const [FontFeature.tabularFigures()],
      ),
    );

    final iconWidget = TelemetryMiniIcon(
      complication: comp,
      variant: spec.iconVariant,
      color: accFg,
      size: 12.5 * box.scale,
    );

    Widget content;
    switch (spec.layoutMode) {
      case ComplicationLayoutMode.iconLeft:
        content = Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            iconWidget,
            SizedBox(width: 4.0 * box.scale),
            valueWidget,
          ],
        );
        break;
      case ComplicationLayoutMode.labelTop:
        content = Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              lbl,
              style: TextStyle(
                color: accFg,
                fontFamily: SolisTheme.fontFamily,
                fontSize: 8.8 * box.scale,
                fontWeight: FontWeight.w700,
                letterSpacing: 0.5,
                height: 1.0,
              ),
            ),
            SizedBox(height: 2.5 * box.scale),
            valueWidget,
          ],
        );
        break;
      case ComplicationLayoutMode.valueOnly:
        content = valueWidget;
        break;
      case ComplicationLayoutMode.iconTop:
        content = Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            iconWidget,
            SizedBox(height: 2.5 * box.scale),
            valueWidget,
          ],
        );
        break;
    }

    return Positioned(
      left: box.leftX * s,
      top: box.topY * s,
      width: box.boxW * s,
      height: box.boxH * s,
      child: FittedBox(fit: BoxFit.scaleDown, child: content),
    );
  }

  Widget _dot(Color c, double scale) => Container(
        width: (3.4 * scale).clamp(2.0, 6.0),
        height: (3.4 * scale).clamp(2.0, 6.0),
        decoration: BoxDecoration(shape: BoxShape.circle, color: c),
      );
}

/// Full-Screen Interactive Precision Workbench synced with per-layer Dropdown selection!
class StudioCanvasEditorView extends StatefulWidget {
  const StudioCanvasEditorView({
    super.key,
    required this.initialConfig,
    required this.bgImage,
    required this.fgImage,
    required this.fgTintImage,
    required this.hasDepthSubject,
    required this.isTr,
    this.gifFrames,
    this.initialLayer,
  });

  final DepthStudioConfig initialConfig;
  final ui.Image? bgImage;
  final List<ui.Image>? gifFrames;
  final ui.Image? fgImage;
  final ui.Image? fgTintImage;
  final bool hasDepthSubject;
  final bool isTr;
  final StudioLayerTarget? initialLayer;

  @override
  State<StudioCanvasEditorView> createState() => _StudioCanvasEditorViewState();
}

class _StudioCanvasEditorViewState extends State<StudioCanvasEditorView> {
  late DepthStudioConfig _config;
  final List<DepthStudioConfig> _undoStack = [];
  final List<DepthStudioConfig> _redoStack = [];

  late StudioLayerTarget _selected;
  bool _showGrid = true;
  bool _showMaskTint = false;
  bool _snapX = false;
  bool _snapY = false;

  Timer? _previewTimer;
  int _animTick = 0;

  double _gestureStartScale = 1.0;
  double _accumDx = 0.0;
  double _accumDy = 0.0;
  DepthStudioConfig? _gestureBeforeConfig;

  @override
  void initState() {
    super.initState();
    _config = widget.initialConfig;
    _selected = widget.initialLayer != null && widget.initialLayer!.kind != 'backdrop'
        ? widget.initialLayer!
        : const StudioLayerTarget.clock();
    _startPreviewTimerIfNeeded();
  }

  @override
  void dispose() {
    _previewTimer?.cancel();
    super.dispose();
  }

  void _pushHistory(DepthStudioConfig prev) {
    if (_undoStack.isNotEmpty && identical(_undoStack.last, prev)) return;
    _undoStack.add(prev);
    if (_undoStack.length > 28) _undoStack.removeAt(0);
    _redoStack.clear();
  }

  void _applyConfigChange(DepthStudioConfig next, {bool recordHistory = true}) {
    if (recordHistory) _pushHistory(_config);
    setState(() => _config = next);
  }

  void _undo() {
    if (_undoStack.isEmpty) return;
    HapticFeedback.lightImpact();
    final prev = _undoStack.removeLast();
    _redoStack.add(_config);
    setState(() => _config = prev);
  }

  void _redo() {
    if (_redoStack.isEmpty) return;
    HapticFeedback.lightImpact();
    final next = _redoStack.removeLast();
    _undoStack.add(_config);
    setState(() => _config = next);
  }

  void _startPreviewTimerIfNeeded() {
    final hasAnim = (widget.gifFrames != null && widget.gifFrames!.length > 1) ||
        _config.ambientEffect != StudioAmbientEffect.none ||
        _config.showLiveSeconds;
    if (!hasAnim) return;
    _previewTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
      if (mounted) setState(() => _animTick++);
    });
  }

  List<StudioLayerTarget> get _availableLayers {
    final list = <StudioLayerTarget>[];
    final hasMedia = _config.backgroundPreset == StudioBackgroundPreset.photo &&
        (widget.bgImage != null || (widget.gifFrames != null && widget.gifFrames!.isNotEmpty));
    if (hasMedia) list.add(const StudioLayerTarget.photo());
    list.add(const StudioLayerTarget.clock());
    if (_config.showLiveSeconds && _config.layout != StudioClockLayout.analog) {
      list.add(const StudioLayerTarget.seconds());
    }
    if (_config.showDate) list.add(const StudioLayerTarget.date());
    for (final comp in _config.effectiveComplications) {
      list.add(StudioLayerTarget.complication(comp));
    }
    return list;
  }

  (int centerX, int topY, double scale, double minScale, double maxScale) _currentMetrics(
    StudioLayerTarget target,
  ) {
    if (target.kind == 'photo') {
      return (_config.photoOffsetX.round(), _config.photoOffsetY.round(), _config.photoZoom, 0.75, 2.80);
    }
    if (target.kind == 'clock') {
      final b = DepthWatchfaceCompiler.resolveClockBox(_config);
      return (b.isAnalog ? b.analogCx : b.centerX, b.isAnalog ? b.analogCy : b.bandY, b.scale, 0.55, 1.45);
    }
    if (target.kind == 'seconds') {
      final b = DepthWatchfaceCompiler.resolveSecondsBox(_config);
      return (b.centerX, b.y, b.scale, 0.60, 1.75);
    }
    if (target.kind == 'date') {
      final b = DepthWatchfaceCompiler.resolveDateBox(_config);
      return (b.centerX, b.y, b.scale, 0.65, 1.50);
    }
    final comps = _config.effectiveComplications;
    final comp = target.complication!;
    final idx = comps.indexOf(comp).clamp(0, comps.length - 1);
    final b = DepthWatchfaceCompiler.resolveComplicationBox(_config, comp, idx, comps.length);
    return (b.centerX, b.topY, b.scale, 0.65, 1.55);
  }

  void _updateTarget(
    StudioLayerTarget target, {
    int? centerX,
    int? topY,
    double? scale,
    bool recordHistory = false,
  }) {
    final (curX, curY, curScale, minS, maxS) = _currentMetrics(target);
    final nextS = (scale ?? curScale).clamp(minS, maxS);

    if (target.kind == 'photo') {
      _applyConfigChange(
        _config.copyWith(
          photoZoom: nextS,
          photoOffsetX: (centerX ?? curX).clamp(-220, 220).toDouble(),
          photoOffsetY: (topY ?? curY).clamp(-260, 260).toDouble(),
        ),
        recordHistory: recordHistory,
      );
      return;
    }

    final nextX = (centerX ?? curX).clamp(14, DepthWatchfaceCompiler.screenW - 14);
    final nextY = (topY ?? curY).clamp(4, DepthWatchfaceCompiler.screenH - 14);

    DepthStudioConfig nextCfg = _config;
    if (target.kind == 'clock') {
      nextCfg = _config.layout == StudioClockLayout.analog
          ? _config.copyWith(clockCenterX: nextX, analogCenterY: nextY.clamp(66, 214), clockScale: nextS)
          : _config.copyWith(clockCenterX: nextX, clockTopY: nextY.clamp(6, 232), clockScale: nextS);
    } else if (target.kind == 'seconds') {
      nextCfg = _config.copyWith(
        secondsPlacement: StudioElementPlacement(centerX: nextX, topY: nextY, scale: nextS),
      );
    } else if (target.kind == 'date') {
      nextCfg = _config.copyWith(
        datePlacement: StudioElementPlacement(centerX: nextX, topY: nextY, scale: nextS),
      );
    } else if (target.kind == 'comp' && target.complication != null) {
      final nextMap = Map<StudioComplication, StudioElementPlacement>.from(_config.complicationPlacements);
      nextMap[target.complication!] = StudioElementPlacement(centerX: nextX, topY: nextY, scale: nextS);
      nextCfg = _config.copyWith(complicationPlacements: nextMap);
    }
    _applyConfigChange(nextCfg, recordHistory: recordHistory);
  }

  void _hitTestSelect(Offset localPos, double canvasW) {
    final s = canvasW / DepthWatchfaceCompiler.screenW;
    final pt = Offset(localPos.dx / s, localPos.dy / s);
    final candidates = _availableLayers.where((l) => l.kind != 'photo').toList().reversed;
    for (final layer in candidates) {
      final rect = LiveStudioWatchCanvas.resolveLayerRectWatchPx(_config, layer);
      if (rect != null && rect.inflate(8.0).contains(pt)) {
        if (_selected != layer) {
          HapticFeedback.selectionClick();
          setState(() => _selected = layer);
        }
        return;
      }
    }
  }

  void _onScaleStart(ScaleStartDetails details) {
    _gestureBeforeConfig = _config;
    _gestureStartScale = _currentMetrics(_selected).$3;
    _accumDx = 0.0;
    _accumDy = 0.0;
  }

  void _onScaleUpdate(ScaleUpdateDetails details, double canvasW) {
    final pxScale = canvasW / DepthWatchfaceCompiler.screenW;
    if (details.pointerCount >= 2 && (details.scale - 1.0).abs() > 0.01) {
      _updateTarget(_selected, scale: _gestureStartScale * details.scale);
    }
    _accumDx += details.focalPointDelta.dx / pxScale;
    _accumDy += details.focalPointDelta.dy / pxScale;
    final stepX = _accumDx.truncate();
    final stepY = _accumDy.truncate();
    if (stepX == 0 && stepY == 0) return;
    _accumDx -= stepX;
    _accumDy -= stepY;

    final (curX, curY, _, _, _) = _currentMetrics(_selected);
    var targetX = curX + stepX;
    var targetY = curY + stepY;

    final nearCenterX = (targetX - (_selected.kind == 'photo' ? 0 : 120)).abs() <= 4;
    if (nearCenterX) {
      if (!_snapX) HapticFeedback.lightImpact();
      targetX = _selected.kind == 'photo' ? 0 : 120;
      _snapX = true;
    } else {
      _snapX = false;
    }

    final selectedRect = LiveStudioWatchCanvas.resolveLayerRectWatchPx(_config, _selected);
    final elemCenterY = _selected.kind == 'photo'
        ? targetY
        : (_selected.kind == 'clock' && _config.layout == StudioClockLayout.analog
            ? targetY
            : targetY + ((selectedRect?.height ?? 40) ~/ 2));
    final targetSnapY = _selected.kind == 'photo' ? 0 : 140;
    final nearCenterY = (elemCenterY - targetSnapY).abs() <= 4;
    if (nearCenterY) {
      if (!_snapY) HapticFeedback.lightImpact();
      targetY = _selected.kind == 'photo'
          ? 0
          : (_selected.kind == 'clock' && _config.layout == StudioClockLayout.analog
              ? 140
              : (140 - ((selectedRect?.height ?? 40) ~/ 2)));
      _snapY = true;
    } else {
      _snapY = false;
    }

    _updateTarget(_selected, centerX: targetX, topY: targetY);
  }

  void _onScaleEnd(ScaleEndDetails details) {
    if (_gestureBeforeConfig != null && !identical(_gestureBeforeConfig, _config)) {
      _pushHistory(_gestureBeforeConfig!);
    }
    _gestureBeforeConfig = null;
    if (_snapX || _snapY) {
      setState(() {
        _snapX = false;
        _snapY = false;
      });
    }
  }

  void _nudge(int dx, int dy) {
    HapticFeedback.selectionClick();
    final (curX, curY, _, _, _) = _currentMetrics(_selected);
    _updateTarget(_selected, centerX: curX + dx, topY: curY + dy, recordHistory: true);
  }

  @override
  Widget build(BuildContext context) {
    final isTr = widget.isTr;
    final layers = _availableLayers;
    if (!layers.contains(_selected)) _selected = layers.first;
    final (curX, curY, curScale, minScale, maxScale) = _currentMetrics(_selected);
    final isPhotoMode = _config.backgroundPreset == StudioBackgroundPreset.photo;
    final canDepth = isPhotoMode && widget.hasDepthSubject && _config.layout != StudioClockLayout.analog;
    final activeBgFrame = (widget.gifFrames != null && widget.gifFrames!.isNotEmpty)
        ? widget.gifFrames![_animTick % widget.gifFrames!.length]
        : widget.bgImage;

    return Scaffold(
      backgroundColor: SolisColors.canvasBlack,
      appBar: AppBar(
        leading: IconButton(
          onPressed: () => Navigator.pop(context),
          icon: const Icon(Icons.close_rounded),
        ),
        titleSpacing: 0,
        title: Text(
          isTr ? 'Hassas Tezgâh' : 'Workbench',
          style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
        ),
        actions: [
          IconButton(
            onPressed: _undoStack.isEmpty ? null : _undo,
            visualDensity: VisualDensity.compact,
            icon: Icon(
              Icons.undo_rounded,
              size: 20,
              color: _undoStack.isEmpty ? SolisColors.inkMuted : SolisColors.inkPrimary,
            ),
          ),
          IconButton(
            onPressed: _redoStack.isEmpty ? null : _redo,
            visualDensity: VisualDensity.compact,
            icon: Icon(
              Icons.redo_rounded,
              size: 20,
              color: _redoStack.isEmpty ? SolisColors.inkMuted : SolisColors.inkPrimary,
            ),
          ),
          IconButton(
            onPressed: () => setState(() => _showGrid = !_showGrid),
            visualDensity: VisualDensity.compact,
            icon: Icon(
              Icons.grid_3x3_rounded,
              size: 20,
              color: _showGrid ? SolisColors.vermilion : SolisColors.inkSecondary,
            ),
          ),
          if (canDepth)
            IconButton(
              onPressed: () => setState(() => _showMaskTint = !_showMaskTint),
              visualDensity: VisualDensity.compact,
              icon: Icon(
                Icons.visibility_rounded,
                size: 20,
                color: _showMaskTint ? SolisColors.vermilion : SolisColors.inkSecondary,
              ),
            ),
          IconButton(
            onPressed: () {
              HapticFeedback.mediumImpact();
              _applyConfigChange(_config.resetPlacements());
            },
            visualDensity: VisualDensity.compact,
            icon: const Icon(Icons.restart_alt_rounded, size: 20, color: SolisColors.inkSecondary),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 10, left: 4),
            child: FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: SolisColors.vermilion,
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(horizontal: 13),
                minimumSize: const Size(0, 35),
              ),
              onPressed: () => Navigator.pop(context, _config),
              child: Text(isTr ? 'Uygula' : 'Done', style: const TextStyle(fontWeight: FontWeight.w700)),
            ),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: LayoutBuilder(
              builder: (context, constraints) {
                final maxH = constraints.maxHeight - 18;
                final maxW = constraints.maxWidth - 40;
                final screenH = math.min(maxH - 20, (maxW - 20) * (280.0 / 240.0)).clamp(180.0, 340.0);
                final screenW = screenH * (240.0 / 280.0);
                final cornerRadius = screenW * (38.0 / 240.0);

                return Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Container(
                            padding: const EdgeInsets.all(10),
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(cornerRadius + 10),
                              gradient: const LinearGradient(
                                begin: Alignment.topLeft,
                                end: Alignment.bottomRight,
                                colors: [Color(0xFF343A46), Color(0xFF15181F), Color(0xFF282D38)],
                              ),
                              border: Border.all(color: const Color(0x38FFFFFF), width: 1.2),
                              boxShadow: const [
                                BoxShadow(color: Color(0xAA000000), blurRadius: 34, offset: Offset(0, 14)),
                              ],
                            ),
                            child: ClipRRect(
                              borderRadius: BorderRadius.circular(cornerRadius),
                              child: SizedBox(
                                width: screenW,
                                height: screenH,
                                child: GestureDetector(
                                  behavior: HitTestBehavior.opaque,
                                  onTapDown: (d) => _hitTestSelect(d.localPosition, screenW),
                                  onScaleStart: _onScaleStart,
                                  onScaleUpdate: (d) => _onScaleUpdate(d, screenW),
                                  onScaleEnd: _onScaleEnd,
                                  child: LiveStudioWatchCanvas(
                                    bgImage: activeBgFrame,
                                    fgImage: isPhotoMode ? widget.fgImage : null,
                                    fgTintImage: (isPhotoMode && _showMaskTint) ? widget.fgTintImage : null,
                                    config: _config,
                                    isSegmenting: false,
                                    isTr: isTr,
                                    animTick: _animTick,
                                    selectedLayer: _selected,
                                    showGrid: _showGrid,
                                    snapXActive: _snapX,
                                    snapYActive: _snapY,
                                  ),
                                ),
                              ),
                            ),
                          ),
                          Container(
                            width: 5,
                            height: 44,
                            decoration: const BoxDecoration(
                              color: Color(0xFF383E4B),
                              borderRadius: BorderRadius.horizontal(right: Radius.circular(4)),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        isTr
                            ? 'Ekrandan öğeye dokun · Tek parmakla taşı · İki parmakla ölçekle'
                            : 'Tap element on watch · Drag to move · Pinch to scale',
                        style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11),
                      ),
                    ],
                  ),
                );
              },
            ),
          ),

          // Clean Dropdown-Driven Precision Dock
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 0, 12, 10),
              child: SolisGlassCard(
                padding: const EdgeInsets.all(13),
                borderRadius: 22,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    SolisDropdownField<StudioLayerTarget>(
                      sheetTitle: isTr ? 'Düzenlenecek Öğeyi Seç' : 'Select Element to Edit',
                      value: _selected,
                      compact: true,
                      items: layers
                          .map((l) => SolisDropdownItem<StudioLayerTarget>(
                                value: l,
                                label: l.label(isTr),
                                icon: l.icon,
                              ))
                          .toList(),
                      onChanged: (next) => setState(() => _selected = next),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        Text(
                          isTr ? 'Boyut' : 'Scale',
                          style: const TextStyle(
                            color: SolisColors.inkSecondary,
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(width: 8),
                        GestureDetector(
                          onTap: () => _updateTarget(_selected, scale: 1.0, recordHistory: true),
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2.5),
                            decoration: BoxDecoration(
                              color: SolisColors.selectionSurface,
                              borderRadius: BorderRadius.circular(999),
                              border: Border.all(color: SolisColors.vermilion),
                            ),
                            child: Text(
                              '%${(curScale * 100).round()}',
                              style: SolisTheme.mono(color: Colors.white, size: 11.2, weight: FontWeight.w700),
                            ),
                          ),
                        ),
                        const Spacer(),
                        Text(
                          'X: $curX  ·  Y: $curY',
                          style: SolisTheme.mono(color: SolisColors.inkSecondary, size: 11.2),
                        ),
                      ],
                    ),
                    SliderTheme(
                      data: SliderTheme.of(context).copyWith(
                        trackHeight: 4,
                        thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 7.5),
                        overlayShape: const RoundSliderOverlayShape(overlayRadius: 14),
                      ),
                      child: Slider(
                        value: curScale.clamp(minScale, maxScale),
                        min: minScale,
                        max: maxScale,
                        onChangeStart: (_) => _gestureBeforeConfig = _config,
                        onChanged: (v) => _updateTarget(_selected, scale: v),
                        onChangeEnd: (_) {
                          if (_gestureBeforeConfig != null) {
                            _pushHistory(_gestureBeforeConfig!);
                            _gestureBeforeConfig = null;
                          }
                        },
                      ),
                    ),
                    Row(
                      children: [
                        _MiniToolBtn(
                          icon: Icons.align_horizontal_center_rounded,
                          label: isTr ? 'X Ortala' : 'Center X',
                          onTap: () => _updateTarget(
                            _selected,
                            centerX: _selected.kind == 'photo' ? 0 : 120,
                            recordHistory: true,
                          ),
                        ),
                        const SizedBox(width: 6),
                        _MiniToolBtn(
                          icon: Icons.align_vertical_center_rounded,
                          label: isTr ? 'Y Ortala' : 'Center Y',
                          onTap: () {
                            final r = LiveStudioWatchCanvas.resolveLayerRectWatchPx(_config, _selected);
                            final ty = _selected.kind == 'photo'
                                ? 0
                                : (_selected.kind == 'clock' && _config.layout == StudioClockLayout.analog
                                    ? 140
                                    : (140 - ((r?.height ?? 40) ~/ 2)).clamp(4, 260));
                            _updateTarget(_selected, topY: ty, recordHistory: true);
                          },
                        ),
                        const Spacer(),
                        _NudgeIconBtn(icon: Icons.chevron_left_rounded, onTap: () => _nudge(-2, 0)),
                        const SizedBox(width: 4),
                        _NudgeIconBtn(icon: Icons.keyboard_arrow_up_rounded, onTap: () => _nudge(0, -2)),
                        const SizedBox(width: 4),
                        _NudgeIconBtn(icon: Icons.keyboard_arrow_down_rounded, onTap: () => _nudge(0, 2)),
                        const SizedBox(width: 4),
                        _NudgeIconBtn(icon: Icons.chevron_right_rounded, onTap: () => _nudge(2, 0)),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _StudioDecorLayerPainter extends CustomPainter {
  const _StudioDecorLayerPainter({
    required this.config,
    required this.animTick,
    required this.isLightCanvas,
  });

  final DepthStudioConfig config;
  final int animTick;
  final bool isLightCanvas;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / DepthWatchfaceCompiler.screenW;
    if (config.ambientEffect != StudioAmbientEffect.none) {
      DepthWatchfaceCompiler.paintAmbientEffectCanvas(
        canvas,
        size,
        config.ambientEffect,
        frameIndex: animTick % 6,
        frameCount: 6,
        accentColor: config.accentColor,
      );
    }

    if (config.showDate && config.dateContainerStyle != StudioComplicationStyle.minimal) {
      final db = DepthWatchfaceCompiler.resolveDateBox(config);
      DepthWatchfaceCompiler.paintBoxContainerCanvas(
        canvas,
        Rect.fromLTWH(db.x.toDouble(), db.y.toDouble(), db.totalW.toDouble(), db.height.toDouble()),
        config.dateContainerStyle,
        scaleToCanvas: s,
        accentColor: config.dateColor ?? config.accentColor,
        isLightCanvas: isLightCanvas,
      );
    }

    if (config.showLiveSeconds &&
        config.layout != StudioClockLayout.analog &&
        config.secondsContainerStyle != StudioComplicationStyle.minimal) {
      final sb = DepthWatchfaceCompiler.resolveSecondsBox(config);
      DepthWatchfaceCompiler.paintBoxContainerCanvas(
        canvas,
        Rect.fromLTWH(sb.x.toDouble(), sb.y.toDouble(), sb.totalW.toDouble(), sb.totalH.toDouble()),
        config.secondsContainerStyle,
        scaleToCanvas: s,
        accentColor: config.effectiveSecondsColor,
        isLightCanvas: isLightCanvas,
      );
    }

    final comps = config.effectiveComplications;
    for (var i = 0; i < comps.length; i++) {
      final comp = comps[i];
      final style = config.containerStyleFor(comp);
      if (style != StudioComplicationStyle.minimal) {
        final box = DepthWatchfaceCompiler.resolveComplicationBox(config, comp, i, comps.length);
        final spec = config.specFor(comp);
        DepthWatchfaceCompiler.paintComplicationContainerCanvas(
          canvas,
          box,
          style,
          scaleToCanvas: s,
          accentColor: spec.accentColor ?? config.accentColor,
          isLightCanvas: isLightCanvas,
        );
      }
    }

    if (config.bezelStyle != StudioBezelStyle.none) {
      DepthWatchfaceCompiler.paintBezelCanvas(
        canvas,
        size,
        config.bezelStyle,
        primaryColor: config.clockColor,
        accentColor: config.accentColor,
        isLightCanvas: isLightCanvas,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _StudioDecorLayerPainter old) =>
      old.config != config || old.animTick != animTick || old.isLightCanvas != isLightCanvas;
}

class _PixelArtTextPainter extends CustomPainter {
  const _PixelArtTextPainter({
    required this.text,
    required this.color,
    required this.outlineOnly,
  });

  final String text;
  final Color color;
  final bool outlineOnly;

  @override
  void paint(Canvas canvas, Size size) {
    DepthWatchfaceCompiler.paintPixelArtTextCanvas(
      canvas,
      text,
      size.width,
      size.height,
      color,
      outlineOnly: outlineOnly,
    );
  }

  @override
  bool shouldRepaint(covariant _PixelArtTextPainter old) =>
      old.text != text || old.color != color || old.outlineOnly != outlineOnly;
}

class _MiniToolBtn extends StatelessWidget {
  const _MiniToolBtn({
    required this.icon,
    required this.label,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6.5),
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: SolisColors.borderStrong),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 14, color: SolisColors.inkPrimary),
            const SizedBox(width: 4),
            Text(
              label,
              style: const TextStyle(
                color: SolisColors.inkPrimary,
                fontSize: 11.2,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _NudgeIconBtn extends StatelessWidget {
  const _NudgeIconBtn({required this.icon, required this.onTap});

  final IconData icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 30,
        height: 30,
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(9),
          border: Border.all(color: SolisColors.borderStrong),
        ),
        child: Icon(icon, size: 17, color: SolisColors.inkPrimary),
      ),
    );
  }
}

class _CanvasEditorOverlayPainter extends CustomPainter {
  const _CanvasEditorOverlayPainter({
    required this.showGrid,
    required this.snapXActive,
    required this.snapYActive,
    required this.selectedRectWatchPx,
  });

  final bool showGrid;
  final bool snapXActive;
  final bool snapYActive;
  final Rect? selectedRectWatchPx;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / DepthWatchfaceCompiler.screenW;

    if (showGrid) {
      final gridPaint = Paint()
        ..color = const Color(0x20FFFFFF)
        ..strokeWidth = 0.8;
      for (final r in [1 / 3, 2 / 3]) {
        canvas.drawLine(Offset(size.width * r, 0), Offset(size.width * r, size.height), gridPaint);
        canvas.drawLine(Offset(0, size.height * r), Offset(size.width, size.height * r), gridPaint);
      }
      final safeRRect = RRect.fromRectAndRadius(
        Rect.fromLTWH(8 * s, 8 * s, size.width - 16 * s, size.height - 16 * s),
        Radius.circular(32 * s),
      );
      canvas.drawRRect(
        safeRRect,
        Paint()
          ..color = const Color(0x16FFFFFF)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 0.8,
      );
    }

    final snapPaint = Paint()
      ..color = SolisColors.vermilion
      ..strokeWidth = 1.4;
    if (snapXActive) {
      canvas.drawLine(Offset(size.width / 2, 0), Offset(size.width / 2, size.height), snapPaint);
    }
    if (snapYActive) {
      canvas.drawLine(Offset(0, size.height / 2), Offset(size.width, size.height / 2), snapPaint);
    }

    if (selectedRectWatchPx != null) {
      final rect = Rect.fromLTWH(
        selectedRectWatchPx!.left * s,
        selectedRectWatchPx!.top * s,
        selectedRectWatchPx!.width * s,
        selectedRectWatchPx!.height * s,
      ).inflate(3.5);

      final rrect = RRect.fromRectAndRadius(rect, const Radius.circular(8));
      canvas.drawRRect(rrect, Paint()..color = const Color(0x16FF3B1F));
      canvas.drawRRect(
        rrect,
        Paint()
          ..color = SolisColors.vermilion
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1.5,
      );

      final handlePaint = Paint()..color = Colors.white;
      final handleBorder = Paint()
        ..color = SolisColors.vermilion
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.5;
      for (final corner in [rect.topLeft, rect.topRight, rect.bottomLeft, rect.bottomRight]) {
        canvas.drawCircle(corner, 3.4, handlePaint);
        canvas.drawCircle(corner, 3.4, handleBorder);
      }
    }
  }

  @override
  bool shouldRepaint(covariant _CanvasEditorOverlayPainter old) =>
      old.showGrid != showGrid ||
      old.snapXActive != snapXActive ||
      old.snapYActive != snapYActive ||
      old.selectedRectWatchPx != selectedRectWatchPx;
}

class _AnalogPreviewPainter extends CustomPainter {
  const _AnalogPreviewPainter({
    required this.handColor,
    required this.minuteHandColor,
    required this.secondHandColor,
    required this.accentColor,
    required this.style,
    required this.numerals,
    required this.showTicks,
    this.cxRatio = 0.5,
    this.cyRatio = 0.5,
    this.radiusScale = 1.0,
  });

  final Color handColor;
  final Color minuteHandColor;
  final Color secondHandColor;
  final Color accentColor;
  final StudioAnalogStyle style;
  final StudioDialNumerals numerals;
  final bool showTicks;
  final double cxRatio;
  final double cyRatio;
  final double radiusScale;

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / DepthWatchfaceCompiler.screenW;
    final center = Offset(size.width * cxRatio, size.height * cyRatio);
    final rMax = (102.0 * radiusScale * s).clamp(32.0, math.min(size.width, size.height) * 0.49);

    if (showTicks && numerals != StudioDialNumerals.none) {
      for (var i = 0; i < 60; i++) {
        final isHour = i % 5 == 0;
        if (!isHour && numerals == StudioDialNumerals.hoursOnly) continue;
        final isCard = i % 15 == 0;
        if (isCard && (numerals == StudioDialNumerals.roman || numerals == StudioDialNumerals.arabic)) {
          continue;
        }
        final a = (i * 6.0 - 90.0) * math.pi / 180.0;
        final rIn = isCard ? rMax * 0.84 : (isHour ? rMax * 0.89 : rMax * 0.95);
        canvas.drawLine(
          Offset(center.dx + math.cos(a) * rIn, center.dy + math.sin(a) * rIn),
          Offset(center.dx + math.cos(a) * rMax, center.dy + math.sin(a) * rMax),
          Paint()
            ..color = isCard ? accentColor : (isHour ? handColor : handColor.withValues(alpha: 0.42))
            ..strokeWidth = (isCard ? 2.8 : (isHour ? 2.1 : 1.0)) * s
            ..strokeCap = StrokeCap.round,
        );
      }

      if (numerals == StudioDialNumerals.roman || numerals == StudioDialNumerals.arabic) {
        final labels = numerals == StudioDialNumerals.roman
            ? const [('XII', -90.0), ('III', 0.0), ('VI', 90.0), ('IX', 180.0)]
            : const [('12', -90.0), ('3', 0.0), ('6', 90.0), ('9', 180.0)];
        final rText = rMax * 0.77;
        for (final item in labels) {
          final rad = item.$2 * math.pi / 180.0;
          final tp = TextPainter(
            text: TextSpan(
              text: item.$1,
              style: TextStyle(
                color: item.$1 == 'XII' || item.$1 == '12' ? accentColor : handColor,
                fontSize: (14.5 * radiusScale * s).clamp(8.5, 19.0),
                fontWeight: FontWeight.w700,
                fontFamily: numerals == StudioDialNumerals.roman ? 'serif' : SolisTheme.fontFamily,
                height: 1.0,
              ),
            ),
            textDirection: TextDirection.ltr,
          )..layout();
          tp.paint(
            canvas,
            Offset(
              center.dx + math.cos(rad) * rText - tp.width / 2,
              center.dy + math.sin(rad) * rText - tp.height / 2,
            ),
          );
        }
      }
    }

    final hourW = (21 * radiusScale).round().clamp(13, 27).toDouble();
    final hourH = (76 * radiusScale).round().clamp(40, 110).toDouble();
    final hourPivot = (58 * radiusScale).round().clamp(28, hourH.toInt() - 8).toDouble();

    final minW = (19 * radiusScale).round().clamp(11, 25).toDouble();
    final minH = (106 * radiusScale).round().clamp(52, 148).toDouble();
    final minPivot = (86 * radiusScale).round().clamp(40, minH.toInt() - 8).toDouble();

    final secW = (13 * radiusScale).round().clamp(9, 19).toDouble();
    final secH = (116 * radiusScale).round().clamp(56, 162).toDouble();
    final secPivot = (92 * radiusScale).round().clamp(42, secH.toInt() - 8).toDouble();

    void paintHandSprite(
      double deg,
      double hw,
      double hh,
      double pivot,
      Color c,
      Color acc,
      bool isSec,
    ) {
      canvas.save();
      canvas.translate(center.dx, center.dy);
      canvas.rotate(deg * math.pi / 180.0);
      canvas.scale(s, s);
      canvas.translate(-hw / 2.0, -pivot);
      DepthWatchfaceCompiler.paintHorologicalHandCanvas(
        canvas,
        width: hw,
        height: hh,
        pivotY: pivot,
        style: style,
        color: c,
        accentColor: acc,
        isSecond: isSec,
      );
      canvas.restore();
    }

    paintHandSprite(-55.0, hourW, hourH, hourPivot, handColor, accentColor, false);
    paintHandSprite(62.0, minW, minH, minPivot, minuteHandColor, accentColor, false);
    paintHandSprite(148.0, secW, secH, secPivot, secondHandColor, handColor, true);
  }

  @override
  bool shouldRepaint(covariant _AnalogPreviewPainter old) =>
      old.handColor != handColor ||
      old.minuteHandColor != minuteHandColor ||
      old.secondHandColor != secondHandColor ||
      old.accentColor != accentColor ||
      old.style != style ||
      old.numerals != numerals ||
      old.showTicks != showTicks ||
      old.cxRatio != cxRatio ||
      old.cyRatio != cyRatio ||
      old.radiusScale != radiusScale;
}
