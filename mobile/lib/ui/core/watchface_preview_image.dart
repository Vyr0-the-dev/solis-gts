import 'dart:async';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../../domain/models/watchface_item.dart';
import 'solis_motion.dart';
import 'solis_theme.dart';

/// Displays a bundled asset PNG, saved Studio PNG file, QCY Store network preview,
/// or decoded RGBA8888 pixels extracted directly from an imported `.bin`.
class WatchfacePreviewImage extends StatefulWidget {
  const WatchfacePreviewImage({
    super.key,
    required this.item,
    this.borderRadius = 18,
    this.fit = BoxFit.fill,
  });

  final WatchfaceItem? item;
  final double borderRadius;
  final BoxFit fit;

  @override
  State<WatchfacePreviewImage> createState() => _WatchfacePreviewImageState();
}

class _WatchfacePreviewImageState extends State<WatchfacePreviewImage> {
  ui.Image? _decodedImage;

  @override
  void initState() {
    super.initState();
    _decodeRgbaIfNeeded();
  }

  @override
  void didUpdateWidget(covariant WatchfacePreviewImage oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.item?.id != widget.item?.id ||
        oldWidget.item?.previewRgba != widget.item?.previewRgba) {
      _decodedImage?.dispose();
      _decodedImage = null;
      _decodeRgbaIfNeeded();
    }
  }

  @override
  void dispose() {
    _decodedImage?.dispose();
    super.dispose();
  }

  void _decodeRgbaIfNeeded() {
    final rgba = widget.item?.previewRgba;
    if (rgba == null) return;
    final w = widget.item!.previewWidth;
    final h = widget.item!.previewHeight;
    final completer = Completer<ui.Image>();
    ui.decodeImageFromPixels(
      rgba,
      w,
      h,
      ui.PixelFormat.rgba8888,
      completer.complete,
    );
    completer.future.then((img) {
      if (!mounted) {
        img.dispose();
        return;
      }
      setState(() => _decodedImage = img);
    });
  }

  @override
  Widget build(BuildContext context) {
    final item = widget.item;
    Widget content;

    if (item == null) {
      content = _placeholder();
    } else if (item.previewFilePath != null && File(item.previewFilePath!).existsSync()) {
      content = Image.file(
        File(item.previewFilePath!),
        fit: widget.fit,
        filterQuality: FilterQuality.medium,
      );
    } else if (item.previewAsset != null) {
      content = Image.asset(
        item.previewAsset!,
        fit: widget.fit,
        filterQuality: FilterQuality.medium,
      );
    } else if (_decodedImage != null) {
      content = RawImage(
        image: _decodedImage,
        fit: widget.fit,
        filterQuality: FilterQuality.medium,
      );
    } else if (item.previewUrl != null && item.previewUrl!.isNotEmpty) {
      content = Image.network(
        item.previewUrl!,
        fit: widget.fit,
        filterQuality: FilterQuality.medium,
        errorBuilder: (_, _, _) => _placeholder(),
        loadingBuilder: (ctx, child, progress) {
          if (progress == null) return child;
          return SolisShimmerBox(borderRadius: widget.borderRadius);
        },
      );
    } else {
      content = _placeholder();
    }

    return ClipRRect(
      borderRadius: BorderRadius.circular(widget.borderRadius),
      child: AspectRatio(
        aspectRatio: 240 / 280,
        child: SizedBox.expand(child: content),
      ),
    );
  }

  Widget _placeholder() {
    return Container(
      color: const Color(0xFF0A0A0C),
      child: const Center(
        child: Icon(Icons.watch_outlined, color: SolisColors.inkMuted, size: 28),
      ),
    );
  }
}

/// Sculpted titanium QCY Watch GTS hardware bezel with optional realistic matte-black
/// fluoroelastomer straps (matches the Apple Watch Editorial hero presentation).
class WatchSilhouetteFrame extends StatelessWidget {
  const WatchSilhouetteFrame({
    super.key,
    required this.item,
    this.width = 104,
    this.customScreen,
    this.showGlassSheen = false,
    this.glowColor,
    this.showStraps = false,
  });

  final WatchfaceItem? item;
  final double width;
  final Widget? customScreen;
  final bool showGlassSheen;
  final Color? glowColor;
  final bool showStraps;

