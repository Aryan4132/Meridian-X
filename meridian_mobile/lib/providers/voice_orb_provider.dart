import 'dart:async';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_recognition_error.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';
import '../core/app_permissions.dart';
import '../core/model_engines.dart';
import '../models/ram_telemetry.dart';
import 'agent_chat_provider.dart';

enum OrbListeningState { idle, listening, processing, speaking }

class VoiceOrbState {
  final OrbListeningState state;
  final double amplitude;
  final bool isMicMuted;
  final bool permissionDenied;
  final bool speakReplies;
  final String transcript;
  final String? error;

  const VoiceOrbState({
    this.state = OrbListeningState.idle,
    this.amplitude = 0.3,
    this.isMicMuted = false,
    this.permissionDenied = false,
    this.speakReplies = true,
    this.transcript = '',
    this.error,
  });

  VoiceOrbState copyWith({
    OrbListeningState? state,
    double? amplitude,
    bool? isMicMuted,
    bool? permissionDenied,
    bool? speakReplies,
    String? transcript,
    String? error,
    bool clearError = false,
  }) {
    return VoiceOrbState(
      state: state ?? this.state,
      amplitude: amplitude ?? this.amplitude,
      isMicMuted: isMicMuted ?? this.isMicMuted,
      permissionDenied: permissionDenied ?? this.permissionDenied,
      speakReplies: speakReplies ?? this.speakReplies,
      transcript: transcript ?? this.transcript,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

/// Voice conversation: Android speech recognition → active model → spoken reply.
class VoiceOrbNotifier extends StateNotifier<VoiceOrbState> {
  final Ref _ref;
  final SpeechToText _stt = SpeechToText();
  final FlutterTts _tts = FlutterTts();
  bool _sttReady = false;
  bool _awaitingDesktopReply = false;
  int _messageCountAtSubmit = 0;
  ProviderSubscription<AgentState>? _chatSub;

  VoiceOrbNotifier(this._ref) : super(const VoiceOrbState()) {
    _tts.setCompletionHandler(_onSpeechDone);
    _tts.setCancelHandler(_onSpeechDone);
    _tts.setErrorHandler((_) => _onSpeechDone());
    // Desktop replies arrive later over the WebSocket; speak them when they do.
    _chatSub = _ref.listen<AgentState>(agentChatProvider, (prev, next) {
      if (!_awaitingDesktopReply || next.messages.length <= _messageCountAtSubmit) return;
      final last = next.messages.last;
      if (last['sender'] == 'agent' && !(last['text']?.toString() ?? '').startsWith('⚙️')) {
        _awaitingDesktopReply = false;
        _speakOrFinish(last['text']?.toString() ?? '');
      }
    });
  }

  void toggleListening() {
    if (state.state == OrbListeningState.idle) {
      startListening();
    } else {
      stopListening();
    }
  }

  Future<void> startListening() async {
    if (state.isMicMuted) {
      state = state.copyWith(error: 'Microphone is muted. Tap Mic to unmute.');
      return;
    }
    final granted = await AppPermissions.requestMicrophone();
    if (!granted) {
      state = state.copyWith(state: OrbListeningState.idle, permissionDenied: true,
          error: 'Microphone permission denied.');
      return;
    }
    await _tts.stop();
    try {
      _sttReady = _sttReady || await _stt.initialize(onError: _onSttError, onStatus: _onSttStatus);
    } catch (e) {
      _sttReady = false;
    }
    if (!_sttReady) {
      state = state.copyWith(state: OrbListeningState.idle,
          error: 'Speech recognition is not available on this device.');
      return;
    }
    state = state.copyWith(
      state: OrbListeningState.listening,
      permissionDenied: false,
      transcript: '',
      clearError: true,
    );
    await _stt.listen(
      onResult: _onResult,
      onSoundLevelChange: (level) {
        // Android reports roughly -2..10 dB; map to the orb's 0.15..1.0 range.
        final amp = ((level + 2) / 12).clamp(0.0, 1.0) * 0.85 + 0.15;
        if (state.state == OrbListeningState.listening) state = state.copyWith(amplitude: amp);
      },
      listenFor: const Duration(seconds: 60),
      pauseFor: const Duration(seconds: 3),
      listenOptions: SpeechListenOptions(
        partialResults: true,
        cancelOnError: true,
        listenMode: ListenMode.dictation,
      ),
    );
  }

  Future<void> stopListening() async {
    if (state.state == OrbListeningState.listening) {
      await _stt.stop(); // a final result (if any) is still delivered and submitted
    } else if (state.state == OrbListeningState.speaking) {
      await _tts.stop();
    }
    if (state.state != OrbListeningState.processing) {
      state = state.copyWith(state: OrbListeningState.idle, amplitude: 0.3);
    }
  }

  void toggleMute() {
    final muted = !state.isMicMuted;
    if (muted && state.state == OrbListeningState.listening) _stt.cancel();
    state = state.copyWith(
      isMicMuted: muted,
      state: muted && state.state == OrbListeningState.listening ? OrbListeningState.idle : state.state,
    );
  }

  void toggleSpeakReplies() {
    final on = !state.speakReplies;
    if (!on) _tts.stop();
    state = state.copyWith(speakReplies: on);
  }

  void _onResult(SpeechRecognitionResult result) {
    state = state.copyWith(transcript: result.recognizedWords);
    if (result.finalResult) {
      final text = result.recognizedWords.trim();
      if (text.isEmpty) {
        state = state.copyWith(state: OrbListeningState.idle, amplitude: 0.3);
      } else {
        _submit(text);
      }
    }
  }

  void _onSttStatus(String status) {
    // 'done' without a final result means nothing was heard.
    if (status == SpeechToText.doneStatus && state.state == OrbListeningState.listening) {
      state = state.copyWith(state: OrbListeningState.idle, amplitude: 0.3);
    }
  }

  void _onSttError(SpeechRecognitionError error) {
    final friendly = switch (error.errorMsg) {
      'error_no_match' || 'error_speech_timeout' => "Didn't catch that. Tap to try again.",
      'error_network' || 'error_network_timeout' => 'Speech recognition needs a network connection.',
      'error_audio' => 'Microphone error.',
      _ => 'Speech recognition error: ${error.errorMsg}',
    };
    state = state.copyWith(state: OrbListeningState.idle, amplitude: 0.3, error: friendly);
  }

  Future<void> _submit(String text) async {
    state = state.copyWith(state: OrbListeningState.processing, amplitude: 0.3);
    final engine = _ref.read(engineManagerProvider).buildEngine(
        contextLength: _ref.read(ramTelemetryProvider).selectedContextLength);
    final chat = _ref.read(agentChatProvider.notifier);
    _messageCountAtSubmit = _ref.read(agentChatProvider).messages.length + 1; // + the user's message
    final viaDesktop = engine.engineType == ModelEngineType.desktopBridge;
    _awaitingDesktopReply = viaDesktop;
    await chat.sendPrompt(text, engine: engine);
    if (!mounted) return;
    if (viaDesktop) {
      if (!_ref.read(agentChatProvider).isConnected) {
        _awaitingDesktopReply = false;
        state = state.copyWith(state: OrbListeningState.idle,
            error: 'Not connected to the desktop. Pair first or pick a Cloud model.');
      }
      return; // reply is spoken by the agentChatProvider listener
    }
    final messages = _ref.read(agentChatProvider).messages;
    final reply = messages.isNotEmpty && messages.last['sender'] == 'agent' ? messages.last['text']?.toString() ?? '' : '';
    await _speakOrFinish(reply);
  }

  Future<void> _speakOrFinish(String reply) async {
    if (!mounted) return;
    final text = reply.replaceAll(RegExp(r'[*_`#>]'), '').trim();
    if (!state.speakReplies || text.isEmpty) {
      state = state.copyWith(state: OrbListeningState.idle);
      return;
    }
    state = state.copyWith(state: OrbListeningState.speaking);
    try {
      await _tts.speak(text.length > 3000 ? text.substring(0, 3000) : text);
    } catch (_) {
      _onSpeechDone();
    }
  }

  void _onSpeechDone() {
    if (mounted && state.state == OrbListeningState.speaking) {
      state = state.copyWith(state: OrbListeningState.idle);
    }
  }

  @override
  void dispose() {
    _chatSub?.close();
    _stt.cancel();
    _tts.stop();
    super.dispose();
  }
}

final voiceOrbProvider = StateNotifierProvider<VoiceOrbNotifier, VoiceOrbState>((ref) {
  return VoiceOrbNotifier(ref);
});
