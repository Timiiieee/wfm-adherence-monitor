# Intraday Adherence & SLA Monitor

A workforce-management tool for the execution side of a contact center: once a
schedule exists, are agents actually in the activity they were scheduled for,
and is real-time coverage keeping up with the staffing requirement? It measures
**schedule adherence** per agent and tracks **coverage vs requirement** through
the day, flagging intervals at SLA risk.

This is the companion to a staffing calculator (the planning side). Planning
decides how many agents you need; this tool watches whether the plan is being
executed.

## What it does

- **Schedule adherence** per agent and pooled across the team: the share of
  scheduled working time an agent was actually in the scheduled activity.
- **Intraday coverage**: for every interval, how many agents were required on
  the phones, how many were scheduled, and how many were actually there.
- **SLA-breach detection**: flags intervals where actual on-phone staffing fell
  below the requirement (the real-time understaffing that puts service level at
  risk).
- **Interactive Excel dashboard** with red/amber/green adherence formatting and
  a coverage chart, driven by live formulas off the raw data.

## Concepts

**Schedule adherence** = (intervals where the agent's actual activity matched
the scheduled activity) / (intervals the agent was scheduled to work). It is the
core fairness-and-accuracy metric of intraday WFM: high adherence means the plan
you built is the plan being run.

**Coverage** = actual on-phone agents / required on-phone agents for an interval.

**SLA breach** = actual on-phone < required. Even a well-built schedule misses
service targets if agents drift off-plan (late returns from break, unscheduled
aux), so adherence and coverage are watched in real time, not just after the
fact.

The point of the tool: separate a *planning* gap (schedule below requirement)
from an *execution* gap (actual below schedule). Here the schedule covers the
requirement, so every breach is an execution gap, which is exactly what an
intraday analyst escalates.

## Install

```bash
pip install -r requirements.txt   # only dependency: openpyxl
```

Requires Python 3.8+.

## Usage

```bash
# 1. Generate a synthetic team-day (schedules, actuals, requirement)
python3 data/generate_synthetic.py

# 2. Run the intraday report
python3 monitor.py --schedule data/schedule.csv \
    --actual data/actual.csv --requirement data/requirement.csv

# 3. Build the interactive Excel dashboard
python3 excel_export.py
# -> open output/adherence_dashboard.xlsx
```

## Interactive dashboard

`output/adherence_dashboard.xlsx` has a **Data** sheet (raw schedule + actual,
with live helper columns) and a **Dashboard** sheet that computes everything
from the Data sheet using live `COUNTIFS` / `SUMIFS` formulas. Edit any state on
the Data sheet and the team adherence, per-agent adherence (with red/amber/green
formatting), coverage table, and coverage chart all recalculate. No Python
required to use it.

## Sample output

```
=== Adherence ===
Team adherence (pooled): 89.0%
Agents measured: 40
Median agent adherence: 88.9%
Agents below 90%: 25

=== Intraday coverage ===
Interval   Req  Sched  Actual     Cov   Status
   10:00     8     10       7     88%   BREACH
   16:30     4      5       3     75%   BREACH
SLA-breach intervals (actual < required): 2 of 24
```

## Data

Adherence data is internal to a contact center and not publicly available, so
`data/generate_synthetic.py` builds a realistic seeded team-day: 40 agents on
staggered shifts with breaks and lunches, an actual-activity log that mostly
follows the schedule but slips ~12% of the time, and a per-interval on-phone
requirement derived from the schedule (you staff to the plan, so breaches come
from execution slippage, not under-scheduling).

## Testing

```bash
python3 tests/test_adherence.py
```

The suite validates the adherence and coverage math against small hand-computed
fixtures (answers worked out by hand, independent of the module's own
aggregation), and covers edge cases: agents scheduled entirely off, intervals
with zero requirement, and missing actual records counting as non-adherent.

## Project structure

```
adherence.py               core math (pure functions, no I/O)
monitor.py                 CLI: data -> intraday report
excel_export.py            builds the interactive dashboard
data/generate_synthetic.py synthetic schedule/actual/requirement generator
tests/test_adherence.py    validation suite
DESIGN.md                  design contract + definitions
```
