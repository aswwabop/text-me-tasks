# Text-Me Tasks — a personal task assistant in your messages

**Merry Shipmas · Linq track ("One Text Away")**

## The problem

To-do apps ask you to open them. The moment you think of something —
"submit homework tomorrow at 3" — you're usually already in a chat.
Text-Me Tasks lives where the thought happens: you text it like a person,
and it remembers, lists, and checks things off in the same conversation.
No new app, no account, no form to fill in.

## How it works

The project is split into two layers so the assistant logic never depends
on a messaging vendor:

- **Assistant brain** (`assistant.py`) — channel-agnostic. Input is a text
  message (plus optional history), output is a reply text. It understands
  natural reminders in English and Chinese ("tomorrow at 3pm",
  "明天下午三点"), lists open tasks, and marks items done by position
  ("the first one is done" / "第一件做完了"). If a reminder has no time,
  it asks — and understands the follow-up answer. Tasks persist in a
  local JSON file (`data/tasks.json`). Python standard library only;
  no paid APIs.
- **Channel adapter** (`linq_adapter.py`) — the Linq iMessage/SMS layer:
  receive webhook → call the brain → send the reply. Currently an
  interface placeholder with TODOs, to be wired to the real Linq API
  once the sandbox number is activated. The brain needs no changes.

Until activation, two local simulators exercise the exact same brain:

- `simulator_cli.py` — command-line chat
- `server.py` + `web/index.html` — an iMessage-style web chat window
  with one-tap demo buttons

## Run it

```bash
# Web simulator (then open http://127.0.0.1:8765)
python3 server.py

# Command-line simulator
python3 simulator_cli.py

# Scripted 3-act demo, Chinese + English
python3 simulator_cli.py --demo

# Tests
python3 -m unittest discover tests -v
```

Requires Python 3.10+. No dependencies to install.

## Demo script (3 acts)

| Act | You text | Assistant |
|-----|----------|-----------|
| 1 | "Remind me to submit my homework tomorrow at 3pm" | "Done — I'll remind you to submit my homework tomorrow at 3:00 PM." |
| 2 | "What's left today?" | "Here's what's still open: 1. submit my homework (tomorrow at 3:00 PM)" |
| 3 | "The first one is done" | "Nice work — "submit my homework" is done. That's everything done. Enjoy the rest of your day!" |

The same script works in Chinese:
「明天下午三点提醒我交作业」→「我今天还有什么没做完？」→「第一件做完了」.
Replies follow the language of your message; English is the default.

A recorded run is in `tests/demo_transcript.txt`; unit tests covering
the script, time parsing, and the ask-for-a-time follow-up are in
`tests/test_three_acts.py`.

## Status / next steps

- [x] Assistant brain + local JSON store
- [x] CLI and web simulators, 3-act demo verified end to end
- [ ] Activate the Linq sandbox number and wire `linq_adapter.py`
      to the real webhook + send API
- [ ] Real-device iMessage test, screenshots, demo video
