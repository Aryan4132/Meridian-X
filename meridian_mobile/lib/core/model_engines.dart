import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'on_device_runtime.dart';
import 'secure_storage.dart';

export 'on_device_runtime.dart' show OnDeviceRuntime, OnDeviceMessage, OnDeviceRole, OnDeviceLoadException, OnDeviceGenerationStats;

enum ModelEngineType {
  onDeviceLlama,
  cloudApi,
  desktopBridge;

  String get label {
    switch (this) {
      case ModelEngineType.onDeviceLlama:
        return 'On-Device GGUF';
      case ModelEngineType.cloudApi:
        return 'Cloud API';
      case ModelEngineType.desktopBridge:
        return 'Desktop Bridge (4132)';
    }
  }
}

enum CloudProvider {
  gemini,
  groq,
  openai,
  anthropic,
  deepseek,
  openrouter;

  String get displayName {
    switch (this) {
      case CloudProvider.gemini:
        return 'Google Gemini';
      case CloudProvider.groq:
        return 'Groq';
      case CloudProvider.openai:
        return 'OpenAI';
      case CloudProvider.anthropic:
        return 'Anthropic';
      case CloudProvider.deepseek:
        return 'DeepSeek';
      case CloudProvider.openrouter:
        return 'OpenRouter';
    }
  }

  String get secureStorageKey => 'meridian_api_key_$name';
  String get modelIdStorageKey => 'meridian_model_id_$name';

  /// Production API base URL. Tests can redirect a provider to a local server
  /// through [CloudApiEngine.baseUrlOverrides].
  String get defaultBaseUrl {
    switch (this) {
      case CloudProvider.gemini:
        return 'https://generativelanguage.googleapis.com/v1beta';
      case CloudProvider.groq:
        return 'https://api.groq.com/openai/v1';
      case CloudProvider.openai:
        return 'https://api.openai.com/v1';
      case CloudProvider.anthropic:
        return 'https://api.anthropic.com/v1';
      case CloudProvider.deepseek:
        return 'https://api.deepseek.com';
      case CloudProvider.openrouter:
        return 'https://openrouter.ai/api/v1';
    }
  }

  /// OpenAI-compatible chat/completions + /models endpoints.
  bool get isOpenAiCompatible =>
      this == CloudProvider.groq ||
      this == CloudProvider.openai ||
      this == CloudProvider.deepseek ||
      this == CloudProvider.openrouter;
}

class ModelDescriptor {
  final String id;
  final String name;
  final ModelEngineType engineType;
  final CloudProvider? cloudProvider;
  final String parameterSize;
  final String quantization;
  final double downloadSizeMb;
  final double modelGgufMb;
  final String description;
  final bool isDownloaded;
  final double downloadProgress; // 0.0 to 1.0
  final String? downloadUrl;

  /// Default provider model ID for cloud entries. Provider model lineups change
  /// often, so the user can pick another ID from the provider's live list.
  final String? apiModelId;

  const ModelDescriptor({
    required this.id,
    required this.name,
    required this.engineType,
    this.cloudProvider,
    required this.parameterSize,
    required this.quantization,
    required this.downloadSizeMb,
    required this.modelGgufMb,
    required this.description,
    this.isDownloaded = false,
    this.downloadProgress = 0.0,
    this.downloadUrl,
    this.apiModelId,
  });

  bool get isCloud => engineType == ModelEngineType.cloudApi;

  ModelDescriptor copyWith({
    bool? isDownloaded,
    double? downloadProgress,
    String? downloadUrl,
  }) {
    return ModelDescriptor(
      id: id,
      name: name,
      engineType: engineType,
      cloudProvider: cloudProvider,
      parameterSize: parameterSize,
      quantization: quantization,
      downloadSizeMb: downloadSizeMb,
      modelGgufMb: modelGgufMb,
      description: description,
      isDownloaded: isDownloaded ?? this.isDownloaded,
      downloadProgress: downloadProgress ?? this.downloadProgress,
      downloadUrl: downloadUrl ?? this.downloadUrl,
      apiModelId: apiModelId,
    );
  }
}

