import 'dart:math' as math;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';

import 'solis_theme.dart';

/// Pure `#000000` OLED canvas — airy, borderless Apple dark editorial foundation.
class SolisAmbientBackdrop extends StatelessWidget {
  const SolisAmbientBackdrop({
    super.key,
    required this.child,
    this.glowColor = SolisColors.vermilion,
    this.secondaryGlowColor = Colors.transparent,
    this.glowIntensity = 0.0,
    this.showDotGrid = false,
  });

  final Widget child;
  final Color glowColor;
  final Color secondaryGlowColor;
  final double glowIntensity;
  final bool showDotGrid;

  @override
  Widget build(BuildContext context) {
    return ColoredBox(color: SolisColors.canvasBlack, child: child);
  }
}

/// Tactile Apple-style gentle press detent (smooth scale + subtle dimming, crisp haptic).
class SolisBouncyTap extends StatefulWidget {
  const SolisBouncyTap({
    super.key,
    required this.child,
    this.onTap,
    this.onLongPress,
    this.pressedScale = 0.976,
    this.haptic = true,
  });

  final Widget child;
  final VoidCallback? onTap;
  final VoidCallback? onLongPress;
  final double pressedScale;
  final bool haptic;

  @override
  State<SolisBouncyTap> createState() => _SolisBouncyTapState();
}

class _SolisBouncyTapState extends State<SolisBouncyTap> {
  bool _pressed = false;

  void _setPressed(bool value) {
    if (_pressed == value) return;
    setState(() => _pressed = value);
  }

  @override
  Widget build(BuildContext context) {
    final enabled = widget.onTap != null || widget.onLongPress != null;
    if (!enabled) return widget.child;

    return GestureDetector(
      behavior: HitTestBehavior.translucent,
      onTapDown: (_) => _setPressed(true),
      onTapUp: (_) => _setPressed(false),
      onTapCancel: () => _setPressed(false),
      onTap: widget.onTap == null
          ? null
          : () {
              if (widget.haptic) {
                HapticFeedback.selectionClick();
              }
              widget.onTap!.call();
            },
      onLongPress: widget.onLongPress == null
          ? null
          : () {
              if (widget.haptic) {
                HapticFeedback.mediumImpact();
              }
              widget.onLongPress!.call();
            },
      child: AnimatedOpacity(
        opacity: _pressed ? 0.78 : 1.0,
        duration: Duration(milliseconds: _pressed ? 70 : 160),
        curve: Curves.easeOut,
        child: AnimatedScale(
          scale: _pressed ? widget.pressedScale.clamp(0.95, 1.0) : 1.0,
          duration: Duration(milliseconds: _pressed ? 85 : 210),
          curve: Curves.easeOutCubic,
          child: widget.child,
        ),
      ),
    );
  }
}

/// Airy, fluid Apple-style stagger entrance (`easeOutQuart` fade + subtle vertical glide).
class SolisEntrance extends StatefulWidget {
  const SolisEntrance({
    super.key,
    required this.child,
    this.delay = Duration.zero,
    this.duration = const Duration(milliseconds: 340),
    this.offsetY = 10,
  });

  final Widget child;
  final Duration delay;
  final Duration duration;
  final double offsetY;

  @override
  State<SolisEntrance> createState() => _SolisEntranceState();
}

class _SolisEntranceState extends State<SolisEntrance>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;
  late final Animation<double> _curved;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(vsync: this, duration: widget.duration);
    _curved = CurvedAnimation(parent: _controller, curve: Curves.easeOutQuart);

    if (widget.delay == Duration.zero) {
      _controller.forward();
    } else {
      Future<void>.delayed(widget.delay, () {
        if (mounted) _controller.forward();
      });
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _curved,
      child: widget.child,
      builder: (context, child) {
        final t = _curved.value;
        return Opacity(
          opacity: t.clamp(0.0, 1.0),
          child: Transform.translate(
            offset: Offset(0, (1.0 - t) * widget.offsetY),
            child: child,
          ),
        );
      },
    );
  }
}

/// Refined Apple 12-petal radial activity loader tuned for 120Hz crispness.
class SolisLoadingIndicator extends StatelessWidget {
  const SolisLoadingIndicator({
    super.key,
    this.radius = 10,
    this.color = SolisColors.inkPrimary,
  });

  final double radius;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return CupertinoActivityIndicator(
      radius: radius,
      color: color,
    );
  }
}

