import 'package:flutter/material.dart';

/// Centralized design tokens and palette definitions for Startup-PDF Mobile.
class AppColors {
  // Brand Primary Accent
  static const Color primary = Color(0xFFDC2626); // Crimson Red
  static const Color primaryHover = Color(0xFFB91C1C);
  static const Color primaryLight = Color(0xFFEF4444);

  // Canvas & Surface Grayscale
  static const Color canvasLight = Color(0xFFFFFFFF);
  static const Color canvasDark = Color(0xFF09090B);

  static const Color surfaceLight = Color(0xFFF4F4F5);
  static const Color surfaceDark = Color(0xFF18181B);

  static const Color elevatedLight = Color(0xFFFFFFFF);
  static const Color elevatedDark = Color(0xFF27272A);

  // Borders & Dividers
  static const Color borderSubtleLight = Color(0xFFE4E4E7);
  static const Color borderSubtleDark = Color(0xFF27272A);

  static const Color borderStrongLight = Color(0xFFA1A1AA);
  static const Color borderStrongDark = Color(0xFF52525B);

  // Neutral grays
  static const Color neutral300 = Color(0xFFD4D4D8);
  static const Color neutral500 = Color(0xFF71717A);

  // Typography Colors
  static const Color textPrimaryLight = Color(0xFF09090B);
  static const Color textPrimaryDark = Color(0xFFFAFAFA);

  static const Color textSecondaryLight = Color(0xFF71717A);
  static const Color textSecondaryDark = Color(0xFFA1A1AA);

  static const Color textMutedLight = Color(0xFFA1A1AA);
  static const Color textMutedDark = Color(0xFF71717A);

  // Semantic Status Colors
  static const Color stateSuccess = Color(0xFF16A34A);
  static const Color stateSuccessLight = Color(0xFF22C55E);

  static const Color stateWarning = Color(0xFFD97706);
  static const Color stateWarningLight = Color(0xFFF59E0B);

  static const Color stateError = Color(0xFFDC2626);
  static const Color stateErrorLight = Color(0xFFEF4444);

  static const Color stateInfo = Color(0xFF2563EB);
  static const Color stateInfoLight = Color(0xFF3B82F6);

  // Aliases for component convenience
  static const Color error = stateError;
  static const Color success = stateSuccess;
  static const Color warning = stateWarning;
  static const Color neutral700 = Color(0xFF616161);
  static const Color neutral900 = Color(0xFF212121);
}

/// Standardized Spacing Scale
class AppSpacing {
  static const double xxs = 2.0;
  static const double xs = 4.0;
  static const double sm = 8.0;
  static const double md = 16.0;
  static const double lg = 24.0;
  static const double xl = 32.0;
  static const double xxl = 48.0;
}

/// Standardized Border Radius Scale
class AppRadius {
  static const double sm = 4.0;
  static const double md = 8.0;
  static const double lg = 12.0;
  static const double xl = 16.0;
  static const double full = 9999.0;

  static const BorderRadius radiusSm = BorderRadius.all(Radius.circular(sm));
  static const BorderRadius radiusMd = BorderRadius.all(Radius.circular(md));
  static const BorderRadius radiusLg = BorderRadius.all(Radius.circular(lg));
  static const BorderRadius radiusXl = BorderRadius.all(Radius.circular(xl));
}

/// Standardized Typography Theme
class AppTypography {
  static const TextStyle display = TextStyle(
    fontSize: 32.0,
    fontWeight: FontWeight.bold,
    height: 1.2,
    letterSpacing: -0.5,
  );

  static const TextStyle h1 = TextStyle(
    fontSize: 24.0,
    fontWeight: FontWeight.w600,
    height: 1.3,
    letterSpacing: -0.3,
  );

  static const TextStyle h2 = TextStyle(
    fontSize: 20.0,
    fontWeight: FontWeight.w600,
    height: 1.4,
  );

  static const TextStyle h3 = TextStyle(
    fontSize: 16.0,
    fontWeight: FontWeight.w500,
    height: 1.4,
  );

