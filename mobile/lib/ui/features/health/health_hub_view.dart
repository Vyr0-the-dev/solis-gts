import 'dart:math' as math;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/health/sport_catalog.dart';
import '../../../domain/models/health_models.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import 'health_charts.dart';
import 'health_trends_and_weight.dart';

/// SOLIS Health Hub (`Sağlık`) — Apple Health dark editorial architecture with
/// 100% live WA22GTSA biometrics, Sleep + REM hypnograms, 100+ Sports & Health Connect.
class HealthHubView extends StatefulWidget {
  const HealthHubView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<HealthHubView> createState() => _HealthHubViewState();
}

class _HealthHubViewState extends State<HealthHubView> {
  int _tab = 0; // 0: Biyometri, 1: Uyku, 2: Spor
  int _sleepIndex = 0;
  String? _expandedWorkoutId;

  String _formatDateKey(String key) {
    if (key.length != 8) return key;
    return '${key.substring(6, 8)}.${key.substring(4, 6)}.${key.substring(0, 4)}';
  }

  String _formatMinutes(int totalMin, bool isTr) {
    final h = totalMin ~/ 60;
    final m = totalMin % 60;
    if (h <= 0) return isTr ? '${m}dk' : '${m}m';
    return isTr ? '${h}s ${m}dk' : '${h}h ${m}m';
  }

  String _formatDurationSec(int sec) {
    final h = sec ~/ 3600;
    final m = (sec % 3600) ~/ 60;
    final s = sec % 60;
    if (h > 0) {
      return '${h.toString().padLeft(2, '0')}:${m.toString().padLeft(2, '0')}:${s.toString().padLeft(2, '0')}';
    }
    return '${m.toString().padLeft(2, '0')}:${s.toString().padLeft(2, '0')}';
  }

  String _syncStageLabel(String stage, bool isTr) => switch (stage) {
        'steps' => isTr ? 'Adımlar eşitleniyor…' : 'Syncing steps…',
        'heart_rate' => isTr ? '24 saat nabız okunuyor…' : 'Syncing 24h heart rate…',
        'sleep' => isTr ? 'Uyku ve REM çözümleniyor…' : 'Decoding sleep & REM…',
        'spo2' => isTr ? 'Kan oksijeni okunuyor…' : 'Syncing SpO2…',
        'stress' => isTr ? 'Stres verisi okunuyor…' : 'Syncing stress…',
        'blood_pressure' => isTr ? 'Tansiyon kayıtları okunuyor…' : 'Syncing blood pressure…',
        'breathe' => isTr ? 'Solunum verisi okunuyor…' : 'Syncing breathe rate…',
        'standing' => isTr ? 'Ayakta kalma saatleri okunuyor…' : 'Syncing standing hours…',
        'workouts' => isTr ? 'Antrenman geçmişi okunuyor…' : 'Syncing workouts…',
        _ => isTr ? 'Saatten eşitleniyor…' : 'Syncing from watch…',
      };

