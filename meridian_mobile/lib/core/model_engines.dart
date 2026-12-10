import 'dart:async';
import 'dart:io';
import 'dart:math' as math;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'cloud_api_engine.dart';
import 'model_catalog.dart';
import 'on_device_runtime.dart';
import 'secure_storage.dart';

export 'cloud_api_engine.dart' show CloudApiException, CloudApiEngine;
export 'model_catalog.dart'
    show
        ModelEngineType,
        CloudProvider,
        ModelDescriptor,
        CuratedModelsCatalog,
        ChatTurn,
        ModelEngine,
        DesktopBridgeEngine;
export 'on_device_runtime.dart' show OnDeviceRuntime, OnDeviceMessage, OnDeviceRole, OnDeviceLoadException, OnDeviceGenerationStats;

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
