import 'dart:math' as math;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/health/sport_catalog.dart';
import '../../../domain/models/health_models.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

enum _TrendRange { week7, month30 }

enum _TrendMetric { steps, sleep, hr, spo2, stress, bp, standing }

class _DayBucket {
  const _DayBucket({
    required this.dateKey,
    required this.shortLabel,
    required this.value,
    this.secondaryValue,
  });

  final String dateKey;
  final String shortLabel;
  final double value;
  final double? secondaryValue;
}

/// Weekly (7d) & Monthly (30d) multi-metric health trends card backed 100% by local SQLite telemetry.
class HealthTrendsSection extends StatefulWidget {
  const HealthTrendsSection({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<HealthTrendsSection> createState() => _HealthTrendsSectionState();
}

class _HealthTrendsSectionState extends State<HealthTrendsSection> {
  _TrendRange _range = _TrendRange.week7;
  _TrendMetric _metric = _TrendMetric.steps;

  static String _keyFor(DateTime dt) =>
      '${dt.year.toString().padLeft(4, '0')}${dt.month.toString().padLeft(2, '0')}${dt.day.toString().padLeft(2, '0')}';

  static String _shortDay(DateTime dt, bool isTr, bool isMonth) {
    if (isMonth) return '${dt.day}';
    const trDays = ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz'];
    const enDays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    return (isTr ? trDays : enDays)[dt.weekday - 1];
  }

  List<_DayBucket> _buildBuckets(SolisWatchController c, bool isTr) {
    final days = _range == _TrendRange.week7 ? 7 : 30;
    final now = DateTime.now();
    final dates = List<DateTime>.generate(days, (i) => now.subtract(Duration(days: days - 1 - i)));
    final isMonth = days == 30;

    switch (_metric) {
      case _TrendMetric.steps:
        final byDay = <String, int>{};
        for (final s in c.stepsHourly) {
          byDay[s.dateKey] = (byDay[s.dateKey] ?? 0) + s.steps;
        }
        return [
          for (final d in dates)
            _DayBucket(
              dateKey: _keyFor(d),
              shortLabel: _shortDay(d, isTr, isMonth),
              value: (byDay[_keyFor(d)] ?? 0).toDouble(),
            ),
        ];
      case _TrendMetric.sleep:
        final byDay = <String, SleepNightRecord>{for (final n in c.sleepNights) n.dateKey: n};
        return [
          for (final d in dates)
            _DayBucket(
              dateKey: _keyFor(d),
              shortLabel: _shortDay(d, isTr, isMonth),
              value: ((byDay[_keyFor(d)]?.totalMin ?? 0) / 60.0),
              secondaryValue: ((byDay[_keyFor(d)]?.deepMin ?? 0) / 60.0),
            ),
        ];
      case _TrendMetric.hr:
        final byDay = <String, List<int>>{};
        for (final h in c.hrSamples) {
          byDay.putIfAbsent(h.dateKey, () => []).add(h.bpm);
        }
        return [
          for (final d in dates)
            () {
              final vals = byDay[_keyFor(d)];
              final avg = (vals == null || vals.isEmpty) ? 0.0 : vals.reduce((a, b) => a + b) / vals.length;
              return _DayBucket(dateKey: _keyFor(d), shortLabel: _shortDay(d, isTr, isMonth), value: avg);
            }(),
        ];
      case _TrendMetric.spo2:
        final byDay = <String, List<int>>{};
        for (final o in c.spo2Samples) {
          byDay.putIfAbsent(o.dateKey, () => []).add(o.spo2);
        }
        return [
          for (final d in dates)
            () {
              final vals = byDay[_keyFor(d)];
              final avg = (vals == null || vals.isEmpty) ? 0.0 : vals.reduce((a, b) => a + b) / vals.length;
              return _DayBucket(dateKey: _keyFor(d), shortLabel: _shortDay(d, isTr, isMonth), value: avg);
            }(),
        ];
      case _TrendMetric.stress:
        final byDay = <String, List<int>>{};
        for (final st in c.stressSamples) {
          if (st.stress >= 0) byDay.putIfAbsent(st.dateKey, () => []).add(st.stress);
        }
        return [
          for (final d in dates)
            () {
              final vals = byDay[_keyFor(d)];
              final avg = (vals == null || vals.isEmpty) ? 0.0 : vals.reduce((a, b) => a + b) / vals.length;
              return _DayBucket(dateKey: _keyFor(d), shortLabel: _shortDay(d, isTr, isMonth), value: avg);
            }(),
        ];
      case _TrendMetric.bp:
        final byDay = <String, List<BpSampleRecord>>{};
        for (final bp in c.bpSamples) {
          byDay.putIfAbsent(bp.dateKey, () => []).add(bp);
        }
        return [
          for (final d in dates)
            () {
              final vals = byDay[_keyFor(d)];
              if (vals == null || vals.isEmpty) {
                return _DayBucket(dateKey: _keyFor(d), shortLabel: _shortDay(d, isTr, isMonth), value: 0);
              }
              final sys = vals.map((e) => e.systolic).reduce((a, b) => a + b) / vals.length;
              final dia = vals.map((e) => e.diastolic).reduce((a, b) => a + b) / vals.length;
              return _DayBucket(
                dateKey: _keyFor(d),
                shortLabel: _shortDay(d, isTr, isMonth),
                value: sys,
                secondaryValue: dia,
              );
            }(),
        ];
      case _TrendMetric.standing:
        final byDay = <String, Set<int>>{};
        for (final st in c.standingSamples) {
          byDay.putIfAbsent(st.dateKey, () => <int>{}).add(st.startMinute ~/ 60);
        }
        return [
          for (final d in dates)
            _DayBucket(
              dateKey: _keyFor(d),
              shortLabel: _shortDay(d, isTr, isMonth),
              value: (byDay[_keyFor(d)]?.length ?? 0).toDouble(),
            ),
        ];
    }
  }

  Color _accentFor(_TrendMetric m) => switch (m) {
        _TrendMetric.steps => SolisColors.signalEmerald,
        _TrendMetric.sleep => SolisColors.steelBlue,
        _TrendMetric.hr => SolisColors.vermilionBright,
        _TrendMetric.spo2 => SolisColors.steelIce,
        _TrendMetric.stress => SolisColors.signalAmber,
        _TrendMetric.bp => SolisColors.signalCrimson,
        _TrendMetric.standing => SolisColors.signalEmerald,
      };

  String _unitFor(_TrendMetric m, bool isTr) => switch (m) {
        _TrendMetric.steps => isTr ? 'adım' : 'steps',
        _TrendMetric.sleep => isTr ? 'sa' : 'hr',
        _TrendMetric.hr => 'BPM',
        _TrendMetric.spo2 => '%',
        _TrendMetric.stress => '/100',
        _TrendMetric.bp => 'mmHg',
        _TrendMetric.standing => isTr ? 'saat' : 'hrs',
      };

  String _labelFor(_TrendMetric m, bool isTr) => switch (m) {
        _TrendMetric.steps => isTr ? 'Adım' : 'Steps',
        _TrendMetric.sleep => isTr ? 'Uyku' : 'Sleep',
        _TrendMetric.hr => isTr ? 'Nabız' : 'HR',
        _TrendMetric.spo2 => 'SpO2',
        _TrendMetric.stress => isTr ? 'Stres' : 'Stress',
        _TrendMetric.bp => isTr ? 'Tansiyon' : 'BP',
        _TrendMetric.standing => isTr ? 'Ayakta' : 'Stand',
      };

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final isTr = c.s.isTr;
    final buckets = _buildBuckets(c, isTr);
    final nonZero = buckets.where((b) => b.value > 0).toList();
    final avg = nonZero.isEmpty ? 0.0 : nonZero.map((b) => b.value).reduce((a, b) => a + b) / nonZero.length;
    final peak = nonZero.isEmpty ? 0.0 : nonZero.map((b) => b.value).reduce(math.max);
    final total = nonZero.isEmpty ? 0.0 : nonZero.map((b) => b.value).reduce((a, b) => a + b);
    final accent = _accentFor(_metric);
    final unit = _unitFor(_metric, isTr);
    final fmt = (double v) => _metric == _TrendMetric.sleep ? v.toStringAsFixed(1) : v.round().toString();

    return SolisGlassCard(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  isTr ? 'Haftalık & Aylık Trendler' : 'Weekly & Monthly Trends',
                  style: const TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700, color: SolisColors.inkPrimary),
                ),
              ),
              Container(
                padding: const EdgeInsets.all(3),
                decoration: BoxDecoration(
                  color: SolisColors.surfaceShell,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: SolisColors.border),
                ),
                child: Row(
                  children: [
                    _RangePill(
                      label: isTr ? '7 Gün' : '7D',
                      selected: _range == _TrendRange.week7,
                      onTap: () => setState(() => _range = _TrendRange.week7),
                    ),
                    _RangePill(
                      label: isTr ? '30 Gün' : '30D',
                      selected: _range == _TrendRange.month30,
                      onTap: () => setState(() => _range = _TrendRange.month30),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          SizedBox(
            height: 32,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: _TrendMetric.values.length,
              separatorBuilder: (_, _) => const SizedBox(width: 6),
              itemBuilder: (_, idx) {
                final m = _TrendMetric.values[idx];
                final sel = m == _metric;
                return SolisBouncyTap(
                  onTap: () => setState(() => _metric = m),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 11),
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: sel ? _accentFor(m).withValues(alpha: 0.18) : SolisColors.surfaceElevated,
                      borderRadius: BorderRadius.circular(9),
                      border: Border.all(color: sel ? _accentFor(m) : SolisColors.border),
                    ),
                    child: Text(
                      _labelFor(m, isTr),
                      style: TextStyle(
                        fontSize: 11.5,
                        fontWeight: FontWeight.w700,
                        color: sel ? SolisColors.inkPrimary : SolisColors.inkSecondary,
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              _TrendStat(
                label: isTr ? 'ORTALAMA' : 'AVERAGE',
                value: nonZero.isEmpty ? '—' : '${fmt(avg)} $unit',
                color: accent,
              ),
              _TrendStat(
                label: isTr ? 'ZİRVE' : 'PEAK',
                value: nonZero.isEmpty ? '—' : '${fmt(peak)} $unit',
                color: SolisColors.inkPrimary,
              ),
              if (_metric == _TrendMetric.steps || _metric == _TrendMetric.standing)
                _TrendStat(
                  label: isTr ? 'TOPLAM' : 'TOTAL',
                  value: nonZero.isEmpty ? '—' : '${fmt(total)} $unit',
                  color: SolisColors.inkSecondary,
                ),
            ],
          ),
          const SizedBox(height: 14),
          SizedBox(
            height: 132,
            width: double.infinity,
            child: nonZero.isEmpty
                ? Center(
                    child: Text(
                      isTr ? 'Bu dönem için henüz kayıt yok' : 'No records in this period yet',
                      style: const TextStyle(fontSize: 12.5, color: SolisColors.inkMuted),
                    ),
                  )
                : CustomPaint(
                    painter: _PeriodBarChartPainter(
                      buckets: buckets,
                      accent: accent,
                      isMonthly: _range == _TrendRange.month30,
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _RangePill extends StatelessWidget {
  const _RangePill({required this.label, required this.selected, required this.onTap});

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(
          color: selected ? SolisColors.vermilion : Colors.transparent,
          borderRadius: BorderRadius.circular(7),
        ),
        child: Text(
          label,
          style: SolisTheme.mono(
            size: 10.5,
            weight: FontWeight.w700,
            color: selected ? Colors.white : SolisColors.inkSecondary,
          ),
        ),
      ),
    );
  }
}

class _TrendStat extends StatelessWidget {
  const _TrendStat({required this.label, required this.value, required this.color});

  final String label;
  final String value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: SolisTheme.mono(size: 9.5, color: SolisColors.inkMuted, letterSpacing: 0.7)),
          const SizedBox(height: 3),
          Text(value, style: SolisTheme.mono(size: 13.5, weight: FontWeight.w800, color: color)),
        ],
      ),
    );
  }
}

