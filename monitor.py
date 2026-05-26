"""Intraday adherence & SLA monitor (CLI).

Loads schedule, actual-activity, and requirement CSVs, then reports:
  - team adherence and the distribution of per-agent adherence
  - an intraday coverage table (required vs scheduled vs actual on phone)
  - SLA-breach intervals (real-time understaffing)

Usage:
    python3 monitor.py --schedule data/schedule.csv \
        --actual data/actual.csv --requirement data/requirement.csv
"""

import argparse
import csv
import sys

import adherence


def _load_state_rows(path, state_col):
    rows = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                "agent_id": r["agent_id"],
                "interval": r["interval"],
                "state": r[state_col],
            })
    return rows


def _load_requirement(path):
    req = {}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            req[r["interval"]] = int(r["required_on_phone"])
    return req


def print_report(schedule_rows, actual_rows, requirement):
    team = adherence.team_adherence(schedule_rows, actual_rows)
    per_agent = adherence.agent_adherence(schedule_rows, actual_rows)
    coverage = adherence.interval_coverage(schedule_rows, actual_rows, requirement)

    print("=== Adherence ===")
    print(f"Team adherence (pooled): {team*100:.1f}%")
    if per_agent:
        vals = sorted(per_agent.values())
        worst = min(per_agent.items(), key=lambda kv: kv[1])
        n_below_90 = sum(1 for v in vals if v < 0.90)
        print(f"Agents measured: {len(per_agent)}")
        print(f"Median agent adherence: {vals[len(vals)//2]*100:.1f}%")
        print(f"Agents below 90%: {n_below_90}")
        print(f"Lowest: {worst[0]} at {worst[1]*100:.1f}%")

    print("\n=== Intraday coverage ===")
    header = (f"{'Interval':>8}  {'Req':>4}  {'Sched':>5}  {'Actual':>6}  "
              f"{'Cov':>6}  {'Status':>7}")
    print(header)
    print("-" * len(header))
    breaches = 0
    for c in coverage:
        status = "BREACH" if c["breach"] else "ok"
        if c["breach"]:
            breaches += 1
        print(f"{c['interval']:>8}  {c['required']:>4}  "
              f"{c['scheduled_on_phone']:>5}  {c['actual_on_phone']:>6}  "
              f"{c['coverage']*100:>5.0f}%  {status:>7}")
    print("-" * len(header))
    print(f"SLA-breach intervals (actual < required): {breaches} of {len(coverage)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--schedule", required=True)
    ap.add_argument("--actual", required=True)
    ap.add_argument("--requirement", required=True)
    args = ap.parse_args()

    try:
        schedule_rows = _load_state_rows(args.schedule, "scheduled_state")
        actual_rows = _load_state_rows(args.actual, "actual_state")
        requirement = _load_requirement(args.requirement)
    except (OSError, KeyError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    print_report(schedule_rows, actual_rows, requirement)


if __name__ == "__main__":
    main()
