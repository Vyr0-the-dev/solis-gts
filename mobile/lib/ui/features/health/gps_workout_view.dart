import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart' hide Path;
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/health_models.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

enum _GpsMapStyle { dark, street, offline }

class _OutdoorSportChoice {
  const _OutdoorSportChoice(this.sportId, this.tr, this.en, this.icon);
  final int sportId;
  final String tr;
  final String en;
  final IconData icon;
}

const _outdoorSports = <_OutdoorSportChoice>[
  _OutdoorSportChoice(1, 'Koşu', 'Run', CupertinoIcons.flame_fill),
  _OutdoorSportChoice(3, 'Yürüyüş', 'Walk', CupertinoIcons.person_fill),
  _OutdoorSportChoice(5, 'Bisiklet', 'Ride', CupertinoIcons.speedometer),
  _OutdoorSportChoice(11, 'Doğa Yürüyüşü', 'Hike', CupertinoIcons.compass_fill),
];

String formatGpsDuration(int sec) {
  final s = sec < 0 ? 0 : sec;
  final h = s ~/ 3600;
  final m = (s % 3600) ~/ 60;
  final rem = s % 60;
  if (h > 0) {
    return '${h.toString().padLeft(2, '0')}:${m.toString().padLeft(2, '0')}:${rem.toString().padLeft(2, '0')}';
  }
  return '${m.toString().padLeft(2, '0')}:${rem.toString().padLeft(2, '0')}';
}

String formatGpsPace(int paceSec) {
  if (paceSec <= 0 || paceSec > 3599) return '--:--';
  final m = paceSec ~/ 60;
  final s = paceSec % 60;
  return "$m'${s.toString().padLeft(2, '0')}\"";
}

/// Strava-grade GPS Outdoor Route Tracker & Saved Route Analyzer.
/// Tracks real GPS routes via native `SolisGpsTracker` (screen-off safe) and relays
/// live distance/pace/calories to QCY Watch GTS over `FD 44`.
class GpsWorkoutView extends StatefulWidget {
  const GpsWorkoutView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<GpsWorkoutView> createState() => _GpsWorkoutViewState();
}

class _GpsWorkoutViewState extends State<GpsWorkoutView> {
  final MapController _mapController = MapController();
  int _selectedSportId = 1;
  bool _syncToWatch = true;
  bool _autoFollow = true;
  _GpsMapStyle _mapStyle = _GpsMapStyle.dark;
  int _lastFollowedCount = 0;

