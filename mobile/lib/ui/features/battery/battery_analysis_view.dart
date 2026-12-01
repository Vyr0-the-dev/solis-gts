import 'dart:math' as math;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/watch_telemetry.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

/// True `A2` Battery Analysis screen — Apple Health dark editorial layout with 100% live SQLite readings.
class BatteryAnalysisView extends StatelessWidget {
  const BatteryAnalysisView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final s = controller.s;
        final isTr = s.isTr;
        final battery = controller.liveBatteryA2;
        final samples = controller.batteryHistory;
        final fakeGatt = controller.probe?.batteryGatt2A19;
        final drainPerHour = _computeDrainRatePerHour(samples);
        final estimatedHours =
            (battery != null && drainPerHour != null && drainPerHour > 0.05)
                ? battery / drainPerHour
                : null;
        final ringColor = (battery != null && battery <= 15)
            ? SolisColors.appleRed
            : SolisColors.appleGreen;

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          appBar: AppBar(
            title: Text(s.batteryAnalysisTitle),
            actions: [
              if (controller.isConnected)
                Padding(
                  padding: const EdgeInsets.only(right: 12),
                  child: controller.isProbing
                      ? const Center(
                          child: SolisLoadingIndicator(
                            radius: 9,
                            color: SolisColors.inkPrimary,
                          ),
                        )
                      : IconButton(
                          onPressed: () => controller.probeWatch(deep: false),
                          icon: const Icon(CupertinoIcons.refresh, size: 20),
                        ),
                ),
            ],
          ),
          body: SafeArea(
            child: ListView(
              physics: const BouncingScrollPhysics(
                parent: AlwaysScrollableScrollPhysics(),
              ),
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 40),
              children: [
                // Clean Apple Hero Ring Card
                SolisEntrance(
                  child: SolisGlassCard(
                    padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
                    child: Column(
                      children: [
                        VermilionRingGauge(
                          progress: (battery ?? 0) / 100.0,
                          size: 136,
                          strokeWidth: 10,
                          color: (battery != null && battery <= 15)
                              ? SolisColors.signalCrimson
                              : SolisColors.vermilion,
                          activePulse: controller.isProbing,
                          child: battery != null
                              ? DotMatrixDisplay(
                                  text: '$battery%',
                                  dotSize: 3.4,
                                  color: SolisColors.inkPrimary,
                                )
                              : Text(
                                  '--%',
                                  style: SolisTheme.mono(
                                    color: SolisColors.inkMuted,
                                    size: 28,
                                    weight: FontWeight.w700,
                                  ),
                                ),
                        ),
                        const SizedBox(height: 14),
                        Text(
                          s.trueBatteryA2,
                          style: const TextStyle(
                            color: SolisColors.inkPrimary,
                            fontSize: 15,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        if (fakeGatt != null) ...[
                          const SizedBox(height: 4),
                          Text(
                            isTr
                                ? 'Standart GATT 2A19 raporu: %$fakeGatt (yok sayılıyor)'
                                : 'Standard GATT 2A19 reports: $fakeGatt% (ignored)',
                            style: const TextStyle(
                              color: SolisColors.inkMuted,
                              fontSize: 12,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 14),

                // Real A2 Battery History Graph
                SolisEntrance(
                  delay: const Duration(milliseconds: 60),
                  child: SolisGlassCard(
                    padding: const EdgeInsets.all(18),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          isTr ? 'Gerçek A2 Pil Eğrisi' : 'True A2 Battery History',
                          style: const TextStyle(
                            color: SolisColors.inkPrimary,
                            fontSize: 15.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          isTr
                              ? '${samples.length} canlı okuma (yerel SQLite)'
                              : '${samples.length} live samples (local SQLite)',
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                        const SizedBox(height: 16),
                        SizedBox(
                          height: 156,
                          width: double.infinity,
                          child: samples.length < 2
                              ? Center(
                                  child: Text(
                                    isTr
                                        ? 'Eğri çizimi için en az 2 farklı A2 okuması bekleniyor.'
                                        : 'At least 2 live A2 samples required to plot drain curve.',
                                    textAlign: TextAlign.center,
                                    style: Theme.of(context).textTheme.bodySmall,
                                  ),
                                )
                              : TweenAnimationBuilder<double>(
                                  tween: Tween<double>(begin: 0.0, end: 1.0),
                                  duration: const Duration(milliseconds: 580),
                                  curve: Curves.easeOutQuart,
                                  builder: (context, reveal, _) => CustomPaint(
                                    painter: _BatteryChartPainter(
                                      samples: samples,
                                      reveal: reveal,
                                      lineColor: ringColor,
                                    ),
                                  ),
                                ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 14),

                // Drain Rate + Estimated Remaining
                Row(
                  children: [
                    Expanded(
                      child: SolisGlassCard(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              isTr ? 'Tahmini Kalan' : 'Est. Remaining',
                              style: const TextStyle(
                                color: SolisColors.appleGreen,
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              estimatedHours != null
                                  ? _formatDuration(estimatedHours, isTr)
                                  : '—',
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontSize: 22,
                                fontWeight: FontWeight.w700,
                                letterSpacing: -0.5,
                                fontFeatures: [FontFeature.tabularFigures()],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: SolisGlassCard(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              isTr ? 'Tüketim Hızı' : 'Drain Rate',
                              style: const TextStyle(
                                color: SolisColors.appleOrange,
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              drainPerHour != null
                                  ? '%${drainPerHour.toStringAsFixed(2)}/${isTr ? "sa" : "h"}'
                                  : '—',
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontSize: 22,
                                fontWeight: FontWeight.w700,
                                letterSpacing: -0.5,
                                fontFeatures: [FontFeature.tabularFigures()],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),

                if (samples.isNotEmpty) ...[
                  const SizedBox(height: 18),
                  Padding(
                    padding: const EdgeInsets.only(left: 14, bottom: 8),
                    child: Text(
                      isTr ? 'Son Okumalar' : 'Recent Readings',
                      style: const TextStyle(
                        color: SolisColors.inkSecondary,
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        letterSpacing: -0.1,
                      ),
                    ),
                  ),
                  SolisGlassCard(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                    child: Column(
                      children: [
                        for (var i = 0; i < math.min(10, samples.length); i++) ...[
                          if (i > 0)
                            const Divider(
                              height: 0.5,
                              thickness: 0.5,
                              color: SolisColors.separator,
                            ),
                          Builder(
                            builder: (ctx) {
                              final sample = samples[samples.length - 1 - i];
                              final ts = sample.timestamp;
                              final timeStr =
                                  '${ts.day.toString().padLeft(2, '0')}.${ts.month.toString().padLeft(2, '0')}  '
                                  '${ts.hour.toString().padLeft(2, '0')}:${ts.minute.toString().padLeft(2, '0')}';
                              return Padding(
                                padding: const EdgeInsets.symmetric(vertical: 11),
                                child: Row(
                                  children: [
                                    Text(
                                      timeStr,
                                      style: const TextStyle(
                                        color: SolisColors.inkSecondary,
                                        fontSize: 13.5,
                                        fontFeatures: [FontFeature.tabularFigures()],
                                      ),
                                    ),
                                    const Spacer(),
                                    Text(
                                      '%${sample.batteryA2}',
                                      style: const TextStyle(
                                        color: SolisColors.inkPrimary,
                                        fontSize: 15,
                                        fontWeight: FontWeight.w600,
                                        fontFeatures: [FontFeature.tabularFigures()],
                                      ),
                                    ),
                                  ],
                                ),
                              );
                            },
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ],
            ),
          ),
        );
      },
    );
  }

  double? _computeDrainRatePerHour(List<BatterySample> samples) {
    if (samples.length < 2) return null;
    for (var i = samples.length - 1; i >= 1; i--) {
      final newer = samples[i];
      for (var j = i - 1; j >= 0; j--) {
        final older = samples[j];
        final hours = newer.timestamp.difference(older.timestamp).inMinutes / 60.0;
        final drop = older.batteryA2 - newer.batteryA2;
        if (hours >= 0.25 && drop > 0) {
          return drop / hours;
        }
      }
    }
    return null;
  }

  String _formatDuration(double hours, bool isTr) {
    final totalHours = hours.round();
    final days = totalHours ~/ 24;
    final remH = totalHours % 24;
    if (days > 0) {
      return isTr ? '${days}g ${remH}s' : '${days}d ${remH}h';
    }
    return isTr ? '${remH}s' : '${remH}h';
  }
}

class _BatteryChartPainter extends CustomPainter {
  const _BatteryChartPainter({
    required this.samples,
    required this.lineColor,
    this.reveal = 1.0,
  });

  final List<BatterySample> samples;
  final Color lineColor;
  final double reveal;

  @override
  void paint(Canvas canvas, Size size) {
    final gridPaint = Paint()
      ..color = const Color(0xFF2C2C2E)
      ..strokeWidth = 0.6;
    for (final pct in [0.0, 0.5, 1.0]) {
      final y = size.height * pct;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }

    final points = <Offset>[];
    final minT = samples.first.timestamp.millisecondsSinceEpoch.toDouble();
    final maxT = samples.last.timestamp.millisecondsSinceEpoch.toDouble();
    final span = math.max(maxT - minT, 1.0);

    for (var i = 0; i < samples.length; i++) {
      final s = samples[i];
      final x = samples.length == 1
          ? size.width / 2
          : (span > 1.0
              ? ((s.timestamp.millisecondsSinceEpoch - minT) / span) * size.width
              : (i / (samples.length - 1)) * size.width);
      final y = size.height - (s.batteryA2.clamp(0, 100) / 100.0) * (size.height - 12) - 6;
      points.add(Offset(x, y));
    }

    final linePath = Path()..moveTo(points.first.dx, points.first.dy);
    for (var i = 1; i < points.length; i++) {
      linePath.lineTo(points[i].dx, points[i].dy);
    }

    canvas.save();
    canvas.clipRect(Rect.fromLTWH(0, 0, size.width * reveal.clamp(0.0, 1.0) + 4, size.height));

    final fillPath = Path.from(linePath)
      ..lineTo(points.last.dx, size.height)
      ..lineTo(points.first.dx, size.height)
      ..close();

    final fillPaint = Paint()
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [lineColor.withValues(alpha: 0.22), lineColor.withValues(alpha: 0.0)],
      ).createShader(Offset.zero & size);
    canvas.drawPath(fillPath, fillPaint);

    canvas.drawPath(
      linePath,
      Paint()
        ..color = lineColor
        ..strokeWidth = 2.2
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );

    canvas.drawCircle(points.last, 4.0, Paint()..color = lineColor);
    canvas.drawCircle(points.last, 1.8, Paint()..color = Colors.white);
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _BatteryChartPainter oldDelegate) =>
      oldDelegate.samples != samples ||
      oldDelegate.reveal != reveal ||
      oldDelegate.lineColor != lineColor;
}
