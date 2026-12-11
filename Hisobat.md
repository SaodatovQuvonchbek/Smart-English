# Smart English — joriy muhandislik auditi

**Sana:** 2026-12-10 (UTC)  
**Audit turi:** kod va mavjud konfiguratsiyani ko‘rib chiqish + mahalliy avtomatik tekshiruvlar  
**Qamrov:** ushbu repozitoriydagi joriy holat; ishlab turgan real muassasa muhiti emas.

## Qisqa xulosa

Smart English’da server tomondagi autentifikatsiya va rollar, kurs/imtihon oqimlari, PostgreSQL uchun deployment konfiguratsiyasi hamda bir qator muhim avtomatlashtirilgan testlar mavjud. Bu oddiy statik maketdan ancha oldinga o‘tgan. Biroq hozircha uni ishlab chiqarish muhiti uchun tayyor, to‘liq yoki rasmiy imtihon mezonlariga mos platforma deb baholashga dalil yetarli emas. AI baholash integratsiyasi tashqi, muassasa boshqaradigan endpoint’ga mo‘ljallangan va sukut bo‘yicha o‘chiq; Multilevel rasmiy blueprint/cut score tasdiqlanmagan; ishlash yuklamasi, penetratsion xavfsizlik va zaxiradan tiklash sinovlari bajarilmagan.

| Yo‘nalish | Baho / 10 | Og‘irlik | Asosiy sabab |
|---|---:|---:|---|
| Barqarorlik | 6.5 | 15% | 18 backend testi va tekshiruvlar o‘tdi; real uzilish, tiklash va yuklama sinovlari yo‘q. |
| Ma’lumotlar bazasi | 7.0 | 15% | Relatsion model, cheklovlar va PostgreSQL konfiguratsiyasi bor; PostgreSQL’da integratsion/operatsion tekshiruv yo‘q. |
| Tezlik va masshtablash | 5.5 | 10% | Sahifa/API tezligi yoki throughput o‘lchanmagan; so‘rovlar va parallel yuk bo‘yicha profil yo‘q. |
| SOLID va kod tuzilmasi | 5.5 | 10% | Vazifalar ishlaydi, ammo yirik monolit view/frontend fayllari va zich yozilgan kod ajratishni qiyinlashtiradi. |
| Backend | 7.0 | 20% | DRF API, autentifikatsiya, rollar, validatsiya va testlar mavjud; katta funksional bo‘shliqlar qolgan. |
| Frontend | 6.0 | 15% | Uch til, PWA va API bilan bog‘langan sahifalar bor; ayrim ko‘rinishlar/oqimlar demo yoki to‘liq yakunlanmagan. |
| Xavfsizlik | 6.5 | 15% | Muhim himoya sozlamalari va serverdagi ruxsatlar bor; mustaqil audit/pen-test, CSP va real prod verifikatsiyasi yo‘q. |

**Og‘irliklangan umumiy baho: 6.4 / 10**  
Hisob: `6.5×0.15 + 7.0×0.15 + 5.5×0.10 + 5.5×0.10 + 7.0×0.20 + 6.0×0.15 + 6.5×0.15 = 6.4`.

Bu baho — muhandislik holati bo‘yicha ehtiyotkor ekspert xulosasi; xizmat darajasi (SLA), ishlab chiqarishdagi foydalanuvchi tajribasi yoki xavfsizlik sertifikati emas. 7/10 dan past ballar yo‘nalish mavjud emas degani emas: ular real muhitda tekshirilmaganligi va/yoki qamrov tugallanmaganligini ham aks ettiradi.

## 1. Barqarorlik — 6.5/10

### Ijobiy dalillar
- Joriy tekshiruvda Django `check`, `makemigrations --check --dry-run`, OpenAPI `spectacular --validate`, backend `core` testlari va production deploy tekshiruvi muvaffaqiyatli yakunlandi.
- **18/18** backend testi o‘tdi. Testlarda qurilma sessiyasi/JWT yangilanishi, rol bilan cheklangan akkaunt yaratish, enrollment, savol javobini yashirish, kurs baholari, davomat, dars progressi, bo‘limli imtihon va vocabulary oqimlari qamrab olingan.
- JS sintaksisi, Python kompilyatsiyasi, Compose YAML parse va backup/MinIO shell skriptlarining sintaksisi tekshirildi. Joriy ishchi daraxtda oldindan mavjud o‘zgarish yo‘q edi.
- Mahalliy preview smoke-testida bosh sahifa, frontend JS va `/health/` 200 qaytardi; autentifikatsiyasiz `/api/vocabulary/` 401 qaytardi — bu endpoint uchun kutilgan xulq.

