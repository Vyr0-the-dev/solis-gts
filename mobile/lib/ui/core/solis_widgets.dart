import 'dart:math' as math;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'solis_motion.dart';
import 'solis_theme.dart';

/// Crisp Monolith 5x5 dot-matrix hardware mark with machined titanium frame
/// and optional breathing Vermilion corner telemetry LED.
class MonolithLogoMark extends StatefulWidget {
  const MonolithLogoMark({
    super.key,
    this.size = 30,
    this.animateLed = false,
  });

  final double size;
  final bool animateLed;

  @override
  State<MonolithLogoMark> createState() => _MonolithLogoMarkState();
}

class _MonolithLogoMarkState extends State<MonolithLogoMark>
    with SingleTickerProviderStateMixin {
  AnimationController? _pulse;

  @override
  void initState() {
    super.initState();
    if (widget.animateLed) {
      _pulse = AnimationController(
        vsync: this,
        duration: const Duration(milliseconds: 1800),
      )..repeat(reverse: true);
    }
  }

  @override
  void didUpdateWidget(covariant MonolithLogoMark oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.animateLed && _pulse == null) {
      _pulse = AnimationController(
        vsync: this,
        duration: const Duration(milliseconds: 1800),
      )..repeat(reverse: true);
    } else if (!widget.animateLed && _pulse != null) {
      _pulse!.dispose();
      _pulse = null;
    }
  }

  @override
  void dispose() {
    _pulse?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final ctrl = _pulse;
    if (ctrl == null) {
      return SizedBox(
        width: widget.size,
        height: widget.size,
        child: const CustomPaint(painter: _MonolithLogoPainter(ledEnergy: 1.0)),
      );
    }
    return SizedBox(
      width: widget.size,
      height: widget.size,
      child: AnimatedBuilder(
        animation: ctrl,
        builder: (context, _) {
          final e = 0.55 + 0.45 * Curves.easeInOutSine.transform(ctrl.value);
          return CustomPaint(painter: _MonolithLogoPainter(ledEnergy: e));
        },
      ),
    );
  }
}

class _MonolithLogoPainter extends CustomPainter {
  const _MonolithLogoPainter({required this.ledEnergy});

  final double ledEnergy;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final radius = Radius.circular(size.width * 0.25);
    final outer = RRect.fromRectAndRadius(rect, radius);

    canvas.drawRRect(outer, Paint()..color = SolisColors.surface);
    canvas.drawRRect(
      outer.deflate(0.5),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 0.85
        ..color = SolisColors.borderStrong,
    );

    final margin = size.width * 0.23;
    final step = (size.width - margin * 2) / 4.0;
    final dotR = step * 0.29;

    final activeDotPaint = Paint()..color = SolisColors.inkPrimary;
    final mutedDotPaint = Paint()..color = SolisColors.surfaceHighest;
    final ledPaint = Paint()
      ..color = SolisColors.vermilion.withValues(alpha: ledEnergy.clamp(0.4, 1.0));

    for (var row = 0; row < 5; row++) {
      for (var col = 0; col < 5; col++) {
        final c = Offset(margin + col * step, margin + row * step);
        if (row == 0 && col == 4) {
          canvas.drawCircle(c, dotR * 1.18, ledPaint);
        } else if ((row + col).isEven || row == 2 || col == 0 || col == 4) {
          canvas.drawCircle(c, dotR, activeDotPaint);
        } else {
          canvas.drawCircle(c, dotR * 0.82, mutedDotPaint);
        }
      }
    }
  }

  @override
  bool shouldRepaint(covariant _MonolithLogoPainter oldDelegate) =>
      oldDelegate.ledEnergy != ledEnergy;
}

/// Double-Bezel (`Doppelrand`) machined hardware card:
/// Outer `#111216` anodized tray with `1px` `#232630` ring + `3pt` recessed rim
/// framing an inner `#17181E` core with concentric corner radius and top specular hairline.
class SolisGlassCard extends StatelessWidget {
  const SolisGlassCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.borderRadius = 22,
    this.accentGlow = false,
    this.emeraldGlow = false,
    this.onTap,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final double borderRadius;
  final bool accentGlow;
  final bool emeraldGlow;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final outerBorderColor = accentGlow
        ? SolisColors.vermilion.withValues(alpha: 0.42)
        : emeraldGlow
            ? SolisColors.signalEmerald.withValues(alpha: 0.38)
            : SolisColors.border;
    final innerRadius = math.max(8.0, borderRadius - 3.0);

