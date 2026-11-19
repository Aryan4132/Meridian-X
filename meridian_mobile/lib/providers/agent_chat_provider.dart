import 'dart:async';
import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../core/websocket_client.dart';
import '../core/model_engines.dart';
import '../models/thought_step.dart';
import '../models/telemetry.dart';

class AgentState {
  final bool isConnected;
  final String? deviceId;
  final TelemetryData telemetry;
  final List<ThoughtStep> thoughtSteps;
  final List<Map<String, dynamic>> messages;
  final String? activePrompt;

  /// Tool calls the desktop agent is waiting for the user to approve.
  final List<ApprovalRequest> pendingApprovals;

  const AgentState({
    this.isConnected = false,
    this.deviceId,
    this.telemetry = const TelemetryData(),
    this.thoughtSteps = const [],
    this.messages = const [],
    this.activePrompt,
    this.pendingApprovals = const [],
  });

  AgentState copyWith({
    bool? isConnected,
    String? deviceId,
    TelemetryData? telemetry,
    List<ThoughtStep>? thoughtSteps,
    List<Map<String, dynamic>>? messages,
    String? activePrompt,
    List<ApprovalRequest>? pendingApprovals,
  }) {
    return AgentState(
      isConnected: isConnected ?? this.isConnected,
      deviceId: deviceId ?? this.deviceId,
      telemetry: telemetry ?? this.telemetry,
      thoughtSteps: thoughtSteps ?? this.thoughtSteps,
      messages: messages ?? this.messages,
      activePrompt: activePrompt ?? this.activePrompt,
      pendingApprovals: pendingApprovals ?? this.pendingApprovals,
    );
  }
}

/// A tool call the desktop's safety gate wants a human "yes" for.
class ApprovalRequest {
  final String id;
  final String tool;
  final String reason;
  final String argsPreview;
  final int? tier;

  const ApprovalRequest({
    required this.id,
    required this.tool,
    required this.reason,
    required this.argsPreview,
    this.tier,
  });

  factory ApprovalRequest.fromJson(Map<String, dynamic> json) {
    final args = json['args'];
    String preview;
    try {
      preview = args is String ? args : const JsonEncoder.withIndent('  ').convert(args ?? {});
    } catch (_) {
      preview = args.toString();
    }
    return ApprovalRequest(
      id: json['id']?.toString() ?? '',
      tool: json['tool']?.toString() ?? 'unknown tool',
      reason: json['reason']?.toString() ?? '',
      argsPreview: preview.length > 600 ? '${preview.substring(0, 600)}…' : preview,
      tier: json['tier'] is int ? json['tier'] as int : int.tryParse('${json['tier']}'),
    );
  }
}

class AgentChatNotifier extends StateNotifier<AgentState> {
  final WebSocketClient _wsClient = WebSocketClient();
  Timer? _pingTimer;
  int _stepCounter = 0;
  bool _handshakeAcked = false;
  final Stopwatch _pingStopwatch = Stopwatch();

  StreamSubscription<Map<String, dynamic>>? _wsSub;

  AgentChatNotifier() : super(const AgentState()) {
    _wsSub = _wsClient.stream.listen((msg) {
      if (mounted) _handleIncomingMessage(msg);
    });
  }

  Future<void> connect(String wsUrl, {String? token, String? deviceId}) async {
    _handshakeAcked = false;
    final success = await _wsClient.connect(wsUrl, token: token, deviceId: deviceId ?? 'mobile_companion');
    if (!success) {
      _appendSystemMessage('Connection failed: could not open WebSocket to $wsUrl');
      return;
    }
    // Mark tentatively connected; handshake_ack from the server confirms.
    state = state.copyWith(isConnected: true, deviceId: deviceId ?? 'mobile_companion');
    _startPingLoop();
  }

  Future<void> disconnect() async {
    _pingTimer?.cancel();
    await _wsClient.disconnect();
    state = state.copyWith(isConnected: false);
  }

  void _startPingLoop() {
    _pingTimer?.cancel();
    _sendPing();
    _pingTimer = Timer.periodic(const Duration(seconds: 25), (_) => _sendPing());
  }

  void _sendPing() {
    if (state.isConnected) {
      _pingStopwatch
        ..reset()
        ..start();
      _wsClient.sendMessage({'type': 'ping'});
    }
  }