### Xatar va chegara
- Testlar funksional unit/API qamrovi; **yuklama, uzluksiz ishlash, parallel foydalanuvchi, failover yoki tarmoq uzilishi** sinovi emas. 18 test katta mahsulot uchun cheklangan qamrov.
- Docker CLI mavjud emasligi sabab Compose servislarini real ishga tushirish, image build, Caddy/TLS, Celery/Redis va backup servisining integratsiyasi tekshirilmagan.
- Zaxira nusxasi yaratish/tiklash bo‘yicha amaliy mashq, RPO/RTO o‘lchovi va favqulodda tiklash dalili yo‘q.

## 2. Ma’lumotlar bazasi — 7.0/10

### Ijobiy dalillar
- Model qatlamida foydalanuvchi va qurilma sessiyalari, yo‘nalish/enrollment, guruhlar, kurs/darslar, savol banki, imtihon urinishlari/javoblari, topshiriqlar, davomat, bildirishnoma, audit va kontent versiyalari ifodalangan.
- Ayrim muhim yaxlitlik qoidalari bazada qo‘yilgan: masalan, bir imtihon urinishida savolga takroriy javob bo‘lmasligi, foydalanuvchi-skill profili va foydalanuvchi-so‘z juftligining noyobligi. Chet kalitlar va indekslar ham ishlatilgan.
- Konfiguratsiya `DB_HOST` berilganda PostgreSQL’ga (Compose’da PostgreSQL 16), berilmaganda SQLite’ga ulanadi. SQLite qulay lokal/dev yo‘li; ishlab chiqarish uchun mo‘ljallangan target PostgreSQL.
- Migratsiya holati toza: tekshiruvda yangi migratsiya talab qilinmadi.

### Xatar va chegara
- Joriy testlar PostgreSQL’da bajarilgani tasdiqlanmagan; mahalliy muhitda `DB_HOST` yo‘qligi sabab SQLite yo‘li qo‘llanadi. PostgreSQL’ga xos locking, JSON, indeks va migratsiya xatti-harakatlari uchun alohida CI/integratsion test kerak.
- Ko‘p tilli qiymatlar va ayrim imtihon holatlari JSON maydonlarda saqlanadi. Bu moslashuvchan, ammo maydonlar sxemasini, indekslashni, versiyalashni va analitik so‘rovlarni tartib bilan boshqarish zarur.
- Jadval hajmi o‘sganda query plan, N+1, indeks samaradorligi, retention/arxivlash va migratsiya davomiyligi o‘lchanmagan.
- Compose’da PostgreSQL ma’lumotlari volume’da saqlanadi va backup loop sozlangan, lekin konteynerlar ishlamagan; shifrlangan zaxira hamda tiklash muvaffaqiyati isbotlanmagan.

## 3. Tezlik va masshtablash — 5.5/10

Bu yo‘nalishda ball pastroq, chunki **o‘lchov yo‘q**. Javob vaqti, p95/p99, bir vaqtdagi foydalanuvchilar, throughput yoki bazaning yuk ostidagi ko‘rsatkichi haqida raqamli da’vo qilib bo‘lmaydi.

