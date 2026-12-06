import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../data/services/native_smart_service.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';

/// Notifications & Calls Hub (`Bildirim`) — Apple iOS 18 grouped notification settings,
/// colored app icon badges, `CupertinoSwitch` controls, Turkish cleaner, Contacts/SOS/SMS.
class NotificationsHubView extends StatefulWidget {
  const NotificationsHubView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<NotificationsHubView> createState() => _NotificationsHubViewState();
}

class _NotificationsHubViewState extends State<NotificationsHubView>
    with WidgetsBindingObserver {
  final TextEditingController _mutedCtrl = TextEditingController();
  final TextEditingController _vipCtrl = TextEditingController();
  bool _syncedMutedInitial = false;
  bool _syncedVipInitial = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    widget.controller.refreshSmartState();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _mutedCtrl.dispose();
    _vipCtrl.dispose();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      widget.controller.refreshSmartState();
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final c = widget.controller;
        final isTr = c.s.isTr;
        final prefs = c.smartPrefs;
        if (!_syncedMutedInitial && prefs.mutedKeywords.isNotEmpty) {
          _mutedCtrl.text = prefs.mutedKeywords;
          _syncedMutedInitial = true;
        }
        if (!_syncedVipInitial && prefs.vipSenders.isNotEmpty) {
          _vipCtrl.text = prefs.vipSenders;
          _syncedVipInitial = true;
        }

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
                // Header + Daily Flow Shortcut
                Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    Expanded(
                      child: Text(
                        isTr ? 'Bildirim' : 'Alerts',
                        style: Theme.of(context).textTheme.headlineLarge,
                      ),
                    ),
                    SolisBouncyTap(
                      pressedScale: 0.95,
                      onTap: () => context.push('/flow'),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 8),
                        decoration: BoxDecoration(
                          color: SolisColors.surface,
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(
                              CupertinoIcons.sun_max_fill,
                              size: 14.5,
                              color: SolisColors.appleOrange,
                            ),
                            const SizedBox(width: 6),
                            Text(
                              isTr ? 'Günlük Akış' : 'Daily Flow',
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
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
                const SizedBox(height: 18),

                // Android Notification Listener + Master Toggle + Call/Quick-SMS Bridge
                IosGroupedList(
                  children: [
                    IosSettingsRow(
                      icon: c.notificationListenerEnabled
                          ? CupertinoIcons.bell_fill
                          : CupertinoIcons.bell_slash_fill,
                      iconColor: c.notificationListenerEnabled
                          ? SolisColors.appleGreen
                          : SolisColors.appleRed,
                      title: c.notificationListenerEnabled
                          ? (isTr ? 'Bildirim Köprüsü Aktif' : 'Notification Bridge Active')
                          : (isTr ? 'Bildirim İzni Gerekli' : 'Notification Access Needed'),
                      subtitle: c.notificationListenerEnabled
                          ? (isTr
                              ? '${c.relayedNotificationCount} bildirim iletildi'
                              : '${c.relayedNotificationCount} alerts relayed')
                          : (isTr
                              ? 'Ayarlardan SOLIS köprüsünü etkinleştir'
                              : 'Enable SOLIS Bridge in Android settings'),
                      onTap: c.openNotificationListenerSettings,
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.power,
                      iconColor: SolisColors.vermilion,
                      title: isTr ? 'Tüm Bildirim İletimi' : 'Master Alert Relay',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.masterEnabled,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(masterEnabled: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.phone_fill_arrow_down_left,
                      iconColor: SolisColors.appleGreen,
                      title: isTr ? 'Gelen Arama Bildirimi & Reddet' : 'Incoming Call & Reject',
                      subtitle: isTr
                          ? 'Arayan adı/numarası (45 FA/C5) ve saatten kapatma'
                          : 'Caller ID (45 FA/C5) & reject from watch',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.callAlertsEnabled,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) async {
                          if (v) await c.requestCallAndSmsPermissions();
                          await c.updateSmartPrefs(prefs.copyWith(callAlertsEnabled: v));
                        },
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.chat_bubble_fill,
                      iconColor: SolisColors.appleBlue,
                      title: isTr ? 'Saatten Hızlı SMS Gönder (0x52)' : 'Watch Quick SMS Reply (0x52)',
                      subtitle: isTr
                          ? 'Aramayı reddederken saatten seçilen SMS’i atar'
                          : 'Sends selected quick reply SMS from watch',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.quickSmsReplyEnabled,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) async {
                          if (v) await c.requestCallAndSmsPermissions();
                          await c.updateSmartPrefs(prefs.copyWith(quickSmsReplyEnabled: v));
                        },
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 20),

                // Per-App Toggles (`IosGroupedList` + colored `IosIconBadge` + `CupertinoSwitch`)
                Padding(
                  padding: const EdgeInsets.fromLTRB(14, 0, 14, 8),
                  child: Text(
                    isTr ? 'Uygulamalar' : 'Applications',
                    style: const TextStyle(
                      color: SolisColors.inkSecondary,
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -0.1,
                    ),
                  ),
                ),
                IosGroupedList(
                  children: [
                    IosSettingsRow(
                      icon: CupertinoIcons.chat_bubble_2_fill,
                      iconColor: SolisColors.appleGreen,
                      title: 'WhatsApp',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.whatsapp,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(whatsapp: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.camera_fill,
                      iconColor: const Color(0xFFE1306C),
                      title: 'Instagram',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.instagram,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(instagram: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.paperplane_fill,
                      iconColor: SolisColors.appleSky,
                      title: 'Telegram',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.telegram,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(telegram: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.chat_bubble_text_fill,
                      iconColor: SolisColors.appleGreen,
                      title: 'SMS',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.sms,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(sms: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.mail_solid,
                      iconColor: SolisColors.appleRed,
                      title: 'Gmail',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.gmail,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(gmail: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.at,
                      iconColor: const Color(0xFF636366),
                      title: 'X / Twitter',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.twitter,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(twitter: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.square_grid_2x2_fill,
                      iconColor: SolisColors.appleIndigo,
                      title: isTr ? 'Diğer Uygulamalar' : 'Other Apps',
                      showChevron: false,
                      trailing: CupertinoSwitch(
                        value: prefs.otherApps,
                        activeTrackColor: SolisColors.vermilion,
                        onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(otherApps: v)),
                      ),
                    ),
                    IosSettingsRow(
                      icon: CupertinoIcons.app_badge_fill,
                      iconColor: SolisColors.appleOrange,
                      title: isTr ? 'Özel Uygulama Seçici' : 'Custom App Picker',
                      valueText: '${prefs.customPackages.length}',
                      onTap: () => _openInstalledAppsPicker(context, c),
                    ),
                  ],
                ),
                const SizedBox(height: 20),

                // Anti-Spam & Smart Priority Notification Rules Engine
                Padding(
                  padding: const EdgeInsets.fromLTRB(14, 0, 14, 8),
                  child: Row(
                    children: [
                      Text(
                        isTr ? 'Anti-Spam Akıllı Kurallar' : 'Anti-Spam Smart Rules',
                        style: const TextStyle(
                          color: SolisColors.inkSecondary,
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          letterSpacing: -0.1,
                        ),
                      ),
                      const Spacer(),
                      if (prefs.suppressedCount > 0)
                        Text(
                          isTr
                              ? '${prefs.suppressedCount} spam engellendi'
                              : '${prefs.suppressedCount} filtered',
                          style: SolisTheme.mono(size: 10.5, color: SolisColors.signalEmerald),
                        ),
                    ],
                  ),
                ),
                SolisGlassCard(
                  padding: const EdgeInsets.all(16),
                  borderRadius: 18,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        isTr
                            ? 'Sohbet Başı Bekleme Süresi (Cooldown)'
                            : 'Per-Sender Cooldown',
                        style: const TextStyle(
                          color: SolisColors.inkPrimary,
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      const SizedBox(height: 3),
                      Text(
                        isTr
                            ? 'Aynı sohbetten peş peşe mesaj gelirse saati tekrar titretmez'
                            : 'Prevents repeated watch buzzes from the same chat burst',
                        style: const TextStyle(color: SolisColors.inkMuted, fontSize: 11.5),
                      ),
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 6,
                        runSpacing: 6,
                        children: [0, 10, 20, 30, 60, 120].map((sec) {
                          final sel = prefs.cooldownSec == sec;
                          final label = sec == 0
                              ? (isTr ? 'Kapalı' : 'Off')
                              : (sec >= 60 ? '${sec ~/ 60} ${isTr ? "dk" : "m"}' : '$sec ${isTr ? "sn" : "s"}');
                          return SolisBouncyTap(
                            pressedScale: 0.94,
                            onTap: () => c.updateSmartPrefs(prefs.copyWith(cooldownSec: sec)),
                            child: Container(
                              padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 6),
                              decoration: BoxDecoration(
                                color: sel ? SolisColors.selectionSurface : SolisColors.surfaceElevated,
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(
                                  color: sel ? SolisColors.vermilion : SolisColors.border,
                                ),
                              ),
                              child: Text(
                                label,
                                style: SolisTheme.mono(
                                  size: 11.5,
                                  weight: FontWeight.w700,
                                  color: sel ? SolisColors.vermilionBright : SolisColors.inkSecondary,
                                ),
                              ),
                            ),
                          );
                        }).toList(),
                      ),
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 12),
                        child: Divider(height: 0.5, thickness: 0.5, color: SolisColors.separator),
                      ),
                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  isTr ? 'Grup Sohbetlerini Sustur' : 'Mute Group Chats',
                                  style: const TextStyle(
                                    color: SolisColors.inkPrimary,
                                    fontSize: 14.5,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  isTr
                                      ? 'WhatsApp/Telegram grup gürültüsünü engeller (VIP hariç)'
                                      : 'Silences group chat noise (VIP contacts bypass)',
                                  style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11.5),
                                ),
                              ],
                            ),
                          ),
                          CupertinoSwitch(
                            value: prefs.muteGroupChats,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(muteGroupChats: v)),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  isTr ? 'Yalnızca VIP Kişiler (Odak Modu)' : 'VIP Only Mode (Focus)',
                                  style: const TextStyle(
                                    color: SolisColors.inkPrimary,
                                    fontSize: 14.5,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  isTr
                                      ? 'Sadece aşağıdaki öncelikli kişilerin mesajları saate gider'
                                      : 'Only senders listed below reach your watch',
                                  style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 11.5),
                                ),
                              ],
                            ),
                          ),
                          CupertinoSwitch(
                            value: prefs.vipOnlyMode,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(vipOnlyMode: v)),
                          ),
                        ],
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _vipCtrl,
                        onSubmitted: (val) => c.updateSmartPrefs(prefs.copyWith(vipSenders: val.trim())),
                        onEditingComplete: () => c.updateSmartPrefs(prefs.copyWith(vipSenders: _vipCtrl.text.trim())),
                        style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 13.5),
                        decoration: InputDecoration(
                          hintText: isTr
                              ? 'VIP kişiler (ör. Annem, Ahmet — cooldown & sessizi aşar)'
                              : 'VIP senders (comma separated — bypasses rules)',
                          hintStyle: const TextStyle(color: SolisColors.inkMuted, fontSize: 12.5),
                          filled: true,
                          fillColor: SolisColors.surfaceElevated,
                          contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                          suffixIcon: IconButton(
                            icon: const Icon(CupertinoIcons.checkmark_circle_fill, size: 18, color: SolisColors.signalEmerald),
                            onPressed: () => c.updateSmartPrefs(prefs.copyWith(vipSenders: _vipCtrl.text.trim())),
                          ),
                          border: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(12),
                            borderSide: BorderSide.none,
                          ),
                        ),
                      ),
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 12),
                        child: Divider(height: 0.5, thickness: 0.5, color: SolisColors.separator),
                      ),
                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  isTr ? 'Bildirim Sessiz Saatleri' : 'Notification Quiet Hours',
                                  style: const TextStyle(
                                    color: SolisColors.inkPrimary,
                                    fontSize: 14.5,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  '${prefs.quietFromHour.toString().padLeft(2, '0')}:00 → ${prefs.quietToHour.toString().padLeft(2, '0')}:00 (${isTr ? "VIP hariç" : "VIP bypasses"})',
                                  style: SolisTheme.mono(size: 11.5, color: SolisColors.inkSecondary),
                                ),
                              ],
                            ),
                          ),
                          CupertinoSwitch(
                            value: prefs.quietHoursEnabled,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(quietHoursEnabled: v)),
                          ),
                        ],
                      ),
                      if (prefs.quietHoursEnabled) ...[
                        const SizedBox(height: 8),
                        Row(
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    '${isTr ? "Başlangıç" : "From"}: ${prefs.quietFromHour.toString().padLeft(2, '0')}:00',
                                    style: SolisTheme.mono(size: 11, color: SolisColors.inkMuted),
                                  ),
                                  Slider(
                                    value: prefs.quietFromHour.toDouble(),
                                    min: 0,
                                    max: 23,
                                    divisions: 23,
                                    activeColor: SolisColors.vermilion,
                                    onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(quietFromHour: v.round())),
                                  ),
                                ],
                              ),
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    '${isTr ? "Bitiş" : "To"}: ${prefs.quietToHour.toString().padLeft(2, '0')}:00',
                                    style: SolisTheme.mono(size: 11, color: SolisColors.inkMuted),
                                  ),
                                  Slider(
                                    value: prefs.quietToHour.toDouble(),
                                    min: 0,
                                    max: 23,
                                    divisions: 23,
                                    activeColor: SolisColors.vermilion,
                                    onChanged: (v) => c.updateSmartPrefs(prefs.copyWith(quietToHour: v.round())),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ],
                    ],
                  ),
                ),
                const SizedBox(height: 20),

                // Turkish & Emoji Cleaner + Muted Keywords + Test Alert
                Padding(
                  padding: const EdgeInsets.fromLTRB(14, 0, 14, 8),
                  child: Text(
                    isTr ? 'Metin & Filtreleme' : 'Text & Filtering',
                    style: const TextStyle(
                      color: SolisColors.inkSecondary,
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -0.1,
                    ),
                  ),
                ),
                SolisGlassCard(
                  padding: const EdgeInsets.all(16),
                  borderRadius: 18,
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
                                  isTr
                                      ? 'Türkçe & Emoji Temizleyici'
                                      : 'Turkish & Emoji Cleaner',
                                  style: const TextStyle(
                                    color: SolisColors.inkPrimary,
                                    fontSize: 15,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  isTr
                                      ? 'Bozuk emojileri okunur metne dönüştürür'
                                      : 'Converts unsupported emojis to readable tags',
                                  style: const TextStyle(
                                    color: SolisColors.inkSecondary,
                                    fontSize: 12,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          CupertinoSwitch(
                            value: prefs.trEmojiCleaner,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: (v) =>
                                c.updateSmartPrefs(prefs.copyWith(trEmojiCleaner: v)),
                          ),
                        ],
                      ),
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 12),
                        child: Divider(
                          height: 0.5,
                          thickness: 0.5,
                          color: SolisColors.separator,
                        ),
                      ),
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              isTr
                                  ? 'Türkçe Harf Uyum Modu (ğ→g, ş→s)'
                                  : 'ASCII Fold Turkish Diacritics',
                              style: const TextStyle(
                                color: SolisColors.inkPrimary,
                                fontSize: 14.5,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ),
                          CupertinoSwitch(
                            value: prefs.asciiFoldTurkish,
                            activeTrackColor: SolisColors.vermilion,
                            onChanged: (v) =>
                                c.updateSmartPrefs(prefs.copyWith(asciiFoldTurkish: v)),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        controller: _mutedCtrl,
                        onSubmitted: (val) =>
                            c.updateSmartPrefs(prefs.copyWith(mutedKeywords: val.trim())),
                        style: const TextStyle(
                          color: SolisColors.inkPrimary,
                          fontSize: 13.5,
                        ),
                        decoration: InputDecoration(
                          hintText: isTr
                              ? 'Sessize alınacak kelimeler (reklam, otp)…'
                              : 'Muted keywords (comma separated)…',
                          hintStyle: const TextStyle(
                            color: SolisColors.inkMuted,
                            fontSize: 13,
                          ),
                          filled: true,
                          fillColor: SolisColors.surfaceElevated,
                          contentPadding: const EdgeInsets.symmetric(
                            horizontal: 14,
                            vertical: 11,
                          ),
                          border: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(12),
                            borderSide: BorderSide.none,
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                      SolisBouncyTap(
                        pressedScale: 0.98,
                        onTap: c.isConnected
                            ? () async {
                                await c.updateSmartPrefs(
                                  prefs.copyWith(mutedKeywords: _mutedCtrl.text.trim()),
                                );
                                final sent = await c.sendTestWatchNotification();
                                if (sent != null && context.mounted) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    SnackBar(
                                      content: Text(
                                        isTr ? 'Saate gönderildi: $sent' : 'Sent to watch: $sent',
                                      ),
                                    ),
                                  );
                                }
                              }
                            : null,
                        child: Opacity(
                          opacity: c.isConnected ? 1.0 : 0.45,
                          child: Container(
                            width: double.infinity,
                            height: 44,
                            decoration: BoxDecoration(
                              color: SolisColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Row(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                const Icon(
                                  CupertinoIcons.paperplane_fill,
                                  size: 15,
                                  color: SolisColors.vermilion,
                                ),
                                const SizedBox(width: 8),
                                Text(
                                  isTr
                                      ? 'Saate Test Bildirimi Gönder'
                                      : 'Send Test Alert to Watch',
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
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),

                // Bottom 3 Utility Pills (`Rehber` | `Acil SOS` | `Hızlı SMS`)
                Row(
                  children: [
                    Expanded(
                      child: _ActionPill(
                        label: isTr ? 'Rehber' : 'Contacts',
                        badge: '99',
                        onTap: () => _openContactsSyncSheet(context, c, isSos: false),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: _ActionPill(
                        label: isTr ? 'Acil SOS' : 'SOS',
                        badge: '${c.sosContacts.length}',
                        onTap: () => _openContactsSyncSheet(context, c, isSos: true),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: _ActionPill(
                        label: isTr ? 'Hızlı SMS' : 'Quick SMS',
                        badge: '${c.quickSmsTemplates.length}',
                        onTap: () => _openQuickSmsSheet(context, c),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Future<void> _openInstalledAppsPicker(
    BuildContext context,
    SolisWatchController controller,
  ) async {
    final isTr = controller.s.isTr;
    final apps = await controller.loadInstalledApps();
    if (!context.mounted) return;
    final selected = Set<String>.from(controller.smartPrefs.customPackages);
    var query = '';

    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheet) {
          final filtered = apps.where((a) {
            if (query.isEmpty) return true;
            final q = query.toLowerCase();
            return a.label.toLowerCase().contains(q) || a.packageName.toLowerCase().contains(q);
          }).toList();
          return DraggableScrollableSheet(
            expand: false,
            initialChildSize: 0.78,
            maxChildSize: 0.92,
            builder: (ctx, scrollCtrl) => SolisGlassSheetFrame(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 18),
              child: Column(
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
                    isTr ? 'Yüklü Uygulamalar (${selected.length})' : 'Installed Apps (${selected.length})',
                    style: Theme.of(ctx).textTheme.titleLarge,
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    onChanged: (v) => setSheet(() => query = v.trim()),
                    style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14),
                    decoration: InputDecoration(
                      hintText: isTr ? 'Uygulama ara…' : 'Search apps…',
                      filled: true,
                      fillColor: SolisColors.surfaceElevated,
                      prefixIcon: const Icon(CupertinoIcons.search, size: 17),
                      border: OutlineInputBorder(
                        borderRadius: BorderRadius.circular(12),
                        borderSide: BorderSide.none,
                      ),
                    ),
                  ),
                  const SizedBox(height: 10),
                  Expanded(
                    child: ListView.separated(
                      controller: scrollCtrl,
                      itemCount: filtered.length,
                      separatorBuilder: (_, _) => const Divider(height: 0.5, color: SolisColors.separator),
                      itemBuilder: (ctx, i) {
                        final app = filtered[i];
                        final checked = selected.contains(app.packageName);
                        return CheckboxListTile(
                          value: checked,
                          activeColor: SolisColors.vermilion,
                          contentPadding: EdgeInsets.zero,
                          title: Text(app.label, style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14)),
                          subtitle: Text(app.packageName, style: const TextStyle(color: SolisColors.inkMuted, fontSize: 11)),
                          onChanged: (v) {
                            setSheet(() {
                              if (v == true) {
                                selected.add(app.packageName);
                              } else {
                                selected.remove(app.packageName);
                              }
                            });
                          },
                        );
                      },
                    ),
                  ),
                  const SizedBox(height: 10),
                  SolisPrimaryButton(
                    label: isTr ? 'Kaydet (${selected.length})' : 'Save (${selected.length})',
                    icon: CupertinoIcons.checkmark,
                    onPressed: () async {
                      Navigator.pop(ctx);
                      await controller.updateSmartPrefs(
                        controller.smartPrefs.copyWith(customPackages: selected.toList()..sort()),
                      );
                    },
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Future<void> _openContactsSyncSheet(
    BuildContext context,
    SolisWatchController controller, {
    required bool isSos,
  }) async {
    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => _ContactsPickerSheet(controller: controller, isSos: isSos),
    );
  }

  Future<void> _openQuickSmsSheet(
    BuildContext context,
    SolisWatchController controller,
  ) async {
    await showModalBottomSheet<void>(
      context: context,
      useRootNavigator: true,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => _QuickSmsSheet(controller: controller),
    );
  }
}

class _ActionPill extends StatelessWidget {
  const _ActionPill({
    required this.label,
    required this.badge,
    required this.onTap,
  });

  final String label;
  final String badge;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SolisGlassCard(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 13),
      borderRadius: 14,
      onTap: onTap,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(
                color: SolisColors.inkPrimary,
                fontSize: 12.5,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          const SizedBox(width: 5),
          Text(
            badge,
            style: const TextStyle(
              color: SolisColors.vermilion,
              fontSize: 12.5,
              fontWeight: FontWeight.w700,
              fontFeatures: [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }
}

class _ContactsPickerSheet extends StatefulWidget {
  const _ContactsPickerSheet({required this.controller, required this.isSos});

  final SolisWatchController controller;
  final bool isSos;

  @override
  State<_ContactsPickerSheet> createState() => _ContactsPickerSheetState();
}

class _ContactsPickerSheetState extends State<_ContactsPickerSheet> {
  List<PhoneContactEntry> _all = const [];
  final Map<String, PhoneContactEntry> _selected = {};
  String _filter = '';
  bool _loading = true;
  bool _syncing = false;
  String? _error;

  int get _maxCount => widget.isSos ? 5 : 99;

  @override
  void initState() {
    super.initState();
    if (widget.isSos) {
      for (final c in widget.controller.sosContacts) {
        _selected[c.phone] = c;
      }
    }
    _load();
  }

  Future<void> _load() async {
    try {
      final list = await widget.controller.loadPhoneContacts();
      if (mounted) {
        setState(() {
          _all = list;
          _loading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _loading = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final isTr = widget.controller.s.isTr;
    final visible = _filter.isEmpty
        ? _all
        : _all
            .where((c) =>
                c.name.toLowerCase().contains(_filter) || c.phone.contains(_filter))
            .toList();

    return SolisGlassSheetFrame(
      maxHeightFactor: 0.84,
      child: Column(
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
              Expanded(
                child: Text(
                  widget.isSos
                      ? (isTr
                          ? 'Acil SOS (${_selected.length}/$_maxCount)'
                          : 'Emergency SOS (${_selected.length}/$_maxCount)')
                      : (isTr
                          ? 'Saat Rehberi (${_selected.length}/$_maxCount)'
                          : 'Watch Contacts (${_selected.length}/$_maxCount)'),
                  style: Theme.of(context).textTheme.titleLarge,
                ),
              ),
              SolisBouncyTap(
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
                    size: 15,
                    color: SolisColors.inkSecondary,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Container(
            height: 40,
            decoration: BoxDecoration(
              color: SolisColors.surfaceElevated,
              borderRadius: BorderRadius.circular(12),
            ),
            child: TextField(
              onChanged: (v) => setState(() => _filter = v.trim().toLowerCase()),
              style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14),
              decoration: InputDecoration(
                hintText: isTr ? 'Kişi veya numara ara…' : 'Search name or phone…',
                hintStyle: const TextStyle(color: SolisColors.inkMuted),
                prefixIcon: const Icon(
                  CupertinoIcons.search,
                  size: 17,
                  color: SolisColors.inkSecondary,
                ),
                border: InputBorder.none,
                contentPadding: const EdgeInsets.symmetric(vertical: 10),
              ),
            ),
          ),
          const SizedBox(height: 12),
          if (_loading)
            const Expanded(
              child: Center(child: SolisLoadingIndicator(radius: 13)),
            )
          else if (_error != null)
            Expanded(
              child: Center(
                child: Text(
                  _error!,
                  style: const TextStyle(color: SolisColors.appleRed),
                ),
              ),
            )
          else
            Expanded(
              child: ListView.separated(
                itemCount: visible.length,
                separatorBuilder: (_, _) => const Divider(
                  height: 0.5,
                  thickness: 0.5,
                  color: SolisColors.separator,
                ),
                itemBuilder: (ctx, i) {
                  final entry = visible[i];
                  final checked = _selected.containsKey(entry.phone);
                  return CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    value: checked,
                    activeColor: SolisColors.vermilion,
                    title: Text(
                      entry.name,
                      style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14.5),
                    ),
                    subtitle: Text(
                      entry.phone,
                      style: const TextStyle(color: SolisColors.inkSecondary, fontSize: 12.5),
                    ),
                    onChanged: (v) {
                      setState(() {
                        if (v == true) {
                          if (_selected.length < _maxCount) {
                            _selected[entry.phone] = entry;
                          }
                        } else {
                          _selected.remove(entry.phone);
                        }
                      });
                    },
                  );
                },
              ),
            ),
          const SizedBox(height: 12),
          SolisPrimaryButton(
            label: widget.isSos
                ? (isTr ? 'SOS Kişilerini Saate Kaydet' : 'Sync SOS to Watch')
                : (isTr
                    ? 'Seçili Kişileri Saate Aktar (${_selected.length})'
                    : 'Sync Selected Contacts (${_selected.length})'),
            isLoading: _syncing,
            onPressed: _syncing
                ? null
                : () async {
                    setState(() => _syncing = true);
                    final list = _selected.values.toList();
                    final ok = widget.isSos
                        ? await widget.controller.saveAndSyncSosContacts(list)
                        : await widget.controller.syncContactsToWatch(list);
                    if (mounted) {
                      setState(() => _syncing = false);
                    }
                    if (ok && context.mounted) {
                      Navigator.of(context).pop();
                    }
                  },
          ),
        ],
      ),
    );
  }
}

class _QuickSmsSheet extends StatefulWidget {
  const _QuickSmsSheet({required this.controller});

  final SolisWatchController controller;

  @override
  State<_QuickSmsSheet> createState() => _QuickSmsSheetState();
}

class _QuickSmsSheetState extends State<_QuickSmsSheet> {
  late final List<TextEditingController> _controllers;
  bool _syncing = false;

  @override
  void initState() {
    super.initState();
    final existing = widget.controller.quickSmsTemplates;
    _controllers = List.generate(
      5,
      (i) => TextEditingController(text: i < existing.length ? existing[i] : ''),
    );
  }

  @override
  void dispose() {
    for (final c in _controllers) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isTr = widget.controller.s.isTr;
    return SolisGlassSheetFrame(
      padding: EdgeInsets.fromLTRB(
        20,
        12,
        20,
        20 + MediaQuery.of(context).viewInsets.bottom,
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
                decoration: BoxDecoration(
                  color: SolisColors.surfaceHighest,
                  borderRadius: BorderRadius.circular(999),
                ),
              ),
            ),
            const SizedBox(height: 14),
            Text(
              isTr ? 'Hızlı SMS Yanıtları' : 'Quick SMS Replies',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 4),
            Text(
              isTr
                  ? 'Saatten aramayı reddederken gönderilecek en fazla 5 kısa yanıt.'
                  : 'Up to 5 quick reply templates shown on watch when rejecting calls.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 14),
            for (var i = 0; i < _controllers.length; i++) ...[
              TextField(
                controller: _controllers[i],
                maxLength: 70,
                style: const TextStyle(color: SolisColors.inkPrimary, fontSize: 14),
                decoration: InputDecoration(
                  labelText: '${isTr ? "Şablon" : "Reply"} ${i + 1}',
                  counterText: '',
                  filled: true,
                  fillColor: SolisColors.surfaceElevated,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(12),
                    borderSide: BorderSide.none,
                  ),
                ),
              ),
              const SizedBox(height: 10),
            ],
            const SizedBox(height: 6),
            SolisPrimaryButton(
              label: isTr ? 'Saate Aktar' : 'Sync to Watch',
              isLoading: _syncing,
              onPressed: _syncing
                  ? null
                  : () async {
                      setState(() => _syncing = true);
                      final list = _controllers.map((e) => e.text).toList();
                      final ok = await widget.controller.saveAndSyncQuickSms(list);
                      if (mounted) {
                        setState(() => _syncing = false);
                      }
                      if (ok && context.mounted) {
                        Navigator.of(context).pop();
                      }
                    },
            ),
          ],
        ),
      ),
    );
  }
}
