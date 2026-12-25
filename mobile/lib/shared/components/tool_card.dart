import 'package:material_ui/material_ui.dart';

import '../../app/theme/app_theme.dart';
import '../../domain/models/tool.dart';
import 'app_card.dart';

class ToolCard extends StatelessWidget {
  final PdfTool tool;
  final VoidCallback? onTap;

  const ToolCard({super.key, required this.tool, this.onTap});

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return AppCard(
      onTap: onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                tool.categoryLabel.toUpperCase(),
                style: AppTypography.caption.copyWith(
                  fontWeight: FontWeight.w600,
                  color: isDark
                      ? AppColors.textMutedDark
                      : AppColors.textSecondaryLight,
                  letterSpacing: 0.5,
                ),
              ),
              if (tool.status != ToolStatus.available)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: AppSpacing.sm,
                    vertical: AppSpacing.xxs,
                  ),
                  decoration: BoxDecoration(
                    color: isDark
                        ? AppColors.stateWarning.withAlpha(50)
                        : AppColors.stateWarning.withAlpha(30),
                    borderRadius: AppRadius.radiusSm,
                    border: Border.all(
                      color: AppColors.stateWarning.withAlpha(100),
                      width: 1,
                    ),
                  ),
                  child: Text(
                    tool.websiteOnly
                        ? 'Website Only'
                        : tool.status == ToolStatus.inDevelopment
                        ? 'In Development'
                        : 'Planned',
                    style: AppTypography.caption.copyWith(
                      fontSize: 10,
                      fontWeight: FontWeight.w600,
                      color: AppColors.stateWarning,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: AppSpacing.xs),
          Text(
            tool.displayName,
            style: AppTypography.h3.copyWith(
              color: isDark
                  ? AppColors.textPrimaryDark
                  : AppColors.textPrimaryLight,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: AppSpacing.xs),
          Text(
            tool.description,
            style: AppTypography.body.copyWith(
              color: isDark
                  ? AppColors.textSecondaryDark
                  : AppColors.textSecondaryLight,
              fontSize: 13,
            ),
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
          ),
          const SizedBox(height: AppSpacing.sm),
          Wrap(
            spacing: AppSpacing.xs,
            runSpacing: AppSpacing.xs,
            children: [
              if (tool.isOfflineSupported)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: AppSpacing.xs + AppSpacing.xxs,
                    vertical: AppSpacing.xxs,
                  ),
                  decoration: BoxDecoration(
                    color: isDark
                        ? AppColors.stateSuccess.withAlpha(40)
                        : AppColors.stateSuccess.withAlpha(25),
                    borderRadius: AppRadius.radiusSm,
                    border: Border.all(
                      color: AppColors.stateSuccess.withAlpha(80),
                      width: 1,
                    ),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(
                        Icons.shield_outlined,
                        size: 12,
                        color: AppColors.stateSuccess,
                      ),
                      const SizedBox(width: AppSpacing.xxs),
                      Text(
                        'Offline Local',
                        style: AppTypography.caption.copyWith(
                          fontSize: 10,
                          fontWeight: FontWeight.w600,
                          color: AppColors.stateSuccess,
                        ),
                      ),
                    ],
                  ),
                ),
              if (tool.websiteOnly || tool.requiresNetwork)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: AppSpacing.xs + AppSpacing.xxs,
                    vertical: AppSpacing.xxs,
                  ),
                  decoration: BoxDecoration(
                    color: isDark
                        ? AppColors.stateInfo.withAlpha(40)
                        : AppColors.stateInfo.withAlpha(25),
                    borderRadius: AppRadius.radiusSm,
                    border: Border.all(
                      color: AppColors.stateInfo.withAlpha(80),
                      width: 1,
                    ),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(
                        Icons.cloud_outlined,
                        size: 12,
                        color: AppColors.stateInfo,
                      ),
                      const SizedBox(width: AppSpacing.xxs),
                      Text(
                        'Cloud Service',
                        style: AppTypography.caption.copyWith(
                          fontSize: 10,
                          fontWeight: FontWeight.w600,
                          color: AppColors.stateInfo,
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}
