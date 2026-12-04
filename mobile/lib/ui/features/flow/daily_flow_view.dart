import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../data/services/open_meteo_service.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

/// Daily Flow (`Günlük Akış`) matching Board 3 Screen 8:
/// Multi-city + GPS Open-Meteo 7-day weather (`CB`), Spotify/Media live sync (`D1`/`0x3A`),
/// Remote Camera Shutter (`C4`), and verified Find Watch (`AB 00 00 00 01 02 07 01`).
class DailyFlowView extends StatefulWidget {
  const DailyFlowView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<DailyFlowView> createState() => _DailyFlowViewState();
}

class _DailyFlowViewState extends State<DailyFlowView> {
  static const List<GeocodedCity> _turkishCities = [
    GeocodedCity(name: 'İstanbul', country: 'TR', admin1: '', latitude: 41.0082, longitude: 28.9784),
    GeocodedCity(name: 'Ankara', country: 'TR', admin1: '', latitude: 39.9334, longitude: 32.8597),
    GeocodedCity(name: 'İzmir', country: 'TR', admin1: '', latitude: 38.4237, longitude: 27.1428),
    GeocodedCity(name: 'Bursa', country: 'TR', admin1: '', latitude: 40.1885, longitude: 29.0610),
    GeocodedCity(name: 'Antalya', country: 'TR', admin1: '', latitude: 36.8969, longitude: 30.7133),
    GeocodedCity(name: 'Adana', country: 'TR', admin1: '', latitude: 37.0000, longitude: 35.3213),
    GeocodedCity(name: 'Konya', country: 'TR', admin1: '', latitude: 37.8746, longitude: 32.4932),
    GeocodedCity(name: 'Gaziantep', country: 'TR', admin1: '', latitude: 37.0662, longitude: 37.3833),
    GeocodedCity(name: 'Kocaeli', country: 'TR', admin1: '', latitude: 40.8533, longitude: 29.8815),
    GeocodedCity(name: 'Mersin', country: 'TR', admin1: '', latitude: 36.8121, longitude: 34.6415),
    GeocodedCity(name: 'Eskişehir', country: 'TR', admin1: '', latitude: 39.7767, longitude: 30.5206),
    GeocodedCity(name: 'Trabzon', country: 'TR', admin1: '', latitude: 41.0027, longitude: 39.7168),
    GeocodedCity(name: 'Samsun', country: 'TR', admin1: '', latitude: 41.2867, longitude: 36.3300),
    GeocodedCity(name: 'Kayseri', country: 'TR', admin1: '', latitude: 38.7312, longitude: 35.4787),
    GeocodedCity(name: 'Diyarbakır', country: 'TR', admin1: '', latitude: 37.9144, longitude: 40.2306),
  ];

