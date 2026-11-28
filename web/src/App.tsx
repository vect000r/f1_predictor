import { Route, Routes } from 'react-router'
import Layout from './components/layout/Layout'
import AboutPage from './pages/AboutPage'
import DriverPage from './pages/DriverPage'
import DriversPage from './pages/DriversPage'
import HomePage from './pages/HomePage'
import NotFoundPage from './pages/NotFoundPage'
import PredictionsPage from './pages/PredictionsPage'
import RacePage from './pages/RacePage'
import SchedulePage from './pages/SchedulePage'
import StandingsPage from './pages/StandingsPage'

function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="schedule" element={<SchedulePage />} />
        <Route path="races/:season/:round" element={<RacePage />} />
        <Route path="standings" element={<StandingsPage />} />
        <Route path="drivers" element={<DriversPage />} />
        <Route path="drivers/:driverId" element={<DriverPage />} />
        <Route path="predictions" element={<PredictionsPage />} />
        <Route path="about" element={<AboutPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}

export default App
