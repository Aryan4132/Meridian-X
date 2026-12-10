"""
proactive — Meridian-X Proactive Intelligence Engine (Modular Package).

Pushes unsolicited nudges to frontend via event bus when:
  1. System health anomalies are detected (CPU / RAM / Disk / Battery / Network)
  2. The user has been idle for too long
  3. The clipboard contains something interesting (URL, error, code)
  4. Ergonomic, circadian, or meeting preparation intervals trigger
"""

import sys

from . import commits, dispatcher, ergonomics, guard
from .commits import (
    _TRACEBACK_RE,
    _URL_RE,
    ARRIVAL_BRIEFING_COOLDOWN,
    CLIPBOARD_COOLDOWN,
    COMMIT_WHISPER_COOLDOWN,
    ENGINEER_FOLLOWUP_DELAY,
    FOLLOWUP_TEMPLATES,
    IDLE_NUDGE_COOLDOWN,
    IDLE_SUGGESTIONS,
    IDLE_THRESHOLD_MINUTES,
    MEMORY_CONSOLIDATION_COOLDOWN,
    _clipboard_history_buffer,
    _followup_lock,
    _last_activity_time,
    _last_arrival_briefing,
    _last_clipboard_nudge,
    _last_commit_whisper_time,
    _last_git_check,
    _last_idle_nudge,
    _last_memory_consolidation,
    _looks_like_code,
    _pending_followups,
    check_followups,
    check_git_status,
    check_idle_time,
    check_presence_arrival,
    check_proactive_commits,
    on_clipboard_proactive,
    record_user_activity,
    schedule_followup,
    trigger_what_broke_auto_fix,
)
from .dispatcher import (
    _main_loop,
    _now_str,
    dispatch_notification,
    get_main_event_loop,
    on_terminal_crash,
    on_user_motion_return,
    publish_nudge_sync,
    push_day8_context_nudge,
    push_proactive_nudge,
    set_main_event_loop,
)
from .ergonomics import (
    ERGONOMICS_COOLDOWN,
    _continuous_work_start_time,
    _focus_guard_enabled,
    _last_circadian_alert,
    _last_ergonomics_nudge_time,
    _suppressed_nudges_buffer,
    check_circadian_reminders,
    check_continuous_work_ergonomics,
    check_pomodoro_timer,
    generate_evening_winddown_digest,
    generate_focus_digest,
    generate_meeting_prep_briefing,
    generate_morning_briefing,
    pomodoro_active,
    pomodoro_break_duration,
    pomodoro_start_time,
    pomodoro_state,
    pomodoro_work_duration,
    synthesize_ambient_nudge,
    toggle_focus_guard,
)
from .guard import (
    CPU_WARN_THRESHOLD,
    DISK_PATH,
    DISK_WARN_THRESHOLD,
    RAM_WARN_THRESHOLD,
    _auto_detected_game_name,
    _auto_detected_game_pid,
    _health_cooldown,
    _is_offline,
    _last_battery_alert,
    _last_cpu_alert,
    _last_disk_alert,
    _last_network_alert,
    _last_ram_alert,
    auto_game_mode_active,
    check_active_window,
    check_battery_status,
    check_network_status,
    check_system_health,
    game_mode_active,
    get_active_process_and_title,
    get_active_window_title,
    get_app_pids,
    is_game_process_running,
    is_system_busy_or_fullscreen,
)

_SUB_MODULES = [dispatcher, guard, commits, ergonomics]


class _ProactivePackage(sys.modules[__name__].__class__):
    def __setattr__(self, name, value):
        super().__setattr__(name, value)
        for mod in _SUB_MODULES:
            if hasattr(mod, name):
                setattr(mod, name, value)


sys.modules[__name__].__class__ = _ProactivePackage

__all__ = [
    # dispatcher
    "set_main_event_loop",
    "get_main_event_loop",
    "publish_nudge_sync",
    "push_day8_context_nudge",
    "push_proactive_nudge",
    "dispatch_notification",
    "on_terminal_crash",
    "on_user_motion_return",
    # guard
    "game_mode_active",
    "auto_game_mode_active",
    "check_system_health",
    "get_active_process_and_title",
    "get_active_window_title",
    "is_system_busy_or_fullscreen",
    "is_game_process_running",
    "get_app_pids",
    "check_active_window",
    "check_battery_status",
    "check_network_status",
    # commits
    "check_presence_arrival",
    "check_proactive_commits",
    "trigger_what_broke_auto_fix",
    "record_user_activity",
    "check_idle_time",
    "on_clipboard_proactive",
    "schedule_followup",
    "check_followups",
    "check_git_status",
    # ergonomics
    "check_continuous_work_ergonomics",
    "toggle_focus_guard",
    "generate_focus_digest",
    "check_circadian_reminders",
    "check_pomodoro_timer",
    "generate_morning_briefing",
    "synthesize_ambient_nudge",
    "generate_meeting_prep_briefing",
    "generate_evening_winddown_digest",
]
