import numpy as np, pandas as pd, pytest, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from seclab.tape import generate_tape, POOL_CALIBRATION
from seclab.simulation import simulate_pool
from seclab.waterfall import run_waterfall, Tranche
from seclab.pricing import price_tranche

@pytest.fixture(scope="module")
def tape(): return generate_tape(n_loans=400, seed=7)
@pytest.fixture(scope="module")
def base(tape):
    cf = simulate_pool(tape, seed=7)
    return cf, run_waterfall(cf, float(tape["balance"].sum()))

def test_tape_shape_and_columns(tape):
    assert len(tape) == 400
    for c in ["sector","state","balance","annual_rate_pct","annual_pd","lgd","base_cpr"]: assert c in tape.columns
def test_tape_positive_balances_and_rates(tape):
    assert (tape.balance > 0).all() and tape.annual_rate_pct.between(5, 30).all()
def test_tape_sectors_are_calibrated(tape):
    assert set(tape.sector.unique()) <= set(POOL_CALIBRATION)
def test_tape_reproducible():
    a, b = generate_tape(50, seed=3), generate_tape(50, seed=3)
    pd.testing.assert_frame_equal(a, b)
def test_tape_rejects_zero_loans():
    with pytest.raises(ValueError): generate_tape(0)
def test_simulation_nonnegative_cashflows(tape, base):
    cf, _ = base
    assert (cf.interest >= -1e-9).all() and (cf.principal >= -1e-9).all()
def test_simulation_balance_never_negative(tape, base):
    cf, _ = base; assert (cf.ending_balance >= -1e-6).all()
def test_stress_increases_defaults(tape):
    lo = simulate_pool(tape, seed=7, pd_multiplier=1.0)
    hi = simulate_pool(tape, seed=7, pd_multiplier=2.5)
    assert hi.defaults_balance.sum() > lo.defaults_balance.sum()
def test_copula_correlation_increases_tail_loss(tape):
    """Higher sector/state correlation must not reduce stressed pool defaults on the same seed draws."""
    indep = simulate_pool(tape, seed=11, pd_multiplier=2.5, rho_sector=0.0, rho_state=0.0)
    corr = simulate_pool(tape, seed=11, pd_multiplier=2.5, rho_sector=0.30, rho_state=0.15)
    # correlation concentrates defaults: max single-month defaults should be larger
    assert corr.defaults_balance.max() >= indep.defaults_balance.max()
def test_copula_rejects_bad_correlation(tape):
    with pytest.raises(ValueError): simulate_pool(tape, rho_sector=0.8, rho_state=0.5)
def test_waterfall_cash_conservation(base):
    _, wf = base
    assert np.allclose(wf.total_in, wf.total_out, atol=1e-4), "cash in must equal cash out every month"
def test_waterfall_tranche_pct_must_sum_to_one(tape, base):
    cf, _ = base
    with pytest.raises(ValueError):
        run_waterfall(cf, 1e8, tranches=[Tranche("senior", 0.5, 7.0), Tranche("junior", 0.4, 12.0)])
def test_senior_paid_before_junior_under_stress(tape):
    cf = simulate_pool(tape, seed=7, pd_multiplier=2.5)
    wf = run_waterfall(cf, float(tape["balance"].sum()))
    sen_loss = wf.pdl["senior"] / wf.initial_balances["senior"]
    jun_loss = wf.pdl["junior"] / wf.initial_balances["junior"]
    assert jun_loss >= sen_loss
def test_trigger_breach_forces_sequential(tape):
    """With an impossible OC trigger, every month breaches and senior must be
    repaid (or collateral exhausted) before mezz/junior receive principal in that month ordering."""
    cf = simulate_pool(tape, seed=7)
    wf = run_waterfall(cf, float(tape["balance"].sum()), oc_trigger=99.0, ic_trigger=99.0)
    # breach holds in every month while senior+mezz are still outstanding
    assert wf.trigger_breach[:12].all()
    assert wf.trigger_breach.any()
    # sequential invariant: in a breach month, mezz gets principal only if senior
    # is fully repaid that month, and junior only if senior+mezz are fully repaid
    for i in range(len(wf.months)):
        if not wf.trigger_breach[i]:
            continue
        if wf.tranche_principal["mezz"][i] > 1e-6:
            assert wf.tranche_balance["senior"][i] == pytest.approx(0.0, abs=1e-4)
        if wf.tranche_principal["junior"][i] > 1e-6:
            assert wf.tranche_balance["senior"][i] == pytest.approx(0.0, abs=1e-4)
            assert wf.tranche_balance["mezz"][i] == pytest.approx(0.0, abs=1e-4)
def test_oc_ratio_definition(base, tape):
    _, wf = base
    assert (wf.oc_ratio > 0).all()
def test_pricing_senior_low_loss_base(base):
    _, wf = base
    m = price_tranche("senior", wf.initial_balances["senior"], wf.tranche_interest["senior"], wf.tranche_principal["senior"])
    assert m.expected_loss_pct < 5.0 and m.wal_years > 0
def test_pricing_yield_and_price_sane(base):
    _, wf = base
    m = price_tranche("mezz", wf.initial_balances["mezz"], wf.tranche_interest["mezz"], wf.tranche_principal["mezz"])
    assert m.price_pct > 0 and (m.yield_pct is None or -50 < m.yield_pct < 100)
def test_expected_loss_monotonic_in_stress(tape):
    losses = {}
    for mult in (1.0, 2.5):
        cf = simulate_pool(tape, seed=7, pd_multiplier=mult)
        wf = run_waterfall(cf, float(tape["balance"].sum()))
        m = price_tranche("junior", wf.initial_balances["junior"], wf.tranche_interest["junior"], wf.tranche_principal["junior"])
        losses[mult] = m.expected_loss_pct
    assert losses[2.5] >= losses[1.0]