class CuratedModelsCatalog {
  static const List<ModelDescriptor> onDeviceModels = [
    ModelDescriptor(
      id: 'qwen2.5-0.5b',
      name: 'Qwen 2.5 0.5B Instruct',
      engineType: ModelEngineType.onDeviceLlama,
      parameterSize: '0.5B',
      quantization: 'Q4_K_M',
      downloadSizeMb: 395.0,
      modelGgufMb: 420.0,
      description: 'Ultra-lightweight model. Fits on 3GB+ devices.',
      downloadUrl: 'https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf',
    ),
    ModelDescriptor(
      id: 'smollm2-1.7b',
      name: 'SmolLM2 1.7B Instruct',
      engineType: ModelEngineType.onDeviceLlama,
      parameterSize: '1.7B',
      quantization: 'Q4_K_M',
      downloadSizeMb: 1040.0,
      modelGgufMb: 1120.0,
      description: 'Balanced general-purpose model.',
      downloadUrl: 'https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF/resolve/main/smollm2-1.7b-instruct-q4_k_m.gguf',
    ),
    ModelDescriptor(
      id: 'llama-3.2-1b',
      name: 'Llama 3.2 1B Instruct',
      engineType: ModelEngineType.onDeviceLlama,
      parameterSize: '1.0B',
      quantization: 'Q4_K_M',
      downloadSizeMb: 820.0,
      modelGgufMb: 910.0,
      description: 'Meta compact model.',
      downloadUrl: 'https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf',
    ),
    ModelDescriptor(
      id: 'qwen2.5-1.5b',
      name: 'Qwen 2.5 1.5B Instruct',
      engineType: ModelEngineType.onDeviceLlama,
      parameterSize: '1.5B',
      quantization: 'Q4_K_M',
      downloadSizeMb: 1140.0,
      modelGgufMb: 1250.0,
      description: 'Code & multilingual model. Needs 6GB+ RAM.',
      downloadUrl: 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf',
    ),
    ModelDescriptor(
      id: 'llama-3.2-3b',
      name: 'Llama 3.2 3B Instruct',
      engineType: ModelEngineType.onDeviceLlama,
      parameterSize: '3.2B',
      quantization: 'Q4_K_M',
      downloadSizeMb: 2180.0,
      modelGgufMb: 2350.0,
      description: 'Largest on-device option. Flagship phones (8GB+ RAM).',
      downloadUrl: 'https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf',
    ),
  ];

  /// One entry per provider. The model actually called is the one the user
  /// picked from the provider's live model list, falling back to apiModelId.
  static const List<ModelDescriptor> cloudModels = [
    ModelDescriptor(
      id: 'cloud-gemini',
      name: 'Google Gemini',
      engineType: ModelEngineType.cloudApi,
      cloudProvider: CloudProvider.gemini,
      parameterSize: 'Cloud',
      quantization: 'Cloud',
      downloadSizeMb: 0.0,
      modelGgufMb: 0.0,
      description: 'Google Gemini API. Uses the Flash alias by default.',
      isDownloaded: true,
      downloadProgress: 1.0,
      apiModelId: 'gemini-flash-latest',
    ),
    ModelDescriptor(
      id: 'cloud-groq',
      name: 'Groq',
      engineType: ModelEngineType.cloudApi,
      cloudProvider: CloudProvider.groq,
      parameterSize: 'Cloud',
      quantization: 'Cloud',
      downloadSizeMb: 0.0,
      modelGgufMb: 0.0,
      description: 'Very fast hosted open models on Groq hardware.',
      isDownloaded: true,
      downloadProgress: 1.0,
      apiModelId: 'openai/gpt-oss-20b',
    ),
    ModelDescriptor(
      id: 'cloud-anthropic',
      name: 'Anthropic Claude',
      engineType: ModelEngineType.cloudApi,
      cloudProvider: CloudProvider.anthropic,
      parameterSize: 'Cloud',
      quantization: 'Cloud',
      downloadSizeMb: 0.0,
      modelGgufMb: 0.0,
      description: 'Claude via the Anthropic Messages API.',
      isDownloaded: true,
      downloadProgress: 1.0,
      apiModelId: 'claude-opus-5-5',
    ),
    ModelDescriptor(
      id: 'cloud-openai',
      name: 'OpenAI',
      engineType: ModelEngineType.cloudApi,
      cloudProvider: CloudProvider.openai,
      parameterSize: 'Cloud',
      quantization: 'Cloud',
      downloadSizeMb: 0.0,
      modelGgufMb: 0.0,
      description: 'OpenAI Chat Completions API.',
      isDownloaded: true,
      downloadProgress: 1.0,
      apiModelId: 'gpt-5.4-mini',
    ),
    ModelDescriptor(
      id: 'cloud-deepseek',
      name: 'DeepSeek',
      engineType: ModelEngineType.cloudApi,
      cloudProvider: CloudProvider.deepseek,
      parameterSize: 'Cloud',
      quantization: 'Cloud',
      downloadSizeMb: 0.0,
      modelGgufMb: 0.0,
      description: 'DeepSeek hosted API.',
      isDownloaded: true,
      downloadProgress: 1.0,
      apiModelId: 'deepseek-v4-flash',
    ),
    ModelDescriptor(
      id: 'cloud-openrouter',
      name: 'OpenRouter',
      engineType: ModelEngineType.cloudApi,
      cloudProvider: CloudProvider.openrouter,
      parameterSize: 'Cloud',
      quantization: 'Cloud',
      downloadSizeMb: 0.0,
      modelGgufMb: 0.0,
      description: 'One key for many providers. Auto-routes by default.',
      isDownloaded: true,
      downloadProgress: 1.0,
      apiModelId: 'openrouter/auto',
    ),
  ];

