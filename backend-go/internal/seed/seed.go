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
	}
	if err := ieltsLessons(d, courses["ielts-academic-foundation"]); err != nil {
		return err
	}
	if err := cefrLessons(d, courses["cefr-b1-b2"]); err != nil {
		return err
	}
	if err := icaoLessons(d, courses["icao-aviation"]); err != nil {
		return err
	}
	qs, err := questions(d, admin)
	if err != nil {
		return err
	}
	if err := assessments(d, tracks["ielts_academic"], tracks["cefr"], tracks["icao"], courses, qs, admin); err != nil {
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

type lessonSpec struct {
	title string
	kind  string
	tags  string
}

func addModule(d *db.DB, courseID int64, ord int, skill string, lessons []lessonSpec) error {
	var mid int64
	err := d.QueryRow(d.Q("SELECT id FROM modules WHERE course_id=? AND ord=?"), courseID, ord).Scan(&mid)
	if err != nil {
		res, err := d.Exec(d.Q("INSERT INTO modules(course_id,title,skill,ord) VALUES(?,?,?,?)"),
			courseID, t(skill, skill, skill), skill, ord)
		if err != nil {
			return err
		}
		mid, _ = res.LastInsertId()
	}
	for i, l := range lessons {
		_, err := d.Exec(d.Q("INSERT INTO lessons(module_id,title,kind,skill,level,duration_minutes,ord,weakness_tags,is_published) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(module_id,ord) DO NOTHING"),
			mid, l.title, l.kind, skill, "B1", 20, i+1, l.tags, 1)
		if err != nil {
			return err
		}
	}
	return nil
}

// IELTS Academic — partlar bo'yicha (Listening 4 section, Reading, Writing Task 1/2, Speaking Part 1-3)
func ieltsLessons(d *db.DB, courseID int64) error {
	mods := []struct {
		ord   int
		skill string
		less  []lessonSpec
	}{
		{1, "listening", []lessonSpec{
			{t("Listening Section 1: forma to'ldirish", "Секция 1: заполнение формы", "Listening Section 1: form completion"), "text", `["gap"]`},
			{t("Listening Section 2: xarita belgilash", "Секция 2: карта", "Listening Section 2: map labelling"), "text", `["matching"]`},
			{t("Listening Section 3: ko'p tanlovli test", "Секция 3: множественный выбор", "Listening Section 3: multiple choice"), "exercise", `["single"]`},
			{t("Listening Section 4: eslatma to'ldirish", "Секция 4: заметки", "Listening Section 4: note completion"), "exercise", `["gap"]`},
		}},
		{2, "reading", []lessonSpec{
			{t("Reading: True/False/Not Given strategiyasi", "Стратегия True/False/Not Given", "Reading: True/False/Not Given strategy"), "text", `["true_false_ng"]`},
			{t("Reading: sarlavha moslash", "Сопоставление заголовков", "Reading: matching headings"), "exercise", `["matching"]`},
			{t("Reading: gap fill va qisqa javob", "Заполнение пропусков", "Reading: gap fill and short answer"), "exercise", `["gap","short"]`},
			{t("Reading: Yes/No/Not Given", "Yes/No/Not Given", "Reading: Yes/No/Not Given"), "text", `["yes_no_ng"]`},
		}},
		{3, "writing", []lessonSpec{
			{t("Writing Task 1: grafik tasvirlash", "Task 1: описание графика", "Writing Task 1: describing charts"), "text", `["essay"]`},
			{t("Writing Task 1: overview yozish", "Task 1: обзор", "Writing Task 1: writing an overview"), "exercise", `["essay"]`},
			{t("Writing Task 2: opinion essay", "Task 2: эссе-мнение", "Writing Task 2: opinion essay"), "exercise", `["essay"]`},
			{t("Writing Task 2: cohesion va bog'lovchilar", "Связность и связки", "Writing Task 2: cohesion and linking"), "text", `["essay"]`},
		}},
		{4, "speaking", []lessonSpec{
			{t("Speaking Part 1: tanishuv savollari", "Часть 1: знакомство", "Speaking Part 1: introduction questions"), "audio", `["speaking"]`},
			{t("Speaking Part 2: cue card (1 daqiqa tayyorgarlik)", "Часть 2: карточка (1 мин)", "Speaking Part 2: cue card (1 min prep)"), "audio", `["speaking"]`},
			{t("Speaking Part 3: muhokama", "Часть 3: обсуждение", "Speaking Part 3: discussion"), "audio", `["speaking"]`},
			{t("Speaking: ravonlik va talaffuz", "Беглость и произношение", "Speaking: fluency and pronunciation"), "exercise", `["speaking"]`},
		}},
	}
	for _, m := range mods {
		if err := addModule(d, courseID, m.ord, m.skill, m.less); err != nil {
			return err
		}
	}
	return nil
}

func cefrLessons(d *db.DB, courseID int64) error {
	mods := []struct {
		ord   int
		skill string
		less  []lessonSpec
	}{
		{1, "listening", []lessonSpec{
			{t("Audio matnni tushunish", "Понимание аудио", "Understanding audio texts"), "audio", `["single"]`},
			{t("Asosiy g'oyani topish", "Главная идея", "Finding the main idea"), "exercise", `["single"]`},
		}},
		{2, "reading", []lessonSpec{
			{t("Matn turlarini ajratish", "Типы текстов", "Identifying text types"), "text", `["matching"]`},
			{t("Xulosa chiqarish", "Выводы", "Drawing conclusions"), "exercise", `["short"]`},
		}},
		{3, "writing", []lessonSpec{
			{t("Rasmiy xat yozish", "Официальное письмо", "Writing formal letters"), "exercise", `["essay"]`},
			{t("Insho tuzilishi", "Структура эссе", "Essay structure"), "text", `["essay"]`},
		}},
		{4, "speaking", []lessonSpec{
			{t("Taqdimot qilish", "Презентация", "Giving presentations"), "audio", `["speaking"]`},
			{t("Munozara", "Дебаты", "Debating"), "exercise", `["speaking"]`},
		}},
	}
	for _, m := range mods {
		if err := addModule(d, courseID, m.ord, m.skill, m.less); err != nil {
			return err
		}
	}
	return nil
}

func icaoLessons(d *db.DB, courseID int64) error {
	return addModule(d, courseID, 1, "speaking", []lessonSpec{
		{t("ICAO phraseology: asosiy iboralar", "Фразеология ICAO", "ICAO phraseology: key phrases"), "text", `["speaking"]`},
		{t("Radiotelefoniya tartibi", "Радиотелефония", "Radiotelephony procedures"), "audio", `["speaking"]`},
		{t("Favqulodda holatlar lug'ati", "Аварийная лексика", "Emergency vocabulary"), "exercise", `["single"]`},
	})
}

type qSpec struct {
	skill, qtype, prompt, passage, options, answer, tags string
}

func questions(d *db.DB, admin int64) ([]int64, error) {
	specs := []qSpec{
		// Listening — 4 section
		{"listening", "single", t("Section 1: Universitet kutubxonasi qachon ochiladi?", "Секция 1: Когда открывается библиотека?", "Section 1: When does the university library open?"), "", `[{"id":"A","label":"08:00"},{"id":"B","label":"09:00"},{"id":"C","label":"10:00"}]`, `{"value":"08:00"}`, `["single"]`},
		{"listening", "gap", t("Section 1: Uchrashuv soat ___ da boshlanadi.", "Секция 1: Встреча начинается в ___.", "Section 1: The meeting starts at ___."), "", `[]`, `{"value":"nine"}`, `["gap"]`},
		{"listening", "matching", t("Section 2: Xaritada kutubxona qayerda? (A/B/C)", "Секция 2: Где библиотека на карте?", "Section 2: Where is the library on the map?"), "", `[{"id":"A","label":"A"},{"id":"B","label":"B"},{"id":"C","label":"C"}]`, `{"value":"B"}`, `["matching"]`},
		{"listening", "single", t("Section 3: Kurs narxi qancha?", "Секция 3: Сколько стоит курс?", "Section 3: How much is the course?"), "", `[{"id":"A","label":"$50"},{"id":"B","label":"$80"},{"id":"C","label":"$120"}]`, `{"value":"$80"}`, `["single"]`},
		{"listening", "gap", t("Section 4: Tadbir sanasi ___ may.", "Секция 4: Дата мероприятия — ___ мая.", "Section 4: The event is on ___ May."), "", `[]`, `{"value":"15"}`, `["gap"]`},
		{"listening", "single", t("Section 3: Ma'ruzachi kim?", "Секция 3: Кто лектор?", "Section 3: Who is the lecturer?"), "", `[{"id":"A","label":"Dr Smith"},{"id":"B","label":"Prof Lee"},{"id":"C","label":"Ms Brown"}]`, `{"value":"Prof Lee"}`, `["single"]`},
		// Reading — strategiyalar
		{"reading", "true_false_ng", t("Matn: Muzey dushanba bepul. True/False/Not Given", "Текст: Музей бесплатен в понедельник.", "Passage: The museum is free on Mondays."), t("The museum is free on Mondays.", "Музей бесплатен по понедельникам.", "The museum is free on Mondays."), `[]`, `{"value":"true"}`, `["true_false_ng"]`},
		{"reading", "yes_no_ng", t("Matn: Muallif yangi siyosatga qo'shiladi. Yes/No/Not Given", "Текст: Автор согласен с политикой.", "Passage: The author agrees with the new policy."), t("The author agrees with the new policy.", "Автор согласен с новой политикой.", "The author agrees with the new policy."), `[]`, `{"value":"yes"}`, `["yes_no_ng"]`},
		{"reading", "matching", t("Sarlavhalarni moslashtiring: 1-qism qaysi sarlavha?", "Сопоставьте заголовок для части 1.", "Match the heading for paragraph 1."), "", `[{"id":"A","label":"History"},{"id":"B","label":"Future"},{"id":"C","label":"Problems"}]`, `{"value":"History"}`, `["matching"]`},
		{"reading", "short", t("Qisqa javob: matndagi eng arzon narx?", "Краткий ответ: самая низкая цена?", "Short answer: the cheapest price in the passage?"), "", `[]`, `{"value":"50"}`, `["short"]`},
		{"reading", "true_false_ng", t("Matn: Universitet reytingda 10-o'rinda. True/False/Not Given", "Текст: Университет на 10-м месте.", "Passage: The university ranks 10th."), t("The university ranks 10th in the list.", "Университет занимает 10-е место.", "The university ranks 10th in the list."), `[]`, `{"value":"true"}`, `["true_false_ng"]`},
		{"reading", "gap", t("Gap fill: Matnda aytilishicha, talabalar ___ oladi.", "Заполните пропуск.", "Gap fill: Students receive ___."), t("Students receive a discount on books.", "Студенты получают скидку на книги.", "Students receive a discount on books."), `[]`, `{"value":"discount"}`, `["gap"]`},
		{"reading", "single", t("Matnning asosiy g'oyasi qaysi?", "Какова главная идея текста?", "What is the main idea of the passage?"), "", `[{"id":"A","label":"Technology helps learning"},{"id":"B","label":"Books are expensive"},{"id":"C","label":"Exams are hard"}]`, `{"value":"Technology helps learning"}`, `["single"]`},
		{"reading", "yes_no_ng", t("Matn: Hukumat xarajatlarni kamaytiradi. Yes/No/Not Given", "Текст: Правительство сократит расходы.", "Passage: The government will reduce spending."), t("The government will reduce spending next year.", "Правительство сократит расходы в следующем году.", "The government will reduce spending next year."), `[]`, `{"value":"yes"}`, `["yes_no_ng"]`},
		{"reading", "single", t("Grammar: She ___ to school every day.", "Грамматика: She ___ to school.", "Grammar: She ___ to school every day."), "", `[{"id":"A","label":"go"},{"id":"B","label":"goes"},{"id":"C","label":"going"}]`, `{"value":"goes"}`, `["single"]`},
		{"reading", "ordering", t("So'z tartibi: to / go / I / school", "Порядок слов.", "Word order: to / go / I / school"), "", `[]`, `{"value":"I go to school"}`, `["ordering"]`},
		// Writing — Task 1/2
		{"writing", "essay", t("Writing Task 1: Grafikni tasvirlang (kamida 150 so'z).", "Task 1: опишите график (минимум 150 слов).", "Writing Task 1: Describe the chart (at least 150 words)."), "", `[]`, `{}`, `["essay"]`},
		{"writing", "essay", t("Writing Task 2: Texnologiya hayotni osonlashtiradi. Muhokama qiling (kamida 250 so'z).", "Task 2: Технологии облегчают жизнь. Обсудите (минимум 250 слов).", "Writing Task 2: Technology makes life easier. Discuss (at least 250 words)."), "", `[]`, `{}`, `["essay"]`},
		{"writing", "essay", t("Writing Task 2: Onlayn ta'lim an'anaviy ta'limni almashtiradimi? Fikringiz (250+ so'z).", "Task 2: Заменит ли онлайн-образование традиционное?", "Writing Task 2: Will online education replace traditional education? (250+ words)."), "", `[]`, `{}`, `["essay"]`},
		// Speaking — Part 1/2/3
		{"speaking", "speaking", t("Speaking Part 1: Tug'ilgan shahringizni tasvirlang.", "Часть 1: опишите родной город.", "Speaking Part 1: Describe your hometown."), "", `[]`, `{}`, `["speaking"]`},
		{"speaking", "speaking", t("Speaking Part 2: Unutilmas sayohatingiz haqida 1-2 daqiqa gapiring.", "Часть 2: расскажите о незабываемом путешествии (1-2 мин).", "Speaking Part 2: Talk about a memorable journey (1-2 minutes)."), "", `[]`, `{}`, `["speaking"]`},
		{"speaking", "speaking", t("Speaking Part 3: Texnologiya kelajakda qanday o'zgaradi? Muhokama qiling.", "Часть 3: как технологии изменят будущее?", "Speaking Part 3: How will technology change the future? Discuss."), "", `[]`, `{}`, `["speaking"]`},
		// Grammar / vocab
		{"reading", "single", t("Vocabulary: 'essential' so'zining ma'nosi?", "Значение слова 'essential'?", "What does 'essential' mean?"), "", `[{"id":"A","label":"muhim"},{"id":"B","label":"yangi"},{"id":"C","label":"qiyin"}]`, `{"value":"muhim"}`, `["single"]`},
		{"reading", "gap", t("Gap fill: She is interested ___ music.", "Заполните пропуск: She is interested ___ music.", "Gap fill: She is interested ___ music."), "", `[]`, `{"value":"in"}`, `["gap"]`},
		{"listening", "short", t("Qisqa javob: telefon raqamining oxirgi 3 xonasi?", "Краткий ответ: последние 3 цифры телефона?", "Short answer: the last 3 digits of the phone number?"), "", `[]`, `{"value":"456"}`, `["short"]`},
		{"reading", "single", t("Article: I saw ___ elephant yesterday.", "Артикль: I saw ___ elephant.", "Article: I saw ___ elephant yesterday."), "", `[{"id":"A","label":"a"},{"id":"B","label":"an"},{"id":"C","label":"the"}]`, `{"value":"an"}`, `["single"]`},
	}
	var out []int64
	for _, q := range specs {
		var id int64
		err := d.QueryRow(d.Q("SELECT id FROM questions WHERE skill=? AND question_type=? AND prompt=?"), q.skill, q.qtype, q.prompt).Scan(&id)
		if err != nil {
			res, err := d.Exec(d.Q("INSERT INTO questions(skill,question_type,difficulty,prompt,passage,options,answer_key,weakness_tags,points,created_by,is_approved) VALUES(?,?,?,?,?,?,?,?,?,?,?)"),
				q.skill, q.qtype, "B1", q.prompt, q.passage, q.options, q.answer, q.tags, 1, admin, 1)
			if err != nil {
				return nil, err
			}
			id, _ = res.LastInsertId()
		}
		out = append(out, id)
	}
	return out, nil
}

func assessments(d *db.DB, ieltsTrack, cefrTrack, icaoTrack int64, courses map[string]int64, qs []int64, admin int64) error {
	band := `{"0":0,"30":4.0,"40":4.5,"50":5.0,"60":5.5,"70":6.0,"80":6.5,"90":7.0,"95":7.5}`
	cefr := `{"A1":0,"A2":40,"B1":55,"B2":70,"C1":85}`
	ieltsSections := `[{"key":"listening","name":"Listening","duration_minutes":30},{"key":"reading","name":"Reading","duration_minutes":60},{"key":"writing","name":"Writing","duration_minutes":60},{"key":"speaking","name":"Speaking","duration_minutes":15}]`
	diagSections := `[{"key":"listening","name":"Listening","duration_minutes":10},{"key":"reading","name":"Reading","duration_minutes":15},{"key":"writing","name":"Writing","duration_minutes":10},{"key":"speaking","name":"Speaking","duration_minutes":10}]`
	cefrSections := `[{"key":"listening","name":"Listening","duration_minutes":15},{"key":"reading","name":"Reading","duration_minutes":20},{"key":"writing","name":"Writing","duration_minutes":15},{"key":"speaking","name":"Speaking","duration_minutes":10}]`
	specs := []struct {
		title    string
		track    int64
		course   int64
		kind     string
		mins     int
		sections string
	}{
		{"diagnostika-ielts", ieltsTrack, courses["ielts-academic-foundation"], "diagnostic", 45, diagSections},
		{"mock-ielts-full", ieltsTrack, courses["ielts-academic-foundation"], "mock", 165, ieltsSections},
		{"mock-cefr", cefrTrack, courses["cefr-b1-b2"], "mock", 60, cefrSections},
		{"icao-amaliyot", icaoTrack, courses["icao-aviation"], "practice", 30, diagSections},
	}
	for _, a := range specs {
		var aid int64
		err := d.QueryRow(d.Q("SELECT id FROM assessments WHERE title=?"), t(a.title, a.title, a.title)).Scan(&aid)
		if err != nil {
			res, err := d.Exec(d.Q("INSERT INTO assessments(track_id,course_id,title,kind,duration_minutes,max_attempts,passing_score,sections,band_cut_scores,cefr_cut_scores,published,created_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)"),
				a.track, a.course, t(a.title, a.title, a.title), a.kind, a.mins, 5, 60, a.sections, band, cefr, 1, admin)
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
	words := map[string]string{
		"resilient": "qiyinchiliklardan tez tiklanadigan", "achieve": "erishmoq",
		"essential": "muhim", "significant": "ahamiyatli", "environment": "muhit",
		"develop": "rivojlantirmoq", "opportunity": "imkoniyat", "challenge": "qiyinchilik",
		"knowledge": "bilim", "experience": "tajriba", "improve": "yaxshilamoq",
		"consider": "ko'rib chiqmoq", "increase": "oshirmoq", "reduce": "kamaytirmoq",
		"require": "talab qilmoq",
	}
	for w, m := range words {
		d.Exec(d.Q("INSERT INTO vocabulary(user_id,word,meaning) VALUES(?,?,?) ON CONFLICT(user_id,word) DO NOTHING"),
			student, w, t(m, m, m))
	}
	return nil
}