  static const TextStyle body = TextStyle(
    fontSize: 14.0,
    fontWeight: FontWeight.normal,
    height: 1.5,
  );

  static const TextStyle caption = TextStyle(
    fontSize: 12.0,
    fontWeight: FontWeight.normal,
    height: 1.4,
  );

  static const TextStyle mono = TextStyle(
    fontFamily: 'monospace',
    fontSize: 13.0,
    fontWeight: FontWeight.normal,
    height: 1.5,
  );
}

/// Application Themes integrating Design System Tokens
class AppTheme {
  // Backward compatibility aliases
  static const Color primaryColor = AppColors.primary;
  static const Color primaryDark = AppColors.primaryLight;
  static const Color surfaceLight = AppColors.surfaceLight;
  static const Color surfaceDark = AppColors.surfaceDark;

  static ThemeData get lightTheme {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      colorScheme: ColorScheme.fromSeed(
        seedColor: AppColors.primary,
        brightness: Brightness.light,
        surface: AppColors.surfaceLight,
        primary: AppColors.primary,
        onPrimary: Colors.white,
      ),
      scaffoldBackgroundColor: AppColors.canvasLight,
      appBarTheme: const AppBarTheme(
        centerTitle: false,
        elevation: 0,
        backgroundColor: AppColors.canvasLight,
        foregroundColor: AppColors.textPrimaryLight,
        surfaceTintColor: Colors.transparent,
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: AppRadius.radiusLg,
          side: const BorderSide(color: AppColors.borderSubtleLight, width: 1),
        ),
        color: AppColors.elevatedLight,
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.primary,
          foregroundColor: Colors.white,
          minimumSize: const Size.fromHeight(48),
          shape: RoundedRectangleBorder(borderRadius: AppRadius.radiusMd),
          textStyle: AppTypography.body.copyWith(fontWeight: FontWeight.w600),
          elevation: 0,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppColors.textPrimaryLight,
          minimumSize: const Size.fromHeight(48),
          side: const BorderSide(color: AppColors.borderSubtleLight, width: 1),
          shape: RoundedRectangleBorder(borderRadius: AppRadius.radiusMd),
          textStyle: AppTypography.body.copyWith(fontWeight: FontWeight.w500),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.elevatedLight,
        border: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.borderSubtleLight),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.borderSubtleLight),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.primary, width: 2),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.stateError),
        ),
      ),
    );
  }

  static ThemeData get darkTheme {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: ColorScheme.fromSeed(
        seedColor: AppColors.primary,
        brightness: Brightness.dark,
        surface: AppColors.surfaceDark,
        primary: AppColors.primaryLight,
        onPrimary: Colors.white,
      ),
      scaffoldBackgroundColor: AppColors.canvasDark,
      appBarTheme: const AppBarTheme(
        centerTitle: false,
        elevation: 0,
        backgroundColor: AppColors.canvasDark,
        foregroundColor: AppColors.textPrimaryDark,
        surfaceTintColor: Colors.transparent,
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: AppRadius.radiusLg,
          side: const BorderSide(color: AppColors.borderSubtleDark, width: 1),
        ),
        color: AppColors.surfaceDark,
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.primary,
          foregroundColor: Colors.white,
          minimumSize: const Size.fromHeight(48),
          shape: RoundedRectangleBorder(borderRadius: AppRadius.radiusMd),
          textStyle: AppTypography.body.copyWith(fontWeight: FontWeight.w600),
          elevation: 0,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppColors.textPrimaryDark,
          minimumSize: const Size.fromHeight(48),
          side: const BorderSide(color: AppColors.borderSubtleDark, width: 1),
          shape: RoundedRectangleBorder(borderRadius: AppRadius.radiusMd),
          textStyle: AppTypography.body.copyWith(fontWeight: FontWeight.w500),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.surfaceDark,
        border: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.borderSubtleDark),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.borderSubtleDark),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.primaryLight, width: 2),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: AppRadius.radiusMd,
          borderSide: const BorderSide(color: AppColors.stateErrorLight),
        ),
      ),
    );
  }
}
