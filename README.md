# RiskGrid

[![Verify RiskGrid](https://github.com/KartikP12s/RiskGrid/actions/workflows/ci.yml/badge.svg)](https://github.com/KartikP12s/RiskGrid/actions/workflows/ci.yml)

RiskGrid measures simulated market risk across equities, rates, credit, currencies, and commodities. It loads a portfolio snapshot from SQLite, revalues it in NumPy, and exposes the results through a typed FastAPI API and a React dashboard. The dashboard shows Value at Risk (VaR), expected shortfall (ES), notional exposure, tail attribution, and named stress results.

![RiskGrid dashboard showing the Global Macro portfolio, risk measures, loss distribution, and asset class exposures](docs/dashboard.png)

## Run it locally

Requires Python 3.12, [uv](https://docs.astral.sh/uv/), and Node 22.12+ or 24+.

```bash
uv sync --locked
npm --prefix dashboard ci
npm --prefix dashboard run build
uv run uvicorn riskgrid.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/` for the dashboard or `http://127.0.0.1:8000/docs` for the API reference. On first start, the service seeds two synthetic portfolios into `riskgrid.sqlite3`. Set `RISKGRID_DB` to use a different database path. To work on the frontend with hot reload, run `npm --prefix dashboard run dev` while the API is running on port 8000.

```bash
curl -fsS http://127.0.0.1:8000/api/v1/analysis \
  -H 'Content-Type: application/json' \
  -d '{"portfolio_id":"global-macro","scenarios":10000,"confidence":99,"horizon_days":1,"seed":42,"workers":4}'
```

The response includes the parameters, model version, position snapshot fingerprint, USD risk measures, per-class ES contributions, histogram bins, fixed stress results, and engine timings. `GET /api/v1/portfolios` lists the books and `GET /api/v1/portfolios/{id}/positions` reads the underlying positions.

## What the model computes

1. A SQLite read transaction loads the portfolio and its positions in a stable order. The service fingerprints the data with SHA-256, so a position edit changes the reported snapshot.
2. A seeded NumPy generator draws five daily factors. A positive-definite correlation matrix and Cholesky transform link equity returns, Treasury yield changes, credit spread changes, USD returns, and commodity returns. The model scales shocks by the square root of the selected business-day horizon.
3. Signed positions give dollar sensitivities. For example, a long bond with positive duration loses value when yields rise. RiskGrid aggregates sensitivities into five asset classes and revalues deterministic blocks of scenarios. A thread pool can value blocks in parallel, and results are joined in input order.
4. VaR is the empirical loss quantile. ES averages the worst tail probability mass, including the fractional weight of a boundary observation when needed. Contributions use the same portfolio loss scenarios, so they sum to total ES and can be negative when an asset class offsets tail losses.
5. Three named stresses apply explicit shocks and report P&L by asset class. Yield and spread inputs are absolute decimal changes, while equity, FX and commodity inputs are decimal returns. The API returns USD P&L and the dashboard displays rate and spread shocks in basis points.

The model uses synthetic positions and fixed normal-factor assumptions. It has linear sensitivities, constant volatility and correlation, and USD notionals. Options and market dislocations would require additional assumptions for convexity, liquidity, default jumps, and regime changes. The stress scenarios are fixed shocks and are independent of the simulation horizon.

## Measured example

The default Global Macro portfolio uses 10,000 scenarios, seed 42, and a one-day horizon. At 99% confidence, VaR was **$594,222** and expected shortfall was **$696,546**, rounded to the nearest dollar. One-worker and four-worker runs returned identical risk measures, histogram bins, attribution, and stress results.

| Scenarios | Workers | Median valuation | Median API | p95 API |
| ---: | ---: | ---: | ---: | ---: |
| 10,000 | 1 | 0.204 ms | 3.014 ms | 4.310 ms |
| 10,000 | 4 | 0.364 ms | 3.180 ms | 3.688 ms |
| 100,000 | 1 | 2.484 ms | 22.609 ms | 24.894 ms |
| 100,000 | 4 | 2.237 ms | 22.221 ms | 23.544 ms |

These measurements are from an Apple M2 with 8 GB RAM, Python 3.12.4, and NumPy 2.5.5, with 25 measured sequential localhost requests per setting after a warm-up. Valuation measures the block calculation alone. API time includes the SQL snapshot, scenario generation, tail calculation, serialization, HTTP, and client decoding. The observed four-worker valuation was slower at 10,000 scenarios, where thread setup cost can matter more, and modestly faster at 100,000. [Benchmark output](docs/benchmark.json)

```bash
python3 scripts/benchmark.py
uv run pytest -q
npm --prefix dashboard exec -- playwright install chromium
npm --prefix dashboard test
```

GitHub Actions verifies the empirical tail math, stress revaluation, snapshot identity, API validation, and browser interactions. It also packages the frontend build. In an interview, start with the difference between **VaR and ES for the same loss distribution**, then use one stress or ES contribution to show how a hedge can offset portfolio losses. The benchmark raises a separate systems question. When does parallel revaluation improve a request whose total time also includes scenario generation, sorting, and serialization?
