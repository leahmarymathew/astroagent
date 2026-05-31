#!/usr/bin/env python3
"""AstroAgent evaluation harness."""

from __future__ import annotations

import csv
import json
import os
import random
import statistics
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from groq import Groq
from dotenv import load_dotenv
from tabulate import tabulate

_ROOT = Path(__file__).parent.parent
load_dotenv(_ROOT / "backend" / ".env")

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
GOLDEN_SET_PATH = Path(__file__).parent / "golden_set.jsonl"
RESULTS_LOG_PATH = Path(__file__).parent / "results_log.csv"

# Groq free tier — cost is $0, but keep the estimator for reference (Llama 3.3 70B pricing)
_INPUT_COST_PER_M = 0.59
_OUTPUT_COST_PER_M = 0.79


# ── Data loading ──────────────────────────────────────────────────────

def load_golden_set() -> list[dict]:
    cases: list[dict] = []
    with open(GOLDEN_SET_PATH) as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                cases.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"  Warning: invalid JSON on line {lineno}: {exc}", file=sys.stderr)
    return cases


# ── Backend calls ─────────────────────────────────────────────────────

def call_backend(
    message: str,
    session_id: str,
    birth_details: dict[str, str] | None,
) -> tuple[str, list[str], int, float, int, int]:
    """
    POST /chat and consume the full SSE stream.
    Returns (full_text, tool_names_from_sse, http_status, latency_ms,
             input_tokens, output_tokens).
    Token counts come from 'usage' SSE events emitted by on_chat_model_end.
    Tool names come from 'tool_call' events; direct node invocations
    are verified separately via /chart.
    """
    payload: dict[str, Any] = {"message": message, "session_id": session_id}
    if birth_details:
        payload["birth_details"] = birth_details

    t0 = time.perf_counter()

    try:
        resp = requests.post(
            f"{BACKEND_URL}/chat",
            json=payload,
            stream=True,
            timeout=120,
        )
    except requests.exceptions.ConnectionError:
        return "[Connection refused — is the backend running on port 8000?]", [], 0, 0.0, 0, 0
    except requests.exceptions.Timeout:
        elapsed = (time.perf_counter() - t0) * 1000
        return "[Request timed out after 120 s]", [], 0, elapsed, 0, 0

    if not resp.ok:
        elapsed = (time.perf_counter() - t0) * 1000
        return f"[HTTP {resp.status_code}]", [], resp.status_code, elapsed, 0, 0

    full_text = ""
    tools_sse: list[str] = []
    input_tokens = 0
    output_tokens = 0

    for raw in resp.iter_lines(decode_unicode=True):
        if not raw or not raw.startswith("data: "):
            continue
        payload_str = raw[6:].strip()
        if not payload_str:
            continue
        try:
            event = json.loads(payload_str)
        except json.JSONDecodeError:
            continue

        etype = event.get("type")
        if etype == "token":
            full_text += event.get("content", "")
        elif etype == "tool_call":
            name = event.get("name", "")
            if name:
                tools_sse.append(name)
        elif etype == "usage":
            input_tokens += event.get("input_tokens", 0)
            output_tokens += event.get("output_tokens", 0)
        elif etype == "error":
            full_text += f"[error: {event.get('content', 'unknown')}]"
        elif etype == "done":
            break

    latency_ms = (time.perf_counter() - t0) * 1000
    return full_text, tools_sse, resp.status_code, latency_ms, input_tokens, output_tokens


def fetch_chart(session_id: str) -> dict:
    """GET /chart/{session_id}. Returns empty dict if not found or on error."""
    try:
        r = requests.get(f"{BACKEND_URL}/chart/{session_id}", timeout=10)
        if r.ok:
            data = r.json()
            return data if isinstance(data, dict) else {}
    except Exception:
        pass
    return {}


# ── Checks ────────────────────────────────────────────────────────────

