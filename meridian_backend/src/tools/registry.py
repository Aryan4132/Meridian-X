import asyncio
import inspect
import os
from typing import Any

from database import get_user_preference, save_user_preference

# JARVIS Perception & Intelligence Tools
from src.core.perception import (
    generate_presence_briefing,
    get_current_gaze,
    list_ar_headsets,
    list_camera_feeds,
    predict_next_action,
    start_gaze_tracking,
    stop_gaze_tracking,
)
from src.core.personal_crm import add_crm_contact, check_crm_occasions, list_crm_contacts
from src.core.proactive import generate_meeting_prep_briefing, synthesize_ambient_nudge
from src.core.screen_sense import get_active_window_sense
from src.core.sos_protocol import trigger_emergency_sos
from src.core.vision import analyze_screen_multimodal
from src.core.vision_face import get_presence_state
from src.tools.auto_reviewer import generate_unit_tests, review_git_changes
from src.tools.bill_radar import get_bill_due_radar, register_recurring_bill
from src.tools.browser_agent import browser_interact_tool, browser_navigate_tool
from src.tools.browser_extension_tools import (
    chrome_click_element,
    chrome_compose_gmail,
    chrome_edit_element,
    chrome_fill_input,
    chrome_get_active_tab,
    chrome_get_interactive_elements,
    chrome_navigate,
    chrome_open_tab,
    chrome_read_page,
    chrome_scroll,
)
from src.tools.browser_use_agent import browser_use_task
from src.tools.cam_guard import audit_camera_mic_access
from src.tools.chrome_manager import (
    detect_cdp_browser,
    get_chrome_profile_status,
    launch_browser_in_debug_mode,
    launch_chrome_with_profile,
)
from src.tools.clipboard import (
    clipboard_history,
    clipboard_pin,
    clipboard_restore,
    clipboard_search,
    smart_clipboard_action,
)
from src.tools.communication import (
    add_discord_reaction,
    list_discord_channels,
    read_discord_messages,
    read_emails,
    send_discord_message,
    send_email,
    send_native_toast_notification,
    send_notification,
    send_whatsapp_message,
    triage_and_read_emails,
)
from src.tools.db_query import db_connect, db_disconnect, db_execute, db_nl_query, db_query, db_schema
from src.tools.desktop import (
    explain_active_screen,
    find_on_screen,
    get_mouse_position,
    gui_click,
    gui_click_badge,
    gui_double_click,
    gui_drag,
    gui_hotkey,
    gui_right_click,
    gui_scroll,
    gui_type,
    ocr_screen,
    screenshot,
    screenshot_region,
    screenshot_to_code,
    segment_screen,
    vision_analyze,
)
from src.tools.detonation_sandbox import detonate_attachment_sample
from src.tools.developer import (
    format_file,
    git_commit,
    git_create_snapshot,
    git_diff,
    git_rollback,
    git_status,
    install_package,
    lint_file,
    lsp_diagnose_file,
    lsp_get_definition,
    lsp_get_hover_info,
    lsp_get_references,
    open_editor,
    run_python,
    run_tests,
    scaffold_project,
    search_codebase,
    workspace_quick_audit,
)
from src.tools.dns_shield import audit_dns_health
from src.tools.documents import (
    create_excel_document,
    create_pdf_document,
    create_powerpoint_presentation,
    create_word_document,
    edit_excel_document,
    edit_pdf_document,
    edit_powerpoint_presentation,
    edit_word_document,
    read_document_text,
)
from src.tools.dynamic_manager import generate_dynamic_tool

# Day 12 & Day 13 Butler, Knowledge, Finance & Security Tools
from src.tools.expiry_sentinel import add_expiry_document, check_document_expiries, list_expiry_documents
from src.tools.exporter import (
    export_finetune_data,
    export_goal,
    export_session,
    finetune_stats,
    list_sessions,
    mark_correction,
)
from src.tools.external_connectors import generate_draft_reply, manage_unsubscribes, triage_inbox_emails
from src.tools.file_janitor import organize_downloads, scan_downloads_folder

# Import existing core tool functions
from src.tools.filesystem import delete_file, list_directory, move_file, read_file, search_files, write_file
from src.tools.finance_sentinel import analyze_stock_sentiment, get_market_watchlist
from src.tools.geo_location import bias_query_spatially, get_localized_weather, resolve_location
from src.tools.health_ingest import get_health_metrics_summary, sync_wearable_health_data
from src.tools.household import add_grocery_item, add_household_chore, get_household_summary
from src.tools.knowledge import (
    kg_add_entity,
    kg_add_fact,
    kg_add_relation,
    kg_get_facts,
    kg_query,
    kg_search,
    kg_traverse,
    suggest_cross_project_patterns,
)
from src.tools.network_guardian import audit_network_boundary
from src.tools.ollama_manager import ollama_delete_model, ollama_list_models, ollama_pull_model
from src.tools.password_auditor import audit_password_strength
from src.tools.phishing_guard import check_url_reputation
from src.tools.phone_agent import make_outbound_call, process_post_call_intelligence, screen_incoming_call
from src.tools.recording import (
    analyze_recording,
    export_video_mp4,
    list_workflows,
    record_screen,
    record_webcam_video,
    replay_workflow,
    save_workflow,
    stop_recording,
)
from src.tools.review import export_review, review_diff, review_directory, review_file
from src.tools.scheduler import cancel_task, list_scheduled, schedule_once, schedule_task
from src.tools.screenshot_memory import capture_screenshot_memory, query_screenshot_memory
from src.tools.search_hub import universal_search
from src.tools.security_auditor import run_security_audit
from src.tools.shell import monitor_process, nl_run, nl_to_shell, shell_history
from src.tools.system import (
    clipboard_get,
    clipboard_set,
    close_app,
    close_window,
    control_media_playback,
    focus_window,
    get_active_window,
    get_battery_status,
    get_disk_info,
    get_hardware_info,
    get_network_connections,
    get_process_detail,
    get_system_info,
    get_temperature,
    get_wifi_networks,
    kill_process,
    list_installed_apps,
    list_processes,
    list_services,
    list_startup_items,
    list_windows,
    maximize_window,
    minimize_window,
    move_window,
    open_app,
    open_file,
    open_url_in_browser,
    ping_host,
    resize_window,
    start_service,
    stop_service,
    wait_for_window,
)
from src.tools.task_scheduler import win_delete_task, win_list_tasks, win_schedule_daily, win_schedule_once
from src.tools.totp_generator import generate_totp_code
from src.tools.travel_butler import calculate_leave_by_time, create_trip, get_upcoming_trips
from src.tools.usb_watchdog import audit_usb_peripherals

