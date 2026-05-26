"""Generate synthetic schedule, actual-activity, and requirement data.

Adherence data is internal to a contact center and not publicly available, so
this generator builds a realistic team-day: agents on staggered shifts with
breaks and lunches, an actual-activity log that mostly follows the schedule but
slips some of the time (late returns from break, unscheduled aux, etc.), and a
per-interval on-phone requirement shaped like a normal call day.

Outputs (30-min intervals, 08:00-19:30):
    schedule.csv      agent_id, interval, scheduled_state
    actual.csv        agent_id, interval, actual_state
    requirement.csv   interval, required_on_phone

Usage:
    python3 data/generate_synthetic.py
"""

import csv
import os
import random

SEED = 7
N_AGENTS = 40
INTERVAL_MINUTES = 30
DAY_START_HOUR = 8
DAY_END_HOUR = 20
SLIP_RATE = 0.12   # probability an agent deviates from schedule in a working interval

STATES_OFF = "Off"
PHONE = "Phone"
BREAK = "Break"
LUNCH = "Lunch"
TRAINING = "Training"
NON_PHONE_DRIFT = [BREAK, TRAINING, "Aux"]  # where agents drift when not adherent

# The on-phone requirement is derived from the schedule the team actually
# builds (you schedule TO the requirement, with a planned buffer), so the plan
# covers the requirement and real-time breaches come only from adherence
# slippage. required = REQUIREMENT_RATIO * scheduled_on_phone.
REQUIREMENT_RATIO = 0.80


def _intervals():
    out = []
    n = (DAY_END_HOUR - DAY_START_HOUR) * (60 // INTERVAL_MINUTES)
    for i in range(n):
        minutes = DAY_START_HOUR * 60 + i * INTERVAL_MINUTES
        hh, mm = divmod(minutes, 60)
        out.append(f"{hh:02d}:{mm:02d}")
    return out


def _build_agent_schedule(rng, intervals, shift_start_idx, shift_len):
    """Return scheduled_state per interval for one agent."""
    sched = {iv: STATES_OFF for iv in intervals}
    work = intervals[shift_start_idx:shift_start_idx + shift_len]
    for k, iv in enumerate(work):
        sched[iv] = PHONE
    # Lunch near the middle of the shift (one interval), breaks at ~1/4 and ~3/4.
    if len(work) >= 4:
        sched[work[len(work) // 2]] = LUNCH
        sched[work[max(1, len(work) // 4)]] = BREAK
        sched[work[min(len(work) - 1, (3 * len(work)) // 4)]] = BREAK
    return sched


def generate(out_dir):
    rng = random.Random(SEED)
    intervals = _intervals()

    schedule_rows = []
    actual_rows = []
    scheduled_on_phone = {iv: 0 for iv in intervals}

    for a in range(1, N_AGENTS + 1):
        agent = f"A{a:03d}"
        # Staggered shifts across the day; everyone works ~8 intervals (4h block
        # here for a compact demo), starting between 08:00 and mid-afternoon.
        shift_len = rng.choice([7, 8, 8, 9])
        latest_start = len(intervals) - shift_len
        shift_start = rng.randint(0, max(0, latest_start))
        sched = _build_agent_schedule(rng, intervals, shift_start, shift_len)

        for iv in intervals:
            s = sched[iv]
            schedule_rows.append({"agent_id": agent, "interval": iv, "scheduled_state": s})
            if s == PHONE:
                scheduled_on_phone[iv] += 1
            # Build the actual state.
            if s == STATES_OFF:
                actual = STATES_OFF
            elif rng.random() < SLIP_RATE:
                # Agent slipped: if scheduled Phone, drift off-phone; if scheduled
                # off-phone (break/lunch), occasionally come back to phone late/early.
                if s == PHONE:
                    actual = rng.choice(NON_PHONE_DRIFT)
                else:
                    actual = rng.choice([PHONE, s])  # sometimes adherent anyway
            else:
                actual = s
            actual_rows.append({"agent_id": agent, "interval": iv, "actual_state": actual})

    os.makedirs(out_dir, exist_ok=True)

    with open(os.path.join(out_dir, "schedule.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["agent_id", "interval", "scheduled_state"])
        w.writeheader()
        w.writerows(schedule_rows)

    with open(os.path.join(out_dir, "actual.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["agent_id", "interval", "actual_state"])
        w.writeheader()
        w.writerows(actual_rows)

    with open(os.path.join(out_dir, "requirement.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["interval", "required_on_phone"])
        for iv in intervals:
            # Requirement sits just below the scheduled plan; intervals with no
            # one scheduled on phone require 0.
            req = round(REQUIREMENT_RATIO * scheduled_on_phone[iv])
            w.writerow([iv, req])

    print(f"Wrote schedule.csv, actual.csv, requirement.csv "
          f"({N_AGENTS} agents x {len(intervals)} intervals) to {out_dir}")


if __name__ == "__main__":
    generate(os.path.dirname(os.path.abspath(__file__)))
