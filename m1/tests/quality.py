"""Closed-answer English, real JSON/tool requests and exact-length prefill probes.

No tool execution or evaluation of generated code. Use a fresh cache for a comparison.
"""

import argparse
import http.client
import json
from pathlib import Path

from bench import request, status, user

TASKS = [
    ("arithmetic", "17 * 19 equals what? Return a number.", "323"),
    (
        "code1",
        "Python 3: sum(x*x for x in range(5) if x%2 == 0) returns which number?",
        "20",
    ),
    ("code2", 'What is the output of print("abcde"[1::2]) in Python?', "bd"),
    (
        "code3",
        "In JavaScript what is the output of console.log([2,4,5].filter(n => n%2 === 0).length)?",
        "2",
    ),
    (
        "sort",
        "Which city comes second in alphabetical order among Izmir, Bursa and Ankara?",
        "Bursa",
    ),
    ("logic1", "Mert is taller than Ece. Ece is taller than Ada. Who is shortest?", "Ada"),
    (
        "logic2",
        "Five machines make five parts in five minutes. How many minutes do 100 machines need to make 100 parts at this rate?",
        "5",
    ),
    (
        "lookup",
        "Records: A-4=Olive, A-5=Ginger, A-6=Zebra. What is the value of A-5?",
        "Ginger",
    ),
    ("fractions", "Which number is larger, 9.11 or 9.9? Return the number.", "9.9"),
    ("reading", "Ali gave the book to May yesterday. Who received it?", "May"),
    (
        "count",
        "There are 7 yellow, 3 blue and 8 red balls. Remove 2 blue balls. How many remain?",
        "16",
    ),
    (
        "sql",
        "SQL: in a column with these rows (2, NULL, 4, NULL, 2), what is COUNT(DISTINCT col)?",
        "2",
    ),
]


def post(port, path, body):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
    try:
        conn.request(
            "POST",
            "/v1/chat/completions" + path,
            json.dumps(body),
            {"Content-Type": "application/json"},
        )
        r = conn.getresponse()
        data = json.load(r)
        if r.status != 200:
            raise ValueError(r.status, data)
        return data
    finally:
        conn.close()


def rows(port, edges):
    start = status(port)
    model = start["instance"]["model"]
    base = dict(model=model, temperature=0, reasoning_effort="none", max_tokens=48)

    def chat(prompt, **kw):
        return post(port, "", dict(base, messages=[user(prompt)], **kw))["choices"][0]["message"]

    if edges:
        for i, n in enumerate([32, 33, 48, 49, 64, 65, 88, 89, 94, 95, 96, 97, 129, 289, 511, 512, 513, 1023, 1024, 1025, 2047, 2048, 2049]):

            def prompt(k, i=i):
                return [user(chr(65 + i) + " " + "z " * k + "Say OK.")]

            def count(k):
                return post(port, "/count_tokens", dict(base, messages=prompt(k)))["input_tokens"]

            k = 1
            for _ in range(4):
                d = n - count(k)
                if not d:
                    break
                k = max(k + d, 0)
            if count(k) != n:
                raise RuntimeError(f"Cannot construct prompt of length {n}")
            result = request(port, model, prompt(k), 8)
            if result["input"] != n:
                raise RuntimeError("Token mismatch")
            yield dict(task="edge" + str(n), valid=result["answer"].strip() == "OK", **result)
    for label, question, answer in TASKS:
        schema = {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
            "additionalProperties": False,
        }
        msg = chat(
            question + ' Put a single value in the "answer" field. Omit units.',
            response_format=dict(
                type="json_schema", json_schema=dict(name="answer", strict=True, schema=schema)
            ),
        )
        text = msg["content"]
        try:
            value = json.loads(text)
        except (TypeError, ValueError):
            value = None
        yield dict(task=label, expected=answer, answer=text, valid=value == {"answer": answer})
    params = {
        "type": "object",
        "properties": {"city": {"type": "string"}},
        "required": ["city"],
        "additionalProperties": False,
    }
    tool = dict(type="function", function=dict(name="get_weather", parameters=params, strict=True))
    msg = chat("Call get_weather for Ankara.", tools=[tool], tool_choice="required")
    calls = msg.get("tool_calls") or []
    ok = (
        len(calls) == 1
        and calls[0]["function"]["name"] == "get_weather"
        and json.loads(calls[0]["function"]["arguments"]) == {"city": "Ankara"}
    )
    yield dict(task="tool_call", answer=calls, valid=ok)
    if status(port)["instance"]["id"] != start["instance"]["id"]:
        raise RuntimeError("Server changed")


def run(port, path, edges=False):
    s = status(port)
    for r in rows(port, edges):
        r.update(model=s["instance"]["model"], build=s["identity"]["cache"]["build_id"])
        print(r["task"], r["valid"], str(r["answer"])[:65], flush=True)
        with Path(path).open("a") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--port", type=int, default=8099)
    p.add_argument("--edges", action="store_true")
    a = p.parse_args()
    run(a.port, a.out, a.edges)
