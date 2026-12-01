import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// SOLIS Machined Obsidian & Tactical Telemetry palette:
/// - Calibrated off-black obsidian (`#09090B`) instead of sterile pure `#000000`
/// - Double-Bezel (`Doppelrand`) `#111216` outer tray + `#17181E` inner core
/// - Unified cool-titanium gray family (`#9498A4` / `#646876`)
/// - Single signature accent (`#F0442C` Signal Vermilion) + restrained semantic status
class SolisColors {
  // Obsidian & Machined Titanium Surfaces
  static const Color canvasBlack = Color(0xFF09090B);
  static const Color surfaceShell = Color(0xFF111216);
  static const Color surface = Color(0xFF17181E);
  static const Color surfaceElevated = Color(0xFF20222A);
  static const Color surfaceHighest = Color(0xFF2C2F3A);
  static const Color separator = Color(0xFF252833);
  static const Color border = Color(0xFF232630);
  static const Color borderStrong = Color(0xFF323644);
  static const Color specularTop = Color(0x14FFFFFF);

  // Surface compatibility aliases
  static const Color glassFill = surface;
  static const Color glassElevated = surfaceElevated;
  static const Color glassBorder = border;
  static const Color glassSpecularTop = borderStrong;
  static const Color glassHighlight = Color(0x0DFFFFFF);

  // Signature Hardware Accent (Calibrated Signal Vermilion <80% scream)
  static const Color vermilion = Color(0xFFF0442C);
  static const Color vermilionBright = Color(0xFFFF5A43);
  static const Color vermilionGlow = Color(0x2EF0442C);
  static const Color vermilionSoft = Color(0x1CF0442C);
  static const Color selectionSurface = Color(0xFF351916);

  // Restrained Semantic & Cohesive Steel Accents (eliminates rainbow iOS icon soup)
  static const Color signalEmerald = Color(0xFF28C780);
  static const Color signalCrimson = Color(0xFFE5484D);
  static const Color signalAmber = Color(0xFFE09F3E);
  static const Color steelBlue = Color(0xFF7B93B6);
  static const Color steelIce = Color(0xFF94A8BE);
  static const Color steelSlate = Color(0xFF81889E);

  // Legacy token aliases mapped to cohesive non-screaming palette
  static const Color appleGreen = signalEmerald;
  static const Color appleRed = signalCrimson;
  static const Color appleOrange = signalAmber;
  static const Color appleBlue = steelBlue;
  static const Color appleCyan = steelIce;
  static const Color appleIndigo = steelSlate;
  static const Color appleSky = steelIce;

  // Unified Cool-Zinc Ink Hierarchy
  static const Color inkPrimary = Color(0xFFF4F5F7);
  static const Color inkSecondary = Color(0xFF9498A4);
  static const Color inkMuted = Color(0xFF646876);

  static const Color shieldEmerald = signalEmerald;
  static const Color shieldEmeraldSoft = Color(0x1F28C780);
  static const Color amberWarn = signalAmber;
  static const Color indigoAura = steelSlate;
  static const Color cyanAccent = steelIce;
}

class SolisTheme {
  static const String fontFamily = 'PlusJakartaSans';
  static const String monoFamily = 'JetBrainsMono';

  /// Precision tabular monospace style for telemetry numbers, hex IDs, MACs, and rates.
  static TextStyle mono({
    double size = 13,
    FontWeight weight = FontWeight.w600,
    Color color = SolisColors.inkPrimary,
    double letterSpacing = -0.2,
    double? height,
  }) {
    return TextStyle(
      fontFamily: monoFamily,
      fontSize: size,
      fontWeight: weight,
      color: color,
      letterSpacing: letterSpacing,
      height: height,
      fontFeatures: const [FontFeature.tabularFigures()],
    );
  }

