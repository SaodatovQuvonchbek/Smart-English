package seed

import (
	"encoding/json"
	"fmt"

	"smartenglish/internal/auth"
	"smartenglish/internal/db"
)

func t(uz, ru, en string) string {
	b, _ := json.Marshal(map[string]string{"uz": uz, "ru": ru, "en": en})
	return string(b)
}

// Run — demo kontentni idempotent yuklaydi. Qayta ishga tushsa takrorlamaydi.
func Run(d *db.DB) error {
	admin, err := user(d, "admin", "Admin-2026-ChangeMe!", "Admin", "Tizim", "super_admin")
	if err != nil {
		return err
	}
	teacher, err := user(d, "teacher", "Demo-Teacher-2026!", "Malika", "Rahimova", "teacher")
	if err != nil {
		return err
	}
	student, err := user(d, "student", "Demo-Student-2026!", "Aziz", "Karimov", "student")
	if err != nil {
		return err
	}
	d.Exec(d.Q("INSERT INTO recommendation_rules(name,accuracy_threshold,band_gap_threshold,repeat_attempts,is_active) VALUES(?,?,?,?,?) ON CONFLICT(name) DO NOTHING"),
		"standart-60", 60, 1.0, 3, 1)
	tracks := map[string]int64{}
	for _, tr := range []struct{ slug, kind, title string }{
		{"ielts-academic", "ielts_academic", t("IELTS Academic", "IELTS Academic", "IELTS Academic")},
		{"ielts-general", "ielts_general", t("IELTS General Training", "IELTS General Training", "IELTS General Training")},
		{"cefr", "cefr", t("CEFR / Multilevel", "CEFR / Multilevel", "CEFR / Multilevel")},
		{"icao", "icao", t("Aviation English / ICAO", "Авиационный английский / ICAO", "Aviation English / ICAO")},
	} {
		id, err := track(d, tr.slug, tr.kind, tr.title)
		if err != nil {
			return err
		}
		tracks[tr.kind] = id
	}
	courses := map[string]int64{}
	for _, co := range []struct{ slug string; track int64; title string }{
		{"ielts-academic-foundation", tracks["ielts_academic"], t("IELTS Academic — Foundation", "IELTS Academic — Foundation", "IELTS Academic — Foundation")},
		{"cefr-b1-b2", tracks["cefr"], t("CEFR B1–B2", "CEFR B1–B2", "CEFR B1–B2")},
		{"icao-aviation", tracks["icao"], t("Aviation English / ICAO", "Авиационный английский / ICAO", "Aviation English / ICAO")},
	} {
		id, err := course(d, co.slug, co.track, co.title, admin)
		if err != nil {
			return err
		}
		courses[co.slug] = id
		if err := modules(d, id); err != nil {
			return err
		}
	}
	qs, err := questions(d, admin)
	if err != nil {
		return err
	}
	if err := assessments(d, tracks["ielts_academic"], tracks["cefr"], courses, qs, admin); err != nil {
		return err
	}
	if err := links(d, tracks["ielts_academic"], teacher, student); err != nil {
		return err
	}
	fmt.Println("Demo kontent tayyor: admin / teacher / student")
	return nil
}

func user(d *db.DB, username, pass, first, last, role string) (int64, error) {
	var id int64
	err := d.QueryRow(d.Q("SELECT id FROM users WHERE username=?"), username).Scan(&id)
	if err == nil {
		return id, nil
	}
	hash, _ := auth.HashPassword(pass)
	res, err := d.Exec(d.Q("INSERT INTO users(username,password_hash,first_name,last_name,role,is_active) VALUES(?,?,?,?,?,1)"),
		username, hash, first, last, role)
	if err != nil {
		return 0, err
	}
	return res.LastInsertId()
}

func track(d *db.DB, slug, kind, title string) (int64, error) {
	var id int64
	if err := d.QueryRow(d.Q("SELECT id FROM tracks WHERE slug=?"), slug).Scan(&id); err == nil {
		return id, nil
	}
	res, err := d.Exec(d.Q("INSERT INTO tracks(slug,kind,title) VALUES(?,?,?)"), slug, kind, title)
	if err != nil {
		return 0, err
	}
	return res.LastInsertId()
}

