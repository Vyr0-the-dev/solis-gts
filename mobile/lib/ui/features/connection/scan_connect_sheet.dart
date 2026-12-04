import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/watch_telemetry.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

Future<void> showScanConnectSheet(
  BuildContext context,
  SolisWatchController controller,
) async {
  await controller.startScan();
  if (!context.mounted) return;
  await showModalBottomSheet<void>(
    context: context,
    useRootNavigator: true,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    builder: (ctx) => _ScanConnectSheet(controller: controller),
  );
  await controller.stopScan();
}

class _ScanConnectSheet extends StatelessWidget {
  const _ScanConnectSheet({required this.controller});

  final SolisWatchController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final s = controller.s;
        final isTr = s.isTr;
        final devices = controller.scannedDevices;

        return SolisGlassSheetFrame(
          maxHeightFactor: 0.80,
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

              // Sheet Header
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          s.scanWatches,
                          style: Theme.of(context).textTheme.titleLarge,
                        ),
                        const SizedBox(height: 3),
                        Row(
                          children: [
                            if (controller.isScanning) ...[
                              const SolisLoadingIndicator(
                                radius: 6.5,
                                color: SolisColors.appleBlue,
                              ),
                              const SizedBox(width: 7),
                            ],
                            Expanded(
                              child: Text(
                                controller.isScanning
                                    ? (isTr
                                        ? 'Yakındaki QCY Watch GTS aranıyor…'
                                        : 'Looking for nearby QCY Watch GTS…')
                                    : (isTr
                                        ? 'Bağlanmak istediğin saati seç'
                                        : 'Choose your watch to connect'),
                                overflow: TextOverflow.ellipsis,
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  if (!controller.isScanning)
                    SolisBouncyTap(
                      pressedScale: 0.92,
                      onTap: controller.startScan,
                      child: Container(
                        width: 36,
                        height: 36,
                        decoration: const BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(
                          CupertinoIcons.refresh,
                          size: 17,
                          color: SolisColors.inkPrimary,
                        ),
                      ),
                    ),
                ],
              ),

              if (controller.lastError != null) ...[
                const SizedBox(height: 14),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0x26FF453A),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    controller.lastError!,
                    style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 13),
                  ),
                ),
              ],

              const SizedBox(height: 18),

              if (devices.isEmpty)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 20),
                  child: Center(
                    child: Column(
                      children: [
                        SolisRadarScanner(
                          size: 136,
                          scanning: controller.isScanning,
                          centerChild: const IosIconBadge(
                            icon: CupertinoIcons.bluetooth,
                            color: SolisColors.appleBlue,
                            size: 38,
                          ),
                        ),
                        const SizedBox(height: 16),
                        Text(
                          isTr
                              ? 'Bluetooth açık ve saat yakınında olsun.'
                              : 'Keep Bluetooth on and your watch nearby.',
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                )
              else ...[
                if (controller.isScanning)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 14),
                    child: Center(
                      child: SolisRadarScanner(
                        size: 92,
                        scanning: true,
                        centerChild: const IosIconBadge(
                          icon: CupertinoIcons.bluetooth,
                          color: SolisColors.appleBlue,
                          size: 30,
                        ),
                      ),
                    ),
                  ),
                Flexible(
                  child: ListView.separated(
                    shrinkWrap: true,
                    itemCount: devices.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 8),
                    itemBuilder: (context, index) {
                      final dev = devices[index];
                      return SolisEntrance(
                        delay: Duration(milliseconds: (index * 40).clamp(0, 220)),
                        offsetY: 8,
                        child: _DeviceRow(
                          device: dev,
                          isTr: isTr,
                          connecting: (controller.linkState == WatchLinkState.connecting ||
                                  controller.linkState == WatchLinkState.discovering) &&
                              controller.connectedMac == dev.mac,
                          onTap: () async {
                            final ok = await controller.connectToWatch(dev.mac);
                            if (ok && context.mounted) {
                              Navigator.of(context).pop();
                            }
                          },
                        ),
                      );
                    },
                  ),
                ),
              ],
            ],
          ),
        );
      },
    );
  }
}

class _DeviceRow extends StatelessWidget {
  const _DeviceRow({
    required this.device,
    required this.isTr,
    required this.connecting,
    required this.onTap,
  });

  final ScannedWatchDevice device;
  final bool isTr;
  final bool connecting;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final badgeText = device.source == 'connected'
        ? (isTr ? 'Sistemde Bağlı' : 'System Linked')
        : device.bonded
            ? (isTr ? 'Eşleşmiş' : 'Paired')
            : '${device.rssi} dBm';

    return SolisBouncyTap(
      pressedScale: 0.985,
      onTap: connecting ? null : onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          children: [
            IosIconBadge(
              icon: Icons.watch_rounded,
              color: device.isQcyGts ? SolisColors.vermilion : SolisColors.inkMuted,
              size: 36,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    device.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: SolisColors.inkPrimary,
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    '${device.mac} · $badgeText',
                    style: const TextStyle(
                      color: SolisColors.inkSecondary,
                      fontSize: 12,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 8),
            if (connecting)
              const SolisLoadingIndicator(radius: 9, color: SolisColors.vermilion)
            else
              const Icon(
                CupertinoIcons.chevron_forward,
                size: 16,
                color: Color(0xFF636366),
              ),
          ],
        ),
      ),
    );
  }
}
