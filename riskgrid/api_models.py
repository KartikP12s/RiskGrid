from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

PortfolioId = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,48}$")]


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    portfolio_id: PortfolioId = "global-macro"
    scenarios: int = Field(default=10_000, ge=1_000, le=100_000)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    horizon_days: int = Field(default=1, ge=1, le=20)
    confidence: int = Field(default=99, ge=90, le=99)
    workers: int = Field(default=4, ge=1, le=4)


class PortfolioInfo(BaseModel):
    id: str
    name: str
    as_of: str
    currency: str


class SnapshotInfo(PortfolioInfo):
    snapshot: str


class RiskMeasures(BaseModel):
    var_usd: float
    expected_shortfall_usd: float


class Notionals(BaseModel):
    gross_usd: float
    net_usd: float


class AssetClassRisk(Notionals):
    name: str
    expected_shortfall_usd: float
    factor_sensitivities: dict[str, float]


class ValuedPosition(BaseModel):
    instrument: str
    asset_class: str
    signed_usd: float
    rate_dv01_usd: float
    spread_dv01_usd: float


class Distribution(BaseModel):
    loss_edges_usd: list[float]
    counts: list[int]


class StressTest(BaseModel):
    id: str
    label: str
    shocks: dict[str, float]
    pnl_usd: float
    pnl_by_asset_class: dict[str, float]


class Timings(BaseModel):
    valuation_ms: float
    analysis_ms: float


class AnalysisReport(BaseModel):
    portfolio: SnapshotInfo
    model: str
    parameters: AnalysisRequest
    risk: RiskMeasures
    exposure: Notionals
    asset_classes: list[AssetClassRisk]
    positions: list[ValuedPosition]
    distribution: Distribution
    stress_tests: list[StressTest]
    timings: Timings