  @override
  void initState() {
    super.initState();
    widget.controller.syncLiveGpsStateFromNative();
    widget.controller.addListener(_onControllerChanged);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onControllerChanged);
    super.dispose();
  }

  void _onControllerChanged() {
    if (!mounted) return;
    final pts = widget.controller.liveGpsPoints;
    if (_autoFollow && pts.isNotEmpty && pts.length != _lastFollowedCount && _mapStyle != _GpsMapStyle.offline) {
      _lastFollowedCount = pts.length;
      final last = pts.last;
      try {
        _mapController.move(LatLng(last.lat, last.lng), _mapController.camera.zoom.clamp(15.0, 18.0));
      } catch (_) {}
    }
  }

  LatLng _defaultCenter() {
    final pts = widget.controller.liveGpsPoints;
    if (pts.isNotEmpty) return LatLng(pts.last.lat, pts.last.lng);
    return LatLng(widget.controller.weatherLat, widget.controller.weatherLon);
  }

  List<({int km, LatLng point})> _kmMarkers(List<GpsTrackPointRecord> pts) {
    final out = <({int km, LatLng point})>[];
    var nextKm = 1;
    for (final pt in pts) {
      if (pt.cumDistanceM >= nextKm * 1000.0) {
        out.add((km: nextKm, point: LatLng(pt.lat, pt.lng)));
        nextKm++;
      }
    }
    return out;
  }

  Future<void> _finishWorkoutDialog() async {
    final c = widget.controller;
    final isTr = c.s.isTr;
    final titleCtrl = TextEditingController();
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: SolisColors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: const BorderSide(color: SolisColors.borderStrong),
        ),
        title: Text(isTr ? 'Antrenmanı Bitir & Kaydet' : 'Finish & Save Workout'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              isTr ? 'İsteğe bağlı rota adı ver (boş bırakırsan otomatik adlandırılır):' : 'Optional activity title:',
              style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 13),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: titleCtrl,
              style: const TextStyle(color: SolisColors.inkPrimary),
              decoration: InputDecoration(
                hintText: isTr ? 'Örn: Sahil Akşam Koşusu' : 'e.g. Evening Coastal Run',
                hintStyle: const TextStyle(color: SolisColors.inkMuted),
                filled: true,
                fillColor: SolisColors.surfaceElevated,
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: Text(isTr ? 'Devam Et' : 'Keep Going', style: const TextStyle(color: SolisColors.inkSecondary)),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: SolisColors.vermilion),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: Text(isTr ? 'Kaydet' : 'Save'),
          ),
        ],
      ),
    );
    if (confirm != true || !mounted) return;
    final saved = await c.stopAndSaveGpsWorkout(customTitle: titleCtrl.text, syncToWatch: _syncToWatch);
    if (saved != null && mounted) {
      Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => GpsWorkoutDetailView(workout: saved, controller: c),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.controller,
      builder: (context, _) {
        final c = widget.controller;
        final isTr = c.s.isTr;
        final active = c.isGpsWorkoutActive;
        final paused = c.isGpsWorkoutPaused;
        final st = c.liveGpsState;
        final pts = c.liveGpsPoints;
        final latLngs = pts.map((p) => LatLng(p.lat, p.lng)).toList(growable: false);
        final distKm = (st['distanceKm'] as num?)?.toDouble() ?? 0.0;
        final durSec = (st['durationSec'] as num?)?.toInt() ?? 0;
        final avgPace = (st['avgPaceSec'] as num?)?.toInt() ?? 0;
        final curPace = (st['currentPaceSec'] as num?)?.toInt() ?? 0;
        final curSpeed = (st['currentSpeedKmh'] as num?)?.toDouble() ?? 0.0;
        final elevGain = (st['elevationGainM'] as num?)?.toDouble() ?? 0.0;
        final calories = (st['calories'] as num?)?.toInt() ?? 0;
        final latestHr = (st['latestHr'] as num?)?.toInt() ?? (c.liveHrBpm ?? 0);
        final lastAcc = pts.isNotEmpty ? pts.last.accuracyM : 0.0;
        final kmPins = _kmMarkers(pts);

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          appBar: AppBar(
            backgroundColor: SolisColors.canvasBlack,
            elevation: 0,
            title: Row(
              children: [
                Text(
                  isTr ? 'GPS Rota & Spor' : 'GPS Route Tracker',
                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
                ),
                const SizedBox(width: 8),
                if (active)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: paused ? SolisColors.signalAmber.withValues(alpha: 0.2) : SolisColors.vermilionSoft,
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(
                        color: paused ? SolisColors.signalAmber : SolisColors.vermilion,
                        width: 0.9,
                      ),
                    ),
                    child: Text(
                      paused ? (isTr ? 'DURAKLATILDI' : 'PAUSED') : (isTr ? 'CANLI KAYIT' : 'RECORDING'),
                      style: SolisTheme.mono(
                        size: 9.5,
                        weight: FontWeight.w700,
                        color: paused ? SolisColors.signalAmber : SolisColors.vermilionBright,
                      ),
                    ),
                  ),
              ],
            ),
            actions: [
              PopupMenuButton<_GpsMapStyle>(
                icon: const Icon(CupertinoIcons.map, color: SolisColors.inkPrimary, size: 20),
                color: SolisColors.surfaceElevated,
                onSelected: (v) => setState(() => _mapStyle = v),
                itemBuilder: (_) => [
                  PopupMenuItem(
                    value: _GpsMapStyle.dark,
                    child: Text(isTr ? 'Koyu Harita (OLED)' : 'Dark Map (OLED)'),
                  ),
                  PopupMenuItem(
                    value: _GpsMapStyle.street,
                    child: Text(isTr ? 'Sokak Haritası (OSM)' : 'Street Map (OSM)'),
                  ),
                  PopupMenuItem(
                    value: _GpsMapStyle.offline,
                    child: Text(isTr ? 'Çevrimdışı Saf Rota' : 'Offline Pure Route'),
                  ),
                ],
              ),
            ],
          ),
          body: CustomScrollView(
            physics: const BouncingScrollPhysics(parent: AlwaysScrollableScrollPhysics()),
            slivers: [
              // 1. Live Interactive Route Map Card
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 4, 16, 12),
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(22),
                    child: Container(
                      height: 310,
                      decoration: BoxDecoration(
                        color: const Color(0xFF0D0F14),
                        border: Border.all(color: SolisColors.borderStrong, width: 1),
                        borderRadius: BorderRadius.circular(22),
                      ),
                      child: Stack(
                        children: [
                          if (_mapStyle == _GpsMapStyle.offline)
                            Positioned.fill(
                              child: CustomPaint(
                                painter: _RouteVectorCanvasPainter(
                                  points: pts,
                                  strokeColor: SolisColors.vermilionBright,
                                  showGrid: true,
                                ),
                              ),
                            )
                          else
                            Positioned.fill(
                              child: FlutterMap(
                                mapController: _mapController,
                                options: MapOptions(
                                  initialCenter: _defaultCenter(),
                                  initialZoom: 15.5,
                                  backgroundColor: const Color(0xFF0D0F14),
                                  onPositionChanged: (_, hasGesture) {
                                    if (hasGesture && _autoFollow) {
                                      setState(() => _autoFollow = false);
                                    }
                                  },
                                ),
                                children: [
                                  TileLayer(
                                    urlTemplate: _mapStyle == _GpsMapStyle.dark
                                        ? 'https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png'
                                        : 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                                    userAgentPackageName: 'com.solis.solis_gts',
                                    maxNativeZoom: 19,
                                  ),
                                  if (latLngs.length >= 2)
                                    PolylineLayer(
                                      polylines: [
                                        Polyline(
                                          points: latLngs,
                                          strokeWidth: 7.5,
                                          color: Colors.black.withValues(alpha: 0.55),
                                        ),
                                        Polyline(
                                          points: latLngs,
                                          strokeWidth: 4.5,
                                          color: SolisColors.vermilionBright,
                                        ),
                                      ],
                                    ),
                                  MarkerLayer(
                                    markers: [
                                      if (latLngs.isNotEmpty)
                                        Marker(
                                          point: latLngs.first,
                                          width: 18,
                                          height: 18,
                                          child: Container(
                                            decoration: BoxDecoration(
                                              color: SolisColors.signalEmerald,
                                              shape: BoxShape.circle,
                                              border: Border.all(color: Colors.white, width: 2.5),
                                            ),
                                          ),
                                        ),
                                      for (final pin in kmPins)
                                        Marker(
                                          point: pin.point,
                                          width: 24,
                                          height: 24,
                                          child: Container(
                                            alignment: Alignment.center,
                                            decoration: BoxDecoration(
                                              color: SolisColors.surfaceShell,
                                              shape: BoxShape.circle,
                                              border: Border.all(color: SolisColors.vermilion, width: 1.8),
                                            ),
                                            child: Text(
                                              '${pin.km}',
                                              style: SolisTheme.mono(size: 10, weight: FontWeight.w800),
                                            ),
                                          ),
                                        ),
                                      if (latLngs.isNotEmpty)
                                        Marker(
                                          point: latLngs.last,
                                          width: 22,
                                          height: 22,
                                          child: Container(
                                            decoration: BoxDecoration(
                                              color: SolisColors.vermilion,
                                              shape: BoxShape.circle,
                                              border: Border.all(color: Colors.white, width: 2.8),
                                              boxShadow: const [
                                                BoxShadow(color: SolisColors.vermilionGlow, blurRadius: 12, spreadRadius: 3),
                                              ],
                                            ),
                                          ),
                                        ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          // Top-left GPS accuracy pill
                          Positioned(
                            top: 12,
                            left: 12,
                            child: Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                              decoration: BoxDecoration(
                                color: SolisColors.canvasBlack.withValues(alpha: 0.84),
                                borderRadius: BorderRadius.circular(999),
                                border: Border.all(color: SolisColors.borderStrong),
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(
                                    CupertinoIcons.location_fill,
                                    size: 12,
                                    color: pts.isEmpty
                                        ? SolisColors.inkMuted
                                        : (lastAcc <= 15 ? SolisColors.signalEmerald : SolisColors.signalAmber),
                                  ),
                                  const SizedBox(width: 5),
                                  Text(
                                    pts.isEmpty
                                        ? (active ? (isTr ? 'GPS aranıyor…' : 'Acquiring GPS…') : 'GPS')
                                        : 'GPS ±${lastAcc.round()}m · ${pts.length} pt',
                                    style: SolisTheme.mono(size: 10.5, color: SolisColors.inkPrimary),
                                  ),
                                ],
                              ),
                            ),
                          ),
                          // Top-right recenter button
                          if (_mapStyle != _GpsMapStyle.offline)
                            Positioned(
                              top: 10,
                              right: 10,
                              child: SolisBouncyTap(
                                onTap: () {
                                  setState(() => _autoFollow = true);
                                  _mapController.move(_defaultCenter(), 16.0);
                                },
                                child: Container(
                                  width: 36,
                                  height: 36,
                                  decoration: BoxDecoration(
                                    color: SolisColors.canvasBlack.withValues(alpha: 0.86),
                                    borderRadius: BorderRadius.circular(11),
                                    border: Border.all(
                                      color: _autoFollow ? SolisColors.vermilion : SolisColors.borderStrong,
                                    ),
                                  ),
                                  child: Icon(
                                    CupertinoIcons.scope,
                                    size: 17,
                                    color: _autoFollow ? SolisColors.vermilionBright : SolisColors.inkPrimary,
                                  ),
                                ),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),

              // 2. Strava-style Giant Live Telemetry HUD
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  child: SolisGlassCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    isTr ? 'MESAFE' : 'DISTANCE',
                                    style: SolisTheme.mono(size: 10, color: SolisColors.inkMuted, letterSpacing: 0.9),
                                  ),
                                  const SizedBox(height: 2),
                                  Row(
                                    crossAxisAlignment: CrossAxisAlignment.baseline,
                                    textBaseline: TextBaseline.alphabetic,
                                    children: [
                                      Text(
                                        distKm.toStringAsFixed(2),
                                        style: SolisTheme.mono(size: 38, weight: FontWeight.w800, height: 1.0),
                                      ),
                                      const SizedBox(width: 6),
                                      Text(
                                        'km',
                                        style: SolisTheme.mono(size: 15, color: SolisColors.vermilionBright),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.end,
                              children: [
                                Text(
                                  isTr ? 'SÜRE' : 'TIME',
                                  style: SolisTheme.mono(size: 10, color: SolisColors.inkMuted, letterSpacing: 0.9),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  formatGpsDuration(durSec),
                                  style: SolisTheme.mono(size: 26, weight: FontWeight.w700, height: 1.1),
                                ),
                              ],
                            ),
                          ],
                        ),
                        const SizedBox(height: 14),
                        const Divider(height: 1, color: SolisColors.separator),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            _GpsMetricCell(
                              label: isTr ? 'ORT. TEMPO' : 'AVG PACE',
                              value: formatGpsPace(avgPace),
                              unit: '/km',
                            ),
                            _GpsMetricCell(
                              label: isTr ? 'ANLIK HIZ' : 'SPEED',
                              value: curSpeed.toStringAsFixed(1),
                              unit: 'km/s',
                            ),
                            _GpsMetricCell(
                              label: isTr ? 'YÜKSELTİ' : 'ELEVATION',
                              value: '+${elevGain.round()}',
                              unit: 'm',
                            ),
                            _GpsMetricCell(
                              label: isTr ? 'KALORİ' : 'KCAL',
                              value: '$calories',
                              unit: latestHr > 0 ? '· $latestHr♥' : 'kcal',
                            ),
                          ],
                        ),
                        if (active && curPace > 0) ...[
                          const SizedBox(height: 8),
                          Text(
                            isTr
                                ? 'Anlık tempo: ${formatGpsPace(curPace)} /km'
                                : 'Current pace: ${formatGpsPace(curPace)} /km',
                            style: SolisTheme.mono(size: 11, color: SolisColors.inkSecondary),
                          ),
                        ],
                        const SizedBox(height: 14),
                        if (!active) ...[
                          SizedBox(
                            height: 38,
                            child: ListView.separated(
                              scrollDirection: Axis.horizontal,
                              itemCount: _outdoorSports.length,
                              separatorBuilder: (_, _) => const SizedBox(width: 8),
                              itemBuilder: (_, idx) {
                                final sp = _outdoorSports[idx];
                                final sel = sp.sportId == _selectedSportId;
                                return SolisBouncyTap(
                                  onTap: () => setState(() => _selectedSportId = sp.sportId),
                                  child: Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 13),
                                    decoration: BoxDecoration(
                                      color: sel ? SolisColors.selectionSurface : SolisColors.surfaceElevated,
                                      borderRadius: BorderRadius.circular(11),
                                      border: Border.all(
                                        color: sel ? SolisColors.vermilion : SolisColors.border,
                                      ),
                                    ),
                                    child: Row(
                                      children: [
                                        Icon(
                                          sp.icon,
                                          size: 14,
                                          color: sel ? SolisColors.vermilionBright : SolisColors.inkSecondary,
                                        ),
                                        const SizedBox(width: 6),
                                        Text(
                                          isTr ? sp.tr : sp.en,
                                          style: TextStyle(
                                            fontSize: 12.5,
                                            fontWeight: FontWeight.w700,
                                            color: sel ? SolisColors.inkPrimary : SolisColors.inkSecondary,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                );
                              },
                            ),
                          ),
                          const SizedBox(height: 10),
                          if (c.isConnected)
                            Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    isTr ? 'Saate canlı GPS verisi pasla (FD 44)' : 'Relay live GPS stats to watch (FD 44)',
                                    style: const TextStyle(fontSize: 12.5, color: SolisColors.inkSecondary),
                                  ),
                                ),
                                CupertinoSwitch(
                                  value: _syncToWatch,
                                  activeTrackColor: SolisColors.vermilion,
                                  onChanged: (v) => setState(() => _syncToWatch = v),
                                ),
                              ],
                            ),
                          const SizedBox(height: 10),
                          SizedBox(
                            width: double.infinity,
                            child: FilledButton.icon(
                              style: FilledButton.styleFrom(
                                backgroundColor: SolisColors.vermilion,
                                padding: const EdgeInsets.symmetric(vertical: 14),
                                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                              ),
                              onPressed: () {
                                HapticFeedback.mediumImpact();
                                c.startGpsWorkout(sportId: _selectedSportId, syncToWatch: _syncToWatch);
                              },
                              icon: const Icon(CupertinoIcons.play_fill, size: 18),
                              label: Text(
                                isTr ? 'GPS Antrenmanını Başlat' : 'Start GPS Workout',
                                style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w800),
                              ),
                            ),
                          ),
                        ] else ...[
                          Row(
                            children: [
                              Expanded(
                                child: FilledButton.icon(
                                  style: FilledButton.styleFrom(
                                    backgroundColor: paused ? SolisColors.signalEmerald : SolisColors.surfaceElevated,
                                    foregroundColor: Colors.white,
                                    padding: const EdgeInsets.symmetric(vertical: 14),
                                    shape: RoundedRectangleBorder(
                                      borderRadius: BorderRadius.circular(14),
                                      side: BorderSide(
                                        color: paused ? SolisColors.signalEmerald : SolisColors.borderStrong,
                                      ),
                                    ),
                                  ),
                                  onPressed: () {
                                    HapticFeedback.lightImpact();
                                    c.togglePauseGpsWorkout(syncToWatch: _syncToWatch);
                                  },
                                  icon: Icon(paused ? CupertinoIcons.play_fill : CupertinoIcons.pause_fill, size: 17),
                                  label: Text(
                                    paused ? (isTr ? 'Devam Et' : 'Resume') : (isTr ? 'Duraklat' : 'Pause'),
                                    style: const TextStyle(fontWeight: FontWeight.w800),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 10),
                              Expanded(
                                child: FilledButton.icon(
                                  style: FilledButton.styleFrom(
                                    backgroundColor: SolisColors.vermilion,
                                    padding: const EdgeInsets.symmetric(vertical: 14),
                                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                                  ),
                                  onPressed: () {
                                    HapticFeedback.heavyImpact();
                                    _finishWorkoutDialog();
                                  },
                                  icon: const Icon(CupertinoIcons.stop_fill, size: 17),
                                  label: Text(
                                    isTr ? 'Bitir & Kaydet' : 'Finish',
                                    style: const TextStyle(fontWeight: FontWeight.w800),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
              ),

              // 3. Saved GPS Workouts History (Strava Feed Style)
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(18, 18, 18, 8),
                  child: Row(
                    children: [
                      Text(
                        isTr ? 'KAYITLI GPS ROTALARI' : 'SAVED GPS ROUTES',
                        style: SolisTheme.mono(size: 11, color: SolisColors.inkMuted, letterSpacing: 1.0),
                      ),
                      const Spacer(),
                      Text(
                        '${c.gpsWorkouts.length}',
                        style: SolisTheme.mono(size: 11, color: SolisColors.vermilionBright),
                      ),
                    ],
                  ),
                ),
              ),
              if (c.gpsWorkouts.isEmpty)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    child: SolisGlassCard(
                      child: Row(
                        children: [
                          const Icon(CupertinoIcons.map_pin_ellipse, color: SolisColors.inkMuted, size: 22),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              isTr
                                  ? 'Henüz kayıtlı GPS rotası yok. Yukarıdan koşu/yürüyüş/bisiklet başlattığında güzergahın, km splitlerin ve yükselti profilin burada saklanır.'
                                  : 'No GPS routes recorded yet. Start an outdoor run, walk, or ride above to save your route, km splits, and elevation profile.',
                              style: const TextStyle(fontSize: 12.5, color: SolisColors.inkSecondary, height: 1.4),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                )
              else
                SliverList(
                  delegate: SliverChildBuilderDelegate(
                    (context, idx) {
                      final w = c.gpsWorkouts[idx];
                      final dt = w.startTime;
                      final dateStr =
                          '${dt.day.toString().padLeft(2, '0')}.${dt.month.toString().padLeft(2, '0')}.${dt.year} · ${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}';
                      return Padding(
                        padding: const EdgeInsets.fromLTRB(16, 0, 16, 10),
                        child: SolisBouncyTap(
                          onTap: () {
                            Navigator.of(context).push(
                              MaterialPageRoute<void>(
                                builder: (_) => GpsWorkoutDetailView(workout: w, controller: c),
                              ),
                            );
                          },
                          child: SolisGlassCard(
                            child: Row(
                              children: [
                                // Strava-style mini route polyline thumbnail
                                Container(
                                  width: 72,
                                  height: 72,
                                  decoration: BoxDecoration(
                                    color: SolisColors.canvasBlack,
                                    borderRadius: BorderRadius.circular(14),
                                    border: Border.all(color: SolisColors.borderStrong),
                                  ),
                                  child: ClipRRect(
                                    borderRadius: BorderRadius.circular(13),
                                    child: CustomPaint(
                                      painter: _RouteVectorCanvasPainter(
                                        points: w.points,
                                        strokeColor: SolisColors.vermilionBright,
                                        showGrid: false,
                                      ),
                                    ),
                                  ),
                                ),
                                const SizedBox(width: 14),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        w.title,
                                        style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                      const SizedBox(height: 2),
                                      Text(dateStr, style: SolisTheme.mono(size: 10.5, color: SolisColors.inkMuted)),
                                      const SizedBox(height: 8),
                                      Row(
                                        children: [
                                          Text(
                                            '${w.distanceKm.toStringAsFixed(2)} km',
                                            style: SolisTheme.mono(
                                              size: 13.5,
                                              weight: FontWeight.w800,
                                              color: SolisColors.vermilionBright,
                                            ),
                                          ),
                                          const SizedBox(width: 10),
                                          Text(
                                            formatGpsDuration(w.durationSec),
                                            style: SolisTheme.mono(size: 12, color: SolisColors.inkPrimary),
                                          ),
                                          const SizedBox(width: 10),
                                          Text(
                                            '${formatGpsPace(w.avgPaceSec)}/km',
                                            style: SolisTheme.mono(size: 12, color: SolisColors.inkSecondary),
                                          ),
                                        ],
                                      ),
                                    ],
                                  ),
                                ),
                                const Icon(CupertinoIcons.chevron_right, size: 16, color: SolisColors.inkMuted),
                              ],
                            ),
                          ),
                        ),
                      );
                    },
                    childCount: c.gpsWorkouts.length,
                  ),
                ),
              const SliverToBoxAdapter(child: SizedBox(height: 36)),
            ],
          ),
        );
      },
    );
  }
}

class _GpsMetricCell extends StatelessWidget {
  const _GpsMetricCell({required this.label, required this.value, required this.unit});

  final String label;
  final String value;
  final String unit;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: SolisTheme.mono(size: 9, color: SolisColors.inkMuted, letterSpacing: 0.6)),
          const SizedBox(height: 3),
          Text(value, style: SolisTheme.mono(size: 15, weight: FontWeight.w800)),
          Text(unit, style: SolisTheme.mono(size: 10, color: SolisColors.inkSecondary)),
        ],
      ),
    );
  }
}

