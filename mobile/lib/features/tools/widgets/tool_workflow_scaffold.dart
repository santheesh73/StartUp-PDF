import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../app/theme/app_theme.dart';
import '../../../services/files/document_files.dart';
import '../../../services/pdf/engine/pdf_worker.dart';
import '../../../services/pdf/engine/tool_error.dart';
import '../../../shared/components/app_button.dart';
import '../../../shared/components/app_card.dart';
import '../../../shared/components/error_view.dart';
import '../../../shared/components/processing_progress.dart';
import '../../../shared/components/status_badge.dart';
import '../../documents/document_providers.dart';

/// Reusable scaffolding for tool screens managing the complete workflow lifecycle:
/// input selection -> options configuration -> processing with cancellation -> result.
class ToolWorkflowScaffold extends ConsumerWidget {
  final String title;
  final String description;
  final IconData icon;
  final bool isProcessing;
  final double? progress;
  final VoidCallback? onCancel;
  final ToolResult? result;
  final ToolError? error;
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
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.bold)),
        actions: const [
          Padding(
            padding: EdgeInsets.only(right: 12.0),
            child: StatusBadge(
              label: 'On your phone',
              status: JobStatusType.succeeded,
              icon: Icons.shield_outlined,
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
            ? _buildResultView(context, ref, theme)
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
                    color: theme.colorScheme.primaryContainer.withValues(
                      alpha: 0.35,
                    ),
                    borderRadius: AppRadius.radiusLg,
                    border: Border.all(
                      color: theme.colorScheme.primary.withValues(alpha: 0.25),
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
              stageMessage: 'Working on your phone...',
              progress: progress,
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

  Widget _buildResultView(
    BuildContext context,
    WidgetRef ref,
    ThemeData theme,
  ) {
    final res = result!;
    final paths = res.paths;
    final size =
        paths.fold(0, (sum, path) => sum + File(path).lengthSync()) / 1024;
    final files = ref.read(documentFilesProvider);

    Future<void> save() async {
      final messenger = ScaffoldMessenger.of(context);
      String message;
      try {
        message = await files.save(paths) ? 'Saved.' : 'Not saved.';
      } on ToolError catch (_) {
        message = 'The file could not be saved. Choose another place.';
      }
      messenger.showSnackBar(SnackBar(content: Text(message)));
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Success Banner
          Container(
            padding: const EdgeInsets.all(AppSpacing.md),
            decoration: BoxDecoration(
              color: AppColors.stateSuccess.withValues(alpha: 0.12),
              borderRadius: AppRadius.radiusLg,
              border: Border.all(
                color: AppColors.stateSuccess.withValues(alpha: 0.3),
              ),
            ),
            child: Row(
              children: [
                const Icon(
                  Icons.check_circle_outline,
                  color: AppColors.stateSuccess,
                  size: 32,
                ),
                const SizedBox(width: AppSpacing.md),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Done',
                        style: TextStyle(
                          color: AppColors.stateSuccess,
                          fontWeight: FontWeight.bold,
                          fontSize: 16,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Save or share the result now. The app deletes it when it '
                        'starts the next time. Your original file is unchanged.',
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
                _buildInfoRow('Files', '${paths.length}'),
                _buildInfoRow('Pages', '${res.pageCount}'),
                _buildInfoRow(
                  'Size',
                  size < 1024
                      ? '${size.toStringAsFixed(1)} KB'
                      : '${(size / 1024).toStringAsFixed(1)} MB',
                ),
                const Divider(height: AppSpacing.md),
                for (final path in paths.take(20)) Text(fileName(path)),
                if (paths.length > 20) Text('and ${paths.length - 20} more'),
                if (res.notes.isNotEmpty) const Divider(height: AppSpacing.md),
                for (final note in res.notes) Text(note),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.lg),

          // Action Buttons
          Row(
            children: [
              Expanded(
                child: AppButton(
                  label: paths.length > 1 ? 'Save as ZIP' : 'Save',
                  icon: Icons.save_alt,
                  onPressed: save,
                ),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: AppButton(
                  label: 'Share',
                  icon: Icons.share,
                  onPressed: () => files.share(paths),
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.md),
          Row(
            children: [
              if (paths.first.endsWith('.pdf')) ...[
                Expanded(
                  child: AppButton(
                    label: 'Open',
                    icon: Icons.remove_red_eye_outlined,
                    variant: AppButtonVariant.secondary,
                    onPressed: () => context.push(viewerLocation(paths.first)),
                  ),
                ),
                const SizedBox(width: AppSpacing.md),
              ],
              Expanded(
                child: AppButton(
                  label: 'Start again',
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

String viewerLocation(String path) =>
    Uri(path: '/viewer', queryParameters: {'path': path}).toString();
