package handlers

import (
	"database/sql"
	"encoding/json"
	"net/http"
	"strconv"

	"github.com/gin-gonic/gin"

	"smartenglish/internal/auth"
	"smartenglish/internal/db"
)

type Server struct {
	DB     *db.DB
	Secret string
}

func j(s string) any {
	if s == "" {
		return nil
	}
	var v any
	if json.Unmarshal([]byte(s), &v) == nil {
		return v
	}
	return s
}

func scanJSON(rows *sql.Rows, dest ...any) error {
	return rows.Scan(dest...)
}

func (s *Server) Health(c *gin.Context) {
	c.JSON(http.StatusOK, gin.H{"status": "ok", "service": "smart-english-go"})
}

// POST /api/auth/login
func (s *Server) Login(c *gin.Context) {
	var req struct {
		Username string `json:"username"`
		Password string `json:"password"`
	}
	if err := c.ShouldBindJSON(&req); err != nil || req.Username == "" || req.Password == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Login va parol kiriting"})
		return
	}
	var id int64
	var hash, role, first, last string
	var active int
	err := s.DB.QueryRow(s.DB.Q("SELECT id,password_hash,role,first_name,last_name,is_active FROM users WHERE username=?"),
		req.Username).Scan(&id, &hash, &role, &first, &last, &active)
	if err != nil || active != 1 || !auth.CheckPassword(hash, req.Password) {
		c.JSON(http.StatusUnauthorized, gin.H{"error": "Login yoki parol noto'g'ri"})
		return
	}
	tok, err := auth.NewToken(s.Secret, id, req.Username, role)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Token yaratilmadi"})
		return
	}
	c.JSON(http.StatusOK, gin.H{"token": tok, "user": gin.H{
		"id": id, "username": req.Username, "role": role, "first_name": first, "last_name": last}})
}

// POST /api/auth/register — o'quvchi o'zi ro'yxatdan o'tadi (rol faqat student).
func (s *Server) Register(c *gin.Context) {
	var req struct {
		Username   string   `json:"username"`
		Password   string   `json:"password"`
		FirstName  string   `json:"first_name"`
		LastName   string   `json:"last_name"`
		TrackID    *int64   `json:"track_id"`
		TargetBand *float64 `json:"target_band"`
	}
	if err := c.ShouldBindJSON(&req); err != nil || req.Username == "" || len(req.Password) < 8 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Login va kamida 8 belgili parol shart"})
		return
	}
	hash, _ := auth.HashPassword(req.Password)
	res, err := s.DB.Exec(s.DB.Q("INSERT INTO users(username,password_hash,first_name,last_name,role,is_active) VALUES(?,?,?,?,?,1)"),
		req.Username, hash, req.FirstName, req.LastName, "student")
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Bu login band — boshqasini tanlang"})
		return
	}
	id, _ := res.LastInsertId()
	if req.TrackID != nil && *req.TrackID > 0 {
		s.DB.Exec(s.DB.Q("INSERT INTO enrollments(user_id,track_id,target_band,is_primary) VALUES(?,?,?,1) ON CONFLICT(user_id,track_id) DO NOTHING"),
			id, *req.TrackID, req.TargetBand)
	}
	tok, err := auth.NewToken(s.Secret, id, req.Username, "student")
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Token yaratilmadi"})
		return
	}
	c.JSON(http.StatusCreated, gin.H{"token": tok, "user": gin.H{
		"id": id, "username": req.Username, "role": "student", "first_name": req.FirstName, "last_name": req.LastName}})
}

// GET /api/me
func (s *Server) Me(c *gin.Context) {
	uid := auth.UID(c)
	var u struct {
		ID       int64  `json:"id"`
		Username string `json:"username"`
		First    string `json:"first_name"`
		Last     string `json:"last_name"`
		Email    string `json:"email"`
		Phone    string `json:"phone"`
		Role     string `json:"role"`
		Lang     string `json:"preferred_language"`
		Region   string `json:"region"`
	}
	err := s.DB.QueryRow(s.DB.Q("SELECT id,username,first_name,last_name,email,phone,role,preferred_language,region FROM users WHERE id=?"),
		uid).Scan(&u.ID, &u.Username, &u.First, &u.Last, &u.Email, &u.Phone, &u.Role, &u.Lang, &u.Region)
	if err != nil {
		c.JSON(http.StatusNotFound, gin.H{"error": "Foydalanuvchi topilmadi"})
		return
	}
	c.JSON(http.StatusOK, u)
}