  Future<void> sendPrompt(String text, {ModelEngine? engine}) async {
    if (text.trim().isEmpty) return;

    // When targeting desktopBridge (or unspecified) and offline:
    if ((engine == null || engine.engineType == ModelEngineType.desktopBridge) && !state.isConnected) {
      _appendSystemMessage('Not connected. Open Remote Pairing to link the desktop engine, or select Cloud API in Models tab.');
      return;
    }

    final userMsg = {'sender': 'user', 'text': text.trim(), 'timestamp': DateTime.now().toIso8601String()};
    final newMessages = List<Map<String, dynamic>>.from(state.messages)..add(userMsg);

    _stepCounter += 1;
    final newStep = ThoughtStep(
      id: DateTime.now().millisecondsSinceEpoch.toString(),
      stepNumber: _stepCounter,
      title: 'Analyzing Prompt',
      detail: text.trim(),
      status: ThoughtStatus.running,
      timestamp: DateTime.now(),
    );

    state = state.copyWith(
      messages: newMessages,
      thoughtSteps: [newStep, ...state.thoughtSteps],
      activePrompt: text.trim(),
    );

    // If Cloud API or On-Device Llama engine:
    if (engine != null && engine.engineType != ModelEngineType.desktopBridge) {
      try {
        final buffer = StringBuffer();
        await for (final token in engine.streamInference(
          prompt: text.trim(),
          history: _historyBefore(newMessages),
        )) {
          buffer.write(token);
          _updateOrAppendAgentMessage(buffer.toString());
        }
        _finishStreamingMessage();
        _updateLastThoughtStatus(ThoughtStatus.completed);
      } catch (e) {
        _finishStreamingMessage();
        _appendSystemMessage('Engine execution error: $e');
        _updateLastThoughtStatus(ThoughtStatus.failed);
      }
      return;
    }

    _wsClient.sendMessage({
      'type': 'user_prompt',
      'content': text.trim(),
    });
  }

  void _updateOrAppendAgentMessage(String fullText) {
    if (state.messages.isNotEmpty &&
        state.messages.last['sender'] == 'agent' &&
        state.messages.last['_isStreaming'] == true) {
      final updated = List<Map<String, dynamic>>.from(state.messages);
      updated[updated.length - 1] = {
        'sender': 'agent',
        'text': fullText,
        '_isStreaming': true,
        'timestamp': updated.last['timestamp'],
      };
      state = state.copyWith(messages: updated);
    } else {
      final msg = {
        'sender': 'agent',
        'text': fullText,
        '_isStreaming': true,
        'timestamp': DateTime.now().toIso8601String(),
      };
      state = state.copyWith(messages: List<Map<String, dynamic>>.from(state.messages)..add(msg));
    }
  }

  /// Prior user/agent turns (excluding system notices and the new prompt),
  /// capped so requests stay small.
  List<ChatTurn> _historyBefore(List<Map<String, dynamic>> messages) {
    final turns = <ChatTurn>[];
    for (final m in messages.take(messages.length - 1)) {
      final text = m['text']?.toString() ?? '';
      if (text.isEmpty || text.startsWith('⚙️') || text.startsWith('✅')) continue;
      turns.add(ChatTurn(fromUser: m['sender'] == 'user', text: text));
    }
    return turns.length > 20 ? turns.sublist(turns.length - 20) : turns;
  }

  void _finishStreamingMessage() {
    if (state.messages.isNotEmpty && state.messages.last['_isStreaming'] == true) {
      final updated = List<Map<String, dynamic>>.from(state.messages);
      updated[updated.length - 1] = Map<String, dynamic>.from(updated.last)..remove('_isStreaming');
      state = state.copyWith(messages: updated);
    }
  }

  /// Answer a desktop approval request. The desktop rejects automatically if
  /// nobody answers within two minutes.
  void respondToApproval(String id, bool approved) {
    _wsClient.sendMessage({'type': 'confirmation_response', 'id': id, 'approved': approved});
    state = state.copyWith(
      pendingApprovals: state.pendingApprovals.where((a) => a.id != id).toList(),
    );
  }

  void _updateLastThoughtStatus(ThoughtStatus status) {
    if (state.thoughtSteps.isNotEmpty) {
      final updated = List<ThoughtStep>.from(state.thoughtSteps);
      updated[0] = updated[0].copyWith(status: status);
      state = state.copyWith(thoughtSteps: updated);
    }
  }

