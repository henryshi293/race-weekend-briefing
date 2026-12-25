"""The request and response shapes, checked against a fake client and not OpenAI."""

from types import SimpleNamespace as Obj

from briefing.agent import tools_for
from briefing.openai_model import OpenAIModel


class FakeResponses:
    def __init__(self):
        self.requests = []

    def create(self, **request):
        self.requests.append(request)
        call = Obj(
            type="function_call", call_id="c1", name="lap_record", arguments='{"circuit": "monza"}'
        )
        return Obj(id=f"r{len(self.requests)}", output=[Obj(type="reasoning"), call])


def test_a_conversation_keeps_its_rules_and_links_its_turns():
    responses = FakeResponses()
    model = OpenAIModel("some-model", client=Obj(responses=responses))

    [call] = model.start("the rules", "the prompt", tools_for("die-hard"))
    assert (call.id, call.name, call.args) == ("c1", "lap_record", {"circuit": "monza"})
    model.reply([(call, {"text": "Pérez"})])

    first, second = responses.requests
    assert first["input"] == "the prompt"
    assert first["instructions"] == second["instructions"] == "the rules"
    assert second["previous_response_id"] == "r1"
    assert second["input"] == [
        {"type": "function_call_output", "call_id": "c1", "output": '{"text": "Pérez"}'}
    ]
