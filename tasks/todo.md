# Task Checklist - Phase 2: Refactor God Files (Pure Split, Zero Behavior Changes)

## Completed - Phase 1 Hardening

- [x] Task 1: Consensus debate gate decoupling & unit test (`pytest meridian_backend/tests/test_consensus_gate.py` passes 8/8)
- [x] Task 2: Structured logging (eliminate bare `except Exception: pass`) across target files
- [x] Task 3: Unified audio streaming singleton in Mascot & Timeline
- [x] Task 4: Full verification gate run (23/23 tests green, frontend build clean)
- [x] Task 5: Phase 5 Workspace Hygiene & .gitignore fix

---

## Active - Phase 2: Refactor God Files

- [x] Task 2.1: Refactor `meridian_backend/src/core/proactive.py` (1,360 lines) into modular `src/core/proactive/` package
  - Acceptance:
    - `src/core/proactive/ergonomics.py`: Focus guardian, 20-20-20 eye strain, posture, hydration reminders.
    - `src/core/proactive/commits.py`: Git commit whisperer, workspace change tracker, daily/evening review digests.
    - `src/core/proactive/guard.py`: Background system monitoring, process immunity checks, memory leak detection.
    - `src/core/proactive/__init__.py`: Clean re-export of all public functions and state variables so `@patch("src.core.proactive.publish_nudge_sync")` and all existing imports work identically.
    - No file in `src/core/proactive/` exceeds 500 lines.
  - Verify: `pytest meridian_backend/tests/test_proactive*.py meridian_backend/tests/test_advanced_proactive.py meridian_backend/tests/test_multi_os.py` passes (32/32 green).

- [x] Task 2.2: Refactor `meridian_backend/src/core/loop.py` into Orchestrator + decoupled sub-modules
  - Acceptance:
    - `src/core/confirmations.py`: User approval gating, command risk classification, safety tier confirmation.
    - `src/core/llm_clients.py`: Model dispatch, client caching, GPU VRAM tracking.
    - `src/core/checkpoints.py`: Git snapshot state capture, rollback, checkpoint commit management.
    - `src/core/loop_planning.py`: HTP decomposition, MCTS branch scoring, prompt complexity routing, memory summarization.
    - `src/core/loop_executor.py`: Tool output anomaly checking, signature critique & healing, history compression, async tool execution.
    - `src/core/loop.py`: Orchestrator coordinating ReAct flow while preserving exact `run_react_agent_loop` signature and return values.
  - Verify: `pytest meridian_backend/tests/test_consensus_gate.py meridian_backend/tests/test_loop*.py meridian_backend/tests/test_day*.py meridian_backend/tests/test_sprint2_features.py` passes (58/58 green).

- [x] Task 2.3: Refactor `meridian_backend/api.py` (4,427 lines) into modular router package (`meridian_backend/api/`)
  - Acceptance:
    - `meridian_backend/api/chat.py`: Chat execution, live SSE loop streaming (`/api/chat`, `/api/chat/stream`).
    - `meridian_backend/api/voice.py`: Speech synthesis, transcription, duplex audio endpoints.
    - `meridian_backend/api/rag.py`: Document ingestion, Turbovec search, graph sync.
    - `meridian_backend/api/vault.py`: Secrets vault, credential rotation, AES encryption.
    - `meridian_backend/api/scheduler.py`: Task scheduler, CRON triggers, workflow triggers.
    - `meridian_backend/api/mcp.py`: Model Context Protocol server endpoints.
    - `meridian_backend/api/system.py`: Process guard, system health, telemetry, diagnostics.
    - `meridian_backend/api.py`: Orchestrator mounting sub-routers via `app.include_router(...)`.
    - No route paths, query params, schemas, or behaviors altered.
  - Verify: FastAPI app imports cleanly, endpoints respond identically, `pytest meridian_backend/tests/` passes.