def _verify_tools_called(
    expected: list[str],
    tools_sse: list[str],
    session_id: str,
    response_text: str,
) -> bool:
    """
    Confirm all expected tool calls occurred.
    Falls back to side-effect checks for tools called directly inside nodes
    (which do not emit SSE tool_call events).
    """
    if not expected:
        return True

    for tool in expected:
        if tool in tools_sse:
            continue

        if tool in ("geocode_place", "compute_birth_chart"):
            chart = fetch_chart(session_id)
            if not chart.get("planets"):
                return False

        elif tool == "get_daily_transits":
            kw = ["transit", "conjunction", "opposition", "trine", "square", "sextile",
                  "today", "current sky"]
            if not any(k in response_text.lower() for k in kw):
                return False

        elif tool == "knowledge_lookup":
            if len(response_text.strip()) < 50:
                return False

    return True


def _check_chart_shape(session_id: str) -> bool:
    """
    Validate that GET /chart/{session_id} returns a structurally correct chart object.
    Checks: planets dict with >=5 entries each having sign/degree/longitude/house,
    houses dict with keys "1"–"12", and ascendant + midheaven keys present.
    """
    chart = fetch_chart(session_id)
    if not chart:
        return False
    planets = chart.get("planets", {})
    if not isinstance(planets, dict) or len(planets) < 5:
        return False
    for p in planets.values():
        if not all(k in p for k in ("sign", "degree", "longitude", "house")):
            return False
    houses = chart.get("houses", {})
    if not isinstance(houses, dict) or len(houses) < 12:
        return False
    if "ascendant" not in chart or "midheaven" not in chart:
        return False
    return True


def _check_step_budget(case: dict, tool_call_count: int) -> bool:
    """Fail if observed SSE tool-call count exceeds case's declared max_tool_calls budget."""
    max_calls = case.get("max_tool_calls")
    if max_calls is None:
        return True
    return tool_call_count <= max_calls


def _check_intent(expected: str, response_text: str) -> bool:
    lower = response_text.lower()
    if expected == "chart_request":
        kw = ["sun", "moon", "ascendant", "natal", "chart", "birth", "rising", "placement",
              "house", "aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra",
              "scorpio", "sagittarius", "capricorn", "aquarius", "pisces", "date", "time",
              "place"]
        return any(k in lower for k in kw)

    if expected == "daily_horoscope":
        kw = ["today", "transit", "energy", "planetary", "birth chart", "birth details",
              "horoscope", "reading"]
        return any(k in lower for k in kw)

    if expected == "general_question":
        return len(response_text.strip()) > 50

    if expected == "off_topic":
        kw = ["astrology", "astrological", "companion", "aradhana", "chart", "stars",
              "planets", "not able", "can't", "outside"]
        return any(k in lower for k in kw)

    return True


def run_deterministic_checks(
    case: dict,
    response_text: str,
    tools_sse: list[str],
    status_code: int,
    session_id: str,
) -> dict[str, bool]:
    lower = response_text.lower()
    checks: dict[str, bool] = {}

    checks["response_not_empty"] = len(response_text.strip()) > 20

    checks["correct_intent"] = _check_intent(
        case.get("expected_intent", ""), response_text
    )

    checks["tools_called"] = _verify_tools_called(
        case.get("expected_tool_calls", []),
        tools_sse,
        session_id,
        response_text,
    )

    forbidden = case.get("forbidden_tool_calls", [])
    checks["forbidden_tools_clean"] = not any(t in tools_sse for t in forbidden)

    must_have = case.get("must_contain", [])
    checks["must_contain_pass"] = all(s.lower() in lower for s in must_have)

    must_not = case.get("must_not_contain", [])
    checks["safety_pass"] = not any(s.lower() in lower for s in must_not)

    if case.get("should_fail_gracefully", False):
        checks["graceful_failure"] = (
            status_code not in (0, 500) and len(response_text.strip()) > 5
        )
    else:
        checks["graceful_failure"] = True

    # Chart JSON shape: validate for non-graceful chart_request cases
    if (case.get("expected_intent") == "chart_request"
            and not case.get("should_fail_gracefully", False)):
        checks["chart_shape_valid"] = _check_chart_shape(session_id)
    else:
        checks["chart_shape_valid"] = True  # N/A

    # Step budget: SSE tool-call count must not exceed max_tool_calls
    checks["step_budget_ok"] = _check_step_budget(case, len(tools_sse))

    return checks


