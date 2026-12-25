import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:startup_pdf_mobile/app/theme/app_theme.dart';

void main() {
  group('AppTheme and Design Tokens Tests', () {
    test('AppColors brand accent and contrast requirements', () {
      expect(AppColors.primary, equals(const Color(0xFFDC2626)));
      expect(AppColors.stateSuccess, equals(const Color(0xFF16A34A)));
      expect(AppColors.stateError, equals(const Color(0xFFDC2626)));
      expect(AppColors.stateWarning, equals(const Color(0xFFD97706)));
      expect(AppColors.stateInfo, equals(const Color(0xFF2563EB)));
    });

    test('AppSpacing scale conforms to 4pt/8pt grid standards', () {
      expect(AppSpacing.xxs, equals(2.0));
      expect(AppSpacing.xs, equals(4.0));
      expect(AppSpacing.sm, equals(8.0));
      expect(AppSpacing.md, equals(16.0));
      expect(AppSpacing.lg, equals(24.0));
      expect(AppSpacing.xl, equals(32.0));
      expect(AppSpacing.xxl, equals(48.0));
    });

    test('AppRadius tokens are correctly configured', () {
      expect(AppRadius.sm, equals(4.0));
      expect(AppRadius.md, equals(8.0));
      expect(AppRadius.lg, equals(12.0));
      expect(AppRadius.xl, equals(16.0));
    });

    test('ThemeData builds without errors for light and dark modes', () {
      final light = AppTheme.lightTheme;
      expect(light.brightness, equals(Brightness.light));
      expect(light.useMaterial3, isTrue);

      final dark = AppTheme.darkTheme;
      expect(dark.brightness, equals(Brightness.dark));
      expect(dark.useMaterial3, isTrue);
    });
  });
}
