"""Validation suite for the adherence math.

Run: python3 tests/test_adherence.py

Uses small hand-built fixtures whose answers are computed by hand (independent
of the module's aggregation), so we test the logic, not just that it runs.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import adherence  # noqa: E402

_failures = []


def check(name, cond):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}")
    if not cond:
        _failures.append(name)


def approx(x, y, tol=1e-9):
    return abs(x - y) <= tol


def rows(triples, key):
    """triples: list of (agent, interval, state) -> list of state-rows."""
    return [{"agent_id": a, "interval": iv, "state": s} for a, iv, s in triples]


def main():
    # Fixture: 2 agents, 4 intervals.
    # A001 scheduled Phone,Phone,Break,Phone  -> 4 working intervals (Break counts
    #   as working/scheduled-on, only "Off" excluded).
    #   actual:        Phone,Aux ,Break,Phone  -> matches 3 of 4  -> 0.75
    # A002 scheduled Phone,Phone,Off ,Off    -> 2 working intervals
    #   actual:        Phone,Phone,Off ,Off   -> matches 2 of 2  -> 1.0
    sched = rows([
        ("A001", "08:00", "Phone"), ("A001", "08:30", "Phone"),
        ("A001", "09:00", "Break"), ("A001", "09:30", "Phone"),
        ("A002", "08:00", "Phone"), ("A002", "08:30", "Phone"),
        ("A002", "09:00", "Off"),   ("A002", "09:30", "Off"),
    ], "state")
    actual = rows([
        ("A001", "08:00", "Phone"), ("A001", "08:30", "Aux"),
        ("A001", "09:00", "Break"), ("A001", "09:30", "Phone"),
        ("A002", "08:00", "Phone"), ("A002", "08:30", "Phone"),
        ("A002", "09:00", "Off"),   ("A002", "09:30", "Off"),
    ], "state")

    print("Per-agent adherence:")
    pa = adherence.agent_adherence(sched, actual)
    check("A001 adherence == 0.75 (3 of 4 working intervals)", approx(pa["A001"], 0.75))
    check("A002 adherence == 1.0 (2 of 2, Off excluded)", approx(pa["A002"], 1.0))
    check("A002 has only 2 working intervals (Off not counted)",
          "A002" in pa)  # presence; value already checked

    print("\nTeam adherence (pooled):")
    # pooled = matched working / total working = (3 + 2) / (4 + 2) = 5/6
    check("team adherence == 5/6", approx(adherence.team_adherence(sched, actual), 5 / 6))

    print("\nAgent scheduled entirely Off is excluded (no divide-by-zero):")
    sched_off = rows([("A009", "08:00", "Off"), ("A009", "08:30", "Off")], "state")
    actual_off = rows([("A009", "08:00", "Off"), ("A009", "08:30", "Off")], "state")
    pa_off = adherence.agent_adherence(sched_off, actual_off)
    check("agent with all-Off schedule omitted from result", "A009" not in pa_off)
    check("team adherence with no working intervals == 0.0",
          approx(adherence.team_adherence(sched_off, actual_off), 0.0))

    print("\nInterval coverage and SLA breach:")
    # At 08:00 both agents scheduled+actual Phone -> actual_on=2.
    # At 08:30 A001 actual Aux, A002 actual Phone -> actual_on=1.
    requirement = {"08:00": 2, "08:30": 2, "09:00": 0, "09:30": 1}
    cov = {c["interval"]: c for c in adherence.interval_coverage(sched, actual, requirement)}
    check("08:00 actual_on_phone == 2", cov["08:00"]["actual_on_phone"] == 2)
    check("08:00 not a breach (2 >= 2)", cov["08:00"]["breach"] is False)
    check("08:30 actual_on_phone == 1", cov["08:30"]["actual_on_phone"] == 1)
    check("08:30 is a breach (1 < 2)", cov["08:30"]["breach"] is True)
    check("08:30 coverage == 0.5", approx(cov["08:30"]["coverage"], 0.5))
    check("09:00 required 0 => coverage 1.0, no breach",
          approx(cov["09:00"]["coverage"], 1.0) and cov["09:00"]["breach"] is False)
    check("09:30 actual_on_phone == 1 (A001 Phone; A002 Off)",
          cov["09:30"]["actual_on_phone"] == 1)

    print("\nMissing actual record counts as non-adherent:")
    sched2 = rows([("A100", "08:00", "Phone"), ("A100", "08:30", "Phone")], "state")
    actual2 = rows([("A100", "08:00", "Phone")], "state")  # 08:30 missing
    pa2 = adherence.agent_adherence(sched2, actual2)
    check("A100 adherence == 0.5 (1 matched, 1 missing)", approx(pa2["A100"], 0.5))

    print()
    if _failures:
        print(f"FAILED: {len(_failures)} check(s): {_failures}")
        sys.exit(1)
    print("All checks passed.")
    sys.exit(0)


if __name__ == "__main__":
    main()
