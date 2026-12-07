import { useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const DEFAULT = {
  portfolio_id: 'global-macro', scenarios: 10000, seed: 42,
  horizon_days: 1, confidence: 99, workers: 4,
};
const dollars = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', maximumFractionDigits: 0,
});
const compact = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', notation: 'compact', maximumFractionDigits: 2,
});
const integer = new Intl.NumberFormat('en-US');
const percent = new Intl.NumberFormat('en-US', {
  style: 'percent', maximumFractionDigits: 1,
});
const shockLabels = {
  equity_return: 'Equities', rates_change: 'Treasury yields', credit_spread_change: 'Credit spreads',
  usd_return: 'USD', commodity_return: 'Commodities',
};

async function getJSON(path, options) {
  const response = await fetch('/api/v1' + path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    if (Array.isArray(body.detail)) {
      throw new Error(body.detail.map(item => item.loc.at(-1) + ' · ' + item.msg).join(' / '));
    }
    throw new Error(body.detail || `Request failed (HTTP ${response.status}).`);
  }
  return response.json();
}

function LossChart({ distribution, valueAtRisk, confidence }) {
  const { loss_edges_usd: edges, counts } = distribution;
  const first = edges[0];
  const span = edges.at(-1) - first;
  const maximum = Math.max(...counts);
  const marker = Math.max(0, Math.min(100, (valueAtRisk - first) / span * 100));
  return (
    <section className="panel distribution" aria-labelledby="distribution">
      <div className="section-heading">
        <div>
          <h2 id="distribution">Simulated loss distribution</h2>
          <p>Positive values represent portfolio losses.</p>
        </div>
        <span className="legend"><i /> {confidence}% VaR</span>
      </div>
      <div className="chart" role="img" aria-label={`Loss histogram for ${integer.format(
        counts.reduce((sum, count) => sum + count, 0),
      )} scenarios. ${confidence}% VaR is ${dollars.format(valueAtRisk)}.`}>
        <div className="chart-axis" aria-hidden="true">
          <span>{integer.format(maximum)}</span><span>{integer.format(Math.round(maximum / 2))}</span><span>0</span>
        </div>
        <div className="chart-main" aria-hidden="true">
          <div className="plot">
            <div className="bars" style={{ gridTemplateColumns: `repeat(${counts.length}, minmax(0, 1fr))` }}>
              {counts.map((count, index) => (
                <div key={index} className={edges[index] >= valueAtRisk ? 'bar tail' : 'bar'}
                  style={{ height: `${count / maximum * 100}%` }}
                  title={`${compact.format(edges[index])} to ${compact.format(edges[index + 1])} · ${count} scenarios`} />
              ))}
            </div>
            <div className="marker" style={{ left: `${marker}%` }} />
          </div>
          <div className="chart-labels">
            <span>{compact.format(first)}</span><span>{compact.format(first + span / 2)}</span>
            <span>{compact.format(edges.at(-1))}</span>
          </div>
        </div>
      </div>
    </section>
  );
}

function Exposure({ assetClasses }) {
  const largest = Math.max(...assetClasses.map(asset => asset.gross_usd)) || 1;
  return (
    <section className="panel" aria-labelledby="exposure">
      <div className="section-heading">
        <div><h2 id="exposure">Asset class exposure</h2><p>Gross and net notional in USD.</p></div>
      </div>
      <table className="exposure-table">
        <thead><tr><th scope="col">Asset class</th><th scope="col">Gross</th><th scope="col">Net</th></tr></thead>
        <tbody>{assetClasses.map(asset => (
          <tr key={asset.name}>
            <th scope="row">{asset.name}
              <span className="exposure-track"><i style={{ width: `${asset.gross_usd / largest * 100}%` }} /></span>
            </th>
            <td>{compact.format(asset.gross_usd)}</td><td>{compact.format(asset.net_usd)}</td>
          </tr>
        ))}</tbody>
      </table>
    </section>
  );
}

function StressTests({ scenarios }) {
  return (
    <section className="panel" aria-labelledby="stress">
      <div className="section-heading"><div><h2 id="stress">Stress scenarios</h2>
        <p>Fixed shocks applied to the same position snapshot.</p></div></div>
      {scenarios.map(scenario => (
        <details className="stress-row" key={scenario.id}>
          <summary><span>{scenario.label}</span>
            <strong className={scenario.pnl_usd < 0 ? 'negative' : 'positive'}>{dollars.format(scenario.pnl_usd)}</strong>
          </summary>
          <div className="stress-detail">
            <dl><dt>Factor shocks</dt>{Object.entries(scenario.shocks).map(([factor, value]) => (
              <div key={factor}><dt>{shockLabels[factor]}</dt>
                <dd>{factor.endsWith('_change') ? `${Math.round(value * 10000)} bp` : percent.format(value)}</dd></div>
            ))}</dl>
            <dl><dt>P&L by asset class</dt>{Object.entries(scenario.pnl_by_asset_class).map(([asset, value]) => (
              <div key={asset}><dt>{asset}</dt><dd>{dollars.format(value)}</dd></div>
            ))}</dl>
          </div>
        </details>
      ))}
    </section>
  );
}

