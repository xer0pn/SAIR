
import React from 'react';
import { HashRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { Layout } from './components/Layout';
import { Dashboard } from './pages/Dashboard';
import { LiveSurveillance } from './pages/LiveSurveillance';
import { CameraDetails } from './pages/CameraDetails';
import { IncidentLog } from './pages/IncidentLog';
import { TrafficMap } from './pages/TrafficMap';
import { Analytics } from './pages/Analytics';
import { Settings } from './pages/Settings';
import { SignalDetails } from './pages/SignalDetails';
import { SystemAlerts } from './pages/SystemAlerts';
import { Login } from './pages/Login';
import { ToastContainer } from 'react-toastify';
import { AuthProvider, useAuth } from './context/AuthContext';
import { CameraProvider } from './context/CameraContext';
import { IncidentProvider } from './context/IncidentContext';
import { SignalProvider } from './context/SignalContext';
import { AlertProvider } from './context/AlertContext';

// Protected Route Wrapper
const ProtectedRoute: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
};

const AppRoutes: React.FC = () => {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={
        <ProtectedRoute>
          <Layout />
        </ProtectedRoute>
      }>
        <Route index element={<Dashboard />} />
        <Route path="surveillance" element={<LiveSurveillance />} />
        <Route path="cameras/:id" element={<CameraDetails />} />
        <Route path="incidents" element={<IncidentLog />} />
        <Route path="alerts" element={<SystemAlerts />} />
        <Route path="map" element={<TrafficMap />} />
        <Route path="signals/:id" element={<SignalDetails />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

const App: React.FC = () => {
  return (
    <AuthProvider>
      <IncidentProvider>
        <CameraProvider>
          <SignalProvider>
            <AlertProvider>
              <Router>
                <AppRoutes />
              </Router>
              <ToastContainer limit={3} />
            </AlertProvider>
          </SignalProvider>
        </CameraProvider>
      </IncidentProvider>
    </AuthProvider>
  );
};

export default App;
