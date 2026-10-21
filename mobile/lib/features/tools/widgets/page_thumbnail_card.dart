import 'package:flutter/material.dart';
import '../../../app/theme/app_theme.dart';
import '../../../domain/models/pdf_document.dart';

/// Card widget visually representing a single page of a PDF document
/// with geometry details, rotation state, selection status, and reorder controls.
class PageThumbnailCard extends StatelessWidget {
  final int pageIndex; // 0-based index
  final PdfPageGeometry? geometry;
  final int currentRotation; // degrees (0, 90, 180, 270)
  final bool isSelected;
  final ValueChanged<bool?>? onSelectChanged;
  final VoidCallback? onMoveLeft;
  final VoidCallback? onMoveRight;
  final VoidCallback? onRotateClockwise;
  final VoidCallback? onRemove;
  final bool showReorderControls;
  final bool showRotateControl;
  final bool showRemoveControl;

  const PageThumbnailCard({
    super.key,
    required this.pageIndex,
    this.geometry,
    this.currentRotation = 0,
    this.isSelected = false,
    this.onSelectChanged,
    this.onMoveLeft,
    this.onMoveRight,
    this.onRotateClockwise,
    this.onRemove,
    this.showReorderControls = false,
    this.showRotateControl = false,
    this.showRemoveControl = false,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final pageNumber = pageIndex + 1;
    final isPortrait = (geometry?.isPortrait ?? true) ^
        ((currentRotation / 90).round() % 2 == 1);

    return Container(
      width: 140,
      decoration: BoxDecoration(
        color: theme.brightness == Brightness.dark
            ? AppColors.elevatedDark
            : AppColors.elevatedLight,
        borderRadius: AppRadius.radiusMd,
        border: Border.all(
          color: isSelected
              ? AppColors.primary
              : theme.brightness == Brightness.dark
                  ? AppColors.borderSubtleDark
                  : AppColors.borderSubtleLight,
          width: isSelected ? 2 : 1,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Header: Page number & Selection checkbox / removal
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                  decoration: BoxDecoration(
                    color: AppColors.primary.withOpacity(0.15),
                    borderRadius: AppRadius.radiusSm,
                  ),
                  child: Text(
                    'Page $pageNumber',
                    style: const TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 12,
                      color: AppColors.primary,
                    ),
                  ),
                ),
                if (onSelectChanged != null)
                  Checkbox(
                    value: isSelected,
                    onChanged: onSelectChanged,
                    materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  ),
                if (showRemoveControl && onRemove != null)
                  IconButton(
                    icon: const Icon(Icons.close,
                        size: 16, color: AppColors.stateError),
                    tooltip: 'Remove page',
                    onPressed: onRemove,
                    padding: EdgeInsets.zero,
                    constraints: const BoxConstraints(),
                  ),
              ],
            ),
          ),

          // Visual Thumbnail representation
          Expanded(
            child: Center(
              child: Container(
                margin: const EdgeInsets.all(8),
                width: isPortrait ? 60 : 80,
                height: isPortrait ? 80 : 60,
                decoration: BoxDecoration(
                  color: theme.brightness == Brightness.dark
                      ? AppColors.surfaceDark
                      : AppColors.surfaceLight,
                  borderRadius: AppRadius.radiusSm,
                  border: Border.all(color: AppColors.neutral300),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withOpacity(0.05),
                      blurRadius: 4,
                      offset: const Offset(1, 2),
                    ),
                  ],
                ),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(
                      Icons.description_outlined,
                      size: 28,
                      color:
                          isSelected ? AppColors.primary : AppColors.neutral500,
                    ),
                    if (currentRotation > 0)
                      Text(
                        '$currentRotation°',
                        style: const TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.bold,
                          color: AppColors.primary,
                        ),
                      ),
                  ],
                ),
              ),
            ),
          ),

          // Bottom Controls: Reorder / Rotation
          if (showReorderControls || showRotateControl)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
              decoration: BoxDecoration(
                color: theme.brightness == Brightness.dark
                    ? AppColors.surfaceDark.withOpacity(0.5)
                    : AppColors.surfaceLight.withOpacity(0.5),
                borderRadius: const BorderRadius.vertical(
                    bottom: Radius.circular(AppRadius.md)),
              ),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                children: [
                  if (showReorderControls) ...[
                    IconButton(
                      icon: const Icon(Icons.arrow_back, size: 16),
                      tooltip: 'Move left',
                      onPressed: onMoveLeft,
                      padding: EdgeInsets.zero,
                      constraints: const BoxConstraints(),
                    ),
                    IconButton(
                      icon: const Icon(Icons.arrow_forward, size: 16),
                      tooltip: 'Move right',
                      onPressed: onMoveRight,
                      padding: EdgeInsets.zero,
                      constraints: const BoxConstraints(),
                    ),
                  ],
                  if (showRotateControl && onRotateClockwise != null)
                    IconButton(
                      icon: const Icon(Icons.rotate_right, size: 18),
                      tooltip: 'Rotate 90°',
                      onPressed: onRotateClockwise,
                      padding: EdgeInsets.zero,
                      constraints: const BoxConstraints(),
                    ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
