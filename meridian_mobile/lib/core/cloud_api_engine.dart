import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'model_catalog.dart';

class CloudApiException implements Exception {
  final String message;
  CloudApiException(this.message);
  @override
  String toString() => message;
}

class CloudApiEngine implements ModelEngine {
  final ModelDescriptor _model;
  final String? apiKey;
  final String? apiModelId;

  CloudApiEngine(this._model, {this.apiKey, this.apiModelId});

  /// Test hook: point a provider at a local HTTP server.
  static final Map<CloudProvider, String> baseUrlOverrides = {};

  static const anthropicVersion = '2026-10-21';
  static const requestTimeout = Duration(seconds: 120);

  static String baseUrl(CloudProvider p) => baseUrlOverrides[p] ?? p.defaultBaseUrl;

  /// Enforces HTTPS for all remote cloud API traffic; allows plain HTTP only
  /// on loopback addresses used by local unit-test stubs.
  static void validateEndpointUri(Uri uri) {
    if (uri.scheme == 'https') return;
    final isLoopback = uri.scheme == 'http' &&
        (uri.host == '127.0.0.1' || uri.host == 'localhost' || uri.host == '::1');
    if (!isLoopback) {
      throw CloudApiException('Cloud API endpoints must use HTTPS (got ${uri.scheme}).');
    }
  }

  @override
  ModelEngineType get engineType => ModelEngineType.cloudApi;

  @override
  ModelDescriptor get activeModel => _model;

  String get resolvedModelId => (apiModelId != null && apiModelId!.trim().isNotEmpty)
      ? apiModelId!.trim()
      : (_model.apiModelId ?? '');

  @override
  Stream<String> streamInference({
    required String prompt,
    String? systemPrompt,
    int contextLength = 2048,
    List<ChatTurn> history = const [],
  }) async* {
    final provider = _model.cloudProvider;
    final providerName = provider?.displayName ?? 'Cloud';

    if (provider == null) {
      yield '[$providerName]: Error - this model has no cloud provider configured.';
      return;
    }
    if (apiKey == null || apiKey!.trim().isEmpty) {
      yield '[$providerName]: Error - No API key configured. Please enter your $providerName API key in the Models tab.';
      return;
    }
    final modelId = resolvedModelId;
    if (modelId.isEmpty) {
      yield '[$providerName]: Error - no model selected. Pick a model in the Models tab.';
      return;
    }

    try {
      final text = await _complete(provider, apiKey!.trim(), modelId, prompt, systemPrompt, history);
      yield text.isEmpty ? '[$providerName returned an empty response]' : text;
    } on CloudApiException catch (e) {
      yield '[$providerName - $modelId]: ${e.message}';
    } on TimeoutException {
      yield '[$providerName - $modelId]: Request timed out after ${requestTimeout.inSeconds}s.';
    } catch (e) {
      yield '[$providerName - $modelId]: Connection failed: $e';
    }
  }

