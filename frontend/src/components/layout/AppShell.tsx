import type { ReactNode } from "react";
import { AppNavbar } from "./AppNavbar";

interface AppShellProps {
  gameweek: number;
  currentGameweek?: number | null;
  gameweeks?: number[];
  onGameweekChange: (gw: number) => void;
  children: ReactNode;
}

export function AppShell({
  gameweek,
  currentGameweek,
  gameweeks,
  onGameweekChange,
  children,
}: AppShellProps) {
  return (
    <div className="min-h-screen bg-[var(--fl-page)] text-[var(--fl-text)] transition-colors">
      <AppNavbar
        gameweek={gameweek}
        currentGameweek={currentGameweek}
        gameweeks={gameweeks}
        onGameweekChange={onGameweekChange}
      />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>
    </div>
  );
}