  @override
  void initState() {
    super.initState();
    widget.controller.refreshSmartState();
    if (widget.controller.weatherForecast == null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        widget.controller.refreshWeather(pushToWatchIfConnected: false);
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final c = widget.controller;
        final isTr = c.s.isTr;
        final wx = c.weatherForecast;
        final media = c.mediaNowPlaying;

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          extendBodyBehindAppBar: true,
          appBar: AppBar(title: Text(isTr ? 'Günlük Akış' : 'Daily Flow')),
          body: SolisAmbientBackdrop(
            glowColor: SolisColors.amberWarn,
            glowIntensity: 0.19,
            child: SafeArea(
              child: ListView(
                physics: const BouncingScrollPhysics(
                  parent: AlwaysScrollableScrollPhysics(),
                ),
                padding: const EdgeInsets.fromLTRB(18, 8, 18, 40),
                children: [
              // Active Find-Phone Ringing Banner
              if (c.isFindPhoneRinging) ...[
                SolisGlassCard(
                  accentGlow: true,
                  padding: const EdgeInsets.all(14),
                  child: Row(
                    children: [
                      const Icon(Icons.notifications_active_rounded,
                          color: SolisColors.vermilion, size: 24),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          isTr
                              ? 'Saat "Telefonu Bul" çaldırıyor!'
                              : 'Watch triggered Find Phone alarm!',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                      FilledButton(
                        onPressed: c.stopFindPhoneAlarm,
                        style: FilledButton.styleFrom(backgroundColor: SolisColors.vermilion),
                        child: Text(isTr ? 'Sustur' : 'Stop'),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 14),
              ],

              // 7-Day Weather Card (`CB`) with Prominent City Switcher & GPS
              SolisGlassCard(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        InkWell(
                          borderRadius: BorderRadius.circular(999),
                          onTap: () => _openCitySearchSheet(context, c),
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                            decoration: BoxDecoration(
                              color: SolisColors.vermilionSoft,
                              borderRadius: BorderRadius.circular(999),
                              border: Border.all(color: const Color(0x66FF3B1F)),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                const Icon(Icons.location_on_rounded,
                                    size: 15, color: SolisColors.vermilion),
                                const SizedBox(width: 5),
                                Text(
                                  c.weatherCityName,
                                  style: const TextStyle(
                                    color: SolisColors.inkPrimary,
                                    fontSize: 13,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                                const SizedBox(width: 3),
                                const Icon(Icons.keyboard_arrow_down_rounded,
                                    size: 16, color: SolisColors.vermilion),
                              ],
                            ),
                          ),
                        ),
                        const Spacer(),
                        TextButton.icon(
                          onPressed: c.isLoadingWeather ? null : c.detectGpsWeatherCity,
                          style: TextButton.styleFrom(
                            foregroundColor: SolisColors.inkSecondary,
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                          ),
                          icon: const Icon(Icons.my_location_rounded, size: 15),
                          label: Text(
                            isTr ? 'Konumum' : 'GPS',
                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),

                    Row(
                      children: [
                        Icon(
                          _weatherIcon(wx?.currentWmoCode ?? 0),
                          color: SolisColors.amberWarn,
                          size: 36,
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                wx != null
                                    ? '${wx.currentTempC}° · ${wx.conditionLabel(isTr)}'
                                    : (c.isLoadingWeather
                                        ? (isTr ? 'Yükleniyor…' : 'Loading…')
                                        : '—'),
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontSize: 20,
                                  fontWeight: FontWeight.w700,
                                  fontFeatures: [FontFeature.tabularFigures()],
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                wx != null
                                    ? '${isTr ? "Nem" : "Hum"} %${wx.humidityPercent} · UV ${wx.uvIndex} · Open-Meteo 7G'
                                    : 'Open-Meteo 7G',
                                style: const TextStyle(
                                  color: SolisColors.inkSecondary,
                                  fontSize: 12,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),

                    if (c.weatherError != null) ...[
                      const SizedBox(height: 10),
                      Text(
                        c.weatherError!,
                        style: const TextStyle(color: SolisColors.vermilion, fontSize: 12),
                      ),
                    ],

                    if (wx != null && wx.days.isNotEmpty) ...[
                      const SizedBox(height: 16),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: wx.days.take(7).map((d) {
                          return Expanded(
                            child: Column(
                              children: [
                                Text(
                                  _weekdayShort(d.date.weekday, isTr),
                                  style: const TextStyle(
                                    color: SolisColors.inkSecondary,
                                    fontSize: 11,
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                                const SizedBox(height: 6),
                                Icon(
                                  _weatherIcon(d.wmoCode),
                                  size: 18,
                                  color: SolisColors.inkPrimary,
                                ),
                                const SizedBox(height: 6),
                                Text(
                                  '${d.maxTempC}°',
                                  style: const TextStyle(
                                    color: SolisColors.inkPrimary,
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w700,
                                    fontFeatures: [FontFeature.tabularFigures()],
                                  ),
                                ),
                                Text(
                                  '${d.minTempC}°',
                                  style: const TextStyle(
                                    color: SolisColors.inkMuted,
                                    fontSize: 10.5,
                                    fontFeatures: [FontFeature.tabularFigures()],
                                  ),
                                ),
                              ],
                            ),
                          );
                        }).toList(),
                      ),
                    ],

                    const SizedBox(height: 16),
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            onPressed: () => _openCitySearchSheet(context, c),
                            style: OutlinedButton.styleFrom(
                              foregroundColor: SolisColors.inkPrimary,
                              side: const BorderSide(color: SolisColors.glassBorder),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(999),
                              ),
                            ),
                            icon: const Icon(Icons.public_rounded, size: 16),
                            label: Text(isTr ? 'Şehir Değiştir' : 'Change City'),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: FilledButton.icon(
                            onPressed: c.isConnected && !c.isSyncingWeather
                                ? () async {
                                    final ok = await c.pushWeatherToWatch();
                                    if (context.mounted) {
                                      ScaffoldMessenger.of(context).showSnackBar(
                                        SnackBar(
                                          content: Text(
                                            ok
                                                ? (isTr
                                                    ? '${c.weatherCityName} 7G hava durumu saate işlendi'
                                                    : '${c.weatherCityName} 7-day weather synced')
                                                : (c.weatherError ??
                                                    (isTr
                                                        ? 'Hava durumu saate işlenemedi'
                                                        : 'Weather sync failed')),
                                          ),
                                        ),
                                      );
                                    }
                                  }
                                : null,
                            style: FilledButton.styleFrom(
                              backgroundColor: SolisColors.vermilion,
                              foregroundColor: Colors.white,
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(999),
                              ),
                            ),
                            icon: c.isSyncingWeather
                                ? const SolisLoadingIndicator(
                                    radius: 7,
                                    color: Colors.white,
                                  )
                                : const Icon(Icons.watch_rounded, size: 16),
                            label: Text(isTr ? 'Saate Eşitle' : 'Sync Watch'),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // Media / Spotify Sync Card (`0x3A` & `D1`)
              SolisGlassCard(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 44,
                          height: 44,
                          decoration: BoxDecoration(
                            color: const Color(0x18FFFFFF),
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: const Icon(Icons.music_note_rounded,
                              color: SolisColors.vermilion, size: 22),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                media.app.isNotEmpty
                                    ? '${media.app} · ${isTr ? "Saat Eşitleme" : "Watch Sync"}'
                                    : (isTr ? 'Medya · Saat Eşitleme' : 'Media · Watch Sync'),
                                style: const TextStyle(
                                  color: SolisColors.inkSecondary,
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                media.hasTrack
                                    ? media.title
                                    : (isTr ? 'Aktif müzik algılanmadı' : 'No active track'),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontSize: 15,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              if (media.artist.isNotEmpty)
                                Text(
                                  media.artist,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(
                                    color: SolisColors.inkSecondary,
                                    fontSize: 12,
                                  ),
                                ),
                            ],
                          ),
                        ),
                        Switch(
                          value: c.smartPrefs.mediaSyncEnabled,
                          activeThumbColor: Colors.white,
                          activeTrackColor: SolisColors.vermilion,
                          onChanged: (v) => c.updateSmartPrefs(
                            c.smartPrefs.copyWith(mediaSyncEnabled: v),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        IconButton(
                          onPressed: () => c.dispatchMediaAction('previous'),
                          icon: const Icon(Icons.skip_previous_rounded, size: 30),
                        ),
                        const SizedBox(width: 14),
                        IconButton.filled(
                          onPressed: () => c.dispatchMediaAction('play_pause'),
                          style: IconButton.styleFrom(
                            backgroundColor: SolisColors.vermilion,
                            foregroundColor: Colors.white,
                            minimumSize: const Size(52, 52),
                          ),
                          icon: Icon(
                            media.isPlaying ? Icons.pause_rounded : Icons.play_arrow_rounded,
                            size: 28,
                          ),
                        ),
                        const SizedBox(width: 14),
                        IconButton(
                          onPressed: () => c.dispatchMediaAction('next'),
                          icon: const Icon(Icons.skip_next_rounded, size: 30),
                        ),
                      ],
                    ),
                    if (c.isConnected && media.hasTrack) ...[
                      const SizedBox(height: 8),
                      Center(
                        child: TextButton.icon(
                          onPressed: c.pushCurrentMediaToWatch,
                          icon: const Icon(Icons.sync_rounded,
                              size: 16, color: SolisColors.vermilion),
                          label: Text(
                            isTr ? 'Şarkı adını saate şimdi it (0x3A)' : 'Push track now (0x3A)',
                            style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 12),
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // Remote Camera Shutter (`C4`) Card
              SolisGlassCard(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
                onTap: () => context.push('/camera'),
                child: Row(
                  children: [
                    const Icon(Icons.photo_camera_rounded,
                        color: SolisColors.vermilion, size: 24),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            isTr ? 'Uzaktan Kamera (C4)' : 'Remote Camera (C4)',
                            style: const TextStyle(
                              color: SolisColors.inkPrimary,
                              fontSize: 15,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            isTr
                                ? 'Saati bilekten salla veya dokun — S20 FE fotoğraf çeksin'
                                : 'Shake or tap watch wrist shutter to snap real photos',
                            style: const TextStyle(
                              color: SolisColors.inkSecondary,
                              fontSize: 12,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right_rounded, color: SolisColors.inkSecondary),
                  ],
                ),
              ),
              const SizedBox(height: 12),

              // Verified Find Watch (`AB 00 00 00 01 02 07 01`) with instant feedback & Stop button
              SolisGlassCard(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                onTap: () async {
                  final ok = await c.ringWatch(vibrate: true);
                  if (context.mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(
                        content: Text(
                          ok
                              ? (isTr
                                  ? 'Saati Bul titreşimi gönderildi!'
                                  : 'Find Watch vibration sent!')
                              : (c.lastError ??
                                  (isTr ? 'Önce saate bağlan.' : 'Connect watch first.')),
                        ),
                      ),
                    );
                  }
                },
                child: Row(
                  children: [
                    const Icon(Icons.vibration_rounded,
                        color: SolisColors.vermilion, size: 24),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            isTr ? 'Saati Bul (Titret)' : 'Find Watch (Vibrate)',
                            style: const TextStyle(
                              color: SolisColors.inkPrimary,
                              fontSize: 15,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            isTr
                                ? 'Resmi findBand(2) sinyali · Saatten "Telefonu Bul" alarm+flaş açar'
                                : 'Official findBand(2) signal · Watch "Find Phone" triggers alarm+flash',
                            style: const TextStyle(
                              color: SolisColors.inkSecondary,
                              fontSize: 12,
                            ),
                          ),
                        ],
                      ),
                    ),
                    if (c.isConnected)
                      IconButton(
                        tooltip: isTr ? 'Durdur' : 'Stop',
                        onPressed: () => c.ringWatch(vibrate: false),
                        icon: const Icon(Icons.stop_circle_outlined,
                            color: SolisColors.inkSecondary),
                      ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
        );
      },
    );
  }

  Future<void> _openCitySearchSheet(
    BuildContext context,
    SolisWatchController controller,
  ) async {
    final queryCtrl = TextEditingController();
    var results = <GeocodedCity>[];
    var searching = false;

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setModalState) {
          final isTr = controller.s.isTr;
          return SolisGlassSheetFrame(
            maxHeightFactor: 0.84,
            padding: EdgeInsets.fromLTRB(
              18,
              14,
              18,
              18 + MediaQuery.of(ctx).viewInsets.bottom,
            ),
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Center(
                    child: Container(
                      width: 38,
                      height: 4.5,
                      margin: const EdgeInsets.only(bottom: 14),
                      decoration: BoxDecoration(
                        color: SolisColors.surfaceHighest,
                        borderRadius: BorderRadius.circular(999),
                      ),
                    ),
                  ),
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          isTr ? 'Şehir veya İlçe Seç' : 'Select City',
                          style: Theme.of(ctx).textTheme.titleLarge,
                        ),
                          ),
                          IconButton(
                            onPressed: () => Navigator.of(ctx).pop(),
                            icon: const Icon(Icons.close_rounded,
                                color: SolisColors.inkSecondary),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),

                      // One-tap GPS button
                      SolisGlassCard(
                        accentGlow: true,
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                        borderRadius: 16,
                        onTap: () async {
                          Navigator.of(ctx).pop();
                          await controller.detectGpsWeatherCity();
                        },
                        child: Row(
                          children: [
                            const Icon(Icons.my_location_rounded,
                                color: SolisColors.vermilion, size: 20),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                isTr
                                    ? 'GPS ile Bulunduğum Şehri Otomatik Bul'
                                    : 'Detect My Current City via GPS',
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontWeight: FontWeight.w700,
                                  fontSize: 13.5,
                                ),
                              ),
                            ),
                            const Icon(Icons.chevron_right_rounded,
                                color: SolisColors.inkSecondary),
                          ],
                        ),
                      ),
                      const SizedBox(height: 14),

                      // Search any city or district worldwide
                      Row(
                        children: [
                          Expanded(
                            child: TextField(
                              controller: queryCtrl,
                              style: const TextStyle(color: SolisColors.inkPrimary),
                              decoration: InputDecoration(
                                hintText: isTr
                                    ? 'Herhangi bir şehir/ilçe yaz (ör. Bodrum, Berlin)…'
                                    : 'Type any city worldwide…',
                                hintStyle: const TextStyle(
                                    color: SolisColors.inkMuted, fontSize: 13),
                                filled: true,
                                fillColor: SolisColors.glassFill,
                                border: OutlineInputBorder(
                                  borderRadius: BorderRadius.circular(14),
                                  borderSide: const BorderSide(color: SolisColors.glassBorder),
                                ),
                              ),
                              onSubmitted: (_) async {
                                setModalState(() => searching = true);
                                try {
                                  results = await controller.searchWeatherCity(queryCtrl.text);
                                } finally {
                                  setModalState(() => searching = false);
                                }
                              },
                            ),
                          ),
                          const SizedBox(width: 8),
                          FilledButton(
                            onPressed: searching
                                ? null
                                : () async {
                                    setModalState(() => searching = true);
                                    try {
                                      results =
                                          await controller.searchWeatherCity(queryCtrl.text);
                                    } finally {
                                      setModalState(() => searching = false);
                                    }
                                  },
                            style: FilledButton.styleFrom(
                              backgroundColor: SolisColors.vermilion,
                              minimumSize: const Size(64, 48),
                            ),
                            child: Text(isTr ? 'Ara' : 'Find'),
                          ),
                        ],
                      ),

                      if (searching)
                        const Padding(
                          padding: EdgeInsets.all(20),
                          child: Center(
                            child: SolisLoadingIndicator(radius: 12),
                          ),
                        )
                      else if (results.isNotEmpty) ...[
                        const SizedBox(height: 10),
                        for (final city in results)
                          ListTile(
                            dense: true,
                            leading: const Icon(Icons.location_city_rounded,
                                color: SolisColors.vermilion, size: 20),
                            title: Text(city.displayLabel,
                                style: const TextStyle(color: SolisColors.inkPrimary)),
                            onTap: () async {
                              Navigator.of(ctx).pop();
                              await controller.selectWeatherCity(city);
                            },
                          ),
                      ],

                      const SizedBox(height: 16),
                      Text(
                        isTr ? 'Hızlı Şehirler (Türkiye)' : 'Quick Cities (Turkey)',
                        style: const TextStyle(
                          color: SolisColors.inkSecondary,
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: _turkishCities.map((city) {
                          final active = controller.weatherCityName == city.name;
                          return GestureDetector(
                            onTap: () async {
                              Navigator.of(ctx).pop();
                              await controller.selectWeatherCity(city);
                            },
                            child: Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 13,
                                vertical: 8,
                              ),
                              decoration: BoxDecoration(
                                color: active
                                    ? SolisColors.selectionSurface
                                    : SolisColors.surfaceElevated,
                                borderRadius: BorderRadius.circular(999),
                                border: Border.all(
                                  color: active
                                      ? SolisColors.vermilion
                                      : SolisColors.borderStrong,
                                  width: active ? 1.25 : 1.0,
                                ),
                              ),
                              child: Text(
                                city.name,
                                style: TextStyle(
                                  color: active
                                      ? Colors.white
                                      : SolisColors.inkSecondary,
                                  fontSize: 12.5,
                                  fontWeight: active ? FontWeight.w700 : FontWeight.w500,
                                ),
                              ),
                            ),
                          );
                        }).toList(),
                      ),
                    ],
                  ),
                ),
          );
        },
      ),
    );
    queryCtrl.dispose();
  }

  IconData _weatherIcon(int wmo) {
    if (wmo == 0) return Icons.wb_sunny_rounded;
    if (wmo == 1 || wmo == 2) return Icons.wb_cloudy_rounded;
    if (wmo == 3) return Icons.cloud_rounded;
    if (wmo == 45 || wmo == 48) return Icons.foggy;
    if (wmo >= 95) return Icons.thunderstorm_rounded;
    if ((wmo >= 71 && wmo <= 77) || wmo == 85 || wmo == 86) return Icons.ac_unit_rounded;
    return Icons.water_drop_rounded;
  }

  String _weekdayShort(int weekday, bool isTr) {
    const tr = ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz'];
    const en = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    return (isTr ? tr : en)[(weekday - 1).clamp(0, 6)];
  }
}
