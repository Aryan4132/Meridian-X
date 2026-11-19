import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:llamadart/llamadart.dart';

/// Chat roles understood by [OnDeviceRuntime.chat].
enum OnDeviceRole { system, user, assistant }

class OnDeviceMessage {
  final OnDeviceRole role;
  final String text;
  const OnDeviceMessage(this.role, this.text);
}

/// The native runtime could not load a model (missing library for this CPU,
/// corrupt or unsupported GGUF, not enough memory, ...).
class OnDeviceLoadException implements Exception {
  final String message;
  OnDeviceLoadException(this.message);
  @override
  String toString() => message;
}

/// Speed of the last completed generation, read from llama.cpp's own counters.
class OnDeviceGenerationStats {
  final int promptTokens;
  final int completionTokens;
  final Duration duration;
  const OnDeviceGenerationStats({
    required this.promptTokens,
    required this.completionTokens,
    required this.duration,
  });

  double get tokensPerSecond =>
      duration.inMicroseconds <= 0 ? 0 : completionTokens * 1e6 / duration.inMicroseconds;

  @override
  String toString() => '$completionTokens tokens in ${(duration.inMilliseconds / 1000).toStringAsFixed(2)} s '
      '(${tokensPerSecond.toStringAsFixed(1)} tok/s, prompt $promptTokens tokens)';
}

/// Holds at most one loaded GGUF model and runs chat generations on it.
///
/// The model is loaded once and kept for later prompts. Loading a different
/// file or context size frees the old model first; [unload] frees it when the
/// user switches away from on-device models.
abstract class OnDeviceRuntime {
  /// Path of the loaded model, or null when nothing is loaded.
  String? get loadedPath;

  /// Context size the loaded model was created with.
  int? get loadedContextLength;

  /// Message of the last failed load, cleared by a successful one.
  String? get lastLoadError;

  /// Path whose load failed with [lastLoadError].
  String? get lastLoadErrorPath;

  OnDeviceGenerationStats? get lastStats;

  /// Loads [path] with [contextLength] unless it is already loaded that way.
  /// Throws [OnDeviceLoadException] on failure.
  Future<void> ensureLoaded(String path, {required int contextLength});

  /// Streams answer text for [messages], formatted with the model's own chat
  /// template. Requires a loaded model.
  Stream<String> chat(List<OnDeviceMessage> messages, {required int maxTokens});

  Future<void> unload();
}

/// [OnDeviceRuntime] backed by llama.cpp through `package:llamadart`.
///
/// llamadart runs model loading and token generation in its own worker
/// isolate, so the UI isolate only receives text deltas.
class LlamadartRuntime implements OnDeviceRuntime {
  LlamaEngine? _engine;
  String? _path;
  int? _contextLength;
  String? _lastLoadError;
  String? _lastLoadErrorPath;
  OnDeviceGenerationStats? _lastStats;

  /// Serialises load/unload so a model switch never races a running load.
  Future<void> _lifecycle = Future<void>.value();

  @override
  String? get loadedPath => _path;
  @override
  int? get loadedContextLength => _contextLength;
  @override
  String? get lastLoadError => _lastLoadError;
  @override
  String? get lastLoadErrorPath => _lastLoadErrorPath;
  @override
  OnDeviceGenerationStats? get lastStats => _lastStats;

  Future<T> _serial<T>(Future<T> Function() body) {
    final result = _lifecycle.then((_) => body());
    _lifecycle = result.then<void>((_) {}, onError: (_) {});
    return result;
  }

  @override
  Future<void> ensureLoaded(String path, {required int contextLength}) => _serial(() async {
        final engine = _engine;
        if (engine != null && engine.isReady && _path == path && _contextLength == contextLength) {
          return;
        }
        await _disposeEngine();
        final fresh = LlamaEngine(LlamaBackend());
        final watch = Stopwatch()..start();
        try {
          await fresh.setModel(
            LlamaModel(ModelSource.path(path)),
            params: ModelParams(contextSize: contextLength, device: ComputeDevice.cpu),
          );
        } catch (e) {
          await _quietDispose(fresh);
          final message = e is LlamaException ? e.message : e.toString();
          _lastLoadError = message;
          _lastLoadErrorPath = path;
          throw OnDeviceLoadException(message);
        }
        _engine = fresh;
        _path = path;
        _contextLength = contextLength;
        _lastLoadError = null;
        _lastLoadErrorPath = null;
        debugPrint('[on-device] loaded $path (ctx $contextLength) in ${watch.elapsedMilliseconds} ms');
      });

  @override
  Stream<String> chat(List<OnDeviceMessage> messages, {required int maxTokens}) async* {
    final engine = _engine;
    if (engine == null || !engine.isReady) {
      throw StateError('No on-device model is loaded.');
    }
    final watch = Stopwatch()..start();
    LlamaGenerationUsage? usage;
    var chunks = 0;
    await for (final chunk in engine.create(
      [
        for (final m in messages)
          LlamaChatMessage.fromText(role: _role(m.role), text: m.text),
      ],
      params: GenerationParams(maxTokens: maxTokens, temp: 0.7, topP: 0.9),
      enableThinking: false,
    )) {
      if (chunk.usage != null) usage = chunk.usage;
      if (chunk.text.isNotEmpty) {
        chunks++;
        yield chunk.text;
      }
    }
    watch.stop();
    if (usage != null) {
      _lastStats = OnDeviceGenerationStats(
        promptTokens: usage.promptTokens,
        completionTokens: usage.completionTokens,
        duration: usage.duration ?? watch.elapsed,
      );
      debugPrint('[on-device] $_lastStats');
    } else {
      debugPrint('[on-device] $chunks chunks in ${watch.elapsedMilliseconds} ms (no usage reported)');
    }
  }

  @override
  Future<void> unload() => _serial(_disposeEngine);

  Future<void> _disposeEngine() async {
    final engine = _engine;
    _engine = null;
    _path = null;
    _contextLength = null;
    if (engine != null) {
      await _quietDispose(engine);
      debugPrint('[on-device] model unloaded');
    }
  }

  static Future<void> _quietDispose(LlamaEngine engine) async {
    try {
      engine.cancelGeneration();
      await engine.dispose();
    } catch (_) {}
  }

  static LlamaChatRole _role(OnDeviceRole role) {
    switch (role) {
      case OnDeviceRole.system:
        return LlamaChatRole.system;
      case OnDeviceRole.user:
        return LlamaChatRole.user;
      case OnDeviceRole.assistant:
        return LlamaChatRole.assistant;
    }
  }
}
