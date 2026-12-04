import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/watchface_item.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import '../../core/watchface_preview_image.dart';
import '../connection/scan_connect_sheet.dart';
import 'binary_watchface_editor_view.dart';

Future<void> showTurboUploadSheet(
  BuildContext context,
  SolisWatchController controller,
  WatchfaceItem item,
) async {
  controller.resetUploadProgress();
  await showModalBottomSheet<void>(
    context: context,
    useRootNavigator: true,
    isScrollControlled: true,
    isDismissible: true,
    enableDrag: true,
    backgroundColor: Colors.transparent,
    builder: (ctx) => _TurboUploadSheet(controller: controller, item: item),
  );
  controller.resetUploadProgress();
}

class _TurboUploadSheet extends StatelessWidget {
  const _TurboUploadSheet({
    required this.controller,
    required this.item,
  });

  final SolisWatchController controller;
  final WatchfaceItem item;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final s = controller.s;
        final isTr = s.isTr;
        final up = controller.uploadProgress;
        final isActive = up.isActive;
        final isDone = up.phase == 'complete';
        final isErr = up.phase == 'error';
        final progressFraction = isDone
            ? 1.0
            : up.phase == 'handshake'
                ? 0.05
                : (up.percent / 100.0).clamp(0.0, 1.0);
        final ringColor = isDone
            ? SolisColors.appleGreen
            : isErr
                ? SolisColors.appleRed
                : SolisColors.vermilion;

