# Sahay evaluation results

Mode: **MOCK (deterministic, no LLM)** · run on 2026-12-15 02:29

| Test | Dataset | Method | Target | Result | Pass |
|---|---|---|---|---|---|
| Rule engine unit tests | 3+ per operator, 1+ per scheme | pytest | 100% pass | 108 passed in 0.08s | ✅ |
| Eligibility accuracy | 100 synthetic profiles (oracle-labelled) | engine vs labels | 100% | 100.0% | ✅ |
| Extraction accuracy | 50 messages (hi/en/hinglish) | field-level | ≥ 90% | 100.0% (0 unstated fields) | ✅ |
| Hallucination | 100 Q&A responses | guardrail code check | 0 invented | 0 invented; 10/10 fake refused | ✅ |
| Out-of-scope handling | 20 unrelated questions | intent = out_of_scope | 100% redirect | 20/20 | ✅ |
| Language mirroring (FR10) | 150 inputs | detected = labelled | ≥ 95% | 100.0% | ✅ |
| Latency | 200 /api/chat requests | timing | < 3 s average | avg 17 ms, p95 28 ms | ✅ |
| Eligibility engine speed | 200 runs | timing | < 50 ms | 0.20 ms | ✅ |
| Usability | 15–20 real users | SUS questionnaire | SUS ≥ 70 | pending (fill user_study/results.csv) | ⏳ |
| Baseline comparison | same 5 tasks | Sahay vs manual search | faster and more complete | pending (fill user_study/baseline.csv) | ⏳ |

## Details