  static const ModelDescriptor desktopBridgeModel = ModelDescriptor(
    id: 'meridian-desktop-bridge',
    name: 'Meridian Desktop Host (Port 4132)',
    engineType: ModelEngineType.desktopBridge,
    parameterSize: 'PC Host',
    quantization: 'Host Managed',
    downloadSizeMb: 0.0,
    modelGgufMb: 0.0,
    description: 'Connects to PC backend daemon for full browser automation, bash, and git.',
    isDownloaded: true,
    downloadProgress: 1.0,
  );
}

/// One prior turn of the conversation, passed to cloud engines for context.
class ChatTurn {
  final bool fromUser;
  final String text;
  const ChatTurn({required this.fromUser, required this.text});
}

abstract class ModelEngine {
  ModelEngineType get engineType;
  ModelDescriptor get activeModel;

  Stream<String> streamInference({
    required String prompt,
    String? systemPrompt,
    int contextLength = 2048,
    List<ChatTurn> history = const [],
  });

  Future<bool> checkHealth();
}

/// Runs a downloaded GGUF model on the phone through llama.cpp.
///
/// The model is loaded on the first prompt and kept in [runtime] for later
/// prompts; [EngineManagerController.selectModel] frees it when the user
/// switches to another model. Missing weights or a failed load produce a
/// plain error message, never generated-looking text.
class OnDeviceLlamaEngine implements ModelEngine {
  final ModelDescriptor _model;

  /// Context window (n_ctx) to load the model with; the Models tab slider.
  final int contextLength;

  final OnDeviceRuntime _runtime;

  /// Process-wide runtime, so one model stays loaded across engine instances.
  /// Tests swap in a fake.
  static OnDeviceRuntime runtime = LlamadartRuntime();

  /// Upper bound on reply length; also capped to half the context window.
  static const maxReplyTokens = 1024;

  OnDeviceLlamaEngine(this._model, {this.contextLength = 2048, OnDeviceRuntime? runtime})
      : _runtime = runtime ?? OnDeviceLlamaEngine.runtime;

  @override
  ModelEngineType get engineType => ModelEngineType.onDeviceLlama;

  @override
  ModelDescriptor get activeModel => _model;

  static String missingWeightsMessage(ModelDescriptor model) =>
      'Model weights not found on device storage. Open the Models tab and download '
      '${model.name} (${model.downloadSizeMb.toInt()} MB) first.';

  static String loadFailedMessage(ModelDescriptor model, String reason) =>
      'Could not load ${model.name} on this phone: $reason\n'
      'Try a smaller context window or model in the Models tab, or delete and re-download the model.';

