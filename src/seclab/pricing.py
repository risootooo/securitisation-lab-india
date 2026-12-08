"""Tranche pricing: yield solving (IRR), WAL, expected loss, price at a discount rate."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq

@dataclass
class TrancheMetrics:
    name: str
    initial: float
    principal_repaid: float
    interest_paid: float
    expected_loss_pct: float
    wal_years: float
    yield_pct: float | None
    price_pct: float

def _irr_monthly(cfs: np.ndarray, initial: float) -> float | None:
    def npv(r):
        t = np.arange(1, len(cfs) + 1)
        return -initial + np.sum(cfs / (1 + r) ** t)
    try:
        lo, hi = -0.09, 1.0
        if npv(lo) * npv(hi) > 0:
            return None
        return brentq(npv, lo, hi, maxiter=200)
    except Exception:
        return None

def price_tranche(name, initial, interest_cf, principal_cf, discount_pct=8.0) -> TrancheMetrics:
    interest_cf = np.asarray(interest_cf, float); principal_cf = np.asarray(principal_cf, float)
    total_cf = interest_cf + principal_cf
    repaid = float(principal_cf.sum())
    el = max(initial - repaid, 0.0) / initial * 100 if initial > 0 else 0.0
    t_years = np.arange(1, len(total_cf) + 1) / 12.0
    wal = float(np.sum(t_years * principal_cf) / repaid) if repaid > 0 else 0.0
    r_m = _irr_monthly(total_cf, initial)
    yld = ((1 + r_m) ** 12 - 1) * 100 if r_m is not None else None
    d = discount_pct / 1200.0
    pv = float(np.sum(total_cf / (1 + d) ** np.arange(1, len(total_cf) + 1)))
    return TrancheMetrics(name, float(initial), repaid, float(interest_cf.sum()), el, wal, yld,
                          pv / initial * 100 if initial > 0 else 0.0)
