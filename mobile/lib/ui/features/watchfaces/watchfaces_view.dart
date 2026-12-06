import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/watchface_item.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import '../../core/watchface_preview_image.dart';
import 'qcy_store_tab.dart';
import 'turbo_upload_sheet.dart';
import 'watchface_schedule_sheet.dart';

/// Watchfaces Gallery (`Kadranlar`) — Machined Obsidian Showcase:
/// - Segment 0: `Özel` (18 bundled RLE watchfaces including 5 live `2 Hz` animated dials + `.bin` imports)
/// - Segment 1: `Mağaza` (live anonymous `touristMode` official QCY 110+ store)
/// - Segment 2: `Stüdyo` (on-device ML Kit Photo -> `Type 49` Depth Watchface Studio)
class WatchfacesView extends StatefulWidget {
  const WatchfacesView({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<WatchfacesView> createState() => _WatchfacesViewState();
}

class _WatchfacesViewState extends State<WatchfacesView> {
  int _selectedSegment = 0;
  int _customFilter = 0; // 0: All, 1: Animated 2Hz, 2: Static / Depth
  bool _isEditing = false;

  Future<void> _confirmDeleteWatchface(BuildContext context, WatchfaceItem wf) async {
    final isTr = widget.controller.s.isTr;
    final isBundled = wf.source == WatchfaceSource.customBundled;
    final ok = await showCupertinoDialog<bool>(
      context: context,
      builder: (ctx) => CupertinoAlertDialog(
        title: Text(isTr ? 'Kadranı Sil' : 'Delete Watchface'),
        content: Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text(
            isTr
                ? (isBundled
                    ? '"${wf.name}" listenden kaldırılacak. İstediğinde alttan geri yükleyebilirsin.'
                    : '"${wf.name}" kalıcı olarak silinecek. Emin misin?')
                : (isBundled
                    ? '"${wf.name}" will be hidden from your list. You can restore it anytime below.'
                    : 'Permanently delete "${wf.name}" from this device?'),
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
      await widget.controller.deleteCustomOrStudioWatchface(wf);
    }
  }

  List<WatchfaceItem> _filterCustomItems(List<WatchfaceItem> all) {
    if (_customFilter == 1) {
      return all.where((e) => e.isAnimated).toList();
    }
    if (_customFilter == 2) {
      return all.where((e) => !e.isAnimated).toList();
    }
    return all;
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final s = widget.controller.s;
        final isTr = s.isTr;
        final activeId = widget.controller.probe?.dialConfig?.activeDialId ??
            widget.controller.probe?.slot0?.dialId;
        final allCustom = widget.controller.allCustomWatchfaces;
        final animatedCount = allCustom.where((e) => e.isAnimated).length;
        final customItems = _filterCustomItems(allCustom);
        final studioItems = widget.controller.studioWatchfaces;
        final canEditSegment =
            (_selectedSegment == 0 && customItems.isNotEmpty) ||
            (_selectedSegment == 2 && studioItems.isNotEmpty);

        return Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          body: SafeArea(
            bottom: false,
            child: CustomScrollView(
              physics: const BouncingScrollPhysics(
                parent: AlwaysScrollableScrollPhysics(),
              ),
              slivers: [
                CupertinoSliverRefreshControl(
                  onRefresh: widget.controller.reloadWatchfaceCatalog,
                ),
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(18, 12, 18, 12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.center,
                          children: [
                            Expanded(
                              child: Text(
                                s.navWatchfaces,
                                style: Theme.of(context).textTheme.headlineLarge,
                              ),
                            ),
                            if (canEditSegment) ...[
                              SolisBouncyTap(
                                pressedScale: 0.95,
                                onTap: () => setState(() => _isEditing = !_isEditing),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 12,
                                    vertical: 7,
                                  ),
                                  decoration: BoxDecoration(
                                    color: _isEditing
                                        ? SolisColors.vermilionSoft
                                        : SolisColors.surfaceShell,
                                    borderRadius: BorderRadius.circular(999),
                                    border: Border.all(
                                      color: _isEditing
                                          ? SolisColors.vermilion.withValues(alpha: 0.45)
                                          : SolisColors.borderStrong,
                                      width: 0.85,
                                    ),
                                  ),
                                  child: Text(
                                    _isEditing
                                        ? (isTr ? 'Bitti' : 'Done')
                                        : (isTr ? 'Düzenle' : 'Edit'),
                                    style: TextStyle(
                                      color: _isEditing
                                          ? SolisColors.vermilion
                                          : SolisColors.inkSecondary,
                                      fontSize: 12.5,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                            ],
                            SolisBouncyTap(
                              pressedScale: 0.95,
                              onTap: () async {
                                final imported = await widget.controller.importLocalBinFile();
                                if (imported != null && context.mounted) {
                                  setState(() {
                                    _selectedSegment = 0;
                                    _customFilter = 0;
                                    _isEditing = false;
                                  });
                                  await showTurboUploadSheet(
                                    context,
                                    widget.controller,
                                    imported,
                                  );
                                }
                              },
                              child: Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 12,
                                  vertical: 7,
                                ),
                                decoration: BoxDecoration(
                                  color: SolisColors.surfaceShell,
                                  borderRadius: BorderRadius.circular(999),
                                  border: Border.all(
                                    color: SolisColors.borderStrong,
                                    width: 0.85,
                                  ),
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    const Icon(
                                      CupertinoIcons.folder,
                                      size: 14,
                                      color: SolisColors.vermilion,
                                    ),
                                    const SizedBox(width: 6),
                                    Text(
                                      s.importBin,
                                      style: const TextStyle(
                                        color: SolisColors.inkPrimary,
                                        fontSize: 12.5,
                                        fontWeight: FontWeight.w600,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 14),

                        // Double-Bezel Segmented Control
                        SolisSegmentedControl(
                          selectedIndex: _selectedSegment,
                          labels: [
                            isTr
                                ? 'Özel (${allCustom.length})'
                                : 'Custom (${allCustom.length})',
                            isTr ? 'Mağaza' : 'Store',
                            isTr ? 'Stüdyo' : 'Studio',
                          ],
                          onChanged: (idx) => setState(() {
                            _selectedSegment = idx;
                            _isEditing = false;
                          }),
                        ),

                        // Remote Active Watchface Slot Switcher (0x26 06) + Auto Scheduler
                        const SizedBox(height: 10),
                        SingleChildScrollView(
                          scrollDirection: Axis.horizontal,
                          physics: const BouncingScrollPhysics(),
                          child: Row(
                            children: [
                              SolisBouncyTap(
                                pressedScale: 0.94,
                                onTap: () => showWatchfaceScheduleSheet(context, widget.controller),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                                  margin: const EdgeInsets.only(right: 8),
                                  decoration: BoxDecoration(
                                    color: widget.controller.watchfaceSchedule.enabled
                                        ? SolisColors.selectionSurface
                                        : SolisColors.surfaceShell,
                                    borderRadius: BorderRadius.circular(9),
                                    border: Border.all(
                                      color: widget.controller.watchfaceSchedule.enabled
                                          ? SolisColors.vermilion
                                          : SolisColors.borderStrong,
                                      width: 0.9,
                                    ),
                                  ),
                                  child: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Icon(
                                        CupertinoIcons.clock_fill,
                                        size: 12,
                                        color: widget.controller.watchfaceSchedule.enabled
                                            ? SolisColors.vermilionBright
                                            : SolisColors.inkSecondary,
                                      ),
                                      const SizedBox(width: 5),
                                      Text(
                                        widget.controller.watchfaceSchedule.enabled
                                            ? (isTr
                                                ? 'Zamanla (${widget.controller.watchfaceSchedule.rules.where((r) => r.enabled).length})'
                                                : 'Auto (${widget.controller.watchfaceSchedule.rules.where((r) => r.enabled).length})')
                                            : (isTr ? 'Otomatik Zamanla' : 'Auto Schedule'),
                                        style: SolisTheme.mono(
                                          size: 11,
                                          weight: FontWeight.w700,
                                          color: widget.controller.watchfaceSchedule.enabled
                                              ? SolisColors.vermilionBright
                                              : SolisColors.inkPrimary,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                              if (widget.controller.isConnected) ...[
                                Text(
                                  isTr ? 'SLOT:' : 'SLOT:',
                                  style: SolisTheme.mono(size: 10, color: SolisColors.inkMuted, letterSpacing: 0.7),
                                ),
                                const SizedBox(width: 6),
                                for (var slot = 1; slot <= 6; slot++)
                                  Padding(
                                    padding: const EdgeInsets.only(right: 6),
                                    child: SolisBouncyTap(
                                      pressedScale: 0.94,
                                      onTap: () => widget.controller.switchActiveWatchFaceSlot(slot),
                                      child: Container(
                                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                                        decoration: BoxDecoration(
                                          color: slot == 6 ? SolisColors.selectionSurface : SolisColors.surfaceShell,
                                          borderRadius: BorderRadius.circular(9),
                                          border: Border.all(
                                            color: slot == 6 ? SolisColors.vermilion : SolisColors.borderStrong,
                                            width: 0.85,
                                          ),
                                        ),
                                        child: Text(
                                          slot == 6
                                              ? (isTr ? 'Özel (#6)' : 'Custom (#6)')
                                              : '#$slot',
                                          style: SolisTheme.mono(
                                            size: 11,
                                            weight: FontWeight.w700,
                                            color: slot == 6 ? SolisColors.vermilionBright : SolisColors.inkPrimary,
                                          ),
                                        ),
                                      ),
                                    ),
                                  ),
                              ],
                            ],
                          ),
                        ),

                        // Tactical Category Filter Pills for Custom RLE Collection
                        if (_selectedSegment == 0 && animatedCount > 0) ...[
                          const SizedBox(height: 12),
                          SingleChildScrollView(
                            scrollDirection: Axis.horizontal,
                            physics: const BouncingScrollPhysics(),
                            child: Row(
                              children: [
                                _FilterChipPill(
                                  label: isTr
                                      ? 'Tümü · ${allCustom.length}'
                                      : 'All · ${allCustom.length}',
                                  selected: _customFilter == 0,
                                  onTap: () => setState(() => _customFilter = 0),
                                ),
                                const SizedBox(width: 8),
                                _FilterChipPill(
                                  label: isTr
                                      ? 'Animasyonlu 2 Hz · $animatedCount'
                                      : 'Animated 2 Hz · $animatedCount',
                                  selected: _customFilter == 1,
                                  accentDot: true,
                                  onTap: () => setState(() => _customFilter = 1),
                                ),
                                const SizedBox(width: 8),
                                _FilterChipPill(
                                  label: isTr
                                      ? 'Klasik & Derinlik · ${allCustom.length - animatedCount}'
                                      : 'Editorial & Depth · ${allCustom.length - animatedCount}',
                                  selected: _customFilter == 2,
                                  onTap: () => setState(() => _customFilter = 2),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),

                if (_selectedSegment == 0)
                  SliverMainAxisGroup(
                    slivers: [
                      SliverPadding(
                        padding: EdgeInsets.fromLTRB(
                          18,
                          4,
                          18,
                          widget.controller.hiddenBundledCount > 0 ? 18 : 122,
                        ),
                        sliver: SliverGrid(
                          gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                            crossAxisCount: 2,
                            crossAxisSpacing: 14,
                            mainAxisSpacing: 16,
                            childAspectRatio: 0.69,
                          ),
                          delegate: SliverChildBuilderDelegate(
                            (context, index) {
                              final wf = customItems[index];
                              final isActive = activeId != null && wf.snNo == activeId;
                              return SolisEntrance(
                                delay: Duration(milliseconds: (index % 6) * 35),
                                offsetY: 10,
                                child: _SolisGalleryDialTile(
                                  item: wf,
                                  isActive: isActive,
                                  isEditing: _isEditing,
                                  activeLabel: s.activeBadge,
                                  onTap: () => showTurboUploadSheet(
                                    context,
                                    widget.controller,
                                    wf,
                                  ),
                                  onDelete: () => _confirmDeleteWatchface(context, wf),
                                ),
                              );
                            },
                            childCount: customItems.length,
                          ),
                        ),
                      ),
                      if (widget.controller.hiddenBundledCount > 0)
                        SliverToBoxAdapter(
                          child: Padding(
                            padding: const EdgeInsets.fromLTRB(18, 0, 18, 122),
                            child: Center(
                              child: SolisBouncyTap(
                                pressedScale: 0.96,
                                onTap: widget.controller.restoreHiddenBundledWatchfaces,
                                child: Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 16,
                                    vertical: 10,
                                  ),
                                  decoration: BoxDecoration(
                                    color: SolisColors.surfaceShell,
                                    borderRadius: BorderRadius.circular(999),
                                    border: Border.all(
                                      color: SolisColors.borderStrong,
                                      width: 0.85,
                                    ),
                                  ),
                                  child: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      const Icon(
                                        CupertinoIcons.arrow_counterclockwise,
                                        size: 14,
                                        color: SolisColors.vermilion,
                                      ),
                                      const SizedBox(width: 7),
                                      Text(
                                        isTr
                                            ? 'Gizlenen ${widget.controller.hiddenBundledCount} hazır kadranı geri yükle'
                                            : 'Restore ${widget.controller.hiddenBundledCount} hidden dials',
                                        style: const TextStyle(
                                          color: SolisColors.inkPrimary,
                                          fontSize: 12.5,
                                          fontWeight: FontWeight.w600,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ),
                    ],
                  )
                else if (_selectedSegment == 1)
                  QcyStoreSliverSection(controller: widget.controller)
                else
                  _buildStudioSliver(context, studioItems, activeId, s.activeBadge, isTr),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildStudioSliver(
    BuildContext context,
    List<WatchfaceItem> studioItems,
    int? activeId,
    String activeLabel,
    bool isTr,
  ) {
    return SliverMainAxisGroup(
      slivers: [
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(18, 4, 18, 16),
            child: IosGroupedList(
              children: [
                IosSettingsRow(
                  icon: CupertinoIcons.layers_alt_fill,
                  iconColor: SolisColors.vermilion,
                  title: isTr ? 'Yeni Derinlik Kadranı Oluştur' : 'Create New Depth Watchface',
                  subtitle: isTr
                      ? 'Fotoğraf · Yapay Zekâ Derinlik · Analog & Dijital Düzenleyici'
                      : 'Photo · ML Kit Depth · Analog & Digital Editor',
                  onTap: () => context.push('/studio'),
                ),
              ],
            ),
          ),
        ),
        if (studioItems.isEmpty)
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(18, 6, 18, 122),
              child: SolisGlassCard(
                padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 30),
                child: Column(
                  children: [
                    Container(
                      width: 52,
                      height: 52,
                      decoration: BoxDecoration(
                        color: SolisColors.surfaceElevated,
                        borderRadius: BorderRadius.circular(15),
                        border: Border.all(
                          color: SolisColors.borderStrong,
                          width: 0.9,
                        ),
                      ),
                      child: const Icon(
                        CupertinoIcons.sparkles,
                        color: SolisColors.vermilion,
                        size: 24,
                      ),
                    ),
                    const SizedBox(height: 14),
                    Text(
                      isTr ? 'Derinlik Stüdyosu Hazır' : 'Depth Studio Ready',
                      style: const TextStyle(
                        color: SolisColors.inkPrimary,
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                        letterSpacing: -0.3,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      isTr
                          ? 'Galerinden bir fotoğraf seçerek ML Kit özne ayrıştırmalı Type 49 derinlik kadranını saniyeler içinde derleyebilirsin.'
                          : 'Pick any photo to compile an on-device ML Kit Type 49 foreground-depth watchface in seconds.',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const SizedBox(height: 18),
                    SolisPrimaryButton(
                      label: isTr ? 'Stüdyoyu Aç' : 'Launch Studio',
                      icon: CupertinoIcons.arrow_up_right,
                      onPressed: () => context.push('/studio'),
                    ),
                  ],
                ),
              ),
            ),
          )
        else
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(18, 4, 18, 122),
            sliver: SliverGrid(
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 14,
                mainAxisSpacing: 16,
                childAspectRatio: 0.69,
              ),
              delegate: SliverChildBuilderDelegate(
                (context, index) {
                  final wf = studioItems[index];
                  final isActive = activeId != null && wf.snNo == activeId;
                  return _SolisGalleryDialTile(
                    item: wf,
                    isActive: isActive,
                    isEditing: _isEditing,
                    activeLabel: activeLabel,
                    onTap: () => showTurboUploadSheet(
                      context,
                      widget.controller,
                      wf,
                    ),
                    onDelete: () => _confirmDeleteWatchface(context, wf),
                  );
                },
                childCount: studioItems.length,
              ),
            ),
          ),
      ],
    );
  }
}

class _FilterChipPill extends StatelessWidget {
  const _FilterChipPill({
    required this.label,
    required this.selected,
    required this.onTap,
    this.accentDot = false,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;
  final bool accentDot;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.96,
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: selected ? SolisColors.selectionSurface : SolisColors.surfaceShell,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(
            color: selected
                ? SolisColors.vermilion
                : SolisColors.borderStrong,
            width: selected ? 1.25 : 1.0,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (accentDot) ...[
              Container(
                width: 6,
                height: 6,
                decoration: BoxDecoration(
                  color: selected ? SolisColors.vermilionBright : SolisColors.inkMuted,
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 6),
            ],
            Text(
              label,
              style: TextStyle(
                color: selected ? Colors.white : SolisColors.inkSecondary,
                fontSize: 12,
                fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                letterSpacing: -0.15,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Double-Bezel Obsidian Watchface Showcase Tile with `2 HZ` animated hardware tag
/// and `JetBrainsMono` size telemetry.
class _SolisGalleryDialTile extends StatelessWidget {
  const _SolisGalleryDialTile({
    required this.item,
    required this.isActive,
    required this.isEditing,
    required this.activeLabel,
    required this.onTap,
    required this.onDelete,
  });

  final WatchfaceItem item;
  final bool isActive;
  final bool isEditing;
  final String activeLabel;
  final VoidCallback onTap;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.97,
      onTap: isEditing ? onDelete : onTap,
      child: Container(
        padding: const EdgeInsets.all(2.5),
        decoration: BoxDecoration(
          color: SolisColors.surfaceShell,
          borderRadius: BorderRadius.circular(22),
          border: Border.all(
            color: isActive
                ? SolisColors.vermilion.withValues(alpha: 0.55)
                : SolisColors.border,
            width: 1.0,
          ),
        ),
        child: Container(
          padding: const EdgeInsets.fromLTRB(10, 12, 10, 10),
          decoration: BoxDecoration(
            color: SolisColors.surface,
            borderRadius: BorderRadius.circular(19.5),
            border: Border.all(color: const Color(0x0EFFFFFF), width: 0.75),
          ),
          child: Column(
            children: [
              Expanded(
                child: Stack(
                  clipBehavior: Clip.none,
                  alignment: Alignment.center,
                  children: [
                    // Sculpted titanium watch case filling card cleanly with exact 240:280 ratio
                    LayoutBuilder(
                      builder: (context, constraints) {
                        const outerPad = 3.5;
                        const innerPad = 1.5;
                        const inset = (outerPad + innerPad) * 2;
                        final availW = constraints.maxWidth - inset;
                        final availH = constraints.maxHeight - inset;
                        final innerW = (availW / (240.0 / 280.0) <= availH)
                            ? availW
                            : availH * (240.0 / 280.0);
                        final innerH = innerW * (280.0 / 240.0);
                        final screenRadius = innerW * (34.0 / 240.0);
                        return Container(
                          width: innerW + inset,
                          height: innerH + inset,
                          padding: const EdgeInsets.all(outerPad),
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(screenRadius + outerPad + innerPad),
                            gradient: LinearGradient(
                              begin: Alignment.topLeft,
                              end: Alignment.bottomRight,
                              colors: isActive
                                  ? const [Color(0xFF8C909E), Color(0xFF3E414C)]
                                  : const [Color(0xFF424552), Color(0xFF1F2128)],
                            ),
                          ),
                          child: Container(
                            padding: const EdgeInsets.all(innerPad),
                            decoration: BoxDecoration(
                              color: const Color(0xFF060608),
                              borderRadius: BorderRadius.circular(screenRadius + innerPad),
                            ),
                            child: SizedBox(
                              width: innerW,
                              height: innerH,
                              child: WatchfacePreviewImage(
                                item: item,
                                borderRadius: screenRadius,
                                fit: BoxFit.fill,
                              ),
                            ),
                          ),
                        );
                      },
                    ),

                    // Top-right Active or 2Hz Animated Badge
                    if (!isEditing && (isActive || item.isAnimated))
                      Positioned(
                        top: 6,
                        right: 6,
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 6.5,
                            vertical: 2.5,
                          ),
                          decoration: BoxDecoration(
                            color: isActive
                                ? SolisColors.vermilion
                                : const Color(0xD9111216),
                            borderRadius: BorderRadius.circular(6),
                            border: isActive
                                ? null
                                : Border.all(
                                    color: SolisColors.vermilion.withValues(alpha: 0.5),
                                    width: 0.75,
                                  ),
                          ),
                          child: Text(
                            isActive ? activeLabel : '2 HZ',
                            style: SolisTheme.mono(
                              size: 9,
                              weight: FontWeight.w700,
                              color: isActive ? Colors.white : SolisColors.vermilion,
                              letterSpacing: 0.2,
                            ),
                          ),
                        ),
                      ),

                    // Edit-mode delete badge
                    Positioned(
                      top: -4,
                      left: -2,
                      child: AnimatedScale(
                        scale: isEditing ? 1.0 : 0.0,
                        duration: const Duration(milliseconds: 200),
                        curve: Curves.easeOutBack,
                        child: GestureDetector(
                          onTap: onDelete,
                          child: Container(
                            width: 26,
                            height: 26,
                            decoration: const BoxDecoration(
                              color: SolisColors.signalCrimson,
                              shape: BoxShape.circle,
                            ),
                            child: const Icon(
                              CupertinoIcons.minus,
                              color: Colors.white,
                              size: 15,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 10),
              Text(
                item.name,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  color: SolisColors.inkPrimary,
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  letterSpacing: -0.2,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                item.isAnimated
                    ? 'RLE · ${item.sizeKiB.toStringAsFixed(0)} KB · 2 HZ'
                    : (item.source == WatchfaceSource.localImport
                        ? '.BIN · ${item.sizeKiB.toStringAsFixed(0)} KB'
                        : 'RLE · ${item.sizeKiB.toStringAsFixed(0)} KB'),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: SolisTheme.mono(
                  size: 10.5,
                  weight: FontWeight.w600,
                  color: SolisColors.inkMuted,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
