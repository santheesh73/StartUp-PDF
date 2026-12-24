import 'package:material_ui/material_ui.dart';

import '../../app/theme/app_theme.dart';
import '../../domain/models/tool.dart';

class CategoryPills extends StatelessWidget {
  final ToolCategory? selectedCategory;
  final ValueChanged<ToolCategory?> onCategorySelected;

  const CategoryPills({
    super.key,
    required this.selectedCategory,
    required this.onCategorySelected,
  });

  static const List<ToolCategory> categories = [
    ToolCategory.organize,
    ToolCategory.optimize,
    ToolCategory.convertToPdf,
    ToolCategory.convertFromPdf,
    ToolCategory.edit,
    ToolCategory.security,
    ToolCategory.scan,
    ToolCategory.ai,
  ];

  String _labelForCategory(ToolCategory? cat) {
    if (cat == null) return 'All Tools';
    switch (cat) {
      case ToolCategory.organize:
        return 'Organize';
      case ToolCategory.optimize:
        return 'Optimize';
      case ToolCategory.convertToPdf:
        return 'Convert to PDF';
      case ToolCategory.convertFromPdf:
        return 'Convert from PDF';
      case ToolCategory.edit:
        return 'Edit';
      case ToolCategory.security:
        return 'Security';
      case ToolCategory.scan:
        return 'Scan & OCR';
      case ToolCategory.ai:
      case ToolCategory.intelligence:
        return 'AI & Language';
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
      child: Row(
        children: [
          _buildChip(
            context,
            label: 'All Tools',
            isSelected: selectedCategory == null,
            onTap: () => onCategorySelected(null),
            isDark: isDark,
          ),
          ...categories.map((cat) {
            return Padding(
              padding: const EdgeInsets.only(left: AppSpacing.sm),
              child: _buildChip(
                context,
                label: _labelForCategory(cat),
                isSelected: selectedCategory == cat,
                onTap: () => onCategorySelected(cat),
                isDark: isDark,
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildChip(
    BuildContext context, {
    required String label,
    required bool isSelected,
    required VoidCallback onTap,
    required bool isDark,
  }) {
    Color bg;
    Color fg;
    BorderSide border;

    if (isSelected) {
      bg = isDark ? AppColors.textPrimaryDark : AppColors.textPrimaryLight;
      fg = isDark ? AppColors.canvasDark : Colors.white;
      border = BorderSide.none;
    } else {
      bg = isDark ? AppColors.surfaceDark : AppColors.canvasLight;
      fg = isDark ? AppColors.textSecondaryDark : AppColors.textSecondaryLight;
      border = BorderSide(
        color: isDark
            ? AppColors.borderSubtleDark
            : AppColors.borderSubtleLight,
      );
    }

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(AppRadius.full),
      child: Container(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.md,
          vertical: AppSpacing.xs + AppSpacing.xxs,
        ),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(AppRadius.full),
          border: Border.fromBorderSide(border),
        ),
        child: Text(
          label,
          style: AppTypography.caption.copyWith(
            fontWeight: FontWeight.w600,
            color: fg,
          ),
        ),
      ),
    );
  }
}
