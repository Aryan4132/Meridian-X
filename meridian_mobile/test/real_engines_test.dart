import 'dart:convert';
import 'dart:io';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:meridian_mobile/core/model_engines.dart';
import 'package:meridian_mobile/providers/agent_chat_provider.dart';
import 'package:meridian_mobile/views/chat_stream_view.dart';

/// Stands in for llama.cpp: records loads and messages, streams a canned reply.
class FakeRuntime implements OnDeviceRuntime {
  final List<(String, int)> loads = [];
  int actualLoads = 0;
  int unloads = 0;
  int chats = 0;
  List<String> reply = ['ok'];
  String? failWith;
  List<OnDeviceMessage>? lastMessages;
  int? lastMaxTokens;

  @override
  String? loadedPath;
  @override
  int? loadedContextLength;
  @override
  String? lastLoadError;
  @override
  String? lastLoadErrorPath;
  @override
  OnDeviceGenerationStats? lastStats;

  @override
  Future<void> ensureLoaded(String path, {required int contextLength}) async {
    loads.add((path, contextLength));
    if (loadedPath == path && loadedContextLength == contextLength) return;
    if (failWith != null) {
      lastLoadError = failWith;
      lastLoadErrorPath = path;
      throw OnDeviceLoadException(failWith!);
    }
    actualLoads++;
    loadedPath = path;
    loadedContextLength = contextLength;
    lastLoadError = null;
    lastLoadErrorPath = null;
  }

  @override
  Stream<String> chat(List<OnDeviceMessage> messages, {required int maxTokens}) async* {
    chats++;
    lastMessages = messages;
    lastMaxTokens = maxTokens;
    for (final t in reply) {
      yield t;
    }
  }

  @override
  Future<void> unload() async {
    unloads++;
    loadedPath = null;
    loadedContextLength = null;
  }
}

/// Local HTTP server standing in for HuggingFace and the cloud provider APIs.
class FakeServer {
  late HttpServer _server;
  final List<HttpRequest> requests = [];
  final List<String> bodies = [];
  Future<void> Function(HttpRequest req, String body) handler = (req, body) async {
    req.response.statusCode = 404;
  };

  String get base => 'http://127.0.0.1:${_server.port}';

  Future<void> start() async {
    _server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    _server.listen((req) async {
      final body = await utf8.decodeStream(req);
      requests.add(req);
      bodies.add(body);
      await handler(req, body);
      await req.response.close();
    });
  }

  Future<void> stop() => _server.close(force: true);
}

List<int> ggufBytes(int size) => [0x47, 0x47, 0x55, 0x46, ...List.filled(size - 4, 7)];

const _testModelId = 'qwen2.5-0.5b';

ModelDescriptor cloudModel(CloudProvider p) =>
    CuratedModelsCatalog.cloudModels.firstWhere((m) => m.cloudProvider == p);

