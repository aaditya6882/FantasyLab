import { useEffect, useMemo, useState } from 'react'

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api'
const positions = ['ALL', 'GK', 'DEF', 'MID', 'FWD']
const PAGE_SIZE = 25
const numberFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })

function Icon({ name, size = 18 }) {
  const paths = {
    grid: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1.5" />
        <rect x="14" y="3" width="7" height="7" rx="1.5" />
        <rect x="3" y="14" width="7" height="7" rx="1.5" />
        <rect x="14" y="14" width="7" height="7" rx="1.5" />
      </>
    ),
    users: (
      <>
        <path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
        <circle cx="10" cy="7" r="4" />
        <path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" />
      </>
    ),
    chart: (
      <>
        <path d="M4 19V5M4 19h17" />
        <path d="m7 15 4-4 3 2 6-7" />
      </>
    ),
    search: (
      <>
        <circle cx="11" cy="11" r="7" />
        <path d="m20 20-4-4" />
      </>
    ),
    moon: <path d="M20.9 13A9 9 0 0 1 11 3.1 9 9 0 1 0 20.9 13Z" />,
    sun: (
      <>
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2m0 16v2m10-10h-2M4 12H2m17.07 7.07-1.42-1.42M6.35 6.35 4.93 4.93m14.14 0-1.42 1.42M6.35 17.65l-1.42 1.42" />
      </>
    ),
    arrow: <path d="M7 17 17 7M7 7h10v10" />,
    chevron: <path d="m9 18 6-6-6-6" />,
  }

  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[name]}
    </svg>
  )
}

