import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../data/services/native_settings_service.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

/// Time-based automatic watchface slot switcher sheet (`0x26 06 <slot>`).
Future<void> showWatchfaceScheduleSheet(
  BuildContext context,
  SolisWatchController controller,
) async {
  final isTr = controller.s.isTr;
  await controller.loadWatchfaceSchedule();
  if (!context.mounted) return;

  var enabled = controller.watchfaceSchedule.enabled;
  var rules = List<WatchfaceScheduleRuleItem>.from(controller.watchfaceSchedule.rules);

  const dayTr = ['Pt', 'Sa', 'Ça', 'Pe', 'Cu', 'Ct', 'Pz'];
  const dayEn = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'];

  Future<void> editRule(
    BuildContext ctx,
    void Function(VoidCallback) setSheet, {
    int? index,
  }) async {
    final existing = index != null ? rules[index] : null;
    var hour = existing?.hour ?? 12;
    var minute = existing?.minute ?? 0;
    var slot = existing?.slotIndex ?? 6;
    var mask = existing?.daysMask ?? 0x7F;
    final labelCtrl = TextEditingController(text: existing?.label ?? '');

    await showModalBottomSheet<void>(
      context: ctx,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (rCtx) => StatefulBuilder(
        builder: (rCtx, setRule) => Padding(
          padding: EdgeInsets.only(bottom: MediaQuery.of(rCtx).viewInsets.bottom),
          child: SolisGlassSheetFrame(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  existing == null
                      ? (isTr ? 'Yeni Kadran Kuralı' : 'New Watchface Rule')
                      : (isTr ? 'Kuralı Düzenle' : 'Edit Rule'),
                  style: const TextStyle(fontSize: 16.5, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    SolisBouncyTap(
                      onTap: () async {
                        final picked = await showTimePicker(
                          context: rCtx,
                          initialTime: TimeOfDay(hour: hour, minute: minute),
                        );
                        if (picked != null) {
                          setRule(() {
                            hour = picked.hour;
                            minute = picked.minute;
                          });
                        }
                      },
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: SolisColors.borderStrong),
                        ),
                        child: Row(
                          children: [
                            const Icon(CupertinoIcons.clock, size: 16, color: SolisColors.vermilionBright),
                            const SizedBox(width: 8),
                            Text(
                              '${hour.toString().padLeft(2, '0')}:${minute.toString().padLeft(2, '0')}',
                              style: SolisTheme.mono(size: 16, weight: FontWeight.w800),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextField(
                        controller: labelCtrl,
                        style: const TextStyle(fontSize: 14, color: SolisColors.inkPrimary),
                        decoration: InputDecoration(
                          hintText: isTr ? 'Etiket (ör. İş / Gece)' : 'Label (e.g. Work / Night)',
                          hintStyle: const TextStyle(color: SolisColors.inkMuted, fontSize: 13),
                          filled: true,
                          fillColor: SolisColors.surfaceElevated,
                          contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Text(
                  isTr ? 'HEDEF SAAT SLOTU (0x26 06)' : 'TARGET WATCH SLOT (0x26 06)',
                  style: SolisTheme.mono(size: 10, color: SolisColors.inkMuted, letterSpacing: 0.8),
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 6,
                  children: List.generate(6, (i) {
                    final sIdx = i + 1;
                    final sel = sIdx == slot;
                    return ChoiceChip(
                      selected: sel,
                      selectedColor: SolisColors.selectionSurface,
                      label: Text(
                        sIdx == 6 ? (isTr ? 'Özel #6' : 'Custom #6') : '#$sIdx',
                        style: SolisTheme.mono(
                          size: 11.5,
                          weight: FontWeight.w700,
                          color: sel ? SolisColors.vermilionBright : SolisColors.inkPrimary,
                        ),
                      ),
                      onSelected: (_) => setRule(() => slot = sIdx),
                    );
                  }),
                ),
                const SizedBox(height: 12),
                Text(
                  isTr ? 'GÜNLER' : 'DAYS',
                  style: SolisTheme.mono(size: 10, color: SolisColors.inkMuted, letterSpacing: 0.8),
                ),
                const SizedBox(height: 8),
                Row(
                  children: List.generate(7, (d) {
                    final on = (mask & (1 << d)) != 0;
                    return Expanded(
                      child: Padding(
                        padding: EdgeInsets.only(right: d == 6 ? 0 : 4),
                        child: SolisBouncyTap(
                          onTap: () => setRule(() {
                            final next = on ? (mask & ~(1 << d)) : (mask | (1 << d));
                            if (next != 0) mask = next;
                          }),
                          child: Container(
                            height: 32,
                            alignment: Alignment.center,
                            decoration: BoxDecoration(
                              color: on ? SolisColors.vermilionSoft : SolisColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(
                                color: on ? SolisColors.vermilion : SolisColors.border,
                              ),
                            ),
                            child: Text(
                              (isTr ? dayTr : dayEn)[d],
                              style: SolisTheme.mono(
                                size: 10.5,
                                weight: FontWeight.w700,
                                color: on ? SolisColors.vermilionBright : SolisColors.inkMuted,
                              ),
                            ),
                          ),
                        ),
                      ),
                    );
                  }),
                ),
                const SizedBox(height: 14),
                SolisPrimaryButton(
                  label: isTr ? 'Kuralı Kaydet' : 'Save Rule',
                  icon: CupertinoIcons.checkmark,
                  onPressed: () {
                    final nextItem = WatchfaceScheduleRuleItem(
                      id: existing?.id ?? 'wf_${DateTime.now().millisecondsSinceEpoch}',
                      enabled: existing?.enabled ?? true,
                      hour: hour,
                      minute: minute,
                      slotIndex: slot,
                      daysMask: mask,
                      label: labelCtrl.text.trim(),
                    );
                    setSheet(() {
                      if (index != null) {
                        rules[index] = nextItem;
                      } else {
                        rules.add(nextItem);
                      }
                      rules.sort((a, b) => (a.hour * 60 + a.minute).compareTo(b.hour * 60 + b.minute));
                    });
                    Navigator.pop(rCtx);
                  },
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  await showModalBottomSheet<void>(
    context: context,
    useRootNavigator: true,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setSheet) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.78,
        maxChildSize: 0.92,
        builder: (ctx, _) => SolisGlassSheetFrame(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          isTr ? 'Otomatik Kadran Zamanlayıcı' : 'Smart Watchface Scheduler',
                          style: const TextStyle(fontSize: 16.5, fontWeight: FontWeight.w800),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          isTr
                              ? 'Yeniden .bin yüklemeden 0.2 sn\'de slot değiştirir (0x26 06)'
                              : 'Switches slots in 0.2s without re-uploading .bin (0x26 06)',
                          style: const TextStyle(fontSize: 11.5, color: SolisColors.inkSecondary),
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
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: SolisColors.inkPrimary,
                        side: const BorderSide(color: SolisColors.borderStrong),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(11)),
                      ),
                      onPressed: () => editRule(ctx, setSheet),
                      icon: const Icon(CupertinoIcons.add, size: 15, color: SolisColors.vermilionBright),
                      label: Text(isTr ? 'Kural Ekle' : 'Add Rule', style: const TextStyle(fontSize: 12.5)),
                    ),
                  ),
                  const SizedBox(width: 8),
                  if (controller.isConnected)
                    OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: SolisColors.signalEmerald,
                        side: const BorderSide(color: SolisColors.borderStrong),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(11)),
                      ),
                      onPressed: () async {
                        await controller.saveWatchfaceSchedule(enabled: enabled, rules: rules);
                        await controller.applyWatchfaceScheduleNow();
                      },
                      icon: const Icon(CupertinoIcons.bolt_fill, size: 14),
                      label: Text(isTr ? 'Şimdi Uygula' : 'Apply Now', style: const TextStyle(fontSize: 12.5)),
                    ),
                ],
              ),
              const SizedBox(height: 10),
              Expanded(
                child: rules.isEmpty
                    ? Center(
                        child: Text(
                          isTr ? 'Kural yok. Yukarıdan yeni zaman kuralı ekle.' : 'No rules yet. Add one above.',
                          style: const TextStyle(color: SolisColors.inkMuted, fontSize: 13),
                        ),
                      )
                    : ListView.separated(
                        itemCount: rules.length,
                        separatorBuilder: (_, _) => const SizedBox(height: 8),
                        itemBuilder: (_, idx) {
                          final r = rules[idx];
                          return SolisGlassCard(
                            padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 10),
                            onTap: () => editRule(ctx, setSheet, index: idx),
                            child: Row(
                              children: [
                                Text(
                                  r.timeText,
                                  style: SolisTheme.mono(
                                    size: 18,
                                    weight: FontWeight.w800,
                                    color: r.enabled ? SolisColors.inkPrimary : SolisColors.inkMuted,
                                  ),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        'Slot #${r.slotIndex}${r.slotIndex == 6 ? (isTr ? " (Özel)" : " (Custom)") : ""}${r.label.isNotEmpty ? " · ${r.label}" : ""}',
                                        style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700),
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        r.daysMask == 0x7F
                                            ? (isTr ? 'Her gün' : 'Every day')
                                            : List.generate(7, (d) => (r.daysMask & (1 << d)) != 0 ? (isTr ? dayTr : dayEn)[d] : null)
                                                .whereType<String>()
                                                .join(', '),
                                        style: SolisTheme.mono(size: 10.5, color: SolisColors.inkMuted),
                                      ),
                                    ],
                                  ),
                                ),
                                Transform.scale(
                                  scale: 0.78,
                                  child: CupertinoSwitch(
                                    value: r.enabled,
                                    activeTrackColor: SolisColors.vermilion,
                                    onChanged: (v) => setSheet(() => rules[idx] = r.copyWith(enabled: v)),
                                  ),
                                ),
                                IconButton(
                                  visualDensity: VisualDensity.compact,
                                  icon: const Icon(CupertinoIcons.trash, size: 16, color: SolisColors.signalCrimson),
                                  onPressed: () => setSheet(() => rules.removeAt(idx)),
                                ),
                              ],
                            ),
                          );
                        },
                      ),
              ),
              const SizedBox(height: 10),
              SolisPrimaryButton(
                label: isTr ? 'Zamanlayıcıyı Kaydet' : 'Save Schedule',
                icon: CupertinoIcons.checkmark,
                onPressed: () async {
                  Navigator.pop(ctx);
                  await controller.saveWatchfaceSchedule(enabled: enabled, rules: rules);
                },
              ),
            ],
          ),
        ),
      ),
    ),
  );
}