/// Smooth animated progress bar with subtle sliding sheen for sync & compile states.
class SolisSmoothProgressBar extends StatefulWidget {
  const SolisSmoothProgressBar({
    super.key,
    required this.value,
    this.color = SolisColors.vermilion,
    this.height = 5,
  });

  /// Pass `null` for smooth indeterminate loading sweep, or `0.0..1.0` for determinate.
  final double? value;
  final Color color;
  final double height;

  @override
  State<SolisSmoothProgressBar> createState() => _SolisSmoothProgressBarState();
}

class _SolisSmoothProgressBarState extends State<SolisSmoothProgressBar>
    with SingleTickerProviderStateMixin {
  late final AnimationController _sweep;

  @override
  void initState() {
    super.initState();
    _sweep = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1350),
    )..repeat();
  }

  @override
  void dispose() {
    _sweep.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(999),
      child: Container(
        height: widget.height,
        width: double.infinity,
        color: SolisColors.surfaceElevated,
        child: widget.value == null
            ? AnimatedBuilder(
                animation: _sweep,
                builder: (context, _) {
                  final pos = -0.4 + _sweep.value * 1.8;
                  return FractionallySizedBox(
                    alignment: Alignment(pos * 2 - 1, 0),
                    widthFactor: 0.36,
                    child: Container(
                      decoration: BoxDecoration(
                        color: widget.color,
                        borderRadius: BorderRadius.circular(999),
                      ),
                    ),
                  );
                },
              )
            : TweenAnimationBuilder<double>(
                tween: Tween<double>(end: widget.value!.clamp(0.0, 1.0)),
                duration: const Duration(milliseconds: 300),
                curve: Curves.easeOutCubic,
                builder: (context, progress, _) {
                  return Align(
                    alignment: Alignment.centerLeft,
                    child: FractionallySizedBox(
                      widthFactor: progress,
                      child: Container(
                        decoration: BoxDecoration(
                          color: widget.color,
                          borderRadius: BorderRadius.circular(999),
                        ),
                      ),
                    ),
                  );
                },
              ),
      ),
    );
  }
}

/// Smooth vector path-drawing Apple completion checkmark animation.
class SolisAnimatedCheckmark extends StatefulWidget {
  const SolisAnimatedCheckmark({
    super.key,
    this.size = 48,
    this.color = SolisColors.appleGreen,
  });

  final double size;
  final Color color;

  @override
  State<SolisAnimatedCheckmark> createState() => _SolisAnimatedCheckmarkState();
}

class _SolisAnimatedCheckmarkState extends State<SolisAnimatedCheckmark>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 480),
    )..forward();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _ctrl,
      builder: (context, _) {
        final scaleT = Curves.easeOutBack.transform((_ctrl.value * 1.4).clamp(0.0, 1.0));
        final strokeT = Curves.easeOutCubic.transform(((_ctrl.value - 0.25) / 0.75).clamp(0.0, 1.0));
        return Transform.scale(
          scale: 0.6 + 0.4 * scaleT,
          child: Container(
            width: widget.size,
            height: widget.size,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: widget.color,
            ),
            child: CustomPaint(
              painter: _CheckPainter(progress: strokeT),
            ),
          ),
        );
      },
    );
  }
}

class _CheckPainter extends CustomPainter {
  const _CheckPainter({required this.progress});

  final double progress;