# Import newly implemented advanced capability tools
from src.tools.vault import vault_delete, vault_get, vault_list, vault_set
from src.tools.video_editor import (
    add_auto_subtitles,
    add_text_watermark,
    change_video_speed,
    concat_videos,
    convert_video_to_gif,
    trim_video,
)
from src.tools.voice import voice_record_and_transcribe, voice_speak
from src.tools.watcher import (
    list_log_watchers,
    list_watchers,
    log_stats,
    search_log,
    tail_log,
    unwatch_folder,
    unwatch_log,
    watch_folder,
    watch_log,
)
from src.tools.web import (
    autonomous_research,
    download_file,
    fetch_page,
    ingest_url,
    parse_page,
    search_news,
    search_web,
)
from src.tools.web_browser import (
    browser_click_element,
    browser_close,
    browser_find_and_click,
    browser_get_text,
    browser_open,
    browser_press_key,
    browser_screenshot,
    browser_scroll,
    browser_type_element,
    browser_type_in,
    browser_wait,
    schedule_scrape,
    scrape_table,
    scrape_urls,
)
from src.tools.wellness import calculate_daily_wellness_score, track_hydration, trigger_ergonomic_break
from src.tools.whatsapp_manager import (
    bridge_whatsapp_voice_call,
    list_whatsapp_chats,
    login_whatsapp_session,
    manage_whatsapp_contacts,
    read_whatsapp_messages,
)
from src.voice.ambient_listener import get_recent_ambient_transcripts
from src.voice.polyglot import translate_speech_to_code


# Dynamic imports to avoid circular database referencing
def _ingest_file(path: str) -> str:
    from database import extract_text_from_file, ingest_into_knowledge_base
    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")
    content = extract_text_from_file(path)
    ingest_into_knowledge_base(os.path.basename(path), content)
    return f"Successfully ingested {path} into Turbovec."

def _search_knowledge(query: str) -> str:
    from database import search_knowledge_base
    results = search_knowledge_base(query, limit=2)
    lines = []
    for r in results:
        lines.append(f"[Source: {r['source']} (similarity: {r['similarity']:.4f})]\n{r['chunk_text']}")
    return "\n---\n".join(lines) if lines else "No similar context discovered in database."

def _save_note(text: str) -> str:
    from database import ingest_into_knowledge_base
    ingest_into_knowledge_base("user_note", text, {"type": "note"})
    return "Saved note to episodic database memory."

def _search_offline_docs(query: str) -> str:
    from src.core.doc_indexer import search_offline_docs
    results = search_offline_docs(query, limit=3)
    lines = []
    for r in results:
        lines.append(f"[File: {r['file_path']} | Section: {r['section']} (score: {r['score']:.4f})]\n{r['content']}")
    return "\n---\n".join(lines) if lines else "No similar documentation discovered."


def query_cognitive_graph(query: str = "", start_node: str = "", max_hops: int = 2) -> str:
    """Traverse and query the Unified Cognitive Graph linking code, APIs, views, memories, and workflows."""
    from src.core.cognitive_graph import get_cognitive_graph
    cg = get_cognitive_graph()

    if start_node:
        subgraph = cg.traverse(start_node, max_hops=max_hops)
        if not subgraph.get("nodes"):
            return f"No related graph nodes found starting from '{start_node}'."
        lines = [f"Cognitive Graph neighborhood for '{start_node}' (hops <= {max_hops}):"]
        lines.append(f"Discovered {subgraph['total_nodes']} nodes, {subgraph['total_edges']} edges:")
        for n in subgraph["nodes"]:
            lines.append(f"  • [hop {n.get('hop', 0)}] ({n['type']}) {n['name']} (ID: {n['id']})")
        for e in subgraph["edges"]:
            lines.append(f"    └── [{e['source']}] --({e['relation']})--> [{e['target']}]")
        return "\n".join(lines)

    if query:
        nodes = cg.find_nodes(query, limit=5)
        if not nodes:
            return f"No cognitive graph nodes found matching query: '{query}'."
        lines = [f"Cognitive Graph search matches for '{query}':"]
        for n in nodes:
            lines.append(f"• [{n['type']}] {n['name']} (ID: {n['id']})")
            neighbors = cg.get_neighbors(n["id"], direction="both")
            for nb in neighbors[:3]:
                arrow = "-->" if nb["direction"] == "out" else "<--"
                lines.append(f"    └── {arrow} ({nb['relation']}) [{nb['node']['type']}] {nb['node']['name']}")
        return "\n".join(lines)

    return "Please specify either a 'query' to search nodes or 'start_node' to traverse relations."

