import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'data/repositories/watch_repository.dart';
import 'data/services/local_database_service.dart';
import 'data/services/native_ble_service.dart';
import 'data/services/native_health_service.dart';
import 'data/services/native_settings_service.dart';
import 'data/services/native_smart_service.dart';
import 'data/services/native_studio_service.dart';
import 'data/services/open_meteo_service.dart';
import 'data/services/qcy_store_service.dart';
import 'data/services/watchface_catalog_service.dart';
import 'ui/core/solis_motion.dart';
import 'ui/core/solis_shell.dart';
import 'ui/core/solis_theme.dart';
import 'ui/features/battery/battery_analysis_view.dart';
import 'ui/features/diagnostics/watch_probe_view.dart';
import 'ui/features/flow/daily_flow_view.dart';
import 'ui/features/flow/remote_camera_view.dart';
import 'ui/features/health/gps_workout_view.dart';
import 'ui/features/health/health_hub_view.dart';
import 'ui/features/home/home_view.dart';
import 'ui/features/notifications/notifications_hub_view.dart';
import 'ui/features/settings/settings_view.dart';
import 'ui/features/watchfaces/depth_studio_view.dart';
import 'ui/features/watchfaces/watchfaces_view.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final controller = SolisWatchController(
    bleService: NativeBleService(),
    dbService: LocalDatabaseService(),
    catalogService: WatchfaceCatalogService(),
    storeService: QcyStoreService(),
    studioService: NativeStudioService(),
    smartService: NativeSmartService(),
    weatherService: OpenMeteoService(),
    healthService: NativeHealthService(),
    settingsService: NativeSettingsService(),
  );
  await controller.initialize();
  runApp(SolisApp(controller: controller));
}

class SolisApp extends StatefulWidget {
  const SolisApp({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<SolisApp> createState() => _SolisAppState();
}

class _SolisAppState extends State<SolisApp> {
  late final GoRouter _router;

  @override
  void initState() {
    super.initState();
    _router = GoRouter(
      initialLocation: '/home',
      routes: [
        StatefulShellRoute.indexedStack(
          builder: (context, state, navigationShell) => SolisNavigationShell(
            navigationShell: navigationShell,
            controller: widget.controller,
          ),
          branches: [
            StatefulShellBranch(
              routes: [
                GoRoute(
                  path: '/home',
                  builder: (context, state) => HomeView(controller: widget.controller),
                ),
              ],
            ),
            StatefulShellBranch(
              routes: [
                GoRoute(
                  path: '/watchfaces',
                  builder: (context, state) =>
                      WatchfacesView(controller: widget.controller),
                ),
              ],
            ),
            StatefulShellBranch(
              routes: [
                GoRoute(
                  path: '/health',
                  builder: (context, state) => HealthHubView(controller: widget.controller),
                ),
              ],
            ),
            StatefulShellBranch(
              routes: [
                GoRoute(
                  path: '/notifications',
                  builder: (context, state) =>
                      NotificationsHubView(controller: widget.controller),
                ),
              ],
            ),
            StatefulShellBranch(
              routes: [
                GoRoute(
                  path: '/settings',
                  builder: (context, state) => SettingsView(controller: widget.controller),
                ),
              ],
            ),
          ],
        ),
        GoRoute(
          path: '/battery',
          pageBuilder: (context, state) => SolisPageTransitions.slideFade(
            key: state.pageKey,
            child: BatteryAnalysisView(controller: widget.controller),
          ),
        ),
        GoRoute(
          path: '/probe',
          pageBuilder: (context, state) => SolisPageTransitions.slideFade(
            key: state.pageKey,
            child: WatchProbeView(controller: widget.controller),
          ),
        ),
        GoRoute(
          path: '/studio',
          pageBuilder: (context, state) => SolisPageTransitions.slideFade(
            key: state.pageKey,
            child: DepthStudioView(controller: widget.controller),
          ),
        ),
        GoRoute(
          path: '/flow',
          pageBuilder: (context, state) => SolisPageTransitions.slideFade(
            key: state.pageKey,
            child: DailyFlowView(controller: widget.controller),
          ),
        ),
        GoRoute(
          path: '/camera',
          pageBuilder: (context, state) => SolisPageTransitions.slideFade(
            key: state.pageKey,
            child: RemoteCameraView(controller: widget.controller),
          ),
        ),
        GoRoute(
          path: '/gps-workout',
          pageBuilder: (context, state) => SolisPageTransitions.slideFade(
            key: state.pageKey,
            child: GpsWorkoutView(controller: widget.controller),
          ),
        ),
      ],
    );
  }

  @override
  void dispose() {
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'SOLIS',
      debugShowCheckedModeBanner: false,
      theme: SolisTheme.build(),
      routerConfig: _router,
    );
  }
}
