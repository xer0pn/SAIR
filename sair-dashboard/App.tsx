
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

import { Signup } from './pages/Signup';
import { Login } from './pages/Login';
import { AuthProvider, useAuth } from './context/AuthContext';
import { IncidentProvider } from './context/IncidentContext';
import { CameraProvider } from './context/CameraContext';
import { SignalProvider } from './context/SignalContext';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';

// Protected Route Wrapper
const ProtectedRoute: React.FC<{
  children: React.ReactElement,
  requiredRole?: string
}> = ({ children, requiredRole }) => {
  const { isAuthenticated, loading, user } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-[#020202] flex items-center justify-center">
        <div className="w-10 h-10 border-2 border-yellow-400/30 border-t-yellow-400 rounded-full animate-spin"></div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (requiredRole && user?.role !== requiredRole) {
    return <Navigate to="/" replace />;
  }

  return children;
};

const AppRoutes: React.FC = () => {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/" element={
        <ProtectedRoute>
          <Layout />
        </ProtectedRoute>
      }>
        <Route index element={<Dashboard />} />
        <Route path="surveillance" element={<LiveSurveillance />} />
        <Route path="cameras/:id" element={<CameraDetails />} />
        <Route path="incidents" element={<IncidentLog />} />
        <Route path="map" element={<TrafficMap />} />
        <Route path="signals/:id" element={<SignalDetails />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="settings" element={
          <ProtectedRoute requiredRole="admin">
            <Settings />
          </ProtectedRoute>
        } />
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
            <Router>
              <AppRoutes />
            </Router>
            <ToastContainer
              limit={3}
              theme="dark"
              position="bottom-right"
              autoClose={4000}
              hideProgressBar={false}
              closeOnClick
              pauseOnHover
            />
          </SignalProvider>
        </CameraProvider>
      </IncidentProvider>
    </AuthProvider>
  );
};

export default App;