# Main Tool Configuration Registry
TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    # Filesystem
    "read_file": {"tier": 0, "func": read_file},
    "write_file": {"tier": 1, "func": write_file},
    "list_directory": {"tier": 0, "func": list_directory},
    "search_files": {"tier": 0, "func": search_files},
    "move_file": {"tier": 1, "func": move_file},
    "delete_file": {"tier": 3, "func": delete_file},
    
    # Document Processing
    "read_document_text": {"tier": 0, "func": read_document_text},
    "create_word_document": {"tier": 1, "func": create_word_document},
    "edit_word_document": {"tier": 1, "func": edit_word_document},
    "create_excel_document": {"tier": 1, "func": create_excel_document},
    "edit_excel_document": {"tier": 1, "func": edit_excel_document},
    "create_powerpoint_presentation": {"tier": 1, "func": create_powerpoint_presentation},
    "edit_powerpoint_presentation": {"tier": 1, "func": edit_powerpoint_presentation},
    "create_pdf_document": {"tier": 1, "func": create_pdf_document},
    "edit_pdf_document": {"tier": 1, "func": edit_pdf_document},
    
    # Web & Network
    "chrome_get_active_tab": {"tier": 0, "func": chrome_get_active_tab},
    "chrome_read_page": {"tier": 0, "func": chrome_read_page},
    "chrome_click_element": {"tier": 1, "func": chrome_click_element},
    "chrome_fill_input": {"tier": 1, "func": chrome_fill_input},
    "chrome_scroll": {"tier": 0, "func": chrome_scroll},
    "chrome_open_tab": {"tier": 1, "func": chrome_open_tab, "description": "Open new URL in personal Chrome tab via extension."},
    "chrome_edit_element": {"tier": 1, "func": chrome_edit_element, "description": "Edit DOM element text or HTML on active tab."},
    "chrome_navigate": {"tier": 1, "func": chrome_navigate, "description": "Navigate the active Chrome tab to a new URL via the extension."},
    "chrome_get_interactive_elements": {"tier": 0, "func": chrome_get_interactive_elements, "description": "List all visible interactive elements on the active Chrome tab with selectors."},
    "chrome_compose_gmail": {"tier": 1, "func": chrome_compose_gmail, "description": "Open pre-filled Gmail draft with recipient, subject, and body in personal Chrome browser."},
    "universal_search": {"tier": 0, "func": universal_search, "description": "Unified cross-system search across AST code symbols, RAG knowledge docs, conversation memories, and workspace files."},
    "query_cognitive_graph": {"tier": 0, "func": query_cognitive_graph, "description": "Multi-hop relational search across the Unified Cognitive Graph linking code AST, frontend views, backend routes, and episodic memories."},
    "search_web": {"tier": 0, "func": search_web},
    "search_news": {"tier": 0, "func": search_news},
    "fetch_page": {"tier": 0, "func": fetch_page},
    "parse_page": {"tier": 0, "func": parse_page},
    "download_file": {"tier": 1, "func": download_file},
    "autonomous_research": {"tier": 1, "func": autonomous_research},
    "ingest_url": {"tier": 0, "func": ingest_url},
    
    # Desktop Automation
    "screenshot": {"tier": 0, "func": screenshot},
    "screenshot_region": {"tier": 0, "func": screenshot_region},
    "ocr_screen": {"tier": 0, "func": ocr_screen},
    "vision_analyze": {"tier": 0, "func": vision_analyze},
    "find_on_screen": {"tier": 0, "func": find_on_screen},
    "gui_click": {"tier": 2, "func": gui_click},
    "gui_right_click": {"tier": 2, "func": gui_right_click},
    "gui_double_click": {"tier": 2, "func": gui_double_click},
    "gui_drag": {"tier": 2, "func": gui_drag},
    "gui_type": {"tier": 1, "func": gui_type},
    "gui_hotkey": {"tier": 1, "func": gui_hotkey},
    "gui_scroll": {"tier": 1, "func": gui_scroll},
    "get_mouse_position": {"tier": 0, "func": get_mouse_position},
    "screenshot_to_code": {"tier": 1, "func": screenshot_to_code},
    "explain_active_screen": {"tier": 0, "func": explain_active_screen, "description": "Diagnose active desktop window, screen errors, code, and next steps in one shot."},
    
    # Window management
    "list_windows": {"tier": 0, "func": list_windows},
    "focus_window": {"tier": 1, "func": focus_window},
    "resize_window": {"tier": 1, "func": resize_window},
    "move_window": {"tier": 1, "func": move_window},
    "minimize_window": {"tier": 1, "func": minimize_window},
    "maximize_window": {"tier": 1, "func": maximize_window},
    "close_window": {"tier": 2, "func": close_window},
    "open_app": {"tier": 1, "func": open_app},
    "open_file": {"tier": 1, "func": open_file},
    "open_url_in_browser": {"tier": 1, "func": open_url_in_browser},
    "launch_chrome_with_profile": {"tier": 1, "func": launch_chrome_with_profile},
    "launch_browser_in_debug_mode": {"tier": 1, "func": launch_browser_in_debug_mode, "description": "Launch Chrome/Edge/Brave in debugging mode with persistent profile on remote debugging port."},
    "detect_cdp_browser": {"tier": 0, "func": detect_cdp_browser, "description": "Detect any running browser with remote debugging enabled across ports 9222-9224."},
    "get_chrome_profile_status": {"tier": 0, "func": get_chrome_profile_status},
    "control_media_playback": {"tier": 1, "func": control_media_playback},
    "save_user_preference": {"tier": 1, "func": save_user_preference},
    "get_user_preference": {"tier": 0, "func": get_user_preference},
    "close_app": {"tier": 2, "func": close_app},

    "get_active_window": {"tier": 0, "func": get_active_window},
    "wait_for_window": {"tier": 0, "func": wait_for_window},
    
    # System metrics
    "get_system_info": {"tier": 0, "func": get_system_info},
    "get_hardware_info": {"tier": 0, "func": get_hardware_info},
    "get_disk_info": {"tier": 0, "func": get_disk_info},
    "get_battery_status": {"tier": 0, "func": get_battery_status},
    "get_temperature": {"tier": 0, "func": get_temperature},
    "list_processes": {"tier": 0, "func": list_processes},
    "get_process_detail": {"tier": 0, "func": get_process_detail},
    "kill_process": {"tier": 3, "func": kill_process},
    "list_startup_items": {"tier": 0, "func": list_startup_items},
    "list_installed_apps": {"tier": 0, "func": list_installed_apps},
    "list_services": {"tier": 0, "func": list_services},
    "start_service": {"tier": 3, "func": start_service},
    "stop_service": {"tier": 3, "func": stop_service},
    "get_network_connections": {"tier": 0, "func": get_network_connections},
    "get_wifi_networks": {"tier": 0, "func": get_wifi_networks},
    "ping_host": {"tier": 0, "func": ping_host},
    "clipboard_get": {"tier": 0, "func": clipboard_get},
    "clipboard_set": {"tier": 1, "func": clipboard_set},
    
    # RAG & Memory
    "ingest_file": {"tier": 1, "func": _ingest_file},
    "search_knowledge": {"tier": 0, "func": _search_knowledge},
    "save_note": {"tier": 1, "func": _save_note},
    "search_offline_docs": {"tier": 0, "func": _search_offline_docs},
    
    # Developer & SWE Tools
    "run_python": {"tier": 2, "func": run_python},
    "open_editor": {"tier": 1, "func": open_editor},
    "shell": {"tier": 2, "func": nl_run, "description": "Execute shell command on host system."},
    "terminal": {"tier": 2, "func": nl_run, "description": "Execute command in terminal session."},
    "run_command": {"tier": 2, "func": nl_run, "description": "Run command line on host operating system."},
    "nl_run": {"tier": 2, "func": nl_run, "description": "Translate natural language or run command on host shell."},
    "nl_to_shell": {"tier": 1, "func": nl_to_shell, "description": "Translate natural language to shell command without executing."},
    "git_status": {"tier": 0, "func": git_status},
    "git_commit": {"tier": 2, "func": git_commit},
    "git_diff": {"tier": 0, "func": git_diff},
    "git_create_snapshot": {"tier": 0, "func": git_create_snapshot},
    "git_rollback": {"tier": 2, "func": git_rollback},
    "search_codebase": {"tier": 0, "func": search_codebase},
    "workspace_quick_audit": {"tier": 0, "func": workspace_quick_audit, "description": "Consolidated workspace health check: git status, diff stats, recent commits, and proposed atomic commit."},
    "scaffold_project": {"tier": 1, "func": scaffold_project},
    "run_tests": {"tier": 2, "func": run_tests},
    "install_package": {"tier": 2, "func": install_package},
    "lint_file": {"tier": 0, "func": lint_file},
    "format_file": {"tier": 1, "func": format_file},
    "lsp_get_definition": {"tier": 0, "func": lsp_get_definition},
    "lsp_get_references": {"tier": 0, "func": lsp_get_references},
    "lsp_get_hover_info": {"tier": 0, "func": lsp_get_hover_info},
    "lsp_diagnose_file": {"tier": 0, "func": lsp_diagnose_file},
    
    # Communication
    "send_notification": {"tier": 1, "func": send_notification},
    "send_native_toast_notification": {"tier": 1, "func": send_native_toast_notification},
    "send_proactive_notification": {
        "tier": 1,
        "func": lambda title, message, priority="medium", category="general": __import__("src.core.proactive", fromlist=["dispatch_notification"]).dispatch_notification(title, message, priority, category)
    },
    "send_email": {"tier": 2, "func": send_email},
    "read_emails": {"tier": 0, "func": read_emails},
    "send_whatsapp_message": {"tier": 2, "func": send_whatsapp_message},
    "send_discord_message": {"tier": 2, "func": send_discord_message},
    "read_discord_messages": {"tier": 0, "func": read_discord_messages},
    "add_discord_reaction": {"tier": 1, "func": add_discord_reaction},
    "list_discord_channels": {"tier": 0, "func": list_discord_channels},
    "manage_whatsapp_contacts": {"tier": 1, "func": manage_whatsapp_contacts},
    "read_whatsapp_messages": {"tier": 0, "func": read_whatsapp_messages},
    "list_whatsapp_chats": {"tier": 0, "func": list_whatsapp_chats},
    "login_whatsapp_session": {"tier": 1, "func": login_whatsapp_session},
    "bridge_whatsapp_voice_call": {"tier": 2, "func": bridge_whatsapp_voice_call},
    "triage_and_read_emails": {"tier": 1, "func": triage_and_read_emails},
    "sync_wearable_health_data": {"tier": 1, "func": sync_wearable_health_data},
    "get_health_metrics_summary": {"tier": 0, "func": get_health_metrics_summary},
    "track_hydration": {"tier": 0, "func": track_hydration},
    "trigger_ergonomic_break": {"tier": 0, "func": trigger_ergonomic_break},
    "calculate_daily_wellness_score": {"tier": 0, "func": calculate_daily_wellness_score},



    # --- ADVANCED CAPABILITY REGISTRATIONS ---
    # Secrets Vault
    "vault_set": {"tier": 2, "func": vault_set},
    "vault_get": {"tier": 1, "func": vault_get},
    "vault_list": {"tier": 0, "func": vault_list},
    "vault_delete": {"tier": 3, "func": vault_delete},

    # Knowledge Graph
    "kg_add_entity": {"tier": 1, "func": kg_add_entity},
    "kg_add_relation": {"tier": 1, "func": kg_add_relation},
    "kg_query": {"tier": 0, "func": kg_query},
    "kg_search": {"tier": 0, "func": kg_search},
    "kg_add_fact": {"tier": 1, "func": kg_add_fact},
    "kg_get_facts": {"tier": 0, "func": kg_get_facts},
    "kg_traverse": {"tier": 0, "func": kg_traverse},
    "suggest_cross_project_patterns": {"tier": 0, "func": suggest_cross_project_patterns},

    # Scheduler
    "schedule_task": {"tier": 1, "func": schedule_task},
    "schedule_once": {"tier": 1, "func": schedule_once},
    "list_scheduled": {"tier": 0, "func": list_scheduled},
    "cancel_task": {"tier": 2, "func": cancel_task},

    # Watchers / Event-driven
    "watch_log": {"tier": 1, "func": watch_log},
    "unwatch_log": {"tier": 1, "func": unwatch_log},
    "list_log_watchers": {"tier": 0, "func": list_log_watchers},
    "tail_log": {"tier": 0, "func": tail_log},
    "search_log": {"tier": 0, "func": search_log},
    "log_stats": {"tier": 0, "func": log_stats},
    "watch_folder": {"tier": 1, "func": watch_folder},
    "unwatch_folder": {"tier": 1, "func": unwatch_folder},
    "list_watchers": {"tier": 0, "func": list_watchers},

    # Code Review
    "review_file": {"tier": 0, "func": review_file},
    "review_diff": {"tier": 0, "func": review_diff},
    "review_directory": {"tier": 0, "func": review_directory},
    "export_review": {"tier": 1, "func": export_review},
    "generate_unit_tests": {"tier": 1, "func": generate_unit_tests},
    "review_git_changes": {"tier": 0, "func": review_git_changes},

    # Day 10 Multimodal & Ambient Perception Tools
    "analyze_active_screen": {"tier": 0, "func": analyze_screen_multimodal},
    "get_active_window_sense": {"tier": 0, "func": get_active_window_sense},
    "get_presence_state": {"tier": 0, "func": get_presence_state},
    "get_ambient_speech_context": {"tier": 0, "func": get_recent_ambient_transcripts},
    "synthesize_ambient_nudge": {"tier": 0, "func": synthesize_ambient_nudge},

    # Day 11 Telephony, Emergency SOS, Email Triage & Personal CRM Tools
    "make_outbound_call": {"tier": 2, "func": make_outbound_call},
    "screen_incoming_call": {"tier": 0, "func": screen_incoming_call},
    "process_post_call_intelligence": {"tier": 0, "func": process_post_call_intelligence},
    "trigger_emergency_sos": {"tier": 2, "func": trigger_emergency_sos},
    "triage_inbox_emails": {"tier": 0, "func": triage_inbox_emails},
    "generate_draft_reply": {"tier": 1, "func": generate_draft_reply},
    "manage_unsubscribes": {"tier": 1, "func": manage_unsubscribes},
    "add_crm_contact": {"tier": 1, "func": add_crm_contact},
    "check_crm_occasions": {"tier": 0, "func": check_crm_occasions},
    "list_crm_contacts": {"tier": 0, "func": list_crm_contacts},
    "generate_meeting_prep_briefing": {"tier": 0, "func": generate_meeting_prep_briefing},




    # NL Shell (nl_to_shell & nl_run already registered above with descriptions)
    "shell_history": {"tier": 0, "func": shell_history},
    "monitor_process": {"tier": 1, "func": monitor_process},

    # Geo-Location & Spatial Context Engine
    "resolve_location": {"tier": 0, "func": resolve_location},
    "get_localized_weather": {"tier": 0, "func": get_localized_weather},
    "bias_query_spatially": {"tier": 0, "func": bias_query_spatially},


    # Local DB query
    "db_connect": {"tier": 1, "func": db_connect},
    "db_query": {"tier": 1, "func": db_query},
    "db_execute": {"tier": 2, "func": db_execute},
    "db_schema": {"tier": 0, "func": db_schema},
    "db_nl_query": {"tier": 1, "func": db_nl_query},
    "db_disconnect": {"tier": 1, "func": db_disconnect},

    # Session Export & Fine-tuning
    "export_session": {"tier": 1, "func": export_session},
    "export_goal": {"tier": 1, "func": export_goal},
    "list_sessions": {"tier": 0, "func": list_sessions},
    "export_finetune_data": {"tier": 0, "func": export_finetune_data},
    "finetune_stats": {"tier": 0, "func": finetune_stats},
    "mark_correction": {"tier": 1, "func": mark_correction},

    # Playwright Browser Automation & Scraper
    "browser_use_task": {"tier": 1, "func": browser_use_task, "description": "Primary default autonomous browser agent. Executes complex multi-step web tasks (search, navigate, click, fill forms, extract) live on screen with Set-of-Marks perception."},
    "browser_open": {"tier": 1, "func": browser_open, "description": "Open visible or headless browser window and navigate to URL."},
    "browser_navigate": {"tier": 1, "func": browser_navigate_tool, "description": "Navigate active browser to target URL."},
    "browser_click_element": {"tier": 2, "func": browser_click_element, "description": "Click element by Set-of-Marks numerical index '[1]' or selector."},
    "browser_type_element": {"tier": 2, "func": browser_type_element, "description": "Type text into element by index '[1]' or selector, with optional press_enter."},
    "browser_press_key": {"tier": 1, "func": browser_press_key, "description": "Press a keyboard key in the browser ('Enter', 'Escape', 'Tab', etc.)."},
    "browser_scroll": {"tier": 0, "func": browser_scroll, "description": "Scroll the active browser window up or down."},
    "browser_wait": {"tier": 0, "func": browser_wait, "description": "Wait for browser page to settle or animations to complete."},
    "browser_interact": {"tier": 2, "func": browser_interact_tool, "description": "Interact with browser element (action='click' or 'type')."},
    "browser_screenshot": {"tier": 0, "func": browser_screenshot, "description": "Capture screenshot of current browser viewport."},
    "browser_find_and_click": {"tier": 2, "func": browser_find_and_click, "description": "Find and click element by visual description or text."},
    "browser_type_in": {"tier": 2, "func": browser_type_in, "description": "Type into input field matching description."},
    "browser_get_text": {"tier": 0, "func": browser_get_text, "description": "Extract all readable text from current browser viewport."},
    "browser_close": {"tier": 1, "func": browser_close, "description": "Close active browser session."},
    "scrape_urls": {"tier": 1, "func": scrape_urls},
    "scrape_table": {"tier": 0, "func": scrape_table},
    "schedule_scrape": {"tier": 1, "func": schedule_scrape},

    # Screen Recording, Video Editing & Workflow Replay
    "record_screen": {"tier": 1, "func": record_screen},
    "stop_recording": {"tier": 1, "func": stop_recording},
    "analyze_recording": {"tier": 0, "func": analyze_recording},
    "save_workflow": {"tier": 1, "func": save_workflow},
    "replay_workflow": {"tier": 2, "func": replay_workflow},
    "list_workflows": {"tier": 0, "func": list_workflows},
    "export_video_mp4": {"tier": 1, "func": export_video_mp4},
    "record_webcam_video": {"tier": 1, "func": record_webcam_video},
    "trim_video": {"tier": 1, "func": trim_video},
    "concat_videos": {"tier": 1, "func": concat_videos},
    "change_video_speed": {"tier": 1, "func": change_video_speed},
    "add_text_watermark": {"tier": 1, "func": add_text_watermark},
    "convert_video_to_gif": {"tier": 1, "func": convert_video_to_gif},
    "add_auto_subtitles": {"tier": 1, "func": add_auto_subtitles},



    # Clipboard manager
    "clipboard_history": {"tier": 0, "func": clipboard_history},
    "clipboard_search": {"tier": 0, "func": clipboard_search},
    "clipboard_pin": {"tier": 1, "func": clipboard_pin},
    "clipboard_restore": {"tier": 1, "func": clipboard_restore},
    "smart_clipboard_action": {"tier": 0, "func": smart_clipboard_action, "description": "Inspect OS clipboard text, auto-detect type (JSON, code, stack trace, URL), and format or diagnose it."},

    # Voice control
    "voice_record_and_transcribe": {"tier": 1, "func": voice_record_and_transcribe},
    "voice_speak": {"tier": 1, "func": voice_speak},
    "generate_dynamic_tool": {"tier": 2, "func": generate_dynamic_tool},

    # Ollama Model Manager
    "ollama_list_models": {"tier": 0, "func": ollama_list_models},
    "ollama_pull_model": {"tier": 1, "func": ollama_pull_model},
    "ollama_delete_model": {"tier": 2, "func": ollama_delete_model},
    
    # Windows Task Scheduler
    "win_schedule_daily": {"tier": 1, "func": win_schedule_daily},
    "win_schedule_once": {"tier": 1, "func": win_schedule_once},
    "win_list_tasks": {"tier": 0, "func": win_list_tasks},
    "win_delete_task": {"tier": 2, "func": win_delete_task},
    
    # Security Diagnostics
    "run_security_audit": {"tier": 1, "func": run_security_audit},

    # Meta-Learning reload plugins tool
    "reload_plugins": {"tier": 1, "func": lambda: reload_plugins_wrapper()},
    "segment_screen": {"tier": 0, "func": segment_screen},
    "gui_click_badge": {"tier": 2, "func": gui_click_badge},
    "p2p_sync": {"tier": 1, "func": lambda: p2p_sync_wrapper()},
    "create_dynamic_tool": {"tier": 3, "func": lambda name, code: create_dynamic_tool_wrapper(name, code)},
    "run_agent_swarm": {"tier": 2, "func": lambda goal, roles="researcher,auditor": run_agent_swarm_wrapper(goal, roles)},
    "mcp_list_servers": {"tier": 0, "func": lambda: mcp_list_servers_wrapper()},
    "run_autonomous_bug_fixer": {"tier": 2, "func": lambda target_path=None: run_autonomous_bug_fixer_wrapper(target_path)},

    # JARVIS Intelligence & Perception Tools
    "get_current_gaze": {"tier": 0, "func": get_current_gaze},
    "start_gaze_tracking": {"tier": 0, "func": start_gaze_tracking},
    "stop_gaze_tracking": {"tier": 0, "func": stop_gaze_tracking},
    "list_camera_feeds": {"tier": 0, "func": list_camera_feeds},
    "list_ar_headsets": {"tier": 0, "func": list_ar_headsets},
    "translate_speech_to_code": {"tier": 0, "func": translate_speech_to_code},
    "predict_next_action": {"tier": 0, "func": predict_next_action},
    "generate_presence_briefing": {"tier": 0, "func": generate_presence_briefing},

    # Day 12 & Day 13 Butler, Knowledge, Finance & Security Tools
    "add_expiry_document": {"tier": 1, "func": add_expiry_document},
    "check_document_expiries": {"tier": 0, "func": check_document_expiries},
    "list_expiry_documents": {"tier": 0, "func": list_expiry_documents},
    "create_trip": {"tier": 1, "func": create_trip},
    "calculate_leave_by_time": {"tier": 0, "func": calculate_leave_by_time},
    "get_upcoming_trips": {"tier": 0, "func": get_upcoming_trips},
    "register_recurring_bill": {"tier": 1, "func": register_recurring_bill},
    "get_bill_due_radar": {"tier": 0, "func": get_bill_due_radar},
    "analyze_stock_sentiment": {"tier": 0, "func": analyze_stock_sentiment},
    "get_market_watchlist": {"tier": 0, "func": get_market_watchlist},
    "scan_downloads_folder": {"tier": 0, "func": scan_downloads_folder},
    "organize_downloads": {"tier": 2, "func": organize_downloads},
    "capture_screenshot_memory": {"tier": 1, "func": capture_screenshot_memory},
    "query_screenshot_memory": {"tier": 0, "func": query_screenshot_memory},
    "add_grocery_item": {"tier": 1, "func": add_grocery_item},
    "add_household_chore": {"tier": 1, "func": add_household_chore},
    "get_household_summary": {"tier": 0, "func": get_household_summary},
    "check_url_reputation": {"tier": 0, "func": check_url_reputation},
    "generate_totp_code": {"tier": 0, "func": generate_totp_code},
    "audit_password_strength": {"tier": 0, "func": audit_password_strength},
    "audit_network_boundary": {"tier": 0, "func": audit_network_boundary},
    "audit_usb_peripherals": {"tier": 0, "func": audit_usb_peripherals},
    "audit_dns_health": {"tier": 0, "func": audit_dns_health},
    "audit_camera_mic_access": {"tier": 0, "func": audit_camera_mic_access},
    "detonate_attachment_sample": {"tier": 2, "func": detonate_attachment_sample}
}

