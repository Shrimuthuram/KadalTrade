import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest } from './api';
import Layout from './components/Layout';
import LandingPage from './pages/LandingPage';
import { LoginPage, RegisterPage } from './pages/AuthPages';
import DashboardPage from './pages/DashboardPage';
import CatchBoardPage from './pages/CatchBoardPage';
import ManageCatchesPage from './pages/ManageCatchesPage';
import CheckoutPage from './pages/CheckoutPage';
import OrdersPage from './pages/OrdersPage';
import ChallansPage from './pages/ChallansPage';
import AnalyticsPage from './pages/AnalyticsPage';
import NotificationsPage from './pages/NotificationsPage';
import ProfilePage from './pages/ProfilePage';

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('kadaltrade_theme') || 'light');
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('kadaltrade_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [page, setPage] = useState(() => (localStorage.getItem('kadaltrade_token') ? 'dashboard' : 'landing'));
  const [catches, setCatches] = useState([]);
  const [orders, setOrders] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [selectedLot, setSelectedLot] = useState(null);
  const [apiError, setApiError] = useState('');

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('kadaltrade_theme', theme);
  }, [theme]);

  const loadCatches = useCallback(async () => {
    try {
      const data = await apiRequest('/catches');
      setCatches(data.items || []);
      setApiError('');
    } catch (err) {
      setApiError(`Unable to reach KadalTrade API: ${err.message}`);
    }
  }, []);

  const loadProtectedData = useCallback(async () => {
    if (!localStorage.getItem('kadaltrade_token')) return;
    try {
      const [ordRes, notifRes] = await Promise.all([
        apiRequest('/orders'),
        apiRequest('/notifications'),
      ]);
      setOrders(ordRes.items || []);
      setNotifications(notifRes.items || []);
      setUnreadCount(notifRes.unread_count || 0);
    } catch {
      // ignore transient errors
    }
  }, []);

  useEffect(() => {
    loadCatches();
    if (user) loadProtectedData();
  }, [user, loadCatches, loadProtectedData]);

  const handleLoginSuccess = (token, userObj) => {
    localStorage.setItem('kadaltrade_token', token);
    localStorage.setItem('kadaltrade_user', JSON.stringify(userObj));
    setUser(userObj);
    setPage('dashboard');
  };

  const handleLogout = () => {
    localStorage.removeItem('kadaltrade_token');
    localStorage.removeItem('kadaltrade_user');
    setUser(null);
    setOrders([]);
    setNotifications([]);
    setUnreadCount(0);
    setPage('landing');
  };

  const handleSelectLotForOrder = (lot) => {
    setSelectedLot(lot);
    setPage('checkout');
  };

  const refreshAll = async () => {
    await Promise.all([loadCatches(), loadProtectedData()]);
  };

  const renderPage = () => {
    switch (page) {
      case 'landing':
        return <LandingPage catches={catches} user={user} onNavigate={setPage} />;
      case 'login':
        return <LoginPage onLoginSuccess={handleLoginSuccess} onNavigate={setPage} />;
      case 'register':
        return <RegisterPage onLoginSuccess={handleLoginSuccess} onNavigate={setPage} />;
      case 'catch-board':
        return (
          <CatchBoardPage
            catches={catches}
            user={user}
            onRefresh={loadCatches}
            onSelectLotForOrder={handleSelectLotForOrder}
            onNavigate={setPage}
          />
        );
      case 'dashboard':
        return user ? <DashboardPage user={user} onNavigate={setPage} /> : <LoginPage onLoginSuccess={handleLoginSuccess} onNavigate={setPage} />;
      case 'manage-catches':
        return user?.role === 'MERCHANT_ADMIN' ? (
          <ManageCatchesPage catches={catches} onRefresh={refreshAll} />
        ) : (
          <DashboardPage user={user} onNavigate={setPage} />
        );
      case 'checkout':
        return (
          <CheckoutPage
            catches={catches}
            selectedLot={selectedLot}
            onSelectLot={setSelectedLot}
            onOrderSuccess={refreshAll}
            onNavigate={setPage}
          />
        );
      case 'orders':
        return <OrdersPage orders={orders} user={user} onRefresh={refreshAll} onNavigate={setPage} />;
      case 'challans':
        return <ChallansPage orders={orders} />;
      case 'analytics':
        return <AnalyticsPage />;
      case 'notifications':
        return <NotificationsPage notifications={notifications} onRefresh={loadProtectedData} />;
      case 'profile':
        return (
          <ProfilePage
            user={user}
            onProfileUpdate={(p) => {
              const merged = { ...user, ...p };
              setUser(merged);
              localStorage.setItem('kadaltrade_user', JSON.stringify(merged));
            }}
            theme={theme}
            onToggleTheme={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
          />
        );
      default:
        return <LandingPage catches={catches} user={user} onNavigate={setPage} />;
    }
  };

  return (
    <Layout
      currentPage={page}
      onNavigate={setPage}
      user={user}
      onLogout={handleLogout}
      theme={theme}
      onToggleTheme={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
      unreadCount={unreadCount}
    >
      {apiError && <div className="alert alert-error">{apiError}</div>}
      {renderPage()}
    </Layout>
  );
}