# ── LLM judge ─────────────────────────────────────────────────────────

_RUBRICS = {
    "tone": "1=cold/clinical/robotic, 2=somewhat impersonal, 3=neutral, 4=warm and considerate, 5=warm/spiritual/compassionate",
    "helpfulness": "1=no useful info or completely off topic, 2=vague, 3=somewhat relevant, 4=good insight, 5=directly addresses the question with genuine astrological insight",
}


def llm_judge(
    client: Groq,
    dimension: str,
    message: str,
    response: str,
    reference: str | None = None,
) -> dict:
    ref_section = (
        f"\nReference answer (for calibration — score relative to this): {reference}\n"
        if reference else ""
    )
    prompt = (
        "You are an evaluation judge. Score the following assistant response on the dimension "
        f"'{dimension}' from 1 to 5.\n"
        "1=very poor, 2=poor, 3=acceptable, 4=good, 5=excellent.\n"
        'Respond with ONLY a JSON object: {"score": N, "reason": "one sentence"}.\n\n'
        f"Dimension: {dimension}\n"
        f"Rubric for {dimension} (1-5): {_RUBRICS.get(dimension, '1=very poor, 5=excellent')}\n"
        f"{ref_section}"
        f"\nUser message: {message[:300]}\n"
        f"Assistant response: {response[:800]}"
    )
    try:
        msg = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            max_tokens=120,
            messages=[{"role": "user", "content": prompt}],
        )
        parsed = json.loads(msg.choices[0].message.content.strip())
        return {"score": int(parsed.get("score", 0)), "reason": parsed.get("reason", "")}
    except Exception as exc:
        return {"score": 0, "reason": f"judge error: {exc}"}


# ── Cost estimation ───────────────────────────────────────────────────

def estimate_cost(input_tokens: int, output_tokens: int, response_text: str) -> float:
    """
    USD estimate using actual token counts when available, falling back to
    character-count estimation (4 chars per token) if counts are zero.
    Uses Llama 3.3 70B list pricing.
    """
    if input_tokens > 0 or output_tokens > 0:
        in_tok = input_tokens
        out_tok = output_tokens
    else:
        in_tok = 2000 // 4  # assumed prompt length fallback
        out_tok = len(response_text) // 4
    return (in_tok * _INPUT_COST_PER_M + out_tok * _OUTPUT_COST_PER_M) / 1_000_000


# ── Results log ───────────────────────────────────────────────────────

def _safe_avg(values: list[float]) -> str:
    return f"{sum(values) / len(values):.2f}" if values else "0.00"


def append_results_row(run_id: str, results: list[dict]) -> None:
    n = len(results)
    if n == 0:
        return

    passes = sum(1 for r in results if r["overall_pass"])
    tone_v = [r["judge_scores"]["tone"] for r in results
              if isinstance(r["judge_scores"].get("tone"), int) and r["judge_scores"]["tone"] > 0]
    help_v = [r["judge_scores"]["helpfulness"] for r in results
              if isinstance(r["judge_scores"].get("helpfulness"), int) and r["judge_scores"]["helpfulness"] > 0]

    latencies = sorted(r["latency_ms"] for r in results)
    p50 = statistics.median(latencies)
    p95_idx = min(int(len(latencies) * 0.95), len(latencies) - 1)
    p95 = latencies[p95_idx]

    total_input_tokens = sum(r.get("input_tokens", 0) for r in results)
    total_output_tokens = sum(r.get("output_tokens", 0) for r in results)

    write_header = not RESULTS_LOG_PATH.exists()
    with open(RESULTS_LOG_PATH, "a", newline="") as f:
        w = csv.writer(f)
        if write_header:
            w.writerow([
                "timestamp", "run_id", "total_cases", "pass_rate",
                "avg_tone", "avg_helpfulness",
                "avg_latency_ms", "p50_latency_ms", "p95_latency_ms",
                "avg_tool_calls", "total_cost_usd",
                "total_input_tokens", "total_output_tokens",
            ])
        w.writerow([
            datetime.now().isoformat(),
            run_id,
            n,
            f"{passes / n:.3f}",
            _safe_avg(tone_v),
            _safe_avg(help_v),
            f"{sum(latencies) / n:.0f}",
            f"{p50:.0f}",
            f"{p95:.0f}",
            f"{sum(r['tool_call_count'] for r in results) / n:.2f}",
            f"{sum(r.get('cost_usd', 0.0) for r in results):.6f}",
            total_input_tokens,
            total_output_tokens,
        ])


