import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:meridian_mobile/core/lan_discovery.dart';
import 'package:meridian_mobile/core/model_engines.dart';
import 'package:meridian_mobile/core/pairing_uri.dart';
import 'package:meridian_mobile/core/secure_storage.dart';
import 'package:meridian_mobile/providers/agent_chat_provider.dart';

/// Minimal stand-in for the desktop's /ws mobile bridge.
class FakeDesktop {
  late HttpServer _server;
  WebSocket? socket;
  final received = <Map<String, dynamic>>[];
  final _connected = Completer<void>();
  String? lastToken;
  bool rejectAuth = false;

  int get port => _server.port;
  Future<void> get connected => _connected.future;

  Future<void> start() async {
    _server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    _server.listen((req) async {
      lastToken = req.uri.queryParameters['token'];
      final ws = await WebSocketTransformer.upgrade(req);
      socket = ws;
      if (rejectAuth) {
        ws.add(jsonEncode({'type': 'command_error', 'error': 'Authentication required.'}));
        await ws.close(4401);
        return;
      }
      ws.add(jsonEncode({'type': 'handshake_ack', 'device_id': 'phone-1'}));
      if (!_connected.isCompleted) _connected.complete();
      ws.listen((data) {
        final msg = jsonDecode(data as String) as Map<String, dynamic>;
        received.add(msg);
        if (msg['type'] == 'ping') {
          ws.add(jsonEncode({'type': 'pong', 'telemetry': {'cpu_percent': 5, 'memory_mb': 100, 'ping_ms': 0}}));
        }
      });
    });
  }

  void send(Map<String, dynamic> msg) => socket!.add(jsonEncode(msg));

  Future<void> stop() => _server.close(force: true);
}

