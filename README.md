# wxauto-qt

WeChat automation controller for **Qt-based WeChat 4.x** (`mmui::MainWindow`).

Unlike [wxauto](https://github.com/cluic/wxauto) which targets legacy WeChat 3.9.x
(`WeChatMainWndForPC`), this library works with the new Qt-framework WeChat client
through raw Windows UI Automation.

## Quick start

```python
from wxauto_qt import WeChatController

ctrl = WeChatController()
assert ctrl.is_available(), "WeChat must be running and logged in"

# List sessions
for name in ctrl.get_session_list():
    print(name)

# Read new messages
for msg in ctrl.get_new_messages():
    print(f"[{msg.sender_name}] {msg.text}")
    ctrl.send_reply(msg, "Got it!")
```

## Install

```bash
pip install wxauto-qt
```

Or from source:

```bash
pip install git+https://github.com/PiSamC/wxauto-qt.git
```

## Requirements

- Windows 10 / 11
- Python 3.8+
- WeChat 4.x (Qt-based, logged in)

## API

### `WeChatController`

| Method | Description |
|---|---|
| `is_available()` | Check if WeChat window is reachable |
| `get_session_list()` | Return list of session/contact names |
| `get_new_messages()` | Scan all sessions for unseen messages |
| `send_reply(msg, text)` | Open the chat and send a text reply |
| `clear_seen()` | Reset seen-message tracking |

### `Message`

| Field | Type | Description |
|---|---|---|
| `sender_name` | `str` | Display name of the sender |
| `sender_id` | `str` | Internal dedup key |
| `text` | `str` | Message body |
| `is_group` | `bool` | Whether from a group chat |
| `session_name` | `str` | The session this message belongs to |

### `find_descendant_by_class(ctrl, class_name, max_depth=20)`

Recursively walk the UIA tree looking for a control by Qt class name.

## How it works

The library navigates the WeChat UI tree via Windows UI Automation:

| Element | UIA Class |
|---|---|
| Main window | `mmui::MainWindow` |
| Session list | `mmui::XTableView` |
| Message list | `mmui::RecyclerListView` |
| Chat input | `mmui::ChatInputField` |

## License

MIT