- API’da 30 ta natijali sahifalash va throttling sozlamalari bor; PostgreSQL persistent connection va Redis cache konfiguratsiyasi mavjud. Compose API’ni Gunicorn bilan, ishchi vazifalarni esa Celery bilan ishga tushirishni ko‘zlaydi.
- Bular masshtablashga tayyorlanish belgilari, lekin faol load-test, kesh siyosati, query profiling yoki autoscaling dalili emas. `views.py` ichidagi murakkab endpoint’lar uchun `select_related`/`prefetch_related` va query sonini o‘lchash alohida ko‘rib chiqilishi kerak.
- Fayl yuklash uchun xotirada saqlash chegarasi 10 MiB, umumiy request hajmi sozlamasi esa taxminan 2.2 GB. Katta yuklama bo‘yicha reverse-proxy, worker va xotira chegaralari bilan muvofiqlashtirilishi hamda abuse/DoS xavfiga qarshi limitlanishi kerak.
- Frontend API chaqiriqlari va dars modullarini ketma-ket olish ayrim sahifalarda seziladigan kechikish berishi mumkin; brauzerda yoki tarmoq sharoitlarida o‘lchanmagan.

## 4. SOLID va kod tuzilmasi — 5.5/10

- Backend’da `backend/core/views.py` taxminan **719 qator**, `models.py` 329 qator, `serializers.py` 307 qator; frontend’da `app.js` 157 va `api-client.js` 144 qator bo‘lsa-da, har birida ko‘p mantiq bitta-biriga zich, ayrim joylarda bir qatorga siqilgan. Qator soni o‘zi muammo emas, lekin bunday zichlik ko‘rib chiqish, test va xatoni topishni qiyinlashtiradi.
- Endpoint, biznes qoidasi va ruxsat tekshiruvlarining bir qismi viewset’larda to‘plangan. Frontend render, tarjima, event handling va API oqimlari yirik umumiy skriptlarga jamlangan. Single Responsibility va mustaqil testlanadigan komponentlar yaxshiroq ajratilishi mumkin.
- Ijobiy tomoni: autentifikatsiya, permission, serializer, task va model qatlamlari alohida modullarda; mavjud testlar muhim biznes qoidalarining bir qismini tekshiradi.
- Tavsiya: domenlar bo‘yicha Django app/service/query qatlamlariga ajratish; frontend’da sahifa/modul, API va tarjimalarni bo‘lish; umumiy validatsiya va ruxsat siyosatini aniq policy/service’larda jamlash. Refaktorni test qamrovi va API kontrakti bilan bosqichma-bosqich qilish.

## 5. Backend — 7.0/10

### Ijobiy dalillar
- Django REST Framework API, OpenAPI sxemasi, sahifalash, filtrlash, autentifikatsiya va rolga asoslangan ruxsatlar bor. Default API permission — autentifikatsiya talab qiluvchi siyosat.
- Foydalanuvchilarni muassasa administratori yaratadigan oqim bor; o‘quvchi o‘zi ro‘yxatdan o‘tish/enrollment yaratishi backend’da ochiq emas. Ayrim ro‘yxatlar foydalanuvchi/kursga ko‘ra scope qilinadi.
- Access JWT 10 daqiqalik, refresh 2 kunlik va rotatsiyali; qurilma sessiyasi bilan bog‘lash va logout’da bekor qilish mexanizmi mavjud.
- Writing/Speaking uchun AI dastlabki baholash hook’i bor: Celery vazifasi, muassasa endpoint’i, timeout/retry va natijani advisory-only sifatida saqlash ko‘zda tutilgan. AI sukut bo‘yicha o‘chiq va lokal/muassasa tasdiqlagan endpoint talab qiladi.

### Xatar va qamrov
- AI xizmatining o‘zi, model, transkripsiya sifati, maxfiylik, o‘zbek Multilevel mezonlariga validatsiya va adolatli baholash tasdiqlanmagan. Bu to‘liq AI baholash mahsuloti emas, integratsiya nuqtasi.
- Rasmiy Multilevel blueprint/cut score, ICAO vakolatli baholash va imtihon natijalarining kalibrlanishi tekshirilmagan. IELTS band hisoblash uchun ham rasmiy kalibrlash dalili yo‘q.
- Syllabus/import va media savollarni to‘liq boshqarish, video/live examiner integratsiyasi, offline imtihon sinxronlash, SMS/email/Telegram va to‘lov integratsiyalari tugallanmagan yoki mavjudligi tasdiqlanmagan.
- View/service qatlamlarini ajratish, monitoring, structured logging, alerting va production operatsion runbook kuchaytirilishi lozim.

