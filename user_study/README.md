# Sahay user-study kit

Goal (PRD 16): 15–20 real users, System Usability Scale (SUS) ≥ 70, and a baseline comparison against manual web search on the same 5 tasks.

## Files
| File | Use |
|---|---|
| `consent_form.md` | Read out / sign before each session (English + Hindi) |
| `tasks.md` | The 5 tasks and the observer's script |
| `sus_en.md`, `sus_hi.md` | The 10-item SUS questionnaire (print one per participant) |
| `results_template.csv` | Copy to `results.csv`; one row per participant (SUS answers 1–5, task times) |
| `baseline_template.csv` | Copy to `baseline.csv`; one row per task per participant |
| `sus_score.py` | Prints SUS scores and summary statistics from `results.csv` |

## Procedure (about 25 minutes per person)
1. Consent (2 min). Note age band, language preference and phone familiarity — no names or ID numbers in the sheet.
2. Baseline (8 min): give the participant tasks 1–2 using Google / government websites only. Record time and whether they found the right schemes.
3. Sahay (8 min): the same tasks plus tasks 3–5 in Sahay on a phone. Record time and success.
   Counterbalance: half the participants do Sahay first, half do manual search first.
4. SUS questionnaire (3 min) in the participant's preferred language.
5. Two open questions: "What was most confusing?" and "Would you recommend Sahay to a neighbour? Why?"

## Recruiting 15–20 users
Aim for a mix that matches the PRD personas: farmers or their family members (Ramesh), women managing a household (Sunita), students (Priya), elderly people (Abdul) and helpers who use phones for others (Arjun). Family members, college staff, canteen workers, local CSC operators and their visitors are practical sources. At least 5 participants should prefer Hindi.

## After the study
```
cp results_template.csv results.csv     # then fill it in
cp baseline_template.csv baseline.csv
python sus_score.py
cd ../backend && python eval/run_eval.py   # the Usability and Baseline rows are filled from these files
```
