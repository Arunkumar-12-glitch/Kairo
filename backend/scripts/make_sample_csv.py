"""Write data/samples/online_store.csv: three weeks of hourly metrics for an online store.

This is the sample people can try in "Use your own data" when they have no export of their own. It
is generated, and says so, from a hidden cause-and-effect model with one real incident in it: about
a day after the replay starts, the payment provider starts failing. Kairo is told none of this; it
has to propose the links from the data and trace the drop once people confirm them.

    uv run python scripts/make_sample_csv.py
"""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path

from kairo.adapters.simulator import Fault, NodeSpec, Simulator

ROWS = 504            # 21 days of hours
FAULT_AT = 380        # 28 hours after the 70% history cut (row 352)
OUT = Path(__file__).resolve().parents[2] / "data" / "samples" / "online_store.csv"

COLUMNS = {           # column header -> node id
    "Ad spend ($)": "ad",
    "Site visits": "visits",
    "Signups": "signups",
    "Payment errors": "pay_err",
    "Checkout success (%)": "checkout",
    "Paid orders": "orders",
    "Revenue ($)": "revenue",
    "Support chats": "chats",
}


def main() -> None:
    nodes = [
        NodeSpec("ad", 900, 35, 140),
        NodeSpec("visits", 3000, 70, 600, [("ad", 1.5, 2)]),
        NodeSpec("signups", 60, 2.0, 0, [("visits", 0.02, 1)]),
        NodeSpec("pay_err", 4, 0.4),
        NodeSpec("checkout", 97, 0.4, 0, [("pay_err", -1.5, 1)]),
        NodeSpec("orders", 120, 3, 0, [("signups", 0.6, 2), ("checkout", 4.0, 1)]),
        NodeSpec("revenue", 6000, 80, 0, [("orders", 50, 1)]),
        NodeSpec("chats", 20, 1.2, 0, [("pay_err", 3.0, 2)]),
    ]
    sim = Simulator(nodes, period=24, horizon=ROWS, seed=11)
    sim.inject(Fault("pay_err", 10, FAULT_AT))
    s = sim.series()
    start = datetime(2026, 9, 1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Hour", *COLUMNS, "Notes"])
        for t in range(ROWS):
            row = [(start + timedelta(hours=t)).strftime("%Y-%m-%d %H:%M")]
            for node in COLUMNS.values():
                v = float(s[node][t])
                row.append(f"{v:.2f}" if node in ("checkout", "pay_err") else f"{v:.0f}")
            row.append("generated sample" if t == 0 else "")
            w.writerow(row)
    print(f"wrote {OUT} ({ROWS} rows)")


if __name__ == "__main__":
    main()
