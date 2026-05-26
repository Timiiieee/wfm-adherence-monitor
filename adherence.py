"""Intraday adherence and coverage math.

Pure functions, no I/O. A "row" is a dict with keys: agent_id, interval,
state (the caller maps scheduled_state / actual_state into `state`).

Definitions are documented in DESIGN.md.
"""

WORKING_EXCLUDED = "Off"   # scheduled state that means "not rostered this interval"
ON_PHONE = "Phone"


def _index_by_agent_interval(rows):
    """Map (agent_id, interval) -> state for fast lookup."""
    out = {}
    for r in rows:
        out[(r["agent_id"], r["interval"])] = r["state"]
    return out


def agent_adherence(schedule_rows, actual_rows):
    """Per-agent schedule adherence in [0, 1].

    Adherence = matching working intervals / scheduled working intervals,
    where a working interval is any scheduled_state != "Off". An agent with no
    scheduled working intervals is omitted from the result (not 0, not error).
    """
    actual = _index_by_agent_interval(actual_rows)
    scheduled_working = {}   # agent -> count of working intervals
    matched = {}             # agent -> count of adherent intervals
    for r in schedule_rows:
        sched_state = r["state"]
        if sched_state == WORKING_EXCLUDED:
            continue
        agent = r["agent_id"]
        scheduled_working[agent] = scheduled_working.get(agent, 0) + 1
        actual_state = actual.get((agent, r["interval"]))
        if actual_state == sched_state:
            matched[agent] = matched.get(agent, 0) + 1
    return {
        agent: matched.get(agent, 0) / n
        for agent, n in scheduled_working.items()
    }


def team_adherence(schedule_rows, actual_rows):
    """Pooled team adherence: total matched working intervals / total scheduled.

    Returns 0.0 if there are no scheduled working intervals.
    """
    actual = _index_by_agent_interval(actual_rows)
    total = 0
    matched = 0
    for r in schedule_rows:
        if r["state"] == WORKING_EXCLUDED:
            continue
        total += 1
        if actual.get((r["agent_id"], r["interval"])) == r["state"]:
            matched += 1
    return matched / total if total else 0.0


def interval_coverage(schedule_rows, actual_rows, requirement):
    """Per-interval coverage and SLA-breach status.

    `requirement` is a dict interval -> required_on_phone.
    Returns a list of dicts (sorted by interval):
        interval, scheduled_on_phone, actual_on_phone, required, coverage, breach
    Coverage is actual_on_phone / required; defined as 1.0 when required == 0.
    Breach is True when actual_on_phone < required.
    """
    intervals = sorted(requirement.keys())
    sched_on = {iv: 0 for iv in intervals}
    act_on = {iv: 0 for iv in intervals}

    for r in schedule_rows:
        if r["state"] == ON_PHONE and r["interval"] in sched_on:
            sched_on[r["interval"]] += 1
    for r in actual_rows:
        if r["state"] == ON_PHONE and r["interval"] in act_on:
            act_on[r["interval"]] += 1

    report = []
    for iv in intervals:
        req = requirement[iv]
        actual_on = act_on[iv]
        coverage = 1.0 if req == 0 else actual_on / req
        report.append({
            "interval": iv,
            "scheduled_on_phone": sched_on[iv],
            "actual_on_phone": actual_on,
            "required": req,
            "coverage": coverage,
            "breach": actual_on < req,
        })
    return report
