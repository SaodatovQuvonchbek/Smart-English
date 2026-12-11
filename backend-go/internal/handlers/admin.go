package handlers

import (
	"encoding/json"
	"net/http"
	"strconv"
	"time"

	"github.com/gin-gonic/gin"

	"smartenglish/internal/auth"
)

// --- Users (faqat admin yaratadi — ochiq ro'yxatdan o'tish yo'q) ---
func (s *Server) Users(c *gin.Context) {
	role := auth.Role(c)
	if !auth.IsStaff(role) {
		c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
		return
	}
	if c.Request.Method == http.MethodPost {
		var req struct {
			Username string `json:"username"`
			Password string `json:"password"`
			First    string `json:"first_name"`
			Last     string `json:"last_name"`
			Role     string `json:"role"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.Username == "" || len(req.Password) < 12 {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Login va kamida 12 belgili parol shart"})
			return
		}
		if req.Role == "" {
			req.Role = "student"
		}
		hash, _ := auth.HashPassword(req.Password)
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO users(username,password_hash,first_name,last_name,role,is_active) VALUES(?,?,?,?,?,1)"),
			req.Username, hash, req.First, req.Last, req.Role)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yaratib bo'lmadi (login takrorlanishi mumkin)"})
			return
		}
		id, _ := res.LastInsertId()
		s.DB.Exec(s.DB.Q("INSERT INTO audit_logs(actor_id,action,object_type,object_id) VALUES(?,?,?,?)"), auth.UID(c), "user.created", "User", strconv.FormatInt(id, 10))
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,username,first_name,last_name,email,phone,role,preferred_language,is_active,created_at FROM users ORDER BY id"))
}

func (s *Server) DeactivateUser(c *gin.Context) {
	if !auth.IsStaff(auth.Role(c)) {
		c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
		return
	}
	id, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	if id == auth.UID(c) {
		c.JSON(http.StatusBadRequest, gin.H{"error": "O'zingizni bloklay olmaysiz"})
		return
	}
	s.DB.Exec(s.DB.Q("UPDATE users SET is_active=0 WHERE id=?"), id)
	c.JSON(http.StatusOK, gin.H{"ok": true})
}

// --- Enrollments ---
func (s *Server) Enrollments(c *gin.Context) {
	uid := auth.UID(c)
	role := auth.Role(c)
	if c.Request.Method == http.MethodPost {
		if !auth.IsStaff(role) {
			c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
			return
		}
		var req struct {
			UserID     int64   `json:"user_id"`
			TrackID    int64   `json:"track_id"`
			TargetBand *float64 `json:"target_band"`
			TargetCefr string  `json:"target_cefr"`
			IsPrimary  bool    `json:"is_primary"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.UserID == 0 || req.TrackID == 0 {
			c.JSON(http.StatusBadRequest, gin.H{"error": "user_id va track_id shart"})
			return
		}
		if req.IsPrimary {
			s.DB.Exec(s.DB.Q("UPDATE enrollments SET is_primary=0 WHERE user_id=?"), req.UserID)
		}
		_, err := s.DB.Exec(s.DB.Q("INSERT INTO enrollments(user_id,track_id,target_band,target_cefr,is_primary) VALUES(?,?,?,?,?) ON CONFLICT(user_id,track_id) DO UPDATE SET target_band=excluded.target_band,target_cefr=excluded.target_cefr,is_primary=excluded.is_primary"),
			req.UserID, req.TrackID, req.TargetBand, req.TargetCefr, boolInt(req.IsPrimary))
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Biriktirib bo'lmadi"})
			return
		}
		c.JSON(http.StatusCreated, gin.H{"ok": true})
		return
	}
	if auth.IsStaff(role) {
		c.JSON(http.StatusOK, s.list("SELECT e.id,e.user_id,e.track_id,t.slug,e.target_band,e.target_cefr,e.is_primary FROM enrollments e JOIN tracks t ON t.id=e.track_id ORDER BY e.id"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT e.id,e.track_id,t.slug,e.target_band,e.target_cefr,e.is_primary FROM enrollments e JOIN tracks t ON t.id=e.track_id WHERE e.user_id=?", uid))
}

// --- Groups ---
func (s *Server) Groups(c *gin.Context) {
	role := auth.Role(c)
	if role != "teacher" && !auth.IsStaff(role) {
		c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
		return
	}
	if c.Request.Method == http.MethodPost {
		var req struct {
			Name     string `json:"name"`
			TrackID  int64  `json:"track_id"`
			TeacherID int64 `json:"teacher_id"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.Name == "" || req.TrackID == 0 {
			c.JSON(http.StatusBadRequest, gin.H{"error": "name va track_id shart"})
			return
		}
		teacher := req.TeacherID
		if role == "teacher" {
			teacher = auth.UID(c)
		}
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO groups(name,track_id,teacher_id) VALUES(?,?,?)"), req.Name, req.TrackID, teacher)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yaratib bo'lmadi"})
			return
		}
		id, _ := res.LastInsertId()
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,name,track_id,teacher_id,is_active FROM groups ORDER BY id"))
}

// --- Live sessions + attendance ---
func (s *Server) LiveSessions(c *gin.Context) {
	uid := auth.UID(c)
	role := auth.Role(c)
	if c.Request.Method == http.MethodPost {
		if role != "teacher" && !auth.IsStaff(role) {
			c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
			return
		}
		var req struct {
			Title     string `json:"title"`
			GroupID   int64  `json:"group_id"`
			StartsAt  string `json:"starts_at"`
			EndsAt    string `json:"ends_at"`
			MeetingURL string `json:"meeting_url"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.GroupID == 0 {
			c.JSON(http.StatusBadRequest, gin.H{"error": "group_id shart"})
			return
		}
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO live_sessions(title,group_id,teacher_id,starts_at,ends_at,meeting_url,state) VALUES(?,?,?,?,?,?,?)"),
			req.Title, req.GroupID, uid, req.StartsAt, req.EndsAt, req.MeetingURL, "scheduled")
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yaratib bo'lmadi"})
			return
		}
		id, _ := res.LastInsertId()
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	if auth.IsStaff(role) || role == "teacher" {
		c.JSON(http.StatusOK, s.list("SELECT id,title,group_id,teacher_id,starts_at,ends_at,meeting_url,state FROM live_sessions ORDER BY starts_at"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT ls.id,ls.title,ls.starts_at,ls.ends_at,ls.meeting_url,ls.state FROM live_sessions ls JOIN group_students gs ON gs.group_id=ls.group_id WHERE gs.user_id=? ORDER BY ls.starts_at", uid))
}

func (s *Server) CheckIn(c *gin.Context) {
	uid := auth.UID(c)
	var req struct {
		SessionID int64 `json:"session_id"`
	}
	if err := c.ShouldBindJSON(&req); err != nil || req.SessionID == 0 {
		c.JSON(http.StatusBadRequest, gin.H{"error": "session_id shart"})
		return
	}
	_, err := s.DB.Exec(s.DB.Q("INSERT INTO attendance(session_id,user_id,status,joined_at) VALUES(?,?,?,?) ON CONFLICT(session_id,user_id) DO UPDATE SET status='attended',joined_at=excluded.joined_at"),
		req.SessionID, uid, "attended", time.Now().UTC().Format(time.RFC3339))
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Check-in bo'lmadi"})
		return
	}
	c.JSON(http.StatusOK, gin.H{"ok": true})
}

// --- Vocabulary (spaced repetition) ---
func (s *Server) Vocabulary(c *gin.Context) {
	uid := auth.UID(c)
	if c.Request.Method == http.MethodPost {
		var req struct {
			Word string         `json:"word"`
			Meaning map[string]any `json:"meaning"`
			Example map[string]any `json:"example"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.Word == "" {
			c.JSON(http.StatusBadRequest, gin.H{"error": "word shart"})
			return
		}
		meaning, _ := json.Marshal(req.Meaning)
		example, _ := json.Marshal(req.Example)
		_, err := s.DB.Exec(s.DB.Q("INSERT INTO vocabulary(user_id,word,meaning,example) VALUES(?,?,?,?) ON CONFLICT(user_id,word) DO NOTHING"),
			uid, req.Word, string(meaning), string(example))
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Saqlab bo'lmadi"})
			return
		}
		c.JSON(http.StatusCreated, gin.H{"ok": true})
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,word,meaning,example,due_at FROM vocabulary WHERE user_id=? ORDER BY due_at", uid))
}

func (s *Server) ReviewVocabulary(c *gin.Context) {
	uid := auth.UID(c)
	id, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	var req struct {
		Quality int `json:"quality"`
	}
	_ = c.ShouldBindJSON(&req)
	due := time.Now().Add(time.Duration(req.Quality+1) * 24 * time.Hour).Format(time.RFC3339)
	s.DB.Exec(s.DB.Q("UPDATE vocabulary SET due_at=? WHERE id=? AND user_id=?"), due, id, uid)
	c.JSON(http.StatusOK, gin.H{"ok": true})
}

// --- Recommendations ---
func (s *Server) Recommendations(c *gin.Context) {
	uid := auth.UID(c)
	if auth.IsStaff(auth.Role(c)) {
		c.JSON(http.StatusOK, s.list("SELECT id,user_id,lesson_id,reason,skill,question_type,status FROM recommendations ORDER BY id DESC LIMIT 100"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,lesson_id,reason,skill,question_type,status FROM recommendations WHERE user_id=? ORDER BY id DESC", uid))
}
