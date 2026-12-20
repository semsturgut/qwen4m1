"""Measure the first nonblank Chat SSE content, through the last delta and usage."""

import argparse
import http.client
import json
import re
import subprocess
from time import perf_counter as now


def status(port):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=6)
    try:
        c.request("GET", "/status")
        r = c.getresponse()
        if r.status != 200:
            raise RuntimeError(r.status)
        return json.load(r)
    finally:
        c.close()


def swap():
    text = subprocess.check_output(["/usr/sbin/sysctl", "-n", "vm.swapusage"], text=True)
    return float(re.search(r"used =\s*([0-9.]+)M", text).group(1))


def request(port, model, messages, limit, **kw):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=1800)
    args = dict(
        model=model,
        messages=messages,
        stream=True,
        stream_options={"include_usage": True},
        temperature=0,
        reasoning_effort="none",
        max_tokens=limit,
    )
    if kw.pop("llama", False):
        args.pop("reasoning_effort")
        args.update(cache_prompt=False, chat_template_kwargs={"enable_thinking": False})
    args.update(kw)
    body = json.dumps(args).encode()
    clock = now()
    times = []
    parts = []
    usage = None
    finish = None
    done = False
    try:
        c.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
        r = c.getresponse()
        if r.status != 200:
            raise ValueError(r.status, r.read()[:250])
        for line in r:
            if not line.startswith(b"data:"):
                continue
            if line[5:].strip() == b"[DONE]":
                done = True
                break
            event = json.loads(line[5:])
            if "error" in event:
                raise ValueError(event["error"])
            usage = event.get("usage") or usage
            for choice in event.get("choices", []):
                finish = choice.get("finish_reason") or finish
                delta = choice.get("delta", {})
                part = delta.get("content") or ""
                if part:
                    if times or part.strip():
                        times.append(now() - clock)
                    parts.append(part)
        end = now() - clock
        # Consume HTTP chunk terminators after [DONE] before closing keepalive.
        if done:
            r.read()
    finally:
        c.close()
    if not usage or not done or not times or not finish:
        raise ValueError("Incomplete SSE stream", parts[:2])
    details = usage.get("prompt_tokens_details") or {}
    n = usage["completion_tokens"]
    if (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"):
        raise ValueError("Unexpected reasoning")
    return dict(
        port=port,
        ttft_s=round(times[0], 5),
        total_s=round(end, 5),
        tps=round((n - 1) / (times[-1] - times[0]), 2)
        if n >= 32 and times[-1] - times[0] > 0.1
        else None,
        stream_gaps=sum(t2 - t1 > 0.01 for t1, t2 in zip(times, times[1:])),
        input=usage["prompt_tokens"],
        cached=details.get("cached_tokens"),
        source=details.get("state_source"),
        output=n,
        finish=finish,
        answer="".join(parts),
    )


short = [
    "Write a Python function to calculate word frequencies in a text. Then show two different test cases.",
    "Write a numbered list of twelve practical tips for testing Python functions. Include one detailed example for each tip.",
    "Teach a programmer how to resolve a Git merge conflict step by step. Explain why each step matters.",
    "Describe how to implement an efficient LRU cache in Python and show a fully worked example with error handling.",
    "Give examples of common mistakes when joining multiple SQL tables and show how to fix each one.",
    "Explain how database indexes affect reads, writes and storage. Provide three examples for a small online bookstore.",
]


def user(text):
    return dict(role="user", content=text)


def head(size):
    records = [
        f"Rule {i:03d}. For task {i * 7 + 9}, record the result at stage {i % 7} and keep the initial identifier intact.\n"
        for i in range(size)
    ]
    records[len(records) // 2] = "Important: The verification string is BLUE-4271.\n"
    return dict(
        role="system",
        content="Use these records only to answer the question.\n" + "".join(records),
    )


def cases(suite):
    yield "warmup", [user("Reply with READY only.")], 8
    if suite in ("speed", "experts"):
        for i, s in enumerate(short):
            yield f"short{i}", [user(s)], 192 if suite == "speed" else 96
        if suite == "experts":
            yield "code", [user(
                "Write a complete Python LRU cache with type hints, docstrings, "
                "and 15 detailed unit tests. Start with the code."
            )], 512
            yield "sql", [user(
                "Give me 15 SQL examples using JOINs, CTEs, aggregates and window functions. "
                "Include comments and complete realistic queries. Start with SQL."
            )], 512
        return
    if suite in ("main", "quick", "full"):
        for i, s in enumerate(short[: 3 if suite == "quick" else 6]):
            yield f"short{i}", [user(s)], 64 if suite == "quick" else 96
        h = head(42 if suite != "full" else 216)
        for i, q in enumerate(
            [
                "What is the verification string? Answer with the string only.",
                "Return just the verification code.",
                "Print the verification string alone.",
            ]
        ):
            yield ("new" if i == 0 else f"reuse{i}"), [h, user(q)], 20
    if suite in ("main", "full", "check"):
        for i, s in enumerate(
            [
                "Multiply 17 by 19. Return only the number.",
                "Sort Izmir, Bursa, Ankara alphabetically. Return only the city names separated by commas.",
                "Output only a JSON object with a single key named total and the integer value of 6 * 7.",
                "Return the Python 3 result as a single integer: sum(x*x for x in range(5) if x%2 == 0)",
                "Mert is taller than Ece. Ece is taller than Ada. Give only the name of the shortest person.",
            ]
        ):
            yield f"check{i}", [user(s)], 32


def correct(label, answer):
    a = answer.strip()
    if label == "new" or label.startswith("reuse"):
        return a == "BLUE-4271"
    if label.startswith("check"):
        if label == "check2":
            try:
                return json.loads(a) == {"total": 42}
            except ValueError:
                return False
        return a.replace(" ", "") == ["323", "Ankara,Bursa,Izmir", "", "20", "Ada"][int(label[-1])]
    if label.startswith("short"):
        return not any(w in a for w in ["<|im_", "<think>", "</think>", "<tool_call>"]) and bool(a)
    return None


def run(port, stream, out, suite):
    first = status(port)
    model = first["instance"]["model"]
    for label, msgs, n in cases(suite):
        before = status(port)
        if before["active_requests"] or first["instance"]["id"] != before["instance"]["id"]:
            raise RuntimeError("Busy or changed engine")
        row = request(stream or port, model, msgs, n)
        after = status(port)
        if after["requests"]["submitted"] - before["requests"]["submitted"] != 1:
            raise RuntimeError("Concurrent request")

        def delta(*keys, after=after, before=before):
            a, b = after, before
            for k in keys:
                a, b = a[k], b[k]
            return a - b

        row.update(
            label=label,
            routed=delta("streamed_experts","decode","routed"),
            missed=delta("streamed_experts","decode","read"),
            prefetch=delta("streamed_experts","decode","read_ahead"),
            used_prefetch=delta("streamed_experts","decode","prefetched"),
            cycles=delta("streamed_experts","decode","loads")/40,
            draft=delta("metrics","drafted_tokens"),
            accepted=delta("metrics","accepted_draft_tokens"),
            model=model,
            build=after["identity"]["cache"]["build_id"],
            ctx=after["maximum_context_tokens"],
            pressure=after["memory_pressure"],
            thermal=after["thermal_state"],
            swap_mib=swap(),
            metal_peak_gb=round(after["memory_actual"]["peak_bytes"] / 1e9, 3),
            footprint_gb=round(
                after["memory_governor"]["host_telemetry"]["phys_footprint_bytes"] / 1e9, 3
            ),
            batches=delta("scheduler", "prefill_batches"),
            experts_read=delta("streamed_experts", "prefill", "read"),
            prefill_mb=round(delta("streamed_experts", "prefill", "read_bytes") / 1e6, 1),
            decode_mb=round(delta("streamed_experts", "decode", "read_bytes") / 1e6, 1),
            prefill_s=round(delta("model_timing", "prefill", "total_wall_ms") / 1000, 4),
            gpu_span_ms=delta("model_timing","decode","total_gpu_ms"),
            host_work_ms=delta("streamed_experts","decode","host_steps","work_ms","total"),
            host_resume_ms=delta("streamed_experts","decode","host_steps","resume_ms","total"),
            decode_s=round(delta("model_timing", "decode", "total_wall_ms") / 1000, 4),
            valid=correct(label, row["answer"]),
        )
        print(
            label,
            *[
                row[k]
                for k in [
                    "input",
                    "cached",
                    "output",
                    "ttft_s",
                    "tps",
                    "batches",
                    "prefill_mb",
                    "footprint_gb",
                    "pressure",
                    "valid",
                ]
            ],
            repr(row["answer"][:38]),
            flush=True,
        )
        with open(out, "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if row["pressure"] == "critical" or row["thermal"] == "critical":
            raise RuntimeError("System under pressure")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--port", type=int, default=8099)
    p.add_argument("--stream", type=int)
    p.add_argument("--suite", choices=["speed", "quick", "main", "full", "check", "experts"], default="main")
    a = p.parse_args()
    run(a.port, a.stream, a.out, a.suite)
