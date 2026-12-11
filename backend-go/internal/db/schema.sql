CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  first_name TEXT DEFAULT '',
  last_name TEXT DEFAULT '',
  email TEXT DEFAULT '',
  phone TEXT DEFAULT '',
  role TEXT NOT NULL DEFAULT 'student',
  preferred_language TEXT DEFAULT 'uz',
  region TEXT DEFAULT '',
  age_group TEXT DEFAULT '',
  is_active INTEGER DEFAULT 1,
  created_at TEXT DEFAULT (CURRENT_TIMESTAMP)
);
CREATE TABLE IF NOT EXISTS tracks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL,
  title TEXT DEFAULT '{}',
  description TEXT DEFAULT '{}',
  is_active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS enrollments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  track_id INTEGER NOT NULL REFERENCES tracks(id),
  target_band REAL,
  target_cefr TEXT DEFAULT '',
  exam_date TEXT DEFAULT '',
  is_primary INTEGER DEFAULT 0,
  UNIQUE(user_id, track_id)
);
CREATE TABLE IF NOT EXISTS courses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  track_id INTEGER NOT NULL REFERENCES tracks(id),
  slug TEXT UNIQUE NOT NULL,
  title TEXT DEFAULT '{}',
  description TEXT DEFAULT '{}',
  level TEXT DEFAULT '',
  status TEXT DEFAULT 'draft',
  created_by INTEGER REFERENCES users(id),
  created_at TEXT DEFAULT (CURRENT_TIMESTAMP)
);
CREATE TABLE IF NOT EXISTS modules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_id INTEGER NOT NULL REFERENCES courses(id),
  title TEXT DEFAULT '{}',
  skill TEXT DEFAULT '',
  ord INTEGER DEFAULT 0,
  UNIQUE(course_id, ord)
);
CREATE TABLE IF NOT EXISTS lessons (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  module_id INTEGER NOT NULL REFERENCES modules(id),
  title TEXT DEFAULT '{}',
  objective TEXT DEFAULT '{}',
  kind TEXT DEFAULT 'text',
  skill TEXT DEFAULT '',
  level TEXT DEFAULT '',
  duration_minutes INTEGER DEFAULT 15,
  ord INTEGER DEFAULT 0,
  weakness_tags TEXT DEFAULT '[]',
  is_published INTEGER DEFAULT 0,
  UNIQUE(module_id, ord)
);
CREATE TABLE IF NOT EXISTS lesson_progress (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  lesson_id INTEGER NOT NULL REFERENCES lessons(id),
  video_percent INTEGER DEFAULT 0,
  completed INTEGER DEFAULT 0,
  updated_at TEXT DEFAULT (CURRENT_TIMESTAMP),
  UNIQUE(user_id, lesson_id)
);
CREATE TABLE IF NOT EXISTS questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  skill TEXT NOT NULL,
  question_type TEXT NOT NULL,
  difficulty TEXT DEFAULT '',
  prompt TEXT DEFAULT '{}',
  passage TEXT DEFAULT '{}',
  options TEXT DEFAULT '[]',
  answer_key TEXT DEFAULT '{}',
  explanation TEXT DEFAULT '{}',
  topic_tags TEXT DEFAULT '[]',
  weakness_tags TEXT DEFAULT '[]',
  points REAL DEFAULT 1,
  created_by INTEGER REFERENCES users(id),
  is_approved INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS assessments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  track_id INTEGER NOT NULL REFERENCES tracks(id),
  course_id INTEGER REFERENCES courses(id),
  title TEXT DEFAULT '{}',
  kind TEXT DEFAULT 'practice',
  duration_minutes INTEGER DEFAULT 30,
  max_attempts INTEGER DEFAULT 3,
  passing_score REAL DEFAULT 60,
  sections TEXT DEFAULT '[]',
  band_cut_scores TEXT DEFAULT '{}',
  cefr_cut_scores TEXT DEFAULT '{}',
  published INTEGER DEFAULT 0,
  created_by INTEGER REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS assessment_questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  assessment_id INTEGER NOT NULL REFERENCES assessments(id),
  question_id INTEGER NOT NULL REFERENCES questions(id),
  ord INTEGER DEFAULT 0,
  section TEXT DEFAULT '',
  UNIQUE(assessment_id, question_id)
);
CREATE TABLE IF NOT EXISTS attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  assessment_id INTEGER NOT NULL REFERENCES assessments(id),
  status TEXT DEFAULT 'in_progress',
  started_at TEXT DEFAULT (CURRENT_TIMESTAMP),
  submitted_at TEXT DEFAULT '',
  score REAL,
  band_score REAL,
  cefr_level TEXT DEFAULT '',
  section_state TEXT DEFAULT '{}',
  autosave_version INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS answers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  attempt_id INTEGER NOT NULL REFERENCES attempts(id),
  question_id INTEGER NOT NULL REFERENCES questions(id),
  response TEXT DEFAULT '{}',
  is_correct INTEGER,
  points_awarded REAL,
  UNIQUE(attempt_id, question_id)
);
CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  assessment_id INTEGER REFERENCES assessments(id),
  kind TEXT NOT NULL,
  text_response TEXT DEFAULT '',
  word_count INTEGER DEFAULT 0,
  status TEXT DEFAULT 'pending',
  rubric_scores TEXT DEFAULT '{}',
  teacher_feedback TEXT DEFAULT '',
  teacher_id INTEGER REFERENCES users(id),
  submitted_at TEXT DEFAULT (CURRENT_TIMESTAMP),
  graded_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS skill_profiles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  skill TEXT NOT NULL,
  band_score REAL,
  cefr_level TEXT DEFAULT '',
  accuracy REAL,
  UNIQUE(user_id, skill)
);
CREATE TABLE IF NOT EXISTS recommendations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  lesson_id INTEGER REFERENCES lessons(id),
  reason TEXT DEFAULT '',
  skill TEXT DEFAULT '',
  question_type TEXT DEFAULT '',
  status TEXT DEFAULT 'open',
  created_at TEXT DEFAULT (CURRENT_TIMESTAMP)
);
CREATE TABLE IF NOT EXISTS groups (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  track_id INTEGER NOT NULL REFERENCES tracks(id),
  teacher_id INTEGER NOT NULL REFERENCES users(id),
  is_active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS group_students (
  group_id INTEGER NOT NULL REFERENCES groups(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  UNIQUE(group_id, user_id)
);
CREATE TABLE IF NOT EXISTS live_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT DEFAULT '',
  group_id INTEGER NOT NULL REFERENCES groups(id),
  teacher_id INTEGER NOT NULL REFERENCES users(id),
  starts_at TEXT DEFAULT '',
  ends_at TEXT DEFAULT '',
  meeting_url TEXT DEFAULT '',
  state TEXT DEFAULT 'scheduled'
);
CREATE TABLE IF NOT EXISTS attendance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id INTEGER NOT NULL REFERENCES live_sessions(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  status TEXT DEFAULT 'registered',
  joined_at TEXT DEFAULT '',
  UNIQUE(session_id, user_id)
);
CREATE TABLE IF NOT EXISTS vocabulary (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  word TEXT NOT NULL,
  meaning TEXT DEFAULT '{}',
  example TEXT DEFAULT '{}',
  part_of_speech TEXT DEFAULT '',
  due_at TEXT DEFAULT (CURRENT_TIMESTAMP),
  UNIQUE(user_id, word)
);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT DEFAULT '{}',
  body TEXT DEFAULT '{}',
  read_at TEXT DEFAULT '',
  created_at TEXT DEFAULT (CURRENT_TIMESTAMP)
);
CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id INTEGER REFERENCES users(id),
  action TEXT DEFAULT '',
  object_type TEXT DEFAULT '',
  object_id TEXT DEFAULT '',
  created_at TEXT DEFAULT (CURRENT_TIMESTAMP)
);
CREATE TABLE IF NOT EXISTS recommendation_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  accuracy_threshold REAL DEFAULT 60,
  band_gap_threshold REAL DEFAULT 1.0,
  repeat_attempts INTEGER DEFAULT 3,
  is_active INTEGER DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_attempts_user ON attempts(user_id);
CREATE INDEX IF NOT EXISTS idx_attempts_assessment ON attempts(assessment_id);
CREATE INDEX IF NOT EXISTS idx_answers_attempt ON answers(attempt_id);
CREATE INDEX IF NOT EXISTS idx_questions_skill ON questions(skill, question_type);
CREATE INDEX IF NOT EXISTS idx_lessons_module ON lessons(module_id);
CREATE INDEX IF NOT EXISTS idx_modules_course ON modules(course_id);
CREATE INDEX IF NOT EXISTS idx_courses_track ON courses(track_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_user ON enrollments(user_id);
CREATE INDEX IF NOT EXISTS idx_submissions_user ON submissions(user_id);
CREATE INDEX IF NOT EXISTS idx_vocab_user ON vocabulary(user_id);
CREATE INDEX IF NOT EXISTS idx_recs_user ON recommendations(user_id);
CREATE INDEX IF NOT EXISTS idx_progress_user ON lesson_progress(user_id);
