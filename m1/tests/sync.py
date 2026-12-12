"""Summarize overlapping host and Metal work from Q4_SYNC_PROFILE logs."""
import argparse
from pathlib import Path


def summarize(lines):
    count = 0
    raw = gap = host = 0.0
    for line in lines:
        if "qwen4m1 sync " not in line:
            continue
        steps, elapsed, after, exposed = line.split("qwen4m1 sync ", 1)[1].split()
        count += int(steps)
        raw += float(elapsed)
        gap += float(after)
        host += float(exposed)
    if not count:
        raise ValueError("No synchronization samples")
    if gap > raw + 0.001 or min(raw, gap, host) < 0:
        raise ValueError("Inconsistent timings")
    return dict(samples=count, resume_us=1000*raw/count, after_both_us=1000*gap/count,
                host_after_gpu_us=1000*host/count)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    with args.log.open() as f:
        for name, number in summarize(f).items():
            print(f"{name} {number:.3f}")