        return PopScope(
          canPop: !isActive,
          child: SolisGlassSheetFrame(
            canDismissByDrag: !isActive,
            padding: const EdgeInsets.fromLTRB(22, 12, 22, 24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                // Grabber pill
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
                const SizedBox(height: 12),

                // Top Bar: optional Delete | Title | Close
                Row(
                  children: [
                    SizedBox(
                      width: 36,
                      child: (!isActive && item.source != WatchfaceSource.qcyStore)
                          ? SolisBouncyTap(
                              pressedScale: 0.90,
                              onTap: () async {
                                final ok = await showCupertinoDialog<bool>(
                                  context: context,
                                  builder: (ctx) => CupertinoAlertDialog(
                                    title: Text(isTr ? 'Kadranı Sil' : 'Delete Watchface'),
                                    content: Padding(
                                      padding: const EdgeInsets.only(top: 6),
                                      child: Text(
                                        isTr
                                            ? '"${item.name}" kadranını silmek istediğine emin misin?'
                                            : 'Delete "${item.name}" from your watchfaces?',
                                      ),
                                    ),
                                    actions: [
                                      CupertinoDialogAction(
                                        onPressed: () => Navigator.of(ctx).pop(false),
                                        child: Text(isTr ? 'Vazgeç' : 'Cancel'),
                                      ),
                                      CupertinoDialogAction(
                                        isDestructiveAction: true,
                                        onPressed: () => Navigator.of(ctx).pop(true),
                                        child: Text(isTr ? 'Sil' : 'Delete'),
                                      ),
                                    ],
                                  ),
                                );
                                if (ok == true) {
                                  await controller.deleteCustomOrStudioWatchface(item);
                                  if (context.mounted) {
                                    Navigator.of(context).pop();
                                  }
                                }
                              },
                              child: Container(
                                width: 32,
                                height: 32,
                                decoration: const BoxDecoration(
                                  color: SolisColors.surfaceElevated,
                                  shape: BoxShape.circle,
                                ),
                                child: const Icon(
                                  CupertinoIcons.trash,
                                  color: SolisColors.inkSecondary,
                                  size: 16,
                                ),
                              ),
                            )
                          : const SizedBox.shrink(),
                    ),
                    Expanded(
                      child: Column(
                        children: [
                          Text(
                            item.name,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            textAlign: TextAlign.center,
                            style: const TextStyle(
                              color: SolisColors.inkPrimary,
                              fontSize: 18,
                              fontWeight: FontWeight.w700,
                              letterSpacing: -0.35,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            '${item.snNoHex} · ${item.sizeKiB.toStringAsFixed(1)} KB',
                            style: const TextStyle(
                              color: SolisColors.inkSecondary,
                              fontSize: 12.5,
                              fontFeatures: [FontFeature.tabularFigures()],
                            ),
                          ),
                        ],
                      ),
                    ),
                    SizedBox(
                      width: 36,
                      child: isActive
                          ? const SizedBox.shrink()
                          : SolisBouncyTap(
                              pressedScale: 0.90,
                              onTap: () => Navigator.of(context).pop(),
                              child: Container(
                                width: 32,
                                height: 32,
                                decoration: const BoxDecoration(
                                  color: SolisColors.surfaceElevated,
                                  shape: BoxShape.circle,
                                ),
                                child: const Icon(
                                  CupertinoIcons.xmark,
                                  color: SolisColors.inkSecondary,
                                  size: 15,
                                ),
                              ),
                            ),
                    ),
                  ],
                ),
                const SizedBox(height: 22),

                // Apple Fitness–style Ring wrapping the strapped watch render
                VermilionRingGauge(
                  progress: up.phase == 'idle' ? 0.0 : progressFraction,
                  size: 244,
                  strokeWidth: 8,
                  color: ringColor,
                  activePulse: isActive,
                  child: Stack(
                    alignment: Alignment.center,
                    children: [
                      WatchSilhouetteFrame(
                        item: item,
                        width: 118,
                        showStraps: true,
                      ),
                      if (isDone)
                        const SolisAnimatedCheckmark(
                          size: 48,
                          color: SolisColors.appleGreen,
                        ),
                    ],
                  ),
                ),
                const SizedBox(height: 18),

                // Giant crisp JetBrainsMono tabular readout
                if (up.phase == 'idle')
                  Text(
                    '${item.sizeKiB.toStringAsFixed(1)} KB',
                    style: SolisTheme.mono(
                      color: SolisColors.inkPrimary,
                      size: 32,
                      weight: FontWeight.w700,
                      letterSpacing: -1.1,
                    ),
                  )
                else
                  SolisAnimatedNumber(
                    value: isDone ? 100 : up.percent.round(),
                    prefix: '%',
                    duration: const Duration(milliseconds: 200),
                    style: SolisTheme.mono(
                      color: isDone ? SolisColors.signalEmerald : SolisColors.inkPrimary,
                      size: 35,
                      weight: FontWeight.w700,
                      letterSpacing: -1.2,
                    ),
                  ),
                const SizedBox(height: 6),

                // Phase status with calm Cupertino spinner while active
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    if (isActive) ...[
                      const SolisLoadingIndicator(radius: 7, color: SolisColors.vermilion),
                      const SizedBox(width: 8),
                    ],
                    Text(
                      s.uploadPhaseLabel(up.phase),
                      style: TextStyle(
                        color: isDone
                            ? SolisColors.signalEmerald
                            : isErr
                                ? SolisColors.signalCrimson
                                : SolisColors.inkSecondary,
                        fontSize: 13.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ],
                ),

                const SizedBox(height: 14),

                // Recessed Double-Bezel telemetry pill
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                  decoration: BoxDecoration(
                    color: SolisColors.surfaceShell,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: SolisColors.border, width: 0.9),
                  ),
                  child: Text(
                    _buildTelemetryLine(up),
                    textAlign: TextAlign.center,
                    style: SolisTheme.mono(
                      color: SolisColors.inkSecondary,
                      size: 11.5,
                      weight: FontWeight.w600,
                    ),
                  ),
                ),

                if (isErr && up.error != null) ...[
                  const SizedBox(height: 12),
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: const Color(0x26FF453A),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Text(
                      up.error!,
                      textAlign: TextAlign.center,
                      style: const TextStyle(
                        fontSize: 12.5,
                        color: SolisColors.inkPrimary,
                      ),
                    ),
                  ),
                ],

                const SizedBox(height: 12),
                DfuFirewallBadge(label: s.dfuShieldActive, compact: true),
                const SizedBox(height: 16),

                // Full-Detail Binary Watchface Editor entry for every local/bundled/studio watchface
                if (!isActive && !isDone && item.source != WatchfaceSource.qcyStore) ...[
                  SolisBouncyTap(
                    pressedScale: 0.98,
                    onTap: () async {
                      final rootNav = Navigator.of(context, rootNavigator: true);
                      rootNav.pop();
                      await rootNav.push<WatchfaceItem>(
                        CupertinoPageRoute(
                          fullscreenDialog: true,
                          builder: (_) => BinaryWatchfaceEditorView(
                            controller: controller,
                            item: item,
                          ),
                        ),
                      );
                    },
                    child: Container(
                      width: double.infinity,
                      height: 44,
                      decoration: BoxDecoration(
                        color: SolisColors.surfaceShell,
                        borderRadius: BorderRadius.circular(999),
                        border: Border.all(
                          color: SolisColors.vermilion.withValues(alpha: 0.45),
                          width: 1.0,
                        ),
                      ),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Icon(CupertinoIcons.slider_horizontal_3, size: 16, color: SolisColors.vermilion),
                          const SizedBox(width: 8),
                          Text(
                            isTr ? 'Detaylı Düzenle (Katman / Renk / Stil)' : 'Full Binary Editor (Layers / Style)',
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
                  const SizedBox(height: 10),
                ],

                // Action Pill
                if (isActive)
                  SolisBouncyTap(
                    pressedScale: 0.98,
                    onTap: controller.cancelUpload,
                    child: Container(
                      width: double.infinity,
                      height: 50,
                      decoration: BoxDecoration(
                        color: SolisColors.surfaceElevated,
                        borderRadius: BorderRadius.circular(999),
                      ),
                      child: Center(
                        child: Text(
                          s.cancel,
                          style: const TextStyle(
                            color: SolisColors.appleRed,
                            fontSize: 15.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ),
                  )
                else if (isDone)
                  SolisPrimaryButton(
                    label: s.close,
                    icon: CupertinoIcons.checkmark,
                    onPressed: () => Navigator.of(context).pop(),
                  )
                else if (!controller.isConnected)
                  SolisPrimaryButton(
                    label: s.connectWatch,
                    icon: CupertinoIcons.bluetooth,
                    onPressed: () => showScanConnectSheet(context, controller),
                  )
                else
                  SolisPrimaryButton(
                    label: s.uploadToWatch,
                    icon: CupertinoIcons.arrow_up_circle_fill,
                    onPressed: () => controller.uploadWatchface(item),
                  ),
              ],
            ),
          ),
        );
      },
    );
  }

  String _buildTelemetryLine(dynamic up) {
    final savings = item.compressionSavingsPercent;
    final modeTag = item.isCompressed
        ? (savings != null ? 'RLE %$savings' : 'RLE')
        : 'RAW';
    final animTag = item.isAnimated ? ' · 2 HZ' : '';
    final sizeTag = '${item.sizeKiB.toStringAsFixed(0)} KB';
    if (up.phase == 'idle') {
      return '$modeTag$animTag · $sizeTag · ${item.snNoHex} · Slot 0';
    }
    final speedTag =
        up.speedKiBs > 0 ? '${up.speedKiBs.toStringAsFixed(1)} KiB/s' : '…';
    final etaTag = up.etaSeconds > 0
        ? '${up.etaSeconds.toStringAsFixed(0)} ${controller.s.isTr ? "sn" : "s"}'
        : '0 ${controller.s.isTr ? "sn" : "s"}';
    return '$modeTag$animTag · $sizeTag · $speedTag · $etaTag';
  }
}
