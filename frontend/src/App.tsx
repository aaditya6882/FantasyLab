import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { ThemeProvider } from "./context/ThemeContext";
import { ComingSoonPage } from "./pages/ComingSoonPage";
import PlayerDetailPage from "./pages/PlayerDetailPage";
import PlayerPredictionsPage from "./pages/PlayerPredictionsPage";
import SettingsPage from "./pages/SettingsPage";

export function App() {
  const [gameweek, setGameweek] = useState(3);
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Navigate to="/player-analysis" replace />} />
          <Route
            path="/player-analysis"
            element={
              <AppShell gameweek={gameweek} onGameweekChange={setGameweek}>
                <PlayerPredictionsPage gameweek={gameweek} />
              </AppShell>
            }
          />
          <Route
            path="/player-analysis/:playerCode/:round"
            element={
              <AppShell gameweek={gameweek} onGameweekChange={setGameweek}>
                <PlayerDetailPage />
              </AppShell>
            }
          />
          <Route
            path="/settings"
            element={
              <AppShell gameweek={gameweek} onGameweekChange={setGameweek}>
                <SettingsPage />
              </AppShell>
            }
          />
          <Route
            path="/coming-soon"
            element={
              <AppShell gameweek={gameweek} onGameweekChange={setGameweek}>
                <ComingSoonPage />
              </AppShell>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
