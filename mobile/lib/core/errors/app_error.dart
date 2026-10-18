/// Typed errors for the Startup-PDF mobile application.
sealed class AppError {
  final String message;
  final String? code;
  final Object? cause;

  const AppError({
    required this.message,
    this.code,
    this.cause,
  });

  @override
  String toString() => '$runtimeType: $message (code: $code)';
}

/// Errors related to file system and I/O operations.
final class FileSystemError extends AppError {
  const FileSystemError({
    required super.message,
    super.code = 'FILE_SYSTEM_ERROR',
    super.cause,
  });
}

/// Errors occurring during PDF parsing or validation.
final class PdfCorruptedError extends AppError {
  const PdfCorruptedError({
    required super.message,
    super.code = 'PDF_CORRUPTED',
    super.cause,
  });
}

/// Document requires a password or provided password was invalid.
final class PdfPasswordRequiredError extends AppError {
  const PdfPasswordRequiredError({
    super.message = 'The document is encrypted and requires a valid password.',
    super.code = 'PDF_PASSWORD_REQUIRED',
    super.cause,
  });
}

/// Operation is not supported by the underlying engine on the current platform.
final class UnsupportedOperationError extends AppError {
  const UnsupportedOperationError({
    required super.message,
    super.code = 'UNSUPPORTED_OPERATION',
    super.cause,
  });
}

/// Engine execution failure during processing.
final class EngineExecutionError extends AppError {
  const EngineExecutionError({
    required super.message,
    super.code = 'ENGINE_EXECUTION_ERROR',
    super.cause,
  });
}

/// User cancelled the operation.
final class OperationCancelledError extends AppError {
  const OperationCancelledError({
    super.message = 'The operation was cancelled by the user.',
    super.code = 'OPERATION_CANCELLED',
    super.cause,
  });
}