    final card = Container(
      padding: const EdgeInsets.all(3.0),
      decoration: BoxDecoration(
        color: SolisColors.surfaceShell,
        borderRadius: BorderRadius.circular(borderRadius),
        border: Border.all(color: outerBorderColor, width: 1.0),
      ),
      child: Container(
        decoration: BoxDecoration(
          color: SolisColors.surface,
          borderRadius: BorderRadius.circular(innerRadius),
          border: Border.all(color: const Color(0x0EFFFFFF), width: 0.75),
        ),
        child: Padding(padding: padding, child: child),
      ),
    );

    if (onTap == null) return card;

    return SolisBouncyTap(
      onTap: onTap,
      pressedScale: 0.982,
      child: card,
    );
  }
}

/// Machined anodized titanium squircle icon badge (replaces saturated rainbow iOS blocks).
/// Keeps semantic warmth only when Vermilion, Emerald, Crimson, or Amber is passed;
/// all other colors resolve to crisp monochrome `#F4F5F7` inside a dark `#20222A` housing.
class IosIconBadge extends StatelessWidget {
  const IosIconBadge({
    super.key,
    required this.icon,
    required this.color,
    this.size = 30,
  });

  final IconData icon;
  final Color color;
  final double size;

  bool get _isSemanticAccent =>
      color == SolisColors.vermilion ||
      color == SolisColors.signalEmerald ||
      color == SolisColors.signalCrimson ||
      color == SolisColors.signalAmber;

  @override
  Widget build(BuildContext context) {
    final glyphColor = _isSemanticAccent ? color : SolisColors.inkPrimary;
    final bgColor = _isSemanticAccent
        ? color.withValues(alpha: 0.14)
        : SolisColors.surfaceElevated;
    final strokeColor = _isSemanticAccent
        ? color.withValues(alpha: 0.30)
        : SolisColors.borderStrong;

    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(size * 0.28),
        border: Border.all(color: strokeColor, width: 0.85),
      ),
      child: Icon(icon, color: glyphColor, size: size * 0.54),
    );
  }
}

/// Precision hardware settings/action row with `JetBrains Mono` tabular value readout.
class IosSettingsRow extends StatelessWidget {
  const IosSettingsRow({
    super.key,
    required this.icon,
    required this.iconColor,
    required this.title,
    this.subtitle,
    this.valueText,
    this.trailing,
    this.showChevron = true,
    this.enabled = true,
    this.onTap,
  });

  final IconData icon;
  final Color iconColor;
  final String title;
  final String? subtitle;
  final String? valueText;
  final Widget? trailing;
  final bool showChevron;
  final bool enabled;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final row = Opacity(
      opacity: enabled ? 1.0 : 0.42,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        child: Row(
          children: [
            IosIconBadge(icon: icon, color: iconColor),
            const SizedBox(width: 13),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    title,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: SolisColors.inkPrimary,
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -0.2,
                    ),
                  ),
                  if (subtitle != null && subtitle!.isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Text(
                      subtitle!,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        color: SolisColors.inkSecondary,
                        fontSize: 12,
                      ),
                    ),
                  ],
                ],
              ),
            ),
            if (valueText != null) ...[
              const SizedBox(width: 8),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3.5),
                decoration: BoxDecoration(
                  color: SolisColors.surfaceElevated,
                  borderRadius: BorderRadius.circular(7),
                ),
                child: Text(
                  valueText!,
                  style: SolisTheme.mono(
                    size: 12,
                    weight: FontWeight.w600,
                    color: SolisColors.inkSecondary,
                  ),
                ),
              ),
            ],
            if (trailing != null) ...[
              const SizedBox(width: 8),
              trailing!,
            ] else if (showChevron && onTap != null) ...[
              const SizedBox(width: 6),
              const Icon(
                CupertinoIcons.chevron_forward,
                size: 15,
                color: SolisColors.inkMuted,
              ),
            ],
          ],
        ),
      ),
    );

    if (!enabled || onTap == null) return row;
    return SolisBouncyTap(
      pressedScale: 0.992,
      onTap: onTap,
      child: row,
    );
  }
}