## 6. Frontend — 6.0/10

- Vanilla JS PWA va Uzbek Latin, rus, ingliz tillari uchun UI mavjud. Login qilingan foydalanuvchi oqimlarining ayrimlari API’dan ma’lumot oladi: kurslar/dars progressi, baholar, imtihon urinishlari, vocabulary review, davomat va ayrim admin/o‘qituvchi ishlari.
- Service worker xususiy API/admin/health/media/static yo‘llarini cache’dan chiqaradi — foydalanuvchiga tegishli javoblarni keshga tushirish xavfini kamaytiruvchi qaror.
- Shunga qaramay, ilova bir nechta yirik JS fayliga tayanadi; to‘liq accessibility/klaviatura, turli ekran o‘lchamlari, brauzerlar va uch til bo‘yicha avtomatlashtirilgan UI test dalili yo‘q.
- Demo/signed-out ko‘rinishdagi banner va namuna ma’lumotlarini real server ma’lumoti deb qabul qilmaslik kerak. Ayrim interfeys harakatlari (masalan, eksport/hisobot yoki demo lug‘at qo‘shish) to‘liq server funksiyasi emas.
- To‘liq lesson/video player, offline imtihonlarni ishonchli tiklash/sinxronlash, kalendar asosidagi haftalik reja, eksport va tarjima qamrovi yakunlanmagan. Frontend’da `innerHTML` orqali DOM qurilishi bor; dinamik qiymatlarning HTML/atribut kontekstida to‘g‘ri escape qilinishini muntazam test qilish muhim.

## 7. Xavfsizlik — 6.5/10

### Mavjud himoya qatlamlari
- Argon2 password hasher birinchi o‘rinda; parol validatsiyasida kamida 12 belgi va umumiy parol tekshiruvi bor.
- API default holatda autentifikatsiya talab qiladi; role/object permission’lar, token rotatsiyasi, qurilma sessiyasini bekor qilish, login/user throttling va savol javob kalitini yashirish uchun testlar mavjud.
- Production’da kuchli `DJANGO_SECRET_KEY` talab qilinadi. HTTPS proxy terminatsiyasi sozlanganda Secure cookie/HSTS parametrlari yoqiladi; nosniff, frame-deny va referrer policy mavjud. Caddy konfiguratsiyasi ichki TLS/HTTPS reverse proxy’ni nazarda tutadi.
- Frontend tokenlari `sessionStorage`-da, service worker esa API yo‘llarini cache qilmaydi. Bu xususiy ma’lumotni doimiy brauzer storage’da qoldirmaslikka yordam beradi, ammo XSS bo‘lsa tokenni JavaScript o‘qishi mumkin.

### Ochiq xavflar va audit chegarasi
- **Penetratsion test yoki mustaqil security review bajarilmadi.** Kod ko‘rigi zaiflik yo‘qligini isbotlamaydi; privilege escalation, IDOR, XSS/CSRF, upload, brute-force va dependency risklarini alohida sinash kerak.
- Content Security Policy (CSP) sozlamasi ko‘rinmadi. Caddy’da ayrim xavfsizlik header’lari bor, lekin CSP va upload xavfsizligi, virus skaneri, media fayllar uchun qat’iy allowlist/size/rate policy masalalari tekshirilishi kerak.
- `ALLOWED_HOSTS`, CSRF trusted origins, TLS redirect va proxy qiymatlari `.env`/deploy muhitiga bog‘liq. Joriy deploy check muvaffaqiyatli bo‘ldi, ammo Docker/Caddy production muhitida bu qiymatlarning amalda to‘g‘ri berilgani sinovdan o‘tmadi.
- DB backup shifrlash konfiguratsiyasi bor, lekin kalit boshqaruvi, saqlash siyosati, offsite nusxa va amaliy restore sinovi isbotlanmagan. Audit log’ning to‘liqligi va o‘zgartirishdan himoyasi ham operational review talab qiladi.
- Katta upload request limitlari va AI endpoint’ga yuboriladigan matn/audio uchun muassasa roziligi, ma’lumotlar rezidentligi va retention siyosati aniq belgilanmagan. AI endpoint’ga shaxsiy ma’lumot yuborilishi ehtimoli uchun privacy review shart.

