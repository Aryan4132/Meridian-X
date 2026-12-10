# 🪐 Meridian-X

## Autonomous Offline-First Desktop AI Agent & Workspace Companion

![Meridian-X Logo](logo.png)

[![Version](https://img.shields.io/badge/version-0.1.9-blueviolet)](https://github.com/Aryan4132/Meridian-X/releases)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux%20%7C%20Android-blue?logo=tauri&logoColor=white)](https://tauri.app)
[![Flutter](https://img.shields.io/badge/Flutter-v3.29%2B-02569B?logo=flutter&logoColor=white)](https://flutter.dev)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![Tauri](https://img.shields.io/badge/Tauri-v2-FFC131?logo=tauri&logoColor=white)](https://tauri.app)
[![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Meridian-X** is an autonomous, privacy-focused desktop AI agent and mobile companion built on **Tauri v2**, **React 19**, **FastAPI**, and **Flutter**. It empowers developers with on-device local ReAct reasoning loops, multi-tier security gates, Model Context Protocol (MCP) server integration, local RAG vector search, a 3D desktop companion overlay, and a standalone or desktop-companion Android app with direct cloud inference, voice chat, and QR pairing.

[🌐 Releases](https://github.com/Aryan4132/Meridian-X/releases) · [📱 Android APK](https://github.com/Aryan4132/Meridian-X/releases/latest) · [📖 Quick Start](#-quick-start) · [🏗️ Architecture](#%EF%B8%8F-architecture) · [🛡️ Security](#%EF%B8%8F-security--safety-gates)

---

## ✨ Key Capabilities

### 🧠 Autonomous ReAct Reasoning Engine

- **Reasoning Loop**: Asynchronous *Reason → Act → Observe* execution stream with live Server-Sent Events (SSE), cloud/local stop sequences, and mid-stream cancellation propagation.
- **Smart Routing & Tool Retrieval**: Word-boundary complexity routing and IDF-weighted `tool_indexer` retrieval with execution feedback scoring, keeping prompts compact (`<= 30` core tools in default prompt).
- **Multi-Model Support**: Powered by local models via Ollama (Qwen2.5-Coder, Llama 3, DeepSeek) or cloud APIs (OpenAI, Anthropic, Gemini, Groq, OpenRouter), backed by an offline deterministic eval harness (`src/core/agent_eval.py`).
- **Self-Healing & Auto-Correction**: Intercepts tool errors, syntax failures, and parameter mismatches automatically.

### 🛡️ Multi-Tier Safety & Execution Controls

- **Tier 0 (Read-Only)**: Parallel non-mutating operations (`read_file`, `list_directory`, `search_web`).
- **Tier 1 (Safe Mutations)**: Monitored file modifications and structured script runs.
- **Tier 2/3 (High-Risk Operations)**: Every call asks you first, on the desktop or on your paired phone. This covers shell commands, `run_python`, deletions and sending email or messages.
- **Shell allowlist**: Only plain read-only commands (`git status`, `ls`, `pwd`, …) run without asking; anything that chains, pipes or redirects needs approval.
- **Only you can relax the gate**: Unrestricted PC mode or `MERIDIAN_DISABLE_SYSTEM_GUARD=1`. Flags the model writes into tool arguments are ignored, and the security auditor rejects any reply it can't read clearly.

### 🔌 Model Context Protocol (MCP) Integration

- **Universal Tool Registry**: Seamlessly connects to external MCP tool servers (GitHub, PostgreSQL, Slack, Linear, Filesystem).
- **Dynamic Tool Injection**: Extends agent capabilities at runtime without restarting the service.

### 🦊 Interactive 3D Mascot & Desktop Overlay

- **Frameless Overlay HUD**: Compact desktop widget floating over applications with global key bindings (`Alt + M`, `Alt + V`).
- **Cognitive State Dynamics**: Real-time visual indicator reflecting agent status (Idle, Thinking, Executing, Error, Success).

### ⚡ Local Vector Memory & Codebase Graph (Neural RAG)

- **Document & Code Ingestion**: Parses PDF, Markdown, Python, DOCX, and JSON into a localized SQLite WAL database with vector embeddings, non-destructive `summarized = 1` conversation archival, and stateful semantic cache bypass.
- **Code Graph AST**: Parses symbol definitions, callers, callees, and change impact matrices.

### 📱 Meridian-X Mobile (Standalone & Desktop Companion)

- **Standalone cloud chat**: Talk to Google Gemini, Groq, OpenAI, Anthropic, DeepSeek or OpenRouter directly from the phone with your own API key. No PC needed. Saving a key checks it and loads that provider's live model list, so you pick from models that actually exist. Earlier turns are sent as context.
- **Desktop companion**: Scan the QR code in the desktop app's *Mobile Pairing* screen to connect. Prompts then run on your PC's agent, and any action that needs approval shows up on the phone as an Approve / Reject card.
- **Voice mode**: Android speech recognition with a live transcript and real mic levels. What you say goes to the selected model, and the reply is read aloud (toggle *Speak replies*).
- **On-device models**: Downloads GGUF models from Hugging Face into app storage (size and GGUF header checked), then runs them offline on the phone with llama.cpp (via [`llamadart`](https://pub.dev/packages/llamadart), MIT). Replies stream token by token using the model's own chat template, earlier turns are included, and the context window comes from the *Models* tab slider. Runs on the CPU on arm64 and x86_64 Android; 32-bit ARM phones get a clear load error.
- **Real device telemetry**: RAM figures come from the phone, and ping is the measured round trip to the desktop.

---

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph UI["🖥️ Presentation & Client Layer"]
        direction LR
        UI_MAIN["React 19 + TS Desktop UI<br/>(Tauri v2)"]
        UI_HUD["3D Mascot & Overlay HUD<br/>(Three.js)"]
        UI_MOBILE["Flutter Android App<br/>(Standalone / Companion)"]
    end

    subgraph GATEWAY["⚡ Backend Gateway & Security"]
        direction LR
        FASTAPI["FastAPI Async Core Engine"]
        SEC_GATE["Multi-Tier Security & Approval Gate"]
    end

    subgraph CORE["🧠 ReAct Autonomous Engine"]
        direction LR
        REACT["ReAct Loop<br/>(Reason ➔ Act ➔ Observe)"]
        HEAL["Self-Healing Corrector & Auditor"]
    end

    subgraph INTEGRATIONS["🔌 Extensions & Memory Layer"]
        direction LR
        subgraph TOOLS["🔌 Tool Integration & System Execution"]
            direction TB
            MCP["MCP Server Client Registry"]
            SYS_OPS["Desktop & System Automations"]
        end
        subgraph KNOWLEDGE["💾 Vector Memory & Code Graph"]
            direction TB
            VEC_DB["Turbovec Local Vector RAG"]
            AST_GRAPH["Codebase AST Knowledge Graph"]
        end
    end

    subgraph MODELS["🤖 Model Provider Layer"]
        direction LR
        OLLAMA["Local LLMs<br/>(Ollama / Qwen / Llama)"]
        CLOUD["Cloud LLMs<br/>(OpenAI / Anthropic / Gemini)"]
    end

    UI_MAIN <-->|"Tauri IPC / REST / SSE"| FASTAPI
    UI_HUD <-->|"State Sync"| FASTAPI
    UI_MOBILE -.->|"LAN WebSocket Pairing"| FASTAPI
    UI_MOBILE -->|"Direct REST & GGUF"| CLOUD
    FASTAPI --> SEC_GATE
    SEC_GATE --> REACT
    REACT <-->|"Retry & Fix"| HEAL

    REACT -->|"Dispatch Calls"| MCP
    REACT -->|"Execute Ops"| SYS_OPS
    REACT <-->|"Semantic Search"| VEC_DB
    REACT <-->|"Symbol & Graph Queries"| AST_GRAPH

    REACT <-->|"Inference Stream"| OLLAMA
    REACT <-->|"API Requests"| CLOUD

    TOOLS ~~~ MODELS
    KNOWLEDGE ~~~ MODELS

    classDef uiStyle fill:#e0f2fe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    classDef gatewayStyle fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#78350f
    classDef coreStyle fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#4c1d95
    classDef modelStyle fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
    classDef knowledgeStyle fill:#fce7f3,stroke:#db2777,stroke-width:2px,color:#831843
    classDef toolStyle fill:#fee2e2,stroke:#dc2626,stroke-width:2px,color:#7f1d1d

    class UI_MAIN,UI_HUD,UI_MOBILE uiStyle
    class FASTAPI,SEC_GATE gatewayStyle
    class REACT,HEAL coreStyle
    class OLLAMA,CLOUD modelStyle
    class VEC_DB,AST_GRAPH knowledgeStyle
    class MCP,SYS_OPS toolStyle
```

---

## 🚀 Quick Start

### Prerequisites

- **Python**: 3.11 or higher
- **Node.js**: v20 or higher
- **Flutter**: 3.29 or higher (optional, for mobile development)
- **Ollama** (optional for local LLMs): [ollama.com](https://ollama.com)

### 1. Installation

Clone the repository and run the automated setup script:

```bash
git clone https://github.com/Aryan4132/Meridian-X.git
cd Meridian-X
```

**Windows**:

```powershell
.\start_desktop.bat
```

**Linux / macOS**:

```bash
chmod +x start_desktop.sh
./start_desktop.sh
```

### 2. Development Run

To run the desktop frontend and backend in development mode:

```bash
# Terminal 1: Backend Service
python main.py

# Terminal 2: Frontend Desktop App
cd meridian_frontend
npm install
npm run dev
```

### 3. Mobile Companion & Standalone App (Android)

- **Download APK**: from the [latest release](https://github.com/Aryan4132/Meridian-X/releases/latest), or build it yourself (below).

Build and install with Flutter:

```bash
cd meridian_mobile
flutter pub get

# Run on connected handset / emulator
flutter run

# Build a release APK -> build/app/outputs/flutter-apk/app-release.apk
flutter build apk --release
```

```bash
adb install -r build/app/outputs/flutter-apk/app-release.apk
```

Without `android/key.properties` the release APK falls back to the debug key for local sideloading (set `MERIDIAN_STRICT_RELEASE_SIGNING=true` to fail unsigned release builds). See `android/key.properties.example`.

**Pairing with the desktop over Wi-Fi**: the backend and mobile bridge both bind to `127.0.0.1` by default. To let your phone connect:

1. Add `MERIDIAN_BIND_HOST=0.0.0.0` to `.env` and restart Meridian-X.
2. Allow port `4132` through the PC's firewall.
3. Open *Mobile Pairing* on the desktop and tap **Scan QR from desktop** in the app.

The QR code carries a pairing token derived from your `MERIDIAN_API_KEY`. Connections from other devices are rejected without it.

---

## 🛡️ Security & Safety Gates

- **Encrypted Credential Vault**: API keys, SMTP passwords, and MongoDB URIs are stored encrypted at rest via the AES-GCM local vault (`MeridianVault`), masked in `/api/profile/*` responses, and never written in plaintext to `.env`.
- **Loopback by Default**: Both `api.py` / `main.py` (`4132`) and `mobile_bridge_service.py` (`4133`) bind to `127.0.0.1` unless you set `MERIDIAN_BIND_HOST`. External requests require the API key, and WebSockets validate tokens or trusted local desktop origins.
- **CORS & Transport Hardening**: Bridge/API CORS is restricted to explicit desktop/local origins (`tauri://localhost`, `http://localhost:5173`, `127.0.0.1`); Android drops global user-installed CA trust and enforces HTTPS on remote cloud API endpoints.

---

## 🧪 Verification & CI/CD

GitHub Actions (`.github/workflows/verify.yml` and `release.yml`) validates every push/PR and tagged release across all platforms:

- **Backend**: `ruff check src --select F821,F601,B023,B006` and `pytest tests/` (hermetic temp-dir test isolation).
- **Frontend**: `npm --prefix meridian_frontend run build` (`tsc --noEmit && vite build`).
- **Mobile**: `flutter analyze` and `flutter test` (`meridian_mobile/`).

---

## 📜 License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for more details.