  static Future<Map<String, dynamic>> _sendJson(
    String method,
    Uri uri,
    Map<String, String> headers, [
    Object? body,
  ]) async {
    validateEndpointUri(uri);
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 20);
    try {
      final req = await client.openUrl(method, uri).timeout(requestTimeout);
      headers.forEach(req.headers.set);
      if (body != null) {
        req.headers.contentType = ContentType.json;
        req.add(utf8.encode(jsonEncode(body)));
      }
      final resp = await req.close().timeout(requestTimeout);
      final respStr = await resp.transform(utf8.decoder).join().timeout(requestTimeout);
      if (resp.statusCode < 200 || resp.statusCode >= 300) {
        throw CloudApiException('HTTP ${resp.statusCode}: ${_errorMessage(respStr)}');
      }
      final decoded = jsonDecode(respStr);
      if (decoded is! Map<String, dynamic>) {
        throw CloudApiException('Unexpected response format.');
      }
      return decoded;
    } finally {
      client.close(force: true);
    }
  }

  static String _errorMessage(String body) {
    try {
      final data = jsonDecode(body);
      final err = data is Map ? data['error'] : null;
      if (err is Map && err['message'] != null) return err['message'].toString();
      if (err is String) return err;
    } catch (_) {}
    return body.length > 300 ? '${body.substring(0, 300)}…' : body;
  }

  static Map<String, String> _authHeaders(CloudProvider p, String key) {
    switch (p) {
      case CloudProvider.gemini:
        return {'x-goog-api-key': key};
      case CloudProvider.anthropic:
        return {'x-api-key': key, 'anthropic-version': anthropicVersion};
      default:
        return {'Authorization': 'Bearer $key'};
    }
  }

  static Future<String> _complete(
    CloudProvider p,
    String key,
    String modelId,
    String prompt,
    String? systemPrompt,
    List<ChatTurn> history,
  ) async {
    final base = baseUrl(p);
    final headers = _authHeaders(p, key);

    if (p == CloudProvider.gemini) {
      final contents = [
        for (final t in history)
          {
            'role': t.fromUser ? 'user' : 'model',
            'parts': [{'text': t.text}]
          },
        {
          'role': 'user',
          'parts': [{'text': prompt}]
        },
      ];
      final data = await _sendJson('POST', Uri.parse('$base/models/$modelId:generateContent'), headers, {
        'contents': contents,
        if (systemPrompt != null && systemPrompt.isNotEmpty)
          'systemInstruction': {
            'parts': [{'text': systemPrompt}]
          },
      });
      final parts = (data['candidates'] as List?)?.firstOrNull?['content']?['parts'] as List?;
      return (parts ?? []).map((part) => part['text'] ?? '').join().toString();
    }

    final messages = [
      for (final t in history) {'role': t.fromUser ? 'user' : 'assistant', 'content': t.text},
      {'role': 'user', 'content': prompt},
    ];

    if (p == CloudProvider.anthropic) {
      final data = await _sendJson(
        'POST',
        Uri.parse('$base/messages'),
        {...headers, 'anthropic-beta': 'server-side-fallback-2026-07-01'},
        {
          'model': modelId,
          'max_tokens': 16000,
          if (systemPrompt != null && systemPrompt.isNotEmpty) 'system': systemPrompt,
          'messages': messages,
          // On a safety refusal the API retries on a fallback model it picks.
          'fallbacks': 'default',
        },
      );
      if (data['stop_reason'] == 'refusal') {
        final details = data['stop_details'];
        final why = details is Map ? (details['explanation'] ?? details['category']) : null;
        throw CloudApiException('Claude declined this request${why != null ? ' ($why)' : ''}.');
      }
      // Content can include thinking blocks; only text blocks are the reply.
      final blocks = (data['content'] as List?) ?? [];
      return blocks.where((b) => b is Map && b['type'] == 'text').map((b) => b['text'] ?? '').join();
    }

    // OpenAI-compatible providers: Groq, OpenAI, DeepSeek, OpenRouter.
    final data = await _sendJson('POST', Uri.parse('$base/chat/completions'), headers, {
      'model': modelId,
      'messages': [
        if (systemPrompt != null && systemPrompt.isNotEmpty) {'role': 'system', 'content': systemPrompt},
        ...messages,
      ],
    });
    final content = (data['choices'] as List?)?.firstOrNull?['message']?['content'];
    return content?.toString() ?? '';
  }

  /// Fetch the model IDs this key can use, straight from the provider.
  static Future<List<String>> listModels(CloudProvider p, String key) async {
    final base = baseUrl(p);
    final headers = _authHeaders(p, key.trim());
    if (p == CloudProvider.gemini) {
      final data = await _sendJson('GET', Uri.parse('$base/models?pageSize=200'), headers);
      return ((data['models'] as List?) ?? [])
          .whereType<Map>()
          .where((m) => ((m['supportedGenerationMethods'] as List?) ?? []).contains('generateContent'))
          .map((m) => m['name'].toString().replaceFirst('models/', ''))
          .toList();
    }
    final data = await _sendJson('GET', Uri.parse('$base/models'), headers);
    final ids = ((data['data'] as List?) ?? []).whereType<Map>().map((m) => m['id'].toString()).toList();
    if (p == CloudProvider.openai) {
      // Keep chat models; drop embeddings, audio, image and moderation models.
      ids.retainWhere((id) => RegExp(r'^(gpt|o\d|chatgpt)').hasMatch(id) &&
          !RegExp(r'(embedding|audio|realtime|transcribe|tts|image|moderation|search)').hasMatch(id));
    }
    ids.sort();
    return ids;
  }

  @override
  Future<bool> checkHealth() async => apiKey != null && apiKey!.trim().isNotEmpty;
}
