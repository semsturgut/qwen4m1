"""Recompute the short multimodal comparisons and longer generation probe."""
import csv
import json
from pathlib import Path
from statistics import mean, median

from summarize import summarize

ROOT = Path(__file__).resolve().parents[1] / "results"


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def short(suite, profile):
    paths = [ROOT / suite / f"{suite}-{profile}-{i}.csv" for i in range(1, 6)]
    rates = [summarize(p)[1] for p in paths]
    requests = [row for path in paths for row in rows(path)]
    samples = [json.loads(p.with_suffix(".json").read_text()) for p in paths]
    if not all(s["image_ok"] for s in samples):
        raise ValueError(f"Image check failed for {profile}")
    fast = [r["case"] for r in requests if float(r["decode_tps"]) >= 30]
    print(suite, profile, "mean TPS", round(mean(rates), 3),
          "median TTFT ms", round(median(float(r["ttft_ms"]) for r in requests), 1),
          "mean GiB", round(mean(s["bytes"] for s in samples) / 2**30, 3),
          "cases reaching 30 TPS", fast)


def longer(profile):
    requests = []
    for run in ("a", "b"):
        data = rows(ROOT / "long" / f"long-{profile}-{run}.csv")
        if [r["case"] for r in data] != ["0", "1"] or any(
            r["cached"] != "0" or r["output"] != "512" or
            r["version"] != f"{profile}-{run}" for r in data
        ):
            raise ValueError(f"Unmatched long run {profile}-{run}")
        requests.extend(data)
    timed = sum(int(r["output"]) - 1 for r in requests)
    seconds = sum((int(r["output"]) - 1) / float(r["tps"]) for r in requests)
    reads = sum(int(r["expert_bytes"]) for r in requests)
    print(profile, "pooled TPS", round(timed / seconds, 2),
          "wall s", round(sum(float(r["total_s"]) for r in requests), 2),
          "expert MB/token", round(reads / 1e6 / (timed + len(requests)), 2),
          "mean GiB", round(mean(int(r["footprint"]) for r in requests) / 2**30, 2))


if __name__ == "__main__":
    for engine in ("v2", "stock"):
        for model in ("swift", "unsloth"):
            short("cross", f"{engine}-{model}")
    for engine in ("v2", "v3", "v42"):
        short("five", engine)
        longer(engine)