function DetailTables({ assets, positions }) {
  return (
    <section className="panel table-panel">
      <details>
        <summary>Expected shortfall attribution</summary>
        <p>Each contribution uses the same portfolio-loss tail. A negative value offsets tail losses.</p>
        <table>
          <thead><tr><th scope="col">Asset class</th><th scope="col">Expected shortfall contribution</th></tr></thead>
          <tbody>{assets.map(asset => (
            <tr key={asset.name}><th scope="row">{asset.name}</th>
              <td>{dollars.format(asset.expected_shortfall_usd)}</td></tr>
          ))}</tbody>
        </table>
      </details>
      <details>
        <summary>Position sensitivities</summary>
        <p>DV01 is the dollar loss for a one-basis-point rise in the corresponding yield or spread.</p>
        <div className="table-scroll"><table>
          <thead><tr><th scope="col">Instrument</th><th scope="col">Asset class</th><th scope="col">Signed notional</th>
            <th scope="col">Rate DV01</th><th scope="col">Spread DV01</th></tr></thead>
          <tbody>{positions.map(position => (
            <tr key={position.instrument}><th scope="row">{position.instrument}</th><td>{position.asset_class}</td>
              <td>{dollars.format(position.signed_usd)}</td><td>{dollars.format(position.rate_dv01_usd)}</td>
              <td>{dollars.format(position.spread_dv01_usd)}</td></tr>
          ))}</tbody>
        </table></div>
      </details>
    </section>
  );
}

function App() {
  const [form, setForm] = useState(DEFAULT);
  const [portfolios, setPortfolios] = useState([{ id: 'global-macro', name: 'Global Macro' }]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const run = useCallback(async (parameters) => {
    setLoading(true);
    setError('');
    try {
      setResult(await getJSON('/analysis', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(parameters),
      }));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    getJSON('/portfolios').then(setPortfolios).catch(failure => setError(failure.message));
    run(DEFAULT);
  }, [run]);

  const update = (name, value) => setForm(current => ({ ...current, [name]: value }));
  const dirty = result && Object.entries(form).some(([key, value]) => value !== result.parameters[key]);
  const portfolioName = result?.portfolio.name || 'Portfolio overview';

  return (
    <>
      <header className="topbar"><div className="shell topbar-inner">
        <div className="brand"><span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>RiskGrid</div>
        <a href="/docs">API reference <span aria-hidden="true">↗</span></a>
      </div></header>
      <main className="shell">
        <div className="page-heading">
          <div><h1>{portfolioName}</h1><p>Portfolio risk analysis</p></div>
          {result && <div className="snapshot">
            <span>Synthetic positions</span><span>As of <time>{result.portfolio.as_of}</time> · USD</span>
          </div>}
        </div>
        <form className="controls panel" onSubmit={event => { event.preventDefault(); run(form); }}>
          <label>Portfolio
            <select value={form.portfolio_id} onChange={event => update('portfolio_id', event.target.value)}>
              {portfolios.map(portfolio => <option key={portfolio.id} value={portfolio.id}>{portfolio.name}</option>)}
            </select>
          </label>
          <label>Horizon
            <select value={form.horizon_days} onChange={event => update('horizon_days', +event.target.value)}>
              <option value="1">1 day</option><option value="5">5 days</option>
              <option value="10">10 days</option><option value="20">20 days</option>
            </select>
          </label>
          <label>Confidence
            <select value={form.confidence} onChange={event => update('confidence', +event.target.value)}>
              <option value="95">95%</option><option value="97">97%</option><option value="99">99%</option>
            </select>
          </label>
          <label>Scenarios
            <select value={form.scenarios} onChange={event => update('scenarios', +event.target.value)}>
              <option value="1000">1,000</option><option value="10000">10,000</option>
              <option value="50000">50,000</option><option value="100000">100,000</option>
            </select>
          </label>
          <button type="submit" disabled={loading}>{loading ? 'Running…' : 'Run analysis'}</button>
        </form>
        <div className="status" aria-live="polite">
          {error ? <p role="alert">{error}</p> : dirty && !loading ? 'Settings changed. Run analysis to update the results.' : null}
        </div>
        {result && <>
          <section className="metrics" aria-label="Risk summary">
            <div className="metric primary"><h2>Value at risk</h2><strong>{dollars.format(result.risk.var_usd)}</strong>
              <span>{result.parameters.confidence}% confidence · {result.parameters.horizon_days}d horizon</span></div>
            <div className="metric primary"><h2>Expected shortfall</h2>
              <strong>{dollars.format(result.risk.expected_shortfall_usd)}</strong>
              <span>Mean loss in the worst {100 - result.parameters.confidence}%</span></div>
            <div className="metric"><h2>Gross notional</h2><strong>{compact.format(result.exposure.gross_usd)}</strong>
              <span>{result.positions.length} positions</span></div>
            <div className="metric"><h2>Net notional</h2><strong>{compact.format(result.exposure.net_usd)}</strong>
              <span>Signed USD exposure</span></div>
          </section>
          <div className="content-grid">
            <LossChart distribution={result.distribution} valueAtRisk={result.risk.var_usd}
              confidence={result.parameters.confidence} />
            <Exposure assetClasses={result.asset_classes} />
          </div>
          <div className="content-grid details-grid">
            <StressTests scenarios={result.stress_tests} />
            <DetailTables assets={result.asset_classes} positions={result.positions} />
          </div>
          <footer>
            <span>{integer.format(result.parameters.scenarios)} scenarios · Seed {result.parameters.seed}
              {' · '}{result.parameters.workers} workers</span>
            <span>Model {result.model} · Snapshot <code title={result.portfolio.snapshot}>
              {result.portfolio.snapshot.slice(0, 12)}</code></span>
            <span>Engine {result.timings.analysis_ms.toFixed(2)} ms</span>
          </footer>
        </>}
      </main>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