  void _appendAgentMessage(String text) {
    final msg = {'sender': 'agent', 'text': text, 'timestamp': DateTime.now().toIso8601String()};
    final newMessages = List<Map<String, dynamic>>.from(state.messages)..add(msg);
    state = state.copyWith(messages: newMessages);
  }

  void _appendSystemMessage(String text) {
    _appendAgentMessage('⚙️ $text');
  }

  void _markDisconnected([String? reason]) {
    _pingTimer?.cancel();
    _handshakeAcked = false;
    if (state.isConnected || state.pendingApprovals.isNotEmpty) {
      state = state.copyWith(isConnected: false, pendingApprovals: const []);
    }
    if (reason != null) {
      _appendSystemMessage(reason);
    }
  }

  void _handleIncomingMessage(Map<String, dynamic> msg) {
    final type = msg['type'];
    if (type == 'telemetry') {
      state = state.copyWith(telemetry: TelemetryData.fromJson(msg['data'] ?? {}));
    } else if (type == 'thought_step') {
      final step = ThoughtStep.fromJson(msg['data'] ?? msg);
      final updatedSteps = List<ThoughtStep>.from(state.thoughtSteps)..insert(0, step);
      state = state.copyWith(thoughtSteps: updatedSteps);
    } else if (type == 'agent_reply') {
      _appendAgentMessage(msg['content']?.toString() ?? '');
    } else if (type == 'handshake_ack') {
      _handshakeAcked = true;
      state = state.copyWith(
        isConnected: true,
        deviceId: msg['device_id']?.toString() ?? state.deviceId,
      );
      _startPingLoop();
    } else if (type == 'pong') {
      final rtt = _pingStopwatch.isRunning ? _pingStopwatch.elapsedMilliseconds : state.telemetry.pingMs;
      _pingStopwatch.stop();
      final telemetry = msg['telemetry'];
      final base = telemetry is Map<String, dynamic> ? TelemetryData.fromJson(telemetry) : state.telemetry;
      state = state.copyWith(telemetry: base.withPing(rtt));
    } else if (type == 'ack') {
      // Transport-level acknowledgement — no UI action needed.
    } else if (type == 'command_ack') {
      final response = msg['response'] ?? msg['message'] ?? msg['status'] ?? 'received';
      _appendAgentMessage('✅ Command ${msg['command'] ?? ''}: $response'.trim());
    } else if (type == 'confirmation_request') {
      final req = ApprovalRequest.fromJson(msg);
      if (req.id.isNotEmpty && !state.pendingApprovals.any((a) => a.id == req.id)) {
        state = state.copyWith(pendingApprovals: [...state.pendingApprovals, req]);
      }
    } else if (type == 'confirmation_closed') {
      final id = msg['id']?.toString();
      state = state.copyWith(
        pendingApprovals: state.pendingApprovals.where((a) => a.id != id).toList(),
      );
    } else if (type == 'command_error') {
      // After the handshake, a command_error rejects one command, not the pairing.
      if (_handshakeAcked) {
        _appendSystemMessage('Command rejected: ${msg['error'] ?? 'unauthorized'}');
        return;
      }
      _markDisconnected();
      _appendSystemMessage('Pairing rejected: ${msg['error'] ?? 'unauthorized'}. '
          'Re-scan the pairing QR code from Meridian-X desktop (Settings → Mobile Pairing).');
    } else if (type == 'backend_status') {
      _appendSystemMessage('Backend ${msg['status'] ?? 'unknown'}: ${msg['message'] ?? ''}'.trim());
    } else if (type == 'error') {
      _markDisconnected('Socket error: ${msg['message'] ?? 'unknown'}');
    } else if (type == 'disconnected' || type == 'raw') {
      if (type == 'disconnected') {
        _markDisconnected('Disconnected from desktop engine.');
      }
    }
  }

  @override
  void dispose() {
    _pingTimer?.cancel();
    _wsSub?.cancel();
    _wsClient.dispose();
    super.dispose();
  }
}

final agentChatProvider = StateNotifierProvider<AgentChatNotifier, AgentState>((ref) {
  return AgentChatNotifier();
});
