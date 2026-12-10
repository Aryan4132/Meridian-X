"""
loop_planning.py — Hierarchical Task Planning, complexity routing, MCTS candidate scoring, and memory distillation.
"""
import asyncio
import json
import logging
import os
import re
import time
from collections.abc import AsyncGenerator
from typing import Any

from database import get_auditor_model
from src.core.llm_clients import get_cached_ollama_client


_COMPLEX_HTP_RE = re.compile(
    r"\b(build|setup|implement|deploy|architecture|design and create|create a complete|pipeline|scaffold)\b"
)
_QUESTION_PREFIX_RE = re.compile(
    r"^\s*(what|how|why|when|where|who|which|explain|describe|show|is|can|does|do)\b"
)
_COMPLEX_ROUTE_RE = re.compile(
    r"\b(refactor|architect|design a|write a full|complex|optimize|security audit|vulnerability|performance analysis|benchmark)\b"
)
_SIMPLE_ROUTE_RE = re.compile(
    r"\b(what is|current time|date|cpu|ram|disk|battery|temperature|process|kill|ping|say|hello|hi|clear)\b"
)


def detect_complex_prompt(prompt: str) -> bool:
    p = (prompt or "").strip().lower()
    if not p:
        return False
    has_multi_step = ("\n" in p) or (";" in p) or (" and then " in p) or (" and implement " in p)
    if _QUESTION_PREFIX_RE.match(p) and not has_multi_step and len(p) <= 350:
        return False
    if len(p) > 350 and (has_multi_step or " and " in p):
        return True
    return bool(_COMPLEX_HTP_RE.search(p))


