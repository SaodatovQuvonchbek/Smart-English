import { useEffect, useState } from 'react';
import { request, type User } from './api';
import { t, type Lang } from './i18n';

export type Page = 'dashboard' | 'courses' | 'course' | 'mock' | 'analytics' | 'vocabulary' | 'live' | 'teacher' | 'admin' | 'users';

function useData<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    request<T>(path).then(setData).catch((e) => setError(e.message));
  }, [path]);
  return { data, error };
}

function titleOf(v: any, lang: Lang): string {
  if (!v) return '';
  if (typeof v === 'string') return v;
  return v[lang] || v.uz || v.en || '';
}

export function Dashboard({ lang }: { lang: Lang }) {
  const { data, error } = useData<any>('/api/dashboard');
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p>{t('loading', lang)}</p>;
  const done = data.completed_lessons ?? 0;
  const total = data.total_lessons ?? 0;
  const pct = total ? Math.round((done / total) * 100) : 0;
  return (
    <div className="grid">
      <div className="grid grid-3">
        <div className="card stat"><span>{t('progress', lang)}</span><br /><b>{pct}%</b><div className="bar"><i style={{ width: pct + '%' }} /></div><p>{done} / {total}</p></div>
        <div className="card stat"><span>{t('recommendations', lang)}</span><br /><b>{(data.open_recommendations || []).length}</b></div>
        <div className="card stat"><span>{t('recentAttempts', lang)}</span><br /><b>{(data.recent_attempts || []).length}</b></div>
      </div>
      <div className="card">
        <h3>{t('recommendations', lang)}</h3>
        <div className="list">
          {(data.open_recommendations || []).map((r: any) => (
            <div className="item" key={r.id}><div><b>{titleOf(r.title, lang) || r.skill}</b><small>{r.reason}</small></div><span className="pill amber">{r.question_type}</span></div>
          ))}
          {!(data.open_recommendations || []).length && <p className="empty">—</p>}
        </div>
      </div>
      <div className="card">
        <h3>{t('recentAttempts', lang)}</h3>
        <div className="list">
          {(data.recent_attempts || []).map((a: any) => (
            <div className="item" key={a.id}><div><b>{titleOf(a.title, lang)}</b><small>{a.status} · {a.started_at}</small></div><span className="pill">Band: {a.band_score ?? '—'} · {a.cefr_level || ''}</span></div>
          ))}
          {!(data.recent_attempts || []).length && <p className="empty">—</p>}
        </div>
      </div>
    </div>
  );
}

export function Courses({ lang, open }: { lang: Lang; open: (id: number) => void }) {
  const { data, error } = useData<any[]>('/api/courses');
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p>{t('loading', lang)}</p>;
  return (
    <div className="list">
      {data.map((c) => (
        <div className="item" key={c.id}>
          <div><b>{titleOf(c.title, lang)}</b><small>{c.level} · {c.status}</small></div>
          <button className="btn" onClick={() => open(c.id)}>{t('start', lang)}</button>
        </div>
      ))}
      {!data.length && <p className="empty">—</p>}
    </div>
  );
}

