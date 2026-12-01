import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../../domain/models/health_models.dart';
import '../../core/solis_theme.dart';

/// 24-hour Apple Health–style vertical capsule bar chart for real `B2` hourly steps.
class HourlyStepsBarChart extends StatelessWidget {
  const HourlyStepsBarChart({
    super.key,
    required this.hourlySteps,
    this.height = 116,
  });

  final Map<int, int> hourlySteps;
  final double height;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: height,
      width: double.infinity,
      child: TweenAnimationBuilder<double>(
        tween: Tween<double>(begin: 0.0, end: 1.0),
        duration: const Duration(milliseconds: 560),
        curve: Curves.easeOutQuart,
        builder: (context, reveal, _) {
          return CustomPaint(
            painter: _HourlyStepsPainter(hourlySteps, reveal),
          );
        },
      ),
    );
  }
}

class _HourlyStepsPainter extends CustomPainter {
  const _HourlyStepsPainter(this.hourlySteps, this.reveal);

  final Map<int, int> hourlySteps;
  final double reveal;

  @override
  void paint(Canvas canvas, Size size) {
    final chartH = size.height - 20;
    const rightGutter = 32.0;
    final plotW = math.max(40.0, size.width - rightGutter);
    final peak = hourlySteps.values.fold<int>(0, math.max);
    final maxSteps = math.max(120, peak);
    final slotW = plotW / 24.0;
    final barW = (slotW * 0.56).clamp(3.5, 8.5);

    final gridPaint = Paint()
      ..color = SolisColors.separator
      ..strokeWidth = 0.7;
    canvas.drawLine(Offset(0, chartH), Offset(plotW, chartH), gridPaint);
    canvas.drawLine(Offset(0, chartH * 0.5), Offset(plotW, chartH * 0.5), gridPaint);

    final dotPaint = Paint()..color = SolisColors.surfaceHighest;
    final barPaint = Paint()..color = SolisColors.vermilion;

    for (var h = 0; h < 24; h++) {
      final steps = hourlySteps[h] ?? 0;
      final cx = h * slotW + slotW / 2;
      final left = cx - barW / 2;

      if (steps > 0) {
        final start = (h / 24.0) * 0.30;
        final localT = ((reveal - start) / (1.0 - start)).clamp(0.0, 1.0);
        final eased = Curves.easeOutCubic.transform(localT);
        final fullBh = ((steps / maxSteps) * (chartH - 10)).clamp(8.0, chartH - 6);
        final bh = (fullBh * eased).clamp(3.5, chartH - 6);
        final rect = Rect.fromLTWH(left, chartH - bh, barW, bh);
        canvas.drawRRect(
          RRect.fromRectAndRadius(rect, Radius.circular(barW / 2)),
          barPaint,
        );
      } else {
        canvas.drawCircle(Offset(cx, chartH - 2.5), 1.7, dotPaint);
      }
    }

    // Right-gutter scale labels in JetBrainsMono
    for (final (val, yPos) in [('$maxSteps', 4.0), ('0', chartH - 11.0)]) {
      final yTp = TextPainter(
        text: TextSpan(
          text: val,
          style: SolisTheme.mono(
            color: SolisColors.inkMuted,
            size: 9.5,
            weight: FontWeight.w600,
          ),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      yTp.paint(canvas, Offset(size.width - yTp.width, yPos));
    }

    const ticks = [0, 6, 12, 18, 23];
    for (final h in ticks) {
      final tp = TextPainter(
        text: TextSpan(
          text: h.toString().padLeft(2, '0'),
          style: SolisTheme.mono(
            color: SolisColors.inkMuted,
            size: 9.5,
            weight: FontWeight.w600,
          ),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      final x = ((h / 23.0) * (plotW - tp.width)).clamp(0.0, plotW - tp.width);
      tp.paint(canvas, Offset(x, chartH + 5));
    }
  }

  @override
  bool shouldRepaint(covariant _HourlyStepsPainter oldDelegate) =>
      oldDelegate.hourlySteps != hourlySteps || oldDelegate.reveal != reveal;
}

/// 24-hour Apple Health continuous heart rate curve (`F7` / `E5` real samples).
class HeartRate24hChart extends StatelessWidget {
  const HeartRate24hChart({
    super.key,
    required this.samples,
    this.height = 128,
  });

  final List<HrSampleRecord> samples;
  final double height;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: height,
      width: double.infinity,
      child: TweenAnimationBuilder<double>(
        tween: Tween<double>(begin: 0.0, end: 1.0),
        duration: const Duration(milliseconds: 620),
        curve: Curves.easeOutQuart,
        builder: (context, reveal, _) {
          return CustomPaint(painter: _HrChartPainter(samples, reveal));
        },
      ),
    );
  }
}

class _HrChartPainter extends CustomPainter {
  const _HrChartPainter(this.samples, this.reveal);

  final List<HrSampleRecord> samples;
  final double reveal;

  @override
  void paint(Canvas canvas, Size size) {
    final chartH = size.height - 20;
    const rightGutter = 28.0;
    final plotW = math.max(40.0, size.width - rightGutter);

    var minY = 45.0;
    var maxY = 165.0;
    if (samples.isNotEmpty) {
      final lo = samples.map((e) => e.bpm).reduce(math.min);
      final hi = samples.map((e) => e.bpm).reduce(math.max);
      minY = math.max(35.0, (lo - 10).toDouble());
      maxY = math.max(minY + 30.0, (hi + 10).toDouble());
    }

    final gridPaint = Paint()
      ..color = const Color(0xFF2C2C2E)
      ..strokeWidth = 0.6;
    for (final frac in [0.0, 0.5, 1.0]) {
      final y = 8 + frac * (chartH - 14);
      canvas.drawLine(Offset(0, y), Offset(plotW, y), gridPaint);
    }

    // Right-side min / max BPM axis markers (Apple Health style)
    if (samples.isNotEmpty) {
      final hiLabel = samples.map((e) => e.bpm).reduce(math.max).toString();
      final loLabel = samples.map((e) => e.bpm).reduce(math.min).toString();
      for (final (txt, yPos) in [(hiLabel, 2.0), (loLabel, chartH - 15.0)]) {
        final tp = TextPainter(
          text: TextSpan(
            text: txt,
            style: const TextStyle(
              fontFamily: SolisTheme.fontFamily,
              color: SolisColors.inkMuted,
              fontSize: 10,
              fontFeatures: [FontFeature.tabularFigures()],
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(canvas, Offset(size.width - tp.width, yPos));
      }
    }

    if (samples.isEmpty) return;

    final sorted = List<HrSampleRecord>.from(samples)
      ..sort((a, b) => a.minuteOfDay.compareTo(b.minuteOfDay));

    final points = <Offset>[];
    for (final s in sorted) {
      final x = (s.minuteOfDay / 1439.0) * plotW;
      final norm = ((s.bpm - minY) / (maxY - minY)).clamp(0.0, 1.0);
      final y = chartH - 6 - norm * (chartH - 16);
      points.add(Offset(x, y));
    }

    final linePath = Path()..moveTo(points.first.dx, points.first.dy);
    for (var i = 1; i < points.length; i++) {
      final prev = points[i - 1];
      final curr = points[i];
      if ((sorted[i].minuteOfDay - sorted[i - 1].minuteOfDay) > 90) {
        linePath.moveTo(curr.dx, curr.dy);
      } else {
        final midX = (prev.dx + curr.dx) * 0.5;
        linePath.cubicTo(midX, prev.dy, midX, curr.dy, curr.dx, curr.dy);
      }
    }

    canvas.save();
    canvas.clipRect(Rect.fromLTWH(0, 0, plotW * reveal.clamp(0.0, 1.0) + 6, size.height));

    if (points.length >= 2) {
      final fillPath = Path.from(linePath)
        ..lineTo(points.last.dx, chartH - 4)
        ..lineTo(points.first.dx, chartH - 4)
        ..close();
      final fillPaint = Paint()
        ..shader = const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Color(0x22FF453A), Color(0x00FF453A)],
        ).createShader(Rect.fromLTWH(0, 0, plotW, chartH));
      canvas.drawPath(fillPath, fillPaint);
    }

    canvas.drawPath(
      linePath,
      Paint()
        ..color = SolisColors.appleRed
        ..strokeWidth = 2.0
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );

    // Crisp sample dots when dataset is compact, or highlight latest reading
    if (points.length <= 28) {
      final dotPaint = Paint()..color = SolisColors.appleRed;
      for (final p in points) {
        canvas.drawCircle(p, 2.3, dotPaint);
      }
    }
    final last = points.last;
    canvas.drawCircle(last, 4.0, Paint()..color = SolisColors.appleRed);
    canvas.drawCircle(last, 1.8, Paint()..color = Colors.white);

    canvas.restore();

    for (final h in [0, 6, 12, 18, 24]) {
      final label = '${h.toString().padLeft(2, '0')}h';
      final tp = TextPainter(
        text: TextSpan(
          text: label,
          style: const TextStyle(
            fontFamily: SolisTheme.fontFamily,
            color: SolisColors.inkMuted,
            fontSize: 10,
            fontWeight: FontWeight.w500,
          ),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      final x = ((h / 24.0) * (plotW - tp.width)).clamp(0.0, plotW - tp.width);
      tp.paint(canvas, Offset(x, chartH + 5));
    }
  }

  @override
  bool shouldRepaint(covariant _HrChartPainter oldDelegate) =>
      oldDelegate.samples != samples || oldDelegate.reveal != reveal;
}

/// 4-Stage Apple Sleep Hypnogram (`31 01` / `32` real segments).
class SleepHypnogramChart extends StatelessWidget {
  const SleepHypnogramChart({
    super.key,
    required this.night,
    this.height = 128,
  });

  final SleepNightRecord night;
  final double height;

  static const Color deepColor = SolisColors.appleIndigo;
  static const Color lightColor = SolisColors.appleBlue;
  static const Color remColor = SolisColors.appleCyan;
  static const Color awakeColor = SolisColors.appleRed;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: height,
      width: double.infinity,
      child: TweenAnimationBuilder<double>(
        key: ValueKey<String>(night.dateKey),
        tween: Tween<double>(begin: 0.0, end: 1.0),
        duration: const Duration(milliseconds: 560),
        curve: Curves.easeOutQuart,
        builder: (context, reveal, _) {
          return CustomPaint(painter: _SleepHypnogramPainter(night, reveal));
        },
      ),
    );
  }
}

class _SleepHypnogramPainter extends CustomPainter {
  const _SleepHypnogramPainter(this.night, this.reveal);

  final SleepNightRecord night;
  final double reveal;

  @override
  void paint(Canvas canvas, Size size) {
    final chartH = size.height - 20;
    final rowH = (chartH - 10) / 4.0;

    final guidePaint = Paint()
      ..color = const Color(0xFF2C2C2E)
      ..strokeWidth = 0.6;
    for (var r = 0; r <= 4; r++) {
      final y = 5 + r * rowH;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), guidePaint);
    }

    if (night.segments.isEmpty) return;

    final totalDur = night.segments.fold<int>(0, (acc, s) => acc + s.durationMin);
    if (totalDur <= 0) return;

    canvas.save();
    canvas.clipRect(Rect.fromLTWH(0, 0, size.width * reveal.clamp(0.0, 1.0), chartH + 2));

    var cursor = 0.0;
    for (final seg in night.segments) {
      final frac = seg.durationMin / totalDur;
      final w = math.max(2.5, frac * size.width);
      final (row, color) = switch (seg.stage) {
        2 => (0, SleepHypnogramChart.awakeColor),
        3 => (1, SleepHypnogramChart.remColor),
        1 => (2, SleepHypnogramChart.lightColor),
        _ => (3, SleepHypnogramChart.deepColor),
      };
      final top = 5 + row * rowH + 3.5;
      final rect = Rect.fromLTWH(cursor, top, w, rowH - 7);
      canvas.drawRRect(
        RRect.fromRectAndRadius(rect, const Radius.circular(4.5)),
        Paint()..color = color,
      );
      cursor += frac * size.width;
    }
    canvas.restore();

    final startTp = TextPainter(
      text: TextSpan(
        text: night.bedtimeLabel,
        style: const TextStyle(
          fontFamily: SolisTheme.fontFamily,
          color: SolisColors.inkSecondary,
          fontSize: 10.5,
          fontWeight: FontWeight.w500,
        ),
      ),
      textDirection: TextDirection.ltr,
    )..layout();
    startTp.paint(canvas, Offset(0, chartH + 4));

    final endTp = TextPainter(
      text: TextSpan(
        text: night.wakeTimeLabel,
        style: const TextStyle(
          fontFamily: SolisTheme.fontFamily,
          color: SolisColors.inkSecondary,
          fontSize: 10.5,
          fontWeight: FontWeight.w500,
        ),
      ),
      textDirection: TextDirection.ltr,
    )..layout();
    endTp.paint(canvas, Offset(size.width - endTp.width, chartH + 4));
  }

  @override
  bool shouldRepaint(covariant _SleepHypnogramPainter oldDelegate) =>
      oldDelegate.night != night || oldDelegate.reveal != reveal;
}

/// Flat Apple-styled Z1–Z5 Heart Rate Training Zones bar breakdown for synced workouts.
class HrZonesBarView extends StatelessWidget {
  const HrZonesBarView({
    super.key,
    required this.zones,
    required this.isTr,
  });

