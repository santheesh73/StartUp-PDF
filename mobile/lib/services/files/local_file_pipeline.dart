import 'dart:convert';
import 'dart:io';

import '../../core/errors/app_error.dart';
import '../../core/logging/app_logger.dart';
import '../../core/result/result.dart';

/// Production pipeline for secure, privacy-preserving local file handling.
/// Enforces path traversal prevention, magic byte verification, non-destructive
/// copy generation, safe collision-free output paths, and strict cleanup of
/// ephemeral working directories.
class LocalFilePipeline {
  final Directory baseTempDirectory;
  static const int defaultMaxSizeBytes =
      100 * 1024 * 1024; // 100 MB safe ceiling
  static const _logger = AppLogger('LocalFilePipeline');

  LocalFilePipeline({Directory? baseTempDir})
    : baseTempDirectory = baseTempDir ?? Directory.systemTemp;

  Directory _getOperationScratchDir(String operationId) {
    final sanitizedId = operationId.replaceAll(RegExp(r'[^a-zA-Z0-9_\-]'), '_');
    return Directory(
      '${baseTempDirectory.path}${Platform.pathSeparator}startup_pdf_scratch${Platform.pathSeparator}$sanitizedId',
    );
  }

  /// Validate an input file before opening or processing.
  /// Checks existence, readability, size limits, and %PDF- or image magic bytes.
  Future<Result<bool, AppError>> validateInputFile(
    String filePath, {
    int maxSizeBytes = defaultMaxSizeBytes,
    bool allowImages = false,
  }) async {
    try {
      final file = File(filePath);
      if (!await file.exists()) {
        return Failure(
          FileSystemError(
            message: 'Target document file does not exist on filesystem.',
            details: {'path': filePath},
          ),
        );
      }

      final stat = await file.stat();
      if (stat.type == FileSystemEntityType.directory) {
        return Failure(
          InvalidInputError(
            message: 'Selected path is a directory, not a valid document file.',
            details: {'path': filePath},
          ),
        );
      }

      if (stat.size <= 0) {
        return const Failure(
          PdfCorruptedError(message: 'Document file is empty (0 bytes).'),
        );
      }

      if (stat.size > maxSizeBytes) {
        return Failure(
          InvalidInputError(
            message:
                'File size (${(stat.size / (1024 * 1024)).toStringAsFixed(1)} MB) '
                'exceeds maximum allowed limit (${(maxSizeBytes / (1024 * 1024)).toStringAsFixed(1)} MB).',
            details: {'fileSize': stat.size, 'maxSizeBytes': maxSizeBytes},
          ),
        );
      }

      // Read initial 1024 bytes to verify magic header
      final headerBytes = await file.openRead(0, 1024).first;
      final headerString = utf8.decode(headerBytes, allowMalformed: true);
      final isPdf = headerString.contains('%PDF-');

      if (!isPdf && allowImages && headerBytes.length >= 4) {
        final isJpeg = headerBytes[0] == 0xFF && headerBytes[1] == 0xD8;
        final isPng =
            headerBytes[0] == 0x89 &&
            headerBytes[1] == 0x50 &&
            headerBytes[2] == 0x4E &&
            headerBytes[3] == 0x47;
        final isBmp = headerBytes[0] == 0x42 && headerBytes[1] == 0x4D;
        final isWebp =
            headerString.startsWith('RIFF') &&
            headerString.length > 11 &&
            headerString.contains('WEBP');
        if (isJpeg || isPng || isBmp || isWebp) {
          return const Success(true);
        }
      }

      if (!isPdf) {
        return Failure(
          PdfCorruptedError(
            message: allowImages
                ? 'File does not contain valid PDF or image magic bytes.'
                : 'File does not contain valid PDF magic bytes (%PDF-).',
          ),
        );
      }

      return const Success(true);
    } on FileSystemException catch (e) {
      if (e.osError?.errorCode == 13 ||
          e.message.toLowerCase().contains('permission')) {
        return Failure(
          PermissionDeniedError(
            message: 'Permission denied accessing document file.',
            cause: e,
          ),
        );
      }
      return Failure(
        FileSystemError(
          message: 'Filesystem error validating document: ${e.message}',
          cause: e,
        ),
      );
    } catch (e) {
      return Failure(
        FileSystemError(
          message: 'Unexpected error validating document file: $e',
          cause: e,
        ),
      );
    }
  }