  @override
  Stream<String> streamInference({
    required String prompt,
    String? systemPrompt,
    int contextLength = 2048,
    List<ChatTurn> history = const [],
  }) async* {
    final file = EngineManagerController.getModelFile(_model.id);
    if (!EngineManagerController.isValidGguf(file)) {
      yield missingWeightsMessage(_model);
      return;
    }
    // The engine's own context length comes from the RAM telemetry slider;
    // the per-call default is only a fallback for callers without one.
    final ctx = this.contextLength;
    try {
      await _runtime.ensureLoaded(file.path, contextLength: ctx);
    } on OnDeviceLoadException catch (e) {
      yield loadFailedMessage(_model, e.message);
      return;
    }
    final maxTokens = math.min(maxReplyTokens, ctx ~/ 2);
    final messages = buildMessages(
      prompt: prompt,
      systemPrompt: systemPrompt,
      history: history,
      promptBudgetTokens: ctx - maxTokens,
    );
    var produced = false;
    await for (final delta in _runtime.chat(messages, maxTokens: maxTokens)) {
      produced = true;
      yield delta;
    }
    if (!produced) {
      yield '(${_model.name} finished without producing any text.)';
    }
  }

  static const defaultSystemPrompt =
      'You are Meridian, a helpful assistant running offline on the user\'s phone. Answer clearly and concisely.';

  /// System prompt, then as many of the most recent [history] turns as fit in
  /// [promptBudgetTokens], then [prompt]. Token counts are estimated at about
  /// three characters per token, which over-counts for English text.
  static List<OnDeviceMessage> buildMessages({
    required String prompt,
    String? systemPrompt,
    List<ChatTurn> history = const [],
    required int promptBudgetTokens,
  }) {
    int cost(String text) => (text.length / 3).ceil() + 8; // + template overhead
    final system = (systemPrompt == null || systemPrompt.trim().isEmpty) ? defaultSystemPrompt : systemPrompt;
    var remaining = promptBudgetTokens - cost(system) - cost(prompt);
    final kept = <OnDeviceMessage>[];
    for (final turn in history.reversed) {
      if (turn.text.trim().isEmpty) continue;
      final c = cost(turn.text);
      if (c > remaining) break;
      remaining -= c;
      kept.add(OnDeviceMessage(turn.fromUser ? OnDeviceRole.user : OnDeviceRole.assistant, turn.text));
    }
    // Chat templates expect the transcript to open with a user turn.
    while (kept.isNotEmpty && kept.last.role != OnDeviceRole.user) {
      kept.removeLast();
    }
    return [
      OnDeviceMessage(OnDeviceRole.system, system),
      ...kept.reversed,
      OnDeviceMessage(OnDeviceRole.user, prompt),
    ];
  }

  /// True when verified weights are on disk and the last attempt to load
  /// them did not fail.
  @override
  Future<bool> checkHealth() async {
    final file = EngineManagerController.getModelFile(_model.id);
    if (!EngineManagerController.isValidGguf(file)) return false;
    return !(_runtime.lastLoadErrorPath == file.path && _runtime.lastLoadError != null);
  }
}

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

/// Desktop prompts go over the WebSocket bridge (AgentChatNotifier), never
/// through this engine; it exists so the desktop entry can be selected.
class DesktopBridgeEngine implements ModelEngine {
  final ModelDescriptor _model;

  DesktopBridgeEngine([ModelDescriptor? model])
      : _model = model ?? CuratedModelsCatalog.desktopBridgeModel;

  @override
  ModelEngineType get engineType => ModelEngineType.desktopBridge;

  @override
  ModelDescriptor get activeModel => _model;

  @override
  Stream<String> streamInference({
    required String prompt,
    String? systemPrompt,
    int contextLength = 2048,
    List<ChatTurn> history = const [],
  }) {
    throw UnsupportedError('Desktop prompts are sent over the WebSocket bridge.');
  }

  @override
  Future<bool> checkHealth() async => true;
}

class EngineManagerState {
  final ModelDescriptor activeModel;
  final List<ModelDescriptor> onDeviceModels;
  final List<ModelDescriptor> cloudModels;
  final ModelDescriptor desktopModel;
  final Map<CloudProvider, String> apiKeys;
  final Map<CloudProvider, String> cloudModelIds;
  final Map<CloudProvider, List<String>> availableCloudModels;
  final Map<String, String> downloadErrors;
  final bool isEngineReady;

