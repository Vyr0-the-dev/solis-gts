import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/watch_settings_models.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_strings.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import '../connection/scan_connect_sheet.dart';

/// Watch & App Settings (`Saat Ayarları`) — 1:1 Apple iOS 18 grouped inset settings
/// with colored squircle `IosIconBadge`s, `CupertinoSwitch` toggles, and bottom-sheet pickers.
/// All Phase 5 BLE controls remain 100% live (`0x51`, `0xD7`, `0xD5`, `0xD4`, `0xA9`, `0xDE`, `0xA0`, `0xAF AB`).
class SettingsView extends StatelessWidget {
  const SettingsView({super.key, required this.controller});

  final SolisWatchController controller;

  String _fmtTime(int h, int m) =>
      '${h.toString().padLeft(2, '0')}:${m.toString().padLeft(2, '0')}';

  // ── Alarms Manager Sheet (`0x51`) ─────────────────────────────────────────

  Future<void> _showAlarmsListSheet(BuildContext context) async {
    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => ListenableBuilder(
        listenable: controller,
        builder: (ctx, _) {
          final isTr = controller.s.isTr;
          final alarms = controller.watchSettings.alarms;
          return SolisGlassSheetFrame(
            maxHeightFactor: 0.78,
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
                Row(
                  children: [
                    Text(
                      isTr ? 'Alarmlar' : 'Alarms',
                      style: Theme.of(ctx).textTheme.titleLarge,
                    ),
                    const Spacer(),
                    if (alarms.length < 5)
                      SolisBouncyTap(
                        pressedScale: 0.94,
                        onTap: () => _showAlarmEditorSheet(ctx),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                          decoration: BoxDecoration(
                            color: SolisColors.vermilion,
                            borderRadius: BorderRadius.circular(999),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Icon(CupertinoIcons.add, size: 15, color: Colors.white),
                              const SizedBox(width: 4),
                              Text(
                                isTr ? 'Ekle' : 'Add',
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 13,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                  ],
                ),
                const SizedBox(height: 16),
                if (alarms.isEmpty)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 28),
                    child: Center(
                      child: Text(
                        isTr
                            ? 'Henüz saat alarmı yok. En fazla 5 etiketli alarm ekleyebilirsin.'
                            : 'No watch alarms yet. Add up to 5 labeled alarms.',
                        textAlign: TextAlign.center,
                        style: Theme.of(ctx).textTheme.bodySmall,
                      ),
                    ),
                  )
                else
                  Flexible(
                    child: ListView.separated(
                      shrinkWrap: true,
                      itemCount: alarms.length,
                      separatorBuilder: (_, _) => const Divider(
                        height: 0.5,
                        thickness: 0.5,
                        color: SolisColors.separator,
                      ),
                      itemBuilder: (ctx, i) {
                        final a = alarms[i];
                        return SolisBouncyTap(
                          pressedScale: 0.99,
                          onTap: () => _showAlarmEditorSheet(
                            ctx,
                            existing: a,
                            existingIndex: i,
                          ),
                          child: Padding(
                            padding: const EdgeInsets.symmetric(vertical: 12),
                            child: Row(
                              children: [
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Row(
                                        crossAxisAlignment: CrossAxisAlignment.baseline,
                                        textBaseline: TextBaseline.alphabetic,
                                        children: [
                                          Text(
                                            a.timeFormatted,
                                            style: const TextStyle(
                                              color: SolisColors.inkPrimary,
                                              fontSize: 28,
                                              fontWeight: FontWeight.w600,
                                              letterSpacing: -0.7,
                                              fontFeatures: [FontFeature.tabularFigures()],
                                            ),
                                          ),
                                          const SizedBox(width: 10),
                                          Expanded(
                                            child: Text(
                                              a.label,
                                              maxLines: 1,
                                              overflow: TextOverflow.ellipsis,
                                              style: const TextStyle(
                                                color: SolisColors.inkSecondary,
                                                fontSize: 14,
                                                fontWeight: FontWeight.w500,
                                              ),
                                            ),
                                          ),
                                        ],
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        a.repeatSummary(isTr),
                                        style: const TextStyle(
                                          color: SolisColors.inkMuted,
                                          fontSize: 12,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                CupertinoSwitch(
                                  value: a.enabled,
                                  activeTrackColor: SolisColors.vermilion,
                                  onChanged: (v) async {
                                    final next = List<WatchAlarmItem>.from(alarms);
                                    next[i] = next[i].copyWith(enabled: v);
                                    await controller.saveAndSyncAlarms(next);
                                  },
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
                  ),
              ],
            ),
          );
        },
      ),
    );
  }

  Future<void> _showAlarmEditorSheet(
    BuildContext context, {
    WatchAlarmItem? existing,
    int? existingIndex,
  }) async {
    final isTr = controller.s.isTr;
    var hour = existing?.hour ?? 7;
    var minute = existing?.minute ?? 30;
    var daysMask = existing?.daysMask ?? WatchAlarmItem.weekdays;
    final labelCtrl = TextEditingController(
      text: existing?.label ?? (isTr ? 'Sabah' : 'Morning'),
    );

    final dayDefs = isTr
        ? const [
            (WatchAlarmItem.bitMon, 'Pzt'),
            (WatchAlarmItem.bitTue, 'Sal'),
            (WatchAlarmItem.bitWed, 'Çar'),
            (WatchAlarmItem.bitThu, 'Per'),
            (WatchAlarmItem.bitFri, 'Cum'),
            (WatchAlarmItem.bitSat, 'Cmt'),
            (WatchAlarmItem.bitSun, 'Paz'),
          ]
        : const [
            (WatchAlarmItem.bitMon, 'Mon'),
            (WatchAlarmItem.bitTue, 'Tue'),
            (WatchAlarmItem.bitWed, 'Wed'),
            (WatchAlarmItem.bitThu, 'Thu'),
            (WatchAlarmItem.bitFri, 'Fri'),
            (WatchAlarmItem.bitSat, 'Sat'),
            (WatchAlarmItem.bitSun, 'Sun'),
          ];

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
              const SizedBox(height: 14),
              Text(
                existing == null
                    ? (isTr ? 'Yeni Alarm' : 'New Alarm')
                    : (isTr ? 'Alarmı Düzenle' : 'Edit Alarm'),
                style: Theme.of(ctx).textTheme.titleLarge,
              ),
              const SizedBox(height: 16),
              Center(
                child: SolisBouncyTap(
                  pressedScale: 0.96,
                  onTap: () async {
                    final picked = await showTimePicker(
                      context: ctx,
                      initialTime: TimeOfDay(hour: hour, minute: minute),
                    );
                    if (picked != null) {
                      setSheet(() {
                        hour = picked.hour;
                        minute = picked.minute;
                      });
                    }
                  },
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 30, vertical: 14),
                    decoration: BoxDecoration(
                      color: SolisColors.surfaceElevated,
                      borderRadius: BorderRadius.circular(18),
                    ),
                    child: Text(
                      _fmtTime(hour, minute),
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 40,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -1.0,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              TextField(
                controller: labelCtrl,
                maxLength: 20,
                style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14.5),
                decoration: InputDecoration(
                  hintText: isTr ? 'Alarm etiketi' : 'Alarm label',
                  counterText: '',
                  filled: true,
                  fillColor: SolisColors.surfaceElevated,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                    borderSide: BorderSide.none,
                  ),
                ),
              ),
              const SizedBox(height: 14),
              Text(
                isTr ? 'Tekrar Günleri' : 'Repeat',
                style: const TextStyle(
                  color: SolisColors.inkSecondary,
                  fontSize: 12.5,
                  fontWeight: FontWeight.w500,
                ),
              ),
              const SizedBox(height: 10),
              Row(
                children: dayDefs.map((d) {
                  final active = (daysMask & d.$1) != 0;
                  return Expanded(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 2.5),
                      child: SolisBouncyTap(
                        pressedScale: 0.92,
                        onTap: () => setSheet(() {
                          daysMask = active ? (daysMask & ~d.$1) : (daysMask | d.$1);
                        }),
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 160),
                          height: 36,
                          decoration: BoxDecoration(
                            color: active
                                ? SolisColors.vermilion
                                : SolisColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: Center(
                            child: Text(
                              d.$2,
                              style: TextStyle(
                                color: active ? Colors.white : SolisColors.inkSecondary,
                                fontSize: 11.5,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
              const SizedBox(height: 20),
              Row(
                children: [
                  if (existingIndex != null) ...[
                    SolisBouncyTap(
                      pressedScale: 0.95,
                      onTap: () async {
                        final list = List<WatchAlarmItem>.from(controller.watchSettings.alarms);
                        list.removeAt(existingIndex);
                        Navigator.pop(ctx);
                        await controller.saveAndSyncAlarms(list);
                      },
                      child: Container(
                        height: 50,
                        padding: const EdgeInsets.symmetric(horizontal: 18),
                        decoration: BoxDecoration(
                          color: SolisColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: const Icon(
                          CupertinoIcons.trash,
                          color: SolisColors.appleRed,
                          size: 20,
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                  ],
                  Expanded(
                    child: SolisPrimaryButton(
                      label: isTr ? 'Kaydet & Saate Yaz' : 'Save & Sync',
                      icon: CupertinoIcons.checkmark,
                      onPressed: () async {
                        final list = List<WatchAlarmItem>.from(controller.watchSettings.alarms);
                        final item = WatchAlarmItem(
                          id: existing?.id ?? (list.length + 1),
                          enabled: true,
                          hour: hour,
                          minute: minute,
                          daysMask: daysMask,
                          label: labelCtrl.text.trim().isEmpty
                              ? (isTr ? 'Alarm' : 'Alarm')
                              : labelCtrl.text.trim(),
                        );
                        if (existingIndex != null) {
                          list[existingIndex] = item;
                        } else if (list.length < 5) {
                          list.add(item);
                        }
                        Navigator.pop(ctx);
                        await controller.saveAndSyncAlarms(list);
                      },
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
    labelCtrl.dispose();
  }

  // ── DND Sheet (`0xD7`) ────────────────────────────────────────────────────

  Future<void> _showDndSheet(BuildContext context) async {
    final isTr = controller.s.isTr;
    final ws = controller.watchSettings;
    var enabled = ws.dndEnabled;
    var muteMsg = ws.dndMuteMessages;
    var muteVib = ws.dndMuteVibration;
    var fromH = ws.dndFromHour;
    var fromM = ws.dndFromMinute;
    var toH = ws.dndToHour;
    var toM = ws.dndToMinute;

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
                isTr ? 'Rahatsız Etme' : 'Do Not Disturb',
                style: Theme.of(ctx).textTheme.titleLarge,
              ),
              const SizedBox(height: 14),
              _SheetSwitchRow(
                label: isTr ? 'Zamanlı Rahatsız Etme' : 'Scheduled DND',
                value: enabled,
                onChanged: (v) => setSheet(() => enabled = v),
              ),
              const Divider(height: 0.5, thickness: 0.5, color: SolisColors.separator),
              _SheetSwitchRow(
                label: isTr ? 'Bildirimleri Sustur' : 'Mute Messages',
                value: muteMsg,
                onChanged: (v) => setSheet(() => muteMsg = v),
              ),
              const Divider(height: 0.5, thickness: 0.5, color: SolisColors.separator),
              _SheetSwitchRow(
                label: isTr ? 'Titreşimi Kapat' : 'Mute Vibration',
                value: muteVib,
                onChanged: (v) => setSheet(() => muteVib = v),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: _SheetTimeButton(
                      label: isTr ? 'Başlangıç' : 'Start',
                      value: _fmtTime(fromH, fromM),
                      onTap: () async {
                        final p = await showTimePicker(
                          context: ctx,
                          initialTime: TimeOfDay(hour: fromH, minute: fromM),
                        );
                        if (p != null) {
                          setSheet(() {
                            fromH = p.hour;
                            fromM = p.minute;
                          });
                        }
                      },
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _SheetTimeButton(
                      label: isTr ? 'Bitiş' : 'End',
                      value: _fmtTime(toH, toM),
                      onTap: () async {
                        final p = await showTimePicker(
                          context: ctx,
                          initialTime: TimeOfDay(hour: toH, minute: toM),
                        );
                        if (p != null) {
                          setSheet(() {
                            toH = p.hour;
                            toM = p.minute;
                          });
                        }
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 18),
              SolisPrimaryButton(
                label: isTr ? 'Saate Uygula' : 'Apply to Watch',
                icon: CupertinoIcons.checkmark,
                onPressed: () async {
                  Navigator.pop(ctx);
                  await controller.updateDndSettings(
                    enabled: enabled,
                    muteMessages: muteMsg,
                    muteVibration: muteVib,
                    fromHour: fromH,
                    fromMinute: fromM,
                    toHour: toH,
                    toMinute: toM,
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ── Sedentary (`0xD5`) & Drink Water (`0xD4`) Sheet ──────────────────────

  Future<void> _showReminderSheet(BuildContext context, {required bool isWater}) async {
    final isTr = controller.s.isTr;
    final ws = controller.watchSettings;
    var enabled = isWater ? ws.waterEnabled : ws.sedentaryEnabled;
    var interval = isWater ? ws.waterIntervalMin : ws.sedentaryIntervalMin;
    var fromH = isWater ? ws.waterFromHour : ws.sedentaryFromHour;
    var toH = isWater ? ws.waterToHour : ws.sedentaryToHour;
    var noonDnd = isWater ? ws.waterNoonDnd : ws.sedentaryNoonDnd;
    final intervals = isWater ? const [30, 60, 90, 120, 180] : const [30, 45, 60, 90, 120];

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
                isWater
                    ? (isTr ? 'Su İçme Hatırlatıcısı' : 'Drink Water Reminder')
                    : (isTr ? 'Hareketsizlik Uyarısı' : 'Sedentary Reminder'),
                style: Theme.of(ctx).textTheme.titleLarge,
              ),
              const SizedBox(height: 12),
              _SheetSwitchRow(
                label: isTr ? 'Hatırlatıcı Aktif' : 'Enable Reminder',
                value: enabled,
                onChanged: (v) => setSheet(() => enabled = v),
              ),
              const SizedBox(height: 10),
              Text(
                isTr ? 'Aralık' : 'Interval',
                style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
              ),
              const SizedBox(height: 8),
              Row(
                children: intervals.map((iv) {
                  final active = interval == iv;
                  return Expanded(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 2.5),
                      child: SolisBouncyTap(
                        pressedScale: 0.94,
                        onTap: () => setSheet(() => interval = iv),
                        child: AnimatedContainer(
                          duration: const Duration(milliseconds: 160),
                          height: 36,
                          decoration: BoxDecoration(
                            color: active
                                ? SolisColors.vermilion
                                : SolisColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: Center(
                            child: Text(
                              '$iv ${isTr ? "dk" : "m"}',
                              style: TextStyle(
                                color: active ? Colors.white : SolisColors.inkSecondary,
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  );
                }).toList(),
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: _SheetTimeButton(
                      label: isTr ? 'Başlangıç' : 'From',
                      value: _fmtTime(fromH, 0),
                      onTap: () async {
                        final p = await showTimePicker(
                          context: ctx,
                          initialTime: TimeOfDay(hour: fromH, minute: 0),
                        );
                        if (p != null) setSheet(() => fromH = p.hour);
                      },
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _SheetTimeButton(
                      label: isTr ? 'Bitiş' : 'To',
                      value: _fmtTime(toH, 0),
                      onTap: () async {
                        final p = await showTimePicker(
                          context: ctx,
                          initialTime: TimeOfDay(hour: toH, minute: 0),
                        );
                        if (p != null) setSheet(() => toH = p.hour);
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              _SheetSwitchRow(
                label: isTr ? 'Öğle Arası Sessiz (12:00–14:00)' : 'Noon Quiet (12:00–14:00)',
                value: noonDnd,
                onChanged: (v) => setSheet(() => noonDnd = v),
              ),
              const SizedBox(height: 14),
              SolisPrimaryButton(
                label: isTr ? 'Saate Yaz' : 'Sync to Watch',
                icon: CupertinoIcons.checkmark,
                onPressed: () async {
                  Navigator.pop(ctx);
                  if (isWater) {
                    await controller.updateDrinkWaterReminder(
                      enabled: enabled,
                      intervalMin: interval,
                      fromHour: fromH,
                      toHour: toH,
                      noonDnd: noonDnd,
                    );
                  } else {
                    await controller.updateSedentaryReminder(
                      enabled: enabled,
                      intervalMin: interval,
                      fromHour: fromH,
                      toHour: toH,
                      noonDnd: noonDnd,
                    );
                  }
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ── Screen Timeout Picker Sheet (`0xA9`) ──────────────────────────────────

  Future<void> _showScreenTimeoutSheet(BuildContext context) async {
    final isTr = controller.s.isTr;
    final current = controller.watchSettings.screenTimeoutSec;
    await showCupertinoModalPopup<void>(
      context: context,
      builder: (ctx) => CupertinoActionSheet(
        title: Text(isTr ? 'Ekran Açık Kalma Süresi' : 'Screen Timeout'),
        actions: [5, 10, 15, 20, 30].map((sec) {
          final label = isTr ? '$sec saniye' : '$sec seconds';
          return CupertinoActionSheetAction(
            isDefaultAction: current == sec,
            onPressed: () async {
              Navigator.pop(ctx);
              await controller.updateDisplayAndWrist(screenTimeoutSec: sec);
            },
            child: Text(current == sec ? '✓  $label' : label),
          );
        }).toList(),
        cancelButton: CupertinoActionSheetAction(
          onPressed: () => Navigator.pop(ctx),
          child: Text(isTr ? 'Vazgeç' : 'Cancel'),
        ),
      ),
    );
  }

  // ── Watch UI Language Picker Sheet (`0xAF AB`) ────────────────────────────

  Future<void> _showWatchLanguageSheet(BuildContext context) async {
    final isTr = controller.s.isTr;
    final currentId = controller.watchSettings.watchLanguageId;
    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => SolisGlassSheetFrame(
        maxHeightFactor: 0.72,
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
              isTr ? 'Saat Arayüz Dili' : 'Watch UI Language',
              style: Theme.of(ctx).textTheme.titleLarge,
            ),
            const SizedBox(height: 12),
            Flexible(
              child: ListView.separated(
                shrinkWrap: true,
                itemCount: WatchLanguageOption.supported.length,
                separatorBuilder: (_, _) => const Divider(
                  height: 0.5,
                  thickness: 0.5,
                  color: SolisColors.separator,
                ),
                itemBuilder: (ctx, i) {
                  final opt = WatchLanguageOption.supported[i];
                  final selected = opt.id == currentId;
                  return SolisBouncyTap(
                    pressedScale: 0.99,
                    onTap: () async {
                      Navigator.pop(ctx);
                      await controller.updateUnitsAndLanguage(watchLanguageId: opt.id);
                    },
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 13),
                      child: Row(
                        children: [
                          Expanded(
                            child: Text(
                              opt.label,
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontSize: 15.5,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ),
                          Text(
                            opt.code,
                            style: const TextStyle(
                              color: SolisColors.inkMuted,
                              fontSize: 13,
                            ),
                          ),
                          if (selected) ...[
                            const SizedBox(width: 10),
                            const Icon(
                              CupertinoIcons.checkmark_alt,
                              color: SolisColors.vermilion,
                              size: 18,
                            ),
                          ],
                        ],
                      ),
                    ),
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── Clock Format & Units Sheet (`0xA0` / `0xA9`) ──────────────────────────

  Future<void> _showUnitsSheet(BuildContext context) async {
    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => ListenableBuilder(
        listenable: controller,
        builder: (ctx, _) {
          final isTr = controller.s.isTr;
          final ws = controller.watchSettings;
          return SolisGlassSheetFrame(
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
                  isTr ? 'Saat & Birimler' : 'Clock & Units',
                  style: Theme.of(ctx).textTheme.titleLarge,
                ),
                const SizedBox(height: 16),
                Text(
                  isTr ? 'Saat Formatı' : 'Clock Format',
                  style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
                ),
                const SizedBox(height: 8),
                SolisSegmentedControl(
                  selectedIndex: ws.is24Hour ? 0 : 1,
                  labels: [isTr ? '24 Saat' : '24-Hour', isTr ? '12 Saat' : '12-Hour'],
                  onChanged: (idx) =>
                      controller.updateUnitsAndLanguage(is24Hour: idx == 0),
                ),
                const SizedBox(height: 14),
                Text(
                  isTr ? 'Mesafe Birimi' : 'Distance Unit',
                  style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
                ),
                const SizedBox(height: 8),
                SolisSegmentedControl(
                  selectedIndex: ws.isMetric ? 0 : 1,
                  labels: [isTr ? 'Kilometre (km)' : 'Kilometers (km)', isTr ? 'Mil (mi)' : 'Miles (mi)'],
                  onChanged: (idx) =>
                      controller.updateUnitsAndLanguage(isMetric: idx == 0),
                ),
                const SizedBox(height: 14),
                Text(
                  isTr ? 'Sıcaklık Birimi' : 'Temperature Unit',
                  style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
                ),
                const SizedBox(height: 8),
                SolisSegmentedControl(
                  selectedIndex: ws.isCelsius ? 0 : 1,
                  labels: const ['Celsius (°C)', 'Fahrenheit (°F)'],
                  onChanged: (idx) =>
                      controller.updateUnitsAndLanguage(isCelsius: idx == 0),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        final s = controller.s;
        final isTr = s.isTr;
        final sys = controller.systemInfo;
        final ws = controller.watchSettings;
        final isConnected = controller.isConnected;
        final langOpt = WatchLanguageOption.byId(ws.watchLanguageId);

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          body: SafeArea(
            bottom: false,
            child: ListView(
              physics: const BouncingScrollPhysics(
                parent: AlwaysScrollableScrollPhysics(),
              ),
              padding: const EdgeInsets.fromLTRB(18, 12, 18, 132),
              children: [
                // 34pt Apple Editorial Header
                Text(
                  s.settingsTitle,
                  style: Theme.of(context).textTheme.headlineLarge,
                ),
                const SizedBox(height: 18),

                // ── Group 1: Watch Settings (1:1 Apple Editorial Mockup) ──
                SolisEntrance(
                  offsetY: 8,
                  child: IosGroupedList(
                    children: [
                      IosSettingsRow(
                        icon: CupertinoIcons.alarm_fill,
                        iconColor: SolisColors.appleOrange,
                        title: isTr ? 'Alarmlar' : 'Alarms',
                        valueText: '${ws.alarms.length}',
                        onTap: () => _showAlarmsListSheet(context),
                      ),
                      IosSettingsRow(
                        icon: CupertinoIcons.moon_fill,
                        iconColor: SolisColors.appleIndigo,
                        title: isTr ? 'Rahatsız Etme' : 'Do Not Disturb',
                        valueText: ws.dndEnabled
                            ? '${_fmtTime(ws.dndFromHour, ws.dndFromMinute)}–${_fmtTime(ws.dndToHour, ws.dndToMinute)}'
                            : (isTr ? 'Kapalı' : 'Off'),
                        onTap: () => _showDndSheet(context),
                      ),
                      IosSettingsRow(
                        icon: Icons.directions_walk_rounded,
                        iconColor: SolisColors.appleRed,
                        title: isTr ? 'Hareketsizlik' : 'Sedentary',
                        valueText: ws.sedentaryEnabled
                            ? '${ws.sedentaryIntervalMin} ${isTr ? "dk" : "m"}'
                            : (isTr ? 'Kapalı' : 'Off'),
                        onTap: () => _showReminderSheet(context, isWater: false),
                      ),
                      IosSettingsRow(
                        icon: CupertinoIcons.drop_fill,
                        iconColor: SolisColors.appleSky,
                        title: isTr ? 'Su İçme' : 'Drink Water',
                        valueText: ws.waterEnabled
                            ? '${ws.waterIntervalMin} ${isTr ? "dk" : "m"}'
                            : (isTr ? 'Kapalı' : 'Off'),
                        onTap: () => _showReminderSheet(context, isWater: true),
                      ),
                      IosSettingsRow(
                        icon: CupertinoIcons.hand_raised_fill,
                        iconColor: SolisColors.appleGreen,
                        title: isTr ? 'Bilek Kaldır' : 'Raise to Wake',
                        showChevron: false,
                        trailing: CupertinoSwitch(
                          value: ws.raiseToWake,
                          activeTrackColor: SolisColors.vermilion,
                          onChanged: (v) =>
                              controller.updateDisplayAndWrist(raiseToWake: v),
                        ),
                      ),
                      IosSettingsRow(
                        icon: CupertinoIcons.hourglass,
                        iconColor: SolisColors.appleIndigo,
                        title: isTr ? 'Ekran Süresi' : 'Screen Timeout',
                        valueText: '${ws.screenTimeoutSec} ${isTr ? "sn" : "s"}',
                        onTap: () => _showScreenTimeoutSheet(context),
                      ),
                      IosSettingsRow(
                        icon: Icons.watch_rounded,
                        iconColor: SolisColors.appleBlue,
                        title: isTr ? 'Takılan Bilek' : 'Wearing Wrist',
                        valueText: ws.isLeftHand
                            ? (isTr ? 'Sol' : 'Left')
                            : (isTr ? 'Sağ' : 'Right'),
                        onTap: () => controller.updateDisplayAndWrist(
                          isLeftHand: !ws.isLeftHand,
                        ),
                      ),
                      IosSettingsRow(
                        icon: CupertinoIcons.globe,
                        iconColor: const Color(0xFF636366),
                        title: isTr ? 'Saat Dili' : 'Watch Language',
                        valueText: langOpt.label,
                        onTap: () => _showWatchLanguageSheet(context),
                      ),
                      IosSettingsRow(
                        icon: CupertinoIcons.slider_horizontal_3,
                        iconColor: const Color(0xFF636366),
                        title: isTr ? 'Saat & Birimler' : 'Clock & Units',
                        valueText:
                            '${ws.is24Hour ? "24s" : "12s"} · ${ws.isMetric ? "km" : "mi"} · ${ws.isCelsius ? "°C" : "°F"}',
                        onTap: () => _showUnitsSheet(context),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),

                // ── Double-Bezel Tactile `Saati Bul` Action Card ──
                SolisEntrance(
                  delay: const Duration(milliseconds: 50),
                  offsetY: 8,
                  child: Opacity(
                    opacity: isConnected ? 1.0 : 0.45,
                    child: SolisGlassCard(
                      accentGlow: isConnected,
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                      borderRadius: 20,
                      onTap: isConnected
                          ? () async {
                              await controller.ringWatch(vibrate: true);
                            }
                          : null,
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Icon(
                            CupertinoIcons.bell_fill,
                            size: 17,
                            color: SolisColors.vermilion,
                          ),
                          const SizedBox(width: 8),
                          Text(
                            isTr ? 'Saati Bul · Titreşim Gönder' : 'Find Watch · Send Vibration',
                            style: const TextStyle(
                              color: SolisColors.inkPrimary,
                              fontSize: 15,
                              fontWeight: FontWeight.w700,
                              letterSpacing: -0.2,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 22),

                // ── Group 2: Connection & Diagnostics ─────────────────────
                _SectionHeader(title: isTr ? 'Bağlantı & Cihaz' : 'Connection & Device'),
                IosGroupedList(
                  children: [
                    IosSettingsRow(
                      icon: CupertinoIcons.bluetooth,
                      iconColor: SolisColors.appleBlue,
                      title: controller.connectedName ?? 'QCY Watch GTS',
                      subtitle: isConnected
                          ? (controller.connectedMac ?? '')
                          : (controller.lastKnownMac ?? s.scanWatches),
                      valueText: isConnected ? s.disconnectWatch : s.connectWatch,
                      onTap: () async {
                        if (isConnected) {
                          await controller.disconnectWatch();
                        } else {
                          await showScanConnectSheet(context, controller);
                        }
                      },
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.clock_fill,
                      iconColor: SolisColors.appleOrange,
                      title: s.syncTimeAction,
                      enabled: isConnected && !controller.isSyncingTime,
                      trailing: controller.isSyncingTime
                          ? const SolisLoadingIndicator(
                              radius: 8,
                              color: SolisColors.vermilion,
                            )
                          : null,
                      onTap: controller.syncWatchClockAndProbe,
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.battery_75_percent,
                      iconColor: SolisColors.appleGreen,
                      title: s.batteryAnalysisTitle,
                      valueText: controller.liveBatteryA2 != null
                          ? '%${controller.liveBatteryA2}'
                          : null,
                      onTap: () => context.push('/battery'),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.antenna_radiowaves_left_right,
                      iconColor: SolisColors.appleRed,
                      title: isTr ? 'Bağlantı Kopma Uyarısı' : 'Anti-Lost Alert',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: ws.antiLostEnabled,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) =>
                            controller.updateDisplayAndWrist(antiLost: v),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.wrench_fill,
                      iconColor: const Color(0xFF636366),
                      title: s.watchProbeTitle,
                      valueText: controller.probe?.firmwareVersion,
                      onTap: () => context.push('/probe'),
                    ),
                  ],
                ),
                const SizedBox(height: 22),

                // ── Group 3: App & System ─────────────────────────────────
                _SectionHeader(title: isTr ? 'Uygulama' : 'Application'),
                IosGroupedList(
                  children: [
                    IosSettingsRow(
                      icon: CupertinoIcons.bolt_fill,
                      iconColor: SolisColors.appleGreen,
                      title: s.batteryOptTitle,
                      valueText: (sys?.ignoringBatteryOptimizations ?? false)
                          ? (isTr ? 'Açık' : 'Allowed')
                          : (isTr ? 'Ayarla' : 'Fix'),
                      onTap: controller.requestBatteryExemption,
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.textformat,
                      iconColor: SolisColors.appleBlue,
                      title: s.languageSetting,
                      valueText: controller.locale == SolisLocale.tr
                          ? 'Türkçe'
                          : 'English',
                      onTap: () {
                        final next = controller.locale == SolisLocale.tr
                            ? SolisLocale.en
                            : SolisLocale.tr;
                        controller.setLocale(next);
                      },
                    ),
                  ],
                ),
                const SizedBox(height: 20),

                // Quiet Footer
                Center(
                  child: Column(
                    children: [
                      DfuFirewallBadge(label: s.dfuShieldActive, compact: true),
                      const SizedBox(height: 10),
                      Text(
                        'SOLIS v2.1.0+15 · ${sys?.manufacturer ?? "Android"} ${sys?.model ?? ""} (API ${sys?.sdkInt ?? 33})',
                        style: SolisTheme.mono(
                          color: SolisColors.inkMuted,
                          size: 11,
                          weight: FontWeight.w400,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}

class _SectionHeader extends StatelessWidget {
  const _SectionHeader({required this.title});

  final String title;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 0, 14, 8),
      child: Text(
        title,
        style: const TextStyle(
          color: SolisColors.inkSecondary,
          fontSize: 12,
          fontWeight: FontWeight.w500,
          letterSpacing: 0.4,
        ),
      ),
    );
  }
}

class _SheetSwitchRow extends StatelessWidget {
  const _SheetSwitchRow({
    required this.label,
    required this.value,
    required this.onChanged,
  });

  final String label;
  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label,
              style: const TextStyle(
                color: SolisColors.inkPrimary,
                fontSize: 15,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
          CupertinoSwitch(
            value: value,
            activeTrackColor: SolisColors.appleGreen,
            onChanged: onChanged,
          ),
        ],
      ),
    );
  }
}

class _SheetTimeButton extends StatelessWidget {
  const _SheetTimeButton({
    required this.label,
    required this.value,
    required this.onTap,
  });

  final String label;
  final String value;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.96,
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: SolisColors.surfaceElevated,
          borderRadius: BorderRadius.circular(14),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              label,
              style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12),
            ),
            const SizedBox(height: 3),
            Text(
              value,
              style: const TextStyle(
                color: SolisColors.inkPrimary,
                fontSize: 18,
                fontWeight: FontWeight.w600,
                fontFeatures: [FontFeature.tabularFigures()],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