- [x] Task 2.3.5: Refactor & Harden `meridian_backend/database.py` (1,736 lines) into modular `src/db/` package + Facade
  - Acceptance:
    - `src/db/connection.py`: SQLite connection factory with `@contextmanager` + WAL/PRAGMA + self-healing schema + test isolation.
    - `src/db/embeddings.py`: Multi-provider embedding generator (OpenAI, Ollama, FastEmbed, feature hashing fallback).
    - `src/db/vectors.py`: Turbovec index management, read/write thread locking, health checks, and quarantine.
    - `src/db/cache.py`: Thread-safe Tier-1 `_exact_match_cache` (`threading.RLock`) + Tier-2 vector cache (no write `DELETE` in read paths).
    - `src/db/profile.py`: Thread-safe user profile cache, Fernet encryption/decryption, user preferences, budget caps.
    - `src/db/rag.py`: Knowledge base chunking & semantic search.
    - `src/db/logs.py`: Task logs, background runs, thought logs, token spend tracking.
    - `src/db/contacts.py`: WhatsApp contacts management and resolution.
    - `src/db/memory.py`: Sleep cycle memory distillation.
    - `src/db/parsers.py`: Document extraction (`extract_text_from_file`).
    - `database.py`: Clean Facade re-exporting all symbols for 100% backward compatibility (shrunk from 1,736 lines to 98 lines).
    - No file in `src/db/` exceeds 250 lines.
  - Verify: `pytest tests/test_database.py ...` (36/36 passed clean).

- [x] Task 3.1: Local Model Stopping Tokens & Anti-Hallucination (`src/core/loop_stream.py`, `src/core/loop_parser.py`)
  - Acceptance:
    - Pass `stop=["</call>", "</call:"]` and `num_ctx: 8192` to Ollama chat stream options so models never emit hallucinated `<observation>` blocks.
    - Add parser guard in `StreamingXMLParser` to drop unprompted simulated observations.
  - Verify: Unit test verifies stop tokens passed in Ollama options and parser blocks simulated observations.

- [x] Task 3.2: Lazy Boot Daemon Lifecycle (`meridian_backend/api.py`, `src/voice/wakeword.py`)
  - Acceptance:
    - `wakeword`: Only start audio listener thread when `wakeword_enabled` is true in user profile/env. Provide clean toggle endpoint.
    - `p2p_node`: Guard behind `P2P_ENABLED` flag.
    - `smart_clipboard`: Guard behind `smart_clipboard_enabled` preference.
  - Verify: FastAPI startup completes in <1s without audio device or socket conflicts.

- [x] Task 3.3: Tool Registry Pruning & Consolidation (`src/tools/registry.py`)
  - Acceptance:
    - Retire legacy `play_youtube_music` and `verify_media_playing`.
    - Consolidate browser and scraper tools into best-in-class primary implementations.
    - Clean tool documentation signatures in `loop_stream.py`.
  - Verify: Tool count pruned, zero broken imports, all core tests green.

- [x] Task 3.4: Comprehensive Verification Gate
  - Acceptance: All test suites green across backend and frontend build clean.
  - Verify: `pytest meridian_backend/tests/`, `npm --prefix meridian_frontend run build`, `npx --prefix meridian_frontend tsc --noEmit`.

---

## Active - Sprint 39: Intelligence & Telemetry Suite

- [x] Task 39.1: Hybrid Sparse-Dense RAG with Reciprocal Rank Fusion (PL-08, PL-11)
  - Acceptance:
    - Pure-Python BM25 keyword matching + Turbovec dense embeddings in `src/db/rag.py` using Reciprocal Rank Fusion.
    - Expose `hybrid_search_knowledge_base(query, limit=5, bm25_weight=0.5)` returning top matches.
    - Re-export in `database.py`.
  - Verify: Pytest in `meridian_backend/tests/test_hybrid_rag.py` (3/3 passed).
  - Files: `meridian_backend/src/db/rag.py`, `meridian_backend/database.py`, `meridian_backend/tests/test_hybrid_rag.py`

- [x] Task 39.2: Live Browser-Use Mini-HUD Streaming & Viewport Frame API
  - Acceptance:
    - Add `browser_capture_b64()` in `src/tools/web_browser.py` returning base64 JPEG of current page.
    - Broadcast step events and frame in `BrowserUseAgent.run()`.
    - Expose `GET /api/browser/frame` in `meridian_backend/api.py`.
  - Verify: Pytest in `meridian_backend/tests/test_browser_frame.py` (3/3 passed).
  - Files: `meridian_backend/src/tools/web_browser.py`, `meridian_backend/src/tools/browser_use_agent.py`, `meridian_backend/api.py`