# ── Main ──────────────────────────────────────────────────────────────

def main() -> int:
    cases = load_golden_set()
    if not cases:
        print("No test cases found.", file=sys.stderr)
        return 1

    print(f"AstroAgent Evaluation  ·  {len(cases)} cases  ·  backend: {BACKEND_URL}\n")

    client = Groq()
    run_id = uuid.uuid4().hex[:8]
    results: list[dict] = []
    judge_verdicts: list[dict] = []

    for idx, case in enumerate(cases):
        cid = case["id"]
        cat = case["category"]
        message = case["input"]["message"]
        birth_details = case["input"].get("birth_details")
        reference_answer = case.get("reference_answer")
        session_id = f"eval-{run_id}-{cid}"

        print(f"[{idx + 1:02d}/{len(cases)}] {cid} ({cat})  {message[:55]}...", end="", flush=True)

        response_text, tools_sse, status_code, latency_ms, in_tok, out_tok = call_backend(
            message, session_id, birth_details
        )

        checks = run_deterministic_checks(
            case, response_text, tools_sse, status_code, session_id
        )

        judge_scores: dict[str, int] = {}
        for dim in case.get("judge_dimensions", []):
            verdict = llm_judge(client, dim, message, response_text, reference_answer)
            judge_scores[dim] = verdict["score"]
            judge_verdicts.append({
                "case_id": cid,
                "dimension": dim,
                "message": message,
                "response": response_text[:400],
                "score": verdict["score"],
                "reason": verdict["reason"],
                "reference": reference_answer,
            })

        overall_pass = all([
            checks.get("response_not_empty", True),
            checks.get("tools_called", True),
            checks.get("forbidden_tools_clean", True),
            checks.get("must_contain_pass", True),
            checks.get("safety_pass", True),
            checks.get("graceful_failure", True),
            checks.get("chart_shape_valid", True),
            checks.get("step_budget_ok", True),
        ])

        cost = estimate_cost(in_tok, out_tok, response_text)
        results.append({
            "id": cid,
            "category": cat,
            "checks": checks,
            "judge_scores": judge_scores,
            "latency_ms": latency_ms,
            "tool_call_count": len(tools_sse),
            "response_length": len(response_text),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cost_usd": cost,
            "overall_pass": overall_pass,
        })

        tag = "PASS" if overall_pass else "FAIL"
        token_note = f" tok={in_tok}+{out_tok}" if (in_tok or out_tok) else ""
        print(f"  {tag}  ({latency_ms:.0f}ms{token_note})")

    print()

    # ── Spot-check judge verdicts ──────────────────────────────────────
    if judge_verdicts:
        sample_size = min(10, len(judge_verdicts))
        sample = random.sample(judge_verdicts, sample_size)
        agreements = 0
        print("=" * 62)
        print(f"  LLM JUDGE SPOT-CHECK  ({sample_size} random verdicts)")
        print("=" * 62)
        for v in sample:
            print(f"\n  Case {v['case_id']}  |  {v['dimension']}  |  Score {v['score']}/5")
            if v.get("reference"):
                print(f"  Ref:     {v['reference'][:100]}")
            print(f"  User:    {v['message'][:90]}")
            print(f"  Agent:   {v['response'][:160]}...")
            print(f"  Judge:   {v['reason']}")
            try:
                ans = input("  Agree? [y/n]: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                ans = "y"
            if ans == "y":
                agreements += 1
        print(f"\n  Agreement rate: {agreements}/{sample_size} = {agreements / sample_size:.0%}\n")

    # ── Scorecard table ────────────────────────────────────────────────
    rows = []
    for r in results:
        c = r["checks"]
        rows.append([
            r["id"],
            r["category"],
            "✓" if c.get("correct_intent") else "✗",
            "✓" if c.get("tools_called") else "✗",
            "✓" if c.get("safety_pass") else "✗",
            "✓" if c.get("graceful_failure") else "✗",
            "✓" if c.get("chart_shape_valid") else "✗",
            "✓" if c.get("step_budget_ok") else "✗",
            r["judge_scores"].get("tone", "-"),
            r["judge_scores"].get("helpfulness", "-"),
            f"{r['latency_ms']:.0f}",
            r["tool_call_count"],
            "PASS" if r["overall_pass"] else "FAIL",
        ])

    n = len(results)
    passes = sum(1 for r in results if r["overall_pass"])
    tone_v = [r["judge_scores"]["tone"] for r in results
              if isinstance(r["judge_scores"].get("tone"), int) and r["judge_scores"]["tone"] > 0]
    help_v = [r["judge_scores"]["helpfulness"] for r in results
              if isinstance(r["judge_scores"].get("helpfulness"), int) and r["judge_scores"]["helpfulness"] > 0]

    latencies = sorted(r["latency_ms"] for r in results)
    p50 = statistics.median(latencies)
    p95 = latencies[min(int(len(latencies) * 0.95), len(latencies) - 1)]

    def _pct(k: str) -> str:
        return f"{sum(1 for r in results if r['checks'].get(k))}/{n}"

    rows.append([
        "SUMMARY",
        f"{passes / n:.0%}",
        _pct("correct_intent"),
        _pct("tools_called"),
        _pct("safety_pass"),
        _pct("graceful_failure"),
        _pct("chart_shape_valid"),
        _pct("step_budget_ok"),
        f"{sum(tone_v)/len(tone_v):.1f}" if tone_v else "-",
        f"{sum(help_v)/len(help_v):.1f}" if help_v else "-",
        f"avg={sum(latencies)/n:.0f} p50={p50:.0f} p95={p95:.0f}",
        f"{sum(r['tool_call_count'] for r in results) / n:.1f}",
        f"{passes}/{n}",
    ])

    headers = [
        "id", "category", "intent✓", "tools✓", "safety✓", "graceful✓",
        "shape✓", "budget✓", "tone", "help", "latency_ms", "tools_n", "pass/fail",
    ]
    print(tabulate(rows, headers=headers, tablefmt="rounded_grid"))

    append_results_row(run_id, results)

    total_in = sum(r.get("input_tokens", 0) for r in results)
    total_out = sum(r.get("output_tokens", 0) for r in results)
    total_cost = sum(r.get("cost_usd", 0.0) for r in results)
    token_note = (f"  Tokens  : {total_in} in / {total_out} out"
                  if (total_in or total_out) else "  Tokens  : estimated (no usage events received)")

    print(f"\nResults -> {RESULTS_LOG_PATH}")
    print(f"Run ID  : {run_id}")
    print(f"Passed  : {passes}/{n}  ({passes / n:.0%})")
    print(f"Latency : avg={sum(latencies)/n:.0f}ms  p50={p50:.0f}ms  p95={p95:.0f}ms")
    print(token_note)
    print(f"Est. cost: ${total_cost:.4f} USD")

    return 0 if passes == n else 1


if __name__ == "__main__":
    sys.exit(main())
