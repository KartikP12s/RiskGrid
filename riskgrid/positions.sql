BEGIN IMMEDIATE;

CREATE TABLE IF NOT EXISTS portfolios (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    as_of TEXT NOT NULL,
    currency TEXT NOT NULL CHECK (currency = 'USD')
);

CREATE TABLE IF NOT EXISTS positions (
    portfolio_id TEXT NOT NULL REFERENCES portfolios(id),
    instrument TEXT NOT NULL,
    asset_class TEXT NOT NULL CHECK (asset_class IN ('Equities', 'Rates', 'Credit', 'FX', 'Commodities')),
    signed_usd REAL NOT NULL,
    equity_beta REAL NOT NULL,
    rate_duration REAL NOT NULL,
    spread_duration REAL NOT NULL,
    usd_beta REAL NOT NULL,
    commodity_beta REAL NOT NULL,
    PRIMARY KEY (portfolio_id, instrument)
);

INSERT OR IGNORE INTO portfolios VALUES
    ('global-macro', 'Global Macro', '2027-06-01', 'USD'),
    ('defensive', 'Defensive Allocation', '2027-06-01', 'USD');

INSERT OR IGNORE INTO positions VALUES
    ('global-macro', 'US Large Cap',       'Equities',     12500000, 1.00,  0.0, 0.0,  0.00,  0.00),
    ('global-macro', 'EU Industrials',     'Equities',      7200000, 1.12,  0.0, 0.0, -0.45,  0.08),
    ('global-macro', 'EM Equity Hedge',    'Equities',     -4800000, 1.26,  0.0, 0.0, -0.60,  0.12),
    ('global-macro', 'US Treasury 10Y',    'Rates',        17600000, 0.00,  8.1, 0.0,  0.00,  0.00),
    ('global-macro', 'US Treasury 2Y',     'Rates',        -8400000, 0.00,  1.9, 0.0,  0.00,  0.00),
    ('global-macro', 'USD IG Corporates',  'Credit',       13200000, 0.05,  5.1, 4.7,  0.00,  0.00),
    ('global-macro', 'USD HY Hedge',       'Credit',       -5200000, 0.12,  2.7, 3.8,  0.00,  0.08),
    ('global-macro', 'EUR/USD Forward',    'FX',            6500000, 0.00,  0.0, 0.0, -1.00,  0.00),
    ('global-macro', 'USD/JPY Forward',    'FX',            3200000, 0.00,  0.0, 0.0,  0.90,  0.00),
    ('global-macro', 'Crude Oil Future',   'Commodities',   3800000, 0.05,  0.0, 0.0, -0.10,  1.00),
    ('global-macro', 'Gold Futures Hedge','Commodities',   -2100000, 0.00,  0.0, 0.0, -0.35,  0.35),
    ('defensive', 'US Low Vol Equity',    'Equities',      4300000, 0.65,  0.0, 0.0,  0.00,  0.00),
    ('defensive', 'US Treasury 5Y',       'Rates',        11200000, 0.00,  4.6, 0.0,  0.00,  0.00),
    ('defensive', 'US Treasury 30Y',      'Rates',         3500000, 0.00, 17.0, 0.0,  0.00,  0.00),
    ('defensive', 'Short Duration IG',    'Credit',        4200000, 0.02,  2.0, 1.8,  0.00,  0.00),
    ('defensive', 'EUR/USD Forward',      'FX',           -1100000, 0.00,  0.0, 0.0, -1.00,  0.00),
    ('defensive', 'Gold Future',          'Commodities',   1750000, 0.00,  0.0, 0.0, -0.35,  0.35);

PRAGMA user_version = 1;
COMMIT;
