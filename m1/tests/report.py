"""Summarize qwen4m1 trial directories. Print only numeric metrics."""
import csv
import json
import statistics
import sys
from pathlib import Path


def measure(paths):
    data = []
    builds = set()
    for path in paths:
        rows = [json.loads(line) for line in (path / "bench.jsonl").read_text().splitlines()][1:]
        if len(rows) != 6 or any(r["output"] != 192 or r["cached"] or r["ctx"] != 131072 for r in rows):
            raise ValueError(f"Incomplete trial {path}")
        builds.update(row["build"] for row in rows)
        data.extend(rows)
    if len(builds) != 1:
        raise ValueError("Different engines")
    def total(key):
        return sum(r[key] for r in data)
    return [len(data), len(data) / sum(1 / r["tps"] for r in data),
            statistics.median(r["tps"] for r in data),
            statistics.median(r["ttft_s"] for r in data) * 1000,
            max(r["footprint_gb"] for r in data),
            100 * total("accepted") / total("draft"),
            total("output") / total("cycles"),
            1000 * total("decode_s") / total("cycles"),
            total("host_work_ms") / total("cycles"),
            total("host_resume_ms") / total("cycles"),
            100 * (1 - total("missed") / total("routed"))]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("run,n,tps,median_tps,ttft_ms,peak_sample_gb,accept_pct,output_cycle,cycle_ms,host_work_ms_cycle,host_resume_ms_cycle,expert_hit_pct".split(","))
    dirs = [Path(p) for p in sys.argv[1:]]
    for d in dirs:
        writer.writerow([d.name, *[round(x, 3) for x in measure([d])]])
    if len(dirs) > 1:
        writer.writerow(["pooled", *[round(x, 3) for x in measure(dirs)]])