  @override
  void paint(Canvas canvas, Size size) {
    if (progress <= 0) return;
    final p1 = Offset(size.width * 0.28, size.height * 0.52);
    final p2 = Offset(size.width * 0.44, size.height * 0.67);
    final p3 = Offset(size.width * 0.73, size.height * 0.35);

    final path = Path()..moveTo(p1.dx, p1.dy);
    if (progress < 0.42) {
      final t = progress / 0.42;
      path.lineTo(
        p1.dx + (p2.dx - p1.dx) * t,
        p1.dy + (p2.dy - p1.dy) * t,
      );
    } else {
      final t = ((progress - 0.42) / 0.58).clamp(0.0, 1.0);
      path.lineTo(p2.dx, p2.dy);
      path.lineTo(
        p2.dx + (p3.dx - p2.dx) * t,
        p2.dy + (p3.dy - p2.dy) * t,
      );
    }

    canvas.drawPath(
      path,
      Paint()
        ..color = Colors.white
        ..style = PaintingStyle.stroke
        ..strokeWidth = size.width * 0.085
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(covariant _CheckPainter oldDelegate) =>
      oldDelegate.progress != progress;
}

/// Calm status LED dot (subtle smooth breathing when active).
class SolisPulseBeacon extends StatefulWidget {
  const SolisPulseBeacon({
    super.key,
    required this.color,
    this.size = 7,
    this.active = true,
  });

  final Color color;
  final double size;
  final bool active;

  @override
  State<SolisPulseBeacon> createState() => _SolisPulseBeaconState();
}

class _SolisPulseBeaconState extends State<SolisPulseBeacon>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2200),
    );
    if (widget.active) _controller.repeat(reverse: true);
  }

  @override
  void didUpdateWidget(covariant SolisPulseBeacon oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.active && !_controller.isAnimating) {
      _controller.repeat(reverse: true);
    } else if (!widget.active && _controller.isAnimating) {
      _controller.stop();
      _controller.value = 1.0;
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        final alpha = widget.active
            ? 0.60 + 0.40 * Curves.easeInOutSine.transform(_controller.value)
            : 1.0;
        return Container(
          width: widget.size,
          height: widget.size,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: widget.color.withValues(alpha: alpha),
          ),
        );
      },
    );
  }
}

/// Machined Double-Bezel sliding segmented control (`#111216` recessed track + `#262934` thumb).
class SolisSegmentedControl extends StatelessWidget {
  const SolisSegmentedControl({
    super.key,
    required this.labels,
    required this.selectedIndex,
    required this.onChanged,
    this.accentColor = SolisColors.vermilion,
    this.height = 40,
  });

  final List<String> labels;
  final int selectedIndex;
  final ValueChanged<int> onChanged;
  final Color accentColor;
  final double height;

  @override
  Widget build(BuildContext context) {
    final count = labels.length;
    if (count == 0) return const SizedBox.shrink();
    final safeIdx = selectedIndex.clamp(0, count - 1);
    final alignmentX = count == 1 ? 0.0 : -1.0 + (2.0 * safeIdx / (count - 1));

    return Container(
      height: height,
      padding: const EdgeInsets.all(3.0),
      decoration: BoxDecoration(
        color: SolisColors.surfaceShell,
        borderRadius: BorderRadius.circular(13),
        border: Border.all(color: SolisColors.border, width: 1.0),
      ),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final thumbW = constraints.maxWidth / count;
          return Stack(
            children: [
              AnimatedAlign(
                alignment: Alignment(alignmentX, 0),
                duration: const Duration(milliseconds: 240),
                curve: Curves.easeOutCubic,
                child: Container(
                  width: thumbW,
                  height: double.infinity,
                  decoration: BoxDecoration(
                    color: SolisColors.surfaceHighest,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(
                      color: accentColor.withValues(alpha: 0.55),
                      width: 1.0,
                    ),
                  ),
                ),
              ),
              Row(
                children: List.generate(count, (i) {
                  final selected = i == safeIdx;
                  return Expanded(
                    child: GestureDetector(
                      behavior: HitTestBehavior.opaque,
                      onTap: () {
                        if (i != safeIdx) {
                          HapticFeedback.selectionClick();
                          onChanged(i);
                        }
                      },
                      child: Center(
                        child: Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 6),
                          child: AnimatedDefaultTextStyle(
                            duration: const Duration(milliseconds: 180),
                            style: TextStyle(
                              fontFamily: SolisTheme.fontFamily,
                              fontSize: 12.5,
                              fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                              letterSpacing: -0.15,
                              color: selected
                                  ? Colors.white
                                  : SolisColors.inkSecondary,
                            ),
                            child: Text(
                              labels[i],
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ),
                      ),
                    ),
                  );
                }),
              ),
            ],
          );
        },
      ),
    );
  }
}

/// Smooth rolling integer counter defaulting to `JetBrainsMono` tabular numerals.
class SolisAnimatedNumber extends StatelessWidget {
  const SolisAnimatedNumber({
    super.key,
    required this.value,
    this.prefix = '',
    this.suffix = '',
    this.style,
    this.duration = const Duration(milliseconds: 420),
    this.formatThousands = false,
  });

  final int value;
  final String prefix;
  final String suffix;
  final TextStyle? style;
  final Duration duration;
  final bool formatThousands;