  Future<void> _showAutoMeasureScheduleSheet(BuildContext context, {required bool isSpo2}) async {
    final c = widget.controller;
    final isTr = c.s.isTr;
    final hp = c.healthPrefs;
    var enabled = isSpo2 ? hp.autoSpo2Enabled : hp.autoStressEnabled;
    var interval = isSpo2 ? hp.spo2IntervalMin : hp.stressIntervalMin;
    var periodEnabled = isSpo2 ? hp.spo2PeriodEnabled : hp.stressPeriodEnabled;
    var fromHour = isSpo2 ? hp.spo2FromHour : hp.stressFromHour;
    var toHour = isSpo2 ? hp.spo2ToHour : hp.stressToHour;

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) => SolisGlassSheetFrame(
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
              const SizedBox(height: 14),
              Text(
                isSpo2
                    ? (isTr ? 'SpO2 Otomatik Ölçüm Planı' : 'SpO2 Auto Schedule')
                    : (isTr ? 'Stres Otomatik Ölçüm Planı' : 'Stress Auto Schedule'),
                style: Theme.of(ctx).textTheme.titleLarge,
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      isTr ? 'Periyodik Ölçüm' : 'Periodic Measurement',
                      style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14.5),
                    ),
                  ),
                  CupertinoSwitch(
                    value: enabled,
                    activeTrackColor: SolisColors.vermilion,
                    onChanged: (v) => setSheet(() => enabled = v),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Text(
                isTr ? 'Ölçüm Aralığı' : 'Interval',
                style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
              ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                children: [10, 20, 30, 60].map((m) {
                  return ChoiceChip(
                    label: Text('$m ${isTr ? "dk" : "m"}'),
                    selected: interval == m,
                    onSelected: (_) => setSheet(() => interval = m),
                  );
                }).toList(),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      isTr ? 'Aktif Saat Penceresi (${isSpo2 ? "34 04" : "44 04"})' : 'Active Time Window',
                      style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14),
                    ),
                  ),
                  CupertinoSwitch(
                    value: periodEnabled,
                    activeTrackColor: SolisColors.vermilion,
                    onChanged: (v) => setSheet(() => periodEnabled = v),
                  ),
                ],
              ),
              if (periodEnabled) ...[
                const SizedBox(height: 8),
                Text(
                  '${fromHour.toString().padLeft(2, "0")}:00  →  ${toHour.toString().padLeft(2, "0")}:00',
                  style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 15, fontWeight: FontWeight.w600),
                ),
                RangeSlider(
                  values: RangeValues(fromHour.toDouble(), toHour.toDouble().clamp(fromHour.toDouble() + 1, 23)),
                  min: 0,
                  max: 23,
                  divisions: 23,
                  activeColor: SolisColors.vermilion,
                  onChanged: (r) => setSheet(() {
                    fromHour = r.start.round();
                    toHour = r.end.round().clamp(fromHour + 1, 23);
                  }),
                ),
              ],
              const SizedBox(height: 12),
              SolisPrimaryButton(
                label: isTr ? 'Saate Kaydet' : 'Save to Watch',
                icon: CupertinoIcons.checkmark,
                onPressed: () async {
                  Navigator.pop(ctx);
                  if (isSpo2) {
                    await c.saveSpo2Schedule(
                      enabled: enabled,
                      intervalMinutes: interval,
                      periodEnabled: periodEnabled,
                      fromHour: fromHour,
                      toHour: toHour,
                    );
                  } else {
                    await c.saveStressSchedule(
                      enabled: enabled,
                      intervalMinutes: interval,
                      periodEnabled: periodEnabled,
                      fromHour: fromHour,
                      toHour: toHour,
                    );
                  }
                },
              ),
              if (!isSpo2 && c.isConnected) ...[
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: TextButton.icon(
                    onPressed: () async {
                      Navigator.pop(ctx);
                      await c.deleteWatchStressHistory();
                    },
                    icon: const Icon(CupertinoIcons.trash, size: 15, color: SolisColors.signalCrimson),
                    label: Text(
                      isTr ? 'Saatteki Stres Geçmişini Temizle (44 0C)' : 'Clear Watch Stress History (44 0C)',
                      style: const TextStyle(color: SolisColors.signalCrimson, fontSize: 13),
                    ),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _showHrAlertsSheet(BuildContext context) async {
    final c = widget.controller;
    final isTr = c.s.isTr;
    var enabled = c.healthPrefs.hrAlertsEnabled;
    var minBpm = c.healthPrefs.hrMinBpm.toDouble();
    var maxBpm = c.healthPrefs.hrMaxBpm.toDouble();
    var stepGoal = c.healthPrefs.stepGoal.toDouble();

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) => SolisGlassSheetFrame(
          padding: EdgeInsets.fromLTRB(
            20,
            12,
            20,
            MediaQuery.of(ctx).viewInsets.bottom + 24,
          ),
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
              const SizedBox(height: 16),
              Text(
                isTr ? 'Nabız Alarmı & Günlük Hedef' : 'Heart Rate Alerts & Goal',
                style: Theme.of(ctx).textTheme.titleLarge,
              ),
              const SizedBox(height: 14),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                decoration: BoxDecoration(
                  color: SolisColors.surfaceElevated,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            isTr ? 'Yüksek / Düşük Nabız Uyarısı' : 'High / Low HR Alert',
                            style: const TextStyle(
                              color: SolisColors.inkPrimary,
                              fontSize: 14.5,
                              fontWeight: FontWeight.w500,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            isTr
                                ? 'Eşik aşılınca saat titreşimle uyarır'
                                : 'Watch vibrates when thresholds are exceeded',
                            style: const TextStyle(
                              fontSize: 12,
                              color: SolisColors.inkSecondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                    CupertinoSwitch(
                      value: enabled,
                      activeTrackColor: SolisColors.vermilion,
                      onChanged: (v) => setSheet(() => enabled = v),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Text(
                    isTr ? 'Üst Nabız Sınırı' : 'Max HR Alert',
                    style: const TextStyle(fontSize: 13.5, color: SolisColors.inkSecondary),
                  ),
                  const Spacer(),
                  Text(
                    '${maxBpm.round()} BPM',
                    style: const TextStyle(
                      color: SolisColors.appleRed,
                      fontWeight: FontWeight.w600,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                ],
              ),
              Slider(
                value: maxBpm.clamp(110, 190),
                min: 110,
                max: 190,
                divisions: 16,
                activeColor: SolisColors.appleRed,
                onChanged: (v) => setSheet(() => maxBpm = v),
              ),
              Row(
                children: [
                  Text(
                    isTr ? 'Alt Nabız Sınırı' : 'Min HR Alert',
                    style: const TextStyle(fontSize: 13.5, color: SolisColors.inkSecondary),
                  ),
                  const Spacer(),
                  Text(
                    '${minBpm.round()} BPM',
                    style: const TextStyle(
                      color: SolisColors.appleSky,
                      fontWeight: FontWeight.w600,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                ],
              ),
              Slider(
                value: minBpm.clamp(40, 80),
                min: 40,
                max: 80,
                divisions: 8,
                activeColor: SolisColors.appleSky,
                onChanged: (v) => setSheet(() => minBpm = v),
              ),
              Row(
                children: [
                  Text(
                    isTr ? 'Günlük Adım Hedefi' : 'Daily Step Goal',
                    style: const TextStyle(fontSize: 13.5, color: SolisColors.inkSecondary),
                  ),
                  const Spacer(),
                  Text(
                    '${stepGoal.round()}',
                    style: const TextStyle(
                      color: SolisColors.appleGreen,
                      fontWeight: FontWeight.w600,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                ],
              ),
              Slider(
                value: stepGoal.clamp(2000, 20000),
                min: 2000,
                max: 20000,
                divisions: 18,
                activeColor: SolisColors.appleGreen,
                onChanged: (v) => setSheet(() => stepGoal = v),
              ),
              const SizedBox(height: 12),
              SolisPrimaryButton(
                label: isTr ? 'Saate Kaydet' : 'Save to Watch',
                icon: CupertinoIcons.checkmark,
                onPressed: () async {
                  Navigator.pop(ctx);
                  await c.saveHeartRateAlerts(
                    enabled: enabled,
                    minBpm: minBpm.round(),
                    maxBpm: maxBpm.round(),
                    stepGoal: stepGoal.round(),
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _showSportPickerSheet(BuildContext context) async {
    final c = widget.controller;
    final isTr = c.s.isTr;
    var query = '';
    SportCategory? selectedCat;

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) {
          final filtered = SportCatalog.all.where((sport) {
            if (selectedCat != null && sport.category != selectedCat) return false;
            if (query.isEmpty) return true;
            final q = query.toLowerCase();
            return sport.trName.toLowerCase().contains(q) ||
                sport.enName.toLowerCase().contains(q);
          }).toList();

          return DraggableScrollableSheet(
            expand: false,
            initialChildSize: 0.78,
            maxChildSize: 0.92,
            minChildSize: 0.50,
            builder: (ctx, scrollController) => SolisGlassSheetFrame(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 18),
              child: Column(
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
                  const SizedBox(height: 14),
                  Text(
                    isTr
                        ? 'Spor Modları (${SportCatalog.all.length})'
                        : 'Sport Modes (${SportCatalog.all.length})',
                    style: Theme.of(ctx).textTheme.titleLarge,
                  ),
                  const SizedBox(height: 12),
                  Container(
                    height: 40,
                    decoration: BoxDecoration(
                      color: SolisColors.surfaceElevated,
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: TextField(
                      onChanged: (v) => setSheet(() => query = v.trim()),
                      style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14),
                      decoration: InputDecoration(
                        hintText: isTr ? 'Spor ara (Koşu, Tenis, Yoga…)' : 'Search sport…',
                        hintStyle: const TextStyle(color: SolisColors.inkMuted, fontSize: 14),
                        prefixIcon: const Icon(
                          CupertinoIcons.search,
                          size: 17,
                          color: SolisColors.inkSecondary,
                        ),
                        border: InputBorder.none,
                        contentPadding: const EdgeInsets.symmetric(vertical: 10),
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  SizedBox(
                    height: 32,
                    child: ListView(
                      scrollDirection: Axis.horizontal,
                      children: [
                        _AppleCategoryPill(
                          label: isTr ? 'Tümü' : 'All',
                          selected: selectedCat == null,
                          onTap: () => setSheet(() => selectedCat = null),
                        ),
                        const SizedBox(width: 8),
                        for (final cat in SportCategory.values) ...[
                          _AppleCategoryPill(
                            label: SportCatalog.categoryLabel(cat, isTr),
                            selected: selectedCat == cat,
                            onTap: () => setSheet(() => selectedCat = cat),
                          ),
                          const SizedBox(width: 8),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                  Expanded(
                    child: ListView.separated(
                      controller: scrollController,
                      itemCount: filtered.length,
                      separatorBuilder: (_, _) => const Divider(
                        height: 0.5,
                        thickness: 0.5,
                        indent: 48,
                        color: SolisColors.separator,
                      ),
                      itemBuilder: (ctx, i) {
                        final sport = filtered[i];
                        return Padding(
                          padding: const EdgeInsets.symmetric(vertical: 10),
                          child: Row(
                            children: [
                              IosIconBadge(
                                icon: sport.icon,
                                color: SolisColors.vermilion,
                                size: 34,
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      sport.label(isTr),
                                      style: const TextStyle(
                                        color: SolisColors.inkPrimary,
                                        fontSize: 15,
                                        fontWeight: FontWeight.w500,
                                      ),
                                    ),
                                    Text(
                                      SportCatalog.categoryLabel(sport.category, isTr),
                                      style: const TextStyle(
                                        fontSize: 12,
                                        color: SolisColors.inkSecondary,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              SolisBouncyTap(
                                pressedScale: 0.94,
                                onTap: c.isConnected
                                    ? () async {
                                        Navigator.pop(ctx);
                                        await c.startWatchWorkout(sport.id);
                                      }
                                    : null,
                                child: Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 14,
                                    vertical: 7,
                                  ),
                                  decoration: BoxDecoration(
                                    color: c.isConnected
                                        ? SolisColors.vermilion
                                        : SolisColors.surfaceElevated,
                                    borderRadius: BorderRadius.circular(999),
                                  ),
                                  child: Text(
                                    isTr ? 'Başlat' : 'Start',
                                    style: TextStyle(
                                      color: c.isConnected
                                          ? Colors.white
                                          : SolisColors.inkMuted,
                                      fontSize: 12.5,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                ),
                              ),
                            ],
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
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final c = widget.controller;
        final isTr = c.s.isTr;

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          body: SafeArea(
            bottom: false,
            child: ListView(
              physics: const BouncingScrollPhysics(
                parent: AlwaysScrollableScrollPhysics(),
              ),
              padding: const EdgeInsets.fromLTRB(20, 14, 20, 118),
              children: [
                // ── Editorial 34pt Header + Clean Sync Pill ──────────────────
                Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    Expanded(
                      child: Text(
                        c.s.navHealth,
                        style: Theme.of(context).textTheme.headlineLarge,
                      ),
                    ),
                    SolisBouncyTap(
                      pressedScale: 0.95,
                      onTap: (c.isConnected && !c.isSyncingHealth)
                          ? c.syncAllHealthFromWatch
                          : null,
                      child: Opacity(
                        opacity: c.isConnected ? 1.0 : 0.45,
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 13,
                            vertical: 8,
                          ),
                          decoration: BoxDecoration(
                            color: SolisColors.surface,
                            borderRadius: BorderRadius.circular(999),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              if (c.isSyncingHealth)
                                const SolisLoadingIndicator(
                                  radius: 6.5,
                                  color: SolisColors.vermilion,
                                )
                              else
                                const Icon(
                                  CupertinoIcons.arrow_2_circlepath,
                                  size: 14.5,
                                  color: SolisColors.vermilion,
                                ),
                              const SizedBox(width: 6),
                              Text(
                                c.isSyncingHealth
                                    ? '%${c.healthSyncPercent}'
                                    : (isTr ? 'Eşitle' : 'Sync'),
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontSize: 13,
                                  fontWeight: FontWeight.w600,
                                  fontFeatures: [FontFeature.tabularFigures()],
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                ),

                if (c.lastHealthSyncAt != null) ...[
                  const SizedBox(height: 3),
                  Text(
                    isTr
                        ? 'Son eşitleme ${c.lastHealthSyncAt!.hour.toString().padLeft(2, '0')}:${c.lastHealthSyncAt!.minute.toString().padLeft(2, '0')}'
                        : 'Last synced ${c.lastHealthSyncAt!.hour.toString().padLeft(2, '0')}:${c.lastHealthSyncAt!.minute.toString().padLeft(2, '0')}',
                    style: const TextStyle(
                      color: SolisColors.inkMuted,
                      fontSize: 12.5,
                    ),
                  ),
                ],

                // Smooth progress bar while pulling BLE biometrics
                if (c.isSyncingHealth) ...[
                  const SizedBox(height: 12),
                  SolisGlassCard(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                    borderRadius: 16,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                _syncStageLabel(c.healthSyncStage, isTr),
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: SolisColors.inkPrimary,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                            ),
                            Text(
                              '%${c.healthSyncPercent}',
                              style: const TextStyle(
                                fontSize: 12.5,
                                color: SolisColors.vermilion,
                                fontWeight: FontWeight.w600,
                                fontFeatures: [FontFeature.tabularFigures()],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        SolisSmoothProgressBar(
                          value: (c.healthSyncPercent / 100.0).clamp(0.05, 1.0),
                          color: SolisColors.vermilion,
                          height: 4.5,
                        ),
                      ],
                    ),
                  ),
                ],

                if (c.lastError != null) ...[
                  const SizedBox(height: 12),
                  SolisGlassCard(
                    padding: const EdgeInsets.all(13),
                    borderRadius: 14,
                    child: Row(
                      children: [
                        const Icon(
                          CupertinoIcons.exclamationmark_circle_fill,
                          color: SolisColors.appleRed,
                          size: 17,
                        ),
                        const SizedBox(width: 9),
                        Expanded(
                          child: Text(
                            c.lastError!,
                            style: const TextStyle(
                              fontSize: 12.5,
                              color: SolisColors.inkPrimary,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],

                const SizedBox(height: 16),

                // Authentic iOS 18 3-Way Segmented Control (`Biyometri` | `Uyku` | `Spor`)
                SolisSegmentedControl(
                  selectedIndex: _tab,
                  labels: [
                    isTr ? 'Biyometri' : 'Biometrics',
                    isTr ? 'Uyku' : 'Sleep',
                    isTr ? 'Spor' : 'Sports',
                  ],
                  onChanged: (idx) => setState(() => _tab = idx),
                ),

                const SizedBox(height: 16),

                AnimatedSwitcher(
                  duration: const Duration(milliseconds: 240),
                  switchInCurve: Curves.easeOutCubic,
                  switchOutCurve: Curves.easeInCubic,
                  transitionBuilder: (child, anim) {
                    return FadeTransition(
                      opacity: anim,
                      child: SlideTransition(
                        position: Tween<Offset>(
                          begin: const Offset(0, 0.018),
                          end: Offset.zero,
                        ).animate(anim),
                        child: child,
                      ),
                    );
                  },
                  child: KeyedSubtree(
                    key: ValueKey<int>(_tab),
                    child: switch (_tab) {
                      1 => _buildSleepTab(context, c, isTr),
                      2 => _buildWorkoutsTab(context, c, isTr),
                      _ => _buildBiometricsTab(context, c, isTr),
                    },
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  // ── TAB 0: BIOMETRICS (Apple Health Editorial Cards) ──────────────────────

  Widget _buildBiometricsTab(BuildContext context, SolisWatchController c, bool isTr) {
    final steps = c.todayTotalSteps;
    final goal = c.healthPrefs.stepGoal.clamp(1000, 50000);
    final dayHr = c.activeDayHrSamples;
    final hrMin = dayHr.isEmpty ? null : dayHr.map((e) => e.bpm).reduce((a, b) => a < b ? a : b);
    final hrMax = dayHr.isEmpty ? null : dayHr.map((e) => e.bpm).reduce((a, b) => a > b ? a : b);

    final latestSleep = c.latestSleepNight;
    final latestSpo2 = c.latestSpo2Percent;
    final latestStress = c.latestStressSample;

    return Column(
      children: [
        // 1. Günlük Adım (`B2`)
        SolisGlassCard(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Text(
                    isTr ? 'Günlük Adım' : 'Daily Steps',
                    style: const TextStyle(
                      color: SolisColors.vermilion,
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const Spacer(),
                  Builder(
                    builder: (_) {
                      final now = DateTime.now();
                      final todayKey =
                          '${now.year.toString().padLeft(4, "0")}${now.month.toString().padLeft(2, "0")}${now.day.toString().padLeft(2, "0")}';
                      final label = c.activeHealthDateKey == todayKey
                          ? '${_formatDateKey(c.activeHealthDateKey)} · ${isTr ? "Hedef" : "Goal"} $goal'
                          : '${isTr ? "Son:" : "Last:"} ${_formatDateKey(c.activeHealthDateKey)} · $goal';
                      return Text(
                        label,
                        style: SolisTheme.mono(
                          size: 11,
                          weight: FontWeight.w600,
                          color: SolisColors.inkMuted,
                        ),
                      );
                    },
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Row(
                crossAxisAlignment: CrossAxisAlignment.baseline,
                textBaseline: TextBaseline.alphabetic,
                children: [
                  if (steps > 0)
                    SolisAnimatedNumber(
                      value: steps,
                      formatThousands: true,
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 32,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -0.9,
                      ),
                    )
                  else
                    const Text(
                      '—',
                      style: TextStyle(
                        color: SolisColors.inkMuted,
                        fontSize: 32,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  const SizedBox(width: 6),
                  Text(
                    isTr ? 'adım' : 'steps',
                    style: const TextStyle(
                      color: SolisColors.inkSecondary,
                      fontSize: 14,
                    ),
                  ),
                  const Spacer(),
                  _MiniMetric(
                    label: 'KCAL',
                    value: steps > 0 ? c.todayTotalCalories.round().toString() : '—',
                  ),
                  const SizedBox(width: 14),
                  _MiniMetric(
                    label: 'KM',
                    value: steps > 0 ? c.todayTotalDistanceKm.toStringAsFixed(2) : '—',
                  ),
                ],
              ),
              const SizedBox(height: 14),
              HourlyStepsBarChart(hourlySteps: c.todayHourlyStepsMap),
            ],
          ),
        ),
        const SizedBox(height: 14),

        // 2. 24 Saat Nabız (`F7` + Live `E5` + Alerts `A9`)
        SolisGlassCard(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  if (c.isMeasuringLiveHr) ...[
                    const SolisHeartbeatIcon(
                      icon: CupertinoIcons.heart_fill,
                      color: SolisColors.appleRed,
                      size: 16,
                      beating: true,
                    ),
                    const SizedBox(width: 6),
                  ],
                  Text(
                    isTr ? '24 Saat Nabız' : '24h Heart Rate',
                    style: const TextStyle(
                      color: SolisColors.inkPrimary,
                      fontSize: 15.5,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const Spacer(),
                  SolisBouncyTap(
                    pressedScale: 0.92,
                    onTap: () => _showHrAlertsSheet(context),
                    child: Container(
                      width: 32,
                      height: 32,
                      decoration: const BoxDecoration(
                        color: SolisColors.surfaceElevated,
                        shape: BoxShape.circle,
                      ),
                      child: const Icon(
                        CupertinoIcons.slider_horizontal_3,
                        size: 15,
                        color: SolisColors.inkSecondary,
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  SolisBouncyTap(
                    pressedScale: 0.94,
                    onTap: c.isConnected ? c.toggleLiveHeartRate : null,
                    child: Opacity(
                      opacity: c.isConnected ? 1.0 : 0.45,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 6),
                        decoration: BoxDecoration(
                          color: c.isMeasuringLiveHr
                              ? SolisColors.appleRed
                              : SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            if (c.isMeasuringLiveHr) ...[
                              const SolisLoadingIndicator(radius: 6, color: Colors.white),
                              const SizedBox(width: 6),
                            ],
                            Text(
                              c.isMeasuringLiveHr
                                  ? (isTr ? 'Durdur' : 'Stop')
                                  : (isTr ? 'Canlı Ölç' : 'Measure'),
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              if (dayHr.isNotEmpty)
                HeartRate24hChart(samples: dayHr)
              else
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 18),
                  child: Center(
                    child: Text(
                      isTr
                          ? '24 saat nabız grafiği için saatten eşitle veya canlı ölç'
                          : 'Sync from watch or measure live to view 24h HR',
                      style: const TextStyle(color: SolisColors.inkMuted, fontSize: 12.5),
                    ),
                  ),
                ),
              const SizedBox(height: 10),
              // Apple Health Range Readout (`58–114 BPM`)
              Row(
                crossAxisAlignment: CrossAxisAlignment.baseline,
                textBaseline: TextBaseline.alphabetic,
                children: [
                  Text(
                    (hrMin != null && hrMax != null && hrMin != hrMax)
                        ? '$hrMin–$hrMax'
                        : (c.latestHeartRateBpm != null
                            ? '${c.latestHeartRateBpm}'
                            : '—'),
                    style: const TextStyle(
                      color: SolisColors.inkPrimary,
                      fontSize: 30,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -0.9,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                  const SizedBox(width: 6),
                  Text(
                    c.isMeasuringLiveHr
                        ? (isTr ? 'BPM · ölçülüyor' : 'BPM · measuring')
                        : 'BPM',
                    style: TextStyle(
                      color: c.isMeasuringLiveHr
                          ? SolisColors.appleRed
                          : SolisColors.inkSecondary,
                      fontSize: 14,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 12),
                child: Divider(height: 0.5, thickness: 0.5, color: SolisColors.separator),
              ),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      isTr ? '24 Saat Sürekli Nabız' : '24h Continuous HR',
                      style: const TextStyle(
                        fontSize: 14,
                        color: SolisColors.inkPrimary,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ),
                  CupertinoSwitch(
                    value: c.healthPrefs.hr24hEnabled,
                    activeTrackColor: SolisColors.vermilion,
                    onChanged: c.isConnected ? c.set24hHeartRateAuto : null,
                  ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),

        // 3. Uyku Summary Card (1:1 match to Screen 3 bottom card — taps straight into Sleep tab)
        SolisGlassCard(
          padding: const EdgeInsets.all(18),
          onTap: () => setState(() => _tab = 1),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Text(
                    isTr ? 'Uyku' : 'Sleep',
                    style: const TextStyle(
                      color: SolisColors.appleCyan,
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const Spacer(),
                  const Icon(
                    CupertinoIcons.chevron_forward,
                    size: 15,
                    color: Color(0xFF545458),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              if (latestSleep != null && latestSleep.totalMin > 0) ...[
                Text(
                  _formatMinutes(latestSleep.totalMin, isTr),
                  style: const TextStyle(
                    color: SolisColors.inkPrimary,
                    fontSize: 30,
                    fontWeight: FontWeight.w700,
                    letterSpacing: -0.9,
                    fontFeatures: [FontFeature.tabularFigures()],
                  ),
                ),
                const SizedBox(height: 12),
                ClipRRect(
                  borderRadius: BorderRadius.circular(999),
                  child: SizedBox(
                    height: 12,
                    child: Row(
                      children: [
                        if (latestSleep.deepMin > 0)
                          Expanded(
                            flex: math.max(1, latestSleep.deepMin),
                            child: const ColoredBox(color: SolisColors.appleBlue),
                          ),
                        if (latestSleep.lightMin > 0)
                          Expanded(
                            flex: math.max(1, latestSleep.lightMin),
                            child: const ColoredBox(color: SolisColors.appleCyan),
                          ),
                        if (latestSleep.remMin > 0)
                          Expanded(
                            flex: math.max(1, latestSleep.remMin),
                            child: const ColoredBox(color: SolisColors.appleIndigo),
                          ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  isTr ? 'Derin / Hafif / REM' : 'Deep / Light / REM',
                  style: const TextStyle(
                    color: SolisColors.appleBlue,
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ] else ...[
                const Text(
                  '—',
                  style: TextStyle(
                    color: SolisColors.inkMuted,
                    fontSize: 28,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  isTr ? 'Henüz uyku verisi eşitlenmedi' : 'No sleep data synced yet',
                  style: const TextStyle(color: SolisColors.inkMuted, fontSize: 12.5),
                ),
              ],
            ],
          ),
        ),
        const SizedBox(height: 14),

        // 4. SpO2 & Stress 2-Column Bento Cards
        Row(
          children: [
            Expanded(
              child: SolisGlassCard(
                padding: const EdgeInsets.all(16),
                onTap: c.isConnected ? () => _showAutoMeasureScheduleSheet(context, isSpo2: true) : null,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Text(
                          'SpO2',
                          style: TextStyle(
                            color: SolisColors.appleSky,
                            fontSize: 14.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const Spacer(),
                        SolisBouncyTap(
                          pressedScale: 0.94,
                          onTap: c.isConnected ? c.toggleLiveSpo2 : null,
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                            decoration: BoxDecoration(
                              color: c.isMeasuringLiveSpo2
                                  ? SolisColors.appleSky
                                  : SolisColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(999),
                            ),
                            child: c.isMeasuringLiveSpo2
                                ? const SolisLoadingIndicator(radius: 5.5, color: Colors.white)
                                : Text(
                                    isTr ? 'Ölç' : 'Test',
                                    style: const TextStyle(
                                      color: SolisColors.inkPrimary,
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      latestSpo2 != null ? '%$latestSpo2' : '—',
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 28,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -0.8,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      c.isMeasuringLiveSpo2
                          ? (isTr ? 'Ölçülüyor…' : 'Measuring…')
                          : '${c.healthPrefs.spo2IntervalMin}dk · ${c.spo2Samples.length} ${isTr ? "kayıt" : "logs"}',
                      style: const TextStyle(fontSize: 11.5, color: SolisColors.inkMuted),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        Text(
                          isTr ? 'Otomatik' : 'Auto',
                          style: const TextStyle(
                            fontSize: 12,
                            color: SolisColors.inkSecondary,
                          ),
                        ),
                        const Spacer(),
                        Transform.scale(
                          scale: 0.78,
                          alignment: Alignment.centerRight,
                          child: CupertinoSwitch(
                            value: c.healthPrefs.autoSpo2Enabled,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: c.isConnected ? c.setAutoSpo2 : null,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: SolisGlassCard(
                padding: const EdgeInsets.all(16),
                onTap: c.isConnected ? () => _showAutoMeasureScheduleSheet(context, isSpo2: false) : null,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Text(
                          isTr ? 'Stres' : 'Stress',
                          style: const TextStyle(
                            color: SolisColors.appleGreen,
                            fontSize: 14.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const Spacer(),
                        SolisBouncyTap(
                          pressedScale: 0.94,
                          onTap: c.isConnected ? c.toggleLiveStress : null,
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                            decoration: BoxDecoration(
                              color: c.isMeasuringLiveStress
                                  ? SolisColors.appleGreen
                                  : SolisColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(999),
                            ),
                            child: c.isMeasuringLiveStress
                                ? const SolisLoadingIndicator(radius: 5.5, color: Colors.white)
                                : Text(
                                    isTr ? 'Ölç' : 'Test',
                                    style: const TextStyle(
                                      color: SolisColors.inkPrimary,
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      (latestStress != null && latestStress.stress >= 0)
                          ? '${latestStress.stress}'
                          : '—',
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 28,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -0.8,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      c.isMeasuringLiveStress
                          ? (isTr ? 'Ölçülüyor…' : 'Measuring…')
                          : ((latestStress != null && latestStress.fatigue >= 0)
                              ? (isTr
                                  ? 'Yorgunluk: ${latestStress.fatigue}'
                                  : 'Fatigue: ${latestStress.fatigue}')
                              : '${c.healthPrefs.stressIntervalMin}dk · ${c.stressSamples.length} ${isTr ? "kayıt" : "logs"}'),
                      style: const TextStyle(fontSize: 11.5, color: SolisColors.inkMuted),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        Text(
                          isTr ? 'Otomatik' : 'Auto',
                          style: const TextStyle(
                            fontSize: 12,
                            color: SolisColors.inkSecondary,
                          ),
                        ),
                        const Spacer(),
                        Transform.scale(
                          scale: 0.78,
                          alignment: Alignment.centerRight,
                          child: CupertinoSwitch(
                            value: c.healthPrefs.autoStressEnabled,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: c.isConnected ? c.setAutoStress : null,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),

        // 4b. Blood Pressure (C7/C8) & Breathe Rate (3B) 2-Column Bento Cards
        Row(
          children: [
            Expanded(
              child: SolisGlassCard(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Text(
                          isTr ? 'Tansiyon' : 'BP',
                          style: const TextStyle(
                            color: SolisColors.appleRed,
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const Spacer(),
                        SolisBouncyTap(
                          pressedScale: 0.94,
                          onTap: c.isConnected ? c.toggleLiveBp : null,
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                            decoration: BoxDecoration(
                              color: c.isMeasuringLiveBp
                                  ? SolisColors.appleRed
                                  : SolisColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(999),
                            ),
                            child: c.isMeasuringLiveBp
                                ? const SolisLoadingIndicator(radius: 5.5, color: Colors.white)
                                : Text(
                                    isTr ? 'Ölç' : 'Test',
                                    style: const TextStyle(
                                      color: SolisColors.inkPrimary,
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      c.latestBpSample != null
                          ? '${c.latestBpSample!.systolic}/${c.latestBpSample!.diastolic}'
                          : '—',
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 24,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -0.6,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      c.isMeasuringLiveBp
                          ? (isTr ? 'Ölçülüyor…' : 'Measuring…')
                          : 'mmHg · ${c.bpSamples.length} ${isTr ? "kayıt" : "logs"}',
                      style: const TextStyle(fontSize: 11.5, color: SolisColors.inkMuted),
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
                    Row(
                      children: [
                        Text(
                          isTr ? 'Solunum' : 'Breathe',
                          style: const TextStyle(
                            color: SolisColors.appleCyan,
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const Spacer(),
                        SolisBouncyTap(
                          pressedScale: 0.94,
                          onTap: c.isConnected ? c.toggleLiveBreathe : null,
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                            decoration: BoxDecoration(
                              color: c.isMeasuringLiveBreathe
                                  ? SolisColors.appleCyan
                                  : SolisColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(999),
                            ),
                            child: c.isMeasuringLiveBreathe
                                ? const SolisLoadingIndicator(radius: 5.5, color: Colors.white)
                                : Text(
                                    isTr ? 'Ölç' : 'Test',
                                    style: const TextStyle(
                                      color: SolisColors.inkPrimary,
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      c.latestBreatheRate != null ? '${c.latestBreatheRate}' : '—',
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 24,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -0.6,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        Text(
                          c.isMeasuringLiveBreathe
                              ? (isTr ? 'Ölçülüyor…' : 'Measuring…')
                              : (isTr ? 'nefes/dk' : 'br/min'),
                          style: const TextStyle(fontSize: 11.5, color: SolisColors.inkMuted),
                        ),
                        const Spacer(),
                        Transform.scale(
                          scale: 0.72,
                          alignment: Alignment.centerRight,
                          child: CupertinoSwitch(
                            value: c.healthPrefs.autoBreatheEnabled,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: c.isConnected ? c.setAutoBreathe : null,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 14),

        // 4b. Weekly & Monthly Multi-Metric Health Trends
        HealthTrendsSection(controller: c),
        const SizedBox(height: 14),

        // 4c. Standing Hours (3F 01 02) & Weight/BMI Tracking
        StandingHoursCard(controller: c),
        const SizedBox(height: 14),
        WeightBmiCard(controller: c),
        const SizedBox(height: 14),

        // 5. Google Health Connect Integration Card
        SolisGlassCard(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const IosIconBadge(
                    icon: CupertinoIcons.heart_circle_fill,
                    color: SolisColors.appleGreen,
                    size: 34,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Google Health Connect',
                          style: TextStyle(
                            color: SolisColors.inkPrimary,
                            fontSize: 15,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          !c.healthConnectStatus.isAvailable
                              ? (isTr
                                  ? 'Play Store\'dan Health Connect yükleyin'
                                  : 'Install Health Connect from Play Store')
                              : (c.healthConnectStatus.hasPermissions
                                  ? (isTr
                                      ? 'İzinler aktif (${c.healthConnectStatus.grantedCount}/${c.healthConnectStatus.requiredCount})'
                                      : 'Granted (${c.healthConnectStatus.grantedCount}/${c.healthConnectStatus.requiredCount})')
                                  : (isTr
                                      ? 'Adım, Nabız, Uyku, SpO2 ve Spor yazma izni'
                                      : 'Grant permissions for Steps, HR, Sleep & Workouts')),
                          style: const TextStyle(
                            fontSize: 12,
                            color: SolisColors.inkSecondary,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  if (c.healthConnectStatus.isAvailable &&
                      !c.healthConnectStatus.hasPermissions) ...[
                    Expanded(
                      child: SolisBouncyTap(
                        onTap: c.requestHealthConnectPermissions,
                        child: Container(
                          height: 40,
                          decoration: BoxDecoration(
                            color: SolisColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Center(
                            child: Text(
                              isTr ? 'İzin Ver' : 'Grant Access',
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontSize: 13.5,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                  ],
                  Expanded(
                    child: SolisBouncyTap(
                      onTap: (c.healthConnectStatus.isAvailable &&
                              !c.isPushingHealthConnect)
                          ? c.pushHealthConnectSync
                          : null,
                      child: Opacity(
                        opacity: c.healthConnectStatus.isAvailable ? 1.0 : 0.45,
                        child: Container(
                          height: 40,
                          decoration: BoxDecoration(
                            color: SolisColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              if (c.isPushingHealthConnect)
                                const SolisLoadingIndicator(
                                  radius: 7,
                                  color: SolisColors.appleGreen,
                                )
                              else
                                const Icon(
                                  CupertinoIcons.cloud_upload,
                                  size: 16,
                                  color: SolisColors.appleGreen,
                                ),
                              const SizedBox(width: 7),
                              Text(
                                isTr ? 'Health Connect\'e Aktar' : 'Push to Health Connect',
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontSize: 13.5,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              if (c.healthConnectStatus.isAvailable && c.healthConnectStatus.hasPermissions) ...[
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        isTr ? 'Eşitleme sonrası otomatik aktar' : 'Auto-push after watch sync',
                        style: const TextStyle(fontSize: 12.5, color: SolisColors.inkSecondary),
                      ),
                    ),
                    Transform.scale(
                      scale: 0.8,
                      alignment: Alignment.centerRight,
                      child: CupertinoSwitch(
                        value: c.healthPrefs.autoHealthConnectPush,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: c.setAutoHealthConnectPush,
                      ),
                    ),
                  ],
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  // ── TAB 1: SLEEP + REM (`31 01` / `32`) ────────────────────────────────────

  Widget _buildSleepTab(BuildContext context, SolisWatchController c, bool isTr) {
    final nights = c.sleepNights;
    if (nights.isEmpty) {
      return SolisGlassCard(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            const IosIconBadge(
              icon: CupertinoIcons.moon_fill,
              color: SolisColors.appleIndigo,
              size: 44,
            ),
            const SizedBox(height: 14),
            Text(
              isTr ? 'Henüz uyku kaydı eşitlenmedi' : 'No sleep nights synced yet',
              style: const TextStyle(
                color: SolisColors.inkPrimary,
                fontSize: 16,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              isTr
                  ? 'Gece uyuduktan sonra yukarıdaki "Eşitle" düğmesine dokun; Derin, Hafif, REM ve Uyanık evreleri otomatik çözülür.'
                  : 'Tap Sync above after sleeping to decode Deep, Light, REM, and Awake stages.',
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 13, color: SolisColors.inkSecondary),
            ),
          ],
        ),
      );
    }

    final idx = _sleepIndex.clamp(0, nights.length - 1);
    final night = nights[idx];
    final total = night.totalMin > 0 ? night.totalMin : 1;

    final stages = [
      (isTr ? 'Derin Uyku' : 'Deep', night.deepMin, SleepHypnogramChart.deepColor),
      (isTr ? 'Hafif Uyku' : 'Light', night.lightMin, SleepHypnogramChart.lightColor),
      ('REM', night.remMin, SleepHypnogramChart.remColor),
      (
        isTr ? 'Uyanık (${night.awakeCount}×)' : 'Awake (${night.awakeCount}×)',
        night.awakeMin,
        SleepHypnogramChart.awakeColor,
      ),
    ];

    return Column(
      children: [
        SolisGlassCard(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    onPressed: idx < nights.length - 1
                        ? () => setState(() => _sleepIndex = idx + 1)
                        : null,
                    icon: const Icon(CupertinoIcons.chevron_left, size: 18),
                  ),
                  Expanded(
                    child: Center(
                      child: Text(
                        _formatDateKey(night.dateKey),
                        style: const TextStyle(
                          fontSize: 14.5,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ),
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    onPressed: idx > 0
                        ? () => setState(() => _sleepIndex = idx - 1)
                        : null,
                    icon: const Icon(CupertinoIcons.chevron_right, size: 18),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          _formatMinutes(night.totalMin, isTr),
                          style: const TextStyle(
                            color: SolisColors.inkPrimary,
                            fontSize: 32,
                            fontWeight: FontWeight.w700,
                            letterSpacing: -0.9,
                            fontFeatures: [FontFeature.tabularFigures()],
                          ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          '${night.bedtimeLabel}  →  ${night.wakeTimeLabel}',
                          style: const TextStyle(
                            color: SolisColors.inkSecondary,
                            fontSize: 13,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    decoration: BoxDecoration(
                      color: SolisColors.surfaceElevated,
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Column(
                      children: [
                        Text(
                          '${night.sleepScore}',
                          style: const TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w700,
                            color: SolisColors.appleCyan,
                            fontFeatures: [FontFeature.tabularFigures()],
                          ),
                        ),
                        Text(
                          isTr ? 'SKOR' : 'SCORE',
                          style: const TextStyle(
                            fontSize: 9.5,
                            color: SolisColors.inkMuted,
                            fontWeight: FontWeight.w600,
                            letterSpacing: 0.6,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              SleepHypnogramChart(night: night),
            ],
          ),
        ),
        const SizedBox(height: 14),
        SolisGlassCard(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                isTr ? 'Uyku Evreleri' : 'Sleep Stages',
                style: const TextStyle(
                  color: SolisColors.inkPrimary,
                  fontSize: 15,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 14),
              for (final (label, mins, color) in stages) ...[
                Row(
                  children: [
                    Container(
                      width: 9,
                      height: 9,
                      decoration: BoxDecoration(color: color, shape: BoxShape.circle),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        label,
                        style: const TextStyle(
                          color: SolisColors.inkPrimary,
                          fontSize: 13.5,
                        ),
                      ),
                    ),
                    Text(
                      '${_formatMinutes(mins, isTr)} (%${((mins / total) * 100).round().clamp(0, 100)})',
                      style: const TextStyle(
                        color: SolisColors.inkSecondary,
                        fontSize: 13,
                        fontWeight: FontWeight.w500,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                SolisSmoothProgressBar(
                  value: (mins / total).clamp(0.0, 1.0),
                  color: color,
                  height: 5.5,
                ),
                const SizedBox(height: 12),
              ],
            ],
          ),
        ),
      ],
    );
  }

  // ── TAB 2: WORKOUTS (100+ Sports + Live FD Control + Z1–Z5 HR Zones) ───────

  Widget _buildWorkoutsTab(BuildContext context, SolisWatchController c, bool isTr) {
    final quickSports = [1, 9, 2, 21, 25, 28, 4, 19].map(SportCatalog.resolve).toList();
    final activeId = c.activeWorkoutSportId;
    final live = c.liveWorkout;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (activeId != null) ...[
          SolisGlassCard(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const SolisPulseBeacon(
                      color: SolisColors.vermilion,
                      size: 8,
                      active: true,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        '${isTr ? 'Canlı' : 'Live'} · ${SportCatalog.resolve(activeId).label(isTr)}',
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w600,
                          color: SolisColors.inkPrimary,
                        ),
                      ),
                    ),
                    SolisBouncyTap(
                      onTap: c.togglePauseResumeWorkout,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text(
                          c.isWorkoutPaused
                              ? (isTr ? 'Devam' : 'Resume')
                              : (isTr ? 'Duraklat' : 'Pause'),
                          style: const TextStyle(
                            color: SolisColors.inkPrimary,
                            fontSize: 12.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    SolisBouncyTap(
                      onTap: c.stopWatchWorkout,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
                        decoration: BoxDecoration(
                          color: SolisColors.appleRed,
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text(
                          isTr ? 'Bitir' : 'Stop',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    _MiniMetric(label: 'BPM', value: (live?.hr ?? 0) > 0 ? '${live!.hr}' : '—'),
                    _MiniMetric(label: 'KCAL', value: '${live?.calories ?? 0}'),
                    _MiniMetric(label: isTr ? 'ADIM' : 'STEPS', value: '${live?.steps ?? 0}'),
                    _MiniMetric(
                      label: 'KM',
                      value: (live?.distanceKm ?? 0).toStringAsFixed(2),
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
        ],

        // GPS Outdoor Route Tracker Banner (Strava-style Map & Splits)
        SolisGlassCard(
          padding: const EdgeInsets.all(16),
          accentGlow: c.isGpsWorkoutActive,
          onTap: () => context.push('/gps-workout'),
          child: Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: SolisColors.vermilionSoft,
                  borderRadius: BorderRadius.circular(13),
                  border: Border.all(color: SolisColors.vermilion.withValues(alpha: 0.5)),
                ),
                child: const Icon(CupertinoIcons.map_pin_ellipse, color: SolisColors.vermilionBright, size: 22),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      c.isGpsWorkoutActive
                          ? (isTr ? 'Canlı GPS Rotası Kaydediliyor' : 'Live GPS Route Recording')
                          : (isTr ? 'GPS Rota & Açık Hava Sporu' : 'GPS Route & Outdoor Tracker'),
                      style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: SolisColors.inkPrimary),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      c.isGpsWorkoutActive
                          ? '${((c.liveGpsState['distanceKm'] as num?)?.toDouble() ?? 0).toStringAsFixed(2)} km · ${isTr ? "Haritayı aç" : "Open live map"}'
                          : (c.gpsWorkouts.isNotEmpty
                              ? '${c.gpsWorkouts.length} ${isTr ? "kayıtlı rota" : "saved routes"} · ${isTr ? "Son" : "Last"}: ${c.gpsWorkouts.first.distanceKm.toStringAsFixed(2)} km'
                              : (isTr
                                  ? 'Canlı harita, km splitler, tempo, yükselti ve GPX'
                                  : 'Live map, km splits, pace, elevation & GPX')),
                      style: const TextStyle(fontSize: 12, color: SolisColors.inkSecondary),
                    ),
                  ],
                ),
              ),
              const Icon(CupertinoIcons.chevron_forward, size: 16, color: SolisColors.vermilionBright),
            ],
          ),
        ),
        const SizedBox(height: 14),

        // 100+ Sport Mode Launcher
        SolisGlassCard(
          padding: const EdgeInsets.all(18),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      isTr ? 'Antrenman Başlat' : 'Start Workout',
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 15.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  SolisBouncyTap(
                    onTap: () => _showSportPickerSheet(context),
                    child: Text(
                      isTr
                          ? 'Tüm ${SportCatalog.all.length} Spor ›'
                          : 'All ${SportCatalog.all.length} ›',
                      style: const TextStyle(
                        color: SolisColors.vermilion,
                        fontSize: 13.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  SolisBouncyTap(
                    pressedScale: 0.95,
                    onTap: c.isConnected ? c.fetchWatchSupportedSports : null,
                    child: Opacity(
                      opacity: c.isConnected ? 1.0 : 0.45,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: SolisColors.border),
                        ),
                        child: Text(
                          c.supportedSportIds.isNotEmpty
                              ? (isTr
                                  ? '${c.supportedSportIds.length} spor (FD 66)'
                                  : '${c.supportedSportIds.length} supported (FD 66)')
                              : (isTr ? 'Desteklenenler (FD 66)' : 'Supported (FD 66)'),
                          style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11.5, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ),
                  ),
                  SolisBouncyTap(
                    pressedScale: 0.95,
                    onTap: c.isConnected ? c.queryWatchActiveSport : null,
                    child: Opacity(
                      opacity: c.isConnected ? 1.0 : 0.45,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: SolisColors.border),
                        ),
                        child: Text(
                          isTr ? 'Açık Spor Sorgula (FD AA)' : 'Active Sport (FD AA)',
                          style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11.5, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ),
                  ),
                  SolisBouncyTap(
                    pressedScale: 0.95,
                    onTap: c.isConnected ? () => showDisplaySportsEditorSheet(context, c) : null,
                    child: Opacity(
                      opacity: c.isConnected ? 1.0 : 0.45,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: SolisColors.borderStrong),
                        ),
                        child: Text(
                          isTr ? 'Saat Menüsünü Düzenle (FD 77)' : 'Edit Watch Menu (FD 77)',
                          style: const TextStyle(color: SolisColors.vermilionBright, fontSize: 11.5, fontWeight: FontWeight.w700),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: quickSports.map((sport) {
                  return SolisBouncyTap(
                    pressedScale: 0.95,
                    onTap: c.isConnected ? () => c.startWatchWorkout(sport.id) : null,
                    child: Opacity(
                      opacity: c.isConnected ? 1.0 : 0.45,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(sport.icon, size: 15, color: SolisColors.vermilion),
                            const SizedBox(width: 6),
                            Text(
                              sport.label(isTr),
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontSize: 13,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
            ],
          ),
        ),
        const SizedBox(height: 18),

        Padding(
          padding: const EdgeInsets.only(left: 4),
          child: Text(
            isTr
                ? 'Antrenman Geçmişi (${c.workouts.length})'
                : 'Workout History (${c.workouts.length})',
            style: const TextStyle(
              color: SolisColors.inkSecondary,
              fontSize: 13,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
        const SizedBox(height: 10),

        if (c.workouts.isEmpty)
          SolisGlassCard(
            padding: const EdgeInsets.all(22),
            child: Center(
              child: Text(
                isTr
                    ? 'Saatte kayıtlı antrenman bulunmadı. Yukarıdan eşitleyip çekebilirsin.'
                    : 'No synced workouts yet. Tap Sync above to pull sessions.',
                textAlign: TextAlign.center,
                style: const TextStyle(color: SolisColors.inkMuted, fontSize: 13),
              ),
            ),
          )
        else
          for (final w in c.workouts) ...[
            _WorkoutCard(
              workout: w,
              isTr: isTr,
              expanded: _expandedWorkoutId == w.id,
              durationLabel: _formatDurationSec(w.durationSec),
              onToggle: () => setState(() {
                _expandedWorkoutId = _expandedWorkoutId == w.id ? null : w.id;
              }),
            ),
            const SizedBox(height: 10),
          ],
      ],
    );
  }
}

class _AppleCategoryPill extends StatelessWidget {
  const _AppleCategoryPill({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.95,
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 160),
        padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 6),
        decoration: BoxDecoration(
          color: selected ? SolisColors.selectionSurface : SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(
            color: selected ? SolisColors.vermilion : SolisColors.borderStrong,
            width: selected ? 1.25 : 1.0,
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            color: selected ? Colors.white : SolisColors.inkSecondary,
            fontSize: 12.5,
            fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
          ),
        ),
      ),
    );
  }
}

class _WorkoutCard extends StatelessWidget {
  const _WorkoutCard({
    required this.workout,
    required this.isTr,
    required this.expanded,
    required this.durationLabel,
    required this.onToggle,
  });

  final WorkoutSessionRecord workout;
  final bool isTr;
  final bool expanded;
  final String durationLabel;
  final VoidCallback onToggle;

  @override
  Widget build(BuildContext context) {
    final sport = SportCatalog.resolve(workout.sportId);
    final dt = workout.startTime;
    final dateStr =
        '${dt.day.toString().padLeft(2, '0')}.${dt.month.toString().padLeft(2, '0')}.${dt.year} · '
        '${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}';
    final zones = workout.computeHrZones();

    return SolisGlassCard(
      padding: const EdgeInsets.all(16),
      onTap: onToggle,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              IosIconBadge(
                icon: sport.icon,
                color: SolisColors.vermilion,
                size: 36,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      sport.label(isTr),
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    Text(
                      dateStr,
                      style: const TextStyle(fontSize: 12, color: SolisColors.inkMuted),
                    ),
                  ],
                ),
              ),
              Text(
                durationLabel,
                style: const TextStyle(
                  color: SolisColors.inkPrimary,
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                  fontFeatures: [FontFeature.tabularFigures()],
                ),
              ),
              const SizedBox(width: 6),
              Icon(
                expanded ? CupertinoIcons.chevron_up : CupertinoIcons.chevron_down,
                size: 15,
                color: SolisColors.inkMuted,
              ),
            ],
          ),
          const SizedBox(height: 14),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              _MiniMetric(label: 'KCAL', value: '${workout.calories}'),
              _MiniMetric(label: 'KM', value: workout.distanceKm.toStringAsFixed(2)),
              _MiniMetric(
                label: isTr ? 'ORT BPM' : 'AVG BPM',
                value: workout.avgHr > 0 ? '${workout.avgHr}' : '—',
              ),
              _MiniMetric(
                label: isTr ? 'MAKS BPM' : 'MAX BPM',
                value: workout.maxHr > 0 ? '${workout.maxHr}' : '—',
              ),
            ],
          ),
          if (expanded) ...[
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 14),
              child: Divider(height: 0.5, thickness: 0.5, color: SolisColors.separator),
            ),
            Text(
              isTr
                  ? 'Z1–Z5 Nabız Bölgeleri (${workout.hrSamples.length} örnek)'
                  : 'Z1–Z5 HR Zones (${workout.hrSamples.length} samples)',
              style: const TextStyle(
                fontSize: 12.5,
                fontWeight: FontWeight.w600,
                color: SolisColors.inkSecondary,
              ),
            ),
            const SizedBox(height: 10),
            if (zones.totalSec > 0)
              HrZonesBarView(zones: zones, isTr: isTr)
            else
              Text(
                isTr
                    ? 'Bu antrenmanda ayrıntılı nabız dizisi yok.'
                    : 'No granular HR trace recorded for this session.',
                style: const TextStyle(fontSize: 12, color: SolisColors.inkMuted),
              ),
          ],
        ],
      ),
    );
  }
}

class _MiniMetric extends StatelessWidget {
  const _MiniMetric({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
            color: SolisColors.inkMuted,
            fontSize: 10,
            fontWeight: FontWeight.w600,
            letterSpacing: 0.4,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          value,
          style: const TextStyle(
            color: SolisColors.inkPrimary,
            fontSize: 14.5,
            fontWeight: FontWeight.w600,
            fontFeatures: [FontFeature.tabularFigures()],
          ),
        ),
      ],
    );
  }
}
