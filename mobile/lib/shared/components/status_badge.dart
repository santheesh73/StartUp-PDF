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

  const StatusBadge({super.key, required this.status});

  @override
  Widget build(BuildContext context) {
    Color bg;
    Color fg;
    String label;
    IconData icon;

    switch (status) {
      case JobStatusType.queued:
        bg = Colors.grey.shade100;
        fg = Colors.grey.shade700;
        label = 'Queued';
        icon = Icons.hourglass_top_outlined;
        break;
      case JobStatusType.processing:
        bg = AppColors.primary.withAlpha(25);
        fg = AppColors.primary;
        label = 'Processing';
        icon = Icons.sync;
        break;
      case JobStatusType.succeeded:
        bg = AppColors.stateSuccess.withAlpha(30);
        fg = AppColors.stateSuccess;
        label = 'Succeeded';
        icon = Icons.check_circle_outline;
        break;
      case JobStatusType.failed:
        bg = AppColors.stateError.withAlpha(30);
        fg = AppColors.stateError;
        label = 'Failed';
        icon = Icons.error_outline;
        break;
      case JobStatusType.cancelled:
        bg = Colors.grey.shade200;
        fg = Colors.grey.shade600;
        label = 'Cancelled';
        icon = Icons.cancel_outlined;
        break;
      case JobStatusType.expired:
        bg = AppColors.stateWarning.withAlpha(30);
        fg = AppColors.stateWarning;
        label = 'Expired';
        icon = Icons.alarm_off_outlined;
        break;
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: AppSpacing.xs),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AppRadius.full),
        border: Border.all(color: fg.withAlpha(60), width: 1),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: fg),
          const SizedBox(width: AppSpacing.xs),
          Text(
            label,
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
