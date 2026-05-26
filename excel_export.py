"""Build an interactive adherence dashboard (output/adherence_dashboard.xlsx).

Two sheets:
  - "Data": the raw schedule + actual activity per agent/interval, with two
    live helper columns (working, adherent).
  - "Dashboard": adherence and coverage computed from the Data sheet via live
    COUNTIFS / SUMIFS formulas, so editing any scheduled/actual state on the
    Data sheet updates the whole dashboard. Includes per-agent adherence with
    red/amber/green conditional formatting and a coverage chart
    (required vs scheduled vs actual on phone) across the day.

Usage:
    python3 excel_export.py
"""

import csv
import os
import sys

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.workbook.properties import CalcProperties

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

HEAD_FONT = Font(bold=True)
HEAD_FILL = PatternFill("solid", fgColor="D9D9D9")
GREEN = PatternFill("solid", fgColor="C6EFCE")
AMBER = PatternFill("solid", fgColor="FFEB9C")
RED = PatternFill("solid", fgColor="FFC7CE")


def _read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def build(path):
    schedule = _read(os.path.join(DATA, "schedule.csv"))
    actual = _read(os.path.join(DATA, "actual.csv"))
    requirement = _read(os.path.join(DATA, "requirement.csv"))

    # Merge schedule + actual on (agent, interval).
    actual_by_key = {(r["agent_id"], r["interval"]): r["actual_state"] for r in actual}
    merged = []
    for r in schedule:
        key = (r["agent_id"], r["interval"])
        merged.append({
            "agent_id": r["agent_id"],
            "interval": r["interval"],
            "scheduled_state": r["scheduled_state"],
            "actual_state": actual_by_key.get(key, ""),
        })

    agents = sorted({r["agent_id"] for r in merged})
    intervals = [r["interval"] for r in requirement]
    req_by_interval = {r["interval"]: int(r["required_on_phone"]) for r in requirement}

    wb = Workbook()
    wb.calculation = CalcProperties(fullCalcOnLoad=True)

    # ---------------- Data sheet ----------------
    ds = wb.active
    ds.title = "Data"
    headers = ["agent_id", "interval", "scheduled_state", "actual_state",
               "working", "adherent"]
    for j, h in enumerate(headers, start=1):
        c = ds.cell(row=1, column=j, value=h)
        c.font = HEAD_FONT
        c.fill = HEAD_FILL
    for i, r in enumerate(merged, start=2):
        ds.cell(row=i, column=1, value=r["agent_id"])
        ds.cell(row=i, column=2, value=r["interval"])
        ds.cell(row=i, column=3, value=r["scheduled_state"])
        ds.cell(row=i, column=4, value=r["actual_state"])
        # working = scheduled is a rostered (non-Off) interval
        ds.cell(row=i, column=5, value=f'=IF(C{i}<>"Off",1,0)')
        # adherent = working AND actual matches scheduled
        ds.cell(row=i, column=6, value=f'=IF(AND(C{i}<>"Off",C{i}=D{i}),1,0)')
    last = len(merged) + 1
    A = f"Data!$A$2:$A${last}"
    B = f"Data!$B$2:$B${last}"
    C = f"Data!$C$2:$C${last}"
    D = f"Data!$D$2:$D${last}"
    E = f"Data!$E$2:$E${last}"
    F = f"Data!$F$2:$F${last}"
    for col in ("A", "B", "C", "D"):
        ds.column_dimensions[col].width = 14

    # ---------------- Dashboard sheet ----------------
    dash = wb.create_sheet("Dashboard")
    dash["A1"] = "Intraday Adherence & SLA Monitor"
    dash["A1"].font = Font(size=14, bold=True)
    dash["A2"] = ("Edit any state on the Data sheet and this dashboard "
                  "recalculates.")
    dash["A2"].font = Font(italic=True, color="666666")

    dash["A4"] = "Team adherence (pooled)"
    dash["B4"] = f"=SUM({F})/SUM({E})"
    dash["B4"].number_format = "0.0%"
    dash["B4"].font = Font(bold=True)

    # Intraday coverage table
    head_row = 6
    cov_headers = ["Interval", "Required", "Scheduled on phone",
                   "Actual on phone", "Coverage", "Status"]
    for j, h in enumerate(cov_headers, start=1):
        c = dash.cell(row=head_row, column=j, value=h)
        c.font = HEAD_FONT
        c.fill = HEAD_FILL
        c.alignment = Alignment(horizontal="center")
    first_cov = head_row + 1
    for k, iv in enumerate(intervals):
        r = first_cov + k
        dash.cell(row=r, column=1, value=iv)
        dash.cell(row=r, column=2, value=req_by_interval[iv])
        # scheduled on phone for this interval
        dash.cell(row=r, column=3,
                  value=f'=COUNTIFS({C},"Phone",{B},A{r})')
        # actual on phone for this interval
        dash.cell(row=r, column=4,
                  value=f'=COUNTIFS({D},"Phone",{B},A{r})')
        # coverage = actual / required (guard required = 0)
        dash.cell(row=r, column=5, value=f'=IF(B{r}=0,1,D{r}/B{r})')
        dash.cell(row=r, column=5).number_format = "0%"
        # status
        dash.cell(row=r, column=6, value=f'=IF(D{r}<B{r},"BREACH","ok")')
    last_cov = first_cov + len(intervals) - 1

    # Coverage chart: required / scheduled / actual across the day
    chart = LineChart()
    chart.title = "Intraday coverage: required vs scheduled vs actual on phone"
    chart.x_axis.title = "Interval"
    chart.y_axis.title = "Agents on phone"
    chart.height = 9
    chart.width = 22
    data_ref = Reference(dash, min_col=2, max_col=4, min_row=head_row, max_row=last_cov)
    cats = Reference(dash, min_col=1, min_row=first_cov, max_row=last_cov)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats)
    dash.add_chart(chart, "H6")

    # Per-agent adherence table (to the right of the coverage table)
    pa_head = head_row
    dash.cell(row=pa_head, column=29, value="Agent")  # col AC
    dash.cell(row=pa_head, column=30, value="Adherence")
    dash.cell(row=pa_head, column=29).font = HEAD_FONT
    dash.cell(row=pa_head, column=30).font = HEAD_FONT
    dash.cell(row=pa_head, column=29).fill = HEAD_FILL
    dash.cell(row=pa_head, column=30).fill = HEAD_FILL
    first_pa = pa_head + 1
    for k, agent in enumerate(agents):
        r = first_pa + k
        dash.cell(row=r, column=29, value=agent)
        # adherence = adherent intervals / working intervals for this agent
        dash.cell(row=r, column=30,
                  value=f'=IF(SUMIFS({E},{A},AC{r})=0,"n/a",'
                        f'SUMIFS({F},{A},AC{r})/SUMIFS({E},{A},AC{r}))')
        dash.cell(row=r, column=30).number_format = "0.0%"
    last_pa = first_pa + len(agents) - 1

    # Conditional formatting on the adherence column: green/amber/red
    pa_range = f"AD{first_pa}:AD{last_pa}"
    dash.conditional_formatting.add(
        pa_range, CellIsRule(operator="greaterThanOrEqual", formula=["0.9"], fill=GREEN))
    dash.conditional_formatting.add(
        pa_range, CellIsRule(operator="between", formula=["0.8", "0.9"], fill=AMBER))
    dash.conditional_formatting.add(
        pa_range, CellIsRule(operator="lessThan", formula=["0.8"], fill=RED))

    widths = {"A": 10, "B": 10, "C": 18, "D": 16, "E": 10, "F": 9}
    for col, w in widths.items():
        dash.column_dimensions[col].width = w
    dash.column_dimensions["AC"].width = 10
    dash.column_dimensions["AD"].width = 11

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    print(f"Wrote interactive dashboard to {path}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        HERE, "output", "adherence_dashboard.xlsx")
    build(out)
