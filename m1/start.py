"""The qwen4m1 terminal client and offline server launcher."""
import argparse
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
release = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(ROOT / "m1"), str(release)]
import ud

VERSION = "4.2.0-beta.2"
if json.loads((release / "release.json").read_text())["version"] != "1.8.0-m1":
    raise SystemExit("qwen4m1 requires the Splash-M1 1.8.0-m1 frontend.")


def client(args):
    base = f"http://127.0.0.1:{args.port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {"Content-Type": "application/json"}
    if key := os.getenv("SPLASH_API_KEY"):
        headers["Authorization"] = "Bearer " + key
    with opener.open(urllib.request.Request(base + "/status", headers=headers), timeout=10) as response:
        info = json.load(response)
    if args.command == "status":
        print(json.dumps({k: info.get(k) for k in ("ready", "maximum_context_tokens", "memory_pressure")},
                         indent=2))
        return
    if not info.get("ready"):
        raise SystemExit("Server is still loading.")
    prompt = " ".join(args.prompt).strip() if args.prompt else sys.stdin.read().strip()
    if not prompt or args.max_tokens < 1:
        raise SystemExit("Provide a prompt and a positive --max-tokens value.")
    payload = dict(model=info["instance"]["model"], stream=True, max_tokens=args.max_tokens,
                   messages=[dict(role="user", content=prompt)], reasoning_effort="none")
    request = urllib.request.Request(base + "/v1/chat/completions", json.dumps(payload).encode(), headers)
    with opener.open(request, timeout=1800) as response:
        for line in response:
            if not line.startswith(b"data:"):
                continue
            if line[5:].strip() == b"[DONE]":
                print()
                return
            event = json.loads(line[5:])
            if "error" in event:
                raise SystemExit(str(event["error"]))
            for choice in event.get("choices", []):
                print((choice.get("delta") or {}).get("content") or "", end="", flush=True)
        raise SystemExit("The response stream ended early.")


def main(args):
    if not args or args[0] in ("-h", "--help", "help"):
        print("""qwen4m1 | Qwen4 on Apple Silicon
  qwen4m1 pull                    Download the pinned model files
  qwen4m1 serve [--port 18190]    Start the local offline server
  qwen4m1 ask [--port N] TEXT     Stream a reply, or pipe in text
  qwen4m1 status [--port N]       Show server readiness
  qwen4m1 --version               Print version and engine ID
  qwen4m1 serve --help            Show engine options""")
        return 0
    if args == ["--version"]:
        path = ROOT / "build/engine/BuildIdentity.hpp"
        build = path.read_text().split('#define SPLASH_BUILD_ID "')[1].split('"')[0] if path.is_file() else "unbuilt"
        print(f"qwen4m1 {VERSION} ({build})")
        return 0
    if args[0] in ("status", "ask"):
        parser = argparse.ArgumentParser(prog="qwen4m1 " + args[0])
        parser.set_defaults(command=args[0])
        parser.add_argument("--port", type=int, default=18190)
        if args[0] == "ask":
            parser.add_argument("prompt", nargs="*")
            parser.add_argument("--max-tokens", type=int, default=512)
        opts = parser.parse_args(args[1:])
        if opts.command == "ask" and not opts.prompt and sys.stdin.isatty():
            parser.error("Provide text or pipe in a prompt.")
        client(opts)
        return 0
    if args == ["pull"]:
        ud.pull()
        return 0
    if args[0] not in ("serve", "ud", "ista", "sc117"):
        raise SystemExit("Unknown command. Run qwen4m1 --help.")
    from install import launcher, paths
    paths.BINARY = ROOT / "build/splash"
    if not paths.BINARY.is_file():
        raise SystemExit("Missing native engine. Run make -j4 or install the release.")
    if args[0] == "serve" and ("--help" in args or "-h" in args):
        return launcher.main(args)
    if args[0] == "serve" and not any(a.split("=")[0] == "--model" for a in args):
        args[0] = "ud"
    if args[0] != "serve":
        models = {"ud": ud.MODEL, "ista": "ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF:IQ2_S",
                  "sc117": "SC117/Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF:IQ2_S"}
        name = args[0]
        args = ["serve", "--model", models[name], "--draft-model", "RadixArk/Qwen4-35B-A3B-Dflash2",
                "--language-only", "--offline", "--persistent-cache", *args[1:]]
        for key, default in {"--host": "127.0.0.1", "--port": "18190", "--max-context": "131072",
                             "--kv-format": "nvfp4", "--cache-dir": os.environ.get("Q4_CACHE_DIR", str(paths.DATA / "qwen4m1-cache")),
                             "--max-cache-disk": "24GiB", "--default-reasoning-effort": "off"}.items():
            if not any(a.split("=")[0] == key for a in args):
                args.extend([key, default])
        if name == "ud":
            try:
                args = ud.local_args(args)
            except FileNotFoundError:
                raise SystemExit("Missing model files. Run qwen4m1 pull first.") from None
    if not any(a.split("=")[0] == "--max-concurrent-requests" for a in args):
        args.extend(["--max-concurrent-requests", "1"])
    # Use the same single-request settings for the two tested local Swift GGUFs.
    swift_models = ("ukisai/Swift-Qwen4-35B-A3B-GGUF:IQ2_S",
                    "ukisai/Swift-Qwen4-35B-A3B-GGUF:IQ2_XXS")
    if ud.MODEL in args or any(model in args for model in swift_models):
        for key, default in {"--ple-memory": "64M", "--max-memory": "10400M",
                             "--state-format": "bf16", "--weights": "auto"}.items():
            if not any(a.split("=")[0] == key for a in args):
                args.extend([key, default])
        flag = "--max-concurrent-requests"
        if flag + "=1" in args or (flag in args and args[args.index(flag)+1:args.index(flag)+2] == ["1"]):
            os.environ["Q4_M1_V2"] = "1"
            os.environ.setdefault("Q4_ELASTIC", "1")
            os.environ.setdefault("Q4_VERIFY_PCT", "85")
    return launcher.main(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[2:]))
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"qwen4m1: {error}") from None