## Tekshiruvlar va ularning chegarasi

Ushbu hisobot tayyorlanayotganda mahalliy muhitda quyidagilar bajarildi:

- `manage.py check` — muvaffaqiyatli.
- `makemigrations --check --dry-run` — o‘zgarish yo‘q.
- `spectacular --validate` — sxema validatsiyasi muvaffaqiyatli.
- `manage.py test core -v 1` — **18 test, barchasi o‘tdi**.
- Production `check --deploy` — sozlangan audit parametrlari bilan muammosiz.
- `node --check` (ikkala JS fayli), Python `compileall`, Compose YAML parse va backup/MinIO shell syntax — muvaffaqiyatli.
- Port-4173 mahalliy smoke-test: `/`, `/api-client.js`, `/health/` — 200; autentifikatsiyasiz `/api/vocabulary/` — 401.

**Bajarilmagan:** Docker image/Compose ishga tushirish, PostgreSQL bilan test suite, benchmark/load/stress test, penetratsion test, accessibility audit, real AI provider baholash va zaxira nusxasidan restore mashqi. Docker CLI ushbu audit muhitida o‘rnatilmagan. Testlarda `staticfiles` katalogi yo‘qligi haqidagi ogohlantirish chiqdi; bu lokal test ogohlantirishi, deploy’da `collectstatic` nazarda tutilgan, ammo real konteynerda tekshirilmagan.

## Ustuvor tavsiyalar

### P0 — real o‘quvchi ma’lumotidan oldin
1. Muassasa serverida Docker Compose’ni toza `.env` bilan ishga tushirib, PostgreSQL migratsiyasi, statik/media fayllar, HTTPS, Celery, Redis, healthcheck va qayta ishga tushish holatlarini end-to-end sinash.
2. Shifrlangan backup’ni ajratilgan joyga olish va boshqa muhitga **restore mashqi** o‘tkazish; RPO/RTO, kalit egaligi, retention va tiklash runbook’ini hujjatlashtirish.
3. Mustaqil threat model + penetratsion test: ruxsat/tenant scope, IDOR, XSS/CSRF, auth/session/token, upload, rate limit, secret/config va dependency’lar. Topilgan muammolarni yopmasdan prod’ga chiqmaslik.
4. Tashkilot bilan ma’lumotlar rezidentligi, maxfiylik, AI/STT ma’lumot oqimi va saqlash muddatlarini tasdiqlash. AI endpoint’ni sukut bo‘yicha o‘chiq saqlash; real rubrikada o‘qituvchi bahosi bilan taqqoslab validatsiya qilish.

### P1 — qabul sinovlari va sifat
5. PostgreSQL’ni CI test bazasi qilib, migratsiya hamda muhim ruxsat/chegara holatlarini shu DB’da sinash; test coverage va asosiy biznes oqimlari uchun regressiya testlarini qo‘shish.
6. K6/Locust kabi vositalar bilan benchmark: login, dashboard, kurs ro‘yxati, imtihon autosave va topshiriq topshirish. p95 javob vaqti, xato foizi, parallel foydalanuvchi va DB connection limitlariga maqsad qo‘yish; profilingdan keyin indeks/query optimallashtirish.
7. Multilevel/IELTS/ICAO uchun rasmiy kontent va baholash egasini belgilab, blueprint, band/cut-score mapping va versiyalangan test data’ni mutaxassis tasdig‘idan o‘tkazish.
8. CSP va boshqa security header’larni frontend inline skript uslubiga mos rejalashtirish; upload hajmi/turi/soni va AI tashqi chaqiruvlari uchun aniq limit, audit va monitoring qo‘yish.

### P2 — barqaror rivojlantirish
9. `views.py` va frontend’ni domen/sahifa bo‘yicha refaktor qilish; kod format/lint/type-check, CI pipeline, dependency scanning va pull-request quality gate qo‘shish.
10. Offline imtihon sinxronlash va uzilgan sessiyani tiklashni idempotent API bilan yakunlash; video dars, accessibility, uch til, to‘liq kurs reytingi/eksport, integratsiyalar bo‘yicha talablar matritsasi va qabul mezonlarini tuzish.
11. Log/metric/alert, audit log saqlash siyosati, uptime/backup monitoring va muassasa administratorlari uchun incident runbook joriy qilish.