  String _fmt(int n) {
    if (!formatThousands) return '$n';
    final s = n.abs().toString();
    final buf = StringBuffer();
    for (var i = 0; i < s.length; i++) {
      if (i > 0 && (s.length - i) % 3 == 0) buf.write('.');
      buf.write(s[i]);
    }
    return n < 0 ? '-$buf' : '$buf';
  }

  @override
  Widget build(BuildContext context) {
    final baseStyle = style ?? const TextStyle();
    final effectiveStyle = baseStyle.copyWith(
      fontFamily: baseStyle.fontFamily ?? SolisTheme.monoFamily,
      fontFeatures: const [FontFeature.tabularFigures()],
    );
    return TweenAnimationBuilder<double>(
      tween: Tween<double>(end: value.toDouble()),
      duration: duration,
      curve: Curves.easeOutQuart,
      builder: (context, animated, _) {
        return Text(
          '$prefix${_fmt(animated.round())}$suffix',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: effectiveStyle,
        );
      },
    );
  }
}

/// Subtle cardiac pulse used strictly while actively measuring live heart rate.
class SolisHeartbeatIcon extends StatefulWidget {
  const SolisHeartbeatIcon({
    super.key,
    required this.icon,
    required this.color,
    this.size = 18,
    this.beating = true,
  });

  final IconData icon;
  final Color color;
  final double size;
  final bool beating;

  @override
  State<SolisHeartbeatIcon> createState() => _SolisHeartbeatIconState();
}

class _SolisHeartbeatIconState extends State<SolisHeartbeatIcon>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 980),
    );
    if (widget.beating) _controller.repeat(reverse: true);
  }

  @override
  void didUpdateWidget(covariant SolisHeartbeatIcon oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.beating && !_controller.isAnimating) {
      _controller.repeat(reverse: true);
    } else if (!widget.beating && _controller.isAnimating) {
      _controller.stop();
      _controller.reset();
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!widget.beating) {
      return Icon(widget.icon, color: widget.color, size: widget.size);
    }
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        final s = 1.0 + 0.14 * Curves.easeInOutSine.transform(_controller.value);
        return Transform.scale(
          scale: s,
          child: Icon(widget.icon, color: widget.color, size: widget.size),
        );
      },
    );
  }
}

/// Apple AirDrop / Watch-pairing concentric ripple loader for BLE discovery.
class SolisRadarScanner extends StatefulWidget {
  const SolisRadarScanner({
    super.key,
    this.size = 128,
    this.scanning = true,
    this.centerChild,
  });

  final double size;
  final bool scanning;
  final Widget? centerChild;

  @override
  State<SolisRadarScanner> createState() => _SolisRadarScannerState();
}

class _SolisRadarScannerState extends State<SolisRadarScanner>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2400),
    );
    if (widget.scanning) _controller.repeat();
  }

  @override
  void didUpdateWidget(covariant SolisRadarScanner oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.scanning && !_controller.isAnimating) {
      _controller.repeat();
    } else if (!widget.scanning && _controller.isAnimating) {
      _controller.stop();
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: widget.size,
      height: widget.size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          AnimatedBuilder(
            animation: _controller,
            builder: (context, _) {
              return CustomPaint(
                size: Size(widget.size, widget.size),
                painter: _AppleRipplePainter(
                  phase: _controller.value,
                  active: widget.scanning,
                ),
              );
            },
          ),
          ?widget.centerChild,
        ],
      ),
    );
  }
}

class _AppleRipplePainter extends CustomPainter {
  const _AppleRipplePainter({required this.phase, required this.active});

  final double phase;
  final bool active;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final maxR = size.width / 2 - 2;

    canvas.drawCircle(
      center,
      maxR * 0.42,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1
        ..color = SolisColors.surfaceElevated,
    );

    if (!active) return;

    // 3 staggered calm AirDrop-style expanding rings
    for (var i = 0; i < 3; i++) {
      final t = (phase + i / 3.0) % 1.0;
      final eased = Curves.easeOutCubic.transform(t);
      final r = maxR * (0.28 + 0.72 * eased);
      final alpha = (1.0 - t) * 0.38;
      canvas.drawCircle(
        center,
        r,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1.5
          ..color = SolisColors.inkPrimary.withValues(alpha: alpha),
      );
    }

