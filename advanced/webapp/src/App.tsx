import { Routes, Route, BrowserRouter, Navigate } from 'react-router-dom';
import '@aws-amplify/ui-react/styles.css';
import './App.css';
import AppLayoutPage from './pages/applayout';
import TopPage from './pages/top';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AppLayoutPage />}>
          <>
            <Route index element={<TopPage />} />
          </>
        </Route>
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
