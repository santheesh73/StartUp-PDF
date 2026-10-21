import 'package:flutter/material.dart';
import '../../app/theme/app_theme.dart';

enum JobStatusType {
  queued,
  processing,
  succeeded,
  failed,
  cancelled,
  expired,
}

class StatusBadge extends StatelessWidget {
  final JobStatusType status;
  final String? label;
  final IconData? icon;

  const StatusBadge({
    super.key,
    required this.status,
    this.label,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    Color bg;
    Color fg;
    String defaultLabel;
    IconData defaultIcon;

    switch (status) {
      case JobStatusType.queued:
        bg = Colors.grey.shade100;
        fg = Colors.grey.shade700;
        defaultLabel = 'Queued';
        defaultIcon = Icons.hourglass_top_outlined;
        break;
      case JobStatusType.processing:
        bg = AppColors.primary.withAlpha(25);
        fg = AppColors.primary;
        defaultLabel = 'Processing';
        defaultIcon = Icons.sync;
        break;
      case JobStatusType.succeeded:
        bg = AppColors.stateSuccess.withAlpha(30);
        fg = AppColors.stateSuccess;
        defaultLabel = 'Succeeded';
        defaultIcon = Icons.check_circle_outline;
        break;
      case JobStatusType.failed:
        bg = AppColors.stateError.withAlpha(30);
        fg = AppColors.stateError;
        defaultLabel = 'Failed';
        defaultIcon = Icons.error_outline;
        break;
      case JobStatusType.cancelled:
        bg = Colors.grey.shade200;
        fg = Colors.grey.shade600;
        defaultLabel = 'Cancelled';
        defaultIcon = Icons.cancel_outlined;
        break;
      case JobStatusType.expired:
        bg = AppColors.stateWarning.withAlpha(30);
        fg = AppColors.stateWarning;
        defaultLabel = 'Expired';
        defaultIcon = Icons.alarm_off_outlined;
        break;
    }

    final finalLabel = label ?? defaultLabel;
    final finalIcon = icon ?? defaultIcon;

    return Container(
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.sm, vertical: AppSpacing.xs),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AppRadius.full),
        border: Border.all(color: fg.withAlpha(60), width: 1),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(finalIcon, size: 14, color: fg),
          const SizedBox(width: AppSpacing.xs),
          Text(
            finalLabel,
            style: AppTypography.caption.copyWith(
              color: fg,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}