- [x] Task 39.3: Perception Stream to Proactive Nudges Bridge (PL-03, PL-04)
  - Acceptance:
    - In `src/api/perception.py`, bridge active window error sense and terminal crashes to `publish_nudge_sync`.
    - Expose endpoint `POST /api/perception/error-sense` triggering automated fix suggestions.
  - Verify: Pytest in `meridian_backend/tests/test_perception_bridge.py` (2/2 passed).
  - Files: `meridian_backend/src/api/perception.py`, `meridian_backend/tests/test_perception_bridge.py`

- [x] Task 39.4: Collapsible ReAct Step Accordions & Diff Viewer in Timeline (PL-19)
  - Acceptance:
    - Create `CodeDiffViewer.tsx` component in `meridian_frontend/src/components/ui/CodeDiffViewer.tsx` for colored unified diffs.
    - Enhance `Timeline.tsx` to group thought steps into structured accordions and render code diff blocks with `CodeDiffViewer`.
  - Verify: Frontend typecheck `npx tsc --noEmit` (passed with 0 errors) and build `npm run build`.
  - Files: `meridian_frontend/src/components/ui/CodeDiffViewer.tsx`, `meridian_frontend/src/views/Timeline.tsx`

- [x] Task 39.5: Heterogeneous Subagent Model Routing (PL-10)
  - Acceptance:
    - Resolve model provider (`ollama`, `openai`, `anthropic`, `gemini`, `deepseek`) and model source per subagent role in `src/core/swarm.py` and `src/api/swarm.py`.
    - Support per-role model bindings in `LobbyDebateRequest` and `SwarmAgent.execute`.
  - Verify: Pytest in `meridian_backend/tests/test_swarm_routing.py` (3/3 passed).
  - Files: `meridian_backend/src/core/swarm.py`, `meridian_backend/src/api/swarm.py`, `meridian_backend/tests/test_swarm_routing.py`

- [x] Task 39.6: Comprehensive Sprint 39 Verification & Quality Gate
  - Acceptance: All backend pytest suites pass 100%, frontend compiles with 0 errors.
  - Verify: `pytest meridian_backend/tests/` (19/19 passed), `npm --prefix meridian_frontend run build` (built cleanly).

---

## Completed - Sprint 40: System-Wide Polish, Performance & Resilience Suite

- [x] Task 40.1: Router & Lifespan Modular Extraction
  - Acceptance:
    - Create `meridian_backend/src/api/websockets.py` containing `/ws`, `/api/ws/mobile`, `/ws/agent-status`, and custom swagger docs.
    - Create `meridian_backend/src/core/lifespan.py` extracting all daemon startup/teardown logic.
    - Reduce `meridian_backend/api.py` to pure router aggregator (<250 lines).
  - Verify: FastAPI app starts cleanly, websocket routes intact, pytest passes.
  - Files: `meridian_backend/src/api/websockets.py`, `meridian_backend/src/core/lifespan.py`, `meridian_backend/api.py`

- [x] Task 40.2: Frontend Bundle Optimization & Reconnect HUD
  - Acceptance:
    - Lazy load Three.js Canvas / Mascot via `React.lazy` and `Suspense`.
    - Code-split `Settings`, `WorkflowBuilder`, `MemoryEditor`, `SwarmDebate`.
    - Add `ConnectionBanner.tsx` with live SSE/WebSocket auto-reconnect backoff indication.
  - Verify: `npx --prefix meridian_frontend tsc --noEmit` passes 0 errors, `npm --prefix meridian_frontend run build` produces smaller main chunk.
  - Files: `meridian_frontend/src/App.tsx`, `meridian_frontend/src/components/Mascot.tsx`, `meridian_frontend/src/components/ui/ConnectionBanner.tsx`

- [x] Task 40.3: Agent Concurrency Timeout & Subprocess Orphan Cleanup
  - Acceptance:
    - In `src/core/loop.py` (`interrupt_agent_loop`), terminate any child worker processes or browser instances.
    - In `src/core/loop_dispatcher.py`, bound concurrent Tier-0 tool executions with `asyncio.wait_for(..., timeout=15.0)`.
  - Verify: Pytest verifies interrupt terminates children and slow tools don't stall turn loop.
  - Files: `meridian_backend/src/core/loop.py`, `meridian_backend/src/core/loop_dispatcher.py`

