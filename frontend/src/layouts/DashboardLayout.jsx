import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Library,
  MessageSquareText,
  GitCompareArrows,
  Search,
  Sparkles,
  Settings,
  Bell,
  Sun,
  Moon,
  Menu,
  X,
  User,
  CheckCheck,
  RefreshCw,
} from 'lucide-react';
import Logo from '../components/Logo';
import { useKnowlix } from '../hooks/useKnowlixStore';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/library', label: 'Research Library', icon: Library },
  { to: '/chat', label: 'AI Research Chat', icon: MessageSquareText },
  { to: '/compare', label: 'Document Comparison', icon: GitCompareArrows },
  { to: '/search', label: 'Semantic Search', icon: Search },
  { to: '/insights', label: 'AI Insights', icon: Sparkles },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function DashboardLayout() {
  const navigate = useNavigate();
  const {
    theme,
    toggleTheme,
    globalSearch,
    setGlobalSearch,
    notifications,
    markAllNotificationsRead,
    backendStatus,
    refreshBackendStatus,
    stats,
  } = useKnowlix();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const notifRef = useRef(null);
  const profileRef = useRef(null);

  const unreadCount = notifications.filter((n) => !n.read).length;

  useEffect(() => {
    function handleClickOutside(event) {
      if (notifRef.current && !notifRef.current.contains(event.target)) {
        setNotifOpen(false);
      }
      if (profileRef.current && !profileRef.current.contains(event.target)) {
        setProfileOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  function handleSearchSubmit(e) {
    e.preventDefault();
    const q = globalSearch.trim();
    if (!q) {
      navigate('/search');
      return;
    }
    navigate(`/search?q=${encodeURIComponent(q)}`);
  }

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center justify-between border-b kx-border px-4">
        <button
          type="button"
          onClick={() => {
            navigate('/');
            setMobileOpen(false);
          }}
          className="text-left focus:outline-none"
          aria-label="KNOWLIX Home"
        >
          <Logo />
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded-md p-1 text-[var(--text-secondary)] hover:bg-slate-500/10 lg:hidden"
          aria-label="Close navigation menu"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav
        className="kx-scroll flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3"
        aria-label="Primary navigation"
      >
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center justify-between rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors ${
                isActive
                  ? 'bg-[var(--bg-active)] text-[var(--text-primary)]'
                  : 'text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span className="flex min-w-0 items-center gap-2.5">
                  <Icon
                    className={`h-4 w-4 shrink-0 ${
                      isActive ? 'text-[var(--accent)]' : 'text-[var(--text-muted)]'
                    }`}
                  />
                  <span className="truncate">{label}</span>
                </span>
                {to === '/library' && stats.totalDocuments > 0 && (
                  <span className="text-[11px] font-medium text-[var(--text-muted)] tabular-nums">
                    {stats.totalDocuments}
                  </span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="flex items-center justify-between border-t kx-border px-4 py-3 text-[12px]">
        <div className="flex items-center gap-2 text-[var(--text-secondary)]">
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              backendStatus.reachable ? 'bg-emerald-400' : 'bg-slate-500'
            }`}
          />
          <span>
            {backendStatus.checking
              ? 'Checking API…'
              : backendStatus.reachable
                ? 'API online'
                : 'API offline'}
          </span>
        </div>
        <button
          type="button"
          onClick={refreshBackendStatus}
          disabled={backendStatus.checking}
          className="rounded-md p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] disabled:opacity-50"
          title="Check backend status"
          aria-label="Check backend status"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${backendStatus.checking ? 'animate-spin' : ''}`}
          />
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen w-full overflow-x-hidden">
      {/* Desktop Sidebar */}
      <aside className="kx-sidebar sticky top-0 hidden h-screen w-[232px] shrink-0 border-r lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile Sidebar Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="kx-sidebar relative z-10 h-full w-[232px] border-r">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Minimal Top Navigation */}
        <header className="kx-sidebar sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b px-4 sm:px-6 lg:px-8">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-md p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>

            <div className="lg:hidden">
              <Logo compact />
            </div>

            <form
              onSubmit={handleSearchSubmit}
              className="relative hidden max-w-sm flex-1 sm:block"
            >
              <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="search"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search documents or passages..."
                aria-label="Search"
                className="kx-input h-8.5 w-full rounded-lg pl-8.5 pr-3 text-[13px]"
              />
            </form>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={toggleTheme}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
            >
              {theme === 'dark' ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
            </button>

            <div className="relative" ref={notifRef}>
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((o) => !o);
                  setProfileOpen(false);
                }}
                className="relative flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1.5 right-1.5 h-1.5 w-1.5 rounded-full bg-[#818CF8]" />
                )}
              </button>

              {notifOpen && (
                <div className="kx-surface absolute right-0 mt-2 w-72 max-w-[calc(100vw-2rem)] rounded-xl p-1">
                  <div className="flex items-center justify-between border-b kx-border px-3 py-2">
                    <span className="text-[12px] font-medium text-[var(--text-primary)]">
                      Notifications
                    </span>
                    {unreadCount > 0 && (
                      <button
                        type="button"
                        onClick={markAllNotificationsRead}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--accent)]"
                      >
                        <CheckCheck className="h-3 w-3" />
                        Mark read
                      </button>
                    )}
                  </div>
                  <div className="divide-y divide-slate-500/10">
                    {notifications.map((n) => (
                      <div key={n.id} className="px-3 py-2.5">
                        <p className="text-[12px] font-medium text-[var(--text-primary)]">
                          {n.title}
                        </p>
                        <p className="mt-0.5 text-[11px] leading-relaxed text-[var(--text-secondary)]">
                          {n.message}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="relative" ref={profileRef}>
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((o) => !o);
                  setNotifOpen(false);
                }}
                className="flex h-8 items-center gap-2 rounded-lg px-2 text-left transition-colors hover:bg-[var(--bg-hover)]"
                aria-label="Researcher profile menu"
              >
                <div className="flex h-6 w-6 items-center justify-center rounded-full border kx-border text-[var(--text-secondary)]">
                  <User className="h-3.5 w-3.5" />
                </div>
                <span className="hidden text-[13px] font-medium text-[var(--text-primary)] md:inline">
                  Researcher
                </span>
              </button>

              {profileOpen && (
                <div className="kx-surface absolute right-0 mt-2 w-48 rounded-xl p-1">
                  <div className="border-b kx-border px-3 py-2">
                    <p className="text-[12px] font-medium text-[var(--text-primary)]">
                      Researcher
                    </p>
                    <p className="text-[11px] text-[var(--text-muted)]">
                      Local workspace
                    </p>
                  </div>
                  <div className="mt-1 space-y-0.5">
                    <button
                      type="button"
                      onClick={() => {
                        setProfileOpen(false);
                        navigate('/library');
                      }}
                      className="flex w-full items-center gap-2 rounded-lg px-3 py-1.5 text-[12px] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                    >
                      <Library className="h-3.5 w-3.5" />
                      Research Library
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setProfileOpen(false);
                        navigate('/settings');
                      }}
                      className="flex w-full items-center gap-2 rounded-lg px-3 py-1.5 text-[12px] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                    >
                      <Settings className="h-3.5 w-3.5" />
                      Settings
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Content */}
        <main className="mx-auto w-full max-w-[1160px] flex-1 px-4 py-7 sm:px-6 lg:px-10 lg:py-9">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