  const EngineManagerState({
    required this.activeModel,
    required this.onDeviceModels,
    required this.cloudModels,
    required this.desktopModel,
    this.apiKeys = const {},
    this.cloudModelIds = const {},
    this.availableCloudModels = const {},
    this.downloadErrors = const {},
    this.isEngineReady = true,
  });

  String? modelIdFor(CloudProvider p) {
    final picked = cloudModelIds[p];
    if (picked != null && picked.isNotEmpty) return picked;
    return cloudModels.where((m) => m.cloudProvider == p).firstOrNull?.apiModelId;
  }

  /// [contextLength] is the Models tab context slider (ramTelemetryProvider);
  /// only on-device models use it.
  ModelEngine buildEngine({int contextLength = 2048}) {
    switch (activeModel.engineType) {
      case ModelEngineType.onDeviceLlama:
        return OnDeviceLlamaEngine(activeModel, contextLength: contextLength);
      case ModelEngineType.cloudApi:
        final p = activeModel.cloudProvider;
        return CloudApiEngine(
          activeModel,
          apiKey: p != null ? apiKeys[p] : null,
          apiModelId: p != null ? modelIdFor(p) : null,
        );
      case ModelEngineType.desktopBridge:
        return DesktopBridgeEngine(activeModel);
    }
  }

  EngineManagerState copyWith({
    ModelDescriptor? activeModel,
    List<ModelDescriptor>? onDeviceModels,
    List<ModelDescriptor>? cloudModels,
    ModelDescriptor? desktopModel,
    Map<CloudProvider, String>? apiKeys,
    Map<CloudProvider, String>? cloudModelIds,
    Map<CloudProvider, List<String>>? availableCloudModels,
    Map<String, String>? downloadErrors,
    bool? isEngineReady,
  }) {
    return EngineManagerState(
      activeModel: activeModel ?? this.activeModel,
      onDeviceModels: onDeviceModels ?? this.onDeviceModels,
      cloudModels: cloudModels ?? this.cloudModels,
      desktopModel: desktopModel ?? this.desktopModel,
      apiKeys: apiKeys ?? this.apiKeys,
      cloudModelIds: cloudModelIds ?? this.cloudModelIds,
      availableCloudModels: availableCloudModels ?? this.availableCloudModels,
      downloadErrors: downloadErrors ?? this.downloadErrors,
      isEngineReady: isEngineReady ?? this.isEngineReady,
    );
  }
}

class EngineManagerController extends StateNotifier<EngineManagerState> {
  EngineManagerController()
      : super(
          const EngineManagerState(
            activeModel: CuratedModelsCatalog.desktopBridgeModel,
            onDeviceModels: CuratedModelsCatalog.onDeviceModels,
            cloudModels: CuratedModelsCatalog.cloudModels,
            desktopModel: CuratedModelsCatalog.desktopBridgeModel,
          ),
        ) {
    _ready = _loadState();
  }

  static const _activeModelKey = 'meridian_active_model_id';
  final Set<String> _activeDownloads = {};
  late final Future<void> _ready;

  /// Completes once saved keys, model choices and downloads are loaded.
  Future<void> get ready => _ready;

  /// Set at startup to the app's persistent support directory (path_provider).
  /// Falls back to the system temp dir, e.g. in unit tests.
  static Directory? modelsBaseDirectory;

  /// Test hook: replace on-device model download URLs.
  static final Map<String, String> downloadUrlOverrides = {};

