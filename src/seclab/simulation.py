"""Loan-level simulation: Gaussian-copula correlated defaults, prepayment, recovery lags.

Default model: one-factor-per-group Gaussian copula / latent-variable model.
For loan i in sector s and state t:
    Z_i = sqrt(rho_sector) * F_sector + sqrt(rho_state) * F_state
          + sqrt(1 - rho_sector - rho_state) * eps_i
Each month, loan i defaults if its latent draw falls below the Gaussian
quantile of its monthly default hazard. Shared sector/state factors induce
the default correlation that makes pool losses fat-tailed — the entire
reason tranching is interesting.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import pandas as pd
from scipy.stats import norm

@dataclass
class PoolCashflows:
    months: np.ndarray
    interest: np.ndarray
    scheduled_principal: np.ndarray
    prepayment: np.ndarray
    recovery: np.ndarray
    defaults_balance: np.ndarray
    ending_balance: np.ndarray
    beginning_balance: np.ndarray
    @property
    def principal(self): return self.scheduled_principal + self.prepayment + self.recovery
    @property
    def total(self): return self.interest + self.principal

def _emi(balance, annual_rate_pct, months):
    r = annual_rate_pct / 1200.0
    with np.errstate(divide="ignore", invalid="ignore"):
        pmt = np.where(r > 0, balance * r / (1 - (1 + r) ** (-months)), balance / np.maximum(months, 1))
    return pmt

def simulate_pool(tape: pd.DataFrame, seed: int = 42, pd_multiplier: float = 1.0,
                  rho_sector: float = 0.12, rho_state: float = 0.06,
                  cpr_multiplier: float = 1.0, max_months: int = 240) -> PoolCashflows:
    """Simulate monthly pool cashflows for one copula path under a PD stress multiplier."""
    if not (0 <= rho_sector and 0 <= rho_state and rho_sector + rho_state < 1):
        raise ValueError("correlations must be >=0 and sum to <1")
    if pd_multiplier <= 0:
        raise ValueError("pd_multiplier must be positive")
    rng = np.random.default_rng(seed)
    n = len(tape)
    bal = tape["balance"].to_numpy(float).copy()
    rate = tape["annual_rate_pct"].to_numpy(float)
    remaining = np.maximum(tape["tenor_months"].to_numpy(int) - tape["seasoning_months"].to_numpy(int), 1)
    monthly_pd = 1 - (1 - np.clip(tape["annual_pd"].to_numpy(float) * pd_multiplier, 0, 0.95)) ** (1 / 12)
    lgd = tape["lgd"].to_numpy(float)
    smm = 1 - (1 - np.clip(tape["base_cpr"].to_numpy(float) * cpr_multiplier, 0, 0.95)) ** (1 / 12)
    lag = tape["recovery_lag_months"].to_numpy(int)
    pmt = _emi(bal, rate, remaining)
    sectors = tape["sector"].astype("category"); states = tape["state"].astype("category")
    sec_code = sectors.cat.codes.to_numpy(); st_code = states.cat.codes.to_numpy()
    n_sec = len(sectors.cat.categories); n_st = len(states.cat.categories)
    alive = np.ones(n, dtype=bool)
    pending_rec = {}  # month -> amount
    rows = {k: [] for k in ["interest","sched","prepay","rec","defbal","end","beg"]}
    for m in range(1, max_months + 1):
        if not alive.any() and not pending_rec:
            break
        beg = bal.sum()
        f_sec = rng.standard_normal(n_sec)
        f_st = rng.standard_normal(n_st)
        eps = rng.standard_normal(n)
        z = (np.sqrt(rho_sector) * f_sec[sec_code] + np.sqrt(rho_state) * f_st[st_code]
             + np.sqrt(1 - rho_sector - rho_state) * eps)
        thresh = norm.ppf(np.clip(monthly_pd, 1e-12, 1 - 1e-12))
        default_now = alive & (z < thresh)
        # interest & scheduled principal on surviving loans
        r_m = rate / 1200.0
        interest_i = np.where(alive, bal * r_m, 0.0)
        sched_i = np.where(alive, np.minimum(np.maximum(pmt - interest_i, 0.0), bal), 0.0)
        sched_i = np.where(default_now, 0.0, sched_i)
        interest_i = np.where(default_now, 0.0, interest_i)
        bal_after_sched = bal - sched_i
        # prepayment on survivors (single monthly mortality on post-scheduled balance)
        prepay_i = np.where(alive & ~default_now, bal_after_sched * smm, 0.0)
        # fully repaid loans exit
        new_bal = bal_after_sched - prepay_i
        def_bal = np.where(default_now, bal, 0.0)
        for i in np.where(default_now)[0]:
            rec_month = m + int(lag[i])
            pending_rec[rec_month] = pending_rec.get(rec_month, 0.0) + bal[i] * (1 - lgd[i])
        rec = pending_rec.pop(m, 0.0)
        bal = np.where(default_now, 0.0, new_bal)
        remaining -= 1
        alive = alive & (bal > 0.01) & (remaining > 0)
        # loans reaching maturity pay off residual as scheduled principal
        matured = alive & (remaining <= 0)
        if matured.any():
            sched_i = sched_i + np.where(matured, bal, 0.0); bal = np.where(matured, 0.0, bal); alive = alive & ~matured
        rows["interest"].append(interest_i.sum()); rows["sched"].append(sched_i.sum())
        rows["prepay"].append(prepay_i.sum()); rows["rec"].append(rec)
        rows["defbal"].append(def_bal.sum()); rows["end"].append(bal.sum()); rows["beg"].append(beg)
    months = np.arange(1, len(rows["interest"]) + 1)
    return PoolCashflows(months, np.array(rows["interest"]), np.array(rows["sched"]),
                         np.array(rows["prepay"]), np.array(rows["rec"]), np.array(rows["defbal"]),
                         np.array(rows["end"]), np.array(rows["beg"]))
