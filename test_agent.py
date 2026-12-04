"""Tests the harness with scripted stand-in models (no API calls)."""
import types, json
import agent

def blk(**k): return types.SimpleNamespace(**k)

def make(final_evidence):
    state = {"n": 0}
    def create(**kw):
        state["n"] += 1
        if state["n"] % 2 == 1:
            return types.SimpleNamespace(content=[blk(type="tool_use", id=f"t{state['n']}", name="get_neighbors",
                input={"instrument": "VIX", "date": "2026-02-06", "days": 3})])
        return types.SimpleNamespace(content=[blk(type="text", text=json.dumps(
            {"verdict": "timing_difference", "confidence": "medium", "evidence": final_evidence, "action": "check"}))])
    return create

c = agent.con()
case = {"instrument": "VIX", "date": "2026-02-06", "status": "Major break", "price_a": 20.37, "price_b": 17.76}
res, tools, turns = agent.investigate(case, make(["Yahoo 20.37 vs FRED 17.76"]), c)
print("honest stub:", agent.grounding(res["evidence"], tools), "turns", turns)
res, tools, turns = agent.investigate(case, make(["Yahoo 20.37 vs FRED 17.76", "FRED fell 41.3 points"]), c)
print("fabricating stub:", agent.grounding(res["evidence"], tools))
print(agent.run_tool(c, "run_sql", {"query": "DROP TABLE prices"}))
print(agent.run_tool(c, "run_sql", {"query": "select 1; select 2"}))
print(agent.run_tool(c, "run_sql", {"query": "select count(*) from prices"}))
print(len(agent.load_cases(c)), "cases")
