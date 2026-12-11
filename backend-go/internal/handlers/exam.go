package handlers

import (
	"encoding/json"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/gin-gonic/gin"

	"smartenglish/internal/auth"
)

// --- Question bank ---
func (s *Server) Questions(c *gin.Context) {
	role := auth.Role(c)
	if c.Request.Method == http.MethodPost {
		if role != "teacher" && !auth.IsStaff(role) {
			c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
			return
		}
		var req struct {
			Skill         string         `json:"skill"`
			QuestionType  string         `json:"question_type"`
			Difficulty    string         `json:"difficulty"`
			Prompt        map[string]any `json:"prompt"`
			Passage       map[string]any `json:"passage"`
			Options       []any          `json:"options"`
			AnswerKey     map[string]any `json:"answer_key"`
			Explanation   map[string]any `json:"explanation"`
			WeaknessTags  []string       `json:"weakness_tags"`
			Points        float64        `json:"points"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.Skill == "" || req.QuestionType == "" {
			c.JSON(http.StatusBadRequest, gin.H{"error": "skill va question_type shart"})
			return
		}
		prompt, _ := json.Marshal(req.Prompt)
		passage, _ := json.Marshal(req.Passage)
		options, _ := json.Marshal(req.Options)
		answer, _ := json.Marshal(req.AnswerKey)
		expl, _ := json.Marshal(req.Explanation)
		tags, _ := json.Marshal(req.WeaknessTags)
		approved := 0
		if auth.IsStaff(role) {
			approved = 1
		}
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO questions(skill,question_type,difficulty,prompt,passage,options,answer_key,explanation,weakness_tags,points,created_by,is_approved) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)"),
			req.Skill, req.QuestionType, req.Difficulty, string(prompt), string(passage), string(options),
			string(answer), string(expl), string(tags), req.Points, auth.UID(c), approved)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yaratib bo'lmadi"})
			return
		}
		id, _ := res.LastInsertId()
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	if auth.IsStaff(role) {
		c.JSON(http.StatusOK, s.list("SELECT id,skill,question_type,difficulty,prompt,options,answer_key,is_approved FROM questions ORDER BY id"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,skill,question_type,difficulty,prompt,options,is_approved FROM questions WHERE is_approved=1 ORDER BY id"))
}

// --- Assessments ---
func (s *Server) Assessments(c *gin.Context) {
	role := auth.Role(c)
	if c.Request.Method == http.MethodPost {
		if !auth.IsStaff(role) {
			c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
			return
		}
		var req struct {
			TrackID   int            `json:"track_id"`
			CourseID  *int           `json:"course_id"`
			Title     map[string]any `json:"title"`
			Kind      string         `json:"kind"`
			Duration  int            `json:"duration_minutes"`
			Attempts  int            `json:"max_attempts"`
			Sections  []any          `json:"sections"`
			BandCut   map[string]any `json:"band_cut_scores"`
			CefrCut   map[string]any `json:"cefr_cut_scores"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || req.TrackID == 0 {
			c.JSON(http.StatusBadRequest, gin.H{"error": "track_id shart"})
			return
		}
		title, _ := json.Marshal(req.Title)
		sections, _ := json.Marshal(req.Sections)
		band, _ := json.Marshal(req.BandCut)
		cefr, _ := json.Marshal(req.CefrCut)
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO assessments(track_id,course_id,title,kind,duration_minutes,max_attempts,sections,band_cut_scores,cefr_cut_scores,published,created_by) VALUES(?,?,?,?,?,?,?,?,?,?,?)"),
			req.TrackID, req.CourseID, string(title), req.Kind, req.Duration, req.Attempts,
			string(sections), string(band), string(cefr), 0, auth.UID(c))
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yaratib bo'lmadi"})
			return
		}
		id, _ := res.LastInsertId()
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	if auth.IsStaff(role) {
		c.JSON(http.StatusOK, s.list("SELECT id,track_id,course_id,title,kind,duration_minutes,max_attempts,sections,band_cut_scores,cefr_cut_scores,published FROM assessments ORDER BY id"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,track_id,course_id,title,kind,duration_minutes,max_attempts,sections,band_cut_scores,cefr_cut_scores,published FROM assessments WHERE published=1 ORDER BY id"))
}

// POST /api/assessments/:id/start
func (s *Server) StartAttempt(c *gin.Context) {
	uid := auth.UID(c)
	aid, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	var maxAttempts, duration int
	var sectionsRaw string
	err := s.DB.QueryRow(s.DB.Q("SELECT max_attempts,duration_minutes,sections FROM assessments WHERE id=?"), aid).Scan(&maxAttempts, &duration, &sectionsRaw)
	if err != nil {
		c.JSON(http.StatusNotFound, gin.H{"error": "Imtihon topilmadi"})
		return
	}
	var used int
	s.DB.QueryRow(s.DB.Q("SELECT COUNT(*) FROM attempts WHERE user_id=? AND assessment_id=?"), uid, aid).Scan(&used)
	if used >= maxAttempts {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Urinishlar limiti tugagan"})
		return
	}
	now := time.Now().UTC()
	deadline := now.Add(time.Duration(duration) * time.Minute)
	state, _ := json.Marshal(map[string]any{"deadline": deadline.Format(time.RFC3339), "started_at": now.Format(time.RFC3339)})
	res, err := s.DB.Exec(s.DB.Q("INSERT INTO attempts(user_id,assessment_id,status,started_at,section_state) VALUES(?,?,?,?,?)"),
		uid, aid, "in_progress", now.Format(time.RFC3339), string(state))
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Boshlab bo'lmadi"})
		return
	}
	attemptID, _ := res.LastInsertId()
	// Savollarni urinishga biriktirish (tasdiqlanganlar)
	rows := s.list("SELECT q.id FROM questions q JOIN assessment_questions aq ON aq.question_id=q.id WHERE aq.assessment_id=? AND q.is_approved=1 ORDER BY aq.ord", aid)
	for _, r := range rows {
		qid, _ := r["id"].(int64)
		s.DB.Exec(s.DB.Q("INSERT INTO answers(attempt_id,question_id,response) VALUES(?,?,?) ON CONFLICT DO NOTHING"), attemptID, qid, "{}")
	}
	questions := s.list("SELECT q.id,q.skill,q.question_type,q.prompt,q.passage,q.options,aq.section FROM questions q JOIN assessment_questions aq ON aq.question_id=q.id JOIN answers a ON a.question_id=q.id AND a.attempt_id=? WHERE aq.assessment_id=? ORDER BY aq.ord", attemptID, aid)
	c.JSON(http.StatusCreated, gin.H{"attempt_id": attemptID, "questions": questions,
		"sections": j(sectionsRaw), "deadline": deadline.Format(time.RFC3339), "autosave_seconds": 10})
}

// POST /api/attempts/:id/save
func (s *Server) SaveAnswer(c *gin.Context) {
	uid := auth.UID(c)
	attemptID, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	var status string
	if err := s.DB.QueryRow(s.DB.Q("SELECT status FROM attempts WHERE id=? AND user_id=?"), attemptID, uid).Scan(&status); err != nil || status != "in_progress" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Urinish faol emas"})
		return
	}
	var req struct {
		QuestionID int64          `json:"question_id"`
		Response   map[string]any `json:"response"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Noto'g'ri so'rov"})
		return
	}
	resp, _ := json.Marshal(req.Response)
	_, err := s.DB.Exec(s.DB.Q("UPDATE answers SET response=? WHERE attempt_id=? AND question_id=?"), string(resp), attemptID, req.QuestionID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Savol urinishga tegishli emas"})
		return
	}
	s.DB.Exec(s.DB.Q("UPDATE attempts SET autosave_version=autosave_version+1 WHERE id=?"), attemptID)
	c.JSON(http.StatusOK, gin.H{"saved": true})
}

// POST /api/attempts/:id/submit — avtomatik baholash + band/CEFR + tavsiya
func (s *Server) SubmitAttempt(c *gin.Context) {
	uid := auth.UID(c)
	attemptID, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	var status, bandCutRaw, cefrCutRaw string
	var assessmentID int64
	err := s.DB.QueryRow(s.DB.Q("SELECT a.status,a.assessment_id,ast.band_cut_scores,ast.cefr_cut_scores FROM attempts a JOIN assessments ast ON ast.id=a.assessment_id WHERE a.id=? AND a.user_id=?"),
		attemptID, uid).Scan(&status, &assessmentID, &bandCutRaw, &cefrCutRaw)
	if err != nil || status != "in_progress" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Urinish faol emas"})
		return
	}
	rows := s.list("SELECT a.question_id,a.response,q.answer_key,q.points,q.skill,q.question_type,q.weakness_tags FROM answers a JOIN questions q ON q.id=a.question_id WHERE a.attempt_id=?", attemptID)
	var score, maxScore float64
	buckets := map[string][2]int{} // skill|type -> [to'g'ri, jami]
	for _, r := range rows {
		qtype, _ := r["question_type"].(string)
		if qtype == "essay" || qtype == "speaking" {
			continue // qo'lda baholanadi
		}
		pts := toFloat(r["points"])
		maxScore += pts
		expected := norm(r["answer_key"])
		actual := norm(r["response"])
		correct := expected == actual
		awarded := 0.0
		if correct {
			awarded = pts
			score += pts
		}
		s.DB.Exec(s.DB.Q("UPDATE answers SET is_correct=?,points_awarded=? WHERE attempt_id=? AND question_id=?"),
			boolInt(correct), awarded, attemptID, r["question_id"])
		skillStr, _ := r["skill"].(string)
		key := skillStr + "|" + qtype
		b := buckets[key]
		b[1]++
		if correct {
			b[0]++
		}
		buckets[key] = b
	}
	pct := 0.0
	if maxScore > 0 {
		pct = score / maxScore * 100
	}
	band := bandFromCut(pct, bandCutRaw)
	cefr := cefrFromCut(pct, cefrCutRaw)
	s.DB.Exec(s.DB.Q("UPDATE attempts SET status='submitted',submitted_at=?,score=?,band_score=?,cefr_level=? WHERE id=?"),
		time.Now().UTC().Format(time.RFC3339), score, band, cefr, attemptID)
	// Skill profil + tavsiya (60% qoida)
	for key, b := range buckets {
		parts := strings.SplitN(key, "|", 2)
		skill, qtype := parts[0], parts[1]
		acc := float64(b[0]) / float64(b[1]) * 100
		s.DB.Exec(s.DB.Q("INSERT INTO skill_profiles(user_id,skill,accuracy) VALUES(?,?,?) ON CONFLICT(user_id,skill) DO UPDATE SET accuracy=excluded.accuracy"),
			uid, skill, acc)
		if acc < 60 {
			lessonID := s.findLesson(skill, qtype)
			reason := qtype + ": " + strconv.Itoa(int(acc)) + "% — 60% dan past"
			s.DB.Exec(s.DB.Q("INSERT INTO recommendations(user_id,lesson_id,reason,skill,question_type,status) VALUES(?,?,?,?,?,?)"),
				uid, lessonID, reason, skill, qtype, "open")
		}
	}
	skills := map[string]any{}
	for key, b := range buckets {
		parts := strings.SplitN(key, "|", 2)
		acc := 0.0
		if b[1] > 0 {
			acc = float64(b[0]) / float64(b[1]) * 100
		}
		skills[parts[0]+"|"+parts[1]] = gin.H{"correct": b[0], "total": b[1], "accuracy": acc}
	}
	c.JSON(http.StatusOK, gin.H{"score": score, "max_score": maxScore, "percentage": pct, "band_score": band, "cefr_level": cefr, "skills": skills})
}

func (s *Server) findLesson(skill, qtype string) any {
	rows := s.list("SELECT id,weakness_tags FROM lessons WHERE is_published=1 AND skill=? ORDER BY id", skill)
	for _, r := range rows {
		tags, _ := r["weakness_tags"].([]any)
		for _, t := range tags {
			if ts, ok := t.(string); ok && (ts == qtype || ts == skill) {
				return r["id"]
			}
		}
	}
	if len(rows) > 0 {
		return rows[0]["id"]
	}
	return nil
}

func toFloat(v any) float64 {
	switch x := v.(type) {
	case float64:
		return x
	case int64:
		return float64(x)
	case int:
		return float64(x)
	default:
		return 0
	}
}

func norm(v any) string {
	switch x := v.(type) {
	case map[string]any:
		if inner, ok := x["value"]; ok {
			return norm(inner)
		}
		b, _ := json.Marshal(x)
		return string(b)
	case string:
		return strings.Join(strings.Fields(strings.ToLower(strings.TrimSpace(x))), " ")
	case float64:
		return strconv.FormatFloat(x, 'f', -1, 64)
	default:
		b, _ := json.Marshal(x)
		return string(b)
	}
}

func bandFromCut(pct float64, raw string) any {
	var table map[string]float64
	if json.Unmarshal([]byte(raw), &table) != nil {
		return nil
	}
	best := -1.0
	var band float64
	for k, v := range table {
		th, err := strconv.ParseFloat(k, 64)
		if err == nil && pct >= th && th > best {
			best, band = th, v
		}
	}
	if best < 0 {
		return nil
	}
	return band
}

func cefrFromCut(pct float64, raw string) string {
	var table map[string]float64
	if json.Unmarshal([]byte(raw), &table) != nil {
		return ""
	}
	best := -1.0
	level := ""
	for k, v := range table {
		if pct >= v && v > best {
			best, level = v, k
		}
	}
	return level
}

// GET /api/attempts
func (s *Server) Attempts(c *gin.Context) {
	uid := auth.UID(c)
	if auth.IsStaff(auth.Role(c)) {
		c.JSON(http.StatusOK, s.list("SELECT id,user_id,assessment_id,status,score,band_score,cefr_level,started_at FROM attempts ORDER BY id DESC LIMIT 100"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,assessment_id,status,score,band_score,cefr_level,started_at FROM attempts WHERE user_id=? ORDER BY id DESC", uid))
}

// --- Submissions (Writing/Speaking) ---
func (s *Server) Submissions(c *gin.Context) {
	uid := auth.UID(c)
	role := auth.Role(c)
	if c.Request.Method == http.MethodPost {
		var req struct {
			Kind         string `json:"kind"`
			TextResponse string `json:"text_response"`
			AssessmentID *int64 `json:"assessment_id"`
		}
		if err := c.ShouldBindJSON(&req); err != nil || (req.Kind != "writing" && req.Kind != "speaking") {
			c.JSON(http.StatusBadRequest, gin.H{"error": "kind: writing|speaking"})
			return
		}
		wc := len(strings.Fields(req.TextResponse))
		res, err := s.DB.Exec(s.DB.Q("INSERT INTO submissions(user_id,assessment_id,kind,text_response,word_count,status) VALUES(?,?,?,?,?,?)"),
			uid, req.AssessmentID, req.Kind, req.TextResponse, wc, "pending")
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "Yuborib bo'lmadi"})
			return
		}
		id, _ := res.LastInsertId()
		c.JSON(http.StatusCreated, gin.H{"id": id})
		return
	}
	if auth.IsStaff(role) || role == "teacher" {
		c.JSON(http.StatusOK, s.list("SELECT id,user_id,assessment_id,kind,text_response,word_count,status,rubric_scores,teacher_feedback,submitted_at FROM submissions ORDER BY id DESC LIMIT 100"))
		return
	}
	c.JSON(http.StatusOK, s.list("SELECT id,assessment_id,kind,word_count,status,rubric_scores,teacher_feedback,submitted_at FROM submissions WHERE user_id=? ORDER BY id DESC", uid))
}

func (s *Server) GradeSubmission(c *gin.Context) {
	role := auth.Role(c)
	if role != "teacher" && !auth.IsStaff(role) {
		c.JSON(http.StatusForbidden, gin.H{"error": "Ruxsat yo'q"})
		return
	}
	id, _ := strconv.ParseInt(c.Param("id"), 10, 64)
	var req struct {
		RubricScores    map[string]float64 `json:"rubric_scores"`
		TeacherFeedback string             `json:"teacher_feedback"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Noto'g'ri so'rov"})
		return
	}
	rubric, _ := json.Marshal(req.RubricScores)
	_, err := s.DB.Exec(s.DB.Q("UPDATE submissions SET rubric_scores=?,teacher_feedback=?,teacher_id=?,status='graded',graded_at=? WHERE id=?"),
		string(rubric), req.TeacherFeedback, auth.UID(c), time.Now().UTC().Format(time.RFC3339), id)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "Baholab bo'lmadi"})
		return
	}
	c.JSON(http.StatusOK, gin.H{"ok": true})
}