/// Full Strava-style activity detail page with interactive map, km splits bar chart,
/// elevation profile curve, and GPX 1.1 export.
class GpsWorkoutDetailView extends StatelessWidget {
  const GpsWorkoutDetailView({super.key, required this.workout, required this.controller});

  final GpsWorkoutRecord workout;
  final SolisWatchController controller;

  LatLngBounds? _bounds(List<LatLng> pts) {
    if (pts.length < 2) return null;
    var minLat = pts.first.latitude;
    var maxLat = pts.first.latitude;
    var minLng = pts.first.longitude;
    var maxLng = pts.first.longitude;
    for (final pt in pts) {
      if (pt.latitude < minLat) minLat = pt.latitude;
      if (pt.latitude > maxLat) maxLat = pt.latitude;
      if (pt.longitude < minLng) minLng = pt.longitude;
      if (pt.longitude > maxLng) maxLng = pt.longitude;
    }
    if ((maxLat - minLat).abs() < 0.0005) {
      minLat -= 0.001;
      maxLat += 0.001;
    }
    if ((maxLng - minLng).abs() < 0.0005) {
      minLng -= 0.001;
      maxLng += 0.001;
    }
    return LatLngBounds(LatLng(minLat, minLng), LatLng(maxLat, maxLng));
  }

