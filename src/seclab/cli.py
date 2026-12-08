"""One-command run:  python -m seclab.cli --seed 42 --out output
Produces report.md, tranche_metrics.csv, pool_cashflows.csv and PNG charts."""
from __future__ import annotations
import argparse, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .tape import generate_tape
from .simulation import simulate_pool
from .waterfall import run_waterfall, DEFAULT_TRANCHES
from .pricing import price_tranche

SCENARIOS = [("base", 1.0), ("stress_1.5x", 1.5), ("stress_2.5x", 2.5)]

def run(seed=42, n_loans=2000, out="output"):
    os.makedirs(out, exist_ok=True)
    tape = generate_tape(n_loans=n_loans, seed=seed)
    tape.to_csv(os.path.join(out, "loan_tape.csv"), index=False)
    pool0 = float(tape["balance"].sum())
    all_metrics, base_cf, base_wf = [], None, None
    for label, mult in SCENARIOS:
        cf = simulate_pool(tape, seed=seed, pd_multiplier=mult)
        wf = run_waterfall(cf, pool0)
        if label == "base":
            base_cf, base_wf = cf, wf
        for t in DEFAULT_TRANCHES:
            m = price_tranche(t.name, wf.initial_balances[t.name],
                              wf.tranche_interest[t.name], wf.tranche_principal[t.name],
                              discount_pct=t.coupon_pct)
            all_metrics.append(dict(scenario=label, tranche=t.name, initial=round(m.initial, 2),
                principal_repaid=round(m.principal_repaid, 2), interest_paid=round(m.interest_paid, 2),
                expected_loss_pct=round(m.expected_loss_pct, 3), wal_years=round(m.wal_years, 3),
                yield_pct=(round(m.yield_pct, 3) if m.yield_pct is not None else None),
                price_pct_at_coupon=round(m.price_pct, 3),
                trigger_breach_months=int(wf.trigger_breach.sum()), pdl=round(wf.pdl[t.name], 2)))
    metrics = pd.DataFrame(all_metrics)
    metrics.to_csv(os.path.join(out, "tranche_metrics.csv"), index=False)
    pd.DataFrame(dict(month=base_cf.months, beginning_balance=base_cf.beginning_balance,
        interest=base_cf.interest, scheduled_principal=base_cf.scheduled_principal,
        prepayment=base_cf.prepayment, recovery=base_cf.recovery,
        defaults_balance=base_cf.defaults_balance, ending_balance=base_cf.ending_balance)
        ).to_csv(os.path.join(out, "pool_cashflows.csv"), index=False)
    # charts
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(base_cf.months, base_cf.beginning_balance / 1e7, label="Pool balance (₹ cr)")
    for k, v in base_wf.tranche_balance.items():
        ax.plot(base_wf.months, v / 1e7, label=f"{k} tranche")
    ax.set_xlabel("Month"); ax.set_ylabel("₹ crore"); ax.legend(); ax.set_title("Pool & tranche balances — base case")
    fig.tight_layout(); fig.savefig(os.path.join(out, "balances.png"), dpi=130); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4))
    piv = metrics.pivot(index="tranche", columns="scenario", values="expected_loss_pct").reindex(["senior", "mezz", "junior"])
    piv.plot(kind="bar", ax=ax); ax.set_ylabel("Expected loss (% of tranche principal)")
    ax.set_title("Tranche expected loss by rating-style stress scenario"); fig.tight_layout()
    fig.savefig(os.path.join(out, "stress_losses.png"), dpi=130); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(base_cf.months, base_cf.interest / 1e7, label="Interest")
    ax.bar(base_cf.months, base_cf.principal / 1e7, bottom=base_cf.interest / 1e7, label="Principal (sched+prepay+recovery)")
    ax.set_xlabel("Month"); ax.set_ylabel("₹ crore"); ax.legend(); ax.set_title("Pool collections — base case")
    fig.tight_layout(); fig.savefig(os.path.join(out, "collections.png"), dpi=130); plt.close(fig)
    b = metrics[metrics.scenario == "base"].set_index("tranche")
    s25 = metrics[metrics.scenario == "stress_2.5x"].set_index("tranche")
    report = f"""# Securitisation Lab India — Run Report (seed={seed})

Pool: {len(tape):,} synthetic loans · initial balance ₹{pool0/1e7:,.2f} crore ·
weighted-avg rate {np.average(tape.annual_rate_pct, weights=tape.balance):.2f}% ·
weighted-avg annual PD {np.average(tape.annual_pd, weights=tape.balance)*100:.2f}%

## Base case
| Tranche | Initial (₹ cr) | Principal repaid (₹ cr) | Interest (₹ cr) | Expected loss % | WAL (yrs) | Yield % |
|---|---|---|---|---|---|---|
"""
    for name in ["senior", "mezz", "junior"]:
        r = b.loc[name]
        report += f"| {name} | {r.initial/1e7:,.2f} | {r.principal_repaid/1e7:,.2f} | {r.interest_paid/1e7:,.2f} | {r.expected_loss_pct:.2f} | {r.wal_years:.2f} | {r.yield_pct} |\n"
    report += f"""
Trigger-breach months (base): {int(base_wf.trigger_breach.sum())} of {len(base_wf.months)}.
Residual (excess spread to junior holder), base: ₹{base_wf.residual.sum()/1e7:,.2f} crore.

## Stress 2.5x defaults
| Tranche | Expected loss % | WAL (yrs) | Yield % |
|---|---|---|---|
"""
    for name in ["senior", "mezz", "junior"]:
        r = s25.loc[name]
        report += f"| {name} | {r.expected_loss_pct:.2f} | {r.wal_years:.2f} | {r.yield_pct} |\n"
    report += "\nSee tranche_metrics.csv for the full 1.5x table, pool_cashflows.csv for monthly collections, and the PNG charts in this folder.\n"
    with open(os.path.join(out, "report.md"), "w") as f:
        f.write(report)
    return metrics, report

def main():
    ap = argparse.ArgumentParser(prog="seclab")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-loans", type=int, default=2000)
    ap.add_argument("--out", default="output")
    a = ap.parse_args()
    metrics, _ = run(seed=a.seed, n_loans=a.n_loans, out=a.out)
    print(metrics.to_string(index=False))
    print(f"\nReport + charts + CSVs written to {a.out}/")

if __name__ == "__main__":
    main()
