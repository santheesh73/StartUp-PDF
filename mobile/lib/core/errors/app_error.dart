/// Typed errors for the Startup-PDF mobile application.
/// Distinguishes all core failure modes across the PDF processing lifecycle.
sealed class AppError {
  final String message;
  final String? code;
  final Object? cause;
  final Map<String, dynamic> details;

  const AppError({
    required this.message,
    this.code,
    this.cause,
    this.details = const {},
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
    super.details,
  });
}

/// Errors occurring during PDF parsing or validation.
final class PdfCorruptedError extends AppError {
  const PdfCorruptedError({
    required super.message,
    super.code = 'PDF_CORRUPTED',
    super.cause,
    super.details,
  });
}

/// Document requires a password or provided password was invalid.
final class PdfPasswordRequiredError extends AppError {
  const PdfPasswordRequiredError({
    super.message = 'The document is encrypted and requires a valid password.',
    super.code = 'PDF_PASSWORD_REQUIRED',
    super.cause,
    super.details,
  });
}

/// Password provided for an encrypted document was incorrect.
final class PdfIncorrectPasswordError extends AppError {
  const PdfIncorrectPasswordError({
    super.message = 'The provided password was incorrect.',
    super.code = 'PDF_INCORRECT_PASSWORD',
    super.cause,
    super.details,
  });
}

/// Operation is not supported by the underlying engine on the current platform.
final class UnsupportedOperationError extends AppError {
  const UnsupportedOperationError({
    required super.message,
    super.code = 'UNSUPPORTED_OPERATION',
    super.cause,
    super.details,
  });
}

/// Invalid parameters or invalid input state provided for operation.
final class InvalidInputError extends AppError {
  const InvalidInputError({
    required super.message,
    super.code = 'INVALID_INPUT',
    super.cause,
    super.details,
  });
}

/// File access or filesystem permission denied.
final class PermissionDeniedError extends AppError {
  const PermissionDeniedError({
    required super.message,
    super.code = 'PERMISSION_DENIED',
    super.cause,
    super.details,
  });
}

/// Insufficient storage space on device.
final class InsufficientStorageError extends AppError {
  const InsufficientStorageError({
    required super.message,
    super.code = 'INSUFFICIENT_STORAGE',
    super.cause,
    super.details,
  });
}

/// Engine execution failure during processing.
final class EngineExecutionError extends AppError {
  const EngineExecutionError({
    required super.message,
    super.code = 'ENGINE_EXECUTION_ERROR',
    super.cause,
    super.details,
  });
}

/// User cancelled the operation.
final class OperationCancelledError extends AppError {
  const OperationCancelledError({
    super.message = 'The operation was cancelled by the user.',
    super.code = 'OPERATION_CANCELLED',
    super.cause,
    super.details,
  });
}

/// Output validation failure (e.g. empty file, unreadable PDF, corrupted output).
final class OutputValidationError extends AppError {
  const OutputValidationError({
    required super.message,
    super.code = 'OUTPUT_VALIDATION_ERROR',
    super.cause,
    super.details,
  });
}