/// Double-Bezel grouped hardware module wrapping rows with `0.75px` inset titanium dividers.
class IosGroupedList extends StatelessWidget {
  const IosGroupedList({
    super.key,
    required this.children,
    this.dividerIndent = 57,
  });

  final List<Widget> children;
  final double dividerIndent;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(3.0),
      decoration: BoxDecoration(
        color: SolisColors.surfaceShell,
        borderRadius: BorderRadius.circular(21),
        border: Border.all(color: SolisColors.border, width: 1.0),
      ),
      child: Container(
        decoration: BoxDecoration(
          color: SolisColors.surface,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: const Color(0x0EFFFFFF), width: 0.75),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (var i = 0; i < children.length; i++) ...[
              if (i > 0)
                Divider(
                  height: 0.75,
                  thickness: 0.75,
                  indent: dividerIndent,
                  endIndent: 14,
                  color: SolisColors.separator,
                ),
              children[i],
            ],
          ],
        ),
      ),
    );
  }
}

/// Precision chronometer dial gauge with machined radial tick marks, smooth arc sweep,
/// and orbital active indicator during live BLE transfers.
class VermilionRingGauge extends StatefulWidget {
  const VermilionRingGauge({
    super.key,
    required this.progress,
    required this.size,
    this.strokeWidth = 8.5,
    this.child,
    this.color = SolisColors.vermilion,
    this.activePulse = false,
  });

  final double progress;
  final double size;
  final double strokeWidth;
  final Widget? child;
  final Color color;
  final bool activePulse;

  @override
  State<VermilionRingGauge> createState() => _VermilionRingGaugeState();
}

class _VermilionRingGaugeState extends State<VermilionRingGauge>
    with SingleTickerProviderStateMixin {
  late final AnimationController _orbit;

  @override
  void initState() {
    super.initState();
    _orbit = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1600),
    );
    if (widget.activePulse) _orbit.repeat();
  }

  @override
  void didUpdateWidget(covariant VermilionRingGauge oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.activePulse && !_orbit.isAnimating) {
      _orbit.repeat();
    } else if (!widget.activePulse && _orbit.isAnimating) {
      _orbit.stop();
    }
  }

  @override
  void dispose() {
    _orbit.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final target = widget.progress.clamp(0.0, 1.0);
    return SizedBox(
      width: widget.size,
      height: widget.size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          TweenAnimationBuilder<double>(
            tween: Tween<double>(end: target),
            duration: const Duration(milliseconds: 520),
            curve: Curves.easeOutQuart,
            builder: (context, animatedProgress, _) {
              return AnimatedBuilder(
                animation: _orbit,
                builder: (context, _) {
                  return CustomPaint(
                    size: Size(widget.size, widget.size),
                    painter: _ChronometerRingPainter(
                      progress: animatedProgress,
                      strokeWidth: widget.strokeWidth,
                      color: widget.color,
                      indeterminatePhase: widget.activePulse && animatedProgress < 0.08
                          ? _orbit.value
                          : null,
                    ),
                  );
                },
              );
            },
          ),
          ?widget.child,
        ],
      ),
    );
  }
}

class _ChronometerRingPainter extends CustomPainter {
  const _ChronometerRingPainter({
    required this.progress,
    required this.strokeWidth,
    required this.color,
    this.indeterminatePhase,
  });

  final double progress;
  final double strokeWidth;
  final Color color;
  final double? indeterminatePhase;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = (math.min(size.width, size.height) - strokeWidth) / 2;
    final rect = Rect.fromCircle(center: center, radius: radius);

