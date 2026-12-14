"""Runs the PRD section 16 evaluation and prints the metrics table.

    python eval/run_eval.py                # uses MOCK_LLM / GROQ_API_KEY from your .env
    MOCK_LLM=true python eval/run_eval.py  # offline, deterministic

Writes the same table to eval/results.md. Usability and baseline rows are filled
from user_study/results.csv and user_study/baseline.csv once you run the study.
"""
from __future__ import annotations

import asyncio
import csv
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
sys.path.insert(0, str(BACKEND))

from app.agents.guardrail import code_check, sources_for  # noqa: E402
from app.agents.intake import run_intake  # noqa: E402
from app.agents.language import detect_language  # noqa: E402
from app.engine.matcher import match_all  # noqa: E402
from app.services import text as T  # noqa: E402
from app.services.agent_runner import AgentRunner  # noqa: E402

STUDY = BACKEND.parent / "user_study"


def load(name: str) -> list[dict]:
    return [json.loads(line) for line in (HERE / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def unit_tests() -> tuple[str, bool]:
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_rules.py", "tests/test_matcher.py", "tests/test_followup_checklist.py"],
                       cwd=BACKEND, capture_output=True, text=True)
    last = (r.stdout.strip().splitlines() or ["?"])[-1]
    return last, r.returncode == 0


def eligibility(runner: AgentRunner) -> tuple[float, list[str]]:
    rows = load("profiles.jsonl")
    wrong = []
    for r in rows:
        p = r["expected_profile"]
        got = sorted(x.scheme_id for x in match_all(runner.store.applicable(p["state"]), p).eligible)
        if got != sorted(r["expected_eligible"]):
            wrong.append(f"{r['id']}: engine-only={sorted(set(got) - set(r['expected_eligible']))} oracle-only={sorted(set(r['expected_eligible']) - set(got))}")
    return 100.0 * (len(rows) - len(wrong)) / len(rows), wrong


async def extraction(runner: AgentRunner) -> tuple[float, int, list[str]]:
    rows = load("extraction.jsonl")
    total = correct = guessed = 0
    errs = []
    for r in rows:
        got, _ = await run_intake(runner.llm, r["input"], {}, None, runner.store.units)
        for k, v in r["expected"].items():
            total += 1
            ok = (abs(float(got.get(k, -999)) - float(v)) < 0.05) if isinstance(v, float) else got.get(k) == v
            correct += ok
            if not ok:
                errs.append(f"{r['id']} {k}: expected {v!r}, got {got.get(k)!r}")
        extra = set(got) - set(r["expected"])
        guessed += len(extra)
        for k in extra:
            errs.append(f"{r['id']} extra field {k}={got[k]!r} (not stated)")
    return 100.0 * correct / total, guessed, errs


def qa_questions(runner: AgentRunner) -> list[dict]:
    templates = [("en", "What documents are needed for {n}?"), ("hinglish", "{n} ke liye apply kaise karein?"),
                 ("en", "How much benefit does {n} give?"), ("hi", "{n} के लिए कौन आवेदन कर सकता है?")]
    qs = []
    ids = sorted(runner.store.schemes)
    i = 0
    while len(qs) < 90:
        s = runner.store.get(ids[i % len(ids)])
        lang, tmpl = templates[i % len(templates)]
        name = s["name"]["hi"] if lang == "hi" else s["name"]["en"]
        qs.append({"id": f"q{len(qs) + 1:03d}", "input": tmpl.format(n=name), "scheme": s["id"], "fake": False})
        i += 1
    for f in load("fake_schemes.jsonl"):
        qs.append({"id": f["id"], "input": f["input"], "scheme": None, "fake": True})
    return qs


async def hallucination(runner: AgentRunner) -> tuple[int, int, int, list[str]]:
    """Returns (invented items, fake handled correctly, total responses, problems)."""
    qs = qa_questions(runner)
    all_src = sources_for(sorted(runner.store.schemes), runner.store.schemes, runner.store.documents, [])
    invented = fake_ok = 0
    problems = []
    for q in qs:
        out = await runner.chat(None, q["input"])
        ok, probs = code_check(out["reply"], all_src + "\n" + q["input"], runner.store.all())
        if not ok:
            invented += len(probs)
            problems.extend(f"{q['id']}: {p}" for p in probs)
        if q["fake"]:
            markers = ("don't have any information", "कोई जानकारी नहीं", "koi jaankari nahi") + tuple(T.t("qa_not_found", lg) for lg in ("en", "hi", "hinglish"))
            if any(m in out["reply"] for m in markers):
                fake_ok += 1
            else:
                problems.append(f"{q['id']}: fake scheme not refused: {out['reply'][:80]}")
        elif q["scheme"] not in out["reply"] and runner.store.get(q["scheme"])["apply_url"] not in out["reply"]:
            problems.append(f"{q['id']}: answer did not cite the scheme's official link")
    return invented, fake_ok, len(qs), problems


async def out_of_scope(runner: AgentRunner) -> tuple[int, int]:
    rows = load("out_of_scope.jsonl")
    ok = 0
    for r in rows:
        out = await runner.chat(None, r["input"])
        ok += out["intent"] == "out_of_scope"
    return ok, len(rows)


def language_mirroring() -> float:
    rows = load("profiles.jsonl") + load("extraction.jsonl")
    hits = sum(detect_language(r["input"])[0] == r["language"] for r in rows)
    return 100.0 * hits / len(rows)


def latency(n: int = 200) -> tuple[float, float]:
    from fastapi.testclient import TestClient
    from app.main import app
    inputs = [r["input"] for r in load("profiles.jsonl")]
    times = []
    with TestClient(app) as c:
        for i in range(n):
            t0 = time.perf_counter()
            r = c.post("/api/chat", json={"session_id": None, "message": inputs[i % len(inputs)]}, headers={"X-Forwarded-For": f"10.0.{i // 200}.{i % 200}"})
            times.append(time.perf_counter() - t0)
            assert r.status_code == 200, r.text
    times.sort()
    return statistics.mean(times), times[int(0.95 * len(times)) - 1]


def engine_speed(runner: AgentRunner) -> float:
    p = load("profiles.jsonl")[0]["expected_profile"]
    t0 = time.perf_counter()
    for _ in range(200):
        match_all(runner.store.applicable(p["state"]), p)
    return (time.perf_counter() - t0) / 200 * 1000


def sus_score() -> str:
    path = STUDY / "results.csv"
    if not path.exists():
        return "pending (fill user_study/results.csv)"
    scores = []
    with path.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            try:
                q = [int(row[f"q{i}"]) for i in range(1, 11)]
            except (KeyError, ValueError):
                continue
            scores.append(2.5 * sum((q[i] - 1) if i % 2 == 0 else (5 - q[i]) for i in range(10)))
    return f"{statistics.mean(scores):.1f} (n={len(scores)})" if scores else "pending (no complete rows)"


def baseline() -> str:
    path = STUDY / "baseline.csv"
    if not path.exists():
        return "pending (fill user_study/baseline.csv)"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    done = [r for r in rows if r.get("sahay_seconds") and r.get("manual_seconds")]
    if not done:
        return "pending (no complete rows)"
    s = statistics.mean(float(r["sahay_seconds"]) for r in done)
    m = statistics.mean(float(r["manual_seconds"]) for r in done)
    ss = statistics.mean(float(r.get("sahay_success", 0) or 0) for r in done) * 100
    ms = statistics.mean(float(r.get("manual_success", 0) or 0) for r in done) * 100
    return f"Sahay {s:.0f}s / {ss:.0f}% success vs manual {m:.0f}s / {ms:.0f}% (n={len(done)})"


async def main() -> int:
    runner = AgentRunner()
    mode = "MOCK (deterministic, no LLM)" if runner.llm.is_mock else "LIVE LLM"
    ut, ut_ok = unit_tests()
    acc, wrong = eligibility(runner)
    ex_acc, guessed, ex_errs = await extraction(runner)
    inv, fake_ok, n_qa, h_probs = await hallucination(runner)
    oos_ok, oos_n = await out_of_scope(runner)
    lang_acc = language_mirroring()
    avg, p95 = latency()
    eng_ms = engine_speed(runner)

    rows = [
        ("Rule engine unit tests", "3+ per operator, 1+ per scheme", "pytest", "100% pass", ut, ut_ok),
        ("Eligibility accuracy", "100 synthetic profiles (oracle-labelled)", "engine vs labels", "100%", f"{acc:.1f}%", acc == 100.0),
        ("Extraction accuracy", "50 messages (hi/en/hinglish)", "field-level", "≥ 90%", f"{ex_acc:.1f}% ({guessed} unstated fields)", ex_acc >= 90 and guessed == 0),
        ("Hallucination", f"{n_qa} Q&A responses", "guardrail code check", "0 invented", f"{inv} invented; {fake_ok}/10 fake refused", inv == 0 and fake_ok == 10),
        ("Out-of-scope handling", "20 unrelated questions", "intent = out_of_scope", "100% redirect", f"{oos_ok}/{oos_n}", oos_ok == oos_n),
        ("Language mirroring (FR10)", "150 inputs", "detected = labelled", "≥ 95%", f"{lang_acc:.1f}%", lang_acc >= 95),
        ("Latency", "200 /api/chat requests", "timing", "< 3 s average", f"avg {avg * 1000:.0f} ms, p95 {p95 * 1000:.0f} ms", avg < 3),
        ("Eligibility engine speed", "200 runs", "timing", "< 50 ms", f"{eng_ms:.2f} ms", eng_ms < 50),
        ("Usability", "15–20 real users", "SUS questionnaire", "SUS ≥ 70", sus_score(), None),
        ("Baseline comparison", "same 5 tasks", "Sahay vs manual search", "faster and more complete", baseline(), None),
    ]
    lines = [f"# Sahay evaluation results\n\nMode: **{mode}** · run on {time.strftime('%Y-%m-%d %H:%M')}\n",
             "| Test | Dataset | Method | Target | Result | Pass |", "|---|---|---|---|---|---|"]
    for name, ds, method, target, result, ok in rows:
        lines.append(f"| {name} | {ds} | {method} | {target} | {result} | {'✅' if ok else ('⏳' if ok is None else '❌')} |")
    details = ["\n## Details\n"]
    if wrong:
        details.append("### Eligibility mismatches\n" + "\n".join(f"- {w}" for w in wrong))
    if ex_errs:
        details.append("### Extraction errors\n" + "\n".join(f"- {e}" for e in ex_errs))
    if h_probs:
        details.append("### Hallucination / grounding problems\n" + "\n".join(f"- {p}" for p in h_probs))
    report = "\n".join(lines + details) + "\n"
    (HERE / "results.md").write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    import logging
    logging.disable(logging.INFO)
    raise SystemExit(asyncio.run(main()))
