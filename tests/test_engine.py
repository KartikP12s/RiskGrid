import sqlite3

import numpy as np
import pytest

from riskgrid.engine import CORRELATION, DAILY_VOL, FACTORS, analyze, empirical_tail, make_shocks
from riskgrid.store import initialize, load_portfolio


def test_inverted_cdf_and_fractional_expected_shortfall():
    # Six outcomes, with 1.5 scenarios' worth of tail mass at 75%.
    pnl = np.array([[-8.0, -2.0], [-6.0, 0.0], [-3.0, 2.0], [2.0, 0.0], [3.0, 0.0], [4.0, 0.0]])
    var, es, contribution = empirical_tail(pnl, 75)
    assert var == 6
    assert es == pytest.approx((10 + 0.5 * 6) / 1.5)
    assert contribution == pytest.approx([(8 + 0.5 * 6) / 1.5, 2 / 1.5])
    assert empirical_tail(pnl, 50)[:2] == pytest.approx((-2, 17 / 3))
    assert empirical_tail(pnl, 99)[:2] == pytest.approx((10, 10))


def test_normal_shocks_have_expected_correlation_vol_and_horizon():
    one_day = make_shocks(100_000, 27, 1)
    five_days = make_shocks(100_000, 27, 5)
    assert np.corrcoef(one_day, rowvar=False) == pytest.approx(CORRELATION, abs=0.016)
    assert one_day.std(axis=0) == pytest.approx(DAILY_VOL, rel=0.012)
    np.testing.assert_allclose(five_days, one_day * np.sqrt(5), rtol=1e-14)


def test_portfolio_regression_parallel_attribution_and_stress(tmp_path):
    database = tmp_path / "positions.sqlite3"
    initialize(database)
    book = load_portfolio(database, "global-macro")
    assert book is not None
    parallel = analyze(book, 10_000, 42, 1, 99, 4)
    serial = analyze(book, 10_000, 42, 1, 99, 1)
    for field in ("risk", "asset_classes", "stress_tests", "distribution"):
        assert parallel[field] == serial[field]

    assert parallel["exposure"] == {"gross_usd": 84_500_000, "net_usd": 43_500_000}
    assert sum(parallel["distribution"]["counts"]) == 10_000
    assert sum(row["expected_shortfall_usd"] for row in parallel["asset_classes"]) == pytest.approx(
        parallel["risk"]["expected_shortfall_usd"]
    )
    assert parallel["risk"]["var_usd"] == pytest.approx(594_221.93, abs=0.02)
    assert parallel["risk"]["expected_shortfall_usd"] == pytest.approx(696_546.01, abs=0.02)

    # Independent scalar revaluation of every position for one named shock.
    stress = parallel["stress_tests"][0]
    shocks = stress["shocks"]
    expected = sum(
        pos.signed_usd
        * (
            pos.equity_beta * shocks[FACTORS[0]]
            - pos.rate_duration * shocks[FACTORS[1]]
            - pos.spread_duration * shocks[FACTORS[2]]
            + pos.usd_beta * shocks[FACTORS[3]]
            + pos.commodity_beta * shocks[FACTORS[4]]
        )
        for pos in book.positions
    )
    assert stress["pnl_usd"] == pytest.approx(expected)
    assert stress["pnl_usd"] == pytest.approx(sum(stress["pnl_by_asset_class"].values()))


def test_position_snapshot_changes_with_sql_data(tmp_path):
    path = tmp_path / "positions.sqlite3"
    initialize(path)
    before = load_portfolio(path, "global-macro")
    initialize(path)
    assert load_portfolio(path, "global-macro") == before
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE positions SET signed_usd = signed_usd + 1 WHERE instrument = 'US Large Cap'"
        )
    after = load_portfolio(path, "global-macro")
    assert before and after and before.snapshot != after.snapshot
