import 'dart:math' as math;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/health_models.dart';
import '../../../domain/models/watch_telemetry.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import '../../core/watchface_preview_image.dart';
import '../connection/scan_connect_sheet.dart';

/// Home Instrument Panel (`Özet`) — Machined Obsidian & Tactical Telemetry layout:
/// - Asymmetric Double-Bezel Hardware Hero Stage (`6 : 5` telemetry console + watch plinth)
/// - Asymmetric Biometric Bento (`7 : 5` Live HR/Steps + `5 : 7` SpO2/Sleep+REM)
/// - 100% live WA22GTSA BLE & SQLite data, zero Material SnackBar residue.
class HomeView extends StatefulWidget {
  const HomeView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<HomeView> createState() => _HomeViewState();
}

class _HomeViewState extends State<HomeView> {
  String? _inlinePingFeedback;

  Future<void> _handlePingWatch(bool isTr) async {
    final ok = await widget.controller.ringWatch(vibrate: true);
    if (!mounted) return;
    setState(() {
      _inlinePingFeedback = ok
          ? (isTr ? 'Saati Bul titreşimi gönderildi.' : 'Find Watch vibration sent.')
          : (widget.controller.lastError ??
              (isTr ? 'Önce saate bağlanın.' : 'Connect watch first.'));
    });
    Future<void>.delayed(const Duration(seconds: 3), () {
      if (mounted) {
        setState(() => _inlinePingFeedback = null);
      }
    });
  }