// GET /api/dashboard
func (s *Server) Dashboard(c *gin.Context) {
	uid := auth.UID(c)
	role := auth.Role(c)
	if auth.IsStaff(role) {
		var learners, courses, pending int
		s.DB.QueryRow(s.DB.Q("SELECT COUNT(*) FROM users WHERE role='student' AND is_active=1")).Scan(&learners)
		s.DB.QueryRow(s.DB.Q("SELECT COUNT(*) FROM courses WHERE status='published'")).Scan(&courses)
		s.DB.QueryRow(s.DB.Q("SELECT COUNT(*) FROM submissions WHERE status='pending'")).Scan(&pending)
		c.JSON(http.StatusOK, gin.H{"role": role, "learners": learners, "active_courses": courses, "pending_submissions": pending})
		return
	}
	// O'quvchi: enrollment + skill + tavsiya + oxirgi urinishlar
	enrolls := s.list("SELECT e.id,e.track_id,t.slug,t.kind,t.title,e.target_band,e.target_cefr,e.is_primary FROM enrollments e JOIN tracks t ON t.id=e.track_id WHERE e.user_id=?", uid)
	skills := s.list("SELECT skill,band_score,cefr_level,accuracy FROM skill_profiles WHERE user_id=?", uid)
	recs := s.list("SELECT r.id,r.reason,r.skill,r.question_type,r.status,l.title FROM recommendations r LEFT JOIN lessons l ON l.id=r.lesson_id WHERE r.user_id=? AND r.status='open'", uid)
	attempts := s.list("SELECT a.id,a.assessment_id,ast.title,a.status,a.score,a.band_score,a.cefr_level,a.started_at FROM attempts a JOIN assessments ast ON ast.id=a.assessment_id WHERE a.user_id=? ORDER BY a.id DESC LIMIT 5", uid)
	var done, total int
	s.DB.QueryRow(s.DB.Q("SELECT COUNT(*) FROM lesson_progress WHERE user_id=? AND completed=1"), uid).Scan(&done)
	s.DB.QueryRow(s.DB.Q("SELECT COUNT(*) FROM lessons l JOIN modules m ON m.id=l.module_id JOIN courses co ON co.id=m.course_id JOIN enrollments e ON e.track_id=co.track_id WHERE e.user_id=? AND l.is_published=1"), uid).Scan(&total)
	c.JSON(http.StatusOK, gin.H{"role": role, "enrollments": enrolls, "skills": skills,
		"open_recommendations": recs, "recent_attempts": attempts, "completed_lessons": done, "total_lessons": total})
}

func (s *Server) list(query string, args ...any) []map[string]any {
	rows, err := s.DB.Query(s.DB.Q(query), args...)
	if err != nil {
		return []map[string]any{}
	}
	defer rows.Close()
	cols, _ := rows.Columns()
	out := []map[string]any{}
	for rows.Next() {
		vals := make([]any, len(cols))
		ptrs := make([]any, len(cols))
		for i := range vals {
			ptrs[i] = &vals[i]
		}
		if err := rows.Scan(ptrs...); err != nil {
			continue
		}
		m := map[string]any{}
		for i, col := range cols {
			switch v := vals[i].(type) {
			case []byte:
				m[col] = j(string(v))
			case string:
				m[col] = j(v)
			default:
				m[col] = v
			}
		}
		out = append(out, m)
	}
	return out
}

