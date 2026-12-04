"""AI reconciliation agent.

For each break in the price reconciliation, a Claude agent investigates with two
read-only tools (guarded SQL, and a neighbouring-days lookup), then returns a
structured verdict with evidence. A grounding check then verifies that every
number quoted in the evidence appears in what the tools actually returned.
"""
import json
import re
import sys

import anthropic
import duckdb

DB = "dq.duckdb"
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 6
VERDICTS = ["timing_difference", "source_error_suspected", "both_sources_agree_on_move", "unclear"]

SYSTEM = f"""You are a market data reconciliation analyst investigating one break between two price sources.
Source A is the Yahoo close (price_a). Source B is the FRED daily series (price_b). The two may be measured at
different times of day; treat that only as a hypothesis, never as a fact.

Use the tools to gather evidence. Look at neighbouring days, whether the other source moves the same way,
and whether other instruments break on the same date. Then reply with ONLY a JSON object:
{{"verdict": one of {VERDICTS},
 "confidence": "low" | "medium" | "high",
 "evidence": [2 to 4 strings of at most 30 words each, quoting numbers exactly as returned by the tools],
 "action": "one short recommended next step for a human analyst"}}
Rules: quote only numbers that appeared in tool results. Do not claim news events or outside facts.
If the evidence does not settle it, use verdict "unclear" and say what is missing."""

TOOLS = [
    {
        "name": "run_sql",
        "description": "Run one read-only DuckDB SELECT. Tables: prices(price_date, instrument, price_a, price_b, status), "
                       "returns(price_date, instrument, src, price, ret, gap_days) where src is 'Yahoo' or 'FRED', "
                       "dq_results(check_name, src, instrument, failures, total, fail_rate_pct, status). Max 50 rows.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "get_neighbors",
        "description": "Return prices rows for one instrument within N days either side of a date, with pct difference "
                       "between price_a and price_b (diff_pct = (price_a - price_b) / price_b * 100).",
        "input_schema": {"type": "object", "properties": {
            "instrument": {"type": "string"}, "date": {"type": "string", "description": "YYYY-MM-DD"},
            "days": {"type": "integer"}}, "required": ["instrument", "date"]},
    },
]

FORBIDDEN = (r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|pragma|install|load|export|import|"
             r"call|set|truncate|replace|read_csv|read_csv_auto|read_parquet|read_json|glob)\b")


def con():
    return duckdb.connect(DB, read_only=True, config={"enable_external_access": False})


def guard(sql):
    sql = sql.strip().rstrip(";").strip()
    if ";" in sql:
        return None, "Only one statement is allowed."
    if not re.match(r"^(select|with)\b", sql, re.I):
        return None, "Only SELECT queries are allowed."
    bad = re.search(FORBIDDEN, sql, re.I)
    if bad:
        return None, f"Blocked keyword: {bad.group(0)}"
    return sql, None


def fmt(cur):
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    out = [" | ".join(cols)]
    for r in rows:
        out.append(" | ".join("" if v is None else (f"{v:.6g}" if isinstance(v, float) else str(v)) for v in r))
    return "\n".join(out) if rows else "(no rows)"


def run_tool(c, name, args):
    try:
        if name == "run_sql":
            sql, err = guard(args.get("query", ""))
            if err:
                return "ERROR: " + err
            return fmt(c.execute(f"SELECT * FROM ({sql}) LIMIT 50"))
        if name == "get_neighbors":
            n = max(1, min(int(args.get("days", 3)), 10))
            cur = c.execute(
                "SELECT price_date, instrument, price_a, price_b, "
                "round((price_a - price_b) / price_b * 100, 3) AS diff_pct, status FROM prices "
                "WHERE instrument = ? AND price_date BETWEEN CAST(? AS DATE) - ? * INTERVAL 1 DAY "
                "AND CAST(? AS DATE) + ? * INTERVAL 1 DAY ORDER BY price_date",
                [args["instrument"], args["date"], n, args["date"], n])
            return fmt(cur)
        return "ERROR: unknown tool"
    except Exception as e:
        return f"ERROR: {str(e)[:200]}"


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def investigate(case, create, c):
    """Run the agent on one break. Returns (result_dict_or_None, tool_text, turns)."""
    q = (f"Investigate this break: instrument {case['instrument']}, date {case['date']}, "
         f"status '{case['status']}', price_a {case['price_a']:.6g}, price_b {case['price_b']:.6g}.")
    messages = [{"role": "user", "content": q}]
    tool_text = []
    for turn in range(1, MAX_TURNS + 1):
        r = create(model=MODEL, max_tokens=2000, system=SYSTEM, tools=TOOLS, messages=messages)
        uses = [b for b in r.content if getattr(b, "type", None) == "tool_use"]
        if not uses:
            text = "".join(b.text for b in r.content if getattr(b, "type", None) == "text")
            res = parse_json(text)
            if res is None or res.get("verdict") not in VERDICTS or not isinstance(res.get("evidence"), list):
                messages.append({"role": "assistant", "content": text or "(empty)"})
                messages.append({"role": "user", "content": "Reply again with ONLY the JSON object, no other text."})
                r2 = create(model=MODEL, max_tokens=2000, system=SYSTEM, messages=messages)
                text2 = "".join(b.text for b in r2.content if getattr(b, "type", None) == "text")
                res2 = parse_json(text2)
                if res2 is not None:
                    res = res2
                else:
                    LAST_RAW[0] = (text or "")[:300] + " ## " + (text2 or "")[:300]
            return res, "\n".join(tool_text), turn
        messages.append({"role": "assistant", "content": r.content})
        results = []
        for u in uses:
            out = run_tool(c, u.name, u.input)
            tool_text.append(out)
            results.append({"type": "tool_result", "tool_use_id": u.id, "content": out})
        messages.append({"role": "user", "content": results})
    messages.append({"role": "user", "content": "Out of turns. Reply now with only the JSON object."})
    r = create(model=MODEL, max_tokens=2000, system=SYSTEM, messages=messages)
    text = "".join(b.text for b in r.content if getattr(b, "type", None) == "text")
    return parse_json(text), "\n".join(tool_text), MAX_TURNS + 1