function App() {
  const [predictions, setPredictions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [position, setPosition] = useState('ALL')
  const [round, setRound] = useState('all')
  const [query, setQuery] = useState('')
  const [darkMode, setDarkMode] = useState(false)
  const [page, setPage] = useState(1)

  useEffect(() => {
    const controller = new AbortController()

    fetch(`${API_BASE}/predictions`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) {
          const body = await response.json().catch(() => ({}))
          throw new Error(body.detail || 'Could not load player predictions.')
        }
        return response.json()
      })
      .then((data) => {
        setPredictions(data)
        if (data.length) {
          const firstRound = data.reduce((minimum, item) => Math.min(minimum, item.round), Infinity)
          setRound(String(firstRound))
        }
        setError('')
      })
      .catch((fetchError) => {
        if (fetchError.name !== 'AbortError') {
          setError(fetchError.message || 'Could not load predictions. Please try again.')
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })

    return () => controller.abort()
  }, [])

  const rounds = useMemo(
    () => [...new Set(predictions.map((item) => item.round))].sort((a, b) => a - b),
    [predictions],
  )

  const filtered = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase()
    return predictions
      .filter((item) => position === 'ALL' || item.position === position)
      .filter((item) => round === 'all' || item.round === Number(round))
      .filter(
        (item) =>
          !normalizedQuery ||
          item.name.toLowerCase().includes(normalizedQuery) ||
          item.position.toLowerCase().includes(normalizedQuery),
      )
      .sort((a, b) => b.expected_points - a.expected_points)
  }, [predictions, position, round, query])

  const topPick = filtered[0]
  const maxPoints = Math.max(...filtered.map((item) => item.expected_points), 1)
  const pageCount = Math.ceil(filtered.length / PAGE_SIZE)
  const firstItem = (page - 1) * PAGE_SIZE
  const visiblePredictions = filtered.slice(firstItem, firstItem + PAGE_SIZE)
  const averagePoints = filtered.length
    ? filtered.reduce((total, item) => total + item.expected_points, 0) / filtered.length
    : 0

  return (
    <div className={`app-shell${darkMode ? ' dark' : ''}`}>
      <aside className="sidebar">
        <a className="brand" href="#predictions" aria-label="FantasyLab home">
          <span className="brand-mark">F</span>
          <span className="brand-name">fantasy<span>lab</span></span>
        </a>

        <div className="sidebar-label">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          <a className="nav-item active" href="#predictions" aria-current="page">
            <Icon name="grid" />
            <span>Predictions</span>
          </a>
          <a className="nav-item muted" href="#predictions" aria-disabled="true">
            <Icon name="users" />
            <span>Squad builder</span>
            <span className="soon-label">SOON</span>
          </a>
          <a className="nav-item muted" href="#predictions" aria-disabled="true">
            <Icon name="chart" />
            <span>Backtesting</span>
          </a>
        </nav>

        <div className="sidebar-bottom">
          <div className="season-label">CURRENT SEASON</div>
          <div className="season-value"><span className="season-dot" /> 2026 / 27</div>
          <div className="sidebar-note">Built for better decisions.</div>
        </div>
      </aside>

      <main className="main-content" id="predictions">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <Icon name="chevron" size={14} />
            <strong>Predictions</strong>
          </div>
          <div className="topbar-actions">
            <span className={`model-status${error ? ' status-error' : ''}`}>
              <span className="status-dot" />
              {loading ? 'LOADING' : error ? 'UNAVAILABLE' : 'PREDICTIONS READY'}
            </span>
            <button
              className="icon-button theme-toggle"
              type="button"
              aria-label={`Switch to ${darkMode ? 'light' : 'dark'} theme`}
              onClick={() => setDarkMode((current) => !current)}
            >
              <Icon name={darkMode ? 'sun' : 'moon'} size={17} />
            </button>
            <div className="avatar" aria-label="Your profile">A</div>
          </div>
        </header>

        <section className="page-content">
          <div className="page-heading">
            <div>
              <div className="eyebrow"><span className="eyebrow-line" /> THE NUMBERS BEHIND YOUR NEXT MOVE</div>
              <h1>Player predictions<span className="heading-period">.</span></h1>
              <p className="page-description">
                Every pick comes with a points forecast and a range of possible outcomes.
              </p>
            </div>
            <label className="round-select-wrap">
              <span>GAMEWEEK</span>
              <select
                value={round}
                onChange={(event) => {
                  setRound(event.target.value)
                  setPage(1)
                }}
              >
                <option value="all">All gameweeks</option>
                {rounds.map((gameweek) => (
                  <option value={gameweek} key={gameweek}>Gameweek {gameweek}</option>
                ))}
              </select>
            </label>
          </div>

          <div className="summary-grid">
            <article className="summary-card">
              <div className="summary-topline">
                <span>PLAYERS IN VIEW</span>
                <span className="summary-icon"><Icon name="users" size={16} /></span>
              </div>
              <div className="summary-value">{loading ? '—' : filtered.length}</div>
              <div className="summary-caption">Across all positions</div>
            </article>
            <article className="summary-card featured-card">
              <div className="summary-topline">
                <span>TOP PROJECTION</span>
                <span className="summary-icon"><Icon name="arrow" size={16} /></span>
              </div>
              <div className="summary-value">
                {loading ? '—' : topPick ? numberFormat.format(topPick.expected_points) : '—'}
                <span className="value-unit"> pts</span>
              </div>
              <div className="summary-caption">{topPick ? topPick.name : 'No players to show'}</div>
            </article>
            <article className="summary-card">
              <div className="summary-topline">
                <span>AVERAGE FORECAST</span>
                <span className="summary-icon"><Icon name="chart" size={16} /></span>
              </div>
              <div className="summary-value">
                {loading ? '—' : numberFormat.format(averagePoints)}
                <span className="value-unit"> pts</span>
              </div>
              <div className="summary-caption">Expected points per player</div>
            </article>
          </div>

          <section className="predictions-panel" aria-labelledby="projection-title">
            <div className="panel-heading">
              <div>
                <div className="panel-kicker">FORECAST BOARD</div>
                <h2 id="projection-title">Points outlook</h2>
                <p>Ranked by expected points, with the model’s uncertainty range.</p>
              </div>
              <label className="search-field">
                <Icon name="search" size={17} />
                <input
                  type="search"
                  placeholder="Find a player"
                  value={query}
                  onChange={(event) => {
                    setQuery(event.target.value)
                    setPage(1)
                  }}
                  aria-label="Search players"
                />
                <kbd>/</kbd>
              </label>
            </div>

            <div className="position-tabs" role="group" aria-label="Filter by position">
              {positions.map((item) => (
                <button
                  className={`position-tab${position === item ? ' selected' : ''}`}
                  key={item}
                  type="button"
                  aria-pressed={position === item}
                  onClick={() => {
                    setPosition(item)
                    setPage(1)
                  }}
                >
                  {item === 'ALL' ? 'All players' : item}
                </button>
              ))}
            </div>

            <div className="table-scroll">
              <table className="prediction-table">
                <thead>
                  <tr>
                    <th scope="col">PLAYER</th>
                    <th scope="col">POSITION</th>
                    <th scope="col">FIXTURES</th>
                    <th scope="col">EXPECTED POINTS</th>
                    <th scope="col">PREDICTION RANGE</th>
                  </tr>
                </thead>
                <tbody>
                  {loading && (
                    <tr><td className="table-message" colSpan="5">Loading player predictions…</td></tr>
                  )}
                  {!loading && error && (
                    <tr><td className="table-message error-message" colSpan="5">{error}</td></tr>
                  )}
                  {!loading && !error && visiblePredictions.map((item, index) => (
                    <tr key={`${item.player_code}-${item.round}`}>
                      <td>
                        <div className="player-cell">
                          <span className={`player-rank${firstItem + index < 3 ? ' rank-highlight' : ''}`}>
                            {String(firstItem + index + 1).padStart(2, '0')}
                          </span>
                          <div>
                            <span className="player-name">{item.name}</span>
                            <span className="player-id">ID {item.player_code}</span>
                          </div>
                        </div>
                      </td>
                      <td><span className={`position-pill position-${item.position.toLowerCase()}`}>{item.position}</span></td>
                      <td>
                        <span className="fixture-count">{item.fixtures}</span>
                        <span className="fixture-label">{item.fixtures === 1 ? ' match' : ' matches'}</span>
                      </td>
                      <td>
                        <div className="points-cell">
                          <span className="points-value">{numberFormat.format(item.expected_points)}</span>
                          <span className="points-track">
                            <span style={{ width: `${Math.min((item.expected_points / maxPoints) * 100, 100)}%` }} />
                          </span>
                        </div>
                      </td>
                      <td>
                        <span className="range-value">
                          {numberFormat.format(item.lower_bound)} <span>—</span> {numberFormat.format(item.upper_bound)}
                          <small> pts</small>
                        </span>
                      </td>
                    </tr>
                  ))}
                  {!loading && !error && filtered.length === 0 && (
                    <tr>
                      <td className="table-message" colSpan="5">
                        {predictions.length ? 'No players match those filters.' : 'No predictions are available for this season yet.'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            <footer className="table-footer">
              <span>Forecasts are estimates, not guarantees.</span>
              <div className="table-pagination">
                <span>{loading ? 'Loading…' : `${filtered.length ? firstItem + 1 : 0}–${Math.min(firstItem + PAGE_SIZE, filtered.length)} of ${filtered.length}`}</span>
                <button
                  type="button"
                  aria-label="Previous page"
                  disabled={page <= 1}
                  onClick={() => setPage((current) => Math.max(current - 1, 1))}
                >
                  Previous
                </button>
                <button
                  type="button"
                  aria-label="Next page"
                  disabled={page >= pageCount}
                  onClick={() => setPage((current) => Math.min(current + 1, pageCount))}
                >
                  Next
                </button>
              </div>
            </footer>
          </section>
          <footer className="page-footer">
            <span>FANTASYLAB</span>
            <span>Make the call. Know the range.</span>
          </footer>
        </section>
      </main>
    </div>
  )
}

export default App
