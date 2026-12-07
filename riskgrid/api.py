"""FastAPI surface for the position store and scenario engine."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi import Path as RoutePath
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from riskgrid.api_models import AnalysisReport, AnalysisRequest, PortfolioInfo
from riskgrid.engine import MODEL, analyze
from riskgrid.store import initialize, list_portfolios, load_portfolio


def create_app(db_path: Path | None = None) -> FastAPI:
    database = db_path or Path(os.environ.get("RISKGRID_DB", "riskgrid.sqlite3"))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        initialize(database)
        yield

    app = FastAPI(title="RiskGrid", version="1.0.0", lifespan=lifespan)

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "model": MODEL}

    @app.get("/api/v1/portfolios", response_model=list[PortfolioInfo])
    def portfolios() -> list[dict[str, str]]:
        return list_portfolios(database)

    @app.get("/api/v1/portfolios/{portfolio_id}/positions")
    def positions(portfolio_id: str = RoutePath(pattern=r"^[a-z0-9-]{1,48}$")) -> dict:
        portfolio = load_portfolio(database, portfolio_id)
        if portfolio is None:
            raise HTTPException(status_code=404, detail="Portfolio not found.")
        return {"snapshot": portfolio.snapshot, "positions": portfolio.positions}

    @app.post("/api/v1/analysis", response_model=AnalysisReport)
    def analysis(request: AnalysisRequest) -> dict:
        portfolio = load_portfolio(database, request.portfolio_id)
        if portfolio is None:
            raise HTTPException(status_code=404, detail="Portfolio not found.")
        return analyze(
            portfolio,
            request.scenarios,
            request.seed,
            request.horizon_days,
            request.confidence,
            request.workers,
        )

    dashboard = Path(__file__).resolve().parent.parent / "dashboard" / "dist"
    if (dashboard / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dashboard / "assets"), name="assets")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(dashboard / "index.html")

    return app


app = create_app()
