"""Channel-agnostic assistant brain for the SMS personal task assistant.

Input:  a text message (+ optional conversation history, currently unused
        except as a hook for future multi-turn logic)
Output: a reply text

No channel (Linq / iMessage / SMS) code lives here. The Linq adapter will
call ``TaskAssistant.handle`` once the sandbox is activated; until then the
local CLI and web simulators call the same entry point.

Standard library only. Tasks persist in a local JSON file.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# --------------------------------------------------------------------------
# Language helpers
# --------------------------------------------------------------------------

_CJK = re.compile(r"[一-鿿]")


def detect_language(text: str) -> str:
    """Reply in Chinese for Chinese input, English otherwise (demo default)."""
    return "zh" if _CJK.search(text or "") else "en"


# --------------------------------------------------------------------------
# Time parsing (deliberately small: today/tomorrow/day-after + a clock time)
# --------------------------------------------------------------------------

_CN_NUM = {
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6,
    "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12,
}
_CN_DAY = {"今天": 0, "明天": 1, "后天": 2}
_EN_DAY = {"today": 0, "tonight": 0, "this evening": 0, "tomorrow": 1,
           "tomorrow evening": 1, "tomorrow night": 1, "day after tomorrow": 2}


def _cn_number(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return _CN_NUM.get(token)


def parse_when(text: str, now: datetime) -> datetime | None:
    """Extract a due datetime from Chinese or English text, or return None."""
    # --- Chinese: 明天下午三点 / 后天上午9点半 / 今天晚上八点十五分 / 明天15:00
    m = re.search(
        r"(今天|明天|后天)?\s*(上午|中午|下午|晚上|凌晨)?\s*"
        r"(\d{1,2}|十[一二]?|[一二两三四五六七八九])\s*点\s*"
        r"(半|\d{1,2}\s*分|十[一二三四五六七八九]?分|[一二三四五]十[一二三四五六七八九]?分?)?",
        text,
    )
    if m and (m.group(1) or m.group(2)):
        day_offset = _CN_DAY.get(m.group(1) or "今天", 0)
        hour = _cn_number(m.group(3))
        if hour is None:
            return None
        period = m.group(2)
        if period in ("下午", "晚上") and hour < 12:
            hour += 12
        elif period == "中午" and hour < 12:
            hour = 12 if hour == 12 else hour + 12 if hour <= 2 else hour
        elif period == "凌晨" and hour == 12:
            hour = 0
        minute = 0
        tail = (m.group(4) or "").replace(" ", "")
        if tail == "半":
            minute = 30
        elif tail:
            digits = re.match(r"\d+", tail)
            if digits:
                minute = int(digits.group())
            else:  # e.g. 十五分 / 四十五分 / 二十分
                core = tail.rstrip("分")
                if core.startswith("十"):
                    minute = 10 + _CN_NUM.get(core[1:], 0)
                elif "十" in core:
                    tens_part, _, ones_part = core.partition("十")
                    minute = _CN_NUM.get(tens_part, 0) * 10 + _CN_NUM.get(ones_part, 0)
                else:
                    minute = _CN_NUM.get(core, 0)
        base = (now + timedelta(days=day_offset)).replace(
            hour=hour % 24, minute=minute, second=0, microsecond=0
        )
        return base

    # --- Chinese HH:MM with a day word: 明天 15:00
    m = re.search(r"(今天|明天|后天)\s*(\d{1,2}):(\d{2})", text)
    if m:
        base = (now + timedelta(days=_CN_DAY[m.group(1)])).replace(
            hour=int(m.group(2)), minute=int(m.group(3)), second=0, microsecond=0
        )
        return base

    # --- English: tomorrow at 3pm / tonight at 9pm / tomorrow evening at 7
    # A bare evening phrase with no clock time defaults to 8pm that day,
    # because "remind me tonight" is how people actually text.
    m = re.search(
        r"(day after tomorrow|tomorrow evening|tomorrow night|this evening|"
        r"tonight|tomorrow|today)?\s*(?:at\s+)?"
        r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
        text.lower(),
    )
    if m and (m.group(1) or m.group(4)):
        day_phrase = m.group(1) or "today"
        day_offset = _EN_DAY.get(day_phrase, 0)
        hour = int(m.group(2))
        minute = int(m.group(3) or 0)
        meridiem = m.group(4)
        if meridiem == "pm" and hour < 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        elif meridiem is None and hour < 12 and re.search(
                r"tonight|evening|night", day_phrase):
            hour += 12  # "tonight at 9" means 9pm
        if hour > 23 or minute > 59:
            return None
        return (now + timedelta(days=day_offset)).replace(
            hour=hour, minute=minute, second=0, microsecond=0
        )
    m = re.search(r"\b(tonight|this evening|tomorrow evening|tomorrow night)\b",
                  text.lower())
    if m:
        return (now + timedelta(days=_EN_DAY[m.group(1)])).replace(
            hour=20, minute=0, second=0, microsecond=0
        )
    return None


# --------------------------------------------------------------------------
# Title extraction
# --------------------------------------------------------------------------

_TIME_PHRASES_ZH = re.compile(
    r"(今天|明天|后天)?\s*(上午|中午|下午|晚上|凌晨)?\s*"
    r"(\d{1,2}|十[一二]?|[一二两三四五六七八九])\s*点\s*"
    r"(半|\d{1,2}\s*分|十[一二三四五六七八九]?分|[一二三四五]十[一二三四五六七八九]?分?)?"
    r"|(今天|明天|后天)\s*\d{1,2}:\d{2}"
)
_TIME_PHRASES_EN = re.compile(
    r"\b(day after tomorrow|tomorrow evening|tomorrow night|this evening|"
    r"tonight|tomorrow|today)\b|\bat\s+\d{1,2}(:\d{2})?\s*(am|pm)?\b"
    r"|\b\d{1,2}(:\d{2})?\s*(am|pm)\b",
    re.IGNORECASE,
)


def extract_title(text: str, lang: str) -> str:
    title = text.strip().rstrip("。.!！?？")
    if lang == "zh":
        title = _TIME_PHRASES_ZH.sub("", title)
        title = re.sub(r"^(请)?(帮我)?(提醒我|记得|记一下|记下|添加|新增)", "", title)
        title = re.sub(r"(提醒我|记得提醒我)$", "", title)
    else:
        title = _TIME_PHRASES_EN.sub("", title)
        title = re.sub(
            r"^(please\s+)?(remind me to|remind me|remember to|add|note down)\s+",
            "", title, flags=re.IGNORECASE,
        )
    title = re.sub(r"\s+", " ", title).strip(" ,，、")
    return title


# --------------------------------------------------------------------------
# Intent detection
# --------------------------------------------------------------------------

_ORDINALS_ZH = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
                "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_ORDINALS_EN = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}


def parse_complete_index(text: str) -> int | None:
    """Return 1-based index of the task to complete, or None."""
    m = re.search(r"第\s*([一二三四五六七八九十]|\d+)\s*(件|个|条|项)?", text)
    if m and re.search(r"做完|完成|好了|搞定", text):
        token = m.group(1)
        return int(token) if token.isdigit() else _ORDINALS_ZH.get(token)
    low = text.lower()
    if re.search(r"\b(done|finished|complete[d]?|checked off)\b", low):
        m = re.search(r"#(\d+)", low)
        if m:
            return int(m.group(1))
        for word, idx in _ORDINALS_EN.items():
            if re.search(rf"\b{word}\b", low):
                return idx
        if re.search(r"\b(it|that|this)\b", low):
            return 1
    return None


def is_list_request(text: str) -> bool:
    if re.search(r"还有什么|没做完|未完成|待办|清单|列表|剩下什么", text):
        return True
    return bool(re.search(
        r"what('s| is| do i have)?.*(left|to do|remaining|on my list)"
        r"|list (my )?(tasks|todos)|show (my )?(tasks|todos)",
        text.lower(),
    ))


def is_add_request(text: str) -> bool:
    if re.search(r"提醒我|记得|记一下|记下|添加|新增|待办", text):
        return True
    return bool(re.search(
        r"remind me|remember to|add (a )?(task|todo)|note down", text.lower()
    ))


# --------------------------------------------------------------------------
# Store (local JSON)
# --------------------------------------------------------------------------

class JsonStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._save({"tasks": [], "pending": {}})

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"tasks": [], "pending": {}}

    def _save(self, data: dict) -> None:
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def tasks(self, user_id: str) -> list[dict]:
        return [t for t in self._load()["tasks"] if t["user_id"] == user_id]

    def add_task(self, user_id: str, title: str, due: datetime | None) -> dict:
        data = self._load()
        task = {
            "id": uuid.uuid4().hex[:8],
            "user_id": user_id,
            "title": title,
            "due_at": due.isoformat() if due else None,
            "done": False,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "completed_at": None,
        }
        data["tasks"].append(task)
        self._save(data)
        return task

    def complete_task(self, task_id: str) -> dict | None:
        data = self._load()
        for task in data["tasks"]:
            if task["id"] == task_id:
                task["done"] = True
                task["completed_at"] = datetime.now().isoformat(timespec="seconds")
                self._save(data)
                return task
        return None

    def set_pending(self, user_id: str, title: str | None) -> None:
        data = self._load()
        if title:
            data.setdefault("pending", {})[user_id] = title
        else:
            data.get("pending", {}).pop(user_id, None)
        self._save(data)

    def get_pending(self, user_id: str) -> str | None:
        return self._load().get("pending", {}).get(user_id)


# --------------------------------------------------------------------------
# Brain
# --------------------------------------------------------------------------

def _fmt_due(due: datetime, now: datetime, lang: str) -> str:
    if lang == "zh":
        delta = (due.date() - now.date()).days
        day = {0: "今天", 1: "明天", 2: "后天"}.get(delta, due.strftime("%m月%d日"))
        return f"{day} {due:%H:%M}"
    delta = (due.date() - now.date()).days
    day = {0: "today", 1: "tomorrow"}.get(delta, due.strftime("%b %d"))
    return f"{day} at {due:%I:%M %p}".replace(" 0", " ")


class TaskAssistant:
    """One entry point for every channel: handle(text) -> reply text."""

    def __init__(self, store_path: str | Path, now_provider=None):
        self.store = JsonStore(store_path)
        self._now = now_provider or datetime.now

    # -- public ------------------------------------------------------------
    def handle(self, text: str, history: list | None = None,
               user_id: str = "default") -> str:
        text = (text or "").strip()
        lang = detect_language(text)
        now = self._now()
        if not text:
            return "在呢，你说。" if lang == "zh" else "I'm here — go ahead."

        # Follow-up answer to "when should I remind you?"
        pending = self.store.get_pending(user_id)
        if pending:
            when = parse_when(text, now)
            if when:
                self.store.set_pending(user_id, None)
                return self._confirm_add(user_id, pending, when, now, lang)
            self.store.set_pending(user_id, None)  # new topic; drop pending

        idx = parse_complete_index(text)
        if idx is not None:
            return self._complete(user_id, idx, lang)
        if re.search(r"做完了|完成了|搞定了", text) or re.fullmatch(
            r"(done|finished)[.!]?", text.lower()
        ):
            return self._complete(user_id, 1, lang)
        if is_list_request(text):
            return self._list(user_id, now, lang)
        if is_add_request(text) or parse_when(text, now):
            return self._add(user_id, text, now, lang)
        return self._fallback(lang)

    # -- intents ------------------------------------------------------------
    def _add(self, user_id: str, text: str, now: datetime, lang: str) -> str:
        when = parse_when(text, now)
        title = extract_title(text, lang)
        if not title:
            return ("想让我记什么呀？比如「明天下午三点提醒我交作业」。"
                    if lang == "zh" else
                    "What should I note down? Try: \"Remind me to submit "
                    "my homework tomorrow at 3pm.\"")
        if when is None:
            self.store.set_pending(user_id, title)
            return (f"好，「{title}」记下了。想让我什么时候提醒你？"
                    "比如「明天下午三点」或「今天晚上九点」。"
                    if lang == "zh" else
                    f"Got it — \"{title}\". When should I remind you? "
                    "Try \"tomorrow at 3pm\" or \"tonight at 9pm\".")
        return self._confirm_add(user_id, title, when, now, lang)

    def _confirm_add(self, user_id: str, title: str, when: datetime,
                     now: datetime, lang: str) -> str:
        self.store.add_task(user_id, title, when)
        due = _fmt_due(when, now, lang)
        if lang == "zh":
            return f"好啦，记下了：{due} 提醒你「{title}」。到时候我会喊你的。"
        return f"Done — I'll remind you to {title} {due}."

    def _open_tasks(self, user_id: str) -> list[dict]:
        tasks = [t for t in self.store.tasks(user_id) if not t["done"]]
        return sorted(tasks, key=lambda t: t["due_at"] or "9999")

    def _list(self, user_id: str, now: datetime, lang: str) -> str:
        open_tasks = self._open_tasks(user_id)
        if not open_tasks:
            return ("都做完啦，今天没有未完成的事项，安心休息吧。"
                    if lang == "zh" else
                    "All clear — nothing left on your list. Nice work!")
        lines = []
        for i, task in enumerate(open_tasks, 1):
            due = (datetime.fromisoformat(task["due_at"])
                   if task["due_at"] else None)
            suffix = f"（{_fmt_due(due, now, lang)}）" if due and lang == "zh" \
                else f" ({_fmt_due(due, now, lang)})" if due else ""
            lines.append(f"{i}. {task['title']}{suffix}")
        if lang == "zh":
            return "还没做完的有这些：\n" + "\n".join(lines)
        return "Here's what's still open:\n" + "\n".join(lines)

    def _complete(self, user_id: str, index: int, lang: str) -> str:
        open_tasks = self._open_tasks(user_id)
        if not open_tasks:
            return ("清单上已经没有未完成的事项啦。"
                    if lang == "zh" else
                    "There's nothing open on your list right now.")
        if index < 1 or index > len(open_tasks):
            return (f"清单上一共 {len(open_tasks)} 件，你说的是第几件呀？"
                    if lang == "zh" else
                    f"You have {len(open_tasks)} open item(s) — which one "
                    "did you finish?")
        task = self.store.complete_task(open_tasks[index - 1]["id"])
        remaining = len(open_tasks) - 1
        if lang == "zh":
            tail = (f"还剩 {remaining} 件，慢慢来。" if remaining
                    else "全部完成啦，今天可以好好休息了！")
            return f"太棒了，「{task['title']}」搞定！{tail}"
        tail = (f"{remaining} to go — you've got this." if remaining
                else "That's everything done. Enjoy the rest of your day!")
        return f"Nice work — \"{task['title']}\" is done. {tail}"

    def _fallback(self, lang: str) -> str:
        if lang == "zh":
            return ("我可以帮你记待办、查清单、标记完成。试试："
                    "「明天下午三点提醒我交作业」，或者问我"
                    "「我今天还有什么没做完？」")
        return ("I can note down tasks, show your list, and check things "
                "off. Try: \"Remind me to submit my homework tomorrow at "
                "3pm\", or ask \"What's left today?\"")
