import { useCallback, useEffect, useState } from "react";
import { fetchPlayerAnalysisList } from "../data/prototypeData";
import type { PlayerAnalysisRecord } from "../types/prototype";

interface PlayerAnalysisPageProps {
  gameweek: number;
  searchQuery: string;
  onClearSearch: () => void;
}

export function PlayerAnalysisPage({
  gameweek,
  searchQuery,
  onClearSearch,
}: PlayerAnalysisPageProps) {
  const [players, setPlayers] = useState<PlayerAnalysisRecord[]>([]);
  const [selectedId, setSelectedId] = useState<string>("salah");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadPlayers = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchPlayerAnalysisList(gameweek, searchQuery)
      .then((list) => {
        setPlayers(list);
        if (list.length > 0 && !list.some((p) => p.id === selectedId)) {
          setSelectedId(list[0].id);
        }
      })
      .catch(() => setError("Failed to load player analysis data."))
      .finally(() => setLoading(false));
  }, [gameweek, searchQuery, selectedId]);

  useEffect(() => {
    loadPlayers();
  }, [loadPlayers]);

  if (loading) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading player analysis">
        <div className="h-24 rounded border border-[var(--fl-border)] bg-[var(--fl-surface)]" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="h-28 rounded border border-[var(--fl-border)] bg-[var(--fl-surface)]" />
          <div className="h-28 rounded border border-[var(--fl-border)] bg-[var(--fl-surface)]" />
          <div className="h-28 rounded border border-[var(--fl-border)] bg-[var(--fl-surface)]" />
          <div className="h-28 rounded border border-[var(--fl-border)] bg-[var(--fl-surface)]" />
        </div>
        <div className="h-64 rounded border border-[var(--fl-border)] bg-[var(--fl-surface)]" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-6">
        <p className="text-sm font-medium text-[var(--fl-negative)]">{error}</p>
        <button
          type="button"
          onClick={loadPlayers}
          className="mt-3 rounded border border-[var(--fl-border)] bg-[var(--fl-page)] px-4 py-1.5 text-sm text-[var(--fl-text)] hover:bg-[var(--fl-surface-2)]"
        >
          Retry
        </button>
      </div>
    );
  }

  if (players.length === 0) {
    return (
      <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-8 text-center">
        <h1 className="font-heading text-2xl text-[var(--fl-text)]">No matching players</h1>
        <p className="mt-2 text-sm text-[var(--fl-secondary)]">
          No players matched &ldquo;{searchQuery}&rdquo;.
        </p>
        <button
          type="button"
          onClick={onClearSearch}
          className="mt-4 rounded border border-[var(--fl-accent)] bg-[var(--fl-accent)] px-4 py-2 text-sm font-medium text-white"
        >
          Clear search
        </button>
      </div>
    );
  }

  const player = players.find((p) => p.id === selectedId) ?? players[0];
  const chartMax = 20;
  const ticks = [20, 15, 10, 5, 0];

  return (
    <div className="space-y-4">
      {/* Page Heading (Figma 11:170) */}
      <div className="flex flex-col justify-between gap-4 pb-2 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-medium tracking-[0.08em] text-[var(--fl-secondary)]">
            02 / PLAYER INTELLIGENCE
          </p>
          <h1 className="font-heading mt-1 text-4xl text-[var(--fl-text)]">Player Analysis</h1>
          <p className="mt-1.5 text-sm text-[var(--fl-secondary)]">
            Review {player.name}&rsquo;s form, underlying numbers and upcoming projections.
          </p>
        </div>

        <div className="flex flex-col gap-1 sm:min-w-60">
          <label htmlFor="player-selector" className="sr-only">
            Select player
          </label>
          <select
            id="player-selector"
            value={player.id}
            onChange={(e) => setSelectedId(e.target.value)}
            className="h-9 rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] px-3 text-sm font-medium text-[var(--fl-text)] focus:border-[var(--fl-accent)] focus:outline-none"
          >
            {players.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.clubCode})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Player Identity Card (Figma 11:1110) */}
      <section className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded border border-[var(--fl-border)] bg-[var(--fl-surface-2)] text-xs font-semibold tracking-wider text-[var(--fl-text)]">
              {player.clubCode}
            </div>
            <div>
              <h2 className="font-heading text-2xl text-[var(--fl-text)]">{player.name}</h2>
              <p className="mt-0.5 text-xs text-[var(--fl-secondary)]">
                {player.club} &nbsp;/&nbsp; {player.positionLabel} &nbsp;/&nbsp; #
                {player.shirtNumber}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface-2)] px-2.5 py-1 text-xs font-medium tabular-nums text-[var(--fl-text)]">
              £{player.price.toFixed(1)}m
            </span>
            <span className="rounded border border-[var(--fl-border)] bg-[var(--fl-page)] px-2.5 py-1 text-xs font-medium text-[var(--fl-accent)]">
              {player.availability}
            </span>
          </div>
        </div>
      </section>

      {/* 4-Column Key Statistics (Figma 11:1121) */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5">
          <div className="text-xs font-medium tracking-[0.06em] text-[var(--fl-secondary)]">
            FORM · LAST 5
          </div>
          <div className="font-heading mt-2 text-4xl tabular-nums text-[var(--fl-text)]">
            {player.formLast5.toFixed(1)}
          </div>
          <div className="mt-2 text-xs text-[var(--fl-secondary)]">
            {player.formTotalLast5} fantasy points
          </div>
        </div>

        <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5">
          <div className="text-xs font-medium tracking-[0.06em] text-[var(--fl-secondary)]">
            xG / 90
          </div>
          <div className="font-heading mt-2 text-4xl tabular-nums text-[var(--fl-text)]">
            {player.xgPer90.toFixed(2)}
          </div>
          <div className="mt-2 text-xs text-[var(--fl-secondary)]">Last 5 appearances</div>
        </div>

        <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5">
          <div className="text-xs font-medium tracking-[0.06em] text-[var(--fl-secondary)]">
            xA / 90
          </div>
          <div className="font-heading mt-2 text-4xl tabular-nums text-[var(--fl-text)]">
            {player.xaPer90.toFixed(2)}
          </div>
          <div className="mt-2 text-xs text-[var(--fl-secondary)]">Last 5 appearances</div>
        </div>

        <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5">
          <div className="text-xs font-medium tracking-[0.06em] text-[var(--fl-secondary)]">
            GW{player.gameweek} xPTS
          </div>
          <div className="font-heading mt-2 text-4xl tabular-nums text-[var(--fl-accent)]">
            {player.xpts.toFixed(1)}
          </div>
          <div className="mt-2 text-xs text-[var(--fl-secondary)]">
            {player.nextOpponentLabel} · {player.expectedMinutes} expected min
          </div>
        </div>
      </section>

      {/* Form and Projection Row (Figma 11:1138) */}
      <section className="grid gap-4 lg:grid-cols-12">
        {/* Recent Points Column Plot */}
        <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5 lg:col-span-7">
          <h3 className="font-heading text-xl text-[var(--fl-text)]">Recent points</h3>
          <p className="mt-1 text-xs text-[var(--fl-secondary)]">
            Last five appearances, including bonus
          </p>

          <div className="relative mt-6 h-52 pl-7">
            {/* Horizontal grid lines */}
            <div className="pointer-events-none absolute inset-y-0 left-7 right-0 bottom-6 flex flex-col justify-between">
              {ticks.map((tick) => (
                <div key={tick} className="relative flex items-center">
                  <span className="absolute -left-7 w-5 text-right text-[11px] tabular-nums text-[var(--fl-secondary)]">
                    {tick}
                  </span>
                  <div className="h-px w-full bg-[var(--fl-border)]" />
                </div>
              ))}
            </div>

            {/* Bars */}
            <div className="relative z-10 flex h-full items-end gap-4 pb-6">
              {player.lastFiveAppearances.map((app) => {
                const pct = Math.min(100, Math.max(4, (app.points / chartMax) * 100));
                return (
                  <div
                    key={app.gameweek}
                    className="flex h-full flex-1 flex-col items-center justify-end"
                  >
                    <div className="flex h-full w-full items-end justify-center">
                      <div
                        className="w-full max-w-14 bg-[var(--fl-accent)]"
                        style={{ height: `${pct}%` }}
                        title={`GW${app.gameweek} (${app.opponent}): ${app.points} pts, ${app.minutes} min`}
                      />
                    </div>
                    <span className="absolute -bottom-0 text-[11px] text-[var(--fl-secondary)]">
                      GW{app.gameweek}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Next Four Fixtures Table */}
        <div className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5 lg:col-span-5">
          <h3 className="font-heading text-xl text-[var(--fl-text)]">Next four fixtures</h3>
          <p className="mt-1 text-xs text-[var(--fl-secondary)]">
            Per-game expected fantasy points
          </p>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--fl-border)] text-xs text-[var(--fl-secondary)]">
                  <th className="py-2 pr-3 font-medium">Gameweek</th>
                  <th className="px-3 py-2 font-medium">Opponent</th>
                  <th className="py-2 pl-3 text-right font-medium">xPts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--fl-border)] border-b border-[var(--fl-border)]">
                {player.nextFourFixtures.map((fix) => (
                  <tr key={fix.gameweek}>
                    <td className="py-2.5 pr-3 text-[var(--fl-text)]">GW{fix.gameweek}</td>
                    <td className="px-3 py-2.5 text-[var(--fl-text)]">
                      {fix.isBlank ? (
                        <span className="text-[var(--fl-negative)]">Blank GW</span>
                      ) : (
                        `${fix.opponent} (${fix.venue})`
                      )}
                    </td>
                    <td className="py-2.5 pl-3 text-right tabular-nums text-[var(--fl-text)]">
                      {fix.xpts.toFixed(1)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {player.blankNote && (
            <p className="mt-3 text-xs text-[var(--fl-secondary)]">{player.blankNote}</p>
          )}
        </div>
      </section>

      {/* Underlying Statistics (Figma 11:1207) */}
      <section className="rounded border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5">
        <h3 className="font-heading text-xl text-[var(--fl-text)]">Underlying numbers</h3>
        <p className="mt-1 text-xs text-[var(--fl-secondary)]">
          Last five appearances · measured vs expected
        </p>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[var(--fl-border)] text-xs text-[var(--fl-secondary)]">
                <th className="py-2 pr-4 font-medium">Metric</th>
                <th className="px-4 py-2 font-medium">Total</th>
                <th className="py-2 pl-4 font-medium">Per 90</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--fl-border)] border-b border-[var(--fl-border)]">
              {player.statsTable.map((row) => (
                <tr key={row.metric}>
                  <td className="py-3 pr-4 text-[var(--fl-text)]">{row.metric}</td>
                  <td className="px-4 py-3 tabular-nums text-[var(--fl-text)]">{row.total}</td>
                  <td className="py-3 pl-4 tabular-nums text-[var(--fl-text)]">{row.per90}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Footer Strip (Figma 11:178) */}
      <div className="flex flex-col justify-between gap-2 pt-2 text-xs text-[var(--fl-secondary)] sm:flex-row">
        <span>FANTASYLAB / 2024–25 SEASON ARCHIVE</span>
        <span>{player.dataLabel} · Projections are estimates, not guarantees.</span>
      </div>
    </div>
  );
}
