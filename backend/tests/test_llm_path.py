"""Exercise the real (non-mock) LLM code path with a fake in-process provider: no network."""
import asyncio
import json
from types import SimpleNamespace

from app.config import Settings
from app.llm.client import LLMClient
from app.services.agent_runner import AgentRunner
from app.services.sessions import SessionStore


class FakeCompletions:
    def __init__(self):
        self.calls = []

    async def create(self, **kw):
        self.calls.append(kw)
        system = kw["messages"][0]["content"]
        user = kw["messages"][-1]["content"]
        if "extract a structured profile" in system:
            content = json.dumps({"age": 45, "occupation": "farmer", "state": "UP", "land_amount": 3, "land_unit": "bigha",
                                  "income_amount": 7000, "income_period": "month", "is_income_tax_payer": False, "is_govt_employee": False})
        elif "rewrite the given reason" in user:
            items = json.loads(user.split("Input JSON: ")[1].split("\nReturn JSON")[0])
            content = json.dumps({"why": {i["scheme_id"]: i["reason"] + (" You also get ₹99,999!" if i["scheme_id"] == "pm_kisan" else "") for i in items}})
        elif "Answer the user's question" in system:
            content = "PM-KISAN gives ₹6,000 per year. Also apply for the Super Kisan Bonus Yojana for ₹50,000. https://pmkisan.gov.in"
        elif "hallucinations" in user:
            content = "NO"
        else:
            content = user[:80]
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def make_runner(tmp_path):
    settings = Settings(mock_llm=False, groq_api_key="test-key", cache_path=str(tmp_path / "c.sqlite"), llm_cache=True)
    llm = LLMClient(settings)
    fake = FakeCompletions()
    llm._primary = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    return AgentRunner(llm=llm, sessions=SessionStore()), fake


def test_real_path_converts_units_and_rejects_invented_numbers(tmp_path):
    runner, fake = make_runner(tmp_path)
    assert not runner.llm.is_mock
    out = asyncio.run(runner.chat(None, "Main 45 saal ka kisan hoon, 3 bigha zameen, UP, 7000 mahina kamata hoon"))
    prof = out["profile"]
    assert prof["annual_income"] == 84000            # monthly x 12 done in code
    assert abs(prof["land_owned_acres"] - 1.86) < 0.01  # bigha -> acres from units.json
    assert out["notes"]                               # conversion shown for confirmation
    cards = {c["id"]: c for c in out["results"]["eligible"]}
    assert "99,999" not in cards["pm_kisan"]["why"]    # explainer line with a new number rejected
    assert any(c.get("response_format") for c in fake.calls)  # intake used JSON mode


def test_real_path_guardrail_blocks_invented_scheme(tmp_path):
    runner, fake = make_runner(tmp_path)
    out = asyncio.run(runner.chat(None, "PM Kisan mein kitna paisa milta hai?"))
    assert "Super Kisan Bonus" not in out["reply"] and "50,000" not in out["reply"]
    assert "pmkisan.gov.in" in out["reply"]
    answer_calls = [c for c in fake.calls if "Answer the user's question" in c["messages"][0]["content"]]
    assert len(answer_calls) == 2  # generated, failed the guardrail, regenerated (cache bypassed), then template fallback




def test_reasoning_model_kwargs_and_think_stripping():
    from app.config import Settings
    from app.llm.client import LLMClient, _strip_reasoning

    c = LLMClient(Settings(mock_llm=True, llm_reasoning_token_buffer=1024))
    kw = c._request_kwargs("openai/gpt-oss-20b", [{"role": "user", "content": "hi"}], True, 0.0, 3)
    assert kw["max_tokens"] == 1027
    assert kw["extra_body"] == {"include_reasoning": False, "reasoning_effort": "low"}
    assert kw["response_format"] == {"type": "json_object"}
    kw2 = c._request_kwargs("qwen/qwen3.8-27b", [], False, 0.0, 10)
    assert kw2["extra_body"] == {"include_reasoning": False}
    kw3 = c._request_kwargs("some-plain-model", [], False, 0.0, 10)
    assert kw3["max_tokens"] == 10 and "extra_body" not in kw3
    assert _strip_reasoning("<think>hmm</think> YES") == "YES"