  static ThemeData build() {
    const scheme = ColorScheme.dark(
      surface: SolisColors.canvasBlack,
      onSurface: SolisColors.inkPrimary,
      surfaceContainerHighest: SolisColors.surfaceElevated,
      primary: SolisColors.vermilion,
      onPrimary: Colors.white,
      primaryContainer: SolisColors.selectionSurface,
      onPrimaryContainer: Colors.white,
      secondary: SolisColors.vermilion,
      onSecondary: Colors.white,
      secondaryContainer: SolisColors.selectionSurface,
      onSecondaryContainer: Colors.white,
      error: SolisColors.signalCrimson,
      onError: Colors.white,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      fontFamily: fontFamily,
      colorScheme: scheme,
      scaffoldBackgroundColor: SolisColors.canvasBlack,
      canvasColor: SolisColors.canvasBlack,
      splashFactory: NoSplash.splashFactory,
      highlightColor: const Color(0x12FFFFFF),
      cupertinoOverrideTheme: const CupertinoThemeData(
        brightness: Brightness.dark,
        primaryColor: SolisColors.vermilion,
        scaffoldBackgroundColor: SolisColors.canvasBlack,
        barBackgroundColor: Color(0xD90E0F13),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: SolisColors.canvasBlack,
        foregroundColor: SolisColors.inkPrimary,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        systemOverlayStyle: SystemUiOverlayStyle(
          statusBarColor: Colors.transparent,
          statusBarIconBrightness: Brightness.light,
          systemNavigationBarColor: SolisColors.canvasBlack,
          systemNavigationBarIconBrightness: Brightness.light,
        ),
        titleTextStyle: TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkPrimary,
          fontSize: 21,
          fontWeight: FontWeight.w700,
          letterSpacing: -0.55,
        ),
      ),
      textTheme: const TextTheme(
        headlineLarge: TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkPrimary,
          fontSize: 33,
          fontWeight: FontWeight.w800,
          letterSpacing: -1.05,
          height: 1.08,
        ),
        headlineMedium: TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkPrimary,
          fontSize: 29,
          fontWeight: FontWeight.w700,
          letterSpacing: -0.9,
          height: 1.12,
        ),
        titleLarge: TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkPrimary,
          fontSize: 19,
          fontWeight: FontWeight.w700,
          letterSpacing: -0.45,
        ),
        titleMedium: TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkPrimary,
          fontSize: 15.5,
          fontWeight: FontWeight.w600,
          letterSpacing: -0.25,
        ),
        bodyMedium: TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkPrimary,
          fontSize: 14.5,
          height: 1.45,
          letterSpacing: -0.1,
        ),
        bodySmall: TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkSecondary,
          fontSize: 12.5,
          height: 1.42,
        ),
        labelMedium: TextStyle(
          fontFamily: monoFamily,
          color: SolisColors.inkSecondary,
          fontSize: 11.5,
          fontWeight: FontWeight.w600,
          letterSpacing: 0.3,
        ),
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.all(SolisColors.inkPrimary),
        trackColor: WidgetStateProperty.resolveWith((states) {
          if (states.contains(WidgetState.selected)) return SolisColors.vermilion;
          return SolisColors.surfaceHighest;
        }),
        trackOutlineColor: WidgetStateProperty.all(Colors.transparent),
      ),
      sliderTheme: const SliderThemeData(
        activeTrackColor: SolisColors.vermilion,
        inactiveTrackColor: SolisColors.surfaceHighest,
        thumbColor: SolisColors.inkPrimary,
        overlayColor: SolisColors.vermilionSoft,
        trackHeight: 4,
        thumbShape: RoundSliderThumbShape(enabledThumbRadius: 8.5, elevation: 2),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: SolisColors.surfaceElevated,
        selectedColor: SolisColors.selectionSurface,
        secondarySelectedColor: SolisColors.selectionSurface,
        disabledColor: SolisColors.surfaceShell,
        checkmarkColor: Colors.white,
        deleteIconColor: SolisColors.inkSecondary,
        surfaceTintColor: Colors.transparent,
        shadowColor: Colors.transparent,
        selectedShadowColor: Colors.transparent,
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
        side: WidgetStateBorderSide.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return const BorderSide(color: SolisColors.vermilion, width: 1.25);
          }
          return const BorderSide(color: SolisColors.borderStrong, width: 1.0);
        }),
        labelStyle: WidgetStateTextStyle.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return const TextStyle(
              fontFamily: fontFamily,
              color: Colors.white,
              fontSize: 12.5,
              fontWeight: FontWeight.w700,
              letterSpacing: -0.15,
            );
          }
          if (states.contains(WidgetState.disabled)) {
            return const TextStyle(
              fontFamily: fontFamily,
              color: SolisColors.inkMuted,
              fontSize: 12.5,
              fontWeight: FontWeight.w500,
            );
          }
          return const TextStyle(
            fontFamily: fontFamily,
            color: SolisColors.inkSecondary,
            fontSize: 12.5,
            fontWeight: FontWeight.w500,
            letterSpacing: -0.1,
          );
        }),
        secondaryLabelStyle: const TextStyle(
          fontFamily: fontFamily,
          color: Colors.white,
          fontSize: 12.5,
          fontWeight: FontWeight.w700,
        ),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: ButtonStyle(
          backgroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) {
              return SolisColors.selectionSurface;
            }
            return SolisColors.surfaceElevated;
          }),
          foregroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) {
              return Colors.white;
            }
            return SolisColors.inkSecondary;
          }),
          side: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) {
              return const BorderSide(color: SolisColors.vermilion, width: 1.2);
            }
            return const BorderSide(color: SolisColors.borderStrong, width: 1.0);
          }),
          textStyle: WidgetStateProperty.resolveWith((states) {
            return TextStyle(
              fontFamily: fontFamily,
              fontSize: 12.5,
              fontWeight: states.contains(WidgetState.selected)
                  ? FontWeight.w700
                  : FontWeight.w500,
            );
          }),
        ),
      ),
      timePickerTheme: TimePickerThemeData(
        backgroundColor: SolisColors.surface,
        hourMinuteColor: WidgetStateColor.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return SolisColors.selectionSurface;
          }
          return SolisColors.surfaceElevated;
        }),
        hourMinuteTextColor: WidgetStateColor.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return Colors.white;
          }
          return SolisColors.inkSecondary;
        }),
        dayPeriodColor: WidgetStateColor.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return SolisColors.selectionSurface;
          }
          return SolisColors.surfaceElevated;
        }),
        dayPeriodTextColor: WidgetStateColor.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return Colors.white;
          }
          return SolisColors.inkSecondary;
        }),
        dialBackgroundColor: SolisColors.surfaceElevated,
        dialHandColor: SolisColors.vermilion,
        dialTextColor: WidgetStateColor.resolveWith((states) {
          if (states.contains(WidgetState.selected)) {
            return Colors.white;
          }
          return SolisColors.inkPrimary;
        }),
        entryModeIconColor: SolisColors.inkSecondary,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
          side: const BorderSide(color: SolisColors.borderStrong),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: SolisColors.inkPrimary,
          side: const BorderSide(color: SolisColors.borderStrong, width: 1),
          backgroundColor: SolisColors.surfaceElevated,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
          textStyle: const TextStyle(
            fontFamily: fontFamily,
            fontWeight: FontWeight.w600,
            fontSize: 13.5,
          ),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: SolisColors.vermilion,
          foregroundColor: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
          textStyle: const TextStyle(
            fontFamily: fontFamily,
            fontWeight: FontWeight.w700,
            fontSize: 14.5,
          ),
        ),
      ),
      bottomSheetTheme: const BottomSheetThemeData(
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
        shadowColor: Colors.transparent,
        elevation: 0,
        modalElevation: 0,
        modalBarrierColor: Color(0xB8040406),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: SolisColors.separator,
        thickness: 0.75,
        space: 0.75,
      ),
      snackBarTheme: SnackBarThemeData(
        backgroundColor: SolisColors.surfaceElevated,
        contentTextStyle: const TextStyle(
          fontFamily: fontFamily,
          color: SolisColors.inkPrimary,
          fontSize: 13.5,
        ),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: SolisColors.borderStrong, width: 0.75),
        ),
        behavior: SnackBarBehavior.floating,
      ),
    );
  }
}