Future<String> runEngine(CloudApiEngine engine, {List<ChatTurn> history = const []}) async =>
    (await engine.streamInference(prompt: 'Hello', history: history).toList()).join();

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  final server = FakeServer();
  late Directory tempDir;

  setUpAll(() async {
    // flutter_test replaces HttpClient with one that answers 400 to everything;
    // restore the real one so requests reach the local fake server.
    HttpOverrides.global = null;
    await server.start();
  });

  tearDownAll(() async => server.stop());

  setUp(() async {
    FlutterSecureStorage.setMockInitialValues({});
    tempDir = await Directory.systemTemp.createTemp('meridian_test_');
    EngineManagerController.modelsBaseDirectory = tempDir;
    EngineManagerController.downloadUrlOverrides.clear();
    CloudApiEngine.baseUrlOverrides.clear();
    server.requests.clear();
    server.bodies.clear();
  });

  tearDown(() async {
    EngineManagerController.modelsBaseDirectory = null;
    if (tempDir.existsSync()) await tempDir.delete(recursive: true);
  });

  group('On-device model downloads', () {
    Future<EngineManagerController> controllerFor(String path) async {
      EngineManagerController.downloadUrlOverrides[_testModelId] = '${server.base}$path';
      final c = EngineManagerController();
      await c.ready;
      return c;
    }

    ModelDescriptor modelIn(EngineManagerController c) =>
        c.state.onDeviceModels.firstWhere((m) => m.id == _testModelId);

    test('fresh install marks nothing as downloaded', () async {
      final c = EngineManagerController();
      await c.ready;
      expect(c.state.onDeviceModels.where((m) => m.isDownloaded), isEmpty);
    });

    test('downloads, verifies and stores a valid GGUF file', () async {
      final payload = ggufBytes(64 * 1024);
      server.handler = (req, body) async {
        req.response.contentLength = payload.length;
        req.response.add(payload);
      };
      final c = await controllerFor('/model.gguf');
      await c.startDownload(_testModelId);

      final file = EngineManagerController.getModelFile(_testModelId);
      expect(file.lengthSync(), payload.length);
      expect(EngineManagerController.isValidGguf(file), isTrue);
      expect(File('${file.path}.part').existsSync(), isFalse);
      expect(modelIn(c).isDownloaded, isTrue);
      expect(modelIn(c).downloadProgress, 1.0);
      expect(c.state.downloadErrors[_testModelId], isNull);

      // A new controller (app restart) sees the file on disk.
      final restarted = EngineManagerController();
      await restarted.ready;
      expect(modelIn(restarted).isDownloaded, isTrue);

      // Delete removes it.
      c.cancelDownload(_testModelId);
      expect(file.existsSync(), isFalse);
      expect(modelIn(c).isDownloaded, isFalse);
    });

    test('HTTP error leaves the model not downloaded and reports why', () async {
      server.handler = (req, body) async => req.response.statusCode = 404;
      final c = await controllerFor('/missing.gguf');
      await c.startDownload(_testModelId);

      expect(EngineManagerController.getModelFile(_testModelId).existsSync(), isFalse);
      expect(modelIn(c).isDownloaded, isFalse);
      expect(modelIn(c).downloadProgress, 0.0);
      expect(c.state.downloadErrors[_testModelId], contains('404'));
    });

    test('rejects a file that is not GGUF (e.g. an HTML error page)', () async {
      server.handler = (req, body) async => req.response.write('<html>rate limited</html>');
      final c = await controllerFor('/html');
      await c.startDownload(_testModelId);

      expect(EngineManagerController.getModelFile(_testModelId).existsSync(), isFalse);
      expect(modelIn(c).isDownloaded, isFalse);
      expect(c.state.downloadErrors[_testModelId], contains('not a valid GGUF'));
    });

    test('unreachable host reports an error instead of faking success', () async {
      EngineManagerController.downloadUrlOverrides[_testModelId] = 'http://127.0.0.1:1/x.gguf';
      final c = EngineManagerController();
      await c.ready;
      await c.startDownload(_testModelId);
      expect(modelIn(c).isDownloaded, isFalse);
      expect(c.state.downloadErrors[_testModelId], isNotNull);
    });
  });

  group('On-device engine', () {
    late FakeRuntime fake;
    final model = CuratedModelsCatalog.onDeviceModels.first;
    String modelPath() => EngineManagerController.getModelFile(model.id).path;
    void writeWeights() => EngineManagerController.getModelFile(model.id).writeAsBytesSync(ggufBytes(32));

    setUp(() {
      fake = FakeRuntime();
      OnDeviceLlamaEngine.runtime = fake;
    });

    test('asks for a download when weights are missing and loads nothing', () async {
      final engine = OnDeviceLlamaEngine(model);
      final out = (await engine.streamInference(prompt: 'Hi').toList()).join();
      expect(out, contains('not found on device storage'));
      expect(fake.loads, isEmpty);
      expect(await engine.checkHealth(), isFalse);
    });

    test('streams runtime tokens with system prompt, history and the slider context', () async {
      writeWeights();
      fake.reply = ['Hel', 'lo', '!'];
      final engine = OnDeviceLlamaEngine(model, contextLength: 1024);
      final tokens = await engine.streamInference(
        prompt: 'And now?',
        history: const [
          ChatTurn(fromUser: true, text: 'First question'),
          ChatTurn(fromUser: false, text: 'First answer'),
        ],
      ).toList();
      expect(tokens, ['Hel', 'lo', '!']);
      expect(fake.loads, [(modelPath(), 1024)]);
      expect(fake.lastMaxTokens, 512);
      final msgs = fake.lastMessages!;
      expect(msgs.map((m) => m.role).toList(), [
        OnDeviceRole.system,
        OnDeviceRole.user,
        OnDeviceRole.assistant,
        OnDeviceRole.user,
      ]);
      expect(msgs.map((m) => m.text).skip(1).toList(), ['First question', 'First answer', 'And now?']);
      expect(await engine.checkHealth(), isTrue);
    });

    test('buildEngine passes the context slider value to the on-device engine', () {
      final state = EngineManagerController().state.copyWith(activeModel: model);
      final engine = state.buildEngine(contextLength: 4096) as OnDeviceLlamaEngine;
      expect(engine.contextLength, 4096);
    });

    test('reuses the loaded model across engines and reloads on a new context size', () async {
      writeWeights();
      await OnDeviceLlamaEngine(model, contextLength: 2048).streamInference(prompt: 'a').toList();
      await OnDeviceLlamaEngine(model, contextLength: 2048).streamInference(prompt: 'b').toList();
      expect(fake.actualLoads, 1);
      await OnDeviceLlamaEngine(model, contextLength: 4096).streamInference(prompt: 'c').toList();
      expect(fake.actualLoads, 2);
      expect(fake.loadedContextLength, 4096);
    });

    test('a load failure gives a clear error, no generated text, and fails health', () async {
      writeWeights();
      fake.failWith = 'unsupported model architecture';
      final engine = OnDeviceLlamaEngine(model);
      final out = (await engine.streamInference(prompt: 'Hi').toList()).join();
      expect(out, startsWith('Could not load ${model.name}'));
      expect(out, contains('unsupported model architecture'));
      expect(fake.chats, 0);
      expect(await engine.checkHealth(), isFalse);
    });

    test('an empty generation is reported, not papered over', () async {
      writeWeights();
      fake.reply = [];
      final out = (await OnDeviceLlamaEngine(model).streamInference(prompt: 'Hi').toList()).join();
      expect(out, contains('without producing any text'));
    });

    test('long history is trimmed from the oldest end to fit the context', () {
      final history = [
        for (var i = 0; i < 40; i++) ChatTurn(fromUser: i.isEven, text: 'turn $i ${'x' * 300}'),
      ];
      final msgs = OnDeviceLlamaEngine.buildMessages(prompt: 'latest', history: history, promptBudgetTokens: 1024);
      expect(msgs.first.role, OnDeviceRole.system);
      expect(msgs.last.text, 'latest');
      expect(msgs.length, lessThan(history.length));
      expect(msgs[1].role, OnDeviceRole.user, reason: 'transcript must open with a user turn');
      expect(msgs[msgs.length - 2].text, startsWith('turn 39'));
    });

    test('switching away from the on-device model frees it', () async {
      writeWeights();
      final c = EngineManagerController();
      await c.ready;
      await c.selectModel(c.state.onDeviceModels.first);
      await c.state.buildEngine().streamInference(prompt: 'x').toList();
      expect(fake.loadedPath, modelPath());
      await c.selectModel(c.state.onDeviceModels.first);
      expect(fake.unloads, 0, reason: 're-selecting the loaded model keeps it');
      await c.selectModel(c.state.desktopModel);
      expect(fake.unloads, 1);
      expect(fake.loadedPath, isNull);
    });

    test('deleting the loaded model frees it', () async {
      writeWeights();
      await OnDeviceLlamaEngine(model).streamInference(prompt: 'x').toList();
      final c = EngineManagerController();
      await c.ready;
      c.cancelDownload(model.id);
      expect(fake.unloads, 1);
      expect(File(modelPath()).existsSync(), isFalse);
    });

    test('status line reflects download, load error, and loaded state', () async {
      final notDownloaded = model.copyWith(isDownloaded: false);
      expect(onDeviceStatusLine(notDownloaded, 2048, runtime: fake), contains('Download'));
      final downloaded = model.copyWith(isDownloaded: true);
      expect(onDeviceStatusLine(downloaded, 2048, runtime: fake), contains('first reply loads'));
      await fake.ensureLoaded(modelPath(), contextLength: 2048);
      expect(onDeviceStatusLine(downloaded, 2048, runtime: fake), startsWith('Running ${model.name} offline'));
      await fake.unload();
      fake.failWith = 'out of memory';
      await expectLater(fake.ensureLoaded(modelPath(), contextLength: 2048), throwsA(isA<OnDeviceLoadException>()));
      expect(onDeviceStatusLine(downloaded, 2048, runtime: fake), contains('failed to load: out of memory'));
    });
  });

  group('Cloud engines', () {
    test('missing key gives a clear error and sends nothing', () async {
      final out = await runEngine(CloudApiEngine(cloudModel(CloudProvider.gemini)));
      expect(out, contains('No API key configured'));
      expect(server.requests, isEmpty);
    });

    for (final p in [CloudProvider.openai, CloudProvider.groq, CloudProvider.deepseek, CloudProvider.openrouter]) {
      test('${p.name}: OpenAI-compatible request with history and chosen model', () async {
        CloudApiEngine.baseUrlOverrides[p] = server.base;
        server.handler = (req, body) async {
          req.response.headers.contentType = ContentType.json;
          req.response.write(jsonEncode({
            'choices': [
              {'message': {'role': 'assistant', 'content': 'Paris'}}
            ]
          }));
        };
        final out = await runEngine(
          CloudApiEngine(cloudModel(p), apiKey: 'k-123', apiModelId: 'picked-model'),
          history: const [ChatTurn(fromUser: true, text: 'Hi'), ChatTurn(fromUser: false, text: 'Hello!')],
        );
        expect(out, 'Paris');
        final req = server.requests.single;
        expect(req.uri.path, '/chat/completions');
        expect(req.headers.value('authorization'), 'Bearer k-123');
        final body = jsonDecode(server.bodies.single);
        expect(body['model'], 'picked-model');
        expect((body['messages'] as List).map((m) => m['role']), ['user', 'assistant', 'user']);
      });
    }

    test('gemini: key in header (not URL), history uses model role, default model alias', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.gemini] = server.base;
      server.handler = (req, body) async {
        req.response.write(jsonEncode({
          'candidates': [
            {
              'content': {
                'parts': [
                  {'text': 'Hel'},
                  {'text': 'lo'}
                ]
              }
            }
          ]
        }));
      };
      final out = await runEngine(
        CloudApiEngine(cloudModel(CloudProvider.gemini), apiKey: 'AIza-test'),
        history: const [ChatTurn(fromUser: false, text: 'earlier reply')],
      );
      expect(out, 'Hello');
      final req = server.requests.single;
      expect(req.uri.path, '/models/gemini-flash-latest:generateContent');
      expect(req.uri.query, isNot(contains('AIza')));
      expect(req.headers.value('x-goog-api-key'), 'AIza-test');
      final contents = jsonDecode(server.bodies.single)['contents'] as List;
      expect(contents.first['role'], 'model');
    });

    test('anthropic: required headers, fallbacks, and only text blocks are returned', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.anthropic] = server.base;
      server.handler = (req, body) async {
        req.response.write(jsonEncode({
          'stop_reason': 'end_turn',
          'content': [
            {'type': 'thinking', 'thinking': ''},
            {'type': 'text', 'text': 'Bonjour'}
          ]
        }));
      };
      final out = await runEngine(CloudApiEngine(cloudModel(CloudProvider.anthropic), apiKey: 'sk-ant-test'));
      expect(out, 'Bonjour');
      final req = server.requests.single;
      expect(req.uri.path, '/messages');
      expect(req.headers.value('x-api-key'), 'sk-ant-test');
      expect(req.headers.value('anthropic-version'), CloudApiEngine.anthropicVersion);
      expect(req.headers.value('anthropic-beta'), 'server-side-fallback-2026-07-01');
      final body = jsonDecode(server.bodies.single);
      expect(body['model'], 'claude-opus-5-5');
      expect(body['fallbacks'], 'default');
      expect(body.containsKey('temperature'), isFalse);
    });

    test('anthropic: refusal is reported, not shown as an empty reply', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.anthropic] = server.base;
      server.handler = (req, body) async {
        req.response.write(jsonEncode({
          'stop_reason': 'refusal',
          'stop_details': {'type': 'refusal', 'category': 'cyber', 'explanation': null},
          'content': []
        }));
      };
      final out = await runEngine(CloudApiEngine(cloudModel(CloudProvider.anthropic), apiKey: 'k'));
      expect(out, contains('declined'));
      expect(out, contains('cyber'));
    });

    test('provider error message is surfaced', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.groq] = server.base;
      server.handler = (req, body) async {
        req.response.statusCode = 404;
        req.response.write(jsonEncode({
          'error': {'message': 'The model `llama-3.1-8b-instant` has been decommissioned'}
        }));
      };
      final out = await runEngine(CloudApiEngine(cloudModel(CloudProvider.groq), apiKey: 'k'));
      expect(out, contains('HTTP 404'));
      expect(out, contains('decommissioned'));
    });
  });

  group('Live model lists', () {
    test('openai list keeps chat models only', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.openai] = server.base;
      server.handler = (req, body) async {
        req.response.write(jsonEncode({
          'data': [
            {'id': 'gpt-5.4-mini'},
            {'id': 'text-embedding-3-small'},
            {'id': 'gpt-4o-mini-tts'},
            {'id': 'o4-mini'},
            {'id': 'dall-e-3'},
          ]
        }));
      };
      final ids = await CloudApiEngine.listModels(CloudProvider.openai, 'k');
      expect(ids, ['gpt-5.4-mini', 'o4-mini']);
      expect(server.requests.single.uri.path, '/models');
    });

    test('gemini list keeps generateContent models and strips the prefix', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.gemini] = server.base;
      server.handler = (req, body) async {
        req.response.write(jsonEncode({
          'models': [
            {'name': 'models/gemini-flash-latest', 'supportedGenerationMethods': ['generateContent']},
            {'name': 'models/text-embedding-004', 'supportedGenerationMethods': ['embedContent']},
          ]
        }));
      };
      expect(await CloudApiEngine.listModels(CloudProvider.gemini, 'k'), ['gemini-flash-latest']);
    });

    test('refreshCloudModels replaces a retired model choice', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.groq] = server.base;
      server.handler = (req, body) async {
        req.response.write(jsonEncode({
          'data': [
            {'id': 'qwen/qwen3.6-27b'},
            {'id': 'openai/gpt-oss-120b'}
          ]
        }));
      };
      final c = EngineManagerController();
      await c.ready;
      await c.saveApiKey(CloudProvider.groq, 'k');
      await c.setCloudModelId(CloudProvider.groq, 'llama-3.1-8b-instant');

      final error = await c.refreshCloudModels(CloudProvider.groq);
      expect(error, isNull);
      expect(c.state.availableCloudModels[CloudProvider.groq], ['openai/gpt-oss-120b', 'qwen/qwen3.6-27b']);
      expect(c.state.modelIdFor(CloudProvider.groq), 'openai/gpt-oss-120b');

      // The choice and key survive a restart.
      final restarted = EngineManagerController();
      await restarted.ready;
      expect(restarted.state.modelIdFor(CloudProvider.groq), 'openai/gpt-oss-120b');
      expect(restarted.state.apiKeys[CloudProvider.groq], 'k');
    });

    test('refreshCloudModels reports a bad key', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.openai] = server.base;
      server.handler = (req, body) async {
        req.response.statusCode = 401;
        req.response.write(jsonEncode({'error': {'message': 'Incorrect API key provided'}}));
      };
      final c = EngineManagerController();
      await c.ready;
      await c.saveApiKey(CloudProvider.openai, 'bad');
      expect(await c.refreshCloudModels(CloudProvider.openai), contains('Incorrect API key'));
    });
  });

  group('Chat with cloud engine', () {
    test('sends earlier turns as history and finishes the streaming flag', () async {
      CloudApiEngine.baseUrlOverrides[CloudProvider.openai] = server.base;
      var n = 0;
      server.handler = (req, body) async {
        n++;
        req.response.write(jsonEncode({
          'choices': [
            {'message': {'content': 'answer $n'}}
          ]
        }));
      };
      final engine = CloudApiEngine(cloudModel(CloudProvider.openai), apiKey: 'k');
      final chat = AgentChatNotifier();
      await chat.sendPrompt('first question', engine: engine);
      await chat.sendPrompt('second question', engine: engine);

      final texts = chat.state.messages.map((m) => m['text']).toList();
      expect(texts, ['first question', 'answer 1', 'second question', 'answer 2']);
      expect(chat.state.messages.any((m) => m['_isStreaming'] == true), isFalse);

      final secondBody = jsonDecode(server.bodies.last);
      expect((secondBody['messages'] as List).map((m) => m['content']),
          ['first question', 'answer 1', 'second question']);
      chat.dispose();
    });
  });
}
