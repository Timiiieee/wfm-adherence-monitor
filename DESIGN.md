# DESIGN: Intraday Adherence & SLA Monitor

Locked design contract. The independent check lives in `tests/test_adherence.py`.

## Purpose

Once a call center has a schedule (who is supposed to be on the phones, and
when), the next job is intraday management: are agents actually in the activity
they were scheduled for, and is real-time coverage keeping up with the staffing
requirement? This tool measures **schedule adherence** per agent and tracks
**coverage vs requirement** through the day, flagging SLA-risk intervals.

This is the execution-monitoring half of WFM (Project A, the Erlang-C staffing
calculator, is the planning half).

## Inputs (interval-level, 30-min)

- `schedule.csv`: `agent_id, interval, scheduled_state`
- `actual.csv`:   `agent_id, interval, actual_state`
- `requirement.csv`: `interval, required_on_phone` (the staffing plan to hold)

States: `Phone`, `Break`, `Lunch`, `Training`, `Off`.

## Definitions (the contract)

- **Schedule adherence (per agent)** = (intervals where `actual_state == scheduled_state`) / (intervals scheduled to work, i.e. scheduled_state != `Off`). Reported 0..1.
- **Team adherence (pooled)** = (all matching working intervals across agents) / (all scheduled working intervals).
- **Scheduled on phone (per interval)** = count of agents with `scheduled_state == Phone`.
- **Actual on phone (per interval)** = count of agents with `actual_state == Phone`.
- **Coverage (per interval)** = actual_on_phone / required_on_phone.
- **SLA breach (per interval)** = `actual_on_phone < required_on_phone` (understaffed in real time).

## Module boundaries

| Module | Responsibility | Depends on |
|---|---|---|
| `adherence.py` | Pure functions: per-agent adherence, team adherence, per-interval coverage + breach. No I/O. | stdlib only |
| `monitor.py` | CLI: load CSVs, build intraday report, print summary | `adherence`, `csv`, `argparse` |
| `excel_export.py` | Interactive dashboard: adherence table + coverage burn-down chart | `openpyxl` |
| `data/generate_synthetic.py` | Synthetic schedules + actuals + requirement (seeded) | `csv`, `random` |
| `tests/test_adherence.py` | Validates the math against hand-computed fixtures (independent of the module's own aggregation) | stdlib only |

## Function signatures (`adherence.py`)

```
agent_adherence(schedule_rows, actual_rows) -> dict[agent_id -> float]
team_adherence(schedule_rows, actual_rows) -> float
interval_coverage(schedule_rows, actual_rows, requirement) -> list[dict]
    # each: interval, scheduled_on_phone, actual_on_phone, required, coverage, breach
```

## Edge cases

- Agent scheduled entirely `Off`: excluded from adherence (no scheduled working intervals); must not divide by zero.
- `required_on_phone == 0` for an interval: coverage is defined as 1.0 (nothing required, trivially covered); never divide by zero.
- Missing actual record for a scheduled interval: treated as non-adherent (agent was not where scheduled).

## Interactive Excel (`output/adherence_dashboard.xlsx`)

- Per-agent adherence table with conditional formatting (green >= 90%, amber 80-90%, red < 80%).
- Intraday table: interval, required, scheduled on phone, actual on phone, coverage %, breach flag (live formulas).
- **Coverage burn-down chart**: required vs scheduled-on-phone vs actual-on-phone lines across the day. The gap between required and actual is the real-time risk, the same shape as a burn-down.

## Out of scope

No Erlang-C recompute here (requirement is an input, produced by the planning
tool). No pandas. No commercial-WFM-tool claims.
