import 'package:material_ui/material_ui.dart';

import '../../app/theme/app_theme.dart';

class AppCard extends StatelessWidget {
  final Widget child;
  final String? title;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;
  final Color? backgroundColor;

  const AppCard({
    super.key,
    required this.child,
    this.title,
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
    final bg =
        backgroundColor ??
        (isDark ? AppColors.surfaceDark : AppColors.elevatedLight);

    Widget content = child;
    if (title != null) {
      content = Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            title!,
            style: AppTypography.h3.copyWith(
              color: isDark
                  ? AppColors.textPrimaryDark
                  : AppColors.textPrimaryLight,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          child,
        ],
      );
    }

    final cardContent = Container(
      decoration: BoxDecoration(
        color: bg,
        borderRadius: AppRadius.radiusLg,
        border: Border.fromBorderSide(border),
      ),
      padding: padding,
      child: Material(type: MaterialType.transparency, child: content),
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
