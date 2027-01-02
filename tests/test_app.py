import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

import app as index
from tokenproof_core import agent, checks, llm, stats


def test_wilson_and_verdict():
    assert stats.wilson_lower(48, 50) == pytest.approx(0.865, abs=0.001)
    assert stats.verdict(48, 50, 0.95) == "need_more_data"
    assert stats.verdict(73, 73, 0.95) == "approve"
    assert stats.verdict(72, 72, 0.95) == "need_more_data"
    assert stats.verdict(5, 20, 0.9) == "reject"


def test_conformal_needs_enough_samples():
    assert stats.conformal_upper(list(range(8))) is None
    assert stats.conformal_upper(list(range(1, 10))) == 9
    assert stats.conformal_upper(list(range(1, 100))) == 90


def test_money_and_energy():
    assert stats.cost_usd(1000, 300, 1, 4) == pytest.approx(0.0022)
    assert stats.energy_joules(700, 300, 0.1, 0.5) == pytest.approx(220)
    assert stats.break_even_calls(0.27, 0.0003) == 900
    assert stats.break_even_calls(1, 0) is None


def test_rules():
    assert checks.check_rules('```json\n{"a": 1}\n```', "1", {"valid_json": True}) == []
    assert checks.check_rules("total 1,000", "total 1000", {"same_numbers": True}) == []
    assert checks.check_rules("total 90", "total 100", {"same_numbers": True})


def fake_chat(new_reply, judge_reply="SAME"):
    calls = []

    async def chat(provider, key, model, system, user):
        calls.append(system)
        text = judge_reply if system == index.JUDGE else ("billing" if system == "long" else new_reply)
        return {"text": text, "input_tokens": 10, "output_tokens": 2}

    return chat, calls


BODY = {"provider": "groq", "api_key": "k", "model": "m", "original_prompt": "long",
        "new_prompt": "short", "case_input": "charged twice"}


@pytest.mark.parametrize("reply,judge,passed,ncalls", [
    ("billing", "SAME", True, 2),
    ("Billing.", "SAME", True, 3),
    ("bug", "DIFFERENT", False, 3),
])
def test_case(monkeypatch, reply, judge, passed, ncalls):
    chat, calls = fake_chat(reply, judge)
    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/case", json=BODY)
    assert res.status_code == 200
    assert res.json()["passed"] is passed
    assert len(calls) == ncalls


def test_report_and_home():
    client = TestClient(index.app)
    case = {"passed": True, "original_input_tokens": 1000, "original_output_tokens": 300,
            "new_input_tokens": 700, "new_output_tokens": 300}
    res = client.post("/api/report", json={"cases": [case] * 10, "input_price": 1, "output_price": 4})
    assert res.status_code == 200
    assert res.json()["break_even_calls"] > 0
    assert "TokenProof" in client.get("/").text


def test_provider_errors():
    def run(response):
        transport = httpx.MockTransport(lambda request: response)
        return asyncio.run(llm.chat("groq", "k", "m", "s", "u", transport=transport))

    with pytest.raises(llm.LLMError):
        run(httpx.Response(429, text="slow down"))
    with pytest.raises(llm.LLMError):
        run(httpx.Response(200, json={"choices": []}))


BACKUP = {"provider": "gemini", "api_key": "g", "model": "gm"}


def failing_chat(retryable):
    seen = []

    async def chat(provider, key, model, system, user):
        seen.append(provider)
        # The primary answers once, then fails on the second prompt.
        if provider == "groq" and len(seen) > 1:
            raise llm.LLMError("limit", retryable=retryable)
        return {"text": "billing", "input_tokens": 10, "output_tokens": 2}

    return chat, seen


def test_backup_reruns_both_prompts(monkeypatch):
    chat, seen = failing_chat(True)
    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/case", json={**BODY, "backup": BACKUP}).json()
    assert seen == ["groq", "groq", "gemini", "gemini"]
    assert res["used_backup"] is True and res["model"] == "gm"


@pytest.mark.parametrize("retryable,backup", [(False, BACKUP), (True, None)])
def test_no_switch(monkeypatch, retryable, backup):
    chat, seen = failing_chat(retryable)
    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/case", json={**BODY, "backup": backup})
    assert res.status_code == 502
    assert "gemini" not in seen


@pytest.mark.parametrize("server_pw,sent,status", [
    ("secret-pw", "secret-pw", 200),
    ("secret-pw", "wrong", 401),
    ("secret-pw", "", 401),
    ("", "", 401),
])
def test_server_key_needs_password(monkeypatch, server_pw, sent, status):
    used = []

    async def chat(provider, key, model, system, user):
        used.append(key)
        return {"text": "billing", "input_tokens": 1, "output_tokens": 1}

    monkeypatch.setattr(llm, "chat", chat)
    monkeypatch.setenv("APP_PASSWORD", server_pw)
    monkeypatch.setenv("GROQ_API_KEY", "server-key")
    res = TestClient(index.app).post("/api/case", json={**BODY, "api_key": "", "password": sent})
    assert res.status_code == status
    assert set(used) == ({"server-key"} if status == 200 else set())
    assert "server-key" not in res.text


