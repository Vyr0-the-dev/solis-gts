import 'dart:ui' as ui;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';

import '../../data/repositories/watch_repository.dart';
import 'solis_theme.dart';

/// Detached Floating Machined Island Dock:
/// GPU-safe `BackdropFilter` strictly isolated to the sticky bottom capsule,
/// Double-Bezel obsidian rim, gliding active capsule indicator, and Vermilion LED dot.
class SolisNavigationShell extends StatefulWidget {
  const SolisNavigationShell({
    super.key,
    required this.navigationShell,
    required this.controller,
  });

  final StatefulNavigationShell navigationShell;
  final SolisWatchController controller;

  @override
  State<SolisNavigationShell> createState() => _SolisNavigationShellState();
}

class _SolisNavigationShellState extends State<SolisNavigationShell>
    with SingleTickerProviderStateMixin {
  late final AnimationController _branchFade;
  int _lastIndex = 0;

  @override
  void initState() {
    super.initState();
    _lastIndex = widget.navigationShell.currentIndex;
    _branchFade = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 220),
      value: 1.0,
    );
  }

  @override
  void didUpdateWidget(covariant SolisNavigationShell oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.navigationShell.currentIndex != _lastIndex) {
      _lastIndex = widget.navigationShell.currentIndex;
      _branchFade.forward(from: 0.0);
    }
  }

  @override
  void dispose() {
    _branchFade.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final s = widget.controller.s;
        final items = [
          (CupertinoIcons.compass, CupertinoIcons.compass_fill, s.navHome),
          (CupertinoIcons.square_grid_2x2, CupertinoIcons.square_grid_2x2_fill, s.navWatchfaces),
          (CupertinoIcons.waveform_path_ecg, CupertinoIcons.waveform_path_ecg, s.navHealth),
          (CupertinoIcons.bell, CupertinoIcons.bell_fill, s.navNotify),
          (CupertinoIcons.slider_horizontal_3, CupertinoIcons.slider_horizontal_3, s.navWatch),
        ];

        final activeIdx = widget.navigationShell.currentIndex.clamp(0, items.length - 1);
        final alignmentX = items.length <= 1
            ? 0.0
            : -1.0 + (2.0 * activeIdx / (items.length - 1));

        return PopScope(
          canPop: activeIdx == 0,
          onPopInvokedWithResult: (didPop, _) {
            if (!didPop && activeIdx != 0) {
              HapticFeedback.selectionClick();
              _branchFade.forward(from: 0.0);
              widget.navigationShell.goBranch(0);
            }
          },
          child: Scaffold(
          backgroundColor: SolisColors.canvasBlack,
          extendBody: true,
          body: AnimatedBuilder(
            animation: _branchFade,
            child: widget.navigationShell,
            builder: (context, child) {
              final t = Curves.easeOutCubic.transform(_branchFade.value);
              return Opacity(
                opacity: 0.82 + 0.18 * t,
                child: Transform.translate(
                  offset: Offset(0, (1.0 - t) * 6.0),
                  child: child,
                ),
              );
            },
          ),
          bottomNavigationBar: SafeArea(
            top: false,
            minimum: const EdgeInsets.fromLTRB(14, 0, 14, 10),
            child: Container(
              padding: const EdgeInsets.all(3.0),
              decoration: BoxDecoration(
                color: const Color(0xD80D0E12),
                borderRadius: BorderRadius.circular(28),
                border: Border.all(color: SolisColors.borderStrong, width: 0.9),
                boxShadow: const [
                  BoxShadow(
                    color: Color(0x80000000),
                    blurRadius: 24,
                    offset: Offset(0, 10),
                  ),
                ],
              ),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(25),
                child: BackdropFilter(
                  filter: ui.ImageFilter.blur(sigmaX: 24, sigmaY: 24),
                  child: Container(
                    height: 58,
                    padding: const EdgeInsets.all(3.5),
                    decoration: BoxDecoration(
                      color: const Color(0xCC15171D),
                      borderRadius: BorderRadius.circular(25),
                      border: Border.all(color: const Color(0x10FFFFFF), width: 0.75),
                    ),
                    child: LayoutBuilder(
                      builder: (context, constraints) {
                        final pillW = constraints.maxWidth / items.length;
                        return Stack(
                          children: [
                            AnimatedAlign(
                              alignment: Alignment(alignmentX, 0),
                              duration: const Duration(milliseconds: 260),
                              curve: Curves.easeOutCubic,
                              child: Container(
                                width: pillW,
                                height: double.infinity,
                                decoration: BoxDecoration(
                                  color: SolisColors.surfaceElevated,
                                  borderRadius: BorderRadius.circular(21),
                                  border: Border.all(
                                    color: SolisColors.borderStrong,
                                    width: 0.75,
                                  ),
                                ),
                              ),
                            ),
                            Row(
                              children: List.generate(items.length, (index) {
                                final selected = activeIdx == index;
                                final (outlineIcon, filledIcon, label) = items[index];
                                final tint = selected
                                    ? SolisColors.inkPrimary
                                    : SolisColors.inkSecondary;

                                return Expanded(
                                  child: GestureDetector(
                                    behavior: HitTestBehavior.opaque,
                                    onTap: () {
                                      HapticFeedback.selectionClick();
                                      if (index != activeIdx) {
                                        _branchFade.forward(from: 0.0);
                                      }
                                      widget.navigationShell.goBranch(
                                        index,
                                        initialLocation: index == activeIdx,
                                      );
                                    },
                                    child: Column(
                                      mainAxisAlignment: MainAxisAlignment.center,
                                      children: [
                                        Row(
                                          mainAxisSize: MainAxisSize.min,
                                          children: [
                                            AnimatedScale(
                                              scale: selected ? 1.05 : 1.0,
                                              duration: const Duration(milliseconds: 180),
                                              curve: Curves.easeOutCubic,
                                              child: Icon(
                                                selected ? filledIcon : outlineIcon,
                                                size: 19.5,
                                                color: selected
                                                    ? SolisColors.vermilion
                                                    : tint,
                                              ),
                                            ),
                                          ],
                                        ),
                                        const SizedBox(height: 3),
                                        Text(
                                          label,
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                          style: TextStyle(
                                            fontSize: 10,
                                            fontWeight: selected
                                                ? FontWeight.w700
                                                : FontWeight.w500,
                                            letterSpacing: -0.15,
                                            color: tint,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                );
                              }),
                            ),
                          ],
                        );
                      },
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
        );
      },
    );
  }
}
