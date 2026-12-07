"""Load a consistent, fingerprinted position snapshot from SQLite."""

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

ASSET_CLASSES = ("Equities", "Rates", "Credit", "FX", "Commodities")
SEED_SQL = Path(__file__).with_name("positions.sql")


@dataclass(frozen=True, slots=True)
class Position:
    instrument: str
    asset_class: str
    signed_usd: float
    equity_beta: float
    rate_duration: float
    spread_duration: float
    usd_beta: float
    commodity_beta: float

    def sensitivities(self) -> tuple[float, ...]:
        """Dollar P&L per unit of each factor, in model order."""
        return (
            self.signed_usd * self.equity_beta,
            -self.signed_usd * self.rate_duration,
            -self.signed_usd * self.spread_duration,
            self.signed_usd * self.usd_beta,
            self.signed_usd * self.commodity_beta,
        )


@dataclass(frozen=True, slots=True)
class Portfolio:
    id: str
    name: str
    as_of: str
    currency: str
    snapshot: str
    positions: tuple[Position, ...]


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            connection.executescript(SEED_SQL.read_text())
        elif version != 1:
            raise RuntimeError(f"Unsupported position database schema version {version}")


def list_portfolios(path: Path) -> list[dict[str, str]]:
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute("SELECT * FROM portfolios ORDER BY name")]


def load_portfolio(path: Path, portfolio_id: str) -> Portfolio | None:
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        connection.execute("BEGIN")
        book = connection.execute(
            "SELECT id, name, as_of, currency FROM portfolios WHERE id = ?", (portfolio_id,)
        ).fetchone()
        if book is None:
            return None
        rows = connection.execute(
            """
            SELECT instrument, asset_class, signed_usd, equity_beta, rate_duration,
                   spread_duration, usd_beta, commodity_beta
            FROM positions WHERE portfolio_id = ? ORDER BY instrument
            """,
            (portfolio_id,),
        ).fetchall()
    fingerprint = hashlib.sha256(
        json.dumps([book, rows], separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    return Portfolio(*book, fingerprint, tuple(Position(*row) for row in rows))