  @override
  Widget build(BuildContext context) {
    // Sleek precision bezel: outer titanium rim 3.5 + inner black glass rim 1.5 => 5.0 per side (10.0 total)
    const double outerPad = 3.5;
    const double innerPad = 1.5;
    const double bezelInset = (outerPad + innerPad) * 2;
    final innerW = width - bezelInset;
    final innerH = innerW * (280.0 / 240.0);
    final caseH = innerH + bezelInset;
    // Matches physical QCY Watch GTS screen curvature (~34/240) so corners are NEVER clipped
    final screenRadius = innerW * (34.0 / 240.0);
    final bezelRadius = screenRadius + outerPad + innerPad;
    final strapH = showStraps ? width * 0.26 : 0.0;
    const double crownMargin = 5.0;
    final totalW = width + crownMargin * 2;

    final screenContent = SizedBox(
      width: innerW,
      height: innerH,
      child: customScreen != null
          ? ClipRRect(
              borderRadius: BorderRadius.circular(screenRadius),
              child: customScreen,
            )
          : AnimatedSwitcher(
              duration: const Duration(milliseconds: 280),
              switchInCurve: Curves.easeOutCubic,
              child: KeyedSubtree(
                key: ValueKey<String>(item?.id ?? 'empty'),
                child: WatchfacePreviewImage(
                  item: item,
                  borderRadius: screenRadius,
                  fit: BoxFit.fill,
                ),
              ),
            ),
    );

    final body = SizedBox(
      width: totalW,
      height: caseH,
      child: Stack(
        alignment: Alignment.center,
        children: [
          // Side physical crown button flush against the right edge of the centered case
          Positioned(
            right: 0.5,
            top: caseH * 0.30,
            child: Container(
              width: 4.5,
              height: width * 0.21,
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Color(0xFF989CA6),
                    Color(0xFF4A4D56),
                    Color(0xFF7B7F89),
                    Color(0xFF33363D),
                  ],
                ),
                borderRadius: BorderRadius.circular(3),
              ),
            ),
          ),
          // Satin-titanium rounded-square watch case (dead-centered at totalW / 2)
          Container(
            width: width,
            height: caseH,
            padding: const EdgeInsets.all(outerPad),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(bezelRadius),
              gradient: const LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  Color(0xFF7E828C),
                  Color(0xFF3A3D45),
                  Color(0xFF23252A),
                  Color(0xFF565A64),
                ],
                stops: [0.0, 0.36, 0.70, 1.0],
              ),
              boxShadow: const [
                BoxShadow(
                  color: Color(0x99000000),
                  blurRadius: 20,
                  offset: Offset(0, 10),
                ),
              ],
            ),
            child: Container(
              padding: const EdgeInsets.all(innerPad),
              decoration: BoxDecoration(
                color: Colors.black,
                borderRadius: BorderRadius.circular(screenRadius + innerPad),
              ),
              child: screenContent,
            ),
          ),
        ],
      ),
    );

    if (!showStraps) return body;

    return SizedBox(
      width: totalW,
      height: caseH + strapH * 2 - 14,
      child: Stack(
        alignment: Alignment.center,
        children: [
          // Top matte fluoroelastomer tapered watch strap (dead-centered on totalW / 2)
          Positioned(
            top: 0,
            child: CustomPaint(
              size: Size(width * 0.66, strapH + 8),
              painter: const _WatchStrapPainter(isTop: true),
            ),
          ),
          // Bottom matte fluoroelastomer tapered watch strap (dead-centered on totalW / 2)
          Positioned(
            bottom: 0,
            child: CustomPaint(
              size: Size(width * 0.66, strapH + 8),
              painter: const _WatchStrapPainter(isTop: false),
            ),
          ),
          body,
        ],
      ),
    );
  }
}

class _WatchStrapPainter extends CustomPainter {
  const _WatchStrapPainter({required this.isTop});

  final bool isTop;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final path = Path();
    if (isTop) {
      path.moveTo(w * 0.08, 6);
      path.quadraticBezierTo(w * 0.5, 0, w * 0.92, 6);
      path.lineTo(w * 0.98, h);
      path.lineTo(w * 0.02, h);
      path.close();
    } else {
      path.moveTo(w * 0.02, 0);
      path.lineTo(w * 0.98, 0);
      path.lineTo(w * 0.92, h - 6);
      path.quadraticBezierTo(w * 0.5, h, w * 0.08, h - 6);
      path.close();
    }

    final fillPaint = Paint()
      ..shader = LinearGradient(
        begin: isTop ? Alignment.topCenter : Alignment.bottomCenter,
        end: isTop ? Alignment.bottomCenter : Alignment.topCenter,
        colors: const [
          Color(0xFF141517),
          Color(0xFF282A30),
          Color(0xFF1A1C20),
        ],
        stops: const [0.0, 0.55, 1.0],
      ).createShader(Offset.zero & size);
    canvas.drawPath(path, fillPaint);

    // Subtle cylindrical lighting sheen down center of rubber strap
    final sheenPaint = Paint()
      ..shader = const LinearGradient(
        begin: Alignment.centerLeft,
        end: Alignment.centerRight,
        colors: [
          Color(0x00FFFFFF),
          Color(0x16FFFFFF),
          Color(0x00FFFFFF),
        ],
      ).createShader(Offset.zero & size);
    canvas.drawPath(path, sheenPaint);
  }

  @override
  bool shouldRepaint(covariant _WatchStrapPainter oldDelegate) =>
      oldDelegate.isTop != isTop;
}
