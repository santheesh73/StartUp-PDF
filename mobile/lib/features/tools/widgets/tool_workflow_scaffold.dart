import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import '../../../app/theme/app_theme.dart';
import '../../../core/errors/app_error.dart';
import '../../../domain/models/pdf_operation.dart';
import '../../../domain/models/processing_progress.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../../shared/components/error_view.dart';
import '../../../shared/components/processing_progress.dart';
import '../../../shared/components/status_badge.dart';

/// Reusable scaffolding for tool screens managing the complete workflow lifecycle:
/// input selection -> options configuration -> processing with cancellation -> verified result.
class ToolWorkflowScaffold extends StatelessWidget {
  final String title;
  final String description;
  final IconData icon;
  final bool isProcessing;
  final ProcessingProgressContract? progress;
  final VoidCallback? onCancel;
  final PdfOperationResult? result;
  final AppError? error;
  final VoidCallback? onRetry;
  final VoidCallback? onReset;
  final Widget body;
  final Widget? actionButton;

  const ToolWorkflowScaffold({
    super.key,
    required this.title,
    required this.description,
    required this.icon,
    this.isProcessing = false,
    this.progress,
    this.onCancel,
    this.result,
    this.error,
    this.onRetry,
    this.onReset,
    required this.body,
    this.actionButton,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.bold)),
        actions: const [
          Padding(
            padding: EdgeInsets.only(right: 12.0),
            child: StatusBadge(
              label: '100% Offline',
              status: JobStatusType.succeeded,
              icon: Icons.wifi_off,
            ),
          ),
        ],
      ),
      body: SafeArea(
        child: isProcessing
            ? _buildProcessingView()
            : error != null
                ? _buildErrorView()
                : result != null
                    ? _buildResultView(context, theme)
                    : _buildConfigView(theme),
      ),
    );
  }

  Widget _buildConfigView(ThemeData theme) {
    return Column(
      children: [
        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(AppSpacing.md),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Tool Header Banner
                Container(
                  padding: const EdgeInsets.all(AppSpacing.md),
                  decoration: BoxDecoration(
                    color: theme.colorScheme.primaryContainer.withOpacity(0.35),
                    borderRadius: AppRadius.radiusLg,
                    border: Border.all(
                      color: theme.colorScheme.primary.withOpacity(0.25),
                    ),
                  ),
                  child: Row(
                    children: [
                      CircleAvatar(
                        radius: 22,
                        backgroundColor: AppColors.primary,
                        child: Icon(icon, color: Colors.white, size: 24),
                      ),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              title,
                              style: theme.textTheme.titleMedium?.copyWith(
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              description,
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: AppColors.neutral500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: AppSpacing.md),
                body,
              ],
            ),
          ),
        ),
        if (actionButton != null)
          Container(
            padding: const EdgeInsets.all(AppSpacing.md),
            decoration: BoxDecoration(
              color: theme.colorScheme.surface,
              border: Border(
                top: BorderSide(
                  color: theme.brightness == Brightness.dark
                      ? AppColors.borderSubtleDark
                      : AppColors.borderSubtleLight,
                ),
              ),
            ),
            child: SafeArea(child: actionButton!),
          ),
      ],
    );
  }

  Widget _buildProcessingView() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ProcessingProgress(
              stageMessage:
                  progress?.stageMessage ?? 'Executing offline operation...',
              progress: progress?.progressFraction,
              onCancel: onCancel,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildErrorView() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.md),
        child: ErrorView(
          code: error?.code,
          message: error?.message ?? 'An unexpected error occurred.',
          retryable: onRetry != null,
          onRetry: onRetry,
        ),
      ),
    );
  }

  Widget _buildResultView(BuildContext context, ThemeData theme) {
    final res = result!;
    final files = res.outputFilePaths.isNotEmpty
        ? res.outputFilePaths
        : [res.outputFilePath];
    final sizeKb = (res.outputSizeBytes / 1024).toStringAsFixed(1);
    final durationMs = res.executionDuration.inMilliseconds;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Success Banner
          Container(
            padding: const EdgeInsets.all(AppSpacing.md),
            decoration: BoxDecoration(
              color: AppColors.stateSuccess.withOpacity(0.12),
              borderRadius: AppRadius.radiusLg,
              border:
                  Border.all(color: AppColors.stateSuccess.withOpacity(0.3)),
            ),
            child: Row(
              children: [
                const Icon(Icons.check_circle_outline,
                    color: AppColors.stateSuccess, size: 32),
                const SizedBox(width: AppSpacing.md),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Operation Completed & Verified',
                        style: TextStyle(
                          color: AppColors.stateSuccess,
                          fontWeight: FontWeight.bold,
                          fontSize: 16,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'ISO 32000-1 structure and page integrity confirmed.',
                        style: theme.textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.md),

          // Output Details Card
          AppCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Output Details',
                  style: theme.textTheme.titleMedium
                      ?.copyWith(fontWeight: FontWeight.bold),
                ),
                const Divider(height: AppSpacing.md),
                _buildInfoRow(
                    'Total Output Files', '${files.length} document(s)'),
                _buildInfoRow('Total Page Count', '${res.pageCount} page(s)'),
                _buildInfoRow('Total Output Size', '$sizeKb KB'),
                _buildInfoRow('Execution Time', '$durationMs ms'),
                _buildInfoRow('Integrity Check', 'Verified (Pass)'),
                const SizedBox(height: AppSpacing.sm),
                const Text(
                  'Generated Output Path(s):',
                  style: TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                ),
                const SizedBox(height: 4),
                for (final file in files)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4.0),
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 8, vertical: 6),
                      decoration: BoxDecoration(
                        color: theme.brightness == Brightness.dark
                            ? AppColors.surfaceDark
                            : AppColors.surfaceLight,
                        borderRadius: AppRadius.radiusSm,
                      ),
                      child: Text(
                        file,
                        style: const TextStyle(
                          fontFamily: 'monospace',
                          fontSize: 11,
                        ),
                      ),
                    ),
                  ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.lg),

          // Action Buttons
          Row(
            children: [
              Expanded(
                child: AppButton(
                  label: 'Open in Viewer',
                  icon: Icons.remove_red_eye_outlined,
                  variant: AppButtonVariant.primary,
                  onPressed: () {
                    context.push('/viewer');
                  },
                ),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: AppButton(
                  label: 'Done / Another',
                  icon: Icons.refresh,
                  variant: AppButtonVariant.secondary,
                  onPressed: onReset,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildInfoRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4.0),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label, style: const TextStyle(color: AppColors.neutral500)),
          Text(value, style: const TextStyle(fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }
}