  Future<void> _loadState() async {
    final keys = <CloudProvider, String>{};
    final modelIds = <CloudProvider, String>{};
    for (final provider in CloudProvider.values) {
      final key = await MeridianSecureStorage.read(provider.secureStorageKey);
      if (key != null && key.isNotEmpty) keys[provider] = key;
      final modelId = await MeridianSecureStorage.read(provider.modelIdStorageKey);
      if (modelId != null && modelId.isNotEmpty) modelIds[provider] = modelId;
    }

    // A model counts as downloaded only if a verified GGUF file is on disk.
    final updatedOnDevice = state.onDeviceModels.map((m) {
      final ok = isValidGguf(getModelFile(m.id));
      return m.copyWith(isDownloaded: ok, downloadProgress: ok ? 1.0 : 0.0);
    }).toList();

    final savedModelId = await MeridianSecureStorage.read(_activeModelKey);
    ModelDescriptor active = CuratedModelsCatalog.desktopBridgeModel;
    if (savedModelId != null) {
      final all = [...updatedOnDevice, ...state.cloudModels, state.desktopModel];
      active = all.where((m) => m.id == savedModelId).firstOrNull ?? active;
    }

    state = state.copyWith(
      activeModel: active,
      apiKeys: keys,
      cloudModelIds: modelIds,
      onDeviceModels: updatedOnDevice,
    );
  }

  Future<void> selectModel(ModelDescriptor model) async {
    state = state.copyWith(activeModel: model);
    // Free the loaded on-device model when the user switches to something else.
    final loaded = OnDeviceLlamaEngine.runtime.loadedPath;
    final keep = model.engineType == ModelEngineType.onDeviceLlama && getModelFile(model.id).path == loaded;
    if (loaded != null && !keep) unawaited(OnDeviceLlamaEngine.runtime.unload());
    await MeridianSecureStorage.write(_activeModelKey, model.id);
  }

  Future<void> saveApiKey(CloudProvider provider, String key) async {
    final updated = Map<CloudProvider, String>.from(state.apiKeys);
    if (key.trim().isEmpty) {
      updated.remove(provider);
      await MeridianSecureStorage.delete(provider.secureStorageKey);
    } else {
      updated[provider] = key.trim();
      await MeridianSecureStorage.write(provider.secureStorageKey, key.trim());
    }
    state = state.copyWith(apiKeys: updated);
  }

  Future<void> setCloudModelId(CloudProvider provider, String modelId) async {
    final updated = Map<CloudProvider, String>.from(state.cloudModelIds);
    if (modelId.trim().isEmpty) {
      updated.remove(provider);
      await MeridianSecureStorage.delete(provider.modelIdStorageKey);
    } else {
      updated[provider] = modelId.trim();
      await MeridianSecureStorage.write(provider.modelIdStorageKey, modelId.trim());
    }
    state = state.copyWith(cloudModelIds: updated);
  }

  /// Loads the provider's live model list for the saved key. If the current
  /// choice is not in it (e.g. retired), switches to the first listed model.
  /// Returns an error message, or null on success.
  Future<String?> refreshCloudModels(CloudProvider provider) async {
    final key = state.apiKeys[provider];
    if (key == null || key.isEmpty) return 'Save an API key first.';
    try {
      final ids = await CloudApiEngine.listModels(provider, key);
      final available = Map<CloudProvider, List<String>>.from(state.availableCloudModels)..[provider] = ids;
      state = state.copyWith(availableCloudModels: available);
      final current = state.modelIdFor(provider);
      if (ids.isNotEmpty && (current == null || !ids.contains(current))) {
        await setCloudModelId(provider, ids.first);
      }
      return ids.isEmpty ? 'This key has no models available.' : null;
    } on CloudApiException catch (e) {
      return e.message;
    } on TimeoutException {
      return 'Timed out contacting ${provider.displayName}.';
    } catch (e) {
      return 'Could not reach ${provider.displayName}: $e';
    }
  }

  static Directory getModelsDirectory() {
    final base = modelsBaseDirectory ?? Directory.systemTemp;
    final dir = Directory('${base.path}/meridian_models');
    if (!dir.existsSync()) {
      try {
        dir.createSync(recursive: true);
      } catch (_) {}
    }
    return dir;
  }

  static File getModelFile(String modelId) => File('${getModelsDirectory().path}/$modelId.gguf');

  static File _partialFile(String modelId) => File('${getModelFile(modelId).path}.part');

  /// True when the file exists and starts with the GGUF magic bytes.
  static bool isValidGguf(File file) {
    try {
      if (!file.existsSync() || file.lengthSync() < 4) return false;
      final raf = file.openSync();
      try {
        return String.fromCharCodes(raf.readSync(4)) == 'GGUF';
      } finally {
        raf.closeSync();
      }
    } catch (_) {
      return false;
    }
  }

