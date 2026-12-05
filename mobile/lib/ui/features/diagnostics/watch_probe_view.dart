import 'package:flutter/material.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

/// Read-only Hardware Diagnostics (`Teşhis · Watch Probe`) matching Board 4 Screen 12.
class WatchProbeView extends StatelessWidget {
  const WatchProbeView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final s = controller.s;
        final probe = controller.probe;
        final caps = probe?.featureBitmap?.capabilities ?? const <String, bool>{};
        final fw = controller.firewall;

        const chipKeys = [
          'weather7Day',
          'spo2Oxygen',
          'moodPressureFatigue',
          'bt3Calling',
          'sosContacts',
          'songInfoPush',
          'multipleSports',
          'customSmsReply',
          'unicodeTextPush',
          'findPhone',
        ];

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          extendBodyBehindAppBar: true,
          appBar: AppBar(title: Text(s.watchProbeTitle)),
          body: SolisAmbientBackdrop(
            glowColor: SolisColors.shieldEmerald,
            glowIntensity: 0.19,
            child: SafeArea(
              child: ListView(
                physics: const BouncingScrollPhysics(
                  parent: AlwaysScrollableScrollPhysics(),
                ),
                padding: const EdgeInsets.fromLTRB(18, 8, 18, 40),
                children: [
              // Core Telemetry Block
              SolisGlassCard(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _ProbeRow(
                      label: s.isTr ? 'Yazılım Sürümü (A1)' : 'Firmware (A1)',
                      value: probe?.firmwareVersion ?? '—',
                    ),
                    const Divider(height: 18),
                    _ProbeRow(
                      label: s.activeDial,
                      value: controller.activeDialDisplayName,
                      sub: probe?.dialConfig?.activeDialIdHex,
                    ),
                    const Divider(height: 18),
                    _ProbeRow(
                      label: s.isTr ? 'Yuva 0 (26 05 00)' : 'Slot 0 (26 05 00)',
                      value: probe?.slot0?.dialIdHex ?? '—',
                    ),
                    const Divider(height: 18),
                    _ProbeRow(
                      label: 'RSSI · MTU · 34F1',
                      value:
                          '${probe?.rssi ?? controller.rssi ?? "--"} dBm · MTU ${controller.mtu} · ${controller.maxCommLen} B',
                    ),
                    const Divider(height: 18),
                    _ProbeRow(
                      label: s.trueBatteryA2,
                      value: probe?.batteryA2 != null ? '%${probe!.batteryA2}' : '—',
                      sub: probe?.batteryGatt2A19 != null
                          ? 'GATT 2A19: %${probe!.batteryGatt2A19}'
                          : null,
                    ),
                    if (probe?.languageId != null || probe?.sosCount != null) ...[
                      const Divider(height: 18),
                      _ProbeRow(
                        label: s.isTr ? 'Derin Tarama (AF/37/34 AA)' : 'Deep (AF AA / 37 AA / 34 AA)',
                        value:
                            'Dil=${probe?.languageId ?? "-"} · SOS=${probe?.sosCount ?? "-"} · SpO2=0x${probe?.spo2Status?.toRadixString(16).toUpperCase() ?? "-"}',
                      ),
                    ],
                    if (probe?.quickSwitchSupportedHex != null || probe?.quickSwitchStatusHex != null) ...[
                      const Divider(height: 18),
                      _ProbeRow(
                        label: s.isTr ? 'Hızlı Anahtarlar (BE 01/02)' : 'Quick Switches (BE 01/02)',
                        value: probe?.quickSwitchStatusHex ?? '—',
                        sub: probe?.quickSwitchSupportedHex != null ? 'Sup: ${probe!.quickSwitchSupportedHex}' : null,
                      ),
                    ],
                    if (probe?.pushMsgSettingsHex != null) ...[
                      const Divider(height: 18),
                      _ProbeRow(
                        label: s.isTr ? 'Bildirim Maskesi (DB AA)' : 'Push Mask (DB AA)',
                        value: probe!.pushMsgSettingsHex!,
                      ),
                    ],
                    if (probe?.moodAlgoName != null || probe?.btMacHex != null) ...[
                      const Divider(height: 18),
                      _ProbeRow(
                        label: s.isTr ? 'Stres Motoru & BT MAC' : 'Stress Algo & BT MAC',
                        value: '${probe?.moodAlgoName ?? "-"} · ${probe?.moodActiveHex ?? "-"}',
                        sub: probe?.btMacHex != null ? 'AE: ${probe!.btMacHex}' : null,
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // Action buttons: Standard & Deep read-only probe
              Row(
                children: [
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: OutlinedButton.icon(
                        onPressed: controller.isConnected && !controller.isProbing
                            ? () => controller.probeWatch(deep: false)
                            : null,
                        style: OutlinedButton.styleFrom(
                          foregroundColor: SolisColors.inkPrimary,
                          side: const BorderSide(color: SolisColors.borderStrong, width: 0.9),
                          backgroundColor: SolisColors.surfaceShell,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                        ),
                        icon: const Icon(Icons.radar_rounded, size: 17),
                        label: Text(s.isTr ? 'Hızlı Tarama' : 'Quick Probe'),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: FilledButton.icon(
                        onPressed: controller.isConnected && !controller.isProbing
                            ? () => controller.probeWatch(deep: true)
                            : null,
                        style: FilledButton.styleFrom(
                          backgroundColor: SolisColors.vermilion,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                        ),
                        icon: controller.isProbing
                            ? const SolisLoadingIndicator(
                                radius: 7.5,
                                color: Colors.white,
                              )
                            : const Icon(Icons.troubleshoot_rounded, size: 17),
                        label: Text(s.isTr ? 'Derin Tarama' : 'Deep Probe'),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 18),

              // 33F1 Live Hardware Capability Pills
              Text(
                s.isTr ? '33F1 Canlı Donanım Özellikleri' : '33F1 Live Capabilities',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: chipKeys.map((key) {
                  final known = caps.containsKey(key);
                  final active = caps[key] == true;
                  return Container(
                    padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 8.5),
                    decoration: BoxDecoration(
                      color: active ? SolisColors.surfaceElevated : SolisColors.surfaceShell,
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(
                        color: active
                            ? SolisColors.signalEmerald.withValues(alpha: 0.36)
                            : SolisColors.border,
                        width: 0.9,
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 6,
                          height: 6,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: !known
                                ? SolisColors.inkMuted
                                : active
                                    ? SolisColors.signalEmerald
                                    : const Color(0xFF444854),
                          ),
                        ),
                        const SizedBox(width: 7),
                        Text(
                          s.capabilityLabel(key),
                          style: TextStyle(
                            color: active
                                ? SolisColors.inkPrimary
                                : SolisColors.inkSecondary,
                            fontSize: 12.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                  );
                }).toList(),
              ),
              const SizedBox(height: 16),

              // Permanent Emerald DFU Firewall Card
              SolisGlassCard(
                emeraldGlow: true,
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(
                          Icons.verified_user_rounded,
                          color: SolisColors.signalEmerald,
                          size: 26,
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                s.dfuShieldActive,
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontSize: 15,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                probe?.singleBankOta == true
                                    ? (s.isTr
                                        ? 'Tek-bank OTA tespit edildi (FFE1=0 B) · Yazma kilitli'
                                        : 'Single-bank OTA detected (FFE1=0 B) · Writes locked')
                                    : (s.isTr
                                        ? 'RealSil DFU ve Sessiz OTA servisleri GATT katmanında engelli'
                                        : 'RealSil DFU & Silent OTA blocked at Kotlin GATT layer'),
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
                    const SizedBox(height: 12),
                    Text(
                      s.isTr
                          ? 'Engelli Servis: ${fw.blockedServices.join(" · ")}\n'
                              'Engelli Komut: ${fw.blockedOpcodes.join(" · ")}\n'
                              'İzinli: ${fw.allowedWriteChannels.join(", ")} · Engellenen deneme: ${fw.blockedAttempts}'
                          : 'Blocked Services: ${fw.blockedServices.join(" · ")}\n'
                              'Blocked Opcodes: ${fw.blockedOpcodes.join(" · ")}\n'
                              'Allowlist: ${fw.allowedWriteChannels.join(", ")} · Blocked attempts: ${fw.blockedAttempts}',
                      style: SolisTheme.mono(
                        color: SolisColors.inkSecondary,
                        size: 11,
                        weight: FontWeight.w400,
                        height: 1.48,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),

              // Read-Only Lab Diagnostics & Official OTA Version Check
              Text(
                s.isTr ? 'Salt-Okunur Lab Teşhis & OTA Kontrolü' : 'Read-Only Lab Diagnostics & OTA Check',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 10),
              SolisGlassCard(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        for (final item in [
                          ('bt_mac', 'BT MAC (0xAE)'),
                          ('live_steps', s.isTr ? 'Anlık Adım (0xB1)' : 'Live Steps (0xB1)'),
                          ('gsensor', 'G-Sensör (0xE7)'),
                          ('hardfault_log', 'HardFault (FE 06)'),
                          ('sleep_log', s.isTr ? 'Uyku Log (FE 07)' : 'Sleep Log (FE 07)'),
                        ])
                          ActionChip(
                            label: Text(item.$2, style: const TextStyle(fontSize: 12)),
                            onPressed: controller.isConnected && !controller.isRunningLab
                                ? () => controller.runLabDiagnostic(item.$1)
                                : null,
                          ),
                        ActionChip(
                          avatar: controller.isCheckingOta
                              ? const SolisLoadingIndicator(radius: 6)
                              : const Icon(Icons.cloud_done_rounded, size: 15),
                          label: Text(
                            s.isTr ? 'QCY OTA Sürüm Kontrolü' : 'QCY OTA Version Check',
                            style: const TextStyle(fontSize: 12),
                          ),
                          onPressed: !controller.isCheckingOta ? controller.checkQcyFirmwareVersion : null,
                        ),
                      ],
                    ),
                    if (controller.lastLabDiagnostic != null) ...[
                      const SizedBox(height: 10),
                      Text(
                        '${controller.lastLabDiagnostic!['summary'] ?? controller.lastLabDiagnostic!['error'] ?? ''}',
                        style: SolisTheme.mono(color: SolisColors.inkPrimary, size: 11.5, weight: FontWeight.w600),
                      ),
                      if ((controller.lastLabDiagnostic!['rawHex'] as String?)?.isNotEmpty == true)
                        Text(
                          '${controller.lastLabDiagnostic!['rawHex']}',
                          style: SolisTheme.mono(color: SolisColors.inkMuted, size: 10.5),
                        ),
                    ],
                    if (controller.lastOtaCheck != null) ...[
                      const SizedBox(height: 10),
                      Text(
                        controller.lastOtaCheck!['hasUpdate'] == true
                            ? (s.isTr
                                ? 'Yeni sürüm var: ${controller.lastOtaCheck!['latestVersion']} (salt-okunur; DFU engelli)'
                                : 'Update available: ${controller.lastOtaCheck!['latestVersion']} (read-only; DFU locked)')
                            : (s.isTr
                                ? 'Yazılım güncel: ${controller.lastOtaCheck!['latestVersion']}'
                                : 'Firmware up to date: ${controller.lastOtaCheck!['latestVersion']}'),
                        style: SolisTheme.mono(color: SolisColors.signalEmerald, size: 11.5, weight: FontWeight.w600),
                      ),
                    ],
                  ],
                ),
              ),

              // Recent Watchface Upload History (SQLite)
              if (controller.uploadHistory.isNotEmpty) ...[
                const SizedBox(height: 18),
                Text(
                  s.isTr ? 'Son Kadran Aktarımları' : 'Recent Watchface Transfers',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 8),
                SolisGlassCard(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                  child: Column(
                    children: controller.uploadHistory.take(8).map((rec) {
                      return Padding(
                        padding: const EdgeInsets.symmetric(vertical: 8),
                        child: Row(
                          children: [
                            Icon(
                              rec.success
                                  ? Icons.check_circle_rounded
                                  : Icons.error_rounded,
                              size: 16,
                              color: rec.success
                                  ? SolisColors.shieldEmerald
                                  : SolisColors.vermilion,
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                rec.dialName,
                                style: const TextStyle(
                                  color: SolisColors.inkPrimary,
                                  fontSize: 13,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                            Text(
                              '${rec.durationSeconds.toStringAsFixed(1)}s · ${rec.speedKiBs.toStringAsFixed(1)} KiB/s',
                              style: const TextStyle(
                                color: SolisColors.inkSecondary,
                                fontSize: 11.5,
                                fontFeatures: [FontFeature.tabularFigures()],
                              ),
                            ),
                          ],
                        ),
                      );
                    }).toList(),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
        );
      },
    );
  }
}

class _ProbeRow extends StatelessWidget {
  const _ProbeRow({required this.label, required this.value, this.sub});

  final String label;
  final String value;
  final String? sub;

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          flex: 4,
          child: Text(
            label,
            style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          flex: 6,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                value,
                textAlign: TextAlign.right,
                style: SolisTheme.mono(
                  color: SolisColors.inkPrimary,
                  size: 12.5,
                  weight: FontWeight.w600,
                ),
              ),
              if (sub != null)
                Text(
                  sub!,
                  textAlign: TextAlign.right,
                  style: SolisTheme.mono(
                    color: SolisColors.inkMuted,
                    size: 10.5,
                    weight: FontWeight.w400,
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}
