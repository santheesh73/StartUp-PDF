/// Contract for processing progress reporting.
/// Enforces honesty: indeterminate state is used unless granular progress
/// can actually be measured from the engine.
class ProcessingProgressContract {
  final String stageMessage;
  final double? progressPercent;

  const ProcessingProgressContract({
    required this.stageMessage,
    this.progressPercent,
  }) : assert(
          progressPercent == null ||
              (progressPercent >= 0.0 && progressPercent <= 1.0),
          'progressPercent must be between 0.0 and 1.0, or null',
        );

  bool get isDeterminate => progressPercent != null;
  bool get isIndeterminate => progressPercent == null;
  double? get progressFraction => progressPercent;

  factory ProcessingProgressContract.indeterminate(String stageMessage) {
    return ProcessingProgressContract(stageMessage: stageMessage);
  }

  factory ProcessingProgressContract.determinate(
      double percent, String stageMessage) {
    return ProcessingProgressContract(
      stageMessage: stageMessage,
      progressPercent: percent.clamp(0.0, 1.0),
    );
  }

  @override
  String toString() => isDeterminate
      ? 'Progress(${(progressPercent! * 100).toStringAsFixed(0)}%: $stageMessage)'
      : 'Progress(Indeterminate: $stageMessage)';
}