- [x] Task 40.4: Native SQLite FTS5 for Hybrid RAG
  - Acceptance:
    - Create `knowledge_base_fts` virtual table using FTS5 in `src/db/connection.py`.
    - In `src/db/rag.py`, leverage SQLite FTS5 for C-level BM25 scoring with fallback to in-memory tokenizer.
  - Verify: Pytest verifies FTS5 creation and hybrid search integration.
  - Files: `meridian_backend/src/db/connection.py`, `meridian_backend/src/db/rag.py`

- [x] Task 40.5: Hardware-Backed Vault Master Key Resolution
  - Acceptance:
    - In `src/core/vault.py`, attempt OS keyring storage lookup with clean fallback to file/env.
  - Verify: Pytest verifies vault initialization and encryption/decryption works seamlessly.
  - Files: `meridian_backend/src/core/vault.py`

- [x] Task 40.6: Playwright Shadow DOM & Bounding Box Element Resolution
  - Acceptance:
    - In `src/tools/web_browser.py`, expand interactive element scanner to traverse open shadow roots and inspect bounding rects.
  - Verify: Pytest verifies shadow DOM elements detected.
  - Files: `meridian_backend/src/tools/web_browser.py`

- [x] Task 40.7: Comprehensive Sprint 40 Verification Gate
  - Acceptance: All pytest suites pass 100%, frontend compiles with 0 errors.
  - Verify: `pytest meridian_backend/tests/test_sprint40.py`, `npm --prefix meridian_frontend run build`.

---

## Active - Security, Network & Repo Hygiene Hardening

- [x] Task H1: Profile Secret Encryption, Redaction & `.env` Leak Fix
  - Acceptance:
    - `src/db/profile.py` encrypts `*_key`, `mongodb_uri`, `custom_llm_api_key`, tokens, passwords.
    - `src/api/deps.py` exports single `ENV_KEY_MAP` and `SECRET_PROFILE_KEYS`; `sync_model_settings` never writes secrets to `.env`.
    - `src/api/profile.py` masks secret values in `GET /api/profile/all` and `GET /api/profile/get`, ignores masked sentinel values on `POST /api/profile/save`, and never writes secrets to `.env`.
    - `src/api/system.py` redacts `MONGODB_URI` in `/api/system/diagnostics`.
    - `meridian_frontend/src/views/Settings.tsx` and `SetupWizard.tsx` do not store raw secrets in `localStorage` and preserve existing secrets when masked.
  - Files: `meridian_backend/src/db/profile.py`, `meridian_backend/src/api/deps.py`, `meridian_backend/src/api/profile.py`, `meridian_backend/src/api/system.py`, `meridian_frontend/src/views/Settings.tsx`, `meridian_frontend/src/startup/SetupWizard.tsx`

- [x] Task H2: Loopback Defaults, Bridge CORS & Keystore Hardening
  - Acceptance:
    - `main.py` defaults bind host to `127.0.0.1` (`MERIDIAN_BIND_HOST` override).
    - `meridian_backend/mobile_bridge_service.py` defaults bind host to `127.0.0.1` and replaces `allow_origins=["*"]` with explicit local origins (`MERIDIAN_BRIDGE_CORS_ORIGINS` override).
    - `build_mobile.py` removes hardcoded `meridian123` password, reading env vars or prompting/generating randomly.
  - Files: `main.py`, `meridian_backend/mobile_bridge_service.py`, `build_mobile.py`

- [x] Task H3: Safe Port Ownership Check in `ensure_port_available`
  - Acceptance:
    - `ensure_port_available()` in `src/api/deps.py` inspects owning process command/name before terminating, only killing Meridian listeners (or when `MERIDIAN_AUTO_KILL_PORT=1`).
  - Files: `meridian_backend/src/api/deps.py`

- [x] Task H4: Repo Hygiene, Portable Paths & SemVer Cleanup
  - Acceptance:
    - Remove `meridian_email_identity.md`, `setup_db.py`, `generated_repos/attention_is_all_you_need__transformer_/`, and duplicate `docs/notes/context.md`.
    - Replace hardcoded local user paths in `meridian_backend/api.spec`, `PROJECT_CONTEXT.md`, `meridian_extension/README.md`, and `docs/MARKETING_PLAYBOOK.md`.
    - Fix `CHANGELOG.md` SemVer ordering (`v1.0.0` below `v0.1.8`).
  - Files: `meridian_backend/api.spec`, `PROJECT_CONTEXT.md`, `meridian_extension/README.md`, `docs/MARKETING_PLAYBOOK.md`, `CHANGELOG.md`

