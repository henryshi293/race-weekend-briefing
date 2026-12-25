"""Connect the agent to Gemini."""

import os

from briefing.agent import Call, as_json

DEFAULT_MODEL = "gemini-3.8-flash"


class GeminiModel:
    """One conversation with Gemini, through the Interactions API."""

    def __init__(self, model: str = DEFAULT_MODEL):
        from google import genai

        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError(
                "Set GEMINI_API_KEY first. A free key: https://aistudio.google.com/apikey"
            )
        self._client = genai.Client(api_key=key)
        self._model = model

    def start(self, system: str, prompt: str, tools: list[dict]) -> list[Call]:
        self._settings = {
            "model": self._model,
            "system_instruction": system,
            "tools": [{"type": "function", **tool} for tool in tools],
        }
        return self._send(input=prompt)

    def reply(self, results: list[tuple[Call, dict]]) -> list[Call]:
        answers = [
            {
                "type": "function_result",
                "name": call.name,
                "call_id": call.id,
                "result": [{"type": "text", "text": as_json(result)}],
            }
            for call, result in results
        ]
        return self._send(input=answers, previous_interaction_id=self._last)

    def _send(self, **request) -> list[Call]:
        interaction = self._client.interactions.create(**self._settings, **request)
        self._last = interaction.id
        return [
            Call(step.id, step.name, dict(step.arguments or {}))
            for step in interaction.steps
            if step.type == "function_call"
        ]