  /// Streams the model to `<id>.gguf.part`, checks size and GGUF header, then
  /// renames it into place. Any failure leaves the model not-downloaded and
  /// records a message in [EngineManagerState.downloadErrors].
  Future<void> startDownload(String modelId) async {
    if (_activeDownloads.contains(modelId)) return;
    final model = state.onDeviceModels.firstWhere((m) => m.id == modelId);
    final url = downloadUrlOverrides[modelId] ?? model.downloadUrl;
    _activeDownloads.add(modelId);
    _setDownloadError(modelId, null);
    // Small non-zero value so the UI shows the progress bar while connecting.
    _updateModelProgress(modelId, 0.01, isDone: false);

    final partFile = _partialFile(modelId);
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 20);
    try {
      if (url == null || url.isEmpty) throw const HttpException('No download URL for this model.');
      final request = await client.getUrl(Uri.parse(url));
      final response = await request.close();
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw HttpException('Server returned HTTP ${response.statusCode}.');
      }
      final expected = response.contentLength; // -1 when unknown
      final estimate = expected > 0 ? expected : (model.downloadSizeMb * 1024 * 1024).toInt();
      int received = 0;
      final sink = partFile.openWrite();
      try {
        await for (final chunk in response.timeout(const Duration(seconds: 60))) {
          if (!_activeDownloads.contains(modelId)) {
            throw const _DownloadCancelled();
          }
          sink.add(chunk);
          received += chunk.length;
          _updateModelProgress(modelId, (received / estimate).clamp(0.01, 0.99), isDone: false);
        }
      } finally {
        await sink.close();
      }
      if (expected > 0 && received != expected) {
        throw HttpException('Download incomplete: got $received of $expected bytes.');
      }
      if (!isValidGguf(partFile)) {
        throw const HttpException('Downloaded file is not a valid GGUF model.');
      }
      final target = getModelFile(modelId);
      if (target.existsSync()) target.deleteSync();
      partFile.renameSync(target.path);
      _updateModelProgress(modelId, 1.0, isDone: true);
    } on _DownloadCancelled {
      _deleteQuietly(partFile);
      _updateModelProgress(modelId, 0.0, isDone: false);
    } catch (e) {
      _deleteQuietly(partFile);
      _updateModelProgress(modelId, 0.0, isDone: false);
      _setDownloadError(modelId, e is HttpException ? e.message : e.toString());
    } finally {
      client.close(force: true);
      _activeDownloads.remove(modelId);
    }
  }

  void _setDownloadError(String modelId, String? message) {
    final errors = Map<String, String>.from(state.downloadErrors);
    if (message == null) {
      errors.remove(modelId);
    } else {
      errors[modelId] = message;
    }
    state = state.copyWith(downloadErrors: errors);
  }

  static void _deleteQuietly(File f) {
    try {
      if (f.existsSync()) f.deleteSync();
    } catch (_) {}
  }

  void _updateModelProgress(String modelId, double progress, {required bool isDone}) {
    final list = state.onDeviceModels.map((m) {
      if (m.id == modelId) {
        return m.copyWith(downloadProgress: progress, isDownloaded: isDone);
      }
      return m;
    }).toList();
    state = state.copyWith(onDeviceModels: list);
  }

  /// Stops an active download, or deletes an already downloaded model.
  void cancelDownload(String modelId) {
    _activeDownloads.remove(modelId);
    if (OnDeviceLlamaEngine.runtime.loadedPath == getModelFile(modelId).path) {
      unawaited(OnDeviceLlamaEngine.runtime.unload());
    }
    _deleteQuietly(getModelFile(modelId));
    _deleteQuietly(_partialFile(modelId));
    _setDownloadError(modelId, null);
    _updateModelProgress(modelId, 0.0, isDone: false);
  }
}

class _DownloadCancelled implements Exception {
  const _DownloadCancelled();
}

final engineManagerProvider =
    StateNotifierProvider<EngineManagerController, EngineManagerState>((ref) {
  return EngineManagerController();
});