    // Subtle orbital dot
    final angle = phase * math.pi * 2.0 - math.pi / 2;
    final orbitR = maxR * 0.68;
    final dot = Offset(
      center.dx + orbitR * math.cos(angle),
      center.dy + orbitR * math.sin(angle),
    );
    canvas.drawCircle(dot, 2.6, Paint()..color = SolisColors.vermilion);
  }

  @override
  bool shouldRepaint(covariant _AppleRipplePainter oldDelegate) =>
      oldDelegate.phase != phase || oldDelegate.active != active;
}

/// Smooth obsidian skeleton shimmer box matching Double-Bezel card geometry.
class SolisShimmerBox extends StatefulWidget {
  const SolisShimmerBox({
    super.key,
    this.borderRadius = 16,
  });

  final double borderRadius;

  @override
  State<SolisShimmerBox> createState() => _SolisShimmerBoxState();
}

class _SolisShimmerBoxState extends State<SolisShimmerBox>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1250),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        final slide = -1.4 + (_controller.value * 2.8);
        return Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(widget.borderRadius),
            gradient: LinearGradient(
              begin: Alignment(slide - 0.6, 0),
              end: Alignment(slide + 0.6, 0),
              colors: const [
                SolisColors.surfaceShell,
                SolisColors.surfaceElevated,
                SolisColors.surfaceShell,
              ],
            ),
          ),
        );
      },
    );
  }
}

/// Machined Double-Bezel modal bottom sheet frame (`#111216` outer rim + `#17181E` core).
/// Uses true anti-aliased `RRect` vector curves (clipped cleanly at the bottom screen edge)
/// AND interactive swipe-down-to-dismiss (working both from direct sheet/grabber drags and
/// from top-of-list overscroll) so every bottom drawer in SOLIS glides smoothly downward.
class SolisGlassSheetFrame extends StatefulWidget {
  const SolisGlassSheetFrame({
    super.key,
    required this.child,
    this.topRadius = 28,
    this.maxHeightFactor,
    this.padding = const EdgeInsets.fromLTRB(20, 12, 20, 22),
    this.canDismissByDrag = true,
  });

  final Widget child;
  final double topRadius;
  final double? maxHeightFactor;
  final EdgeInsetsGeometry padding;
  final bool canDismissByDrag;

  @override
  State<SolisGlassSheetFrame> createState() => _SolisGlassSheetFrameState();
}

