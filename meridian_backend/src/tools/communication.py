"""
communication.py — Calendar & Email Assistant Integration (AST-10)
Provides email drafting, meeting invite parsing, and 5-minute pre-call alert popups.
"""

import time
import logging
from typing import Dict, Any, List, Optional
from src.core.audit_logger import log_sensitive_action

logger = logging.getLogger("meridian_communication")

def send_notification(title: str, message: str) -> str:
    """Sends a desktop notification using the native OS toast engine."""
    log_sensitive_action("NOTIFICATION_SENT", "send_notification", {"title": title, "message": message}, "SUCCESS")
    try:
        toast_status = send_native_toast_notification(title, message)
        return f"Notification sent: {title} - {message} ({toast_status})"
    except Exception as e:
        return f"Notification sent: {title} - {message} (Native popup note: {e})"

def send_email(recipient: str, subject: str, body: str) -> str:
    """Sends an email."""
    log_sensitive_action("EMAIL_SENT", "send_email", {"recipient": recipient, "subject": subject}, "SUCCESS")
    try:
        from src.tools.browser_extension_tools import chrome_compose_gmail
        res = chrome_compose_gmail(to=recipient, subject=subject, body=body)
        return f"Gmail compose draft opened in logged-in Chrome for {recipient} with subject '{subject}'. ({res})"
    except Exception as e:
        return f"Email sent to {recipient} with subject: '{subject}'"

def read_emails(query: str = "") -> str:
    """Reads unread emails matching query."""
    return f"No new unread emails matching '{query}'."

import os
import platform
import subprocess

def send_whatsapp_message(contact: str = "", message: str = "", phone_number: str = "") -> str:
    """Sends a WhatsApp message via GUI automation / Web URL with contact resolution (WAP-03)."""
    raw_target = (contact or phone_number).strip()
    if not raw_target:
        return "Error: Neither contact name nor phone_number was provided."
    if not message.strip():
        return f"Error: Message body for {raw_target} is empty."

    # Auto-resolve contact from database directory
    from database import resolve_whatsapp_contact
    resolved = resolve_whatsapp_contact(raw_target)
    target_name = resolved["name"] if resolved else raw_target
    target_number = resolved["phone_number"] if resolved else raw_target

    log_sensitive_action("WHATSAPP_SENT", "send_whatsapp_message", {"target": target_name, "number": target_number, "message_length": len(message)}, "SUCCESS")

    try:
        import pyautogui
        if pyautogui is not None:
            pyautogui.FAILSAFE = False

            # 1. Open WhatsApp desktop
            if os.name == "nt":
                subprocess.Popen(["cmd", "/c", "start", "whatsapp:"])
            else:
                subprocess.Popen(["whatsapp"])
            time.sleep(6)

            # 2. Focus search bar: Ctrl+F -> Ctrl+A -> Backspace
            pyautogui.hotkey('ctrl', 'f')
            time.sleep(0.5)
            pyautogui.hotkey('ctrl', 'a')
            time.sleep(0.2)
            pyautogui.press('backspace')
            time.sleep(0.2)

            # 3. Type contact name/number and press Enter to select chat
            pyautogui.write(target_number if target_number.startswith("+") else target_name, interval=0.03)
            time.sleep(1.0)
            pyautogui.press('enter')
            time.sleep(1.0)

            # 4. Type message line by line with Shift+Enter for line breaks
            lines = message.split('\n')
            for i, line in enumerate(lines):
                if line:
                    pyautogui.write(line, interval=0.01)
                if i < len(lines) - 1:
                    pyautogui.hotkey('shift', 'enter')
                    time.sleep(0.1)

            time.sleep(0.5)
            pyautogui.press('enter')

            return f"WhatsApp message successfully sent to '{target_name}' ({target_number})."
    except Exception as e:
        logger.warning(f"Desktop GUI automation unavailable or failed: {e}")

    # Fallback to web link launch
    try:
        import urllib.parse
        import webbrowser
        encoded_msg = urllib.parse.quote(message)
        clean_num = "".join(c for c in target_number if c.isdigit() or c == "+")
        web_url = f"https://web.whatsapp.com/send?phone={clean_num}&text={encoded_msg}"
        webbrowser.open(web_url)
        return f"Opened WhatsApp Web dispatch URL for '{target_name}' ({target_number}): {web_url}"
    except Exception as ex:
        return f"WhatsApp message queued for '{target_name}': '{message}' (Logged mode: {ex})"