class _PeriodBarChartPainter extends CustomPainter {
  const _PeriodBarChartPainter({
    required this.buckets,
    required this.accent,
    required this.isMonthly,
  });

  final List<_DayBucket> buckets;
  final Color accent;
  final bool isMonthly;

  @override
  void paint(Canvas canvas, Size size) {
    if (buckets.isEmpty) return;
    final chartH = size.height - 20;
    final maxVal = buckets.map((b) => b.value).fold<double>(1.0, math.max);

    final guidePaint = Paint()
      ..color = SolisColors.separator.withValues(alpha: 0.55)
      ..strokeWidth = 0.7;
    canvas.drawLine(Offset(0, chartH * 0.5), Offset(size.width, chartH * 0.5), guidePaint);
    canvas.drawLine(Offset(0, chartH), Offset(size.width, chartH), guidePaint);

    final slotW = size.width / buckets.length;
    final barW = (slotW * (isMonthly ? 0.62 : 0.44)).clamp(3.0, 22.0);
    final activePaint = Paint()..color = accent;
    final emptyPaint = Paint()..color = SolisColors.surfaceHighest.withValues(alpha: 0.45);
    final secPaint = Paint()..color = Colors.white.withValues(alpha: 0.35);

    for (var i = 0; i < buckets.length; i++) {
      final b = buckets[i];
      final cx = slotW * i + slotW / 2;
      final left = cx - barW / 2;
      if (b.value <= 0) {
        canvas.drawRRect(
          RRect.fromRectAndRadius(Rect.fromLTWH(left, chartH - 3, barW, 3), const Radius.circular(2)),
          emptyPaint,
        );
      } else {
        final h = ((b.value / maxVal) * (chartH - 8)).clamp(5.0, chartH - 4);
        canvas.drawRRect(
          RRect.fromRectAndRadius(Rect.fromLTWH(left, chartH - h, barW, h), Radius.circular(isMonthly ? 2.5 : 5)),
          activePaint,
        );
        if (b.secondaryValue != null && b.secondaryValue! > 0) {
          final sh = ((b.secondaryValue! / maxVal) * (chartH - 8)).clamp(3.0, h);
          canvas.drawRRect(
            RRect.fromRectAndRadius(Rect.fromLTWH(left, chartH - sh, barW, sh), Radius.circular(isMonthly ? 2.0 : 4)),
            secPaint,
          );
        }
      }

      final showLabel = !isMonthly || i == 0 || i == buckets.length - 1 || i % 5 == 0;
      if (showLabel) {
        final tp = TextPainter(
          text: TextSpan(
            text: b.shortLabel,
            style: const TextStyle(color: SolisColors.inkMuted, fontSize: 9.5, fontFamily: SolisTheme.monoFamily),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(canvas, Offset(cx - tp.width / 2, chartH + 5));
      }
    }
  }

  @override
  bool shouldRepaint(covariant _PeriodBarChartPainter oldDelegate) => true;
}

/// Standing Hours Card (`0x3F 01 02` synced standing hours).
class StandingHoursCard extends StatelessWidget {
  const StandingHoursCard({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  Widget build(BuildContext context) {
    final isTr = controller.s.isTr;
    final todayKey = SolisWatchController.todayDateKey();
    final activeHours = <int>{
      for (final s in controller.standingSamples)
        if (s.dateKey == todayKey) s.startMinute ~/ 60,
    };
    final count = activeHours.length;
    const goal = 12;

    return SolisGlassCard(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(CupertinoIcons.person_fill, size: 16, color: SolisColors.signalEmerald),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  isTr ? 'Ayakta Kalma Saatleri (3F 01 02)' : 'Standing Hours (3F 01 02)',
                  style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: SolisColors.inkPrimary),
                ),
              ),
              Text(
                '$count / $goal ${isTr ? "saat" : "hrs"}',
                style: SolisTheme.mono(size: 13, weight: FontWeight.w800, color: SolisColors.signalEmerald),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: List.generate(24, (hour) {
              final hit = activeHours.contains(hour);
              return Expanded(
                child: Container(
                  height: hit ? 22 : 10,
                  margin: const EdgeInsets.symmetric(horizontal: 1.5),
                  decoration: BoxDecoration(
                    color: hit ? SolisColors.signalEmerald : SolisColors.surfaceHighest.withValues(alpha: 0.5),
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
              );
            }),
          ),
          const SizedBox(height: 6),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('00:00', style: SolisTheme.mono(size: 9.5, color: SolisColors.inkMuted)),
              Text('06:00', style: SolisTheme.mono(size: 9.5, color: SolisColors.inkMuted)),
              Text('12:00', style: SolisTheme.mono(size: 9.5, color: SolisColors.inkMuted)),
              Text('18:00', style: SolisTheme.mono(size: 9.5, color: SolisColors.inkMuted)),
              Text('23:00', style: SolisTheme.mono(size: 9.5, color: SolisColors.inkMuted)),
            ],
          ),
        ],
      ),
    );
  }
}