## Yakuniy hukm

Joriy repo — **sinov va bosqichma-bosqich ichki pilotga tayyorlanayotgan, ishlaydigan backend/funksional PWA poydevori**. Biroq dalillar uni real o‘quvchilarning muhim ma’lumotlari bilan ishlab chiqarishga qo‘yish yoki imtihon natijalarini rasmiy/yuqori-stakes baho deb ishlatish uchun hali yetarli emas. Avval P0 tekshiruvlarini bajarish, so‘ng maqsadli pilot va kuzatuv natijalariga qarab bahoni qayta ko‘rib chiqish kerak.

## Keyingi iteratsiya holati (2026-12-10)

Dastlabki auditdan keyin dizayn qatlamini yangilash uchun alohida responsive `ux-refresh.css`, skip-to-content va mobil menyu uchun klaviatura/fokus boshqaruvi qo‘shildi. Auth holati tekshirilayotganda loading holati ko‘rsatiladi, login bo‘lgan foydalanuvchiga demo raqamlar qisqa muddat ko‘rinishi to‘sildi; tasdiqlanmagan sidebar kurs soni/streak olib tashlandi. API profil PATCH’i endi ruxsat etilgan maydonlarni aniq validatsiya qiladi; parol admin tomonidan almashtirilganda faol qurilma sessiyalari bekor qilinadi; Speaking faylida o‘lcham, kengaytma va asosiy audio signature tekshiriladi. Caddy’da request body chegarasi va SPA sahifasiga CSP qo‘shildi. PostgreSQL 16 test xizmati bilan CI workflow ham kiritildi.

Bu o‘zgarishlar uchun mahalliy SQLite tekshiruvda **21/21 test** o‘tdi, Django check, migratsiya drift, OpenAPI validatsiyasi, production deploy check, JS/Python syntax va Compose/workflow YAML parse muvaffaqiyatli bo‘ldi. GitHub Actions run `48559845363` (joriy implementatsiya commit’i) ham muvaffaqiyatli yakunlandi: PostgreSQL 16’dagi backend test job’i, production settings check, Caddy config validation, JavaScript/shell/Python va Compose YAML tekshiruvlari o‘tdi. Preview’da bosh sahifa va yangi stylesheet 200 qaytardi. Real Docker Compose servislarini birga ishga tushirish, backup restore, load-test, mustaqil pen-test va yangi vizual dizaynning usability testi hali bajarilmagan. Shu sababli yuqoridagi audit ballari hozircha **qayta baholanmadi** va bu o‘zgarishlar 10/10 yoki production tayyorligining dalili emas.

### Ролийн ажлын дараагийн хэсэг (2026-12-10)

Багшийн нүүрэнд зөвхөн ажлын үнэлгээний дараалал харагдаж байсныг сайжруулж, серверээс багшид хамаарах бүлгүүд болон тухайн бүлгийн сурагчдын нэр/нэвтрэх нэр, тоог харуулдаг болгосон. Үүний тулд `GET /api/groups/{id}/roster/` read-only action нэмсэн; teacher нь зөвхөн өөрийн бүлгийн roster-ийг авах бөгөөд сурагч/admin рольд endpoint хаалттай. Email болон нэмэлт эмзэг талбар roster response-д орохгүй. Үүний permission/scope regression test нэмсэн.

Баталгаажуулалт: `DJANGO_DEBUG=1 ../.venv/bin/python manage.py test core --verbosity 1` — **22 тест PASS**; `node --check api-client.js`, `node --check app.js`, `git diff --check` PASS. `staticfiles` хавтас байхгүй гэсэн Django warning гарсан. PostgreSQL CI, browser end-to-end болон хэрэглэгчийн туршилтыг энэ шинэчлэлд дахин гүйцэтгээгүй. Энэ бол role ажлын нэг хэсэг; админ/багш/сурагчийн бүх workflow дууссан гэсэн үг биш.
