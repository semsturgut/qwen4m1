"""One isolated offline qwen4m1 run, with no changes to Model Switcher."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time

import bench

ROOT = Path(__file__).resolve().parents[2]
PORT = 18190


def trial(args):
    for port in (8099, PORT):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise SystemExit(f"Another engine is listening on {port}")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, Q4_DIRECT=str(args.direct), Q4_VERIFY_PCT="85",
               Q4_ELASTIC="1", HF_HUB_OFFLINE="1")
    env.pop("Q4_BASE", None)
    env.pop("Q4_PROFILE", None)
    if args.profile:
        env["Q4_PROFILE"] = "1"
    with tempfile.TemporaryDirectory() as cache, (out / "engine.log").open("w") as log:
        env["Q4_CACHE_DIR"] = cache
        engine = subprocess.Popen([ROOT / "qwen4m1", "ud"], env=env, stdout=log, stderr=log)
        try:
            for _ in range(240):
                if engine.poll() is not None:
                    raise RuntimeError((out / "engine.log").read_text()[-1100:])
                try:
                    info = bench.status(PORT)
                except OSError:
                    info = {}
                if info.get("ready"):
                    break
                time.sleep(0.5)
            else:
                raise TimeoutError("Engine did not become ready")
            identity = info["identity"]["cache"]["build_id"]
            if identity not in (ROOT / "build/engine/BuildIdentity.hpp").read_text():
                raise RuntimeError("Unexpected engine")
            print(identity, info["streamed_experts"]["slots"], flush=True)
            bench.run(PORT, None, out / "bench.jsonl", "speed")
            if args.qa:
                import quality
                import agent_checks
                quality.run(PORT, out / "quality.jsonl")
                agent_checks.run(PORT, out / "agent.jsonl")
        finally:
            if engine.poll() is None:
                engine.terminate()
            engine.wait(timeout=40)
    rows = [json.loads(s) for s in (out / "bench.jsonl").read_text().splitlines()][1:]
    if len(rows) != 6 or any(r["cached"] or r["output"] != 192 or r["ctx"] != 131072 for r in rows):
        raise ValueError("Unexpected token count or context")
    print("TPS", round(len(rows) / sum(1/r["tps"] for r in rows), 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--direct", type=int, required=True, choices=(0, 1))
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--qa", action="store_true")
    trial(parser.parse_args())