  final HrZoneDistribution zones;
  final bool isTr;

  @override
  Widget build(BuildContext context) {
    final total = math.max(1, zones.totalSec);
    final rows = [
      ('Z5', isTr ? 'Maksimum' : 'Peak', zones.z5PeakSec, SolisColors.appleRed),
      ('Z4', isTr ? 'Anaerobik' : 'Anaerobic', zones.z4AnaerobicSec, SolisColors.appleOrange),
      ('Z3', isTr ? 'Aerobik' : 'Aerobic', zones.z3AerobicSec, const Color(0xFFFFD60A)),
      ('Z2', isTr ? 'Yağ Yakımı' : 'Fat Burn', zones.z2FatBurnSec, SolisColors.appleGreen),
      ('Z1', isTr ? 'Isınma' : 'Warm-up', zones.z1WarmupSec, SolisColors.appleSky),
    ];

    return Column(
      children: rows.map((r) {
        final (code, label, sec, color) = r;
        final pct = (sec / total).clamp(0.0, 1.0);
        final targetWidth = pct > 0 ? math.max(0.04, pct) : 0.0;
        final mm = (sec ~/ 60).toString().padLeft(2, '0');
        final ss = (sec % 60).toString().padLeft(2, '0');
        return Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: Row(
            children: [
              SizedBox(
                width: 26,
                child: Text(
                  code,
                  style: TextStyle(color: color, fontSize: 11.5, fontWeight: FontWeight.w700),
                ),
              ),
              SizedBox(
                width: 74,
                child: Text(
                  label,
                  style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11.5),
                ),
              ),
              Expanded(
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(999),
                  child: Container(
                    height: 7,
                    color: SolisColors.surfaceElevated,
                    alignment: Alignment.centerLeft,
                    child: TweenAnimationBuilder<double>(
                      tween: Tween<double>(begin: 0.0, end: targetWidth),
                      duration: const Duration(milliseconds: 520),
                      curve: Curves.easeOutCubic,
                      builder: (context, w, _) {
                        return FractionallySizedBox(
                          widthFactor: w,
                          child: Container(
                            decoration: BoxDecoration(
                              color: color,
                              borderRadius: BorderRadius.circular(999),
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              SizedBox(
                width: 44,
                child: Text(
                  '$mm:$ss',
                  textAlign: TextAlign.right,
                  style: const TextStyle(
                    color: SolisColors.inkPrimary,
                    fontSize: 11.5,
                    fontFeatures: [FontFeature.tabularFigures()],
                  ),
                ),
              ),
            ],
          ),
        );
      }).toList(),
    );
  }
}
