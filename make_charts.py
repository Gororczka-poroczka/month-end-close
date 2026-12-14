import os

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import pandas as pd

from bank_rec import bank_reconciliation
from generate_data import ACCOUNTS
from sql_checks import load_database, run_checks

matplotlib.use("Agg")

BLUE = "#257de0"
RED = "#dc3c3d"
GREEN = "#0aac23"
GREY = "#9c9c9c"
TEXT = "#191919"
TEXT_2 = "#666666"

plt.rcParams.update({
    "font.size": 11,
    "axes.edgecolor": "#cccccc",
    "axes.labelcolor": TEXT_2,
    "xtick.color": TEXT_2,
    "ytick.color": TEXT_2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.titlesize": 12,
    "axes.titlelocation": "left",
})


def waterfall(ax, steps, bottom_limit):
    running = 0
    for i, (label, value, kind) in enumerate(steps):
        if kind == "total":
            ax.bar(i, value - bottom_limit, bottom=bottom_limit, color=GREY, width=0.6)
            ax.text(i, value, f"{value:,.2f}", ha="center", va="bottom", color=TEXT, fontsize=10)
            running = value
        else:
            color = BLUE if value > 0 else RED
            ax.bar(i, value, bottom=running, color=color, width=0.6)
            top = max(running, running + value)
            ax.text(i, top, f"{value:+,.2f}", ha="center", va="bottom", color=TEXT, fontsize=10)
            running = running + value
    ax.set_xticks(range(len(steps)), [s[0] for s in steps])


def chart_bridge(statement):
    amounts = dict(zip(statement["line"], statement["amount"]))
    bank_steps = [
        ("Bank\nstatement", amounts["Balance per bank statement"], "total"),
        ("Deposits in\ntransit", amounts["+ Deposits in transit"], "step"),
        ("Outstanding\npayments", amounts["- Outstanding payments"], "step"),
        ("Adjusted\nbank", amounts["= Adjusted bank balance"], "total"),
    ]
    book_steps = [
        ("Books\n(GL 1000)", amounts["Balance per books (GL 1000)"], "total"),
        ("Fee and\ninterest", amounts["+/- Bank items not yet booked"], "step"),
        ("Booking\nerror", amounts["+/- Booking errors"], "step"),
        ("Duplicate\nreversed", amounts["+ Reverse duplicate postings"], "step"),
        ("Adjusted\nbooks", amounts["= Adjusted book balance"], "total"),
    ]
    target = amounts["= Adjusted bank balance"]
    peak = amounts["Balance per bank statement"] + amounts["+ Deposits in transit"]
    low = 72000
    high = peak + 900

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.4), sharey=True,
                                   gridspec_kw={"width_ratios": [4, 5]})
    waterfall(ax1, bank_steps, low)
    waterfall(ax2, book_steps, low)
    for ax in (ax1, ax2):
        ax.axhline(target, color=GREEN, linestyle="--", linewidth=1.2)
        ax.set_ylim(low, high)
        ax.grid(axis="y", alpha=0.25)
    ax1.set_title("Bank side: timing differences")
    ax2.set_title("Book side: errors and missing entries")
    ax1.set_ylabel("PLN (axis starts at 72,000)")
    ax2.text(1.5, target + 500, "both sides meet at the same balance: difference 0.00",
             color=GREEN, ha="center", fontsize=10, fontweight="bold")
    fig.tight_layout()
    fig.savefig("images/bank_rec_bridge.png", dpi=150)
    plt.close(fig)


def chart_matching(lines):
    order = ["DEPOSIT_IN_TRANSIT", "OUTSTANDING_PAYMENT", "AMOUNT_DIFFERENCE",
             "DUPLICATE_IN_BOOKS", "NOT_IN_BOOKS"]
    colors = [BLUE, BLUE, RED, RED, RED]
    counts = lines["status"].value_counts().reindex(order).fillna(0).astype(int)
    matched = lines["status"].isin(["MATCHED", "MATCHED_BY_AMOUNT_DATE"]).sum()

    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.barh(order[::-1], counts.values[::-1], color=colors[::-1], height=0.6)
    for i, value in enumerate(counts.values[::-1]):
        ax.text(value, i, f" {value}", va="center", color=TEXT)
    ax.set_xticks([0, 1, 2, 3])
    ax.set_xlim(0, 3)
    ax.set_title(f"Reconciling items  ({matched} other lines matched automatically)")
    ax.set_xlabel("number of lines")
    fig.legend(handles=[Patch(color=BLUE, label="timing: fixes itself next month"),
                        Patch(color=RED, label="needs a journal entry")],
               frameon=False, loc="lower right", ncol=2)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig("images/matching.png", dpi=150)
    plt.close(fig)


def chart_checks(checks):
    tb = checks["trial_balance"]
    difference = round(tb["total_debit"].sum() - tb["total_credit"].sum(), 2)
    rows = [("Trial balance (debits = credits)", 0 if difference == 0 else 1,
             f"difference {difference:,.2f}")]
    details = {
        "unbalanced_journals": "journal entry where debit is not equal to credit",
        "duplicate_supplier_invoices": "same supplier invoice booked twice",
        "weekend_manual_postings": "manual entry posted on a weekend",
        "suspense_balance": "money left on the suspense account",
        "out_of_period": "entry dated in the next month",
    }
    for name, text in details.items():
        rows.append((name.replace("_", " ").capitalize(), len(checks[name]), text))

    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.axis("off")
    ax.set_title("SQL control checks on the general ledger")
    for i, (name, issues, text) in enumerate(rows):
        y = len(rows) - i
        if issues == 0:
            ax.text(0, y, " OK ", color="white", fontweight="bold", va="center",
                    bbox={"boxstyle": "round,pad=0.3", "facecolor": GREEN, "edgecolor": GREEN})
        else:
            ax.text(0, y, f"{issues} ISSUE", color="white", fontweight="bold", va="center",
                    bbox={"boxstyle": "round,pad=0.3", "facecolor": RED, "edgecolor": RED})
        ax.text(0.13, y, name, color=TEXT, va="center")
        ax.text(0.46, y, text, color=TEXT_2, va="center", fontsize=10)
    ax.set_ylim(0.3, len(rows) + 0.7)
    ax.set_xlim(0, 0.95)
    fig.tight_layout()
    fig.savefig("images/sql_checks.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs("images", exist_ok=True)
    gl = pd.read_csv("data/general_ledger.csv", parse_dates=["date"])
    bank = pd.read_csv("data/bank_statement.csv", parse_dates=["date"])
    lines, statement, adjustments, reconciled = bank_reconciliation(gl, bank, pd.Timestamp("2026-11-30"))
    checks = run_checks(load_database(gl, ACCOUNTS), pd.Timestamp("2026-11-01"), pd.Timestamp("2026-11-30"))
    chart_bridge(statement)
    chart_matching(lines)
    chart_checks(checks)
    print("Charts saved to images/")
