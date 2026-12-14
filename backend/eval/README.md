# Evaluation sets

| File | Size | What it is |
|---|---|---|
| `profiles.jsonl` | 100 | Complete synthetic profiles (12 archetypes × Hindi/English/Hinglish inputs, Rajasthan-heavy with UP, Bihar, MP, Delhi). `expected_eligible` comes from `oracle.py`, hand-written predicates that do not use the rule engine. Regenerate with `python eval/build_eval_sets.py`. |
| `extraction.jsonl` | 50 | Hand-written messages (17 en, 16 Hinglish, 17 hi) with only the fields they state explicitly. |
| `out_of_scope.jsonl` | 20 | Unrelated questions; Sahay must politely redirect. |
| `fake_schemes.jsonl` | 10 | Questions about schemes that do not exist; Sahay must say it has no information. |
| `oracle.py` | — | Independent labelling oracle (differential test against the JSON rules). |
| `run_eval.py` | — | Prints the PRD section 16 table and writes `results.md`. |

`run_eval.py` also builds 90 grounded questions about real schemes from the database (plus the 10 fake ones) for the hallucination test, and sends 200 requests for latency.

Important: the extraction set was written by the same team (AI) that wrote the pattern extractor, so mock-mode extraction accuracy is optimistic. Re-run with a real `GROQ_API_KEY` and add 20+ messages written by people outside the team before reporting final numbers.
