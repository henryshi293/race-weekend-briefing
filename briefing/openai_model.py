"""Connect the agent to OpenAI.

This is the only file that knows about a provider. To use another one, write a
class with the same `start` and `reply` methods and pass it to `write_briefing`.
"""

import json
import os

from briefing.agent import Call, as_json

DEFAULT_MODEL = "gpt-6.1-terra"


class OpenAIModel:
    """One conversation, through the Responses API."""

    def __init__(self, model: str = DEFAULT_MODEL, client=None):
        if client is None:
            from openai import OpenAI

            if not os.environ.get("OPENAI_API_KEY"):
                raise RuntimeError(
                    "Set OPENAI_API_KEY first. Keys: https://platform.openai.com/api-keys"
                )
            client = OpenAI()
        self._client = client
        self._model = model

    def start(self, system: str, prompt: str, tools: list[dict]) -> list[Call]:
        # Sent every time, because a follow-up request does not inherit the instructions.
        self._settings = {
            "model": self._model,
            "instructions": system,
            # Strict mode would force the model to fill in optional parameters.
            "tools": [{"type": "function", "strict": False, **tool} for tool in tools],
        }
        return self._send(input=prompt)

    def reply(self, results: list[tuple[Call, dict]]) -> list[Call]:
        answers = [
            {"type": "function_call_output", "call_id": call.id, "output": as_json(result)}
            for call, result in results
        ]
        return self._send(input=answers, previous_response_id=self._last)

    def _send(self, **request) -> list[Call]:
        response = self._client.responses.create(**self._settings, **request)
        self._last = response.id
        return [
            Call(item.call_id, item.name, json.loads(item.arguments or "{}"))
            for item in response.output
            if item.type == "function_call"
        ]