/// Weight & BMI Tracking Card + Log Modal (auto-syncs weight to watch `0xA9` body profile).
class WeightBmiCard extends StatelessWidget {
  const WeightBmiCard({super.key, required this.controller});

  final SolisWatchController controller;

  static (String label, Color color) _bmiCategory(double bmi, bool isTr) {
    if (bmi <= 0) return ('—', SolisColors.inkMuted);
    if (bmi < 18.5) return (isTr ? 'Zayıf' : 'Underweight', SolisColors.steelIce);
    if (bmi < 25.0) return (isTr ? 'Normal' : 'Normal', SolisColors.signalEmerald);
    if (bmi < 30.0) return (isTr ? 'Fazla Kilolu' : 'Overweight', SolisColors.signalAmber);
    return (isTr ? 'Obez' : 'Obese', SolisColors.signalCrimson);
  }

  Future<void> _showWeightSheet(BuildContext context) async {
    final isTr = controller.s.isTr;
    final weightCtrl = TextEditingController(text: controller.currentWeightKg.toStringAsFixed(1));
    final noteCtrl = TextEditingController();
    var syncWatch = controller.isConnected;

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) => Padding(
          padding: EdgeInsets.only(bottom: MediaQuery.of(ctx).viewInsets.bottom),
          child: SolisGlassSheetFrame(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  isTr ? 'Kilo & VKİ Kaydet' : 'Log Weight & BMI',
                  style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: weightCtrl,
                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                        style: SolisTheme.mono(size: 18, weight: FontWeight.w700),
                        decoration: InputDecoration(
                          labelText: isTr ? 'Kilo (kg)' : 'Weight (kg)',
                          filled: true,
                          fillColor: SolisColors.surfaceElevated,
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextField(
                        controller: noteCtrl,
                        style: const TextStyle(fontSize: 14),
                        decoration: InputDecoration(
                          labelText: isTr ? 'Not (opsiyonel)' : 'Note (optional)',
                          filled: true,
                          fillColor: SolisColors.surfaceElevated,
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
                        ),
                      ),
                    ),
                  ],
                ),
                if (controller.isConnected) ...[
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          isTr ? 'Saat vücut profilini de güncelle (0xA9)' : 'Also update watch body profile (0xA9)',
                          style: const TextStyle(fontSize: 12.5, color: SolisColors.inkSecondary),
                        ),
                      ),
                      CupertinoSwitch(
                        value: syncWatch,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => setSheet(() => syncWatch = v),
                      ),
                    ],
                  ),
                ],
                const SizedBox(height: 14),
                SolisPrimaryButton(
                  label: isTr ? 'Kaydet' : 'Save Weight',
                  icon: CupertinoIcons.checkmark,
                  onPressed: () async {
                    final parsed = double.tryParse(weightCtrl.text.replaceAll(',', '.').trim());
                    if (parsed == null || parsed < 25 || parsed > 250) return;
                    Navigator.pop(ctx);
                    await controller.addWeightSample(parsed, note: noteCtrl.text, syncToWatch: syncWatch);
                  },
                ),
                if (controller.weightSamples.isNotEmpty) ...[
                  const SizedBox(height: 14),
                  Text(
                    isTr ? 'SON KAYITLAR' : 'RECENT LOGS',
                    style: SolisTheme.mono(size: 10, color: SolisColors.inkMuted, letterSpacing: 0.9),
                  ),
                  const SizedBox(height: 6),
                  SizedBox(
                    height: math.min(180, controller.weightSamples.length * 44.0),
                    child: ListView.builder(
                      itemCount: math.min(10, controller.weightSamples.length),
                      itemBuilder: (_, i) {
                        final item = controller.weightSamples[i];
                        final dt = item.dateTime;
                        final dStr = '${dt.day.toString().padLeft(2, '0')}.${dt.month.toString().padLeft(2, '0')}.${dt.year}';
                        return ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          title: Text(
                            '${item.weightKg.toStringAsFixed(1)} kg  ·  VKİ ${item.computeBmi(controller.healthPrefs.heightCm).toStringAsFixed(1)}',
                            style: SolisTheme.mono(size: 13, weight: FontWeight.w700),
                          ),
                          subtitle: Text(
                            item.note.isNotEmpty ? '$dStr · ${item.note}' : dStr,
                            style: const TextStyle(fontSize: 11.5, color: SolisColors.inkMuted),
                          ),
                          trailing: IconButton(
                            icon: const Icon(CupertinoIcons.trash, size: 16, color: SolisColors.signalCrimson),
                            onPressed: () async {
                              await controller.deleteWeightSample(item.id);
                              setSheet(() {});
                            },
                          ),
                        );
                      },
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isTr = controller.s.isTr;
    final kg = controller.currentWeightKg;
    final bmi = controller.currentBmi;
    final (catLabel, catColor) = _bmiCategory(bmi, isTr);
    final samples = controller.weightSamples;
    final delta = samples.length >= 2 ? samples[0].weightKg - samples[1].weightKg : null;

    return SolisGlassCard(
      padding: const EdgeInsets.all(16),
      onTap: () => _showWeightSheet(context),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(CupertinoIcons.gauge, size: 16, color: SolisColors.steelIce),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  isTr ? 'Kilo & VKİ Takibi' : 'Weight & BMI',
                  style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: SolisColors.surfaceElevated,
                  borderRadius: BorderRadius.circular(999),
                  border: Border.all(color: SolisColors.borderStrong),
                ),
                child: Text(
                  isTr ? '+ Kayıt Ekle' : '+ Log',
                  style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: SolisColors.vermilionBright),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(kg.toStringAsFixed(1), style: SolisTheme.mono(size: 30, weight: FontWeight.w800, height: 1.0)),
              const SizedBox(width: 5),
              Text('kg', style: SolisTheme.mono(size: 13, color: SolisColors.inkSecondary)),
              const SizedBox(width: 14),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                decoration: BoxDecoration(
                  color: catColor.withValues(alpha: 0.16),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: catColor.withValues(alpha: 0.5)),
                ),
                child: Text(
                  'VKİ ${bmi.toStringAsFixed(1)} · $catLabel',
                  style: SolisTheme.mono(size: 11, weight: FontWeight.w700, color: catColor),
                ),
              ),
              const Spacer(),
              if (delta != null)
                Text(
                  '${delta >= 0 ? '+' : ''}${delta.toStringAsFixed(1)} kg',
                  style: SolisTheme.mono(
                    size: 11.5,
                    color: delta <= 0 ? SolisColors.signalEmerald : SolisColors.signalAmber,
                  ),
                ),
            ],
          ),
          if (samples.length >= 2) ...[
            const SizedBox(height: 12),
            SizedBox(
              height: 46,
              width: double.infinity,
              child: CustomPaint(
                painter: _WeightSparklinePainter(samples: samples.reversed.toList()),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _WeightSparklinePainter extends CustomPainter {
  const _WeightSparklinePainter({required this.samples});

  final List<WeightSampleRecord> samples;

  @override
  void paint(Canvas canvas, Size size) {
    if (samples.length < 2) return;
    final minW = samples.map((e) => e.weightKg).reduce(math.min);
    final maxW = samples.map((e) => e.weightKg).reduce(math.max);
    final span = (maxW - minW).abs().clamp(1.0, double.infinity);

    final path = Path();
    for (var i = 0; i < samples.length; i++) {
      final x = size.width * i / (samples.length - 1);
      final y = size.height - 6 - ((samples[i].weightKg - minW) / span) * (size.height - 12);
      if (i == 0) {
        path.moveTo(x, y);
      } else {
        path.lineTo(x, y);
      }
    }
    canvas.drawPath(
      path,
      Paint()
        ..color = SolisColors.steelIce
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.2
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(covariant _WeightSparklinePainter oldDelegate) => oldDelegate.samples.length != samples.length;
}

/// Watch Display Sports List Customizer (`FD 77 AA` read + `FD 55` reorder/write).
Future<void> showDisplaySportsEditorSheet(BuildContext context, SolisWatchController controller) async {
  final isTr = controller.s.isTr;
  if (controller.displaySportIds.isEmpty && controller.isConnected) {
    await controller.fetchWatchDisplaySports();
  }
  final initial = controller.displaySportIds.isNotEmpty
      ? List<int>.from(controller.displaySportIds)
      : [1, 2, 3, 5, 6, 7, 11, 13, 14, 21];
  var selectedIds = List<int>.from(initial);

  if (!context.mounted) return;
  await showModalBottomSheet<void>(
    context: context,
    useRootNavigator: true,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setSheet) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.80,
        maxChildSize: 0.92,
        builder: (ctx, _) => SolisGlassSheetFrame(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      isTr ? 'Saat Spor Menüsünü Düzenle (FD 77 / FD 55)' : 'Customize Watch Sport Menu',
                      style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
                    ),
                  ),
                  Text(
                    '${selectedIds.length} ${isTr ? "seçili" : "selected"}',
                    style: SolisTheme.mono(size: 11.5, color: SolisColors.vermilionBright),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Text(
                isTr
                    ? 'Saatin spor menüsünde görünecek sporları sürükleyip sırala veya alttan ekle/çıkar.'
                    : 'Drag to reorder or add/remove sports displayed on your watch.',
                style: const TextStyle(fontSize: 12, color: SolisColors.inkSecondary),
              ),
              const SizedBox(height: 12),
              Expanded(
                child: ReorderableListView.builder(
                  itemCount: selectedIds.length,
                  onReorder: (oldIndex, newIndex) {
                    setSheet(() {
                      if (newIndex > oldIndex) newIndex -= 1;
                      final moved = selectedIds.removeAt(oldIndex);
                      selectedIds.insert(newIndex, moved);
                    });
                  },
                  itemBuilder: (_, i) {
                    final id = selectedIds[i];
                    final sport = SportCatalog.resolve(id);
                    return ListTile(
                      key: ValueKey('disp_sport_$id'),
                      dense: true,
                      leading: const Icon(CupertinoIcons.bars, size: 17, color: SolisColors.inkMuted),
                      title: Text(sport.label(isTr), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                      subtitle: Text('ID #$id', style: SolisTheme.mono(size: 10.5, color: SolisColors.inkMuted)),
                      trailing: IconButton(
                        icon: const Icon(CupertinoIcons.minus_circle, size: 18, color: SolisColors.signalCrimson),
                        onPressed: selectedIds.length > 4
                            ? () => setSheet(() => selectedIds.removeAt(i))
                            : null,
                      ),
                    );
                  },
                ),
              ),
              const SizedBox(height: 8),
              SizedBox(
                height: 36,
                child: ListView(
                  scrollDirection: Axis.horizontal,
                  children: SportCatalog.all.where((s) => !selectedIds.contains(s.id)).take(24).map((sp) {
                    return Padding(
                      padding: const EdgeInsets.only(right: 6),
                      child: ActionChip(
                        backgroundColor: SolisColors.surfaceElevated,
                        label: Text('+ ${sp.label(isTr)}', style: const TextStyle(fontSize: 11.5)),
                        onPressed: () => setSheet(() => selectedIds.add(sp.id)),
                      ),
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 12),
              SolisPrimaryButton(
                label: isTr ? 'Saate Gönder (FD 55)' : 'Save to Watch (FD 55)',
                icon: CupertinoIcons.checkmark,
                onPressed: () async {
                  Navigator.pop(ctx);
                  await controller.saveWatchDisplaySports(selectedIds);
                },
              ),
            ],
          ),
        ),
      ),
    ),
  );
}