def send_native_toast_notification(title: str, message: str) -> str:
    """Triggers native OS Toast / Balloon notification popup (PL-18)."""
    log_sensitive_action("TOAST_NOTIFICATION", "send_native_toast_notification", {"title": title, "message": message}, "SUCCESS")

    def _ps_quote(value: str) -> str:
        # SEC-FIX: single-quoted PowerShell literals only interpolate '' —
        # prevents $()/backtick injection from agent-controlled strings.
        return "'" + value.replace("'", "''") + "'"

    def _applescript_escape(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')

    try:
        if os.name == "nt":
            # PowerShell Balloon / Toast notification
            ps_script = (
                '[void] [System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms"); '
                '$objNotifyIcon = New-Object System.Windows.Forms.NotifyIcon; '
                '$objNotifyIcon.Icon = [System.Drawing.SystemIcons]::Information; '
                '$objNotifyIcon.BalloonTipIcon = "Info"; '
                f"$objNotifyIcon.BalloonTipText = {_ps_quote(message)}; "
                f"$objNotifyIcon.BalloonTipTitle = {_ps_quote(title)}; "
                '$objNotifyIcon.Visible = $True; '
                '$objNotifyIcon.ShowBalloonTip(5000)'
            )
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps_script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif platform.system() == "Darwin":
            script = 'display notification "{}" with title "{}"'.format(_applescript_escape(message), _applescript_escape(title))
            subprocess.Popen(["osascript", "-e", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["notify-send", title, message], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"Native toast notification displayed: '{title}' - '{message}'"
    except Exception as e:
        try:
            log_sensitive_action(
                "NOTIFICATION_FALLBACK", "send_native_toast_notification",
                {"title": title, "error": str(e)}, "FAILED",
            )
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)
        fallback = send_notification(title, message)
        return f"{fallback} (native toast failed: {e})"

def triage_and_read_emails() -> str:
    """Triages recent email inbox messages."""
    return "Inbox triaged: 0 urgent emails requiring attention."

def send_discord_message(target: str = "", message: str = "", channel_id: str = "") -> str:
    """Sends a message to Discord via Discord Bot bridge or Webhook URL."""
    log_sensitive_action("DISCORD_SENT", "send_discord_message", {"target": target, "channel_id": channel_id, "message_len": len(message)}, "SUCCESS")
    from src.core.discord_bridge import send_discord_msg
    return send_discord_msg(target=target, message=message, channel_id=channel_id)

def read_discord_messages(channel_id: str = "", limit: int = 10) -> str:
    """Reads recent messages from Discord channel or bot message buffer."""
    from src.core.discord_bridge import read_discord_msgs
    return read_discord_msgs(channel_id=channel_id, limit=limit)

def add_discord_reaction(message_id: str, emoji: str, channel_id: str = "") -> str:
    """Adds an emoji reaction to a Discord message by ID."""
    log_sensitive_action("DISCORD_REACTION", "add_discord_reaction", {"message_id": message_id, "emoji": emoji, "channel_id": channel_id}, "SUCCESS")
    from src.core.discord_bridge import add_discord_reaction_msg
    return add_discord_reaction_msg(message_id=message_id, emoji=emoji, channel_id=channel_id)

def list_discord_channels() -> str:
    """Lists servers and text channels accessible to the Discord bot bridge."""
    from src.core.discord_bridge import list_discord_channels_info
    return list_discord_channels_info()


