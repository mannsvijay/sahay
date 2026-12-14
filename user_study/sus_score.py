"""Compute SUS scores from results.csv (copy results_template.csv first).

    python sus_score.py [results.csv]
"""
import csv
import statistics
import sys


def sus(row: dict) -> float:
    q = [int(row[f"q{i}"]) for i in range(1, 11)]
    if any(not 1 <= v <= 5 for v in q):
        raise ValueError("answers must be 1-5")
    return 2.5 * sum((q[i] - 1) if i % 2 == 0 else (5 - q[i]) for i in range(10))


def main(path: str) -> int:
    scores = []
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            try:
                s = sus(row)
            except (KeyError, ValueError):
                print(f"skipping incomplete row {row.get('participant')}")
                continue
            scores.append(s)
            print(f"{row['participant']}: {s:.1f}")
    if not scores:
        print("No complete rows yet.")
        return 1
    print(f"\nn = {len(scores)}, mean SUS = {statistics.mean(scores):.1f}, median = {statistics.median(scores):.1f}"
          + (f", sd = {statistics.stdev(scores):.1f}" if len(scores) > 1 else ""))
    print("Target (PRD): mean SUS >= 70 —", "MET" if statistics.mean(scores) >= 70 else "NOT MET")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "results.csv"))
