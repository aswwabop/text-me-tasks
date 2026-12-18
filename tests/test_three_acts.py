"""Three-act demo tests + parser spot checks. Run: python3 -m unittest discover tests"""

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from assistant import TaskAssistant, parse_when  # noqa: E402

NOW = datetime(2026, 12, 14, 14, 0)  # fixed clock: Mon 2026-12-14 14:00


def fresh_bot(tmp: str) -> TaskAssistant:
    return TaskAssistant(Path(tmp) / "tasks.json", now_provider=lambda: NOW)


class ThreeActsZh(unittest.TestCase):
    def test_demo_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = fresh_bot(tmp)
            r1 = bot.handle("明天下午三点提醒我交作业")
            self.assertIn("交作业", r1)
            self.assertIn("明天 15:00", r1)
            r2 = bot.handle("我今天还有什么没做完？")
            self.assertIn("1. 交作业", r2)
            r3 = bot.handle("第一件做完了")
            self.assertIn("交作业", r3)
            self.assertIn("全部完成", r3)
            r4 = bot.handle("我今天还有什么没做完？")
            self.assertIn("没有未完成", r4)


class ThreeActsEn(unittest.TestCase):
    def test_demo_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = fresh_bot(tmp)
            r1 = bot.handle("Remind me to submit my homework tomorrow at 3pm")
            self.assertIn("submit my homework", r1)
            self.assertIn("tomorrow at 3:00 PM", r1)
            r2 = bot.handle("What's left today?")
            self.assertIn("1. submit my homework", r2)
            r3 = bot.handle("The first one is done")
            self.assertIn("submit my homework", r3)
            self.assertIn("everything done", r3)


class ParserAndFallbacks(unittest.TestCase):
    def test_time_variants(self):
        self.assertEqual(parse_when("后天上午九点半开会", NOW),
                         datetime(2026, 12, 16, 9, 30))
        self.assertEqual(parse_when("今天晚上八点十五分", NOW),
                         datetime(2026, 12, 14, 20, 15))
        self.assertEqual(parse_when("tomorrow at 9:30 am", NOW),
                         datetime(2026, 12, 15, 9, 30))
        # Peer feedback (2026-12-18): "tonight" phrasing must parse.
        self.assertEqual(parse_when("water plants tonight at 9pm", NOW),
                         datetime(2026, 12, 14, 21, 0))
        self.assertEqual(parse_when("tomorrow evening at 7", NOW),
                         datetime(2026, 12, 15, 19, 0))
        self.assertEqual(parse_when("remind me tonight", NOW),
                         datetime(2026, 12, 14, 20, 0))
        self.assertIsNone(parse_when("提醒我买牛奶", NOW))

    def test_tonight_free_text_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = fresh_bot(tmp)
            r = bot.handle("Remind me to water plants tonight at 9pm")
            self.assertIn("water plants", r)
            self.assertNotIn("tonight", r.split("water plants")[0][-20:])
            self.assertIn("today at 9:00 PM", r)

    def test_missing_time_asks_then_accepts_followup(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = fresh_bot(tmp)
            r1 = bot.handle("提醒我买牛奶")
            self.assertIn("什么时候", r1)
            r2 = bot.handle("明天上午九点")
            self.assertIn("买牛奶", r2)
            self.assertIn("明天 09:00", r2)

    def test_unknown_input_guides_user(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = fresh_bot(tmp)
            self.assertIn("记待办", bot.handle("你好呀"))
            self.assertIn("note down tasks", bot.handle("hello there"))


if __name__ == "__main__":
    unittest.main()
