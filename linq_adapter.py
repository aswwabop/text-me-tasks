"""Linq channel adapter — interface placeholder ONLY.

The Linq sandbox is not activated yet (waiting on Linq support to correct
the registered phone number before we send "Activate"). The exact webhook
payload shape and send API will be confirmed from the Linq dashboard / docs
after activation, so nothing here guesses API details.

When activation lands, this module will:
  1. verify + parse the inbound webhook,
  2. call TaskAssistant.handle(text, user_id=<sender>),
  3. send the reply back through the Linq API.
The brain in assistant.py needs no changes.
"""

from __future__ import annotations

from assistant import TaskAssistant


class LinqAdapter:
    def __init__(self, assistant: TaskAssistant, api_key: str | None = None):
        self.assistant = assistant
        self.api_key = api_key  # TODO: load from env after activation; never commit

    def handle_webhook(self, payload: dict) -> dict:
        """Receive an inbound Linq webhook event and reply.

        TODO(after activation): confirm payload fields (sender, text,
        message id), signature verification, and the response contract
        from docs.linqapp.com, then wire:
            reply = self.assistant.handle(text, user_id=sender)
            self.send_message(sender, reply)
        """
        raise NotImplementedError(
            "Linq sandbox not activated yet — see module docstring."
        )

    def send_message(self, recipient: str, text: str) -> None:
        """Send an iMessage/SMS reply via Linq.

        TODO(after activation): implement against the real Linq send API
        using the sandbox number and API key from the dashboard.
        """
        raise NotImplementedError(
            "Linq sandbox not activated yet — see module docstring."
        )
