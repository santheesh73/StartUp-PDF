import 'package:flutter/material.dart';
import '../../app/theme/app_theme.dart';
import 'app_button.dart';

class ErrorView extends StatelessWidget {
  final String? code;
  final String message;
  final String? correlationId;
  final bool retryable;
  final VoidCallback? onRetry;
  final VoidCallback? onDismiss;

  const ErrorView({
    super.key,
    this.code,
    required this.message,
    this.correlationId,
    this.retryable = false,
    this.onRetry,
    this.onDismiss,
  });

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    return Container(
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: isDark
            ? AppColors.stateError.withAlpha(25)
            : AppColors.stateError.withAlpha(15),
        borderRadius: AppRadius.radiusLg,
        border: Border.all(
          color: AppColors.stateError.withAlpha(60),
          width: 1,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(
                Icons.error_outline,
                color: AppColors.stateError,
                size: 20,
              ),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (code != null) ...[
                      Text(
                        code!,
                        style: AppTypography.caption.copyWith(
                          color: AppColors.stateError,
                          fontWeight: FontWeight.bold,
                          letterSpacing: 0.5,
                        ),
                      ),
                      const SizedBox(height: AppSpacing.xxs),
                    ],
                    Text(
                      message,
                      style: AppTypography.body.copyWith(
                        color: isDark
                            ? AppColors.textPrimaryDark
                            : AppColors.textPrimaryLight,
                      ),
                    ),
                    if (correlationId != null) ...[
                      const SizedBox(height: AppSpacing.xs),
                      Text(
                        'Request ID: $correlationId',
                        style: AppTypography.mono.copyWith(
                          fontSize: 10,
                          color: isDark
                              ? AppColors.textMutedDark
                              : AppColors.textSecondaryLight,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              if (onDismiss != null)
                IconButton(
                  icon: const Icon(Icons.close, size: 16),
                  onPressed: onDismiss,
                  padding: EdgeInsets.zero,
                  constraints: const BoxConstraints(),
                ),
            ],
          ),
          if (retryable && onRetry != null) ...[
            const SizedBox(height: AppSpacing.sm),
            Align(
              alignment: Alignment.centerRight,
              child: AppButton(
                label: 'Try Again',
                variant: AppButtonVariant.outline,
                onPressed: onRetry,
              ),
            ),
          ],
        ],
      ),
    );
  }
}