    // Subtle 24-tick chronometer inner scale
    final tickOuterR = radius - strokeWidth * 0.85;
    if (tickOuterR > 14) {
      final tickPaint = Paint()
        ..strokeWidth = 1.0
        ..strokeCap = StrokeCap.round
        ..color = SolisColors.borderStrong.withValues(alpha: 0.7);
      for (var i = 0; i < 24; i++) {
        final a = (i / 24.0) * math.pi * 2.0 - math.pi / 2;
        final len = (i % 6 == 0) ? 4.0 : 2.2;
        canvas.drawLine(
          Offset(center.dx + (tickOuterR - len) * math.cos(a),
              center.dy + (tickOuterR - len) * math.sin(a)),
          Offset(center.dx + tickOuterR * math.cos(a),
              center.dy + tickOuterR * math.sin(a)),
          tickPaint,
        );
      }
    }

    // Recessed titanium track
    canvas.drawCircle(
      center,
      radius,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = strokeWidth
        ..color = SolisColors.surfaceElevated,
    );

    if (indeterminatePhase != null) {
      final start = -math.pi / 2 + indeterminatePhase! * math.pi * 2.0;
      canvas.drawArc(
        rect,
        start,
        math.pi * 0.52,
        false,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = strokeWidth
          ..strokeCap = StrokeCap.round
          ..color = color,
      );
      return;
    }

    if (progress <= 0.002) return;

    final sweep = 2 * math.pi * progress;
    canvas.drawArc(
      rect,
      -math.pi / 2,
      sweep,
      false,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = strokeWidth
        ..strokeCap = StrokeCap.round
        ..color = color,
    );

    // Crisp white tip dot at arc head for precision instrument legibility
    final endAngle = -math.pi / 2 + sweep;
    final tip = Offset(
      center.dx + radius * math.cos(endAngle),
      center.dy + radius * math.sin(endAngle),
    );
    canvas.drawCircle(
      tip,
      strokeWidth * 0.24,
      Paint()..color = SolisColors.inkPrimary,
    );
  }

  @override
  bool shouldRepaint(covariant _ChronometerRingPainter oldDelegate) =>
      oldDelegate.progress != progress ||
      oldDelegate.color != color ||
      oldDelegate.indeterminatePhase != indeterminatePhase;
}

/// Crisp 5x7 dot-matrix readout for `Pil Analizi`.
class DotMatrixDisplay extends StatelessWidget {
  const DotMatrixDisplay({
    super.key,
    required this.text,
    this.dotSize = 5.5,
    this.color = SolisColors.inkPrimary,
    this.glow = false,
  });

  final String text;
  final double dotSize;
  final Color color;
  final bool glow;

  @override
  Widget build(BuildContext context) {
    final step = dotSize * 1.45;
    final charWidth = 5 * step;
    final gap = step * 1.25;
    final totalW = text.isEmpty ? 0.0 : text.length * charWidth + (text.length - 1) * gap;
    final totalH = 7 * step;
    return SizedBox(
      width: totalW,
      height: totalH,
      child: CustomPaint(
        painter: _DotMatrixTextPainter(
          text: text,
          dotSize: dotSize,
          step: step,
          gap: gap,
          color: color,
        ),
      ),
    );
  }
}

class _DotMatrixTextPainter extends CustomPainter {
  const _DotMatrixTextPainter({
    required this.text,
    required this.dotSize,
    required this.step,
    required this.gap,
    required this.color,
  });

  final String text;
  final double dotSize;
  final double step;
  final double gap;
  final Color color;

  static const Map<String, List<String>> _glyphs = {
    '0': ['01110', '10001', '10011', '10101', '11001', '10001', '01110'],
    '1': ['00100', '01100', '00100', '00100', '00100', '00100', '01110'],
    '2': ['01110', '10001', '00001', '00110', '01000', '10000', '11111'],
    '3': ['01110', '10001', '00001', '00110', '00001', '10001', '01110'],
    '4': ['00010', '00110', '01010', '10010', '11111', '00010', '00010'],
    '5': ['11111', '10000', '11110', '00001', '00001', '10001', '01110'],
    '6': ['00110', '01000', '10000', '11110', '10001', '10001', '01110'],
    '7': ['11111', '00001', '00010', '00100', '01000', '01000', '01000'],
    '8': ['01110', '10001', '10001', '01110', '10001', '10001', '01110'],
    '9': ['01110', '10001', '10001', '01111', '00001', '00010', '01100'],
    '%': ['11001', '11010', '00010', '00100', '01000', '01011', '10011'],
    ':': ['00000', '00100', '00100', '00000', '00100', '00100', '00000'],
    '-': ['00000', '00000', '00000', '11111', '00000', '00000', '00000'],
  };

