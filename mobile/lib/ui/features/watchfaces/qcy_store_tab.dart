import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../../../data/repositories/watch_repository.dart';
import '../../../domain/models/qcy_store_models.dart';
import '../../core/solis_motion.dart';
import '../../core/solis_theme.dart';
import '../../core/solis_widgets.dart';
import 'turbo_upload_sheet.dart';

/// Official anonymous `touristMode` QCY Watch GTS (`modelId=35572`, 110+ dials)
/// browser styled as an Apple Watch Face Gallery with shimmer loading & auto RLE compression.
class QcyStoreSliverSection extends StatefulWidget {
  const QcyStoreSliverSection({super.key, required this.controller});

  final SolisWatchController controller;

  @override
  State<QcyStoreSliverSection> createState() => _QcyStoreSliverSectionState();
}

class _QcyStoreSliverSectionState extends State<QcyStoreSliverSection> {
  final TextEditingController _searchController = TextEditingController();
  int _selectedStyleType = 0; // 0 = All
  String _query = '';

  @override
  void initState() {
    super.initState();
    if (widget.controller.qcyStoreCatalog == null && !widget.controller.isLoadingStore) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        widget.controller.loadQcyStore();
      });
    }
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  String _localizedStyleName(QcyStoreStyle style, bool isTr) {
    if (!isTr) return style.styleName;
    switch (style.styleType) {
      case 0:
        return 'Tümü';
      case -999:
        return 'Yeni';
      case 1:
        return 'Modern';
      case 3:
        return 'Klasik';
      case 4:
        return 'Sanat';
      case 5:
        return 'Spor';
      default:
        return style.styleName;
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final s = c.s;
    final isTr = s.isTr;
    final catalog = c.qcyStoreCatalog;
    final styles = catalog?.styles ?? const [];

    final allDials = catalog?.dials ?? const <QcyStoreDial>[];
    final filtered = allDials.where((d) {
      if (_selectedStyleType != 0 &&
          _selectedStyleType != -999 &&
          d.styleType != _selectedStyleType) {
        return false;
      }
      if (_query.isNotEmpty) {
        final q = _query.toLowerCase();
        return d.name.toLowerCase().contains(q) || d.styleName.toLowerCase().contains(q);
      }
      return true;
    }).toList();

    return SliverMainAxisGroup(
      slivers: [
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 2, 20, 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Apple-style borderless search bar + calm refresh button
                Row(
                  children: [
                    Expanded(
                      child: Container(
                        height: 40,
                        decoration: BoxDecoration(
                          color: SolisColors.surface,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: TextField(
                          controller: _searchController,
                          onChanged: (v) => setState(() => _query = v.trim()),
                          style: const TextStyle(
                            color: SolisColors.inkPrimary,
                            fontSize: 14,
                          ),
                          decoration: InputDecoration(
                            hintText: isTr
                                ? '110+ resmi QCY kadranında ara'
                                : 'Search 110+ official dials',
                            hintStyle: const TextStyle(
                              color: SolisColors.inkMuted,
                              fontSize: 14,
                            ),
                            prefixIcon: const Icon(
                              CupertinoIcons.search,
                              size: 17,
                              color: SolisColors.inkSecondary,
                            ),
                            suffixIcon: _query.isNotEmpty
                                ? GestureDetector(
                                    onTap: () {
                                      _searchController.clear();
                                      setState(() => _query = '');
                                    },
                                    child: const Icon(
                                      CupertinoIcons.clear_circled_solid,
                                      size: 16,
                                      color: SolisColors.inkMuted,
                                    ),
                                  )
                                : null,
                            border: InputBorder.none,
                            contentPadding: const EdgeInsets.symmetric(vertical: 10),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    SolisBouncyTap(
                      pressedScale: 0.94,
                      onTap: c.isLoadingStore
                          ? null
                          : () => c.loadQcyStore(forceRefresh: true),
                      child: Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: SolisColors.surface,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Center(
                          child: c.isLoadingStore
                              ? const SolisLoadingIndicator(
                                  radius: 8,
                                  color: SolisColors.inkPrimary,
                                )
                              : const Icon(
                                  CupertinoIcons.refresh,
                                  size: 18,
                                  color: SolisColors.inkPrimary,
                                ),
                        ),
                      ),
                    ),
                  ],
                ),

                // Borderless category pills
                if (styles.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  SizedBox(
                    height: 32,
                    child: ListView.separated(
                      scrollDirection: Axis.horizontal,
                      itemCount: styles.length,
                      separatorBuilder: (_, _) => const SizedBox(width: 8),
                      itemBuilder: (ctx, i) {
                        final st = styles[i];
                        final active = _selectedStyleType == st.styleType;
                        return SolisBouncyTap(
                          pressedScale: 0.95,
                          onTap: () => setState(() => _selectedStyleType = st.styleType),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 180),
                            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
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
                              _localizedStyleName(st, isTr),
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
                      },
                    ),
                  ),
                ],

                if (c.storeError != null) ...[
                  const SizedBox(height: 12),
                  SolisGlassCard(
                    padding: const EdgeInsets.all(13),
                    borderRadius: 14,
                    child: Row(
                      children: [
                        const Icon(
                          CupertinoIcons.wifi_slash,
                          color: SolisColors.appleRed,
                          size: 17,
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            c.storeError!,
                            style: const TextStyle(
                              fontSize: 12.5,
                              color: SolisColors.inkPrimary,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],

                if (catalog != null) ...[
                  const SizedBox(height: 10),
                  Text(
                    isTr
                        ? '${filtered.length} resmi kadran · Otomatik RLE sıkıştırma'
                        : '${filtered.length} official dials · Auto RLE compression',
                    style: const TextStyle(
                      color: SolisColors.inkMuted,
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),

        // Apple-grade skeleton shimmer grid while catalog initially loads
        if (c.isLoadingStore && catalog == null)
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 6, 20, 118),
            sliver: SliverGrid(
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 18,
                mainAxisSpacing: 22,
                childAspectRatio: 0.72,
              ),
              delegate: SliverChildBuilderDelegate(
                (context, index) => Column(
                  children: [
                    const Expanded(child: SolisShimmerBox(borderRadius: 26)),
                    const SizedBox(height: 10),
                    SizedBox(
                      height: 12,
                      width: 96,
                      child: const SolisShimmerBox(borderRadius: 6),
                    ),
                  ],
                ),
                childCount: 6,
              ),
            ),
          )
        else if (filtered.isEmpty)
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 52),
              child: Center(
                child: Column(
                  children: [
                    Text(
                      isTr
                          ? 'Kadran bulunamadı veya henüz yüklenmedi.'
                          : 'No watchfaces found or not loaded yet.',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const SizedBox(height: 14),
                    SolisBouncyTap(
                      onTap: () => c.loadQcyStore(forceRefresh: true),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
                        decoration: BoxDecoration(
                          color: SolisColors.surface,
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text(
                          isTr ? 'Mağazayı Yenile' : 'Reload Store',
                          style: const TextStyle(
                            color: SolisColors.appleBlue,
                            fontSize: 13.5,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          )
        else
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 6, 20, 118),
            sliver: SliverGrid(
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 18,
                mainAxisSpacing: 22,
                childAspectRatio: 0.72,
              ),
              delegate: SliverChildBuilderDelegate(
                (context, index) {
                  final dial = filtered[index];
                  final isPreparing = c.preparingStoreDialId == dial.id;
                  return _AppleStoreDialTile(
                    dial: dial,
                    isPreparing: isPreparing,
                    isTr: isTr,
                    onTap: () async {
                      final prepared = await c.prepareQcyStoreDial(dial);
                      if (prepared != null && context.mounted) {
                        await showTurboUploadSheet(context, c, prepared);
                      }
                    },
                  );
                },
                childCount: filtered.length,
              ),
            ),
          ),
      ],
    );
  }
}

class _AppleStoreDialTile extends StatelessWidget {
  const _AppleStoreDialTile({
    required this.dial,
    required this.isPreparing,
    required this.isTr,
    required this.onTap,
  });

  final QcyStoreDial dial;
  final bool isPreparing;
  final bool isTr;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SolisBouncyTap(
      pressedScale: 0.96,
      onTap: isPreparing ? null : onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          Expanded(
            child: Stack(
              alignment: Alignment.center,
              children: [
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
                        gradient: const LinearGradient(
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                          colors: [Color(0xFF3E3E44), Color(0xFF1F1F23)],
                        ),
                      ),
                      child: Container(
                        padding: const EdgeInsets.all(innerPad),
                        decoration: BoxDecoration(
                          color: Colors.black,
                          borderRadius: BorderRadius.circular(screenRadius + innerPad),
                        ),
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(screenRadius),
                          child: SizedBox(
                            width: innerW,
                            height: innerH,
                            child: dial.previewUrl.isNotEmpty
                                ? Image.network(
                                    dial.previewUrl,
                                    fit: BoxFit.fill,
                                    loadingBuilder: (ctx, child, progress) {
                                      if (progress == null) return child;
                                      return SolisShimmerBox(borderRadius: screenRadius);
                                    },
                                    errorBuilder: (_, _, _) => Container(
                                      color: const Color(0xFF0A0A0C),
                                      child: const Icon(
                                        CupertinoIcons.clock,
                                        color: SolisColors.inkMuted,
                                      ),
                                    ),
                                  )
                                : Container(color: const Color(0xFF0A0A0C)),
                          ),
                        ),
                      ),
                    );
                  },
                ),
                if (isPreparing)
                  Positioned.fill(
                    child: Container(
                      decoration: BoxDecoration(
                        color: const Color(0xCC000000),
                        borderRadius: BorderRadius.circular(28),
                      ),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const SolisLoadingIndicator(radius: 12, color: Colors.white),
                          const SizedBox(height: 10),
                          Text(
                            isTr ? 'Hazırlanıyor…' : 'Preparing…',
                            style: const TextStyle(
                              color: SolisColors.inkPrimary,
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 10),
          Text(
            dial.name,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: const TextStyle(
              color: SolisColors.inkPrimary,
              fontSize: 13.5,
              fontWeight: FontWeight.w500,
              letterSpacing: -0.2,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            dial.fileSizeLabel.isNotEmpty ? dial.fileSizeLabel : 'RLE',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              color: SolisColors.inkMuted,
              fontSize: 11,
              fontFeatures: [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }
}
