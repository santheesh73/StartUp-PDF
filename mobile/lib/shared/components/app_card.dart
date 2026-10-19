import 'package:flutter/material.dart';
import '../../app/theme/app_theme.dart';

class AppCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;
  final Color? backgroundColor;

  const AppCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(AppSpacing.md),
    this.onTap,
    this.backgroundColor,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final border = BorderSide(
      color: isDark ? AppColors.borderSubtleDark : AppColors.borderSubtleLight,
      width: 1,
    );
    final bg = backgroundColor ??
        (isDark ? AppColors.surfaceDark : AppColors.elevatedLight);

    final cardContent = Container(
      decoration: BoxDecoration(
        color: bg,
        borderRadius: AppRadius.radiusLg,
        border: Border.fromBorderSide(border),
      ),
      padding: padding,
      child: child,
    );

    if (onTap != null) {
      return InkWell(
        onTap: onTap,
        borderRadius: AppRadius.radiusLg,
        child: cardContent,
      );
    }

    return cardContent;
  }
}