async def decompose_goal_to_checklist(prompt: str, client: Any = None, model: str | None = None) -> list[dict[str, Any]]:
    if model is None:
        try:
            from database import get_brain_model
            model = get_brain_model()
        except Exception:
            model = get_auditor_model()
    decomp_prompt = (
        "You are the Meridian Project Manager. Decompose the user's goal into a logical list of sub-tasks (maximum 4).\n"
        f"Goal: {prompt}\n\n"
        "Return ONLY a JSON list of tasks, where each task is an object with \"id\" (int) and \"description\" (str). "
        "Do NOT include markdown block wrapping. Example response: [{\"id\": 1, \"description\": \"Create file a.py\"}, {\"id\": 2, \"description\": \"Write tests\"}]"
    )
    try:
        from src.core.llm_provider import call_llm
        text = await asyncio.wait_for(
            call_llm([{"role": "user", "content": decomp_prompt}], model=model),
            timeout=60.0
        )
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`").replace("json\n", "").strip()
        tasks = json.loads(text)
        if isinstance(tasks, list):
            return tasks
    except Exception as e:
        print("[HTP] Failed to decompose goal, falling back to single loop:", e)
    return []


async def score_candidate_branch(tool_name: str, args_str: str, history: list[dict[str, str]], client: Any = None, model: str | None = None) -> float:
    if model is None:
        try:
            from database import get_brain_model
            model = get_brain_model()
        except Exception:
            model = get_auditor_model()
    prompt = (
        f"You are the Monte Carlo Tree Search evaluator. Score the proposed action from 0.0 (fails/dangerous/unlikely to succeed) to 1.0 (highly successful/safe/optimal).\n"
        f"Goal/History context length: {len(history)} turns.\n"
        f"Proposed Action: Call tool '{tool_name}' with args: {args_str}\n\n"
        f"Output ONLY the numeric score (e.g. 0.85). Do not include any text or commentary."
    )
    try:
        from src.core.llm_provider import call_llm
        val_str = await call_llm([{"role": "user", "content": prompt}], model=model)
        val_str = val_str.strip()
        score = float(re.findall(r"[-+]?\d*\.\d+|\d+", val_str)[0])
        return min(max(score, 0.0), 1.0)
    except Exception:
        return 0.5


async def run_self_question_check(goal: str, history: list[dict[str, str]], client: Any = None, model: str | None = None) -> tuple[bool, str]:
    if model is None:
        try:
            from database import get_brain_model
            model = get_brain_model()
        except Exception:
            model = get_auditor_model()
    check_prompt = (
        f"Goal: {goal}\n"
        f"Recent History turns: {len(history)}.\n"
        "Are the exact paths, parameters, and environment dependencies verified? Or are you about to assume details?\n"
        "Answer ONLY 'YES' if they are verified, or 'NO' if they are not verified."
    )
    try:
        from src.core.llm_provider import call_llm
        ans = await call_llm([{"role": "user", "content": check_prompt}], model=model)
        ans = ans.strip().upper()
        if "NO" in ans:
            return False, "You do not have verified information. You MUST run search or observation commands first (e.g. read_file, dir_list, grep_search) to inspect paths and verify details before making assumptions."
        return True, ""
    except Exception:
        return True, ""


def route_model_by_complexity(prompt: str, brain_model: str, model_source: str = "local") -> str:
    """Assess task complexity and route to a lightweight model for simple requests, or standard brain model for complex reasoning."""
    if model_source == "cloud":
        return brain_model
    p = (prompt or "").lower()

    if _COMPLEX_ROUTE_RE.search(p) or len(p) > 300:
        print(f"[Model Router] Complex task detected. Routing to brain model: '{brain_model}'")
        return brain_model

    if _SIMPLE_ROUTE_RE.search(p):
        try:
            from database import get_user_profile
            sqlite_model = get_user_profile("meridian_auditor_model")
            if sqlite_model:
                print(f"[Model Router] Simple task detected. Routing to fast model: '{sqlite_model}'")
                return str(sqlite_model)
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)
        fallback_fast = os.environ.get("MERIDIAN_FAST_MODEL") or get_auditor_model()
        print(f"[Model Router] Simple task detected. Routing to fast fallback model: '{fallback_fast}'")
        return fallback_fast
        
    return brain_model


def resolve_route_for_task(
    prompt: str,
    default_model: str,
    default_provider: str,
    default_source: str = "cloud"
) -> tuple[str, str, str, str]:
    """
    Dynamically routes a prompt to a specialized model, provider, and source
    based on cognitive mode classification and user multi-mode configuration.
    Returns: (mode, resolved_model, resolved_provider, resolved_source)
    """
    from database import get_task_model_routes, get_task_routing_enabled
    from src.core.mode import classify_mode

    mode = classify_mode(prompt)
    if not get_task_routing_enabled():
        return mode, default_model, default_provider, default_source

    routes = get_task_model_routes()
    route = routes.get(mode)
    if not route or not isinstance(route, dict):
        return mode, default_model, default_provider, default_source

    target_provider = (route.get("provider") or default_provider).lower().strip()
    target_model = route.get("model") or default_model
    target_source = route.get("source") or ("local" if target_provider == "ollama" else "cloud")

    # If target provider is cloud/API, check if an API key exists
    if target_source in ("cloud", "api") and target_provider not in ("ollama", "local"):
        try:
            from src.core.llm_provider import get_api_key
            key = get_api_key(target_provider)
            if not key:
                print(f"[MultiMode Router] Missing API key for routed provider '{target_provider}'. Falling back to default '{default_provider}'.")
                return mode, default_model, default_provider, default_source
        except Exception as e:
            print(f"[MultiMode Router] Error validating key for '{target_provider}': {e}. Falling back.")
            return mode, default_model, default_provider, default_source

    return mode, target_model, target_provider, target_source


async def run_memory_summarization_background(ollama_host: str):
    """Distills episodic conversations into facts in the knowledge graph in the background."""
    try:
        from database import get_sqlite_conn
        conn = get_sqlite_conn()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, timestamp, role, content FROM conversations "
            "WHERE COALESCE(summarized, 0) = 0 ORDER BY timestamp ASC"
        )
        rows = cursor.fetchall()
        conn.close()
        
        valid_records = [dict(r) for r in rows]
        if len(valid_records) < 20:
            return
            
        distill_set = valid_records[:20]
        
        conversation_log = ""
        for item in distill_set:
            conversation_log += f"{item.get('role', 'user')}: {item.get('content', '')}\n"
            
        client = get_cached_ollama_client(ollama_host)
        prompt = (
            "Analyze the conversation log below. Extract key persistent facts about the user's "
            "preferences, workflows, or project details as a JSON list. "
            "Each item must be: {\"subject\": \"...\", \"predicate\": \"...\", \"object\": \"...\"}\n"
            "Keep facts simple and short. Return ONLY valid JSON array.\n\n"
            f"Log:\n{conversation_log}"
        )
        
        from database import get_brain_model
        fallback_model = get_auditor_model()
        try:
            res = client.generate(model=fallback_model, prompt=prompt)
        except Exception:
            model = get_brain_model()
            res = client.generate(model=model, prompt=prompt)

        text = (res.response if hasattr(res, "response") else res.get("response", "")).strip()

        if text.startswith("```"):
            text = text.strip("`").replace("json\n", "").strip()
            
        try:
            facts = json.loads(text)
            from src.tools.knowledge import kg_add_fact
            for f in facts:
                if f.get("subject") and f.get("predicate") and f.get("object"):
                    kg_add_fact(f["subject"], f["predicate"], f["object"])
            
            conn = get_sqlite_conn()
            cursor = conn.cursor()
            ids_to_mark = [r["id"] for r in distill_set]
            placeholders = ",".join("?" for _ in ids_to_mark)
            cursor.execute(f"UPDATE conversations SET summarized = 1 WHERE id IN ({placeholders})", tuple(ids_to_mark))
            conn.commit()
            conn.close()
            print(f"[Memory Summarizer] Distilled {len(distill_set)} episodic turns into facts (archived in place).")
        except Exception as je:
            print("[Memory Summarizer] JSON parse error on response:", je, text)
    except Exception as e:
        print("[Memory Summarizer] Summarization cycle execution error:", e)