func course(d *db.DB, slug string, trackID int64, title string, admin int64) (int64, error) {
	var id int64
	if err := d.QueryRow(d.Q("SELECT id FROM courses WHERE slug=?"), slug).Scan(&id); err == nil {
		return id, nil
	}
	res, err := d.Exec(d.Q("INSERT INTO courses(track_id,slug,title,level,status,created_by) VALUES(?,?,?,?,?,?)"),
		trackID, slug, title, "B1", "published", admin)
	if err != nil {
		return 0, err
	}
	return res.LastInsertId()
}

func modules(d *db.DB, courseID int64) error {
	for _, m := range []struct {
		ord   int
		skill string
	}{
		{1, "listening"}, {2, "reading"}, {3, "writing"}, {4, "speaking"},
	} {
		var mid int64
		err := d.QueryRow(d.Q("SELECT id FROM modules WHERE course_id=? AND ord=?"), courseID, m.ord).Scan(&mid)
		if err != nil {
			res, err := d.Exec(d.Q("INSERT INTO modules(course_id,title,skill,ord) VALUES(?,?,?,?)"),
				courseID, t(m.skill, m.skill, m.skill), m.skill, m.ord)
			if err != nil {
				return err
			}
			mid, _ = res.LastInsertId()
		}
		for _, l := range []struct {
			ord   int
			kind  string
			tags  string
		}{
			{1, "text", `["single"]`},
			{2, "text", `["single","gap"]`},
			{3, "exercise", `["single","gap","true_false_ng"]`},
		} {
			_, err := d.Exec(d.Q("INSERT INTO lessons(module_id,title,kind,skill,level,duration_minutes,ord,weakness_tags,is_published) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(module_id,ord) DO NOTHING"),
				mid, t(m.skill+" "+string(rune('0'+l.ord)), m.skill+" "+string(rune('0'+l.ord)), m.skill+" "+string(rune('0'+l.ord))),
				l.kind, m.skill, "B1", 15, l.ord, l.tags, 1)
			if err != nil {
				return err
			}
		}
	}
	return nil
}

func questions(d *db.DB, admin int64) ([]int64, error) {
	specs := []struct{ skill, qtype, prompt, answer, tags string }{
		{"listening", "single", t("Audio 1: Kutubxona qachon ochiladi?", "Аудио 1: Когда открывается библиотека?", "Audio 1: When does the library open?"), `{"value":"08:00"}`, `["single"]`},
		{"listening", "gap", t("Bo'sh joyni to'ldiring: The meeting starts at ___.", "Заполните пропуск.", "Complete the gap."), `{"value":"nine"}`, `["gap"]`},
		{"reading", "true_false_ng", t("Matn: Museum dushanba bepul. True/False/Not Given", "Текст: Музей бесплатен в понедельник.", "Passage: The museum is free on Mondays."), `{"value":"true"}`, `["true_false_ng"]`},
		{"reading", "yes_no_ng", t("Matn: Muallif yangi siyosatga qo'shiladi. Yes/No/Not Given", "Текст: Автор согласен с политикой.", "Passage: The author agrees with the policy."), `{"value":"yes"}`, `["yes_no_ng"]`},
		{"reading", "matching", t("Sarlavhalarni moslashtiring (1-3).", "Сопоставьте заголовки.", "Match the headings."), `{"value":"1-2-3"}`, `["matching"]`},
		{"reading", "short", t("Qisqa javob: eng arzon narx?", "Краткий ответ: самая низкая цена?", "Short answer: cheapest price?"), `{"value":"50"}`, `["short"]`},
		{"writing", "essay", t("Writing Task 2: Technology makes life easier. Discuss. (250+ so'z)", "Writing Task 2: эссе (250+ слов).", "Writing Task 2: essay (250+ words)."), `{}`, `["essay"]`},
		{"speaking", "speaking", t("Speaking Part 1: Describe your hometown.", "Speaking Part 1: опишите родной город.", "Speaking Part 1: Describe your hometown."), `{}`, `["speaking"]`},
		{"reading", "single", t("Grammar: She ___ to school every day.", "Грамматика: She ___ to school.", "Grammar: She ___ to school."), `{"value":"goes"}`, `["single"]`},
		{"reading", "ordering", t("So'z tartibi: to / go / I / school", "Порядок слов.", "Word order."), `{"value":"I go to school"}`, `["ordering"]`},
	}
	var out []int64
	for _, q := range specs {
		var id int64
		err := d.QueryRow(d.Q("SELECT id FROM questions WHERE skill=? AND question_type=? AND prompt=?"), q.skill, q.qtype, q.prompt).Scan(&id)
		if err != nil {
			res, err := d.Exec(d.Q("INSERT INTO questions(skill,question_type,difficulty,prompt,options,answer_key,weakness_tags,points,created_by,is_approved) VALUES(?,?,?,?,?,?,?,?,?,?)"),
				q.skill, q.qtype, "B1", q.prompt, "[]", q.answer, q.tags, 1, admin, 1)
			if err != nil {
				return nil, err
			}
			id, _ = res.LastInsertId()
		}
		out = append(out, id)
	}
	return out, nil
}