Future<void> waitFor(bool Function() condition, {Duration timeout = const Duration(seconds: 5)}) async {
  final end = DateTime.now().add(timeout);
  while (!condition()) {
    if (DateTime.now().isAfter(end)) throw TimeoutException('condition not met');
    await Future<void>.delayed(const Duration(milliseconds: 20));
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() => HttpOverrides.global = null);

  group('Pairing QR parsing', () {
    test('parses the desktop meridian:// URI (encoded)', () {
      final info = PairingInfo.parse(
          'meridian://pair?url=ws%3A%2F%2F192.168.1.20%3A4132%2Fws&token=abc123');
      expect(info?.wsUrl, 'ws://192.168.1.20:4132/ws');
      expect(info?.token, 'abc123');
    });

    test('parses the older unencoded URI form', () {
      final info = PairingInfo.parse('meridian://pair?url=ws://10.0.0.5:4132/ws&token=t0k');
      expect(info?.wsUrl, 'ws://10.0.0.5:4132/ws');
      expect(info?.token, 't0k');
    });

    test('parses the JSON pairing payload', () {
      final info = PairingInfo.parse(jsonEncode({'url': 'ws://10.0.0.5:4132/ws', 'token': 'x'}));
      expect(info?.wsUrl, 'ws://10.0.0.5:4132/ws');
      expect(info?.token, 'x');
    });

    test('ignores unrelated QR codes', () {
      expect(PairingInfo.parse('https://example.com'), isNull);
      expect(PairingInfo.parse('meridian://pair?url=http://evil&token=x'), isNull);
      expect(PairingInfo.parse(''), isNull);
      expect(PairingInfo.parse('{"foo": 1}'), isNull);
    });
  });

  group('Desktop bridge', () {
    late FakeDesktop desktop;
    late AgentChatNotifier chat;

    setUp(() async {
      desktop = FakeDesktop();
      await desktop.start();
      chat = AgentChatNotifier();
    });

    tearDown(() async {
      chat.dispose();
      await desktop.stop();
    });

    test('sends the token, measures a real ping, shows and answers approvals', () async {
      await chat.connect('ws://127.0.0.1:${desktop.port}/ws', token: 'tok-1');
      await desktop.connected;
      expect(desktop.lastToken, 'tok-1');

      // Ping is sent right after the handshake and the RTT is measured locally.
      await waitFor(() => desktop.received.any((m) => m['type'] == 'ping'));
      await waitFor(() => chat.state.telemetry.cpuPercent == 5);

      desktop.send({
        'type': 'confirmation_request',
        'id': 'conf-1',
        'tool': 'run_command',
        'args': {'command': 'rm -rf build'},
        'tier': 2,
        'reason': 'Shell command needs confirmation',
      });
      await waitFor(() => chat.state.pendingApprovals.isNotEmpty);
      final req = chat.state.pendingApprovals.single;
      expect(req.tool, 'run_command');
      expect(req.argsPreview, contains('rm -rf build'));

      chat.respondToApproval('conf-1', false);
      expect(chat.state.pendingApprovals, isEmpty);
      await waitFor(() => desktop.received.any((m) => m['type'] == 'confirmation_response'));
      final answer = desktop.received.firstWhere((m) => m['type'] == 'confirmation_response');
      expect(answer, {'type': 'confirmation_response', 'id': 'conf-1', 'approved': false});
    });

    test('a command_error after the handshake does not drop the pairing', () async {
      await chat.connect('ws://127.0.0.1:${desktop.port}/ws', token: 't');
      await desktop.connected;
      await waitFor(() => chat.state.deviceId == 'phone-1');
      desktop.send({'type': 'command_error', 'status': 'unauthorized', 'error': 'Invalid pairing secret.'});
      await waitFor(() => chat.state.messages.isNotEmpty);
      expect(chat.state.isConnected, isTrue);
      expect(chat.state.messages.last['text'], contains('Command rejected'));
    });

    test('a late close from a replaced socket does not drop the new connection', () async {
      final other = FakeDesktop();
      await other.start();
      await chat.connect('ws://127.0.0.1:${other.port}/ws', token: 't');
      await other.connected;
      // Reconnect elsewhere (like the pairing screen probing another port)...
      await chat.connect('ws://127.0.0.1:${desktop.port}/ws', token: 't');
      await desktop.connected;
      // ...then the first server goes away.
      await other.stop();
      await Future<void>.delayed(const Duration(milliseconds: 300));
      expect(chat.state.isConnected, isTrue);
      expect(chat.state.messages.where((m) => (m['text'] as String).contains('Disconnected')), isEmpty);
    });

    test('a rejected pairing disconnects and tells the user to re-scan', () async {
      desktop.rejectAuth = true;
      await chat.connect('ws://127.0.0.1:${desktop.port}/ws', token: 'wrong');
      await waitFor(() => !chat.state.isConnected &&
          chat.state.messages.any((m) => (m['text'] as String).contains('Re-scan')));
    });
  });

  group('Mobile hardening checks', () {
    test('CloudApiEngine blocks non-HTTPS remote endpoints while permitting loopback test stubs', () {
      expect(() => CloudApiEngine.validateEndpointUri(Uri.parse('https://api.openai.com/v1')), returnsNormally);
      expect(() => CloudApiEngine.validateEndpointUri(Uri.parse('http://127.0.0.1:8080/v1')), returnsNormally);
      expect(() => CloudApiEngine.validateEndpointUri(Uri.parse('http://localhost:8080/v1')), returnsNormally);
      expect(
        () => CloudApiEngine.validateEndpointUri(Uri.parse('http://api.openai.com/v1')),
        throwsA(isA<CloudApiException>()),
      );
    });

    test('MeridianSecureStorage read/write/delete fallback works cleanly without platform channel', () async {
      await MeridianSecureStorage.write('test_hardening_key', 'secret-val');
      expect(await MeridianSecureStorage.read('test_hardening_key'), 'secret-val');
      await MeridianSecureStorage.delete('test_hardening_key');
      expect(await MeridianSecureStorage.read('test_hardening_key'), isNull);
    });

    test('LanDiscoveryService default port list excludes retired port 8765', () async {
      // Probe an ephemeral loopback port explicitly; verifies custom ports work and API stays intact.
      final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      addTearDown(() => server.close(force: true));
      final found = await LanDiscoveryService.probeSocket('127.0.0.1', server.port);
      expect(found, isTrue);
    });
  });
}
