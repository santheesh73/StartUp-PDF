import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'api_models.dart';

abstract class OnlineProcessingApi {
  Future<JobResponseDto> createJob(JobRequestDto request);
  Future<JobResponseDto> getJob(String jobId);
  Future<JobResultDto> getJobResult(String jobId);
  Future<JobResponseDto> cancelJob(String jobId);
  Future<List<ToolSummaryDto>> listTools();
  Future<Map<String, dynamic>> getHealth();
}

class OnlineProcessingApiClient implements OnlineProcessingApi {
  final String baseUrl;
  final Duration timeout;
  final HttpClient Function()? clientFactory;

  OnlineProcessingApiClient({
    String? baseUrl,
    this.timeout = const Duration(seconds: 30),
    this.clientFactory,
  }) : baseUrl = (baseUrl ?? 'http://10.0.2.2:8000/api/v1')
            .replaceAll(RegExp(r'/+$'), '');

  HttpClient _createClient() {
    if (clientFactory != null) {
      return clientFactory!();
    }
    final client = HttpClient();
    client.connectionTimeout = timeout;
    return client;
  }

  Future<dynamic> _send({
    required String method,
    required String path,
    Map<String, dynamic>? body,
    Map<String, String>? headers,
  }) async {
    final client = _createClient();
    final uri = Uri.parse('$baseUrl$path');

    try {
      final request = await client.openUrl(method, uri).timeout(timeout);

      request.headers.set(HttpHeaders.acceptHeader, 'application/json');
      if (body != null) {
        request.headers.set(HttpHeaders.contentTypeHeader, 'application/json');
      }

      headers?.forEach((key, value) {
        request.headers.set(key, value);
      });

      if (body != null) {
        final bodyBytes = utf8.encode(jsonEncode(body));
        request.add(bodyBytes);
      }

      final response = await request.close().timeout(timeout);
      final responseBody = await response.transform(utf8.decoder).join();

      dynamic jsonResponse;
      if (responseBody.isNotEmpty) {
        try {
          jsonResponse = jsonDecode(responseBody);
        } catch (_) {
          jsonResponse = null;
        }
      }

      if (response.statusCode >= 200 && response.statusCode < 300) {
        return jsonResponse;
      }

      // Handle non-2xx structured error
      if (jsonResponse is Map<String, dynamic>) {
        final errorDto = JobErrorDto.fromJson(jsonResponse);
        throw ApiException(
          code: errorDto.code,
          message: errorDto.message,
          statusCode: response.statusCode,
          details: errorDto.details,
          correlationId: errorDto.correlationId,
          retryable: errorDto.retryable,
        );
      }

      throw ApiException(
        code: 'HTTP_${response.statusCode}',
        message: 'Request failed with HTTP status ${response.statusCode}',
        statusCode: response.statusCode,
        retryable: response.statusCode >= 500,
      );
    } on SocketException catch (e) {
      throw ApiException(
        code: 'NETWORK_ERROR',
        message: 'Unable to reach processing server: ${e.message}',
        statusCode: 0,
        retryable: true,
      );
    } on TimeoutException {
      throw ApiException(
        code: 'REQUEST_TIMEOUT',
        message:
            'Processing server did not respond within ${timeout.inSeconds}s',
        statusCode: 408,
        retryable: true,
      );
    } finally {
      client.close();
    }
  }

  @override
  Future<JobResponseDto> createJob(JobRequestDto request) async {
    final headers = <String, String>{};
    if (request.idempotencyKey != null) {
      headers['Idempotency-Key'] = request.idempotencyKey!;
    }
    if (request.correlationId != null) {
      headers['X-Correlation-ID'] = request.correlationId!;
    }

    final data = await _send(
      method: 'POST',
      path: '/jobs',
      body: request.toJson(),
      headers: headers,
    );
    return JobResponseDto.fromJson(data as Map<String, dynamic>);
  }

  @override
  Future<JobResponseDto> getJob(String jobId) async {
    final data = await _send(
      method: 'GET',
      path: '/jobs/$jobId',
    );
    return JobResponseDto.fromJson(data as Map<String, dynamic>);
  }

  @override
  Future<JobResultDto> getJobResult(String jobId) async {
    final data = await _send(
      method: 'GET',
      path: '/jobs/$jobId/result',
    );
    final map = data as Map<String, dynamic>;
    if (map.containsKey('result')) {
      return JobResultDto.fromJson(map['result'] as Map<String, dynamic>);
    }
    return JobResultDto.fromJson(map);
  }

  @override
  Future<JobResponseDto> cancelJob(String jobId) async {
    final data = await _send(
      method: 'POST',
      path: '/jobs/$jobId/cancel',
    );
    return JobResponseDto.fromJson(data as Map<String, dynamic>);
  }

  @override
  Future<List<ToolSummaryDto>> listTools() async {
    final data = await _send(
      method: 'GET',
      path: '/tools',
    );
    final map = data as Map<String, dynamic>;
    final list = map['tools'] as List<dynamic>;
    return list
        .map((e) => ToolSummaryDto.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<Map<String, dynamic>> getHealth() async {
    final data = await _send(
      method: 'GET',
      path: '/health',
    );
    return data as Map<String, dynamic>;
  }
}
