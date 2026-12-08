"""Securitisation Lab India — loan-level PTC / Direct Assignment waterfall + stress engine."""
__version__ = "0.1.0"
from .tape import generate_tape, POOL_CALIBRATION
from .simulation import simulate_pool, PoolCashflows
from .waterfall import run_waterfall, Tranche, WaterfallResult
from .pricing import price_tranche, TrancheMetrics
__all__ = ["generate_tape","POOL_CALIBRATION","simulate_pool","PoolCashflows","run_waterfall","Tranche","WaterfallResult","price_tranche","TrancheMetrics"]
