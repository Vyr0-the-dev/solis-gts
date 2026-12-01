import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

/// Honest Phase 4 Health & Sports view showing verified live `33F1` hardware support (ZERO mock data).
class HealthView extends StatelessWidget {
  const HealthView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final s = controller.s;
        final caps = controller.probe?.featureBitmap?.capabilities ?? const {};

        final modules = [
          ('24s Nabız & Alarm (60–160 BPM)', '24h Heart Rate & Alerts', 'alertMinHeart', Icons.favorite_rounded),
          ('Uyku Analizi + REM', 'Sleep Stages + REM', null, Icons.bedtime_rounded),
          ('SpO2 (Kandaki Oksijen · 0x34)', 'SpO2 Blood Oxygen (0x34)', 'spo2Oxygen', Icons.water_drop_rounded),
          ('Stres & Ruh Hali', 'Stress & Mood', 'moodPressureFatigue', Icons.self_improvement_rounded),
          ('100+ Spor Modu & Antrenman', '100+ Sports & Workouts', 'multipleSports', Icons.directions_run_rounded),
          ('Google Health Connect Senkron', 'Google Health Connect Sync', null, Icons.sync_alt_rounded),
        ];

        return _RoadmapModuleScaffold(
          title: s.navHealth,
          badge: s.isTr ? 'Faz 4 · Donanım Doğrulandı' : 'Phase 4 · Hardware Verified',
          description: s.isTr
              ? 'WA22GTSA sensör ayrıştırıcıları (DataProcessing.java) ve Google Health Connect köprüsü Faz 4 ile aktif edilecek. Sahte veri gösterilmiyor.'
              : 'WA22GTSA biometric RX parsers (DataProcessing.java) and Google Health Connect sync arrive in Phase 4. Zero simulated data shown.',
          modules: modules,
          capabilities: caps,
          isTr: s.isTr,
          onOpenProbe: () => context.push('/probe'),
        );
      },
    );
  }
}

class _RoadmapModuleScaffold extends StatelessWidget {
  const _RoadmapModuleScaffold({
    required this.title,
    required this.badge,
    required this.description,
    required this.modules,
    required this.capabilities,
    required this.isTr,
    required this.onOpenProbe,
  });

  final String title;
  final String badge;
  final String description;
  final List<(String, String, String?, IconData)> modules;
  final Map<String, bool> capabilities;
  final bool isTr;
  final VoidCallback onOpenProbe;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: SolisColors.canvasBlack,
      body: SafeArea(
        bottom: false,
        child: ListView(
          padding: const EdgeInsets.fromLTRB(18, 14, 18, 110),
          children: [
            Text(title, style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 14),
            SolisGlassCard(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: SolisColors.vermilionSoft,
                      borderRadius: BorderRadius.circular(999),
                    ),
                    child: Text(
                      badge,
                      style: const TextStyle(
                        color: SolisColors.vermilion,
                        fontSize: 11.5,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(description, style: Theme.of(context).textTheme.bodySmall),
                ],
              ),
            ),
            const SizedBox(height: 14),
            SolisGlassCard(
              padding: const EdgeInsets.symmetric(vertical: 6),
              child: Column(
                children: [
                  for (var i = 0; i < modules.length; i++) ...[
                    if (i > 0) const Divider(indent: 54),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                      child: Row(
                        children: [
                          Icon(modules[i].$4, color: SolisColors.inkSecondary, size: 20),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Text(
                              isTr ? modules[i].$1 : modules[i].$2,
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontSize: 13.5,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                          if (modules[i].$3 != null &&
                              capabilities[modules[i].$3] == true)
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 8,
                                vertical: 3,
                              ),
                              decoration: BoxDecoration(
                                color: SolisColors.shieldEmeraldSoft,
                                borderRadius: BorderRadius.circular(999),
                              ),
                              child: const Text(
                                '33F1 OK',
                                style: TextStyle(
                                  color: SolisColors.shieldEmerald,
                                  fontSize: 10.5,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ],
                ],
              ),
            ),
            const SizedBox(height: 14),
            OutlinedButton.icon(
              onPressed: onOpenProbe,
              style: OutlinedButton.styleFrom(
                foregroundColor: SolisColors.inkPrimary,
                side: const BorderSide(color: SolisColors.glassBorder),
                padding: const EdgeInsets.symmetric(vertical: 13),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
              ),
              icon: const Icon(Icons.terminal_rounded, size: 17),
              label: Text(
                isTr ? 'Canlı 33F1 Donanım Haritasını Gör' : 'View Live 33F1 Capability Map',
              ),
            ),
          ],
        ),
      ),
    );
  }
}
