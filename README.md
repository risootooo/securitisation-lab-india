# Securitisation Lab India

**A loan-level securitisation waterfall + stress engine for Indian PTC / Direct Assignment pools — built for the people who actually have to structure, rate-check and sell these deals.**

![tests](https://img.shields.io/badge/tests-18%20passing-brightgreen) ![python](https://img.shields.io/badge/python-3.10%2B-blue) ![data](https://img.shields.io/badge/data-100%25%20synthetic-orange)

## The pitch (why this could be a business)

**Customer:** mid-sized Indian NBFC originators, fintech lenders and boutique arrangers who securitise vehicle, MSME, microfinance, housing and personal-loan pools via Pass-Through Certificates (PTC) or Direct Assignment (DA).

**Pain:** structuring a pool today means a fragile Excel waterfall, emailed loan tapes, and rating-agency stress runs that take days per iteration. A treasurer who wants to know *"what happens to my junior piece if defaults run at 2.5×?"* waits a week for an answer that should take a minute.

**Product:** upload a loan tape → get a full tranche waterfall, OC/IC trigger behaviour, WAL, yields and rating-style stress losses (base / 1.5× / 2.5×) in one command. This repo is the open, auditable core of that product.

**Pricing model (illustrative):** per-pool SaaS — e.g. ₹25,000–₹75,000 per pool run for originators, or an arranger subscription (₹6–12 lakh/yr) covering unlimited pools, tape-validation and investor-report packs. The engine is deliberately dependency-light (numpy / pandas / scipy / matplotlib only) so it can run inside a lender's own VPC — a hard requirement for loan-level data in India.

**Why now:** RBI's securitisation framework and growing DA/PTC volumes keep pushing smaller NBFCs into the market, and none of them can justify a six-figure-dollar structured-finance platform built for US RMBS.

## One-command run

```bash
pip install -r requirements.txt
PYTHONPATH=src python -m seclab.cli --seed 42 --out output
```

Produces, in `output/`: `report.md`, `tranche_metrics.csv`, `pool_cashflows.csv`, `loan_tape.csv`, and charts `balances.png`, `collections.png`, `stress_losses.png`. A committed sample run is in [`examples/sample_run/`](examples/sample_run/).

## Honest results — actual run, seed 42 (executed 2026-12-08)

Pool: **2,000 synthetic loans, ₹105.86 crore** initial balance, weighted-avg rate **15.76%**, weighted-avg annual PD **3.86%**. Structure: senior 75% @ 7.5%, mezz 15% @ 10.5%, junior 10% @ 13.0%, 0.50% p.a. servicing fees, OC trigger 1.15×, IC trigger 1.20×.

| Scenario | Tranche | Expected loss % | WAL (yrs) | Yield % |
|---|---|---|---|---|
| base | senior | 0.00 | 1.09 | 7.76 |
| base | mezz | 0.00 | 1.82 | 11.02 |
| base | junior | 0.93 | 1.77 | 13.25 |
| 1.5× defaults | senior | 0.00 | 1.00 | 7.76 |
| 1.5× defaults | mezz | 0.00 | 2.14 | 11.02 |
| 1.5× defaults | junior | 7.26 | 1.91 | 9.51 |
| 2.5× defaults | senior | 0.00 | 0.87 | 7.76 |
| 2.5× defaults | mezz | 0.00 | 2.56 | 11.02 |
| 2.5× defaults | junior | **20.48** | 2.23 | 2.56 |

Base case: triggers breached in **31 of 97 months** (the IC test binds early when defaults bite), excess spread of **₹2.95 crore** reached the residual holder, and losses were absorbed exactly where the structure says they should be — junior first, senior untouched even at 2.5×. Full table: [`examples/sample_run/tranche_metrics.csv`](examples/sample_run/tranche_metrics.csv).

## What is synthetic, and what it is calibrated to

**Every loan is synthetic. No real borrower, lender or pool data is used anywhere in this repo.** Calibration *ranges* — sector mix (vehicle 30 / MSME 25 / microfinance 20 / housing 15 / personal 10), yields (8.5–26%), tenors, indicative annual PDs (1.2–5.5%), LGDs and CPRs — are set in the neighbourhood of parameters discussed in public sources on Indian pools: the **RBI Financial Stability Report** (system GNPA context) and **CRISIL / ICRA securitisation criteria and PTC rating rationales** (pool-level CPR and cumulative-default ranges typically disclosed for these asset classes). They are style parameters for a research prototype — see `POOL_CALIBRATION` in `src/seclab/tape.py`. This is **not a rating, not investment advice, and not a substitute for agency criteria**.

## Methodology

- **Correlated defaults — Gaussian copula:** each loan carries sector and state factors (`rho_sector=0.12`, `rho_state=0.06` by default) plus an idiosyncratic draw; a loan defaults in a month when its latent variable crosses the Gaussian quantile of its monthly hazard. Shared factors fatten the loss tail — the reason tranching exists.
- **Prepayment:** sector-level CPR converted to SMM, applied to post-scheduled balances.
- **Recoveries:** `(1 − LGD)` of defaulted balance, paid after a loan-level recovery lag of 6–18 months.
- **Waterfall:** sequential interest; principal is **pro-rata while OC/IC triggers pass** and switches to **fully sequential with excess-spread trapping on breach**; terminal unpaid balances form the **principal deficiency ledger**, allocated junior-first.
- **Pricing:** per-tranche IRR yield solving, WAL, expected loss (% of tranche principal not repaid) and PV price at the tranche coupon.
- **Stress:** rating-style default multiples — base / 1.5× / 2.5× on every loan's PD, same seed, so scenarios are directly comparable.

## Tests — 18 passing

```bash
PYTHONPATH=src pytest -q   # 18 passed
```

Including: waterfall **cash conservation (cash in = cash out, every month)**, trigger-breach sequential-payment invariants, copula correlation tail behaviour, stress monotonicity, senior-vs-junior loss ordering, tape reproducibility and pricing sanity.

## Limitations (read before believing any number)

- One copula path per scenario — this is a scenario engine, not a full Monte-Carlo VaR distribution (the API is built so paths can be looped).
- Gaussian copula has thin joint tails vs. e.g. a t-copula; Indian pool default correlation is itself an assumption, not an estimated parameter here.
- No servicer commingling, no DA-specific legal/true-sale mechanics, no tax, no rating-agency fee or cash-reserve modelling beyond a flat 0.50% servicing fee.
- Housing tenors are truncated by the 240-month simulation cap.
- Synthetic calibration ≠ your pool. Point it at a real tape (same columns as `loan_tape.csv`) before making any real decision.

## Layout

```
src/seclab/tape.py        synthetic calibrated loan tape
src/seclab/simulation.py  Gaussian-copula defaults, prepayment, recovery lags
src/seclab/waterfall.py   tranches, OC/IC triggers, excess-spread trap, PDL
src/seclab/pricing.py     yield / WAL / expected loss / price
src/seclab/cli.py         one-command report + charts
tests/test_seclab.py      18 pytest tests
docs/CI_EXAMPLE.md        CI yaml as documentation only
examples/sample_run/      committed output of the seed-42 run above
```

MIT licensed. Built by Samrat Banerjee ([github.com/risootooo](https://github.com/risootooo)).