  Future<void> _showCardLayoutSheet(BuildContext context) async {
    final c = widget.controller;
    final isTr = c.s.isTr;
    var order = List<String>.from(c.homeCardOrder);
    var hidden = Set<String>.from(c.hiddenHomeCards);

    String cardTitle(String id) => switch (id) {
          'steps_ring' => isTr ? 'Nabız & Adım Bento' : 'Heart Rate & Steps Bento',
          'gps_tracker' => isTr ? 'GPS Rota & Spor' : 'GPS Route & Sport',
          'biometrics' => isTr ? 'SpO2 & Uyku · REM' : 'SpO2 & Sleep · REM',
          'weather' => isTr ? 'Günlük Akış (Hava · Medya)' : 'Daily Flow (Weather · Media)',
          'media' => isTr ? 'Kilo, VKİ & Ayakta Kalma' : 'Weight, BMI & Standing',
          'quick_actions' => isTr ? 'Saat Tanı & Güvenlik' : 'Watch Probe & Shield',
          'active_dial' => isTr ? 'Pil Optimizasyonu' : 'Battery Optimization',
          _ => id,
        };

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) => DraggableScrollableSheet(
          expand: false,
          initialChildSize: 0.72,
          maxChildSize: 0.9,
          builder: (ctx, _) => SolisGlassSheetFrame(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  isTr ? 'Ana Ekran Kartlarını Düzenle' : 'Customize Home Cards',
                  style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 4),
                Text(
                  isTr
                      ? 'Kartları sürükleyerek sırala veya anahtarla gizle/göster.'
                      : 'Drag to reorder cards or toggle visibility.',
                  style: const TextStyle(fontSize: 12.5, color: SolisColors.inkSecondary),
                ),
                const SizedBox(height: 12),
                Expanded(
                  child: ReorderableListView.builder(
                    itemCount: order.length,
                    onReorder: (oldIndex, newIndex) {
                      setSheet(() {
                        if (newIndex > oldIndex) newIndex -= 1;
                        final moved = order.removeAt(oldIndex);
                        order.insert(newIndex, moved);
                      });
                    },
                    itemBuilder: (_, idx) {
                      final id = order[idx];
                      final visible = !hidden.contains(id);
                      return ListTile(
                        key: ValueKey('home_card_cfg_$id'),
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(CupertinoIcons.bars, size: 18, color: SolisColors.inkMuted),
                        title: Text(cardTitle(id), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                        trailing: CupertinoSwitch(
                          value: visible,
                          activeTrackColor: SolisColors.vermilion,
                          onChanged: (v) => setSheet(() {
                            if (v) {
                              hidden.remove(id);
                            } else {
                              hidden.add(id);
                            }
                          }),
                        ),
                      );
                    },
                  ),
                ),
                const SizedBox(height: 10),
                SolisPrimaryButton(
                  label: isTr ? 'Düzeni Kaydet' : 'Save Layout',
                  icon: CupertinoIcons.checkmark,
                  onPressed: () async {
                    Navigator.pop(ctx);
                    await c.updateHomeCardLayout(order: order, hidden: hidden);
                  },
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final controller = widget.controller;
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final s = controller.s;
        final isTr = s.isTr;
        final probe = controller.probe;
        final battery = controller.liveBatteryA2;
        final isConnected = controller.isConnected;
        final isConnecting = controller.linkState == WatchLinkState.connecting ||
            controller.linkState == WatchLinkState.discovering;
        final sys = controller.systemInfo;

        final steps = controller.todayTotalSteps;
        final stepGoal = math.max(1000, controller.healthPrefs.stepGoal);
        final hrBpm = controller.latestHeartRateBpm;
        final hrSeries = controller.activeDayHrSamples;
        final sleep = controller.latestSleepNight;
        final spo2 = controller.latestSpo2Percent;

        final statusMsg = _inlinePingFeedback ??
            controller.lastError ??
            controller.lastStatusMessage;
        final isStatusErr = _inlinePingFeedback == null && controller.lastError != null;

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          body: SafeArea(
            bottom: false,
            child: RefreshIndicator(
              color: SolisColors.vermilion,
              backgroundColor: SolisColors.surfaceElevated,
              onRefresh: () async {
                if (isConnected) {
                  await controller.probeWatch(deep: false);
                } else if (controller.lastKnownMac != null) {
                  await controller.connectToWatch(controller.lastKnownMac!);
                }
              },
              child: ListView(
                physics: const BouncingScrollPhysics(
                  parent: AlwaysScrollableScrollPhysics(),
                ),
                padding: const EdgeInsets.fromLTRB(18, 12, 18, 132),
                children: [
                  // Top Brand + Live Link Instrument Bar
                  SolisEntrance(
                    offsetY: 6,
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: [
                        MonolithLogoMark(size: 32, animateLed: isConnected),
                        const SizedBox(width: 11),
                        Expanded(
                          child: Text(
                            s.navHome,
                            style: Theme.of(context).textTheme.headlineLarge,
                          ),
                        ),
                        SolisBouncyTap(
                          pressedScale: 0.94,
                          onTap: () => _showCardLayoutSheet(context),
                          child: Container(
                            width: 34,
                            height: 34,
                            margin: const EdgeInsets.only(right: 8),
                            decoration: BoxDecoration(
                              color: SolisColors.surfaceShell,
                              borderRadius: BorderRadius.circular(11),
                              border: Border.all(color: SolisColors.borderStrong, width: 0.85),
                            ),
                            child: const Icon(
                              CupertinoIcons.slider_horizontal_3,
                              size: 16,
                              color: SolisColors.inkSecondary,
                            ),
                          ),
                        ),
                        _ConnectionPill(
                          controller: controller,
                          battery: battery,
                          isConnecting: isConnecting,
                          onTap: () => showScanConnectSheet(context, controller),
                        ),
                      ],
                    ),
                  ),

                  // Emergency Find-Phone Ringing Banner
                  if (controller.isFindPhoneRinging) ...[
                    const SizedBox(height: 14),
                    SolisGlassCard(
                      accentGlow: true,
                      padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 13),
                      child: Row(
                        children: [
                          const SolisHeartbeatIcon(
                            icon: CupertinoIcons.bell_fill,
                            color: SolisColors.vermilion,
                            size: 20,
                            beating: true,
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              isTr
                                  ? 'Saat "Telefonu Bul" alarmını çaldırıyor'
                                  : 'Watch triggered Find Phone alarm',
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontWeight: FontWeight.w600,
                                fontSize: 13.5,
                              ),
                            ),
                          ),
                          CupertinoButton(
                            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
                            minimumSize: Size.zero,
                            color: SolisColors.vermilion,
                            borderRadius: BorderRadius.circular(999),
                            onPressed: controller.stopFindPhoneAlarm,
                            child: Text(
                              isTr ? 'Sustur' : 'Stop',
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 12.5,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],

                  const SizedBox(height: 18),

                  // Asymmetric Double-Bezel Hardware Hero Stage (6 : 5 Split)
                  SolisEntrance(
                    delay: const Duration(milliseconds: 40),
                    offsetY: 10,
                    child: SolisGlassCard(
                      borderRadius: 26,
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.center,
                            children: [
                              // Left 60%: Hardware Telemetry & True A2 Readout
                              Expanded(
                                flex: 6,
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      controller.connectedName ?? 'QCY Watch GTS',
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(
                                        color: SolisColors.inkPrimary,
                                        fontSize: 17,
                                        fontWeight: FontWeight.w700,
                                        letterSpacing: -0.4,
                                      ),
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      probe?.firmwareVersion ??
                                          controller.connectedMac ??
                                          controller.lastKnownMac ??
                                          'WA22GTSA · BLE 5.2',
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: SolisTheme.mono(
                                        size: 11,
                                        weight: FontWeight.w600,
                                        color: SolisColors.inkMuted,
                                      ),
                                    ),
                                    const SizedBox(height: 16),
                                    SolisBouncyTap(
                                      pressedScale: 0.97,
                                      onTap: () => context.push('/battery'),
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Row(
                                            crossAxisAlignment: CrossAxisAlignment.baseline,
                                            textBaseline: TextBaseline.alphabetic,
                                            children: [
                                              if (isConnecting && battery == null)
                                                const Padding(
                                                  padding: EdgeInsets.symmetric(vertical: 8),
                                                  child: SolisLoadingIndicator(
                                                    radius: 10,
                                                    color: SolisColors.inkSecondary,
                                                  ),
                                                )
                                              else if (battery != null)
                                                SolisAnimatedNumber(
                                                  value: battery,
                                                  suffix: '%',
                                                  style: SolisTheme.mono(
                                                    size: 36,
                                                    weight: FontWeight.w700,
                                                    color: SolisColors.inkPrimary,
                                                    letterSpacing: -1.4,
                                                    height: 1.0,
                                                  ),
                                                )
                                              else
                                                Text(
                                                  '--%',
                                                  style: SolisTheme.mono(
                                                    size: 34,
                                                    weight: FontWeight.w700,
                                                    color: SolisColors.inkMuted,
                                                    letterSpacing: -1.0,
                                                    height: 1.0,
                                                  ),
                                                ),
                                              const SizedBox(width: 8),
                                              Text(
                                                isTr ? 'A2 PİL' : 'A2 BATT',
                                                style: SolisTheme.mono(
                                                  size: 10.5,
                                                  weight: FontWeight.w600,
                                                  color: (battery != null && battery <= 15)
                                                      ? SolisColors.signalCrimson
                                                      : SolisColors.signalEmerald,
                                                  letterSpacing: 0.4,
                                                ),
                                              ),
                                            ],
                                          ),
                                          const SizedBox(height: 10),
                                          _SegmentedPowerBar(
                                            percent: battery,
                                            segments: 12,
                                          ),
                                        ],
                                      ),
                                    ),
                                    const SizedBox(height: 14),
                                    // Active watchface tag -> opens gallery
                                    SolisBouncyTap(
                                      pressedScale: 0.97,
                                      onTap: () => context.go('/watchfaces'),
                                      child: Container(
                                        padding: const EdgeInsets.symmetric(
                                          horizontal: 10,
                                          vertical: 6,
                                        ),
                                        decoration: BoxDecoration(
                                          color: SolisColors.surfaceElevated,
                                          borderRadius: BorderRadius.circular(9),
                                          border: Border.all(
                                            color: SolisColors.borderStrong,
                                            width: 0.75,
                                          ),
                                        ),
                                        child: Row(
                                          mainAxisSize: MainAxisSize.min,
                                          children: [
                                            Container(
                                              width: 6,
                                              height: 6,
                                              decoration: const BoxDecoration(
                                                color: SolisColors.vermilion,
                                                shape: BoxShape.circle,
                                              ),
                                            ),
                                            const SizedBox(width: 7),
                                            Flexible(
                                              child: Text(
                                                controller.activeDialDisplayName != '—'
                                                    ? controller.activeDialDisplayName
                                                    : (isTr ? 'Kadran Galerisi' : 'Watchface Gallery'),
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                                style: const TextStyle(
                                                  color: SolisColors.inkPrimary,
                                                  fontSize: 12,
                                                  fontWeight: FontWeight.w600,
                                                  letterSpacing: -0.15,
                                                ),
                                              ),
                                            ),
                                            const SizedBox(width: 5),
                                            const Icon(
                                              CupertinoIcons.chevron_forward,
                                              size: 12,
                                              color: SolisColors.inkMuted,
                                            ),
                                          ],
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              const SizedBox(width: 14),
                              // Right 40%: Recessed Machined Watch Plinth
                              Expanded(
                                flex: 5,
                                child: SolisBouncyTap(
                                  pressedScale: 0.96,
                                  onTap: () => context.go('/watchfaces'),
                                  child: Container(
                                    padding: const EdgeInsets.symmetric(
                                      vertical: 12,
                                      horizontal: 8,
                                    ),
                                    decoration: BoxDecoration(
                                      color: SolisColors.surfaceShell,
                                      borderRadius: BorderRadius.circular(18),
                                      border: Border.all(
                                        color: SolisColors.border,
                                        width: 0.9,
                                      ),
                                    ),
                                    child: Center(
                                      child: WatchSilhouetteFrame(
                                        item: controller.activeWatchfaceMatch,
                                        width: 112,
                                        showStraps: true,
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ),

                          const SizedBox(height: 14),
                          const Divider(height: 1, color: SolisColors.separator),
                          const SizedBox(height: 12),

                          // Docked Hardware Controls (Connect CTA when offline, Tactile Keys when live)
                          if (!isConnected)
                            Row(
                              children: [
                                if (controller.lastKnownMac != null) ...[
                                  Expanded(
                                    child: SolisPrimaryButton(
                                      label: s.connectWatch,
                                      icon: CupertinoIcons.bluetooth,
                                      isLoading: isConnecting,
                                      onPressed: () => controller
                                          .connectToWatch(controller.lastKnownMac!),
                                    ),
                                  ),
                                  const SizedBox(width: 10),
                                  SolisBouncyTap(
                                    pressedScale: 0.94,
                                    onTap: () => showScanConnectSheet(context, controller),
                                    child: Container(
                                      width: 52,
                                      height: 52,
                                      decoration: BoxDecoration(
                                        color: SolisColors.surfaceElevated,
                                        shape: BoxShape.circle,
                                        border: Border.all(
                                          color: SolisColors.borderStrong,
                                          width: 0.9,
                                        ),
                                      ),
                                      child: const Icon(
                                        CupertinoIcons.antenna_radiowaves_left_right,
                                        color: SolisColors.inkPrimary,
                                        size: 19,
                                      ),
                                    ),
                                  ),
                                ] else
                                  Expanded(
                                    child: SolisPrimaryButton(
                                      label: s.scanWatches,
                                      icon: CupertinoIcons.antenna_radiowaves_left_right,
                                      onPressed: () =>
                                          showScanConnectSheet(context, controller),
                                    ),
                                  ),
                              ],
                            )
                          else
                            Row(
                              children: [
                                Expanded(
                                  child: _HardwareActionKey(
                                    icon: CupertinoIcons.arrow_2_circlepath,
                                    label: isTr ? 'Eşitle' : 'Sync',
                                    isLoading:
                                        controller.isSyncingTime || controller.isProbing,
                                    onTap: controller.isSyncingTime || controller.isProbing
                                        ? null
                                        : controller.syncWatchClockAndProbe,
                                  ),
                                ),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: _HardwareActionKey(
                                    icon: CupertinoIcons.sun_max,
                                    label: isTr ? 'Akış' : 'Flow',
                                    onTap: () => context.push('/flow'),
                                  ),
                                ),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: _HardwareActionKey(
                                    icon: CupertinoIcons.bell,
                                    label: isTr ? 'Saati Bul' : 'Ping',
                                    accentIcon: true,
                                    onTap: () => _handlePingWatch(isTr),
                                  ),
                                ),
                              ],
                            ),
                        ],
                      ),
                    ),
                  ),

                  // Inline Feedback Banner (error or status)
                  if (statusMsg != null) ...[
                    const SizedBox(height: 12),
                    _FeedbackPill(
                      message: statusMsg,
                      isError: isStatusErr,
                    ),
                  ],

                  const SizedBox(height: 16),

                  // Customizable & Reorderable Home Cards
                  ...() {
                    final sections = <Widget>[];
                    for (final cardId in controller.homeCardOrder) {
                      if (controller.hiddenHomeCards.contains(cardId)) continue;
                      Widget? card;
                      switch (cardId) {
                        case 'steps_ring':
                          card = Row(
                            children: [
                              Expanded(
                                flex: 7,
                                child: _HeartRateBentoCard(
                                  title: isTr ? 'Nabız' : 'Heart Rate',
                                  bpm: hrBpm,
                                  samples: hrSeries,
                                  isMeasuring: controller.isMeasuringLiveHr,
                                  onTap: () => context.go('/health'),
                                ),
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                flex: 5,
                                child: _StepsBentoCard(
                                  title: isTr ? 'Adım' : 'Steps',
                                  steps: steps,
                                  stepGoal: stepGoal,
                                  onTap: () => context.go('/health'),
                                ),
                              ),
                            ],
                          );
                          break;
                        case 'gps_tracker':
                          final lastGps = controller.gpsWorkouts.isNotEmpty ? controller.gpsWorkouts.first : null;
                          card = SolisGlassCard(
                            padding: const EdgeInsets.all(15),
                            accentGlow: controller.isGpsWorkoutActive,
                            onTap: () => context.push('/gps-workout'),
                            child: Row(
                              children: [
                                Container(
                                  width: 42,
                                  height: 42,
                                  decoration: BoxDecoration(
                                    color: SolisColors.vermilionSoft,
                                    borderRadius: BorderRadius.circular(12),
                                    border: Border.all(color: SolisColors.vermilion.withValues(alpha: 0.5)),
                                  ),
                                  child: const Icon(
                                    CupertinoIcons.map_pin_ellipse,
                                    color: SolisColors.vermilionBright,
                                    size: 20,
                                  ),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        controller.isGpsWorkoutActive
                                            ? (isTr ? 'Canlı GPS Rotası Kaydediliyor' : 'Recording Live GPS Route')
                                            : (isTr ? 'GPS Rota & Spor Takibi' : 'GPS Route Tracker'),
                                        style: const TextStyle(
                                          color: SolisColors.inkPrimary,
                                          fontSize: 14.5,
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        controller.isGpsWorkoutActive
                                            ? '${((controller.liveGpsState['distanceKm'] as num?)?.toDouble() ?? 0).toStringAsFixed(2)} km · ${isTr ? "Haritayı aç" : "Open map"}'
                                            : (lastGps != null
                                                ? '${lastGps.title} · ${lastGps.distanceKm.toStringAsFixed(2)} km'
                                                : (isTr
                                                    ? 'Strava tarzı canlı güzergah, km splitler & GPX'
                                                    : 'Live Strava-style route map, km splits & GPX')),
                                        style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12),
                                      ),
                                    ],
                                  ),
                                ),
                                const Icon(CupertinoIcons.chevron_forward, size: 15, color: SolisColors.vermilionBright),
                              ],
                            ),
                          );
                          break;
                        case 'biometrics':
                          card = Row(
                            children: [
                              Expanded(
                                flex: 5,
                                child: _Spo2BentoCard(
                                  title: 'SpO2',
                                  spo2: spo2,
                                  isMeasuring: controller.isMeasuringLiveSpo2,
                                  subtitle: isTr ? 'Kan Oksijeni' : 'Blood Oxygen',
                                  onTap: () => context.go('/health'),
                                ),
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                flex: 7,
                                child: _SleepBentoCard(
                                  title: isTr ? 'Uyku · REM' : 'Sleep · REM',
                                  sleep: sleep,
                                  isTr: isTr,
                                  onTap: () => context.go('/health'),
                                ),
                              ),
                            ],
                          );
                          break;
                        case 'media':
                          card = SolisGlassCard(
                            padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 13),
                            onTap: () => context.go('/health'),
                            child: Row(
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        isTr ? 'Kilo & VKİ' : 'Weight & BMI',
                                        style: const TextStyle(fontSize: 12, color: SolisColors.inkSecondary),
                                      ),
                                      const SizedBox(height: 3),
                                      Text(
                                        '${controller.currentWeightKg.toStringAsFixed(1)} kg · VKİ ${controller.currentBmi.toStringAsFixed(1)}',
                                        style: SolisTheme.mono(size: 13.5, weight: FontWeight.w700),
                                      ),
                                    ],
                                  ),
                                ),
                                Container(
                                  width: 1,
                                  height: 28,
                                  color: SolisColors.separator,
                                  margin: const EdgeInsets.symmetric(horizontal: 12),
                                ),
                                Column(
                                  crossAxisAlignment: CrossAxisAlignment.end,
                                  children: [
                                    Text(
                                      isTr ? 'Ayakta Kalma' : 'Standing',
                                      style: const TextStyle(fontSize: 12, color: SolisColors.inkSecondary),
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      '${controller.todayStandingHours} / 12 ${isTr ? "sa" : "hr"}',
                                      style: SolisTheme.mono(
                                        size: 13.5,
                                        weight: FontWeight.w700,
                                        color: SolisColors.signalEmerald,
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          );
                          break;
                        case 'active_dial':
                          if (sys != null && !sys.ignoringBatteryOptimizations) {
                            card = IosGroupedList(
                              children: [
                                IosSettingsRow(
                                  icon: CupertinoIcons.battery_25,
                                  iconColor: SolisColors.signalAmber,
                                  title: s.batteryOptTitle,
                                  subtitle: s.batteryOptNeeded,
                                  onTap: controller.requestBatteryExemption,
                                ),
                              ],
                            );
                          }
                          break;
                        case 'weather':
                          card = IosGroupedList(
                            children: [
                              IosSettingsRow(
                                icon: CupertinoIcons.sun_max_fill,
                                iconColor: SolisColors.inkPrimary,
                                title: isTr ? 'Günlük Akış' : 'Daily Flow',
                                subtitle: controller.weatherForecast != null
                                    ? '${controller.weatherForecast!.cityName} ${controller.weatherForecast!.currentTempC}° · ${isTr ? 'Hava · Medya · Kamera' : 'Weather · Media · Camera'}'
                                    : (isTr
                                        ? '7G Hava Durumu · Medya · Kamera'
                                        : '7D Weather · Media · Camera'),
                                onTap: () => context.push('/flow'),
                              ),
                            ],
                          );
                          break;
                        case 'quick_actions':
                          card = IosGroupedList(
                            children: [
                              IosSettingsRow(
                                icon: CupertinoIcons.shield_lefthalf_fill,
                                iconColor: SolisColors.signalEmerald,
                                title: s.watchProbeTitle,
                                subtitle: s.dfuShieldActive,
                                valueText: probe?.firmwareVersion != null ? 'MTU ${controller.mtu}' : null,
                                onTap: () => context.push('/probe'),
                              ),
                            ],
                          );
                          break;
                      }
                      if (card != null) {
                        sections.add(card);
                        sections.add(const SizedBox(height: 12));
                      }
                    }
                    return sections;
                  }(),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

class _SegmentedPowerBar extends StatelessWidget {
  const _SegmentedPowerBar({required this.percent, this.segments = 12});

  final int? percent;
  final int segments;

  @override
  Widget build(BuildContext context) {
    final pct = (percent ?? 0).clamp(0, 100);
    final litCount = percent == null ? 0 : ((pct / 100.0) * segments).ceil();
    final activeColor = pct <= 15
        ? SolisColors.signalCrimson
        : pct <= 30
            ? SolisColors.signalAmber
            : SolisColors.vermilion;

    return Row(
      children: List.generate(segments, (i) {
        final lit = i < litCount;
        return Expanded(
          child: Container(
            height: 6,
            margin: EdgeInsets.only(right: i == segments - 1 ? 0 : 3),
            decoration: BoxDecoration(
              color: lit ? activeColor : SolisColors.surfaceElevated,
              borderRadius: BorderRadius.circular(2),
            ),
          ),
        );
      }),
    );
  }
}

class _ConnectionPill extends StatelessWidget {
  const _ConnectionPill({
    required this.controller,
    required this.battery,
    required this.isConnecting,
    required this.onTap,
  });

  final SolisWatchController controller;
  final int? battery;
  final bool isConnecting;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final active = controller.isConnected;
    final label = active
        ? controller.s.connected
        : isConnecting
            ? controller.s.connecting
            : controller.s.disconnected;

    return SolisBouncyTap(
      pressedScale: 0.96,
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: SolisColors.surfaceShell,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(
            color: active
                ? SolisColors.signalEmerald.withValues(alpha: 0.35)
                : SolisColors.borderStrong,
            width: 0.9,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (isConnecting)
              const SolisLoadingIndicator(radius: 6, color: SolisColors.signalAmber)
            else
              SolisPulseBeacon(
                color: active ? SolisColors.signalEmerald : SolisColors.inkMuted,
                size: 7.5,
                active: active,
              ),
            const SizedBox(width: 7),
            Text(
              label,
              style: const TextStyle(
                color: SolisColors.inkPrimary,
                fontSize: 12,
                fontWeight: FontWeight.w600,
                letterSpacing: -0.1,
              ),
            ),
            if (active && battery != null) ...[
              const SizedBox(width: 6),
              Text(
                '$battery%',
                style: SolisTheme.mono(
                  size: 11.5,
                  weight: FontWeight.w700,
                  color: SolisColors.inkSecondary,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _FeedbackPill extends StatelessWidget {
  const _FeedbackPill({required this.message, required this.isError});

  final String message;
  final bool isError;

  @override
  Widget build(BuildContext context) {
    final tone = isError ? SolisColors.signalCrimson : SolisColors.signalEmerald;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
      decoration: BoxDecoration(
        color: SolisColors.surfaceShell,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: tone.withValues(alpha: 0.35), width: 0.9),
      ),
      child: Row(
        children: [
          Icon(
            isError
                ? CupertinoIcons.exclamationmark_circle_fill
                : CupertinoIcons.checkmark_circle_fill,
            color: tone,
            size: 17,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: const TextStyle(
                color: SolisColors.inkPrimary,
                fontSize: 13,
                height: 1.32,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _StepsBentoCard extends StatelessWidget {
  const _StepsBentoCard({
    required this.title,
    required this.steps,
    required this.stepGoal,
    required this.onTap,
  });

  final String title;
  final int steps;
  final int stepGoal;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final ratio = (steps / stepGoal).clamp(0.0, 1.0);
    final pct = (ratio * 100).round();
    return SolisGlassCard(
      padding: const EdgeInsets.all(15),
      borderRadius: 22,
      onTap: onTap,
      child: SizedBox(
        height: 112,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    color: SolisColors.inkSecondary,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    letterSpacing: -0.15,
                  ),
                ),
                const Spacer(),
                if (steps > 0)
                  Text(
                    '%$pct',
                    style: SolisTheme.mono(
                      size: 11,
                      weight: FontWeight.w600,
                      color: SolisColors.vermilion,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 10),
            if (steps > 0)
              SolisAnimatedNumber(
                value: steps,
                formatThousands: true,
                style: SolisTheme.mono(
                  size: 25,
                  weight: FontWeight.w700,
                  color: SolisColors.inkPrimary,
                  letterSpacing: -1.0,
                ),
              )
            else
              Text(
                '—',
                style: SolisTheme.mono(
                  size: 25,
                  weight: FontWeight.w700,
                  color: SolisColors.inkMuted,
                ),
              ),
            const Spacer(),
            SolisSmoothProgressBar(
              value: ratio,
              color: SolisColors.vermilion,
              height: 5,
            ),
          ],
        ),
      ),
    );
  }
}

class _HeartRateBentoCard extends StatelessWidget {
  const _HeartRateBentoCard({
    required this.title,
    required this.bpm,
    required this.samples,
    required this.isMeasuring,
    required this.onTap,
  });

  final String title;
  final int? bpm;
  final List<HrSampleRecord> samples;
  final bool isMeasuring;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final valid = samples.where((e) => e.bpm > 0).toList();
    int? minBpm;
    int? maxBpm;
    for (final s in valid) {
      minBpm = minBpm == null ? s.bpm : math.min(minBpm, s.bpm);
      maxBpm = maxBpm == null ? s.bpm : math.max(maxBpm, s.bpm);
    }

    return SolisGlassCard(
      padding: const EdgeInsets.all(15),
      borderRadius: 22,
      onTap: onTap,
      child: SizedBox(
        height: 112,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    color: SolisColors.inkSecondary,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    letterSpacing: -0.15,
                  ),
                ),
                const SizedBox(width: 6),
                if (isMeasuring)
                  const SolisHeartbeatIcon(
                    icon: CupertinoIcons.heart_fill,
                    color: SolisColors.vermilion,
                    size: 13,
                    beating: true,
                  ),
                const Spacer(),
                if (minBpm != null && maxBpm != null)
                  Text(
                    '$minBpm–$maxBpm',
                    style: SolisTheme.mono(
                      size: 11,
                      weight: FontWeight.w600,
                      color: SolisColors.inkMuted,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 8),
            if (bpm != null)
              Row(
                crossAxisAlignment: CrossAxisAlignment.baseline,
                textBaseline: TextBaseline.alphabetic,
                children: [
                  SolisAnimatedNumber(
                    value: bpm!,
                    style: SolisTheme.mono(
                      size: 28,
                      weight: FontWeight.w700,
                      color: SolisColors.inkPrimary,
                      letterSpacing: -1.1,
                    ),
                  ),
                  const SizedBox(width: 5),
                  Text(
                    'BPM',
                    style: SolisTheme.mono(
                      size: 11.5,
                      weight: FontWeight.w700,
                      color: SolisColors.vermilion,
                    ),
                  ),
                ],
              )
            else
              Text(
                '—',
                style: SolisTheme.mono(
                  size: 26,
                  weight: FontWeight.w700,
                  color: SolisColors.inkMuted,
                ),
              ),
            const Spacer(),
            SizedBox(
              height: 22,
              width: double.infinity,
              child: CustomPaint(
                painter: _MiniHrSparklinePainter(samples: samples),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _MiniHrSparklinePainter extends CustomPainter {
  const _MiniHrSparklinePainter({required this.samples});

  final List<HrSampleRecord> samples;

  @override
  void paint(Canvas canvas, Size size) {
    final valid = samples.where((e) => e.bpm > 0).toList();
    if (valid.length < 2) {
      canvas.drawLine(
        Offset(0, size.height * 0.68),
        Offset(size.width, size.height * 0.68),
        Paint()
          ..color = SolisColors.surfaceElevated
          ..strokeWidth = 1.5
          ..strokeCap = StrokeCap.round,
      );
      return;
    }

    final recent = valid.length > 28 ? valid.sublist(valid.length - 28) : valid;
    var minBpm = recent.first.bpm;
    var maxBpm = recent.first.bpm;
    for (final s in recent) {
      minBpm = math.min(minBpm, s.bpm);
      maxBpm = math.max(maxBpm, s.bpm);
    }
    final span = math.max(12, maxBpm - minBpm).toDouble();

    final path = Path();
    Offset lastPt = Offset.zero;
    for (var i = 0; i < recent.length; i++) {
      final x = (i / (recent.length - 1)) * size.width;
      final norm = ((recent[i].bpm - minBpm) / span).clamp(0.0, 1.0);
      final y = size.height - 3 - norm * (size.height - 6);
      lastPt = Offset(x, y);
      if (i == 0) {
        path.moveTo(x, y);
      } else {
        path.lineTo(x, y);
      }
    }

    canvas.drawPath(
      path,
      Paint()
        ..color = SolisColors.vermilion
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.8
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
    canvas.drawCircle(lastPt, 2.5, Paint()..color = SolisColors.inkPrimary);
  }

  @override
  bool shouldRepaint(covariant _MiniHrSparklinePainter oldDelegate) =>
      oldDelegate.samples != samples;
}

class _SleepBentoCard extends StatelessWidget {
  const _SleepBentoCard({
    required this.title,
    required this.sleep,
    required this.isTr,
    required this.onTap,
  });

  final String title;
  final SleepNightRecord? sleep;
  final bool isTr;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final hours = sleep != null ? sleep!.totalMin ~/ 60 : 0;
    final mins = sleep != null ? sleep!.totalMin % 60 : 0;
    final total = sleep != null
        ? math.max(1, sleep!.deepMin + sleep!.lightMin + sleep!.remMin)
        : 0;

    return SolisGlassCard(
      padding: const EdgeInsets.all(15),
      borderRadius: 22,
      onTap: onTap,
      child: SizedBox(
        height: 112,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    color: SolisColors.inkSecondary,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    letterSpacing: -0.15,
                  ),
                ),
                const Spacer(),
                if (sleep != null && sleep!.remMin > 0)
                  Text(
                    'REM ${sleep!.remMin}${isTr ? 'dk' : 'm'}',
                    style: SolisTheme.mono(
                      size: 10.5,
                      weight: FontWeight.w600,
                      color: SolisColors.inkMuted,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 9),
            if (sleep != null && sleep!.totalMin > 0)
              RichText(
                maxLines: 1,
                text: TextSpan(
                  style: SolisTheme.mono(size: 25, weight: FontWeight.w700),
                  children: [
                    TextSpan(
                      text: '$hours',
                      style: SolisTheme.mono(
                        size: 26,
                        weight: FontWeight.w700,
                        color: SolisColors.inkPrimary,
                        letterSpacing: -0.9,
                      ),
                    ),
                    TextSpan(
                      text: isTr ? 's ' : 'h ',
                      style: SolisTheme.mono(
                        size: 13,
                        weight: FontWeight.w600,
                        color: SolisColors.inkSecondary,
                      ),
                    ),
                    TextSpan(
                      text: mins.toString().padLeft(2, '0'),
                      style: SolisTheme.mono(
                        size: 26,
                        weight: FontWeight.w700,
                        color: SolisColors.inkPrimary,
                        letterSpacing: -0.9,
                      ),
                    ),
                    TextSpan(
                      text: isTr ? 'dk' : 'm',
                      style: SolisTheme.mono(
                        size: 13,
                        weight: FontWeight.w600,
                        color: SolisColors.inkSecondary,
                      ),
                    ),
                  ],
                ),
              )
            else
              Text(
                '—',
                style: SolisTheme.mono(
                  size: 26,
                  weight: FontWeight.w700,
                  color: SolisColors.inkMuted,
                ),
              ),
            const Spacer(),
            ClipRRect(
              borderRadius: BorderRadius.circular(4),
              child: SizedBox(
                height: 6,
                child: total > 0
                    ? Row(
                        children: [
                          if (sleep!.deepMin > 0)
                            Expanded(
                              flex: sleep!.deepMin,
                              child: const ColoredBox(color: SolisColors.inkPrimary),
                            ),
                          if (sleep!.lightMin > 0)
                            Expanded(
                              flex: sleep!.lightMin,
                              child: const ColoredBox(color: SolisColors.steelBlue),
                            ),
                          if (sleep!.remMin > 0)
                            Expanded(
                              flex: sleep!.remMin,
                              child: const ColoredBox(color: SolisColors.vermilion),
                            ),
                        ],
                      )
                    : const ColoredBox(
                        color: SolisColors.surfaceElevated,
                        child: SizedBox.expand(),
                      ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Spo2BentoCard extends StatelessWidget {
  const _Spo2BentoCard({
    required this.title,
    required this.spo2,
    required this.isMeasuring,
    required this.subtitle,
    required this.onTap,
  });

  final String title;
  final int? spo2;
  final bool isMeasuring;
  final String subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final norm = spo2 != null ? ((spo2! - 85) / 15.0).clamp(0.0, 1.0) : 0.0;
    return SolisGlassCard(
      padding: const EdgeInsets.all(15),
      borderRadius: 22,
      onTap: onTap,
      child: SizedBox(
        height: 112,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    color: SolisColors.inkSecondary,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    letterSpacing: -0.15,
                  ),
                ),
                if (isMeasuring) ...[
                  const Spacer(),
                  const SolisLoadingIndicator(radius: 6, color: SolisColors.vermilion),
                ],
              ],
            ),
            const SizedBox(height: 9),
            if (spo2 != null)
              SolisAnimatedNumber(
                value: spo2!,
                prefix: '%',
                style: SolisTheme.mono(
                  size: 26,
                  weight: FontWeight.w700,
                  color: SolisColors.inkPrimary,
                  letterSpacing: -1.0,
                ),
              )
            else
              Text(
                '—',
                style: SolisTheme.mono(
                  size: 26,
                  weight: FontWeight.w700,
                  color: SolisColors.inkMuted,
                ),
              ),
            const Spacer(),
            if (spo2 != null)
              SolisSmoothProgressBar(
                value: norm,
                color: SolisColors.signalEmerald,
                height: 5,
              )
            else
              Text(
                subtitle,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  color: SolisColors.inkMuted,
                  fontSize: 11.5,
                  fontWeight: FontWeight.w500,
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _HardwareActionKey extends StatelessWidget {
  const _HardwareActionKey({
    required this.icon,
    required this.label,
    required this.onTap,
    this.isLoading = false,
    this.accentIcon = false,
  });

  final IconData icon;
  final String label;
  final VoidCallback? onTap;
  final bool isLoading;
  final bool accentIcon;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.96,
      onTap: onTap,
      child: Container(
        height: 42,
        padding: const EdgeInsets.symmetric(horizontal: 10),
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(11),
          border: Border.all(color: SolisColors.borderStrong, width: 0.8),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (isLoading)
              const SolisLoadingIndicator(radius: 7, color: SolisColors.vermilion)
            else
              Icon(
                icon,
                size: 15,
                color: accentIcon ? SolisColors.vermilion : SolisColors.inkPrimary,
              ),
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  color: SolisColors.inkPrimary,
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                  letterSpacing: -0.15,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
