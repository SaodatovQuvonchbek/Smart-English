import { Suspense, lazy, useEffect, useState } from 'react';
import { logout, me, type User } from './api';
import { t, type Lang } from './i18n';
import type { Page } from './pages';

// Code splitting: sahifalar alohida chunklarda yuklanadi (boshlang'ich bundle kichik)
const Dashboard = lazy(() => import('./pages').then((m) => ({ default: m.Dashboard })));
const Courses = lazy(() => import('./pages').then((m) => ({ default: m.Courses })));
const CourseDetail = lazy(() => import('./pages').then((m) => ({ default: m.CourseDetail })));
const Mock = lazy(() => import('./pages').then((m) => ({ default: m.Mock })));
const Analytics = lazy(() => import('./pages').then((m) => ({ default: m.Analytics })));
const Vocabulary = lazy(() => import('./pages').then((m) => ({ default: m.Vocabulary })));
const Live = lazy(() => import('./pages').then((m) => ({ default: m.Live })));
const Teacher = lazy(() => import('./pages').then((m) => ({ default: m.Teacher })));
const Admin = lazy(() => import('./pages').then((m) => ({ default: m.Admin })));
const Users = lazy(() => import('./pages').then((m) => ({ default: m.Users })));
const LoginPage = lazy(() => import('./pages').then((m) => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import('./pages').then((m) => ({ default: m.RegisterPage })));

const NAV: { page: Page; icon: string; roles?: string[] }[] = [
  { page: 'dashboard', icon: '◫' },
  { page: 'courses', icon: '▤' },
  { page: 'mock', icon: '◷' },
  { page: 'analytics', icon: '⌁' },
  { page: 'vocabulary', icon: 'Aa' },
  { page: 'live', icon: '◉' },
  { page: 'teacher', icon: '✓', roles: ['teacher', 'admin', 'super_admin'] },
  { page: 'admin', icon: '▦', roles: ['admin', 'super_admin'] },
  { page: 'users', icon: '♧', roles: ['admin', 'super_admin'] },
];

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [page, setPage] = useState<Page>('dashboard');
  const [courseId, setCourseId] = useState(0);
  const [authView, setAuthView] = useState<'login' | 'register'>('login');
  const [lang, setLang] = useState<Lang>((localStorage.getItem('se-lang') as Lang) || 'uz');

  useEffect(() => {
    me().then(setUser).catch(() => setUser(null));
  }, []);

  const changeLang = (l: Lang) => {
    setLang(l);
    localStorage.setItem('se-lang', l);
    document.documentElement.lang = l;
  };

  if (!user) {
    return (
      <Suspense fallback={<p style={{ padding: 24 }}>{t('loading', lang)}</p>}>
        {authView === 'login'
          ? <LoginPage lang={lang} done={setUser} toRegister={() => setAuthView('register')} />
          : <RegisterPage lang={lang} done={setUser} toLogin={() => setAuthView('login')} />}
      </Suspense>
    );
  }

  const openCourse = (id: number) => { setCourseId(id); setPage('course'); };
  const initials = ((user.first_name || user.username || 'S').slice(0, 1) + (user.last_name || '').slice(0, 1)).toUpperCase();

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">S</span><span><b>smartenglish</b><small>LEARN WITH PURPOSE</small></span></div>
        {NAV.filter((n) => !n.roles || n.roles.includes(user.role)).map((n) => (
          <button key={n.page} className={`nav-item ${page === n.page ? 'active' : ''}`} onClick={() => setPage(n.page)}>
            <span>{n.icon}</span><span>{t(n.page, lang)}</span>
          </button>
        ))}
        <div className="spacer" />
        <div className="user-chip">
          <span className="avatar">{initials}</span>
          <span><b>{user.first_name || user.username}</b><br /><small>{user.role}</small></span>
          <button className="btn ghost" onClick={() => { logout(); setUser(null); }}>{t('logout', lang)}</button>
        </div>
      </aside>
      <main className="main">
        <div className="topbar">
          <h1>{t(page === 'course' ? 'courses' : page, lang)}</h1>
          <div className="lang-switch">
            {(['uz', 'ru', 'en'] as Lang[]).map((l) => (
              <button key={l} className={lang === l ? 'active' : ''} onClick={() => changeLang(l)}>{l.toUpperCase()}</button>
            ))}
          </div>
        </div>
        <Suspense fallback={<p>{t('loading', lang)}</p>}>
          {page === 'dashboard' && <Dashboard lang={lang} />}
          {page === 'courses' && <Courses lang={lang} open={openCourse} />}
          {page === 'course' && <CourseDetail id={courseId} lang={lang} back={() => setPage('courses')} />}
          {page === 'mock' && <Mock lang={lang} />}
          {page === 'analytics' && <Analytics lang={lang} />}
          {page === 'vocabulary' && <Vocabulary lang={lang} />}
          {page === 'live' && <Live lang={lang} />}
          {page === 'teacher' && <Teacher lang={lang} />}
          {page === 'admin' && <Admin lang={lang} />}
          {page === 'users' && <Users lang={lang} />}
        </Suspense>
      </main>
    </div>
  );
}