def test_paired_non_inferiority():
    assert stats.non_inferiority(0, 0, 35, 0.10) == "approve"
    assert stats.non_inferiority(0, 0, 34, 0.10) == "need_more_data"
    assert stats.non_inferiority(0, 1, 36, 0.10) == "need_more_data"
    assert stats.non_inferiority(0, 20, 36, 0.10) == "reject"


def test_expected_answer_skips_judge(monkeypatch):
    chat, calls = fake_chat("Bug.")
    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/case", json={**BODY, "expected": "billing"}).json()
    assert (res["old_correct"], res["new_correct"], res["passed"]) == (True, False, False)
    assert len(calls) == 2


@pytest.mark.parametrize("right,verdict", [(True, "approve"), (False, "reject")])
def test_report_accuracy(right, verdict):
    case = {"passed": right, "old_correct": right, "new_correct": right, "original_input_tokens": 72,
            "original_output_tokens": 1, "new_input_tokens": 45, "new_output_tokens": 1}
    res = TestClient(index.app).post("/api/report", json={"cases": [case] * 36}).json()
    assert res["verdict"] == verdict
    assert res["accuracy"]["new"] == (1 if right else 0)


@pytest.mark.parametrize("wrong,verdict", [(8, "reject"), (4, "need_more_data")])
def test_reject_when_clearly_below_required(wrong, verdict):
    case = {"passed": True, "old_correct": True, "new_correct": True, "original_input_tokens": 75,
            "original_output_tokens": 17, "new_input_tokens": 57, "new_output_tokens": 20}
    cases = [case] * (36 - wrong) + [{**case, "passed": False, "new_correct": False}] * wrong
    res = TestClient(index.app).post("/api/report", json={"cases": cases}).json()
    assert res["verdict"] == verdict


def test_switch_reason_hides_error_body(monkeypatch):
    async def chat(provider, key, model, system, user):
        if provider == "groq":
            raise llm.LLMError("groq returned 429: org_secret", retryable=True)
        return {"text": "billing", "input_tokens": 1, "output_tokens": 1}

    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/case", json={**BODY, "backup": BACKUP}).json()
    assert res["switch_reason"] == "groq returned 429"


def test_switch_reason(monkeypatch):
    chat, _ = failing_chat(True)
    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/case", json={**BODY, "backup": BACKUP}).json()
    assert res["switch_reason"] == "limit"


def attempt(correct, total=10, prompt="p", **extra):
    return {"prompt": prompt, "correct": correct, "total": total, "failures": [], **extra}


@pytest.mark.parametrize("history,action", [
    ([], "propose"),
    ([attempt(8)], "propose"),
    ([attempt(10)], "finish"),
    ([attempt(10), attempt(9), attempt(8)], "finish"),
    ([attempt(8), attempt(9), attempt(7)], "finish"),
    ([attempt(9), attempt(9), attempt(7)], "propose"),
    ([attempt(9), attempt(9), attempt(7), attempt(9, combined=True)], "finish"),
    ([attempt(8), attempt(7), attempt(6)], "give_up"),
    ([attempt(0, 0, rejected="it was empty")] * 3, "give_up"),
])
def test_agent_decides(history, action):
    assert agent.decide(history, 0.9, 3)[0] == action


def test_agent_refuses_bad_candidates():
    original = "a very long original system prompt for sorting messages into labels"
    message = "I was charged twice this month"
    assert agent.problem("short rule", original, [], [message]) is None
    assert agent.problem(original + " more", original, [], []) == "it was not shorter than the original"
    assert agent.problem("p", original, [attempt(1)], []) == "it repeated an earlier attempt"
    assert agent.problem(f"If '{message}' say billing", original, [], [message]) == "it copied a test message into the prompt"


def test_agent_combines_tied_attempts():
    tied = [attempt(9, prompt="aa"), attempt(9, prompt="b")]
    assert agent.should_combine(tied, 2)
    combined = attempt(9, prompt="a much longer combined prompt", combined=True)
    assert agent.decide([*tied, combined], 0.9, 2)[1] == combined
    assert "keeps every fix" in agent.request_text("o", tied, True)


def test_agent_allowed_mistakes():
    assert [agent.allowed_mistakes(0.9, n) for n in (10, 36, 5)] == [1, 3, 0]


def test_agent_keeps_the_shortest_of_the_best():
    history = [attempt(10, prompt="a longer prompt"), attempt(10, prompt="short"), attempt(9, prompt="s")]
    assert agent.decide(history, 0.9, 3)[1]["prompt"] == "short"
    original = "a very long original system prompt"
    assert agent.problem("still longer than short", original, history, []) == "it was not shorter than the best attempt"
    assert "Now write a shorter prompt" in agent.request_text(original, history)