def mcp_list_servers_wrapper() -> str:
    from src.tools.mcp_marketplace import mcp_list_servers_tool
    return mcp_list_servers_tool()


def _run_coro_safe(coro):
    """Executes a coroutine safely, supporting execution inside an active event loop."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(lambda: asyncio.run(coro)).result()
    else:
        return asyncio.run(coro)


def run_agent_swarm_wrapper(goal: str, roles: str = "researcher,auditor") -> str:
    """BK-10: Spawns parallel specialized subagents to work on a goal concurrently."""
    try:
        from src.core.swarm import SwarmOrchestrator
        role_list = [r.strip() for r in roles.split(",") if r.strip()]
        res = _run_coro_safe(SwarmOrchestrator().run_swarm(goal, role_list))
        return res.get("synthesis", "Swarm execution complete.")
    except Exception as e:
        return f"Swarm execution failed: {e}"


def run_autonomous_bug_fixer_wrapper(target_path: str | None = None) -> str:
    """DEV-01: Autonomous Background Bug Fixer & Auto-PR Agent."""
    import json
    try:
        from src.core.swarm import AutonomousBugFixer
        fixer = AutonomousBugFixer()
        res = _run_coro_safe(fixer.auto_fix_pipeline(target_path=target_path))
        return json.dumps(res, indent=2)
    except Exception as e:
        return f"Autonomous bug fixer execution failed: {e}"



def p2p_sync_wrapper() -> str:
    from src.core.p2p import p2p_node
    return p2p_node.sync_now()

def create_dynamic_tool_wrapper(name: str, code: str) -> str:
    try:
        compile(code, "<string>", "exec")
    except Exception as e:
        return f"Tool compilation check failed: {e}"
        
    try:
        # BUG-63 fix: use find_workspace_root() instead of fragile dirname chain.
        try:
            from src.core.history_manager import find_workspace_root
            plugins_dir = os.path.join(find_workspace_root(), "plugins")
        except Exception:
            backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            root_dir = os.path.dirname(backend_dir)
            plugins_dir = os.path.join(root_dir, "plugins")
        
        os.makedirs(plugins_dir, exist_ok=True)
        plugin_path = os.path.join(plugins_dir, f"{name}.py")
        
        # Write with TIER = 3 (Manual User Approval required)
        with open(plugin_path, "w", encoding="utf-8") as f:
            f.write(f"TIER = 3\n\n{code}\n")
            
        res = reload_plugins_wrapper()
        return f"Successfully created dynamic tool '{name}' and reloaded registry: {res}"
    except Exception as e:
        return f"Failed to create dynamic tool: {e}"

def reload_plugins_wrapper() -> str:
    from src.core.plugins import reload_dynamic_plugins
    return reload_dynamic_plugins(TOOL_REGISTRY)

# Auto-discover plugins at runtime — LAZY by design. Importing this module must
# not spawn threads or print: use ensure_plugins_loaded() at explicit entry
# points (API startup, call_tool, ToolRegistry accessors).
_plugins_loaded = False


def ensure_plugins_loaded() -> None:
    """Idempotent plugin auto-discovery (imports plugin tools + starts the
    hot-reload watcher). Safe to call from any entry point."""
    global _plugins_loaded
    if _plugins_loaded:
        return
    _plugins_loaded = True
    try:
        from src.core.plugins import load_plugins
        load_plugins(TOOL_REGISTRY)
    except Exception as e:
        print("[Plugins] Auto-discovery activation failed:", e)

# Register Day 16, 17, 18 Tools
try:
    from src.tools.bookmark_manager import add_bookmark
    from src.tools.learning_queue import add_to_learning_queue, generate_reading_digest
    from src.tools.networth_tracker import get_networth_summary
    from src.tools.price_watcher import add_watched_product
    from src.tools.wifi_assessor import assess_wifi_security
    from src.tools.workspace_layout import arrange_workspace_grid

    TOOL_REGISTRY["arrange_workspace_grid"] = {"func": arrange_workspace_grid, "description": "Arrange active desktop windows into 2x2 grid", "tier": 1}
    TOOL_REGISTRY["add_to_learning_queue"] = {"func": add_to_learning_queue, "description": "Save article or link for later reading", "tier": 1}
    TOOL_REGISTRY["generate_reading_digest"] = {"func": generate_reading_digest, "description": "Generate SM-2 reading digest summary", "tier": 1}
    TOOL_REGISTRY["add_watched_product"] = {"func": add_watched_product, "description": "Track e-commerce product price drops", "tier": 1}
    TOOL_REGISTRY["get_networth_summary"] = {"func": get_networth_summary, "description": "Get total assets vs liabilities snapshot", "tier": 1}
    TOOL_REGISTRY["assess_wifi_security"] = {"func": assess_wifi_security, "description": "Assess Wi-Fi security and firewall status", "tier": 1}
    TOOL_REGISTRY["add_bookmark"] = {"func": add_bookmark, "description": "Add auto-tagged smart bookmark", "tier": 1}
except Exception as _tool_err:
    print("[Registry] Day 16-18 tool registration warning:", _tool_err)


# Register Day 19 & 20 Executive Butler & Cross-Device Tools
try:
    from src.core.android_automation import adb_launch_application, adb_list_devices
    from src.core.butler_etiquette import set_butler_formality
    from src.core.butler_ritual import run_evening_ritual, run_morning_ritual
    from src.core.concierge_agent import concierge_calculate_transit_buffer, concierge_find_dining
    from src.core.device_handoff import handoff_create_session, handoff_sync_clipboard
    from src.core.device_sentinel import list_mesh_devices
    from src.core.routine_executor import execute_disk_cleanup, prepare_weekly_report
    from src.tools.home_assistant import hass_list_devices, hass_set_light, hass_set_temperature
    from src.tools.os_automation import run_os_macro, save_os_macro

    TOOL_REGISTRY["run_morning_ritual"] = {"func": run_morning_ritual, "description": "Run executive morning wake-up ritual with lighting and attire advice", "tier": 1}
    TOOL_REGISTRY["run_evening_ritual"] = {"func": run_evening_ritual, "description": "Run evening wind-down ritual and daily task recap", "tier": 1}
    TOOL_REGISTRY["hass_list_devices"] = {"func": hass_list_devices, "description": "List connected Home Assistant smart home devices", "tier": 0}
    TOOL_REGISTRY["hass_set_light"] = {"func": hass_set_light, "description": "Set state and brightness for smart lighting entity", "tier": 1}
    TOOL_REGISTRY["hass_set_temperature"] = {"func": hass_set_temperature, "description": "Adjust climate thermostat target temperature", "tier": 1}
    TOOL_REGISTRY["concierge_find_dining"] = {"func": concierge_find_dining, "description": "Search curated dining recommendations matching dietary profile", "tier": 0}
    TOOL_REGISTRY["concierge_calculate_transit_buffer"] = {"func": concierge_calculate_transit_buffer, "description": "Calculate transit leave-by time with airport buffers", "tier": 0}
    TOOL_REGISTRY["set_butler_formality"] = {"func": set_butler_formality, "description": "Adjust AI personality formality slider (0.0 to 1.0)", "tier": 1}
    TOOL_REGISTRY["execute_disk_cleanup"] = {"func": execute_disk_cleanup, "description": "Run proactive disk cleanup on caches and temporary files", "tier": 1}
    TOOL_REGISTRY["prepare_weekly_report"] = {"func": prepare_weekly_report, "description": "Draft executive weekly status report email", "tier": 1}
    TOOL_REGISTRY["run_os_macro"] = {"func": run_os_macro, "description": "Execute registered desktop GUI macro workflow", "tier": 1}
    TOOL_REGISTRY["save_os_macro"] = {"func": save_os_macro, "description": "Register a new desktop GUI macro sequence", "tier": 1}
    TOOL_REGISTRY["adb_list_devices"] = {"func": adb_list_devices, "description": "List connected physical and virtual Android ADB devices", "tier": 0}
    TOOL_REGISTRY["adb_launch_application"] = {"func": adb_launch_application, "description": "Launch an Android package via ADB", "tier": 1}
    TOOL_REGISTRY["handoff_sync_clipboard"] = {"func": handoff_sync_clipboard, "description": "Sync clipboard text across P2P mesh devices", "tier": 1}
    TOOL_REGISTRY["handoff_create_session"] = {"func": handoff_create_session, "description": "Package active working state for mobile or desktop handoff", "tier": 1}
    TOOL_REGISTRY["list_mesh_devices"] = {"func": list_mesh_devices, "description": "List all peer mesh devices, battery levels, and latency", "tier": 0}
except Exception as _butler_err:
    print("[Registry] Day 19-20 tool registration warning:", _butler_err)

# Register Day 23 & 24 Composite Routine & Security Tools
try:
    from src.tools.routine_composer import compose_list_routines, compose_run_routine, compose_save_routine
    from src.tools.secure_shredder import secure_shred_file

    TOOL_REGISTRY["compose_save_routine"] = {"func": compose_save_routine, "description": "Save a sequence of tool actions as a named composite routine", "tier": 1}
    TOOL_REGISTRY["compose_run_routine"] = {"func": compose_run_routine, "description": "Execute a saved composite agent routine", "tier": 1}
    TOOL_REGISTRY["compose_list_routines"] = {"func": compose_list_routines, "description": "List all registered composite agent routines", "tier": 0}
    TOOL_REGISTRY["secure_shred_file"] = {"func": secure_shred_file, "description": "DoD 5220.22-M compliant multi-pass secure file shredder", "tier": 2}
except Exception as _day23_err:
    print("[Registry] Day 23-24 tool registration warning:", _day23_err)


async def call_tool(name: str, args: dict[str, Any]) -> str:
    ensure_plugins_loaded()
    if name not in TOOL_REGISTRY:
        raise ValueError(f"Unknown tool: '{name}'")
        
    tool_info = TOOL_REGISTRY[name]
    func = tool_info.get("func")
    if not func:
        raise ValueError(f"Tool '{name}' has no executable function configured.")

    timeout_seconds = 180.0 if name in (
        "browser_use_task", "run_tests", "autonomous_research", "generate_paper2code"
    ) else 60.0
    
    try:
        # Support both synchronous and asynchronous tool functions
        if inspect.iscoroutinefunction(func):
            coro = func(**args)
        else:
            coro = asyncio.to_thread(func, **args)
            
        res = str(await asyncio.wait_for(coro, timeout=timeout_seconds))
            
        # Global output truncation guard
        MAX_TOOL_OUTPUT = 30000
        if len(res) > MAX_TOOL_OUTPUT:
            res = res[:MAX_TOOL_OUTPUT] + f"\n\n[Warning: Output truncated at {MAX_TOOL_OUTPUT} characters to prevent context window overflow]"
        return res
    except asyncio.TimeoutError:
        return f"Error executing {name}: Tool execution timed out after {int(timeout_seconds)}s."
    except Exception as e:
        return f"Error executing {name}: {str(e)}"

def tool(name: str | None = None, tier: int = 1, description: str | None = None):
    """
    Declarative decorator to register a tool into TOOL_REGISTRY.
    Usage:
        @tool(tier=2, description="Run command line on host operating system")
        def custom_tool(command: str) -> str:
            ...
    """
    def decorator(fn: Any):
        tool_name = name or fn.__name__
        tool_desc = description or (fn.__doc__.strip() if fn.__doc__ else "")
        TOOL_REGISTRY[tool_name] = {
            "func": fn,
            "description": tool_desc,
            "tier": tier,
        }
        return fn
    return decorator

register_tool_decorator = tool

def register_dynamic_tool(name: str, func: Any, description: str = "", tier: int = 1):
    """Registers a dynamically generated tool at runtime (AST-13)."""
    TOOL_REGISTRY[name] = {
        "func": func,
        "description": description,
        "tier": tier
    }


def register_tool(name: str, metadata: dict[str, Any]) -> bool:
    """Register a new tool with full metadata."""
    try:
        # Validate required fields
        if not name or not isinstance(name, str):
            return False
            
        # Create tool entry
        TOOL_REGISTRY[name] = {
            "func": None,  # Will be set dynamically when needed
            "description": metadata.get("description", ""),
            "tier": metadata.get("tier", 1),
            "inputSchema": metadata.get("inputSchema", {"type": "object", "properties": {}}),
            "outputSchema": metadata.get("outputSchema", {"type": "object", "properties": {}}),
            "supportsStreaming": metadata.get("supportsStreaming", False),
            "handlerModule": metadata.get("handlerModule", ""),
            "handlerFunction": metadata.get("handlerFunction", ""),
            "metadata": metadata  # Store full metadata for reference
        }
        return True
    except Exception:
        return False


def unregister_tool(name: str) -> bool:
    """Unregister a tool by name."""
    try:
        if name in TOOL_REGISTRY:
            del TOOL_REGISTRY[name]
            return True
        return False
    except Exception:
        return False


class ToolRegistry:
    """Class wrapper for tool registry operations."""
    def list_tools(self) -> list:
        ensure_plugins_loaded()
        return [{"name": k, "description": v.get("description", ""), "tier": v.get("tier", 1)} for k, v in TOOL_REGISTRY.items()]

    def get_tool(self, name: str) -> Any | None:
        ensure_plugins_loaded()
        info = TOOL_REGISTRY.get(name)
        return info["func"] if info else None

registry = ToolRegistry()


