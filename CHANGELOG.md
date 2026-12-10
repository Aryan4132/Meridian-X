# 📜 Meridian-X Changelog

All notable changes to the Meridian-X autonomous desktop companion ecosystem are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.1.9] — 2026-12-10

### Security & Privacy
- Encrypted sensitive profile secrets (`*_key`, `smtp_password`, `mongodb_uri`) at rest in SQLite via `MeridianVault`, masked secret values on `/api/profile/all` & `/api/profile/get`, and stopped writing secrets in plaintext to `.env`.
- Defaulted `main.py`, `mobile_bridge_service.py`, and `P2PSyncNode` to `127.0.0.1` instead of `0.0.0.0`, replaced wildcard bridge CORS with explicit local/Tauri origins, removed hardcoded keystore password defaults in `build_mobile.py`, and prevented blind port-killing on `4132`/`8765` in `deps.py` and `restart_backend.bat`.
- Hardened `meridian_mobile`: removed global `<certificates src="user" />` trust in `network_security_config.xml`, enforced HTTPS on remote cloud endpoints in `CloudApiEngine.validateEndpointUri`, narrowed `MeridianSecureStorage` fallback to `MissingPluginException` / `UnimplementedError`, and added `MERIDIAN_STRICT_RELEASE_SIGNING=true` support in `build.gradle.kts`.

### AI Engine & Retrieval
- Improved agent turn latency and routing: gated `run_self_question_check` to turn 1 before tool execution, deduplicated `preheat_tool` per turn, honored mid-stream cancellation (`session_ev`), fixed `detect_complex_prompt` question over-triggering, and replaced substring model routing with word-boundary matching.
- Upgraded `tool_indexer` with IDF weighting and `record_tool_outcome` feedback scoring, added cloud stop sequences (`</call>`, `</observation>`, `</tool_call>`), gated MCTS branch scoring behind `MERIDIAN_MCTS_SCORING=1`, added stateful semantic-cache bypass (`should_bypass_semantic_cache`), switched memory summarization to non-destructive `summarized = 1` archival, and added offline `agent_eval.py` benchmarks.

### Cleanup, Refactoring & CI/CD
- Removed novelty lifestyle bloat tools (`car_logbook.py`, `family_board.py`, `expense_pool.py`, `parental_controls.py`, `habit_tracker.py`, `photo_organizer.py`, `day_planner.py`), scratch/stale artifacts (`meridian_email_identity.md`, `setup_db.py`, `generated_repos/`, duplicate `docs/notes/context.md`, `docs/MARKETING_PLAYBOOK.md`, `meridian_mobile/android/app/bin/`, orphan Dart views), and hardcoded local user paths.
- Split oversized modules (`web_browser_dom.py`, `MascotCharacter.tsx`, `TimelineMarkdown.tsx`, `TimelineCards.tsx`, `profileSync.ts`, mobile `model_catalog.dart`, `cloud_api_engine.dart`, `model_hub_cards.dart`) and fixed Ruff `F821`/`F601`/`B023`/`B006` bugs across backend and `TOOL_REGISTRY`.
- Hardened `.github/workflows/verify.yml` and `.github/workflows/release.yml` (fast `verify-tag` preflight, Ruff error gates, `--timeout=60`, matching `--lf` exclusions, Flutter cache/tests on release, and hermetic backend test isolation across 581 pytest cases + 65 Flutter tests).

---

## [0.1.8] — 2026-12-01

### Security
- Safety gate: every tier 2+ tool call (shell, `run_python`, deletions, outgoing email/messages) now asks first. Shell commands run unasked only if they match a read-only allowlist with no chaining or redirection.
- Model-written `force` / `bypass_guard` arguments no longer skip approval. Only Unrestricted mode or `MERIDIAN_DISABLE_SYSTEM_GUARD=1` relaxes the gate.
- The LLM security auditor rejects any reply without a clear `DECISION: APPROVED`, and is told to treat tool arguments as untrusted.
- The backend binds to `127.0.0.1` by default (`MERIDIAN_BIND_HOST` to opt into LAN).
- Every WebSocket (`/ws`, `/api/ws/mobile`, `/ws/agent-status`, `/api/browser/extension`) needs a token unless the connection comes from the desktop app on the same machine. The mobile "open LAN" mode is removed.
- `/api/network/endpoints` is no longer public. The shared `meridian_local_pair` pairing token is replaced by a hash of `MERIDIAN_API_KEY`.

