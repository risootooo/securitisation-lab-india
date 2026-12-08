# Securitisation Lab India — Run Report (seed=42)

Pool: 2,000 synthetic loans · initial balance ₹105.86 crore ·
weighted-avg rate 15.76% ·
weighted-avg annual PD 3.86%

## Base case
| Tranche | Initial (₹ cr) | Principal repaid (₹ cr) | Interest (₹ cr) | Expected loss % | WAL (yrs) | Yield % |
|---|---|---|---|---|---|---|
| senior | 79.40 | 79.40 | 6.47 | 0.00 | 1.09 | 7.763 |
| mezz | 15.88 | 15.88 | 3.03 | 0.00 | 1.82 | 11.019 |
| junior | 10.59 | 10.49 | 2.44 | 0.93 | 1.77 | 13.245 |

Trigger-breach months (base): 31 of 97.
Residual (excess spread to junior holder), base: ₹2.95 crore.

## Stress 2.5x defaults
| Tranche | Expected loss % | WAL (yrs) | Yield % |
|---|---|---|---|
| senior | 0.00 | 0.87 | 7.763 |
| mezz | 0.00 | 2.56 | 11.02 |
| junior | 20.48 | 2.23 | 2.563 |

See tranche_metrics.csv for the full 1.5x table, pool_cashflows.csv for monthly collections, and the PNG charts in this folder.
