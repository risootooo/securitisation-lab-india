"""PTC waterfall: senior / mezz / junior, OC & IC triggers, excess-spread
trapping, principal deficiency ledger (PDL), sequential vs pro-rata switch.

Interest waterfall (each month, in order):
  1. senior interest  2. mezz interest  3. junior interest
  4. excess spread -> trapped to senior principal if a trigger is breached,
     otherwise released to the junior (residual / equity) holder.
Principal waterfall:
  - Triggers PASS  -> pro-rata principal across tranches by outstanding balance
  - Triggers BREACH -> fully sequential (senior, then mezz, then junior) and
    excess spread is trapped as additional senior principal.
Shortfalls: terminal unpaid tranche balances form the PDL, allocated
reverse-sequentially (junior first).
Cash conservation is an invariant: collections in == distributions out,
every month, within float tolerance.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from .simulation import PoolCashflows

@dataclass
class Tranche:
    name: str
    pct: float
    coupon_pct: float

@dataclass
class WaterfallResult:
    months: np.ndarray
    tranche_interest: dict
    tranche_principal: dict
    tranche_balance: dict
    residual: np.ndarray
    oc_ratio: np.ndarray
    ic_ratio: np.ndarray
    trigger_breach: np.ndarray
    pdl: dict
    total_in: np.ndarray
    total_out: np.ndarray
    initial_balances: dict

DEFAULT_TRANCHES = [Tranche("senior", 0.75, 7.5), Tranche("mezz", 0.15, 10.5), Tranche("junior", 0.10, 13.0)]

def run_waterfall(cf: PoolCashflows, pool_balance0: float, tranches=None,
                  oc_trigger: float = 1.15, ic_trigger: float = 1.20,
                  fees_pct_annual: float = 0.50) -> WaterfallResult:
    tranches = tranches or DEFAULT_TRANCHES
    if abs(sum(t.pct for t in tranches) - 1.0) > 1e-9:
        raise ValueError("tranche percentages must sum to 1")
    names = [t.name for t in tranches]
    bal = {t.name: pool_balance0 * t.pct for t in tranches}
    initial = dict(bal)
    ti = {k: [] for k in names}; tp = {k: [] for k in names}; tb = {k: [] for k in names}
    residual, oc, ic, breach = [], [], [], []
    tin, tout = [], []
    for idx, m in enumerate(cf.months):
        collat_beg = cf.beginning_balance[idx]
        int_coll = cf.interest[idx]; prin_coll = cf.principal[idx]
        fees = collat_beg * fees_pct_annual / 1200.0
        avail_int = max(int_coll - fees, 0.0)
        senior_mezz = bal.get("senior", 0.0) + bal.get("mezz", 0.0)
        oc_r = collat_beg / senior_mezz if senior_mezz > 0 else np.inf
        int_due_sm = sum(bal[t.name] * t.coupon_pct / 1200.0 for t in tranches if t.name in ("senior", "mezz"))
        ic_r = avail_int / int_due_sm if int_due_sm > 0 else np.inf
        is_breach = bool((oc_r < oc_trigger) or (ic_r < ic_trigger)) and senior_mezz > 0
        paid_i = {}; rem = avail_int
        for t in tranches:
            due = bal[t.name] * t.coupon_pct / 1200.0
            pay = min(due, rem); paid_i[t.name] = pay; rem -= pay
        excess = rem
        paid_p = {k: 0.0 for k in names}
        total_prin = prin_coll + (excess if is_breach else 0.0)
        res = 0.0 if is_breach else excess
        rem_p = total_prin
        if is_breach:
            for t in tranches:
                pay = min(bal[t.name], rem_p); paid_p[t.name] = pay; rem_p -= pay
        else:
            tot_bal = sum(bal.values())
            if tot_bal > 0:
                for t in tranches:
                    pay = min(bal[t.name], rem_p * bal[t.name] / tot_bal); paid_p[t.name] = pay
                rem_p -= sum(paid_p.values())
                if rem_p > 0.001 and "senior" in bal:
                    extra = min(bal["senior"] - paid_p["senior"], rem_p)
                    paid_p["senior"] += extra; rem_p -= extra
        res += rem_p
        for k in names:
            bal[k] -= paid_p[k]
            ti[k].append(paid_i[k]); tp[k].append(paid_p[k]); tb[k].append(bal[k])
        residual.append(res); oc.append(oc_r); ic.append(ic_r); breach.append(is_breach)
        tin.append(int_coll + prin_coll)
        tout.append(fees + sum(paid_i.values()) + sum(paid_p.values()) + res)
    pdl = {k: float(bal[k]) for k in reversed(names)}
    return WaterfallResult(cf.months, {k: np.array(v) for k, v in ti.items()},
        {k: np.array(v) for k, v in tp.items()}, {k: np.array(v) for k, v in tb.items()},
        np.array(residual), np.array(oc), np.array(ic), np.array(breach), pdl,
        np.array(tin), np.array(tout), initial)
