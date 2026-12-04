# AI Reconciliation Agent

An LLM agent that investigates price reconciliation breaks the way an analyst would: it queries the data, looks at neighbouring days and other instruments, then writes a verdict, evidence and a next step. A grounding check then verifies that the numbers it quotes came from its own query results.

Part of a connected set of projects on Yahoo Finance vs FRED price reconciliation: [price-reconciliation-control](https://github.com/gopi4u715-cyber/price-reconciliation-control), [sql-data-quality-checks](https://github.com/gopi4u715-cyber/sql-data-quality-checks), [ai-break-triage](https://github.com/gopi4u715-cyber/ai-break-triage).

## What it does

For each of 45 breaks (5 major breaks and 40 likely date shifts), the agent uses two read-only tools:

- `run_sql`: one guarded DuckDB SELECT (single statement, SELECT/WITH only, forbidden-keyword check, read-only database, 50-row cap)
- `get_neighbors`: prices for an instrument within N days of a date, with the percent gap between sources

It then returns JSON: verdict (`timing_difference`, `source_error_suspected`, `both_sources_agree_on_move`, `unclear`), confidence, 2 to 4 evidence lines, and one next step for a human. `exceptions_memo.md` is the readable output.

## Results (45 cases, one run)

| Verdict | Cases |
|---|---|
| timing_difference | 25 |
| unclear | 16 |
| both_sources_agree_on_move | 2 |
| source_error_suspected | 2 |

- All 45 cases returned a valid verdict. Confidence was low for 24 and medium for 21; none was high.
- **Major breaks:** 3 timing differences, 1 "both sources agree on the move", and the VIX break on 2026-02-06 flagged as a suspected source error (Yahoo 20.37 vs FRED 17.76, while the two sources match exactly on neighbouring days).
- **Grounding:** 615 of 637 numbers quoted in the evidence (97%) appear in the tool results. The other 22 were not found in the tool output; I have not checked them one by one, but they look like values the model derived or rounded, or date fragments. They are listed per case in `agent_results.csv`.

## What this does not show

- **There is no ground truth.** "timing_difference" is a hypothesis. The agent cannot see when each source takes its price, so it recommends checking that. Grounding means the numbers are real, not that the conclusion is right.
- **Verdicts on unclear cases are not stable.** My first run, with different settings (see below), agreed with this run on only 13 of the 26 cases that succeeded in both. The 5 major breaks were steadier (3 of the 4 comparable ones agreed, and the fifth failed in the first run). Treat the verdicts as a first pass for an analyst, not a decision.
- It is one run on one dataset, and the 45 cases are almost all FX pairs (plus one VIX and one US 10Y).

## Changes after the first run

The first run failed on 19 of 45 cases (final answers were cut off), and grounding scored 477/650 (73%). I then:

1. raised the response length limit, capped each evidence line at about 30 words, and added one retry on a bad reply;
2. fixed the grounding checker, which was reading short dates like `04-10` as numbers, and made it accept a return quoted as a percentage (for example -1.34% for -0.0134).

The checker change was made after seeing the results, so the 97% figure is not a pre-registered test. The fabrication test below passes both before and after the change.

## Testing the harness

`test_agent.py` uses scripted stand-in models, with no API calls: an honest one passes the grounding check, and one that invents a number (41.3) is caught. It also confirms that `DROP TABLE` and multi-statement queries are blocked.

## Run it

```
pip install duckdb anthropic pandas
export ANTHROPIC_API_KEY=...   # your own key
python test_agent.py           # no API calls
python agent.py                # all 45 cases
python agent.py 5              # just the 5 major breaks
```

It reads `dq.duckdb`, the database from the SQL data quality project, and writes `agent_results.csv` and `exceptions_memo.md`. A full run makes roughly 100 model calls.