  Future<void> _exportGpx(BuildContext context) async {
    final isTr = controller.s.isTr;
    try {
      final dir = await getApplicationDocumentsDirectory();
      final outPath = p.join(dir.path, '${workout.id}.gpx');
      await File(outPath).writeAsString(workout.toGpxXml());
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(isTr ? 'GPX kaydedildi: $outPath' : 'GPX exported: $outPath'),
          backgroundColor: SolisColors.surfaceElevated,
        ),
      );
    } catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('GPX error: $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final isTr = controller.s.isTr;
    final latLngs = workout.points.map((pt) => LatLng(pt.lat, pt.lng)).toList(growable: false);
    final bounds = _bounds(latLngs);
    final dt = workout.startTime;
    final dateStr =
        '${dt.day.toString().padLeft(2, '0')}.${dt.month.toString().padLeft(2, '0')}.${dt.year} · ${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}';

    final kmPins = <({int km, LatLng point})>[];
    var nextKm = 1;
    for (final pt in workout.points) {
      if (pt.cumDistanceM >= nextKm * 1000.0) {
        kmPins.add((km: nextKm, point: LatLng(pt.lat, pt.lng)));
        nextKm++;
      }
    }

    return Scaffold(
      backgroundColor: SolisColors.canvasBlack,
      appBar: AppBar(
        backgroundColor: SolisColors.canvasBlack,
        title: Text(workout.title, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
        actions: [
          IconButton(
            tooltip: 'GPX',
            icon: const Icon(CupertinoIcons.share, size: 20),
            onPressed: () => _exportGpx(context),
          ),
          IconButton(
            tooltip: isTr ? 'Sil' : 'Delete',
            icon: const Icon(CupertinoIcons.trash, size: 19, color: SolisColors.signalCrimson),
            onPressed: () async {
              await controller.deleteGpsWorkout(workout.id);
              if (context.mounted) Navigator.of(context).pop();
            },
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 36),
        children: [
          Text(dateStr, style: SolisTheme.mono(size: 11.5, color: SolisColors.inkMuted)),
          const SizedBox(height: 10),
          // Interactive route map
          ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: Container(
              height: 290,
              decoration: BoxDecoration(
                color: const Color(0xFF0D0F14),
                border: Border.all(color: SolisColors.borderStrong),
                borderRadius: BorderRadius.circular(20),
              ),
              child: latLngs.isEmpty
                  ? Center(
                      child: Text(
                        isTr ? 'GPS noktası yok' : 'No GPS points',
                        style: const TextStyle(color: SolisColors.inkMuted),
                      ),
                    )
                  : FlutterMap(
                      options: MapOptions(
                        initialCenter: latLngs.first,
                        initialZoom: 15,
                        initialCameraFit: bounds != null
                            ? CameraFit.bounds(bounds: bounds, padding: const EdgeInsets.all(36))
                            : null,
                        backgroundColor: const Color(0xFF0D0F14),
                      ),
                      children: [
                        TileLayer(
                          urlTemplate: 'https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png',
                          userAgentPackageName: 'com.solis.solis_gts',
                          maxNativeZoom: 19,
                        ),
                        if (latLngs.length >= 2)
                          PolylineLayer(
                            polylines: [
                              Polyline(points: latLngs, strokeWidth: 7.5, color: Colors.black.withValues(alpha: 0.6)),
                              Polyline(points: latLngs, strokeWidth: 4.5, color: SolisColors.vermilionBright),
                            ],
                          ),
                        MarkerLayer(
                          markers: [
                            Marker(
                              point: latLngs.first,
                              width: 18,
                              height: 18,
                              child: Container(
                                decoration: BoxDecoration(
                                  color: SolisColors.signalEmerald,
                                  shape: BoxShape.circle,
                                  border: Border.all(color: Colors.white, width: 2.5),
                                ),
                              ),
                            ),
                            for (final pin in kmPins)
                              Marker(
                                point: pin.point,
                                width: 24,
                                height: 24,
                                child: Container(
                                  alignment: Alignment.center,
                                  decoration: BoxDecoration(
                                    color: SolisColors.surfaceShell,
                                    shape: BoxShape.circle,
                                    border: Border.all(color: SolisColors.vermilion, width: 1.8),
                                  ),
                                  child: Text(
                                    '${pin.km}',
                                    style: SolisTheme.mono(size: 10, weight: FontWeight.w800),
                                  ),
                                ),
                              ),
                            Marker(
                              point: latLngs.last,
                              width: 18,
                              height: 18,
                              child: Container(
                                decoration: BoxDecoration(
                                  color: SolisColors.vermilion,
                                  shape: BoxShape.circle,
                                  border: Border.all(color: Colors.white, width: 2.5),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
            ),
          ),
          const SizedBox(height: 14),
          // 6-cell Strava summary card
          SolisGlassCard(
            child: Column(
              children: [
                Row(
                  children: [
                    _GpsMetricCell(
                      label: isTr ? 'MESAFE' : 'DISTANCE',
                      value: workout.distanceKm.toStringAsFixed(2),
                      unit: 'km',
                    ),
                    _GpsMetricCell(
                      label: isTr ? 'SÜRE' : 'TIME',
                      value: formatGpsDuration(workout.durationSec),
                      unit: 'ss:dd',
                    ),
                    _GpsMetricCell(
                      label: isTr ? 'ORT. TEMPO' : 'AVG PACE',
                      value: formatGpsPace(workout.avgPaceSec),
                      unit: '/km',
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                const Divider(height: 1, color: SolisColors.separator),
                const SizedBox(height: 12),
                Row(
                  children: [
                    _GpsMetricCell(
                      label: isTr ? 'ORT / MAKS HIZ' : 'AVG / MAX',
                      value: '${workout.avgSpeedKmh.toStringAsFixed(1)}/${workout.maxSpeedKmh.toStringAsFixed(1)}',
                      unit: 'km/s',
                    ),
                    _GpsMetricCell(
                      label: isTr ? 'YÜKSELTİ' : 'ELEVATION',
                      value: '+${workout.elevationGainM.round()}',
                      unit: 'm',
                    ),
                    _GpsMetricCell(
                      label: isTr ? 'KALORİ / NABIZ' : 'KCAL / HR',
                      value: workout.avgHr > 0 ? '${workout.calories} / ${workout.avgHr}' : '${workout.calories}',
                      unit: workout.avgHr > 0 ? 'kcal · bpm' : 'kcal',
                    ),
                  ],
                ),
              ],
            ),
          ),
          if (workout.points.length >= 3) ...[
            const SizedBox(height: 14),
            SolisGlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    isTr ? 'YÜKSELTİ PROFİLİ (m)' : 'ELEVATION PROFILE (m)',
                    style: SolisTheme.mono(size: 10.5, color: SolisColors.inkMuted, letterSpacing: 0.9),
                  ),
                  const SizedBox(height: 10),
                  SizedBox(
                    height: 92,
                    width: double.infinity,
                    child: CustomPaint(
                      painter: _ElevationProfilePainter(points: workout.points),
                    ),
                  ),
                ],
              ),
            ),
          ],
          if (workout.splits.isNotEmpty) ...[
            const SizedBox(height: 14),
            SolisGlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    isTr ? 'KİLOMETRE BÖLÜMLERİ (SPLITS)' : 'KILOMETER SPLITS',
                    style: SolisTheme.mono(size: 10.5, color: SolisColors.inkMuted, letterSpacing: 0.9),
                  ),
                  const SizedBox(height: 10),
                  ...() {
                    final fastest = workout.splits.map((s) => s.paceSecPerKm).reduce(math.min).clamp(60, 3600);
                    final slowest = workout.splits.map((s) => s.paceSecPerKm).reduce(math.max).clamp(fastest + 1, 3600);
                    return workout.splits.map((sp) {
                      final norm = 1.0 - ((sp.paceSecPerKm - fastest) / (slowest - fastest)).clamp(0.0, 0.72);
                      return Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: Row(
                          children: [
                            SizedBox(
                              width: 34,
                              child: Text('${sp.kmIndex} km', style: SolisTheme.mono(size: 11.5, color: SolisColors.inkSecondary)),
                            ),
                            SizedBox(
                              width: 52,
                              child: Text(formatGpsPace(sp.paceSecPerKm), style: SolisTheme.mono(size: 12, weight: FontWeight.w700)),
                            ),
                            Expanded(
                              child: ClipRRect(
                                borderRadius: BorderRadius.circular(6),
                                child: Container(
                                  height: 12,
                                  color: SolisColors.surfaceElevated,
                                  alignment: Alignment.centerLeft,
                                  child: FractionallySizedBox(
                                    widthFactor: norm.clamp(0.22, 1.0),
                                    child: Container(color: SolisColors.vermilion),
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(width: 8),
                            SizedBox(
                              width: 46,
                              child: Text(
                                '+${sp.elevationGainM.round()}m',
                                textAlign: TextAlign.right,
                                style: SolisTheme.mono(size: 10.5, color: SolisColors.inkMuted),
                              ),
                            ),
                          ],
                        ),
                      );
                    });
                  }(),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _RouteVectorCanvasPainter extends CustomPainter {
  const _RouteVectorCanvasPainter({
    required this.points,
    required this.strokeColor,
    required this.showGrid,
  });

  final List<GpsTrackPointRecord> points;
  final Color strokeColor;
  final bool showGrid;

  @override
  void paint(Canvas canvas, Size size) {
    if (showGrid) {
      final gridPaint = Paint()
        ..color = SolisColors.border.withValues(alpha: 0.45)
        ..strokeWidth = 0.7;
      for (var i = 1; i < 6; i++) {
        final x = size.width * i / 6;
        final y = size.height * i / 6;
        canvas.drawLine(Offset(x, 0), Offset(x, size.height), gridPaint);
        canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
      }
    }
    if (points.length < 2) return;

    var minLat = points.first.lat;
    var maxLat = points.first.lat;
    var minLng = points.first.lng;
    var maxLng = points.first.lng;
    for (final pt in points) {
      if (pt.lat < minLat) minLat = pt.lat;
      if (pt.lat > maxLat) maxLat = pt.lat;
      if (pt.lng < minLng) minLng = pt.lng;
      if (pt.lng > maxLng) maxLng = pt.lng;
    }
    final pad = size.shortestSide * 0.14;
    final drawW = (size.width - pad * 2).clamp(1.0, double.infinity);
    final drawH = (size.height - pad * 2).clamp(1.0, double.infinity);
    final spanLat = (maxLat - minLat).abs().clamp(0.00015, double.infinity);
    final spanLng = (maxLng - minLng).abs().clamp(0.00015, double.infinity);
    final scale = math.min(drawW / spanLng, drawH / spanLat);
    final offsetX = pad + (drawW - spanLng * scale) / 2;
    final offsetY = pad + (drawH - spanLat * scale) / 2;

    Offset project(GpsTrackPointRecord pt) => Offset(
          offsetX + (pt.lng - minLng) * scale,
          offsetY + (maxLat - pt.lat) * scale,
        );

    final path = Path();
    for (var i = 0; i < points.length; i++) {
      final o = project(points[i]);
      if (i == 0) {
        path.moveTo(o.dx, o.dy);
      } else {
        path.lineTo(o.dx, o.dy);
      }
    }

    canvas.drawPath(
      path,
      Paint()
        ..color = strokeColor
        ..style = PaintingStyle.stroke
        ..strokeWidth = showGrid ? 3.2 : 2.3
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
    canvas.drawCircle(project(points.first), showGrid ? 5 : 3.2, Paint()..color = SolisColors.signalEmerald);
    canvas.drawCircle(project(points.last), showGrid ? 5.5 : 3.4, Paint()..color = strokeColor);
  }

  @override
  bool shouldRepaint(covariant _RouteVectorCanvasPainter oldDelegate) =>
      oldDelegate.points.length != points.length || oldDelegate.showGrid != showGrid;
}

class _ElevationProfilePainter extends CustomPainter {
  const _ElevationProfilePainter({required this.points});

  final List<GpsTrackPointRecord> points;

  @override
  void paint(Canvas canvas, Size size) {
    if (points.length < 2) return;
    var minAlt = points.first.altitudeM;
    var maxAlt = points.first.altitudeM;
    for (final pt in points) {
      if (pt.altitudeM < minAlt) minAlt = pt.altitudeM;
      if (pt.altitudeM > maxAlt) maxAlt = pt.altitudeM;
    }
    final span = (maxAlt - minAlt).abs().clamp(5.0, double.infinity);
    final linePath = Path();
    final fillPath = Path();
    for (var i = 0; i < points.length; i++) {
      final x = size.width * i / (points.length - 1);
      final norm = (points[i].altitudeM - minAlt) / span;
      final y = size.height - 10 - norm * (size.height - 20);
      if (i == 0) {
        linePath.moveTo(x, y);
        fillPath.moveTo(x, size.height);
        fillPath.lineTo(x, y);
      } else {
        linePath.lineTo(x, y);
        fillPath.lineTo(x, y);
      }
    }
    fillPath
      ..lineTo(size.width, size.height)
      ..close();

    canvas.drawPath(
      fillPath,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [SolisColors.vermilion.withValues(alpha: 0.34), SolisColors.vermilion.withValues(alpha: 0.02)],
        ).createShader(Rect.fromLTWH(0, 0, size.width, size.height)),
    );
    canvas.drawPath(
      linePath,
      Paint()
        ..color = SolisColors.vermilionBright
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.2,
    );
  }

  @override
  bool shouldRepaint(covariant _ElevationProfilePainter oldDelegate) => oldDelegate.points.length != points.length;
}
