"""Check matched 96-token trials and print their measured differences."""
import csv
from pathlib import Path
from statistics import median
import sys


def summarize(path):
    with Path(path).open(newline="") as src:
        rows = list(csv.DictReader(src))
    if [r["case"] for r in rows] != [str(i) for i in range(6)]:
        raise ValueError(f"Expected six ordered cases in {path}")
    engines = {r["engine"] for r in rows}
    if len(engines) != 1 or any(r["output"] != "96" or r["cached"] not in ("0", "") for r in rows):
        raise ValueError(f"Mixed engines, invalid output length or cache reuse in {path}")
    times = [float(r["ttft_ms"]) for r in rows]
    rates = [float(r["decode_tps"]) for r in rows]
    if any(t <= 0 for t in times + rates):
        raise ValueError("Invalid timing")
    return engines.pop(), 6 / sum(1 / t for t in rates), median(rates), median(times), sum(
        not r["cached"] for r in rows)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("Usage: summarize.py candidate.csv baseline.csv [baseline.csv ...]")
    results = [summarize(p) for p in sys.argv[1:]]
    candidate = results[0]
    print("Engine | Pooled TPS | Median TPS | Median TTFT (ms) | Candidate TPS gain | TTFT reduction | Missing cache reports")
    for name, speed, med, ttft, missing in results:
        print(f"{name} | {speed:.2f} | {med:.2f} | {ttft:.1f} | "
              f"{candidate[1]/speed-1:+.1%} | {1-candidate[3]/ttft:+.1%} | {missing}")
