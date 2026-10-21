class JobFileDto {
  final String fileId;
  final String filename;
  final int? sizeBytes;
  final String? contentType;

  const JobFileDto({
    required this.fileId,
    required this.filename,
    this.sizeBytes,
    this.contentType = 'application/pdf',
  });

  Map<String, dynamic> toJson() => {
        'fileId': fileId,
        'filename': filename,
        if (sizeBytes != null) 'sizeBytes': sizeBytes,
        if (contentType != null) 'contentType': contentType,
      };

  factory JobFileDto.fromJson(Map<String, dynamic> json) => JobFileDto(
        fileId: json['fileId'] as String,
        filename: json['filename'] as String,
        sizeBytes: json['sizeBytes'] as int?,
        contentType: json['contentType'] as String?,
      );
}

class JobRequestDto {
  final String toolId;
  final Map<String, dynamic> parameters;
  final List<JobFileDto> files;
  final String? idempotencyKey;
  final String? correlationId;

  const JobRequestDto({
    required this.toolId,
    this.parameters = const {},
    required this.files,
    this.idempotencyKey,
    this.correlationId,
  });

  Map<String, dynamic> toJson() => {
        'toolId': toolId,
        'parameters': parameters,
        'files': files.map((f) => f.toJson()).toList(),
        if (idempotencyKey != null) 'idempotencyKey': idempotencyKey,
        if (correlationId != null) 'correlationId': correlationId,
      };
}

class JobResultDto {
  final String outputFileId;
  final String filename;
  final int sizeBytes;
  final String downloadUrl;
  final String? mimeType;
  final DateTime? expiresAt;
  final Map<String, dynamic> metadata;

  const JobResultDto({
    required this.outputFileId,
    required this.filename,
    required this.sizeBytes,
    required this.downloadUrl,
    this.mimeType,
    this.expiresAt,
    this.metadata = const {},
  });

  factory JobResultDto.fromJson(Map<String, dynamic> json) => JobResultDto(
        outputFileId: json['outputFileId'] as String,
        filename: json['filename'] as String,
        sizeBytes: json['sizeBytes'] as int,
        downloadUrl: json['downloadUrl'] as String,
        mimeType: json['mimeType'] as String?,
        expiresAt: json['expiresAt'] != null
            ? DateTime.tryParse(json['expiresAt'] as String)
            : null,
        metadata: (json['metadata'] as Map<String, dynamic>?) ?? {},
      );
}

class JobErrorDto {
  final String code;
  final String message;
  final Map<String, dynamic> details;
  final bool retryable;
  final String? correlationId;

  const JobErrorDto({
    required this.code,
    required this.message,
    this.details = const {},
    this.retryable = false,
    this.correlationId,
  });

  factory JobErrorDto.fromJson(Map<String, dynamic> json) => JobErrorDto(
        code: (json['code'] ?? json['error'] ?? 'UNKNOWN_ERROR') as String,
        message: (json['message'] ?? 'An error occurred during processing.')
            as String,
        details: (json['details'] as Map<String, dynamic>?) ?? {},
        retryable: (json['retryable'] as bool?) ?? false,
        correlationId: json['correlationId'] as String?,
      );
}

class JobResponseDto {
  final String jobId;
  final String toolId;
  final String status;
  final int progressPercent;
  final DateTime createdAt;
  final DateTime? completedAt;
  final JobResultDto? result;
  final JobErrorDto? error;

  const JobResponseDto({
    required this.jobId,
    required this.toolId,
    required this.status,
    this.progressPercent = 0,
    required this.createdAt,
    this.completedAt,
    this.result,
    this.error,
  });

  bool get isSucceeded => status == 'succeeded' || status == 'completed';
  bool get isFailed => status == 'failed';
  bool get isTerminal =>
      status == 'succeeded' ||
      status == 'failed' ||
      status == 'cancelled' ||
      status == 'expired' ||
      status == 'completed';

  factory JobResponseDto.fromJson(Map<String, dynamic> json) => JobResponseDto(
        jobId: json['jobId'] as String,
        toolId: json['toolId'] as String,
        status: json['status'] as String,
        progressPercent: (json['progressPercent'] as int?) ?? 0,
        createdAt: DateTime.parse(json['createdAt'] as String),
        completedAt: json['completedAt'] != null
            ? DateTime.tryParse(json['completedAt'] as String)
            : null,
        result: json['result'] != null
            ? JobResultDto.fromJson(json['result'] as Map<String, dynamic>)
            : null,
        error: json['error'] != null
            ? JobErrorDto.fromJson(json['error'] as Map<String, dynamic>)
            : null,
      );
}

class ToolSummaryDto {
  final String id;
  final String name;
  final String? displayName;
  final String category;
  final String route;
  final List<String> executionModes;
  final bool requiresNetwork;
  final String status;

  const ToolSummaryDto({
    required this.id,
    required this.name,
    this.displayName,
    required this.category,
    required this.route,
    required this.executionModes,
    this.requiresNetwork = false,
    required this.status,
  });

  factory ToolSummaryDto.fromJson(Map<String, dynamic> json) => ToolSummaryDto(
        id: json['id'] as String,
        name: json['name'] as String? ??
            json['displayName'] as String? ??
            json['id'] as String,
        displayName: json['displayName'] as String?,
        category: json['category'] as String,
        route: json['route'] as String? ?? '/tools/${json['id']}',
        executionModes: (json['executionModes'] as List<dynamic>?)
                ?.map((e) => e as String)
                .toList() ??
            const ['server'],
        requiresNetwork: (json['requiresNetwork'] as bool?) ?? false,
        status: json['status'] as String,
      );
}

class ApiException implements Exception {
  final String code;
  final String message;
  final int statusCode;
  final Map<String, dynamic> details;
  final String? correlationId;
  final bool retryable;

  const ApiException({
    required this.code,
    required this.message,
    required this.statusCode,
    this.details = const {},
    this.correlationId,
    this.retryable = false,
  });

  @override
  String toString() => 'ApiException [$code] (HTTP $statusCode): $message';
}