LAST_RAW = [""]
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}|\b\d{2}-\d{2}\b")
NUM_RE = re.compile(r"-?\d[\d,]*\.?\d*")


def numbers(text):
    out = []
    for m in NUM_RE.findall(DATE_RE.sub(" ", text)):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def grounding(evidence, tool_text):
    """Fraction of numbers quoted in evidence that appear (within rounding) in the tool results."""
    seen = numbers(tool_text)
    seen = seen + [y * 100 for y in seen]  # returns are fractions; quoting them as percent is a unit change
    quoted = [x for e in evidence for x in numbers(str(e))]
    if not quoted:
        return 0, 0, []
    bad = []
    for x in quoted:
        if not any(abs(x - y) <= max(0.0051, 0.0005 * abs(y)) for y in seen):
            bad.append(x)
    return len(quoted) - len(bad), len(quoted), bad


def load_cases(c):
    cur = c.execute("SELECT price_date, instrument, price_a, price_b, status FROM prices "
                    "WHERE status IN ('Major break', 'Date shift (likely)') "
                    "ORDER BY CASE status WHEN 'Major break' THEN 0 ELSE 1 END, price_date, instrument")
    return [dict(zip(["date", "instrument", "price_a", "price_b", "status"], r)) for r in cur.fetchall()]


def main(create=None, limit=None):
    c = con()
    create = create or anthropic.Anthropic(default_headers={"Accept-Encoding": "identity"}).messages.create
    cases = load_cases(c)
    if limit:
        cases = cases[:limit]
    rows = []
    for i, case in enumerate(cases, 1):
        try:
            LAST_RAW[0] = ""
            res, tools, turns = investigate(case, create, c)
        except Exception as e:
            print(f"PROBLEM: case {i} failed: {str(e)[:150]}")
            res, tools, turns = None, "", 0
        ok = isinstance(res, dict) and res.get("verdict") in VERDICTS and isinstance(res.get("evidence"), list)
        g_ok, g_n, g_bad = grounding(res["evidence"], tools) if ok else (0, 0, [])
        rows.append({"date": str(case["date"]), "instrument": case["instrument"], "status": case["status"],
                     "verdict": res.get("verdict") if ok else "FAILED", "confidence": res.get("confidence", "") if ok else "",
                     "evidence": " || ".join(map(str, res["evidence"])) if ok else "",
                     "action": res.get("action", "") if ok else "", "turns": turns,
                     "numbers_quoted": g_n, "numbers_grounded": g_ok, "ungrounded": str(g_bad),
                     "raw_if_failed": "" if ok else LAST_RAW[0]})
        print(f"[{i}/{len(cases)}] {case['instrument']} {case['date']} -> {rows[-1]['verdict']} ({rows[-1]['confidence']})")
    return rows


def write_outputs(rows):
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv("agent_results.csv", index=False)
    done = df[df.verdict != "FAILED"]
    q, g = int(df.numbers_quoted.sum()), int(df.numbers_grounded.sum())
    lines = ["# Reconciliation exceptions memo", "",
             f"Cases investigated: {len(df)} ({int((df.status == 'Major break').sum())} major breaks, "
             f"{int((df.status != 'Major break').sum())} likely date shifts). Failed: {int((df.verdict == 'FAILED').sum())}.",
             f"Numbers quoted in evidence: {q}; found in tool results: {g}"
             + (f" ({100 * g / q:.0f}%)." if q else "."), "", "## Verdicts", ""]
    for v, n in done.verdict.value_counts().items():
        lines.append(f"- {v}: {n}")
    lines += ["", "## Major breaks", ""]
    for _, r in df[df.status == "Major break"].iterrows():
        lines += [f"### {r.instrument} {r.date}: {r.verdict} ({r.confidence} confidence)"]
        lines += [f"- {e.strip()}" for e in str(r.evidence).split("||") if e.strip()]
        lines += [f"- Next step: {r.action}", ""]
    lines += ["## Date shifts by instrument", ""]
    ds = done[done.status != "Major break"]
    for (inst, v), n in ds.groupby(["instrument", "verdict"]).size().items():
        lines.append(f"- {inst}: {n} x {v}")
    open("exceptions_memo.md", "w").write("\n".join(lines) + "\n")
    print(f"\nWrote agent_results.csv and exceptions_memo.md. Grounded numbers: {g}/{q}")


if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    write_outputs(main(limit=limit))