class _SolisGlassSheetFrameState extends State<SolisGlassSheetFrame>
    with SingleTickerProviderStateMixin {
  late final AnimationController _snapCtrl;
  double _dragOffset = 0.0;
  double _snapStartOffset = 0.0;
  bool _dismissing = false;

  @override
  void initState() {
    super.initState();
    _snapCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 220),
    )..addListener(() {
        if (!mounted) return;
        final t = Curves.easeOutCubic.transform(_snapCtrl.value);
        setState(() {
          _dragOffset = _snapStartOffset * (1.0 - t);
        });
      });
  }

  @override
  void dispose() {
    _snapCtrl.dispose();
    super.dispose();
  }

  void _onDragDelta(double dy) {
    if (!widget.canDismissByDrag || _dismissing) return;
    if (_snapCtrl.isAnimating) _snapCtrl.stop();
    final next = (_dragOffset + dy).clamp(0.0, 600.0);
    if (next != _dragOffset) {
      setState(() => _dragOffset = next);
    }
  }

  void _onDragEnd(double velocityY) {
    if (!widget.canDismissByDrag || _dismissing) {
      if (_dragOffset > 0) _snapBack();
      return;
    }
    if (_dragOffset > 84.0 || (velocityY > 520.0 && _dragOffset > 18.0)) {
      _dismissing = true;
      HapticFeedback.selectionClick();
      Navigator.of(context).maybePop().then((popped) {
        if (!mounted) return;
        if (!popped) {
          _dismissing = false;
          _snapBack();
        }
      });
    } else if (_dragOffset > 0) {
      _snapBack();
    }
  }

  void _snapBack() {
    _snapStartOffset = _dragOffset;
    _snapCtrl.forward(from: 0.0);
  }

  bool _handleScrollNotification(ScrollNotification n) {
    if (!widget.canDismissByDrag || _dismissing) return false;
    if (n.metrics.axis != Axis.vertical) return false;
    if (n is OverscrollNotification && n.overscroll < 0 && n.metrics.pixels <= 0.5) {
      _onDragDelta(-n.overscroll);
    } else if (n is ScrollUpdateNotification && _dragOffset > 0 && n.dragDetails != null) {
      final dy = n.dragDetails!.delta.dy;
      if (dy > 0 || _dragOffset > 0) {
        _onDragDelta(dy);
      }
    } else if (n is ScrollEndNotification && _dragOffset > 0) {
      _onDragEnd(n.dragDetails?.primaryVelocity ?? 0.0);
    }
    return false;
  }

  @override
  Widget build(BuildContext context) {
    final innerRadius = math.max(12.0, widget.topRadius - 3.0);
    return Transform.translate(
      offset: Offset(0, _dragOffset),
      child: GestureDetector(
        behavior: HitTestBehavior.translucent,
        onVerticalDragUpdate: widget.canDismissByDrag
            ? (details) => _onDragDelta(details.delta.dy)
            : null,
        onVerticalDragEnd: widget.canDismissByDrag
            ? (details) => _onDragEnd(details.primaryVelocity ?? 0.0)
            : null,
        onVerticalDragCancel: () {
          if (_dragOffset > 0) _snapBack();
        },
        child: NotificationListener<ScrollNotification>(
          onNotification: _handleScrollNotification,
          child: Container(
            constraints: widget.maxHeightFactor == null
                ? null
                : BoxConstraints(
                    maxHeight: MediaQuery.of(context).size.height * widget.maxHeightFactor!,
                  ),
            child: ClipRRect(
              borderRadius: BorderRadius.vertical(top: Radius.circular(widget.topRadius)),
              child: CustomPaint(
                foregroundPainter: _SheetDoubleBezelRimPainter(
                  outerRadius: widget.topRadius,
                  innerRadius: innerRadius,
                  inset: 3.0,
                ),
                child: Container(
                  color: SolisColors.surfaceShell,
                  padding: const EdgeInsets.fromLTRB(3, 3, 3, 0),
                  child: ClipRRect(
                    borderRadius: BorderRadius.vertical(top: Radius.circular(innerRadius)),
                    child: ColoredBox(
                      color: SolisColors.surface,
                      child: SafeArea(
                        top: false,
                        child: Padding(
                          padding: widget.padding,
                          child: widget.child,
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _SheetDoubleBezelRimPainter extends CustomPainter {
  const _SheetDoubleBezelRimPainter({
    required this.outerRadius,
    required this.innerRadius,
    required this.inset,
  });

  final double outerRadius;
  final double innerRadius;
  final double inset;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.clipRect(Offset.zero & size);

    // Extend bottom by +12px below clipRect so top-left & top-right corners draw as
    // continuous circular RRect arcs with zero bottom edge line.
    final outerRRect = RRect.fromRectAndCorners(
      Rect.fromLTWH(0.5, 0.5, size.width - 1.0, size.height + 12.0),
      topLeft: Radius.circular(math.max(0, outerRadius - 0.5)),
      topRight: Radius.circular(math.max(0, outerRadius - 0.5)),
    );
    canvas.drawRRect(
      outerRRect,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.0
        ..color = SolisColors.borderStrong,
    );

    final innerRRect = RRect.fromRectAndCorners(
      Rect.fromLTWH(
        inset + 0.4,
        inset + 0.4,
        size.width - (inset + 0.4) * 2,
        size.height + 12.0,
      ),
      topLeft: Radius.circular(math.max(0, innerRadius - 0.4)),
      topRight: Radius.circular(math.max(0, innerRadius - 0.4)),
    );
    canvas.drawRRect(
      innerRRect,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 0.8
        ..color = const Color(0x12FFFFFF),
    );

    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _SheetDoubleBezelRimPainter oldDelegate) =>
      oldDelegate.outerRadius != outerRadius ||
      oldDelegate.innerRadius != innerRadius ||
      oldDelegate.inset != inset;
}

/// Authentic iOS Cupertino horizontal parallax push transition with smooth curve.
class SolisPageTransitions {
  static CustomTransitionPage<void> slideFade({
    required LocalKey key,
    required Widget child,
  }) {
    return CustomTransitionPage<void>(
      key: key,
      transitionDuration: const Duration(milliseconds: 300),
      reverseTransitionDuration: const Duration(milliseconds: 260),
      child: child,
      transitionsBuilder: (context, animation, secondaryAnimation, child) {
        return CupertinoPageTransition(
          primaryRouteAnimation: animation,
          secondaryRouteAnimation: secondaryAnimation,
          linearTransition: false,
          child: child,
        );
      },
    );
  }
}