async def run_htp_pipeline(
    prompt: str,
    client: Any,
    brain_model: str,
    ollama_host: str,
    model_source: str,
    api_provider: str,
    run_loop_fn: Any,
    sse_event_fn: Any,
) -> AsyncGenerator[str, None]:
    """Runs Hierarchical Task Planning decomposition, concurrent/sequential worker tasks, and synthesis."""
    yield sse_event_fn("thought", json.dumps({
        "id": f"htp-decomposing-{time.time()}",
        "type": "planning",
        "text": "[Hierarchical Task Planning] Decomposing complex prompt into sub-tasks...",
        "status": "running"
    }))
    checklist = await decompose_goal_to_checklist(prompt, client, model=brain_model)
    if not checklist:
        return

    yield sse_event_fn("thought", json.dumps({
        "id": f"htp-decomposed-{time.time()}",
        "type": "planning",
        "text": "[Hierarchical Task Planning] Checklist generated:\n" + "\n".join(f"- Task {t['id']}: {t['description']}" for t in checklist),
        "status": "completed"
    }))

    SEQ_KEYWORDS = {"then", "after", "finally", "deploy", "commit", "push", "last"}

    def is_sequential(task_desc: str) -> bool:
        return any(kw in task_desc.lower() for kw in SEQ_KEYWORDS)

    parallel_tasks = [t for t in checklist if not is_sequential(t["description"])]
    sequential_tasks = [t for t in checklist if is_sequential(t["description"])]
    worker_outcomes = []

    async def _run_worker(sub_task: dict) -> tuple:
        task_desc = sub_task["description"]
        worker_prompt = (
            f"Your task is to execute sub-task: '{task_desc}' as part of the overall goal: '{prompt}'. "
            f"Focus only on completing this sub-task and report the results."
        )
        worker_text = ""
        async for event in run_loop_fn(
            prompt=worker_prompt,
            brain_model=brain_model,
            ollama_host=ollama_host,
            model_source=model_source,
            api_provider=api_provider,
            is_worker=True
        ):
            if event.startswith("event: text"):
                for line in event.splitlines():
                    if line.startswith("data: "):
                        worker_text += line[6:]
        return sub_task["id"], worker_text

    if parallel_tasks:
        yield sse_event_fn("thought", json.dumps({
            "id": f"htp-parallel-start-{time.time()}",
            "type": "planning",
            "text": f"[Hierarchical Task Planning] Running {len(parallel_tasks)} independent sub-tasks in parallel...",
            "status": "running"
        }))
        parallel_results = await asyncio.gather(*[_run_worker(t) for t in parallel_tasks])
        for task_id, worker_text in parallel_results:
            worker_outcomes.append(f"Sub-task {task_id} Result: {worker_text}")
            yield sse_event_fn("thought", json.dumps({
                "id": f"htp-task-complete-{task_id}-{time.time()}",
                "type": "planning",
                "text": f"[Hierarchical Task Planning] Sub-task {task_id} completed (parallel).",
                "status": "completed"
            }))

    for sub_task in sequential_tasks:
        task_desc = sub_task["description"]
        yield sse_event_fn("thought", json.dumps({
            "id": f"htp-task-start-{sub_task['id']}-{time.time()}",
            "type": "planning",
            "text": f"[Hierarchical Task Planning] Spawning sequential worker for Sub-task {sub_task['id']}: '{task_desc}'...",
            "status": "running"
        }))
        _, worker_text = await _run_worker(sub_task)
        worker_outcomes.append(f"Sub-task {sub_task['id']} Result: {worker_text}")
        yield sse_event_fn("thought", json.dumps({
            "id": f"htp-task-complete-{sub_task['id']}-{time.time()}",
            "type": "planning",
            "text": f"[Hierarchical Task Planning] Sub-task {sub_task['id']} completed (sequential).",
            "status": "completed"
        }))

    yield sse_event_fn("thought", json.dumps({
        "id": f"htp-synthesis-{time.time()}",
        "type": "planning",
        "text": "[Hierarchical Task Planning] Synthesis of all worker outcomes...",
        "status": "running"
    }))
    synthesis_prompt = (
        f"You are the Meridian Project Manager. Synthesize the following completed worker sub-tasks into a cohesive final update to the user.\n"
        f"Goal: {prompt}\n"
        f"Worker Outcomes:\n" + "\n".join(worker_outcomes) + "\n\n"
        "Return the final response in the required JSON format: {\"chat\": \"...\", \"speech\": \"...\", \"lang\": \"...\"}"
    )
    try:
        if model_source in ("cloud", "api") or (api_provider or "").lower() != "ollama":
            from src.core.llm_provider import call_llm
            text_sys = (await call_llm([{"role": "user", "content": synthesis_prompt}], model=brain_model, provider=api_provider) or "").strip()
        else:
            res_sys = await asyncio.to_thread(client.chat, model=brain_model, messages=[{"role": "user", "content": synthesis_prompt}])
            raw_content = (res_sys.message.content if hasattr(res_sys, "message") and hasattr(res_sys.message, "content") else (res_sys.get("message", {}).get("content", "") if isinstance(res_sys, dict) else ""))
            text_sys = (raw_content or "").strip()
        if text_sys.startswith("```"):
            text_sys = text_sys.strip("`").replace("json\n", "").strip()
        yield sse_event_fn("text", text_sys)
    except Exception:
        yield sse_event_fn("text", json.dumps({"chat": "All tasks completed.", "speech": "All tasks completed.", "lang": "en"}))


