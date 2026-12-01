import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:solis_gts/ui/core/solis_motion.dart';
import 'package:solis_gts/ui/core/solis_theme.dart';
import 'package:solis_gts/ui/core/solis_widgets.dart';

void main() {
  testWidgets('SOLIS core branding & DFU shield widgets render cleanly', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: SolisTheme.build(),
        home: const Scaffold(
          body: Column(
            children: [
              MonolithLogoMark(size: 40),
              DotMatrixDisplay(text: '84%', glow: true),
              DfuFirewallBadge(label: 'DFU Güvenlik Duvarı · Kilitli'),
              VermilionRingGauge(progress: 0.72, size: 80, child: Text('%72')),
            ],
          ),
        ),
      ),
    );

    expect(find.text('DFU Güvenlik Duvarı · Kilitli'), findsOneWidget);
    expect(find.text('%72'), findsOneWidget);
  });

  testWidgets('SOLIS motion primitives animate and respond to interactions', (tester) async {
    var selected = 0;
    var tapped = false;

    await tester.pumpWidget(
      MaterialApp(
        theme: SolisTheme.build(),
        home: StatefulBuilder(
          builder: (context, setState) {
            return Scaffold(
              body: SolisAmbientBackdrop(
                child: Column(
                  children: [
                    SolisEntrance(
                      child: SolisSegmentedControl(
                        labels: const ['Biyometri', 'Uyku + REM', 'Antrenman'],
                        selectedIndex: selected,
                        onChanged: (idx) => setState(() => selected = idx),
                      ),
                    ),
                    const SolisPulseBeacon(color: SolisColors.shieldEmerald),
                    const SolisRadarScanner(size: 96, scanning: true),
                    const SolisHeartbeatIcon(
                      icon: Icons.favorite_rounded,
                      color: SolisColors.vermilion,
                    ),
                    const SolisAnimatedNumber(value: 84, prefix: '%'),
                    SolisBouncyTap(
                      onTap: () => tapped = true,
                      child: const Text('Bouncy'),
                    ),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );

    await tester.pump(const Duration(milliseconds: 500));

    await tester.tap(find.text('Uyku + REM'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(selected, 1);

    await tester.tap(find.text('Bouncy'));
    await tester.pump(const Duration(milliseconds: 250));
    expect(tapped, isTrue);
  });

  testWidgets('Double-Bezel cards, Island CTA, and Anodized Badges fit 375px viewport with zero overflow', (tester) async {
    await tester.binding.setSurfaceSize(const Size(375, 812));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    var pressed = false;
    await tester.pumpWidget(
      MaterialApp(
        theme: SolisTheme.build(),
        home: Scaffold(
          body: ListView(
            padding: const EdgeInsets.all(18),
            children: [
              SolisGlassCard(
                accentGlow: true,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const MonolithLogoMark(size: 32, animateLed: true),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            'QCY Watch GTS · RH303LDV002985',
                            style: SolisTheme.mono(size: 12),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    SolisPrimaryButton(
                      label: 'Saate Yükle',
                      icon: Icons.north_east_rounded,
                      onPressed: () => pressed = true,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 12),
              const IosGroupedList(
                children: [
                  IosSettingsRow(
                    icon: Icons.shield_outlined,
                    iconColor: SolisColors.signalEmerald,
                    title: 'DFU Kalkanı Aktif',
                    subtitle: 'D0FF / 6287 kilitli',
                    valueText: 'MTU 247',
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );

    await tester.pump(const Duration(milliseconds: 300));
    expect(tester.takeException(), isNull);

    await tester.tap(find.text('Saate Yükle'));
    await tester.pump(const Duration(milliseconds: 200));
    expect(pressed, isTrue);
  });
}