func assessments(d *db.DB, ieltsTrack, cefrTrack int64, courses map[string]int64, qs []int64, admin int64) error {
	band := `{"0":0,"30":4.0,"40":4.5,"50":5.0,"60":5.5,"70":6.0,"80":6.5,"90":7.0,"95":7.5}`
	cefr := `{"A1":0,"A2":40,"B1":55,"B2":70,"C1":85}`
	sections := `[{"key":"listening","name":"Listening","duration_minutes":10},{"key":"reading","name":"Reading","duration_minutes":10},{"key":"writing","name":"Writing","duration_minutes":5},{"key":"speaking","name":"Speaking","duration_minutes":5}]`
	specs := []struct {
		title  string
		track  int64
		course int64
		kind   string
		mins   int
	}{
		{"diagnostika-ielts", ieltsTrack, courses["ielts-academic-foundation"], "diagnostic", 30},
		{"mock-ielts-demo", ieltsTrack, courses["ielts-academic-foundation"], "mock", 60},
		{"cefr-b1-amaliyot", cefrTrack, courses["cefr-b1-b2"], "practice", 30},
	}
	for _, a := range specs {
		var aid int64
		err := d.QueryRow(d.Q("SELECT id FROM assessments WHERE title=?"), t(a.title, a.title, a.title)).Scan(&aid)
		if err != nil {
			res, err := d.Exec(d.Q("INSERT INTO assessments(track_id,course_id,title,kind,duration_minutes,max_attempts,passing_score,sections,band_cut_scores,cefr_cut_scores,published,created_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)"),
				a.track, a.course, t(a.title, a.title, a.title), a.kind, a.mins, 5, 60, sections, band, cefr, 1, admin)
			if err != nil {
				return err
			}
			aid, _ = res.LastInsertId()
		}
		for i, qid := range qs {
			section := "reading"
			var skill string
			d.QueryRow(d.Q("SELECT skill FROM questions WHERE id=?"), qid).Scan(&skill)
			if skill == "listening" || skill == "reading" || skill == "writing" || skill == "speaking" {
				section = skill
			}
			_, err := d.Exec(d.Q("INSERT INTO assessment_questions(assessment_id,question_id,ord,section) VALUES(?,?,?,?) ON CONFLICT(assessment_id,question_id) DO NOTHING"),
				aid, qid, i+1, section)
			if err != nil {
				return err
			}
		}
	}
	return nil
}

func links(d *db.DB, trackID, teacher, student int64) error {
	_, err := d.Exec(d.Q("INSERT INTO enrollments(user_id,track_id,target_band,target_cefr,is_primary) VALUES(?,?,?,?,?) ON CONFLICT(user_id,track_id) DO NOTHING"),
		student, trackID, 7.0, "B2", 1)
	if err != nil {
		return err
	}
	var gid int64
	if err := d.QueryRow(d.Q("SELECT id FROM groups WHERE name=?"), "IELTS-04").Scan(&gid); err != nil {
		res, err := d.Exec(d.Q("INSERT INTO groups(name,track_id,teacher_id) VALUES(?,?,?)"), "IELTS-04", trackID, teacher)
		if err != nil {
			return err
		}
		gid, _ = res.LastInsertId()
	}
	d.Exec(d.Q("INSERT INTO group_students(group_id,user_id) VALUES(?,?) ON CONFLICT DO NOTHING"), gid, student)
	for _, skill := range []string{"listening", "reading", "writing", "speaking"} {
		d.Exec(d.Q("INSERT INTO skill_profiles(user_id,skill) VALUES(?,?) ON CONFLICT(user_id,skill) DO NOTHING"), student, skill)
	}
	for _, w := range []string{"resilient", "achieve", "essential"} {
		d.Exec(d.Q("INSERT INTO vocabulary(user_id,word,meaning) VALUES(?,?,?) ON CONFLICT(user_id,word) DO NOTHING"),
			student, w, t(w, w, w))
	}
	return nil
}
