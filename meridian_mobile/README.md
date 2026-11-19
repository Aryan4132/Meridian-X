# Meridian-X Mobile

Android companion for Meridian-X. It works on its own with your cloud API keys, or paired with the desktop app so prompts run on your PC's agent.

## What works

- **Cloud chat**: Gemini, Groq, OpenAI, Anthropic, DeepSeek and OpenRouter, called directly from the phone. Saving a key checks it and loads that provider's live model list (*Models → Cloud APIs → Change*).
- **Desktop pairing**: tap the QR icon, then **Scan QR from desktop**, and scan the code shown in the desktop app's *Mobile Pairing* screen. Actions that need approval on the PC appear on the phone as Approve / Reject cards.
- **Voice**: Android speech recognition → selected model → reply read aloud.
- **On-device models**: GGUF files are downloaded and verified into app storage, then run offline with llama.cpp through [`llamadart`](https://pub.dev/packages/llamadart) (MIT). The model loads on the first prompt, stays loaded, and is freed when you switch models. Generation runs in llamadart's worker isolate, so the UI stays responsive. The context window is the *Models* tab slider.

## Limits

- On-device inference runs on the CPU only (llama.cpp's Vulkan backend is experimental on Android and isn't bundled). arm64-v8a and x86_64 are supported; 32-bit ARM devices show a load error.
- The native runtime adds about 42 MB to the universal APK (37 MB of llama.cpp libraries, arm64 ships seven CPU-tuned variants). `flutter build apk --split-per-abi` gives smaller per-device APKs.
- The first build downloads llamadart's prebuilt, checksum-verified llama.cpp libraries, so it needs network access once.

## Build

```bash
flutter pub get
flutter test
flutter build apk --release   # build/app/outputs/flutter-apk/app-release.apk
```

Without `android/key.properties` (see `android/key.properties.example`), the release APK is signed with the debug key. That works for sideloading but not for the Play Store.

## Pairing over Wi-Fi

The desktop backend listens only on `127.0.0.1` by default. Set `MERIDIAN_BIND_HOST=0.0.0.0` in the desktop's `.env`, restart it, and allow port `4132` through the firewall. The emulator can reach a desktop on the same PC at `ws://10.0.2.2:4132/ws` without that change.

## Layout

| Path | What it does |
|---|---|
| `lib/core/model_engines.dart` | Cloud providers, model lists, GGUF downloads, on-device engine |
| `lib/core/on_device_runtime.dart` | llama.cpp runtime wrapper (load once, stream, unload) |
| `lib/core/websocket_client.dart` | Desktop WebSocket client |
| `lib/core/pairing_uri.dart` | Parses the pairing QR |
| `lib/providers/agent_chat_provider.dart` | Chat state, desktop messages, approvals |
| `lib/providers/voice_orb_provider.dart` | Speech recognition and text-to-speech |
| `lib/models/ram_telemetry.dart` | Device RAM from `/proc/meminfo` |
| `test/` | Unit and widget tests, incl. local HTTP/WebSocket fakes |
