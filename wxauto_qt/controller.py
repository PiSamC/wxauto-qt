"""
WeChat automation controller for Qt-based WeChat 4.x.

Targets ``mmui::MainWindow`` (new Qt framework) instead of the legacy
``WeChatMainWndForPC`` window class used by WeChat 3.9.x.

Usage::

    from wxauto_qt import WeChatController, Message

    ctrl = WeChatController()
    if not ctrl.is_available():
        print("WeChat not running")
        exit(1)

    sessions = ctrl.get_session_list()
    msgs = ctrl.get_new_messages()
    ctrl.send_reply(msgs[0], "Hello from wxauto-qt!")
"""

import time
import re
import win32gui
import uiautomation as uia
from dataclasses import dataclass
from typing import Optional


@dataclass
class Message:
    """Represents a WeChat message."""
    sender_name: str
    sender_id: str
    text: str
    is_group: bool
    session_name: str = ""


def find_descendant_by_class(ctrl, class_name: str, max_depth: int = 20):
    """Recursively search for a descendant control by ClassName.

    Args:
        ctrl: A UIAutomation control to search from.
        class_name: The Qt/C++ class name to match (e.g. ``mmui::XTableView``).
        max_depth: Maximum recursion depth.

    Returns:
        The first matching control, or ``None``.
    """
    if max_depth <= 0:
        return None
    try:
        for child in ctrl.GetChildren():
            try:
                if child.ClassName == class_name:
                    return child
            except Exception:
                pass
            result = find_descendant_by_class(child, class_name, max_depth - 1)
            if result is not None:
                return result
    except Exception:
        pass
    return None


class WeChatController:
    """UIAutomation-based controller for Qt WeChat (4.x).

    Provides session listing, message reading, and message sending
    through Windows UI Automation — no injection or hooking required.
    """

    def __init__(self):
        self._seen_texts: set[str] = set()

    # ------------------------------------------------------------------
    # Window helpers
    # ------------------------------------------------------------------

    def _get_window(self):
        """Return the ``mmui::MainWindow`` control, or ``None``."""
        try:
            w = uia.WindowControl(ClassName="mmui::MainWindow", searchDepth=1)
            if w.Exists():
                return w
        except Exception:
            pass
        return None

    def is_available(self) -> bool:
        """Check whether WeChat is running and reachable."""
        return self._get_window() is not None

    @staticmethod
    def _bring_to_front():
        """Ensure the WeChat window is visible and focused."""
        results = []

        def _callback(h, r):
            if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) == "微信":
                r.append(h)
                return False
            return True

        win32gui.EnumWindows(_callback, results)
        if not results:
            hwnd = win32gui.FindWindow("WeChatMainWndForPC", None)
        else:
            hwnd = results[0]

        if hwnd:
            win32gui.ShowWindow(hwnd, 1)
            win32gui.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 3)
            win32gui.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 3)
            time.sleep(0.2)

        win = uia.WindowControl(ClassName="mmui::MainWindow", searchDepth=1)
        if win.Exists():
            try:
                win.SwitchToThisWindow()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Session list
    # ------------------------------------------------------------------

    def _get_session_list_items(self):
        """Return ``(name, control)`` tuples for each ChatSessionCell."""
        self._bring_to_front()
        win = self._get_window()
        if not win:
            return []

        table = find_descendant_by_class(win, "mmui::XTableView")
        if not table:
            return []

        results = []
        for item in table.GetChildren():
            if item.ControlTypeName == "ListItemControl":
                raw = item.Name
                name = raw.split("\n")[0].strip() if raw else ""
                if name:
                    results.append((name, item))
        return results

    def get_session_list(self) -> list[str]:
        """Return the names of all visible chat sessions."""
        return [name for name, _ in self._get_session_list_items()]

    # ------------------------------------------------------------------
    # Chat navigation
    # ------------------------------------------------------------------

    def _open_chat(self, name: str) -> bool:
        """Open a chat session by clicking its list item."""
        for sname, ctrl in self._get_session_list_items():
            if sname == name:
                ctrl.Click()
                time.sleep(1)
                return True
        return False

    # ------------------------------------------------------------------
    # Read messages
    # ------------------------------------------------------------------

    def _get_current_chat_messages(self) -> list[dict]:
        """Return messages from the currently open chat."""
        win = self._get_window()
        if not win:
            return []

        msg_list = find_descendant_by_class(win, "mmui::RecyclerListView")
        if not msg_list:
            return []

        messages = []
        for item in msg_list.GetChildren():
            if item.ControlTypeName != "ListItemControl":
                continue
            text = item.Name.strip()
            if not text:
                continue
            if re.match(r"^\d{1,2}:\d{2}$", text) or re.match(
                r"^\d{4}/\d{1,2}/\d{1,2}$", text
            ):
                continue
            messages.append({"content": text, "id": abs(hash(text))})

        return messages

    # ------------------------------------------------------------------
    # Send messages
    # ------------------------------------------------------------------

    def _send_msg_in_current_chat(self, text: str) -> bool:
        """Type and send *text* in the currently open chat."""
        self._bring_to_front()
        win = self._get_window()
        if not win:
            return False

        input_field = find_descendant_by_class(win, "mmui::ChatInputField")
        if not input_field:
            return False

        input_field.Click()
        time.sleep(0.1)

        import pyperclip
        pyperclip.copy(text)
        input_field.SendKeys("{Ctrl}v")
        time.sleep(0.1)
        input_field.SendKeys("{Enter}")
        return True

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_new_messages(self) -> list[Message]:
        """Scan all sessions for unseen messages.

        This opens each session in turn, reads the message list, and
        returns any content not seen previously.  Already-seen messages
        are tracked in-memory by this controller instance.
        """
        result = []
        sessions = self.get_session_list()

        for session_name in sessions:
            if not self._open_chat(session_name):
                continue

            is_group = "@chatroom" in session_name or "群" in session_name
            msgs = self._get_current_chat_messages()

            for msg in msgs:
                text = msg["content"]
                msg_id = f"{session_name}:{msg['id']}"
                if msg_id in self._seen_texts:
                    continue
                self._seen_texts.add(msg_id)

                if is_group:
                    lines = text.split("\n", 1)
                    if len(lines) > 1:
                        sender = lines[0]
                        content = lines[1]
                    else:
                        sender = session_name
                        content = text
                else:
                    sender = session_name
                    content = text

                if sender and content:
                    sid = f"{session_name}::{sender}" if is_group else session_name
                    result.append(
                        Message(
                            sender_name=sender,
                            sender_id=sid,
                            text=content,
                            is_group=is_group,
                            session_name=session_name,
                        )
                    )

        return result

    def send_reply(self, msg: Message, text: str) -> bool:
        """Open the chat for *msg* and send *text* as a reply."""
        target = msg.session_name or msg.sender_name
        if not self._open_chat(target):
            return False
        time.sleep(0.3)
        return self._send_msg_in_current_chat(text)

    def clear_seen(self):
        """Forget all previously seen message IDs.

        The next call to :meth:`get_new_messages` will return every
        message in every session.
        """
        self._seen_texts.clear()