export function CourseDetail({ id, lang, back }: { id: number; lang: Lang; back: () => void }) {
  const { data, error } = useData<any>(`/api/courses/${id}`);
  const [msg, setMsg] = useState('');
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p>{t('loading', lang)}</p>;
  const complete = async (lessonId: number) => {
    await request(`/api/lessons/${lessonId}/progress`, { method: 'POST', body: JSON.stringify({ completed: true, video_percent: 100 }) });
    setMsg('✓');
  };
  return (
    <div className="grid">
      <button className="btn ghost" onClick={back}>← {t('back', lang)}</button>
      <h2>{titleOf(data.title, lang)}</h2>
      {msg && <p className="ok">{msg}</p>}
      {(data.modules || []).map((m: any) => (
        <div className="card" key={m.id}>
          <h3>{titleOf(m.title, lang)} <span className="pill">{m.skill}</span></h3>
          <div className="list">
            {(m.lessons || []).map((l: any) => (
              <div className="item" key={l.id}>
                <div><b>{titleOf(l.title, lang)}</b><small>{l.kind} · {l.duration_minutes} min</small></div>
                <button className="btn ghost" onClick={() => complete(l.id)}>{t('submit', lang)}</button>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

interface ExamQ { id: number; skill: string; question_type: string; prompt: any; options: any[]; section: string }

export function Mock({ lang }: { lang: Lang }) {
  const { data: assessments } = useData<any[]>('/api/assessments');
  const [attempt, setAttempt] = useState<any>(null);
  const [questions, setQuestions] = useState<ExamQ[]>([]);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [flags, setFlags] = useState<Record<number, boolean>>({});
  const [sectionIdx, setSectionIdx] = useState(0);
  const [left, setLeft] = useState(0);
  const [savedAt, setSavedAt] = useState('');
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState('');
  const [confirmStart, setConfirmStart] = useState<any>(null);

  const sections: any[] = attempt?.sections || [];
  const sectionKeys = sections.map((s: any, i: number) => String(s.key || s.name || i));
  const currentKey = sectionKeys[sectionIdx] || '';
  const sectionQuestions = questions.filter((q) => q.section === currentKey || (!currentKey && true));
  const isLast = sectionIdx >= sections.length - 1;

  useEffect(() => {
    if (!attempt) return;
    const tick = () => {
      const dl = new Date(attempt.deadline).getTime();
      setLeft(Math.max(0, Math.floor((dl - Date.now()) / 1000)));
    };
    tick();
    const iv = setInterval(tick, 1000);
    return () => clearInterval(iv);
  }, [attempt]);

  const start = async (a: any) => {
    try {
      const r = await request<any>(`/api/assessments/${a.id}/start`, { method: 'POST' });
      setAttempt(r); setQuestions(r.questions || []); setResult(null); setSectionIdx(0); setConfirmStart(null);
      document.documentElement.requestFullscreen?.().catch(() => {});
    } catch (e: any) { setError(e.message); }
  };

  const save = async (qid: number, value: string) => {
    setAnswers((a) => ({ ...a, [qid]: value }));
    if (!attempt) return;
    try {
      await request(`/api/attempts/${attempt.attempt_id}/save`, {
        method: 'POST', body: JSON.stringify({ question_id: qid, response: { value } }),
      });
      setSavedAt(new Date().toLocaleTimeString());
    } catch { /* autosave keyingi urinishda qayta yuboriladi */ }
  };

  const nextSection = () => { if (!isLast) setSectionIdx(sectionIdx + 1); };

  const submit = async () => {
    if (!attempt) return;
    try {
      const r = await request<any>(`/api/attempts/${attempt.attempt_id}/submit`, { method: 'POST' });
      setResult(r); setAttempt(null);
      document.exitFullscreen?.().catch(() => {});
    } catch (e: any) { setError(e.message); }
  };

  if (result) {
    const skills = Object.entries(result.skills || {}).map(([k, v]: [string, any]) => ({ key: k, ...v }));
    return (
      <div className="grid">
        <div className="card">
          <h2>{t('analytics', lang)}</h2>
          <p>Ball: <b>{result.score} / {result.max_score}</b> ({Math.round(result.percentage)}%)</p>
          <p>Band: <b>{result.band_score ?? '—'}</b> · CEFR: <b>{result.cefr_level || '—'}</b></p>
        </div>
        <div className="card">
          <h3>{t('analytics', lang)}</h3>
          <div className="list">
            {skills.map((s: any) => (
              <div className="item" key={s.key}><b>{s.key}</b><span>{s.correct}/{s.total} · {Math.round(s.accuracy)}%</span></div>
            ))}
            {!skills.length && <p className="empty">—</p>}
          </div>
        </div>
        <button className="btn" onClick={() => setResult(null)}>{t('back', lang)}</button>
      </div>
    );
  }

  if (confirmStart) {
    return (
      <div className="card">
        <h2>{titleOf(confirmStart.title, lang)}</h2>
        <p>{confirmStart.kind} · {confirmStart.duration_minutes} min · {t('mock', lang)}</p>
        <p style={{ color: 'var(--muted)' }}>Qoidalar: taymer to‘xtamaydi, bo‘limdan orqaga qaytib bo‘lmadi, javoblar har 10 soniyada avtomatik saqlanadi.</p>
        <div className="row">
          <button className="btn" onClick={() => start(confirmStart)}>{t('start', lang)}</button>
          <button className="btn ghost" onClick={() => setConfirmStart(null)}>{t('back', lang)}</button>
        </div>
      </div>
    );
  }

  if (attempt) {
    const mm = String(Math.floor(left / 60)).padStart(2, '0');
    const ss = String(left % 60).padStart(2, '0');
    const sec = sections[sectionIdx];
    return (
      <div className="grid">
        <div className="exam-head">
          <span className={`timer ${left < 300 ? 'urgent' : ''}`}>{mm}:{ss}</span>
          <span className="pill">{sec?.name || ''} · {sectionIdx + 1}/{sections.length}</span>
          <span style={{ color: 'var(--muted)', fontSize: 13 }}>{savedAt ? `✓ ${savedAt}` : ''}</span>
          <button className="btn ghost" onClick={() => document.documentElement.requestFullscreen?.().catch(() => {})}>⛶</button>
          {isLast
            ? <button className="btn" onClick={submit}>{t('submit', lang)}</button>
            : <button className="btn" onClick={nextSection}>{t('start', lang)} →</button>}
        </div>
        {error && <p className="error">{error}</p>}
        <div className="card">
          <div className="row" style={{ gap: 6 }}>
            {questions.map((q, i) => (
              <button key={q.id} className={`btn ghost ${answers[q.id] ? '' : ''}`} style={{ padding: '4px 8px', fontSize: 12, opacity: q.section === currentKey ? 1 : 0.4 }}>
                {flags[q.id] ? '⚑' : ''}{i + 1}
              </button>
            ))}
          </div>
        </div>
        {sectionQuestions.map((q) => {
          const globalIdx = questions.indexOf(q) + 1;
          return (
            <div className="qcard" key={q.id}>
              <h4>{globalIdx}. {titleOf(q.prompt, lang)} <span className="pill">{q.skill}</span>
                <button className="btn ghost" style={{ marginLeft: 8, padding: '2px 8px' }} onClick={() => setFlags({ ...flags, [q.id]: !flags[q.id] })}>{flags[q.id] ? '⚑' : '⚐'}</button>
              </h4>
              {(q.options || []).map((o: any) => (
                <label className="opt" key={o.id || o.label}>
                  <input type="radio" name={`q${q.id}`} checked={answers[q.id] === o.label}
                    onChange={() => save(q.id, o.label)} /> {o.label}
                </label>
              ))}
              {!(q.options || []).length && (
                <input className="input" placeholder="…" value={answers[q.id] || ''} onChange={(e) => save(q.id, e.target.value)} />
              )}
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <div className="list">
      {error && <p className="error">{error}</p>}
      {(assessments || []).map((a) => (
        <div className="item" key={a.id}>
          <div><b>{titleOf(a.title, lang)}</b><small>{a.kind} · {a.duration_minutes} min</small></div>
          <button className="btn" onClick={() => setConfirmStart(a)}>{t('start', lang)}</button>
        </div>
      ))}
      {assessments && !assessments.length && <p className="empty">—</p>}
    </div>
  );
}

export function Analytics({ lang }: { lang: Lang }) {
  const { data } = useData<any>('/api/dashboard');
  if (!data) return <p>{t('loading', lang)}</p>;
  return (
    <div className="grid">
      <div className="card">
        <h3>{t('analytics', lang)}</h3>
        <div className="list">
          {(data.skills || []).map((s: any) => (
            <div className="item" key={s.skill}>
              <b>{s.skill}</b>
              <span>Band: {s.band_score ?? '—'} · {s.cefr_level || ''} · {s.accuracy != null ? Math.round(s.accuracy) + '%' : '—'}</span>
            </div>
          ))}
          {!(data.skills || []).length && <p className="empty">—</p>}
        </div>
      </div>
    </div>
  );
}

export function Vocabulary({ lang }: { lang: Lang }) {
  const { data, error } = useData<any[]>('/api/vocabulary');
  const [word, setWord] = useState('');
  const [meaning, setMeaning] = useState('');
  const add = async () => {
    await request('/api/vocabulary', { method: 'POST', body: JSON.stringify({ word, meaning: { uz: meaning, ru: '', en: '' } }) });
    setWord(''); setMeaning(''); window.location.reload();
  };
  if (error) return <p className="error">{error}</p>;
  return (
    <div className="grid">
      <div className="card">
        <div className="row">
          <input className="input" placeholder="word" value={word} onChange={(e) => setWord(e.target.value)} />
          <input className="input" placeholder="ma'no" value={meaning} onChange={(e) => setMeaning(e.target.value)} />
          <button className="btn" onClick={add}>{t('create', lang)}</button>
        </div>
      </div>
      <div className="list">
        {(data || []).map((v) => (
          <div className="item" key={v.id}><div><b>{v.word}</b><small>{titleOf(v.meaning, lang)}</small></div><span className="pill">{v.due_at}</span></div>
        ))}
      </div>
    </div>
  );
}

export function Live({ lang }: { lang: Lang }) {
  const { data } = useData<any[]>('/api/live-sessions');
  const checkIn = async (id: number) => {
    await request('/api/attendance/check-in', { method: 'POST', body: JSON.stringify({ session_id: id }) });
    alert('✓');
  };
  return (
    <div className="list">
      {(data || []).map((s) => (
        <div className="item" key={s.id}>
          <div><b>{s.title}</b><small>{s.starts_at} — {s.ends_at}</small></div>
          <button className="btn" onClick={() => checkIn(s.id)}>{t('start', lang)}</button>
        </div>
      ))}
      {data && !data.length && <p className="empty">—</p>}
    </div>
  );
}

export function Teacher({ lang }: { lang: Lang }) {
  const { data } = useData<any[]>('/api/submissions');
  const [scores, setScores] = useState<Record<number, string>>({});
  const grade = async (id: number) => {
    const rubric = { task_response: Number(scores[id] || 0) };
    await request(`/api/submissions/${id}/grade`, { method: 'POST', body: JSON.stringify({ rubric_scores: rubric, teacher_feedback: '' }) });
    window.location.reload();
  };
  return (
    <div className="list">
      {(data || []).map((s) => (
        <div className="item" key={s.id}>
          <div><b>{s.kind} · #{s.id}</b><small>{(s.text_response || '').slice(0, 120)}</small></div>
          <div className="row">
            <input className="input" style={{ width: 80 }} placeholder="0–9" value={scores[s.id] || ''}
              onChange={(e) => setScores({ ...scores, [s.id]: e.target.value })} />
            <button className="btn" onClick={() => grade(s.id)}>{t('save', lang)}</button>
          </div>
        </div>
      ))}
      {data && !data.length && <p className="empty">—</p>}
    </div>
  );
}

export function Admin({ lang }: { lang: Lang }) {
  const { data: courses } = useData<any[]>('/api/courses');
  const { data: assessments } = useData<any[]>('/api/assessments');
  const [title, setTitle] = useState('');
  const [slug, setSlug] = useState('');
  const [trackId, setTrackId] = useState(1);
  const createCourse = async () => {
    await request('/api/courses', { method: 'POST', body: JSON.stringify({ track_id: trackId, slug, title: { uz: title, ru: title, en: title } }) });
    window.location.reload();
  };
  return (
    <div className="grid">
      <div className="card">
        <h3>{t('courses', lang)}</h3>
        <div className="row">
          <input className="input" placeholder="Kurs nomi" value={title} onChange={(e) => setTitle(e.target.value)} />
          <input className="input" placeholder="slug" value={slug} onChange={(e) => setSlug(e.target.value)} />
          <input className="input" style={{ width: 90 }} type="number" value={trackId} onChange={(e) => setTrackId(Number(e.target.value))} />
          <button className="btn" onClick={createCourse}>{t('create', lang)}</button>
        </div>
        <div className="list">
          {(courses || []).map((c) => <div className="item" key={c.id}><b>{titleOf(c.title, lang)}</b><span className="pill">{c.status}</span></div>)}
        </div>
      </div>
      <div className="card">
        <h3>{t('mock', lang)}</h3>
        <div className="list">
          {(assessments || []).map((a) => <div className="item" key={a.id}><b>{titleOf(a.title, lang)}</b><span className="pill">{a.kind}</span></div>)}
        </div>
      </div>
    </div>
  );
}

export function Users({ lang }: { lang: Lang }) {
  const { data } = useData<any[]>('/api/users');
  const [form, setForm] = useState({ username: '', password: '', first_name: '', role: 'student' });
  const create = async () => {
    await request('/api/users', { method: 'POST', body: JSON.stringify(form) });
    window.location.reload();
  };
  const deactivate = async (id: number) => {
    await request(`/api/users/${id}/deactivate`, { method: 'POST' });
    window.location.reload();
  };
  return (
    <div className="grid">
      <div className="card">
        <h3>{t('create', lang)}</h3>
        <div className="row">
          <input className="input" placeholder="login" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
          <input className="input" placeholder="parol (12+)" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <input className="input" placeholder="ism" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
          <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            <option value="student">O‘quvchi</option>
            <option value="teacher">O‘qituvchi</option>
          </select>
          <button className="btn" onClick={create}>{t('create', lang)}</button>
        </div>
      </div>
      <div className="list">
        {(data || []).map((u) => (
          <div className="item" key={u.id}>
            <div><b>{u.first_name} {u.last_name} ({u.username})</b><small>{u.role} · {u.is_active ? 'faol' : 'bloklangan'}</small></div>
            <button className="btn danger" onClick={() => deactivate(u.id)}>Bloklash</button>
          </div>
        ))}
      </div>
    </div>
  );
}

export function RegisterPage({ lang, done, toLogin }: { lang: Lang; done: (u: User) => void; toLogin: () => void }) {
  const { data: tracks } = useData<any[]>('/api/tracks');
  const [form, setForm] = useState({ username: '', password: '', first_name: '', last_name: '', track_id: '', target_band: '' });
  const [error, setError] = useState('');
  const submit = async () => {
    try {
      const { register } = await import('./api');
      done(await register({
        username: form.username, password: form.password,
        first_name: form.first_name, last_name: form.last_name,
        track_id: form.track_id ? Number(form.track_id) : undefined,
        target_band: form.target_band ? Number(form.target_band) : undefined,
      }));
    } catch (e: any) { setError(e.message); }
  };
  return (
    <div className="login-wrap">
      <div className="login-card">
        <div className="brand"><span className="brand-mark">S</span><span><b>smartenglish</b><small>LEARN WITH PURPOSE</small></span></div>
        <h1>{t('register', lang)}</h1>
        <p>1 daqiqada ro‘yxatdan o‘ting va o‘qishni boshlang.</p>
        <div className="field"><label>Login</label><input className="input" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} /></div>
        <div className="field"><label>Parol (8+ belgi)</label><input className="input" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></div>
        <div className="field"><label>Ism</label><input className="input" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></div>
        <div className="field"><label>Familiya</label><input className="input" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></div>
        <div className="field"><label>{t('track', lang)}</label>
          <select className="input" value={form.track_id} onChange={(e) => setForm({ ...form, track_id: e.target.value })}>
            <option value="">—</option>
            {(tracks || []).map((tr) => <option key={tr.id} value={tr.id}>{titleOf(tr.title, lang)}</option>)}
          </select>
        </div>
        <div className="field"><label>{t('targetBand', lang)}</label><input className="input" type="number" step="0.5" min="0" max="9" value={form.target_band} onChange={(e) => setForm({ ...form, target_band: e.target.value })} /></div>
        {error && <p className="error">{error}</p>}
        <button className="btn" style={{ width: '100%' }} onClick={submit}>{t('register', lang)}</button>
        <p style={{ textAlign: 'center', marginTop: 12 }}>{t('haveAccount', lang)} <button className="btn ghost" onClick={toLogin}>{t('login', lang)}</button></p>
      </div>
    </div>
  );
}

export function LoginPage({ lang, done, toRegister }: { lang: Lang; done: (u: User) => void; toRegister: () => void }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const submit = async () => {
    try {
      const { login } = await import('./api');
      done(await login(username, password));
    } catch (e: any) { setError(e.message); }
  };
  return (
    <div className="login-wrap">
      <div className="login-card">
        <div className="brand"><span className="brand-mark">S</span><span><b>smartenglish</b><small>LEARN WITH PURPOSE</small></span></div>
        <h1>{t('login', lang)}</h1>
        <p>Faqat muassasa administratori bergan login va parol bilan kiring.</p>
        <div className="field"><label>Login</label><input className="input" value={username} onChange={(e) => setUsername(e.target.value)} /></div>
        <div className="field"><label>Parol</label><input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></div>
        {error && <p className="error">{error}</p>}
        <button className="btn" style={{ width: '100%' }} onClick={submit}>{t('login', lang)}</button>
        <p style={{ textAlign: 'center', marginTop: 12 }}>{t('noAccount', lang)} <button className="btn ghost" onClick={toRegister}>{t('register', lang)}</button></p>
      </div>
    </div>
  );
}
