import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ProtectedRoute } from './components/ProtectedRoute';
import { Login } from './components/Login';
import { SuperAdminDashboard } from './components/SuperAdminDashboard';
import { SubAdminDashboard } from './components/SubAdminDashboard';
import { UserDashboard } from './components/UserDashboard';
import { VoiceRoom } from './components/VoiceRoom';
import { ProfilePage } from './components/ProfilePage';
import { LeaderboardPage } from './components/LeaderboardPage';
import { BottomNav } from './components/BottomNav';
import { Toaster } from './components/ui/sonner';
import './App.css';

const DashboardRouter = () => {
  const { user } = useAuth();
  if (!user) return null;
  if (user.role === 'super_admin') return <SuperAdminDashboard />;
  if (user.role === 'sub_admin') return <SubAdminDashboard />;
  return <UserDashboard />;
};

const AppLayout = () => {
  const { user } = useAuth();
  const location = useLocation();
  const hideNav = location.pathname === '/login' || location.pathname.startsWith('/room/');

  return (
    <>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<ProtectedRoute><DashboardRouter /></ProtectedRoute>} />
        <Route path="/admin" element={<ProtectedRoute><DashboardRouter /></ProtectedRoute>} />
        <Route path="/room/:roomId" element={<ProtectedRoute><VoiceRoom /></ProtectedRoute>} />
        <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
        <Route path="/leaderboard" element={<ProtectedRoute><LeaderboardPage /></ProtectedRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      {user && !hideNav && <BottomNav />}
    </>
  );
};

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppLayout />
      </BrowserRouter>
      <Toaster position="top-right" theme="dark" richColors />
    </AuthProvider>
  );
}

export default App;
