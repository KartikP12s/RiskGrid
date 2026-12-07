"""Correlated, factor-based linear revaluation and empirical tail risk."""

from concurrent.futures import ThreadPoolExecutor
from math import sqrt
from time import perf_counter

import numpy as np

from riskgrid.store import ASSET_CLASSES, Portfolio

MODEL = "linear-factor-normal-v1"
FACTORS = (
    "equity_return",
    "rates_change",
    "credit_spread_change",
    "usd_return",
    "commodity_return",
)
DAILY_VOL = np.array([0.011, 0.00055, 0.00075, 0.006, 0.017])
# Unit-norm rows plus independent residuals produce a positive-definite correlation.
LOADINGS = np.array(
    [
        [0.90, 0.00],
        [-0.30, 0.55],
        [-0.62, -0.20],
        [-0.37, 0.35],
        [0.45, -0.18],
    ]
)
CORRELATION = LOADINGS @ LOADINGS.T + np.diag(1 - np.sum(LOADINGS**2, axis=1))
CHOLESKY = np.linalg.cholesky(CORRELATION)
CHUNK_SIZE = 2048

# Returns and absolute yield/spread changes are expressed as decimals.
STRESSES = (
    ("flight-to-quality", "Flight to quality", (-0.08, -0.0040, 0.0085, 0.035, -0.075)),
    ("inflation-resurgence", "Inflation resurgence", (-0.04, 0.0075, 0.0030, 0.015, 0.13)),
    ("usd-reversal", "USD reversal", (0.025, 0.0010, -0.0015, -0.075, 0.065)),
)


def make_shocks(scenarios: int, seed: int, horizon_days: int) -> np.ndarray:
    draws = np.random.default_rng(seed).standard_normal((scenarios, len(FACTORS)))
    correlated = np.einsum("ij,kj->ik", draws, CHOLESKY, optimize=False)
    return correlated * DAILY_VOL * sqrt(horizon_days)


def pnl_by_asset_class(shocks: np.ndarray, weights: np.ndarray, workers: int) -> np.ndarray:
    def value(chunk: np.ndarray) -> np.ndarray:
        return np.einsum("ij,kj->ik", chunk, weights, optimize=False)

    chunks = [shocks[start : start + CHUNK_SIZE] for start in range(0, len(shocks), CHUNK_SIZE)]
    if workers == 1 or len(chunks) == 1:
        return np.concatenate([value(chunk) for chunk in chunks])
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return np.concatenate(list(pool.map(value, chunks)))


def empirical_tail(pnl: np.ndarray, confidence: int) -> tuple[float, float, np.ndarray]:
    asset_losses = -pnl
    losses = asset_losses.sum(axis=1)
    order = np.argsort(-losses, kind="stable")
    full_count, remainder = divmod(len(losses) * (100 - confidence), 100)
    partial = remainder / 100
    # Inverse empirical CDF for VaR. ES integrates the upper tail including fractional mass.
    var = float(losses[order[full_count]])
    tail = asset_losses[order[:full_count]].sum(axis=0)
    if remainder:
        tail += partial * asset_losses[order[full_count]]
    contributions = tail / (full_count + partial)
    return var, float(contributions.sum()), contributions


def analyze(
    portfolio: Portfolio,
    scenarios: int,
    seed: int,
    horizon_days: int,
    confidence: int,
    workers: int,
) -> dict:
    start = perf_counter()
    weights = np.zeros((len(ASSET_CLASSES), len(FACTORS)))
    gross = np.zeros(len(ASSET_CLASSES))
    net = np.zeros(len(ASSET_CLASSES))
    position_rows = []
    for position in portfolio.positions:
        index = ASSET_CLASSES.index(position.asset_class)
        sensitivity = position.sensitivities()
        weights[index] += sensitivity
        gross[index] += abs(position.signed_usd)
        net[index] += position.signed_usd
        position_rows.append(
            {
                "instrument": position.instrument,
                "asset_class": position.asset_class,
                "signed_usd": position.signed_usd,
                "rate_dv01_usd": -sensitivity[1] * 0.0001,
                "spread_dv01_usd": -sensitivity[2] * 0.0001,
            }
        )

    shocks = make_shocks(scenarios, seed, horizon_days)
    valuation_start = perf_counter()
    pnl = pnl_by_asset_class(shocks, weights, workers)
    valuation_ms = (perf_counter() - valuation_start) * 1000
    var, es, contributions = empirical_tail(pnl, confidence)
    counts, edges = np.histogram(-pnl.sum(axis=1), bins=34)
    stresses = []
    for scenario_id, label, shock in STRESSES:
        values = weights @ shock
        stresses.append(
            {
                "id": scenario_id,
                "label": label,
                "shocks": dict(zip(FACTORS, shock, strict=True)),
                "pnl_usd": float(values.sum()),
                "pnl_by_asset_class": dict(zip(ASSET_CLASSES, values.tolist(), strict=True)),
            }
        )

    output = {
        "portfolio": {
            "id": portfolio.id,
            "name": portfolio.name,
            "as_of": portfolio.as_of,
            "currency": portfolio.currency,
            "snapshot": portfolio.snapshot,
        },
        "model": MODEL,
        "parameters": {
            "scenarios": scenarios,
            "seed": seed,
            "horizon_days": horizon_days,
            "confidence": confidence,
            "workers": workers,
        },
        "risk": {"var_usd": var, "expected_shortfall_usd": es},
        "exposure": {"gross_usd": float(gross.sum()), "net_usd": float(net.sum())},
        "asset_classes": [
            {
                "name": name,
                "gross_usd": float(gross[i]),
                "net_usd": float(net[i]),
                "expected_shortfall_usd": float(contributions[i]),
                "factor_sensitivities": dict(zip(FACTORS, weights[i].tolist(), strict=True)),
            }
            for i, name in enumerate(ASSET_CLASSES)
        ],
        "positions": position_rows,
        "distribution": {"loss_edges_usd": edges.tolist(), "counts": counts.tolist()},
        "stress_tests": stresses,
    }
    output["timings"] = {
        "valuation_ms": valuation_ms,
        "analysis_ms": (perf_counter() - start) * 1000,
    }
    return output
