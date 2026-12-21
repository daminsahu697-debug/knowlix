import { Navigate, Route, Routes } from 'react-router-dom';
import DashboardLayout from './layouts/DashboardLayout';
import OverviewPage from './pages/OverviewPage';
import ResearchLibraryPage from './pages/ResearchLibraryPage';
import ResearchChatPage from './pages/ResearchChatPage';
import DocumentComparisonPage from './pages/DocumentComparisonPage';
import SemanticSearchPage from './pages/SemanticSearchPage';
import AiInsightsPage from './pages/AiInsightsPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return (
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="/library" element={<ResearchLibraryPage />} />
        <Route path="/chat" element={<ResearchChatPage />} />
        <Route path="/compare" element={<DocumentComparisonPage />} />
        <Route path="/search" element={<SemanticSearchPage />} />
        <Route path="/insights" element={<AiInsightsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