  /// Sanitize untrusted filenames to prevent directory traversal and illegal characters.
  String sanitizeFileName(
    String fileName, {
    String defaultName = 'document.pdf',
    String defaultExtension = '.pdf',
  }) {
    // 1. Remove path separators and traversal tokens
    var sanitized = fileName
        .replaceAll(r'\', '/')
        .split('/')
        .last
        .replaceAll('..', '')
        .replaceAll(RegExp(r'[\x00-\x1f\x7f]'), '');

    // 2. Remove characters illegal on Windows/POSIX: < > : " / \ | ? *
    sanitized = sanitized.replaceAll(RegExp(r'[<>:"/\\|?*]'), '_').trim();

    // 3. Fallback if empty or whitespace
    if (sanitized.isEmpty) {
      sanitized = defaultName;
    }

    // 4. Enforce length limit
    if (sanitized.length > 80) {
      final ext = sanitized.contains('.')
          ? sanitized.substring(sanitized.lastIndexOf('.'))
          : '';
      sanitized = '${sanitized.substring(0, 75)}$ext';
    }

    // 5. Ensure valid extension
    final lower = sanitized.toLowerCase();
    final hasValidExt =
        lower.endsWith('.pdf') ||
        lower.endsWith('.jpg') ||
        lower.endsWith('.jpeg') ||
        lower.endsWith('.png') ||
        lower.endsWith('.zip');
    if (!hasValidExt) {
      sanitized = '$sanitized$defaultExtension';
    }

    return sanitized;
  }

  /// Create a temporary working copy in an isolated operation scratch directory.
  /// Original source file is NEVER altered or deleted.
  Future<Result<String, AppError>> createTempWorkingCopy({
    required String sourceFilePath,
    required String operationId,
    String? preferredFileName,
    bool allowImages = false,
  }) async {
    try {
      final isImageExt =
          sourceFilePath.toLowerCase().endsWith('.jpg') ||
          sourceFilePath.toLowerCase().endsWith('.jpeg') ||
          sourceFilePath.toLowerCase().endsWith('.png') ||
          sourceFilePath.toLowerCase().endsWith('.bmp');
      final validation = await validateInputFile(
        sourceFilePath,
        allowImages: allowImages || isImageExt,
      );
      if (validation.isFailure) {
        return Failure(validation.errorOrNull!);
      }

      final scratchDir = _getOperationScratchDir(operationId);
      await scratchDir.create(recursive: true);

      final originalName =
          preferredFileName ?? sourceFilePath.split(RegExp(r'[/\\]')).last;
      final safeName = sanitizeFileName(originalName);
      final destPath =
          '${scratchDir.path}${Platform.pathSeparator}input_$safeName';

      final sourceFile = File(sourceFilePath);
      await sourceFile.copy(destPath);

      _logger.debug(
        'Created isolated working copy at $destPath (source untouched)',
      );
      return Success(destPath);
    } catch (e) {
      return Failure(
        FileSystemError(
          message: 'Failed to create temporary working copy: $e',
          cause: e,
        ),
      );
    }
  }

  /// The default directory for persisted output documents when no custom directory is given.
  Directory get defaultOutputDirectory => Directory(
    '${baseTempDirectory.path}${Platform.pathSeparator}startup_pdf_outputs',
  );

  /// Generate a safe, collision-free output file path.
  /// If [targetDirectory] is null, outputs into the default output directory.
  /// If a file with the same name exists, appends an incrementing index to avoid overwriting.
  Future<Result<String, AppError>> generateSafeOutputPath({
    required String operationId,
    required String suggestedFileName,
    String? targetDirectory,
  }) async {
    try {
      final dir = targetDirectory != null
          ? Directory(targetDirectory)
          : defaultOutputDirectory;

      await dir.create(recursive: true);

      final safeName = sanitizeFileName(suggestedFileName);
      final lastDot = safeName.lastIndexOf('.');
      final baseName = lastDot != -1
          ? safeName.substring(0, lastDot)
          : safeName;
      final ext = lastDot != -1 ? safeName.substring(lastDot) : '.pdf';

      var candidatePath = '${dir.path}${Platform.pathSeparator}$safeName';
      var counter = 1;

      while (await File(candidatePath).exists()) {
        candidatePath =
            '${dir.path}${Platform.pathSeparator}${baseName}_$counter$ext';
        counter++;
      }

      return Success(candidatePath);
    } catch (e) {
      return Failure(
        FileSystemError(
          message: 'Failed to generate output path: $e',
          cause: e,
        ),
      );
    }
  }

  /// Purge all temporary artifacts for an operation.
  /// Strictly scoped to the operation scratch folder; NEVER touches user source documents.
  Future<void> cleanupOperationArtifacts(String operationId) async {
    try {
      final scratchDir = _getOperationScratchDir(operationId);
      if (await scratchDir.exists()) {
        await scratchDir.delete(recursive: true);
        _logger.debug('Purged scratch directory for operation $operationId');
      }
    } catch (e) {
      _logger.warning(
        'Failed to clean up scratch artifacts for $operationId: $e',
      );
    }
  }

  /// Validate that an output file was generated and meets basic structural constraints.
  Future<Result<bool, AppError>> validateOutputArtifact(
    String filePath, {
    int minBytes = 64,
  }) async {
    try {
      final file = File(filePath);
      if (!await file.exists()) {
        return Failure(
          OutputValidationError(
            message: 'Output file does not exist at $filePath',
          ),
        );
      }

      final stat = await file.stat();
      if (stat.size < minBytes) {
        return Failure(
          OutputValidationError(
            message: 'Output file is invalid or truncated (${stat.size} bytes)',
          ),
        );
      }

      final header = await file.openRead(0, minBytes).first;
      final lowerPath = filePath.toLowerCase();

      if (lowerPath.endsWith('.jpg') || lowerPath.endsWith('.jpeg')) {
        if (header.length >= 2 && header[0] == 0xFF && header[1] == 0xD8) {
          return const Success(true);
        }
        return const Failure(
          OutputValidationError(
            message:
                'Output JPEG file is missing valid SOI marker (0xFF 0xD8).',
          ),
        );
      }

      final headerStr = utf8.decode(header, allowMalformed: true);
      if (!headerStr.contains('%PDF-')) {
        return const Failure(
          OutputValidationError(
            message: 'Output file is missing valid %PDF- header.',
          ),
        );
      }

      return const Success(true);
    } catch (e) {
      return Failure(
        OutputValidationError(
          message: 'Output validation failed: $e',
          cause: e,
        ),
      );
    }
  }
}