- [x] Task H5: TDD Tests & Full Verification Gate
  - Acceptance:
    - Add unit tests in `meridian_backend/tests/test_security_hygiene_fixes.py` covering profile masking/secret preservation, no `.env` secret writes, loopback defaults, bridge CORS, `ensure_port_available` safety, and `api.spec` portable paths.
    - Run pytest on new + related security tests, plus `npx --prefix meridian_frontend tsc --noEmit` and `npm --prefix meridian_frontend run build`.


---

## Active - Codebase Consolidation, Clutter Removal & Frontend Chunk Split

- [x] Task C1: Remove empty/stale workspace clutter (`src/`, `agent/`, `meridian_backend/meridian_backend/`, `dummy_test_data_dir/`, `test_logging_dir/`, `temp_tools/`, `test_database_dir/`, `test_tools_dir/`, `docs/MARKETING_PLAYBOOK.md`).
- [x] Task C2: Deduplicate `normalize_ollama_host` & `is_local_loopback_host` into `src/core/config.py`; fix `workspace_orchestrator.py` `shell=False` and `p2p.py` loopback default.
- [x] Task C3: Extract `MascotCharacter.tsx` so `Mascot.tsx` splits into its own lazy Vite chunk cleanly.
- [x] Task C4: Prune `car_logbook.py`, `family_board.py`, `expense_pool.py`, `parental_controls.py` from `src/tools/`, `registry.py`, and `test_timeline_completion.py`.
- [x] Task C5: Clean ruff lint issues on modified files and run full verification gate (pytest + ruff + frontend build).


---

## Active - Runtime Bug Fixes, Lint Modernization, Bloat Pruning & Monolith Split

- [x] Task E1: Fix `F821` (`logging_config.py`, `ollama_manager.py`, `recording.py`), `F601` (`registry.py`), `B006` (`audit_logger.py`), `B023` (`documents.py`, `telegram_bridge.py`).
- [x] Task E2: Run targeted `ruff check --fix` across non-facade backend files (`src/`).
- [x] Task E3: Prune `habit_tracker.py`, `photo_organizer.py`, `day_planner.py` from `src/tools/`, `registry.py`, and `test_timeline_completion.py`.
- [x] Task E4: Split `Timeline.tsx` (extract `TimelineMarkdown.tsx` & `TimelineWidgets.tsx`) and `web_browser.py` (extract `web_browser_dom.py`).
- [x] Task E5: Add regression tests in `test_security_hygiene_fixes.py` and run full verification gate (pytest, ruff, tsc, vite build).


---

## Active - AI Agent Loop, Retrieval, Memory & Eval Improvements

- [x] Task AI-1: Write failing TDD + eval tests in `meridian_backend/tests/test_ai_improvements.py` and `meridian_backend/tests/test_agent_eval.py`.
- [x] Task AI-2: Fix `loop.py` and `loop_planning.py` (turn-1 self-question gate, smarter `detect_complex_prompt`, word-boundary `route_model_by_complexity`, single `preheat_tool` per call, `session_ev` mid-stream interrupt, `estimate_token_count` budget).
- [x] Task AI-3: Trim `CORE_TOOLS_LIST` + add cloud `stop` tokens + native schema helpers in `loop_stream.py`; upgrade `tool_indexer.py` with IDF + `record_tool_outcome` wired from `loop_dispatcher.py`.
- [x] Task AI-4: Add `should_bypass_semantic_cache` in `src/db/cache.py` + `loop.py`, and non-destructive `summarized = 1` distillation in `src/db/connection.py` + `loop_planning.py` + `loop.py`.
- [x] Task AI-5: Implement `src/core/agent_eval.py` benchmark runner and run full verification gate (pytest + ruff + frontend build).


---

## Active - Final CI, Batch Script, MCTS Gate & Settings Cleanup

- [x] Task P1: Enforce `F821,F601,B023,B006` hard gate in `.github/workflows/verify.yml`.
- [x] Task P2: Remove blind port `8765` / port-based kill from `restart_backend.bat`.
- [x] Task P3: Gate `score_candidate_branch` behind `MERIDIAN_MCTS_SCORING=1` in `src/core/loop_dispatcher.py`.
- [x] Task P4: Extract `profileSync.ts` helper for `Settings.tsx` and `SetupWizard.tsx`.
- [x] Task P5: Run final ruff, pytest (including `test_research_optimization.py`), and frontend build gates.