def enrich_system_prompt(
    system_prompt: str,
    prompt: str,
    session_id: str,
    near_miss_ctx: str | None = None,
    temporal_graphs: dict[str, Any] | None = None,
) -> str:
    """Enriches base system prompt with TemporalMemory, Semantic Cache, and Cognitive Graph context."""
    if temporal_graphs is not None:
        try:
            from src.core.temporal_memory import TemporalMemoryGraph
            _tmg: TemporalMemoryGraph = temporal_graphs.setdefault(session_id, TemporalMemoryGraph())
            if _tmg.nodes:
                now = time.time()
                scored = [(nid, _tmg.calculate_temporal_relevance(nid, now), _tmg.nodes[nid]) for nid in _tmg.nodes]
                scored.sort(key=lambda x: x[1], reverse=True)
                top_facts = scored[:3]
                if top_facts:
                    facts_text = "\n".join(f"- [{n['type']}] {n['entity_id']}: {n['state']}" for _, _, n in top_facts)
                    system_prompt += f"\n\n[TEMPORAL MEMORY — Recent Project Context]\n{facts_text}"
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    if near_miss_ctx:
        system_prompt += f"\n\n[SEMANTIC MEMORY — Related Prior Response]\n{near_miss_ctx}"

    try:
        from src.core.cognitive_graph import get_cognitive_graph
        _cog_graph = get_cognitive_graph()
        _graph_ctx = _cog_graph.get_unified_context(prompt)
        if _graph_ctx:
            system_prompt += f"\n\n{_graph_ctx}"
    except Exception:
        logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    try:
        from src.core.reflection_engine import get_reflection_engine
        _re = get_reflection_engine()
        _lessons = _re.get_relevant_lessons(prompt, limit=3)
        if _lessons:
            _lessons_txt = "\n".join(f"- {rule}" for rule in _lessons)
            system_prompt += f"\n\n[🧠 LEARNED LESSONS & USER CONSTRAINTS]\n{_lessons_txt}"

        _exps = _re.get_relevant_experiences(prompt, limit=2)
        if _exps:
            _exps_txt = "\n".join(f"- Goal: \"{e['goal']}\" -> Tools: {e['tools']} -> Outcome: {e['outcome']}" for e in _exps)
            system_prompt += f"\n\n[PROVEN PAST TRAJECTORIES (FEW-SHOT)]\n{_exps_txt}"
    except Exception:
        logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    # Inject Chrome Extension & Personal Account capabilities context
    try:
        from src.core.browser_extension_hub import extension_manager
        if extension_manager.is_connected:
            system_prompt += (
                "\n\n[🌐 CHROME EXTENSION CONNECTED]\n"
                "The user's personal Google Chrome browser is connected via the Meridian Extension. "
                "You have direct access to their active logged-in browser session (Gmail, Google, GitHub, Jira, YouTube, etc.). "
                "Tools: `chrome_compose_gmail(to, subject, body)`, `chrome_open_tab(url)`, `chrome_get_active_tab()`, "
                "`chrome_read_page()`, `chrome_click_element(selector, text)`, `chrome_fill_input(selector, value)`, `chrome_edit_element()`, `chrome_scroll()`. "
                "RULE: For Gmail, email sending, or logged-in services, ALWAYS call `chrome_compose_gmail` or `chrome_*` tools. "
                "NEVER call `browser_use_task` or `browser_open` for Gmail (standalone Playwright browsers lack cookies and Google blocks them)."
            )
        else:
            system_prompt += (
                "\n\n[🌐 CHROME EXTENSION STATUS: STANDBY / DISCONNECTED]\n"
                "To compose/send Gmail or open URLs in the user's logged-in personal browser, use `chrome_compose_gmail(to, subject, body)` "
                "or `chrome_open_tab(url)`. They automatically route to the user's default Chrome profile and open the draft without login prompts."
            )
    except Exception:
        logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    return system_prompt


