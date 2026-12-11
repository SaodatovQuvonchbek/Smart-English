(() => {
  const API_ROOT = '/api';
  const pageIsCurrent = page => document.querySelector('#contentWrap')?.dataset.page === page;
  const KEY_ACCESS = 'se-access-token';
  const KEY_REFRESH = 'se-refresh-token';
  let access = sessionStorage.getItem(KEY_ACCESS) || '';
  let refresh = sessionStorage.getItem(KEY_REFRESH) || '';
  let user = null;
  let refreshPromise = null;

  function storeTokens(payload) {
    access = payload.access || access;
    refresh = payload.refresh || refresh;
    if (access) sessionStorage.setItem(KEY_ACCESS, access);
    if (refresh) sessionStorage.setItem(KEY_REFRESH, refresh);
  }
  function clearSession() {
    access = ''; refresh = ''; user = null;
    sessionStorage.removeItem(KEY_ACCESS); sessionStorage.removeItem(KEY_REFRESH);
  }
  async function raw(path, options = {}, token = access) {
    const headers = new Headers(options.headers || {});
    if (token) headers.set('Authorization', `Bearer ${token}`);
    if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
    const response = await fetch(path.startsWith('http') ? path : `${API_ROOT}${path}`, {...options, headers});
    let body = null;
    const type = response.headers.get('content-type') || '';
    if (type.includes('application/json')) body = await response.json();
    else if (!response.ok) body = {detail: await response.text()};
    if (!response.ok) {
      const error = new Error(body?.detail || JSON.stringify(body) || `HTTP ${response.status}`);
      error.status = response.status; error.data = body; throw error;
    }
    return body;
  }
  async function refreshSession() {
    if (!refresh) throw new Error('Sessiya tugagan. Qayta kiring.');
    if (!refreshPromise) {
      refreshPromise = raw('/auth/refresh/', {method:'POST', body:JSON.stringify({refresh})}, '').then(payload => {
        storeTokens(payload); return payload;
      }).catch(error => { clearSession(); throw error; }).finally(() => { refreshPromise = null; });
    }
    return refreshPromise;
  }
  async function request(path, options = {}) {
    try { return await raw(path, options); }
    catch (error) {
      if (error.status !== 401 || !refresh || path.startsWith('/auth/')) throw error;
      await refreshSession();
      return raw(path, options);
    }
  }
  async function login(username, password) {
    const payload = await raw('/auth/token/', {method:'POST', body:JSON.stringify({username,password})}, '');
    storeTokens(payload); user = payload.user || null;
    return user;
  }
  async function logout() {
    try { if (access) await raw('/auth/logout/', {method:'POST', body:JSON.stringify({refresh})}); }
    finally { clearSession(); }
  }
  async function loadUser() {
    if (!access && !refresh) return null;
    try { user = await request('/me/'); return user; }
    catch (_) { clearSession(); return null; }
  }
  async function hydrate(page) {
    if (!user) return;
    try {
      if (page === 'dashboard' || page === 'admin') {
        const data = await request('/dashboard/');
        const adminCourses=page==='admin'?await request('/courses/'):null;
        const adminAssessments=page==='admin'?await request('/assessments/'):null;
        const adminCourseRows=adminCourses?(adminCourses.results||adminCourses):[];
        const adminAssessmentRows=adminAssessments?(adminAssessments.results||adminAssessments):[];
        const adminText={uz:{courseHeader:'Kurs kontenti',createCourse:'＋ Qoralama kurs yaratish',publishCourse:'Kursni nashr qilish',addAssessment:'＋ Kursga imtihon qo‘shish',assessmentHeader:'Imtihonlar va kurs reytinglari',addQuestion:'＋ Savol qo‘shish',publishAssessment:'Nashr qilish',emptyCourses:'Kurslar hali yaratilmagan.',emptyAssessments:'Imtihonlar hali yaratilmagan.',publishHint:'Tasdiqlangan savollar qo‘shib imtihonni nashr qiling. Natijalar o‘quvchi kabinetidagi kurs reytingida ko‘rinadi.'},ru:{courseHeader:'Содержание курсов',createCourse:'＋ Создать черновик курса',publishCourse:'Опубликовать курс',addAssessment:'＋ Добавить экзамен к курсу',assessmentHeader:'Экзамены и оценки по курсам',addQuestion:'＋ Добавить вопрос',publishAssessment:'Опубликовать',emptyCourses:'Курсы ещё не созданы.',emptyAssessments:'Экзамены ещё не созданы.',publishHint:'Добавьте утверждённые вопросы и опубликуйте экзамен. Результаты появятся в оценках курса у учащегося.'},en:{courseHeader:'Course content',createCourse:'＋ Create draft course',publishCourse:'Publish course',addAssessment:'＋ Add course assessment',assessmentHeader:'Assessments and course grades',addQuestion:'＋ Add question',publishAssessment:'Publish assessment',emptyCourses:'No courses have been created yet.',emptyAssessments:'No assessments have been created yet.',publishHint:'Add approved questions and publish the assessment. Results appear in the learner course gradebook.'}}[document.documentElement.lang]||{};
        const title = user.role === 'student' ? 'Shaxsiy o‘quv yo‘lingiz' : user.role === 'teacher' ? 'O‘qituvchi boshqaruvi' : 'Muassasa boshqaruvi';
        const names = {uz:'Ko‘nikmalar',ru:'Навыки',en:'Skills'};
        const skillRows = (data.skills || []).map(x => `<div class="api-data-row"><b>${safe(x.skill)}</b><span>${x.accuracy == null ? '—' : `${Math.round(Number(x.accuracy))}%`}</span><strong>${safe(x.band_score || x.cefr_level || '')}</strong></div>`).join('');
        const recommendations = (data.open_recommendations || []).map(x => `<div class="api-data-row"><b>${safe(x.lesson_title?.[document.documentElement.lang === 'ru' ? 'ru' : document.documentElement.lang === 'en' ? 'en' : 'uz'] || x.skill)}</b><span>${safe(x.reason)}</span></div>`).join('');
        const cards = user.role === 'student'
          ? `<section class="api-dashboard"><p class="api-live-label">AUTHENTICATED · SERVER DATA</p><h1>${safe(title)}, ${safe(user.first_name || user.username)}</h1><p>${(data.enrollments || []).map(x => safe(x.track_title?.[document.documentElement.lang === 'ru' ? 'ru' : document.documentElement.lang === 'en' ? 'en' : 'uz'] || x.track)).join(' · ') || 'Yo‘nalish hali biriktirilmagan'}</p><div class="api-cards"><article><small>TUGATILGAN DARSLAR</small><b>${data.completed_lessons || 0} / ${data.total_lessons || 0}</b></article><article><small>OCHIQ TAVSIYALAR</small><b>${(data.open_recommendations || []).length}</b></article><article><small>SO‘NGGI URINISHLAR</small><b>${(data.recent_attempts || []).length}</b></article></div><h2>${names[document.documentElement.lang] || names.uz}</h2>${skillRows || '<p>Hozircha ko‘nikma natijalari yo‘q.</p>'}<h2>Tavsiyalar</h2>${recommendations || '<p>Hozircha tavsiya yo‘q.</p>'}</section>`
          : `<section class="api-dashboard"><p class="api-live-label">AUTHENTICATED · SERVER DATA</p><h1>${safe(title)}, ${safe(user.first_name || user.username)}</h1><div class="api-cards">${Object.entries(data).filter(([,v]) => typeof v === 'number').map(([k,v]) => `<article><small>${safe(k.replaceAll('_',' ').toUpperCase())}</small><b>${v}</b></article>`).join('')}</div><p>Serverdan yuklangan ko‘rsatkichlar. Ko‘rinadigan amallar serverdagi ruxsatlar bilan tekshiriladi.</p>${page==='admin'?`<h2>${adminText.courseHeader}</h2><button class="primary-cta" data-api-create-course>${adminText.createCourse}</button><div class="api-list">${adminCourseRows.map(item=>`<article><b>${safe(item.title?.[document.documentElement.lang]||item.title?.uz||item.slug)}</b><p>${safe(item.status)} · ${safe(item.level||'')}</p>${item.status==='published'?'':`<button class="small-action" data-api-publish-course="${item.id}">${adminText.publishCourse}</button>`}<button class="small-action" data-api-create-assessment="${item.id}" data-course-track="${item.track}">${adminText.addAssessment}</button></article>`).join('')||`<p>${adminText.emptyCourses}</p>`}</div><h2>${adminText.assessmentHeader}</h2><div class="api-list">${adminAssessmentRows.map(item=>`<article><b>${safe(item.title?.[document.documentElement.lang]||item.title?.uz||'Untitled assessment')}</b><p>${safe(item.kind)} · ${item.duration_minutes} daqiqa · ${item.published?'Nashr qilingan':'Qoralama'}</p><button class="small-action" data-api-add-question="${item.id}">${adminText.addQuestion}</button>${item.published?'':`<button class="small-action" data-api-publish-assessment="${item.id}">${adminText.publishAssessment}</button>`}</article>`).join('')||`<p>${adminText.emptyAssessments}</p>`}</div><p>${adminText.publishHint}</p><p><a href="/admin/" target="_blank" rel="noopener">Kengaytirilgan boshqaruv paneli ↗</a></p>`:''}</section>`;
        const content = document.querySelector('#contentWrap');
        if (content && pageIsCurrent(page)) content.innerHTML = cards;
      } else if (page === 'analytics' || page === 'plan') {
        const data=await request('/dashboard/');
        let plannedLessons=[];
        if(page==='plan'){
          const [lessonData,moduleData,courseData]=await Promise.all([request('/lessons/'),request('/modules/'),request('/courses/')]);
          const lessons=lessonData.results||lessonData,modules=moduleData.results||moduleData,courses=courseData.results||courseData;
          const moduleById=new Map(modules.map(item=>[Number(item.id),item])),courseById=new Map(courses.map(item=>[Number(item.id),item]));
          plannedLessons=lessons.filter(item=>!item.progress?.completed).map(item=>{const module=moduleById.get(Number(item.module)),course=module?courseById.get(Number(module.course)):null;return {...item,course_title:course?.title||{}}});
        }
        const target=document.querySelector('#contentWrap');
        if(pageIsCurrent(page)&&target){
          const skills=(data.skills||[]).map(skill=>`<div class="api-data-row"><b>${safe(skill.skill)}</b><span>${skill.accuracy==null?'—':`${Math.round(Number(skill.accuracy))}%`}</span><strong>${safe(skill.band_score||skill.cefr_level||'')}</strong></div>`).join('');
          const attempts=(data.recent_attempts||[]).map(attempt=>`<article><b>${safe(attempt.assessment_title?.[document.documentElement.lang]||attempt.assessment_title?.uz||`Attempt #${attempt.id}`)}</b><p>${safe(attempt.status)} · ${new Date(attempt.started_at).toLocaleString()}</p><span>Ball: ${safe(attempt.score??'—')} · Band: ${safe(attempt.band_score??'—')} · CEFR: ${safe(attempt.cefr_level||'—')}</span></article>`).join('');
          const tasks=(data.open_recommendations||[]).map(item=>`<article><b>${safe(item.lesson_title?.[document.documentElement.lang]||item.lesson_title?.uz||item.skill)}</b><p>${safe(item.reason)}</p></article>`).join('');
          const analyticsLabels={uz:{title:'Natijalarim',skills:'Ko‘nikmalar',noSkills:'Hozircha ko‘nikma natijalari yo‘q.',attempts:'So‘nggi imtihon urinishlari',noAttempts:'Hali topshirilgan urinishlar yo‘q.'},ru:{title:'Мои результаты',skills:'Навыки',noSkills:'Результатов по навыкам пока нет.',attempts:'Последние попытки экзаменов',noAttempts:'Попыток пока нет.'},en:{title:'My results',skills:'Skills',noSkills:'No skill results yet.',attempts:'Recent exam attempts',noAttempts:'No submitted attempts yet.'}}[document.documentElement.lang]||{};
          const planLabels={uz:{title:'O‘quv rejam',lessons:'Tugallanmagan darslar',recommendations:'Shaxsiy tavsiyalar',open:'Kursga o‘tish',empty:'Hozircha tugallanmagan dars yo‘q.',submit:'Writing / Speaking ishini yuborish',note:'Reja sizga biriktirilgan kurs darslari va server tavsiyalaridan shakllanadi.'},ru:{title:'Мой учебный план',lessons:'Незавершённые уроки',recommendations:'Персональные рекомендации',open:'Перейти к курсу',empty:'Незавершённых уроков нет.',submit:'Отправить Writing / Speaking',note:'План формируется из назначенных курсов и рекомендаций сервера.'},en:{title:'My learning plan',lessons:'Lessons to complete',recommendations:'Personal recommendations',open:'Open courses',empty:'No unfinished lessons right now.',submit:'Submit Writing / Speaking',note:'Your plan is built from assigned course lessons and server recommendations.'}}[document.documentElement.lang]||{};
          const plannedRows=plannedLessons.map(lesson=>`<article><b>${safe(lesson.title?.[document.documentElement.lang]||lesson.title?.uz||'Lesson')}</b><p>${safe(lesson.course_title?.[document.documentElement.lang]||lesson.course_title?.uz||'')} · ${safe(lesson.skill||lesson.kind)} · ${lesson.duration_minutes} min</p><button class="small-action" data-page-link="courses">${planLabels.open} →</button></article>`).join('');
          target.innerHTML=page==='analytics'?`<section class="api-dashboard"><p class="api-live-label">SERVER ANALYTICS · REAL SCORES</p><h1>${analyticsLabels.title}</h1><h2>${analyticsLabels.skills}</h2>${skills||`<p>${analyticsLabels.noSkills}</p>`}<h2>${analyticsLabels.attempts}</h2><div class="api-list">${attempts||`<p>${analyticsLabels.noAttempts}</p>`}</div></section>`:`<section class="api-dashboard"><p class="api-live-label">SERVER LEARNING PLAN</p><h1>${planLabels.title}</h1><div class="api-cards"><article><small>${planLabels.lessons.toUpperCase()}</small><b>${data.completed_lessons||0} / ${data.total_lessons||0}</b></article><article><small>${planLabels.recommendations.toUpperCase()}</small><b>${(data.open_recommendations||[]).length}</b></article></div><h2>${planLabels.lessons}</h2><div class="api-list">${plannedRows||`<p class="grade-empty">${planLabels.empty}</p>`}</div><h2>${planLabels.recommendations}</h2><div class="api-list">${tasks||'<p>—</p>'}</div><button class="primary-cta" data-api-new-submission>${planLabels.submit}</button><p>${planLabels.note}</p></section>`;
        }
      } else if (page === 'vocabulary') {
        const data=await request('/vocabulary/');const rows=data.results||data;const lang=document.documentElement.lang;
        const labels={uz:{title:'Lug‘at daftari',add:'＋ So‘z qo‘shish',meaning:'Ma’nosi',example:'Misol',due:'Takrorlash vaqti keldi',later:'Keyingi takrorlash',again:'Unutdim',hard:'Qiyin',easy:'Oson',empty:'Lug‘atingiz hozircha bo‘sh. Birinchi so‘zingizni qo‘shing.',source:'Manba',pos:'So‘z turkumi'},ru:{title:'Словарь',add:'＋ Добавить слово',meaning:'Значение',example:'Пример',due:'Пора повторить',later:'Следующее повторение',again:'Забыл(а)',hard:'Трудно',easy:'Легко',empty:'Словарь пока пуст. Добавьте первое слово.',source:'Источник',pos:'Часть речи'},en:{title:'Vocabulary',add:'＋ Add a word',meaning:'Meaning',example:'Example',due:'Ready to review',later:'Next review',again:'Forgot',hard:'Hard',easy:'Easy',empty:'Your vocabulary is empty. Add your first word.',source:'Source',pos:'Part of speech'}}[lang]||{};
        if(pageIsCurrent(page))document.querySelector('#contentWrap').innerHTML=`<section class="api-dashboard"><p class="api-live-label">PERSONAL VOCABULARY · SPACED REVIEW</p><h1>${labels.title}</h1><button class="primary-cta" data-vocab-add>${labels.add}</button><div class="api-list">${rows.map(item=>{const meaning=item.meaning?.[lang]||item.meaning?.uz||item.meaning||'',example=item.example?.[lang]||item.example?.uz||item.example||'',isDue=new Date(item.due_at)<=new Date();return `<article class="vocabulary-card"><div class="vocabulary-heading"><h2>${safe(item.word)}</h2><span class="${isDue?'vocabulary-due':'vocabulary-next'}">${isDue?labels.due:labels.later}: ${new Date(item.due_at).toLocaleDateString(lang)}</span></div>${item.part_of_speech?`<small>${labels.pos}: ${safe(item.part_of_speech)}</small>`:''}<p><b>${labels.meaning}:</b> ${safe(meaning)}</p>${example?`<p><b>${labels.example}:</b> ${safe(example)}</p>`:''}${item.source?`<small>${labels.source}: ${safe(item.source)}</small>`:''}<div class="vocabulary-actions"><button class="small-action" data-vocab-review="${item.id}" data-quality="0">${labels.again}</button><button class="small-action" data-vocab-review="${item.id}" data-quality="3">${labels.hard}</button><button class="small-action" data-vocab-review="${item.id}" data-quality="5">${labels.easy}</button><button class="small-action danger-action" data-vocab-delete="${item.id}" aria-label="${lang==='ru'?'Удалить слово':lang==='en'?'Delete word':'So‘zni o‘chirish'}">×</button></div><small>${item.repetitions} ${lang==='ru'?'повторений':lang==='en'?'reviews':'marta takrorlangan'} · ${lang==='ru'?'интервал':lang==='en'?'interval':'oraliq'} ${item.interval_days} ${lang==='ru'?'дн.':lang==='en'?'days':'kun'}</small></article>`}).join('')||`<p class="grade-empty">${labels.empty}</p>`}</div></section>`;
      } else if (page === 'courses') {
        const data = await request('/courses/'); const rows = data.results || data; const lang=document.documentElement.lang;
        const labels={uz:{title:'Kurslarim',grades:'Reytinglarni ko‘rish',outline:'Darslarni ko‘rish',empty:'Hozircha sizga ochiq kurslar yo‘q.',report:'Kurs reytinglari'},ru:{title:'Мои курсы',grades:'Посмотреть оценки',outline:'Открыть уроки',empty:'Доступных курсов пока нет.',report:'Оценки по курсу'},en:{title:'My courses',grades:'View grades',outline:'View lessons',empty:'No courses are available yet.',report:'Course gradebook'}}[lang]||{title:'Kurslarim',grades:'Reytinglarni ko‘rish',outline:'Darslarni ko‘rish',empty:'Hozircha sizga ochiq kurslar yo‘q.',report:'Kurs reytinglari'};
        if(pageIsCurrent(page))document.querySelector('#contentWrap').innerHTML = `<section class="api-dashboard"><p class="api-live-label">SERVER COURSE CATALOG · COURSE GRADES</p><h1>${labels.title}</h1><p>${lang==='ru'?'Выберите курс, чтобы посмотреть экзамены и результаты.':lang==='en'?'Choose a course to view assessment results and progress.':'Kursni tanlab, imtihon va natijalarni alohida ko‘ring.'}</p><div class="api-list">${rows.map(item => `<article class="course-grade-card"><h2>${safe(item.title?.[lang] || item.title?.uz || item.slug)}</h2><p>${safe(item.description?.[lang] || item.description?.uz || '')}</p><span>${safe(item.level || '')} · ${safe(item.status)}</span><div class="course-actions"><button class="small-action" data-course-lessons="${item.id}">${labels.outline} →</button><button class="small-action" data-course-grades="${item.id}">${labels.grades} →</button></div><div class="course-outline" id="course-outline-${item.id}" aria-live="polite" hidden></div><div class="course-grade-report" id="course-grade-report-${item.id}" aria-live="polite" hidden></div></article>`).join('') || `<p>${labels.empty}</p>`}</div></section>`;
      } else if (page === 'mock') {
        const [data,attemptData] = await Promise.all([request('/assessments/'),request('/attempts/?status=in_progress')]); const rows = data.results || data, attempts=attemptData.results||attemptData;
        if(pageIsCurrent(page))document.querySelector('#contentWrap').innerHTML = `<section class="api-dashboard"><p class="api-live-label">SERVER ASSESSMENTS</p><h1>Mock imtihonlar</h1>${attempts.filter(x=>x.status==='in_progress').length?`<h2>Davom etayotgan urinishlar</h2><div class="api-list">${attempts.filter(x=>x.status==='in_progress').map(item=>`<article><b>${safe(item.assessment_title?.[document.documentElement.lang]||item.assessment_title?.uz||`Attempt #${item.id}`)}</b><p>Boshlangan: ${new Date(item.started_at).toLocaleString()}</p><button class="small-action" data-api-resume="${item.id}">Davom ettirish →</button></article>`).join('')}</div>`:''}<div class="api-list">${rows.map(item => `<article><h2>${safe(item.title?.[document.documentElement.lang] || item.title?.uz || 'Assessment')}</h2><p>${safe(item.kind)} · ${item.duration_minutes} daqiqa · ${item.max_attempts} urinish</p><button class="primary-cta" data-api-start="${item.id}">Boshlash →</button></article>`).join('') || '<p>Nashr qilingan imtihonlar yo‘q.</p>'}</div></section>`;
      } else if (page === 'users' && ['admin','super_admin'].includes(user.role)) {
        const data = await request('/users/'); const rows = data.results || data;
        if(pageIsCurrent(page))document.querySelector('#contentWrap').innerHTML = `<section class="api-dashboard"><p class="api-live-label">ADMIN · SERVER USER DIRECTORY</p><h1>Foydalanuvchilar</h1><button class="primary-cta" data-api-create-user>＋ Akkaunt yaratish</button><div class="api-list">${rows.map(item => `<article><b>${safe(`${item.first_name || ''} ${item.last_name || ''}`.trim() || item.username)}</b><p>${safe(item.username)} · ${safe(item.role)} · ${item.is_active ? 'Faol' : 'Bloklangan'}</p>${item.role==='student'?`<button class="small-action" data-api-enroll-user="${item.id}">Yo‘nalish biriktirish</button>`:''}<button class="small-action" data-api-deactivate="${item.id}" ${!item.is_active ? 'disabled' : ''}>Bloklash</button></article>`).join('')}</div></section>`;
      } else if (page === 'teacher' && user.role === 'teacher') {
        const [data,groupData] = await Promise.all([request('/submissions/'),request('/groups/')]);
        const rows = data.results || data,groups=groupData.results||groupData;
        const rosters=await Promise.all(groups.map(async group=>{try{const roster=await request(`/groups/${group.id}/roster/`);return [group.id,roster.students||[]]}catch(error){console.error('Could not load teacher group roster:',error);return [group.id,[]]}}));
        const rosterByGroup=new Map(rosters);
        const teacherLabels={uz:{queue:'Baholash navbati',groups:'Mening guruhlarim',learners:'o‘quvchi',noGroups:'Sizga guruh biriktirilmagan.',noSubmissions:'Baholanishi kutilayotgan ishlar yo‘q.',grade:'Baholash'},ru:{queue:'Очередь оценивания',groups:'Мои группы',learners:'учащихся',noGroups:'Группы не назначены.',noSubmissions:'Нет работ, ожидающих проверки.',grade:'Оценить'},en:{queue:'Grading queue',groups:'My groups',learners:'learners',noGroups:'No groups are assigned to you.',noSubmissions:'No submissions are waiting for review.',grade:'Grade'}}[document.documentElement.lang]||{};
        if(pageIsCurrent(page))document.querySelector('#contentWrap').innerHTML = `<section class="api-dashboard"><p class="api-live-label">TEACHER · SERVER DATA</p><h1>${teacherLabels.queue}</h1><div class="api-list">${rows.map(item => `<article><h2>${safe(item.user_name)} · ${safe(item.kind)}</h2><p>${safe(item.status)} · ${new Date(item.submitted_at).toLocaleString()}</p><p>${safe((item.text_response || '').slice(0,600))}</p>${item.status !== 'graded' ? `<button class="small-action" data-api-grade="${item.id}">${teacherLabels.grade}</button>` : ''}</article>`).join('') || `<p>${teacherLabels.noSubmissions}</p>`}</div><h2>${teacherLabels.groups}</h2><div class="api-list">${groups.map(group=>{const learners=rosterByGroup.get(group.id)||[];return `<article><h3>${safe(group.name)}</h3><p>${learners.length} ${teacherLabels.learners} · ${safe(group.track_title?.[document.documentElement.lang]||group.track_name||`#${group.track}`)}</p><ul>${learners.map(student=>`<li>${safe(student.full_name)} · ${safe(student.username)}</li>`).join('')||'<li>—</li>'}</ul></article>`}).join('')||`<p>${teacherLabels.noGroups}</p>`}</div></section>`;
      } else if (page === 'live') {
        const [data,attendanceData] = await Promise.all([request('/live-sessions/'),request('/attendance/')]); const rows = data.results || data,attendance=attendanceData.results||attendanceData,lang=document.documentElement.lang,liveLabels={uz:{title:'Jonli darslar',checkin:'Davomatni belgilash',marked:'Davomat belgilandi',roster:'Davomat',empty:'Hali davomat yo‘q',none:'Rejalashtirilgan darslar yo‘q.'},ru:{title:'Онлайн-уроки',checkin:'Отметить посещение',marked:'Посещение отмечено',roster:'Посещаемость',empty:'Отметок пока нет',none:'Запланированных занятий нет.'},en:{title:'Live classes',checkin:'Check in',marked:'Attendance recorded',roster:'Attendance',empty:'No attendance records yet',none:'No upcoming sessions.'}}[lang]||{};
        if(pageIsCurrent(page))document.querySelector('#contentWrap').innerHTML = `<section class="api-dashboard"><p class="api-live-label">SERVER LIVE SESSIONS · ATTENDANCE</p><h1>${liveLabels.title}</h1><div class="api-list">${rows.map(item => {const entries=attendance.filter(record=>Number(record.session)===Number(item.id)),checked=entries.find(record=>Number(record.user)===Number(user.id));return `<article><h2>${safe(item.title)}</h2><p>${new Date(item.starts_at).toLocaleString()} · ${safe(item.state)}</p>${item.meeting_url ? `<a href="${safe(item.meeting_url)}" rel="noopener">Dars havolasi</a>` : ''}${user.role==='student'?checked?`<p class="lesson-complete">${liveLabels.marked} · ${new Date(checked.joined_at).toLocaleTimeString(lang)}</p>`:`<button class="small-action" data-api-checkin="${item.id}">${liveLabels.checkin}</button>`:`<details class="attendance-roster"><summary>${liveLabels.roster} (${entries.length})</summary><ul>${entries.map(row=>`<li>${safe(row.student_name||'O‘quvchi')} · ${safe(row.status)}</li>`).join('')||'<li>${liveLabels.empty}</li>'}</ul></details>`}</article>`}).join('') || `<p>${liveLabels.none}</p>`}</div></section>`;
      }
    } catch (error) {
      if (error.status === 401) { clearSession(); user = null; window.dispatchEvent(new CustomEvent('se-auth-expired')); }
      else console.error('Smart English API:', error);
      const target = document.querySelector('#contentWrap');
      if (target && pageIsCurrent(page)) target.innerHTML = `<section class="api-dashboard"><p class="api-live-label">SERVER CONNECTION</p><h1>Serverdan ma’lumot olinmadi</h1><p class="api-error" role="alert">${safe(error.message)}. Tarmoqni tekshiring va qayta urinib ko‘ring.</p></section>`;
    }
  }
  function safe(value = '') {
    return String(value).replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  }
  const ready = loadUser();
  window.smartEnglishAuth = {
    API_ROOT, request, login, logout, refreshSession, ready,
    get user() { return user; },
    setUser(value) { user = value; },
    clearSession,
    hydrate,
  };
})();
