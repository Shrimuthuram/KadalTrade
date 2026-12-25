import React, { useState } from 'react';
import {
  Anchor,
  BarChart3,
  Bell,
  Calculator,
  FileText,
  Fish,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  Moon,
  PackageCheck,
  Settings,
  Ship,
  Sun,
  UserPlus,
  Waves,
  X,
} from 'lucide-react';

export default function Layout({
  currentPage,
  onNavigate,
  user,
  onLogout,
  theme,
  onToggleTheme,
  unreadCount,
  children,
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { id: 'landing', label: 'Market Overview', icon: Waves, public: true },
    { id: 'catch-board', label: 'Morning Catch Board', icon: Fish, public: true },
  ];

  if (!user) {
    navItems.push(
      { id: 'login', label: 'Sign In', icon: LogIn, public: true },
      { id: 'register', label: 'Register Business', icon: UserPlus, public: true }
    );
  } else {
    navItems.push({ id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard });
    if (user.role === 'MERCHANT_ADMIN') {
      navItems.push({ id: 'manage-catches', label: 'Manage Catch Lots', icon: Ship });
    }
    if (user.role === 'B2B_BUYER') {
      navItems.push({ id: 'checkout', label: 'Crate & Order Checkout', icon: Calculator });
    }
    navItems.push(
      { id: 'orders', label: 'Orders & Dispatch', icon: PackageCheck },
      { id: 'challans', label: 'Delivery Challans', icon: FileText },
      { id: 'analytics', label: 'Market Analytics', icon: BarChart3 },
      { id: 'notifications', label: 'Notifications', icon: Bell, badge: unreadCount },
      { id: 'profile', label: 'Business Profile', icon: Settings }
    );
  }

  const handleNav = (id) => {
    onNavigate(id);
    setMobileOpen(false);
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
        <div className="brand">
          <div className="brand-icon">
            <Anchor size={20} />
          </div>
          <div>
            <div className="brand-title">KadalTrade</div>
            <div className="brand-sub">Coastal B2B Auction</div>
          </div>
          <button
            className="btn btn-sm btn-outline"
            style={{ marginLeft: 'auto', display: mobileOpen ? 'inline-flex' : 'none', color: '#fff', borderColor: 'rgba(255,255,255,0.2)' }}
            onClick={() => setMobileOpen(false)}
          >
            <X size={16} />
          </button>
        </div>

        <nav className="nav-list">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                className={`nav-item ${currentPage === item.id ? 'active' : ''}`}
                onClick={() => handleNav(item.id)}
              >
                <Icon size={18} />
                <span>{item.label}</span>
                {item.badge > 0 && <span className="nav-badge">{item.badge}</span>}
              </button>
            );
          })}
        </nav>

        <div style={{ borderTop: '1px solid rgba(255,255,255,0.1)', paddingTop: 14, marginTop: 12 }}>
          {user ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ padding: '6px 10px', borderRadius: 10, background: 'rgba(255,255,255,0.06)' }}>
                <div style={{ fontSize: '0.84rem', fontWeight: 700, color: '#fff' }}>
                  {user.business_name || user.email}
                </div>
                <div style={{ fontSize: '0.73rem', color: '#5eead4', marginTop: 2 }}>
                  {user.role === 'MERCHANT_ADMIN' ? 'Merchant Admin' : 'B2B Buyer'}
                </div>
              </div>
              <button className="nav-item" onClick={onLogout} style={{ color: '#fca5a5' }}>
                <LogOut size={17} />
                <span>Sign Out</span>
              </button>
            </div>
          ) : (
            <div style={{ fontSize: '0.78rem', color: '#94a3b8', padding: '0 8px' }}>
              Asia/Kolkata (IST) • INR (₹)
            </div>
          )}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <button className="btn btn-outline btn-sm" onClick={() => setMobileOpen(!mobileOpen)}>
              <Menu size={18} />
            </button>
            <span className="badge badge-teal">IST Live Market</span>
            {user && (
              <span className="badge badge-amber">
                {user.role === 'MERCHANT_ADMIN' ? 'HARBOR MERCHANT PORTAL' : 'B2B BUYER PORTAL'}
              </span>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {user && (
              <button
                className="btn btn-outline btn-sm"
                onClick={() => onNavigate('notifications')}
                title="Notifications"
              >
                <Bell size={16} />
                <span>{unreadCount || 0}</span>
              </button>
            )}
            <button className="btn btn-outline btn-sm" onClick={onToggleTheme} title="Toggle Light/Dark theme">
              {theme === 'light' ? <Moon size={16} /> : <Sun size={16} />}
              <span>{theme === 'light' ? 'Dark' : 'Light'}</span>
            </button>
          </div>
        </header>

        <main className="content">{children}</main>
      </div>
    </div>
  );
}