// --- Tracks ---
func (s *Server) Tracks(c *gin.Context) {
	role := auth.Role(c)
	if c.Request.Method == http.MethodPost {
		if !auth.IsStaff(role) {
			c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
			return
		}
		var req struct {
			Slug  string         `json:"slug"`
			Kind  string         `json:"kind"`
			Title map[string]any `json:"title"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.Slug == "" || req.Kind == "" {
			c.JSON(http.StatusBadRequest, gin.H{"error": "slug va kind shart"})
			return
		}
		title, _ := json.Marshal(req.Title)
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO tracks(slug,kind,title) VALUES(?,?,?)"), req.Slug, req.Kind, string(title))
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yaratib bo'lmadi (slug takrorlanishi mumkin)"})
			return
		}
		id, _ := res.LastInsertId()
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	rows := s.list("SELECT id,slug,kind,title,description,is_active FROM tracks WHERE is_active=1 ORDER BY id")
	c.JSON(http.StatusOK, rows)
}

// --- Courses ---
func (s *Server) Courses(c *gin.Context) {
	role := auth.Role(c)
	if c.Request.Method == http.MethodPost {
		if !auth.IsStaff(role) {
			c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
			return
		}
		var req struct {
			TrackID int            `json:"track_id"`
			Slug    string         `json:"slug"`
			Title   map[string]any `json:"title"`
			Level   string         `json:"level"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.TrackID == 0 || req.Slug == "" {
			c.JSON(http.StatusBadRequest, gin.H{"error": "track_id va slug shart"})
			return
		}
		title, _ := json.Marshal(req.Title)
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO courses(track_id,slug,title,level,status,created_by) VALUES(?,?,?,?,?,?)"),
			req.TrackID, req.Slug, string(title), req.Level, "draft", auth.UID(c))
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yaratib bo'lmadi"})
			return
		}
		id, _ := res.LastInsertId()
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	if auth.IsStaff(role) {
		c.JSON(http.StatusOK, s.list("SELECT id,track_id,slug,title,level,status FROM courses ORDER BY id"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,track_id,slug,title,level,status FROM courses WHERE status='published' ORDER BY id"))
}

func (s *Server) CourseByID(c *gin.Context) {
	id, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	rows := s.list("SELECT id,track_id,slug,title,description,level,status FROM courses WHERE id=?", id)
	if len(rows) == 0 {
		c.JSON(http.StatusNotFound, gin.H{"error": "Kurs topilmadi"})
		return
	}
	modules := s.list("SELECT id,title,skill,ord FROM modules WHERE course_id=? ORDER BY ord", id)
	for i := range modules {
		mid := int64(0)
		if v, ok := modules[i]["id"].(int64); ok {
			mid = v
		}
		modules[i]["lessons"] = s.list("SELECT id,title,kind,skill,level,duration_minutes,ord,is_published FROM lessons WHERE module_id=? ORDER BY ord", mid)
	}
	rows[0]["modules"] = modules
	c.JSON(http.StatusOK, rows[0])
}

// --- Modules / Lessons ---
func (s *Server) Modules(c *gin.Context) {
	course := c.Query("course")
	if course != "" {
		c.JSON(http.StatusOK, s.list("SELECT id,course_id,title,skill,ord FROM modules WHERE course_id=? ORDER BY ord", course))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,course_id,title,skill,ord FROM modules ORDER BY course_id,ord"))
}

func (s *Server) Lessons(c *gin.Context) {
	mod := c.Query("module")
	if mod != "" {
		c.JSON(http.StatusOK, s.list("SELECT id,module_id,title,objective,kind,skill,level,duration_minutes,ord,is_published FROM lessons WHERE module_id=? ORDER BY ord", mod))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,module_id,title,kind,skill,level,duration_minutes,ord,is_published FROM lessons ORDER BY module_id,ord"))
}

func (s *Server) LessonProgress(c *gin.Context) {
	uid := auth.UID(c)
	id, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	var req struct {
		VideoPercent int `json:"video_percent"`
		Completed    bool `json:"completed"`
	}
	_ = c.ShouldBindJSON(&req)
	_, err := s.DB.Exec(s.DB.Q("INSERT INTO lesson_progress(user_id,lesson_id,video_percent,completed,updated_at) VALUES(?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(user_id,lesson_id) DO UPDATE SET video_percent=excluded.video_percent,completed=excluded.completed,updated_at=CURRENT_TIMESTAMP"),
		uid, id, req.VideoPercent, boolInt(req.Completed))
	if err != nil {
		// Postgres uchun ON CONFLICT sintaksisi bir xil; xatoda oddiy update urinish
		_, _ = s.DB.Exec(s.DB.Q("UPDATE lesson_progress SET video_percent=?,completed=?,updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND lesson_id=?"),
			req.VideoPercent, boolInt(req.Completed), uid, id)
	}
	if req.Completed {
		s.DB.Exec(s.DB.Q("UPDATE recommendations SET status='closed' WHERE user_id=? AND lesson_id=? AND status='open'"), uid, id)
	}
	c.JSON(http.StatusOK, gin.H{"ok": true})
}

func boolInt(b bool) int {
	if b {
		return 1
	}
	return 0
}
