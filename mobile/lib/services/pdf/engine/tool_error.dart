/// A tool did not do its job. The message is shown to the user.
class ToolError implements Exception {
  final String code;
  final String message;

  const ToolError(this.code, this.message);

  @override
  String toString() => code;
}