  @override
  void paint(Canvas canvas, Size size) {
    final onPaint = Paint()..color = color;
    final offPaint = Paint()..color = SolisColors.surfaceElevated;
    final r = dotSize * 0.43;
    final charW = 5 * step;

    for (var i = 0; i < text.length; i++) {
      final glyph = _glyphs[text[i]] ?? _glyphs['-']!;
      final baseX = i * (charW + gap);
      for (var row = 0; row < 7; row++) {
        for (var col = 0; col < 5; col++) {
          final cx = baseX + col * step + step / 2;
          final cy = row * step + step / 2;
          canvas.drawCircle(
            Offset(cx, cy),
            r,
            glyph[row][col] == '1' ? onPaint : offPaint,
          );
        }
      }
    }
  }

  @override
  bool shouldRepaint(covariant _DotMatrixTextPainter oldDelegate) =>
      oldDelegate.text != text || oldDelegate.color != color;
}

class DfuFirewallBadge extends StatelessWidget {
  const DfuFirewallBadge({
    super.key,
    required this.label,
    this.compact = false,
  });

  final String label;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: compact ? 10 : 13,
        vertical: compact ? 5.5 : 7,
      ),
      decoration: BoxDecoration(
        color: SolisColors.surfaceShell,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(
          color: SolisColors.signalEmerald.withValues(alpha: 0.32),
          width: 0.85,
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            CupertinoIcons.shield_lefthalf_fill,
            size: compact ? 12.5 : 14,
            color: SolisColors.signalEmerald,
          ),
          const SizedBox(width: 6),
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: SolisTheme.mono(
                size: compact ? 10.5 : 11.5,
                weight: FontWeight.w600,
                color: SolisColors.inkSecondary,
                letterSpacing: -0.1,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// "Button-in-Button" Island primary hardware key:
/// Full-pill Signal Vermilion capsule with top inner specular edge and a nested circular
/// icon pod flush with the right edge when an icon is supplied.
class SolisPrimaryButton extends StatelessWidget {
  const SolisPrimaryButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon,
    this.isLoading = false,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool isLoading;

  @override
  Widget build(BuildContext context) {
    final enabled = !isLoading && onPressed != null;

    final surface = AnimatedContainer(
      duration: const Duration(milliseconds: 180),
      height: 52,
      width: double.infinity,
      padding: EdgeInsets.symmetric(horizontal: icon != null ? 8 : 20),
      decoration: BoxDecoration(
        color: enabled ? SolisColors.vermilion : const Color(0xFF341C1A),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(
          color: enabled ? const Color(0x33FFFFFF) : SolisColors.border,
          width: 0.8,
        ),
      ),
      child: isLoading
          ? const Center(
              child: SolisLoadingIndicator(radius: 10, color: Colors.white),
            )
          : icon == null
              ? Center(
                  child: Text(
                    label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -0.25,
                    ),
                  ),
                )
              : Row(
                  children: [
                    const SizedBox(width: 36),
                    Expanded(
                      child: Text(
                        label,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        textAlign: TextAlign.center,
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          letterSpacing: -0.25,
                        ),
                      ),
                    ),
                    Container(
                      width: 36,
                      height: 36,
                      decoration: BoxDecoration(
                        color: enabled
                            ? const Color(0x26000000)
                            : const Color(0x18000000),
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: const Color(0x24FFFFFF),
                          width: 0.75,
                        ),
                      ),
                      child: Icon(
                        icon,
                        size: 16.5,
                        color: enabled ? Colors.white : SolisColors.inkMuted,
                      ),
                    ),
                  ],
                ),
    );

    if (!enabled) return surface;

    return SolisBouncyTap(
      pressedScale: 0.98,
      haptic: false,
      onTap: () {
        HapticFeedback.lightImpact();
        onPressed?.call();
      },
      child: surface,
    );
  }
}
