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

  /// Production API base URL.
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

/// One prior turn of the conversation, passed to engines for context.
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