### Mobile
- Cloud providers fixed. Four of five were calling retired model IDs. The app now loads each provider's live model list, adds OpenRouter, sends earlier turns as context, and puts the Gemini key in a header instead of the URL.
- GGUF downloads are verified (size + header) and stored in app storage. Failures show an error instead of writing a fake file. Fresh installs no longer claim a model is downloaded.
- Real QR pairing scanner, and desktop approval requests shown on the phone as Approve / Reject cards.
- Real voice mode (Android speech recognition + text-to-speech), real RAM figures and real ping.
- On-device inference works. Downloaded GGUF models run offline on the phone with llama.cpp (`llamadart` 0.17.5, MIT, CPU backend, arm64 and x86_64). Tokens stream in from a worker isolate, the model's own chat template and earlier turns are used, the context size follows the Models tab slider, and the model is loaded once and freed when you switch. The universal APK grows by about 42 MB.
- Removed fake features: canned on-device replies, the camera "vision scanner", and the made-up search/battery tool runner.
- Fixed stale-socket events: a late close from a replaced connection no longer marks a new one disconnected.
- Phone `command` messages run as agent requests through the safety gate. They used to echo back.
- Upgraded `web_socket_channel` to 3.x and `speech_to_text` to 7.x (6.x used `jcenter()`, which Gradle 9 removed).

### Fixed
- `GET /api/system/startup-status` lists background services that failed to start.
- About 250 silent `except: pass` blocks now log at debug level.
- The backend console handles emoji on Windows (UTF-8 output).
- Runtime data (`src/data/`) is no longer tracked in git.
- Release workflow uploads the APK as `meridian-x_mobile-<tag>.apk` and fails if no APK was built.
- `bump_version.py` also updates `system.py`, `pyproject.toml`, `NavRail.tsx`, `PROJECT_CONTEXT.md` and the Flutter version.

---

## [0.1.7-milestone] — Day 30 Feature Milestone — 2026-11-12

### 🚀 Highlights & Production Readiness
- **Complete 30-Day Architecture Roadmap**: Fully test-verified implementation from Day 1 foundational performance engines up to Day 30 turnkey production distribution.
- **Enterprise Cyber Defense Suite**: DoD 5220.22-M secure multi-pass file shredder (`secure_shredder.py`), zero-trust DNS inspection (`dns_shield.py`), and HMAC merkle audit logging (`audit_logger.py`).
- **Autonomous Butler & Concierge**: Executive morning/evening rituals (`butler_ritual.py`), Home Assistant / MQTT smart home controls (`home_assistant.py`), dietary-aware dining & transit buffer calculator (`concierge_agent.py`), and dynamic formality tone modulation (`butler_etiquette.py`).
- **Cross-Device Mesh & Android ADB**: Universal P2P clipboard sync, task handoff sessions (`device_handoff.py`), remote Android tap/swipe gesture automation (`android_automation.py`), and real-time battery/storage mesh telemetry (`device_sentinel.py`).
- **Lifestyle & Family Logistics**: Vehicle service predictor (`car_logbook.py`), shared family board & chore assigner (`family_board.py`), photo deduplication (`photo_organizer.py`), composite routine composer (`routine_composer.py`), shared expense settlement calculator (`expense_pool.py`), parental screen time guard (`parental_controls.py`), and habit streak tracker (`habit_tracker.py`).
- **Real-Time Voice & Spatial Vision Sentinels**: Sub-250ms streaming STT chunking, 128/192-dim neural speaker biometrics (`voice_biometrics.py`), full-duplex WebRTC AEC barge-in interruption (`duplex.py`), OpenCV/MediaPipe facial landmark presence tracker (`vision_face.py`), and RTSP YOLOv8 room entry detector (`camera_sentinel.py`).
- **Universal System Doctor CLI (`doctor.py`)**: Standalone diagnostic & auto-repair suite probing Python runtime, PyTorch/ONNX, PortAudio, SQLite WAL schemas, Ollama daemon, and open network ports with `--fix` healing.
- **Turnkey Production Stacks & Native Chrome Extension**: Single-command Docker Compose deployment with automated Caddy SSL reverse proxy (`docker-compose.prod.yml`), signed release Android APK builder (`build_mobile.py`), and Chrome Manifest V3 extension bridge (`meridian_extension/`).

---

## [0.1.7] — 2026-10-21

### Added
- Native Chrome Extension Bridge (Manifest V3) for non-locking browser automation in user sessions.
- Hybrid sparse-dense RAG using Reciprocal Rank Fusion and Turbovec local embeddings.
- Dynamic tool retrieval and argument auto-healing engine in agent loop.
- Explainable Issue Cards in frontend Timeline with 1-click automatic remediation.

---

## [0.1.6] — 2026-08-23

### Added
- Full-duplex voice engine with continuous conversation window and instant barge-in.
- WhatsApp Web persistent session automation and cross-platform message dispatch.
- Ephemeral sandboxed code runner with CPU/memory resource boundaries.
- Offline Tree-Sitter AST codebase dependency graph.

