"""Synthetic loan-tape generation calibrated to published Indian pool characteristics.

HONESTY NOTE: every loan here is SYNTHETIC. No real borrower data is used.
Calibration *ranges* (sector mix, yields, tenors, indicative annual default
rates) are chosen to be in the neighbourhood of parameters discussed in
public sources on Indian securitisation pools:
  - RBI Financial Stability Report (scheduled commercial bank / NBFC GNPA ranges)
  - CRISIL / ICRA securitisation pool criteria & PTC transaction commentaries
    (vehicle, MSME, microfinance and housing pool characteristics, CPR and
    cumulative default ranges typically disclosed in rating rationales)
These are style parameters for a research prototype, not a rating, not advice.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

POOL_CALIBRATION = {
    # sector: (pool weight, annual rate %, tenor months (lo,hi), annual PD %, LGD %, base CPR %)
    "vehicle":      dict(weight=0.30, rate=(11.0, 16.0), tenor=(24, 60), pd=0.035, lgd=0.45, cpr=0.10),
    "msme":         dict(weight=0.25, rate=(13.0, 19.0), tenor=(12, 48), pd=0.045, lgd=0.55, cpr=0.08),
    "microfinance": dict(weight=0.20, rate=(20.0, 26.0), tenor=(12, 30), pd=0.055, lgd=0.75, cpr=0.06),
    "housing":      dict(weight=0.15, rate=(8.5, 11.0),  tenor=(60, 180), pd=0.012, lgd=0.25, cpr=0.12),
    "personal":     dict(weight=0.10, rate=(14.0, 22.0), tenor=(12, 48), pd=0.050, lgd=0.80, cpr=0.14),
}
STATES = ["Maharashtra","Tamil Nadu","Karnataka","Gujarat","Uttar Pradesh",
          "West Bengal","Rajasthan","Madhya Pradesh","Kerala","Delhi"]
STATE_WEIGHTS = np.array([0.18,0.14,0.12,0.11,0.11,0.09,0.08,0.07,0.05,0.05])

def generate_tape(n_loans: int = 2000, seed: int = 42,
                  avg_balance: float = 450_000.0) -> pd.DataFrame:
    """Generate a synthetic, calibrated loan tape (one row per loan)."""
    if n_loans <= 0:
        raise ValueError("n_loans must be positive")
    rng = np.random.default_rng(seed)
    sectors = list(POOL_CALIBRATION)
    weights = np.array([POOL_CALIBRATION[s]["weight"] for s in sectors]); weights /= weights.sum()
    sector = rng.choice(sectors, size=n_loans, p=weights)
    state = rng.choice(STATES, size=n_loans, p=STATE_WEIGHTS / STATE_WEIGHTS.sum())
    rate = np.empty(n_loans); tenor = np.empty(n_loans, dtype=int)
    pd_a = np.empty(n_loans); lgd = np.empty(n_loans); cpr = np.empty(n_loans)
    for s in sectors:
        m = sector == s; c = POOL_CALIBRATION[s]; k = int(m.sum())
        rate[m] = rng.uniform(*c["rate"], size=k)
        tenor[m] = rng.integers(c["tenor"][0], c["tenor"][1] + 1, size=k)
        pd_a[m] = np.clip(rng.normal(c["pd"], c["pd"] * 0.35, size=k), 0.001, 0.25)
        lgd[m] = np.clip(rng.normal(c["lgd"], 0.08, size=k), 0.05, 0.95)
        cpr[m] = np.clip(rng.normal(c["cpr"], 0.02, size=k), 0.0, 0.40)
    balance = rng.lognormal(mean=np.log(avg_balance), sigma=0.55, size=n_loans)
    seasoning = rng.integers(0, 13, size=n_loans)
    return pd.DataFrame(dict(
        loan_id=np.arange(1, n_loans + 1), sector=sector, state=state,
        balance=np.round(balance, 2), annual_rate_pct=np.round(rate, 3),
        tenor_months=tenor, seasoning_months=seasoning,
        annual_pd=np.round(pd_a, 5), lgd=np.round(lgd, 4), base_cpr=np.round(cpr, 4),
        recovery_lag_months=rng.integers(6, 19, size=n_loans),
    ))