STEP = {"provider": "groq", "api_key": "k", "model": "m", "original_prompt": "a long original prompt", "dev_inputs": ["x"]}


def test_agent_step_learns_from_mistakes(monkeypatch):
    seen = []

    async def chat(provider, key, model, system, user):
        seen.append(user)
        return {"text": "```\nbetter\n```", "input_tokens": 5, "output_tokens": 1}

    monkeypatch.setattr(llm, "chat", chat)
    history = [{**attempt(9, prompt="first try"), "failures": [{"input": "refund me", "expected": "billing", "got": "other"}]}]
    res = TestClient(index.app).post("/api/agent/step", json={**STEP, "history": history}).json()
    assert (res["action"], res["prompt"], res["max_mistakes"]) == ("test", "better", 0)
    assert "refund me" in seen[0] and "first try" in seen[0]


def test_agent_step_finishes_without_a_model_call(monkeypatch):
    async def chat(*args):
        raise AssertionError("no call expected")

    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/agent/step", json={**STEP, "history": [attempt(10)], "max_rounds": 1}).json()
    assert (res["action"], res["best"]["prompt"]) == ("finish", "p")


def test_agent_stops_sooner_after_a_perfect_attempt(monkeypatch):
    chat, _ = fake_chat("p")
    monkeypatch.setattr(llm, "chat", chat)
    body = {**STEP, "dev_inputs": ["x"] * 36, "history": [attempt(36, 36, prompt="a passing prompt")], "shorten": True}
    res = TestClient(index.app).post("/api/agent/step", json=body).json()
    assert (res["action"], res["max_mistakes"]) == ("test", 0)


def test_agent_try_scores_one_case(monkeypatch):
    chat, calls = fake_chat("Bug.")
    monkeypatch.setattr(llm, "chat", chat)
    body = {"provider": "groq", "api_key": "k", "model": "m", "new_prompt": "short", "case_input": "crash", "expected": "bug"}
    res = TestClient(index.app).post("/api/agent/try", json=body).json()
    assert res["correct"] is True and len(calls) == 1


WANT = '{"category": "billing", "amount": 499, "order_id": null, "urgent": false}'


@pytest.mark.parametrize("output,wrong", [
    ('```json\n{"urgent": false, "order_id": null, "amount": 499.0, "category": "billing"}\n```', []),
    ('{"category": "billing", "amount": "499", "order_id": null, "urgent": 0}', ["amount", "urgent"]),
    ('{"category": "billing", "amount": 499, "urgent": false, "note": 1}', ["note", "order_id"]),
    ("billing", ["not valid JSON"]),
    ("[1]", ["not a JSON object"]),
])
def test_json_answers_are_compared_by_field(output, wrong):
    assert checks.wrong_fields(output, WANT) == wrong
    assert checks.is_correct(output, WANT) is (not wrong)


@pytest.mark.parametrize("task,dev,holdout", [("classification", 36, 40), ("extraction", 40, 60)])
def test_examples(task, dev, holdout):
    data = TestClient(index.app).get(f"/api/example/{task}").json()
    assert (len(data["cases"]), len(data["holdout"])) == (dev, holdout)
    inputs = [line.rsplit("|", 1)[0] for line in data["cases"] + data["holdout"]]
    assert len(set(inputs)) == len(inputs)


def test_rate_limit_errors_are_short_and_hide_the_account(monkeypatch):
    async def chat(provider, key, model, system, user):
        raise llm.LLMError(f"{provider} returned 429: org_secret, requests per day", retryable=True)

    monkeypatch.setattr(llm, "chat", chat)
    res = TestClient(index.app).post("/api/case", json={**BODY, "backup": BACKUP})
    assert res.status_code == 502
    assert res.json()["detail"] == "Primary: groq returned 429 (quota used up) | Backup: gemini returned 429 (quota used up)"


@pytest.mark.parametrize("model,ncalls", [("m", 1), ("another-model", 2)])
def test_saved_original_reply_is_reused_only_for_the_same_model(monkeypatch, model, ncalls):
    chat, calls = fake_chat("billing")
    monkeypatch.setattr(llm, "chat", chat)
    known = {"provider": "groq", "model": model, "text": "billing", "input_tokens": 9, "output_tokens": 1}
    res = TestClient(index.app).post("/api/case", json={**BODY, "expected": "billing", "known": [known]}).json()
    assert len(calls) == ncalls and res["passed"]


def test_agent_continues_after_a_perfect_score_only_when_asked():
    assert agent.decide([attempt(10)], 0.9, 3)[0] == "finish"
    assert agent.decide([attempt(10)], 0.9, 3, shorten=True)[0] == "propose"
