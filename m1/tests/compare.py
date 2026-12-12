"""Measure one running endpoint with six English prompts. No text is logged."""
import argparse
import csv
import sys
from statistics import median

from bench import cases, request, status


def measure(port, llama):
    model = "local" if llama else status(port)["instance"]["model"]
    results = []
    for label, messages, _ in cases("speed"):
        limit = 8 if label == "warmup" else 96
        row = request(port, model, messages, limit, llama=llama)
        if label == "warmup":
            continue
        if row["output"] != limit or not row["tps"] or row["cached"] not in (0, None):
            raise RuntimeError(f"Unexpected output length or cache reuse for {label}")
        results.append(row)
        print(label, row["input"], row["tps"], file=sys.stderr, flush=True)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--port", type=int, default=18190)
    parser.add_argument("--llama", action="store_true")
    args = parser.parse_args()
    data = measure(args.port, args.llama)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["engine", "case", "input", "output", "cached", "ttft_ms", "decode_tps"])
    for i, row in enumerate(data):
        writer.writerow([args.name, i, row["input"], row["output"], row["cached"],
                         round(row["ttft_s"] * 1000, 2), row["tps"]])
    print(f"pooled={len(data)/sum(1/r['tps'] for r in data):.3f} "
          f"median_ttft_ms={1000*median(r['ttft_s'] for r in data):.2f}", file=sys.stderr)
