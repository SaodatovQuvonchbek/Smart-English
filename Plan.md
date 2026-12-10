# Smart English — 10/10 ga yaqinlashish va isbotlash rejasi

**Asosiy manba:** [`Hisobat.md`](Hisobat.md)  
**Boshlang‘ich muhandislik bahosi:** 6.4/10 (Hisobat.md’dagi og‘irliklangan audit)  
**Foydalanuvchi bergan dizayn bahosi:** 2/10 — interfeysni noqulay va qoniqarsiz deb topdi. Bu fikr dizayn ishining boshlang‘ich muhim signali; dizayn bo‘yicha amaliy qabul mezonlari foydalanuvchi sinovida tasdiqlanishi shart.  
**Maqsad:** har bir yo‘nalishda 10/10 talablariga mos, real dalil bilan tekshirilgan mahsulot holatiga borish. Bu reja natijani oldindan kafolatlamaydi: 10/10 faqat barcha qabul mezonlari bajarilib, muassasa va mustaqil tekshiruvlar tasdiqlagandan keyin qo‘yilishi mumkin.

### Bajarilish holati — birinchi iteratsiya (2026-12-10)

- **UI/UX:** yengilroq, o‘qilishi oson design-system qatlam qo‘shildi; mobil navigatsiyada backdrop, `aria-expanded`, keyboard focus/escape va skip-to-content yaxshilandi; auth holati aniqlanguncha boot/loading holati ko‘rsatiladi, live account’da demo ma’lumotning qisqa muddat ko‘rinishi to‘sildi. Sidebar’dagi uydirma kurs soni/streak olib tashlandi. Bu hali prototip/usability testdan o‘tmagan, shuning uchun foydalanuvchi tasdig‘i deb hisoblanmaydi.
- **Xavfsizlik:** `/api/me/` endi profil maydonlarining aniq allowlist’i va til validatsiyasidan foydalanadi; parolni admin reset qilganda foydalanuvchining aktiv device session’lari bekor qilinadi; speaking upload’da hajm/kengaytma bilan birga asosiy audio signature ham tekshiriladi. Regression testlar qo‘shildi.
- **Transport/so‘rov hajmi:** Caddy’da request body chegarasi va SPA uchun CSP siyosati qo‘shildi; admin/API docs CSP istisnosida qoldi. Caddy/Docker ushbu muhitda yo‘q, shu sabab konfiguratsiya hali real container’da tekshirilmagan.
- **Avtomatlashtirish:** PostgreSQL 16 xizmatida backend suite, migratsiya/schema checks va frontend/config tekshiruvlari uchun GitHub Actions qo‘shildi. GitHub Actions run `48559845363` (joriy implementatsiya commit’i) muvaffaqiyatli: PostgreSQL test job’i, Caddy konfiguratsiya validatsiyasi, JS/Python/shell va Compose/YAML tekshiruvlari o‘tdi.
- **Tekshiruv:** mahalliy SQLite test muhitida 21/21 backend test, Django check, migratsiya drift, OpenAPI validate, production deploy check, JS/Python syntax va Compose/workflow YAML parse o‘tdi. Preview’da bosh sahifa va yangi stylesheet 200 qaytardi. **Hali bajarilmagan:** browser accessibility/usability sinovi, yuklama testi, mustaqil pen-test, real Docker Compose servislarini birgalikda ishga tushirish va backup restore mashqi.

---

## 1. Asosiy tamoyillar va o‘zgarmas talablar

1. **UI/UX birinchi darajali ish:** funksiyalarni shunchaki ko‘paytirish emas, o‘quvchi, o‘qituvchi va administratorning kundalik vazifalarini eng kam chalkashlik va xato bilan bajarish.
2. **Server vakolati:** UI’dagi rolni almashtirish yoki navigatsiyani yashirish ruxsat nazorati hisoblanmaydi. Har bir endpoint serverda autentifikatsiya, rol, ownership va muassasa/guruh scope’ini tekshiradi.
3. **O‘quvchilar o‘zlari ro‘yxatdan o‘tmaydi:** muassasa administratori akkaunt yaratadi, bloklaydi va yo‘nalish/guruh biriktiradi.
4. **Uch til:** Uzbek Latin, rus va ingliz tillari barcha asosiy sahifa, xato, email/xabar, accessibility nomlari va imtihon oqimlarida qo‘llanadi.
5. **Muassasa serveri/LAN:** internet bo‘lmagan yoki cheklangan intranetda asosiy ta’lim va boshqaruv oqimlari ishlashi kerak. Tashqi AI, SMS, video yoki to‘lov xizmatlari bo‘lmasa ham platformaning asosiy ishlashi to‘xtamasin.
6. **Imtihon adolati va maxfiylik:** IELTS Academic/General, CEFR/Uzbekistan Multilevel va ICAO talablari bo‘yicha rasmiy blueprint hamda baholash mapping’i mas’ul mutaxassis tasdig‘isiz ishlab chiqarishdagi ball sifatida ko‘rsatilmaydi.
7. **Dalilga asoslangan sifat:** “tez”, “xavfsiz”, “qulay” deyilsa, test, o‘lchov, foydalanuvchi kuzatuvi yoki mustaqil audit bilan isbotlanadi.
8. **Bosqichma-bosqich va orqaga qaytariladigan o‘zgarish:** avval test va migratsiya, keyin refaktor/chiqarish; real o‘quvchi ma’lumotida tajriba qilib ko‘rilmaydi.

## 2. Ishni boshlashdan avvalgi dizayn qadami

### 2.1 Muammo va vazifalarni aniqlash

- Uch rol bo‘yicha kamida 5 nafardan vakil bilan qisqa kuzatuv/intervyu: o‘quvchi, o‘qituvchi, muassasa administratori (jami kamida 15 ishtirokchi; imkon bo‘lmasa, mavjud vakillar bilan boshlanib, yetishmaganlari keyin to‘ldiriladi).
- Eng ko‘p bajariladigan vazifalarni belgilash: kirish, kurs/yo‘nalish topish, keyingi darsni boshlash, imtihonni davom ettirish, natija va feedback ko‘rish; guruh/o‘quvchi boshqarish; topshiriq baholash; hisobot olish.
- `Hisobat.md`da yakunlanmagan deb belgilangan oqimlarni tekshirish: demo va haqiqiy server ma’lumotini aniq ajratish, ishlamaydigan tugma yoki soxta muvaffaqiyat xabarlarini yo‘qotish.
- Har bir vazifa uchun “foydalanuvchi nima qilmoqchi / nima to‘sqinlik qildi / xatodan qanday tiklandi?” kuzatuv qaydlarini va boshlang‘ich muvaffaqiyat ko‘rsatkichlarini yozish.

### 2.2 Axborot arxitekturasi va prototip

- O‘quvchi, o‘qituvchi va admin uchun alohida, izchil navigatsiya xaritasi va ruxsatlar matritsasini tuzish.
- Mobil-first va desktop maketlar: login, o‘quvchi bosh sahifasi, kurs katalogi/kurs sahifasi, dars, imtihon, natija/reyting, o‘qituvchi baholash navbati, guruh/davomat, admin foydalanuvchi va kurs boshqaruvi.
- Yuqori ishonchli interaktiv prototipni kodni ommaviy qayta yozishdan oldin o‘quvchilar/o‘qituvchilar bilan sinash. Avval navigation, ma’lumot ierarxiyasi, forma xatolari va imtihondagi vaqt bosimini tekshirish.
- Har bir ekranda loading, empty, error, offline, permission denied, success va qayta urinish holatlarini prototipga kiritish.

### 2.3 Vizual va UX qabul mezonlari

- Asosiy vazifa sinovlarida kamida **90% vazifani yordamsiz muvaffaqiyatli tugatish**; median bajarish vaqti va xatolar boshlang‘ich o‘lchovga nisbatan yaxshilanishi. Kichik namuna bo‘lsa, natijani statistik kafolat deb emas, yo‘nalish signali deb ko‘rsatish.
- Har bir muhim vazifa bo‘yicha kamida 5 sinovchi; muhim navigatsion xatoni ko‘rgan foydalanuvchilarning 0 tasi tugallanmagan deb qoldirilmasin — bloklovchi muammo hal qilinib, qayta test qilinsin.
- Rang kontrasti WCAG 2.2 AA, klaviatura bilan to‘liq yurish, fokus ko‘rinishi, semantik heading/label, xatoni matn bilan tushuntirish, screen reader tekshiruvi.
- Kichik ekranlarda asosiy vazifa gorizontal scroll’siz tugaydi; o‘lcham va platforma qamrovi test matriksida qayd qilinadi.
- Uzbek Latin, rus va ingliz tarjimalarida matn kesilishi/ustma-ust tushishi yo‘q; sana, vaqt va sonlar foydalanuvchi tiliga mos.
- Bir xil rang, spacing, tipografiya, forma, tugma, jadval, modal, toast va holat komponentlari uchun design system hamda tokenlar.

**Dizayn bosqichining darvozasi:** prototipdagi asosiy yo‘llar vakil foydalanuvchilar tomonidan qabul qilinmaguncha sahifalarni vizual bezab “tayyor” deyish yo‘q. Foydalanuvchi qayta sinab, noqulaylikni kamayganini tasdiqlaydi.

---

## 3. Bosqichlar va bajariladigan ishlar

Taqvim muddatini oldindan va’da qilmaymiz: jamoa hajmi, muassasa vakillari, xavfsizlik auditori va rasmiy imtihon mezonlariga kirish noma’lum. Ishlar tartiblangan; UI discovery va P0 xavfsizlik ishlari parallel yurishi mumkin.

### 0-bosqich — talablar va release darvozasi

**Ishlar**
- Texnik topshiriqni va `Hisobat.md`ni talablar matritsasiga aylantirish: bajarilgan, qisman, yo‘q, tashqi qaror talab qiladi.
- Tashqi qarorlar ro‘yxatini egasi va muddati bilan yuritish: AI modeli/provider yoki mahalliy model, internetga ehtiyoj, ma’lumot rezidentligi, Multilevel blueprint/cut score, ICAO baholash, SMS/email/video/to‘lov ulanishlari.
- Demo, staging va production muhitlarini ajratish; test uchun sun’iy ma’lumot, production uchun alohida sirlar va alohida bazani belgilash.
- Har bir release uchun rollback va ma’lumot migratsiyasi rejasini majburiy qilish.

**Qabul mezonlari**
- Har bir texnik talabga testlanadigan acceptance criteria, mas’ul va holat biriktirilgan.
- Hali qaror qilinmagan xizmat yoki baholash rasmiy imkoniyat sifatida UI’da va hujjatda ko‘rsatilmaydi.

### 1-bosqich — xavfsizlik va real ma’lumotdan himoya (P0)

**Ishlar**
- Tahdid modeli: o‘quvchi, o‘qituvchi, admin, superadmin, muassasa/guruhlararo izolyatsiya, token o‘g‘irlanishi, IDOR, privilege escalation, XSS/CSRF, brute force, upload, AI ma’lumot oqimi, insider va backup kalitlari.
- Har bir endpoint uchun autentifikatsiya + action permission + object/tenant scope matritsasi. Cross-user/cross-group/cross-institution manfiy testlarini yozish; teacher faqat o‘z guruhlari va huquqli topshiriqlarini ko‘rsin.
- Serverdagi self-registration va learner enrollment taqiqlari, admin provisioning hamda rol o‘zgarishini regression testlar bilan mustahkamlash.
- HTML yaratishda xavfsiz template/DOM API’ni afzal ko‘rish; dinamik kontentni context-aware escape qilish; foydalanuvchi kontenti, kurs materiali, tashqi URL va fayl nomi uchun XSS testlari.
- CSP’ni report-only’dan boshlash, violation’larni tozalash va keyin enforce qilish; inline script’larni nonce/hash yoki faylga ko‘chirish orqali moslashtirish. Zaruratni sinab HSTS, nosniff, referrer, frame va Permissions Policy header’larini muhitlar bo‘yicha tekshirish.
- Upload allowlist, MIME/magic-byte tekshiruvi, hajm/son limitlari, xususiy storage, ruxsatli download, antivirus/malware skanerlash strategiyasi va server/proxy limitlarini uyg‘unlashtirish. 2.2 GB umumiy request chegarasini real ehtiyojdan kelib chiqib qisqartirish yoki xavfsiz chunked upload bilan almashtirish.
- Login/reset/refresh, upload va AI endpoint’larda alohida rate limit, audit va alert; secret rotation, minimal DB/storage privilege, production DEBUG=0 va host/origin tekshiruvlari.
- Dependency va image scanning, lockfile, xavfsizlik yangilanish jarayoni. Production’da ishlatiladigan paket/image versiyalarini pin qilish; `latest` tag’larni nazoratli versiyaga almashtirish.
- Mustaqil penetratsion test va muhim/yuqori darajadagi topilmalarni release’dan oldin yopish.

**Qabul mezonlari**
- Har bir himoyalangan API yo‘li ruxsat matritsasida qayd etilgan va manfiy test bilan qamrab olingan.
- Ochiq Critical/High zaiflik yo‘q; qolgan risklar egasi, yumshatish chorasi va qabul qiluvchi bilan hujjatlashtirilgan.
- Pen-test retest o‘tgan; secret skaneri toza; production konfiguratsiya `check --deploy` va staging smoke-check’dan o‘tgan.
- AI o‘chiq bo‘lganda matn/audio hech qayerga tashqariga yuborilmasligi testda tasdiqlangan.

### 2-bosqich — UI/UX qayta loyihalash va qulay foydalanish

**Ishlar**
- 2-bo‘limdagi tadqiqot va prototipni yakunlash; foydalanuvchi tasdig‘idan keyin birinchi navbatda eng ko‘p ishlatiladigan learner dashboard, course, exam va admin navigation’ni implement qilish.
- Hozirgi yirik `app.js`/`api-client.js` oqimlarini sahifa, komponent, i18n va API qatlamlariga ajratish. Design system’ni yagona manbadan boshqarish.
- Sahifalarda ustuvor CTA bitta aniq bo‘lsin; bir xil ma’noli tugmalar bir xil ko‘rinsin. Keraksiz dashboard kartalari va chalkash navigatsiyani foydalanuvchi testidan kelib chiqib kamaytirish.
- Imtihonda taymer, saqlash holati, tarmoq uzilishi, bo‘limlar, tasdiqlash, davom ettirish va submit’dan keyingi holat doim ravshan bo‘lsin. Javob yo‘qolmasligi bo‘yicha UX va texnik testlar alohida.
- Demo va haqiqiy hisobni ko‘rinish/mazmun jihatidan farqlash. Serverga ulanmagan action’ni “muvaffaqiyatli bajarildi” deb ko‘rsatmaslik; ishlab chiqilmagan imkoniyatni yashirish yoki “hali mavjud emas” deb aniq belgilash.
- Har bir asosiy sahifani uch tilda ham mobil/desktop, loading/error/empty/offline/permission holatlari bilan tekshirish.
- Kurslar uchun foydalanuvchi talab qilgan reyting/ranking’ni aniq metodika bilan ko‘rsatish: qaysi test, kimlar ichida, qaysi davr, namuna soni, teng natija va maxfiylik. Yetarli ma’lumot bo‘lmasa ranking yasama.

**Qabul mezonlari**
- Asosiy vazifalar bo‘yicha foydalanuvchi sinovida 90%+ yordamsiz muvaffaqiyat, muhim vazifa bloklovchi usability muammosiz.
- WCAG 2.2 AA tekshiruvi: avtomatik audit + klaviatura + screen reader qo‘lda sinovi; ochiq Critical accessibility muammo yo‘q.
- Responsive va uch til UI regression testlari o‘tgan; demo va real API holati farqi foydalanuvchilarga tushunarli.
- Har bir chiqarilgan action backend bilan to‘liq ulangan yoki mavjud emasligi aniq belgilanadi.

### 3-bosqich — backendni mustahkamlash va domenlarga ajratish

**Ishlar**
- Monolit `core`ni domen chegaralari bo‘yicha bosqichma-bosqich ajratish (masalan, accounts/access, learning, assessments, submissions, attendance, reporting). API kontraktini saqlab, har bir ko‘chirishdan oldin regression test yozish.
- Viewset’lardan biznes qoidalarini service/use-case qatlamlariga, query’larni query/selectors qatlamiga ajratish; serializer faqat transport validatsiya va ko‘rinishga javobgar bo‘lsin.
- Imtihon submit/autosave’ni idempotent qilish; parallel so‘rov, timeout, takror submit, token expiry va tarmoq qaytishi testlari.
- Permission/ownership tekshiruvlarini yagona siyosat orqali yuritish; user ID yoki rolni request body’dan ko‘r-ko‘rona qabul qilmaslik.
- Audit event’lar: kim, qachon, nima o‘zgartirdi; maxfiy javoblar/tokenlar log’ga tushmasin. Log format, retention va audit log’ni himoyalash siyosati.
- Background job uchun retry/idempotency, dead-letter/failed task kuzatuvi, timeout va idoraviy on-call ko‘rsatmasi.
- OpenAPI contract va frontend typed API client yoki tekshiruv bilan moslashtirish; API versiyalash/deprecation qoidasi.

**Qabul mezonlari**
- Har bir biznes qoidasi uchun service/unit yoki API regression test; ruxsat xatolari 403/404 siyosati bilan izchil.
- OpenAPI validatsiyasi, backend tests va migration check CI’da majburiy; asosiy oqimlarda API contract testi.
- Refaktor yangi regressiya keltirmaganini staging va regression suite ko‘rsatadi; kod lint/format gate’dan o‘tadi.

### 4-bosqich — ma’lumotlar bazasi va saqlash ishonchliligi

**Ishlar**
- CI’da PostgreSQL 16 (yoki tasdiqlangan production versiya) bilan migratsiya va butun backend suite’ni bajarish; SQLite faqat tez local dev bo‘lib qolsin.
- Muhim unique/check/foreign-key constraint’larni qayta ko‘rib chiqish: urinish va javob izchilligi, enrollment, guruhga biriktirish, status o‘tishlari, ball diapazoni va kurs nashri.
- Query profiling: N+1, dashboard, grades, question bank va attempt endpoint’lar; faqat o‘lchov asosida `select_related`, `prefetch_related`, index va pagination sozlash.
- JSON maydonlari uchun schema validation, versiyalash va indeks strategiyasi; qidiruv/analitik ehtiyojlar uchun relatsion model bilan muvozanat.
- Backup’ni shifrlash, kalitni DB’dan alohida boshqarish, offsite nusxa, retention/rotation, restore automation va muntazam tiklash mashqi.
- RPO/RTO’ni muassasa bilan kelishish, masalan boshlang‘ich maqsad sifatida RPO ≤24 soat, RTO ≤4 soat; tashkilot ehtiyoji bo‘yicha tasdiqlab, real restore bilan isbotlash.

**Qabul mezonlari**
- Toza muhitdan PostgreSQL migratsiyasi va test suite barqaror o‘tadi.
- Ikki ketma-ket restore mashqi belgilangan RPO/RTO ichida muvaffaqiyatli; zaxira integrity va kalit boshqaruvi hujjatlangan.
- Muhim endpoint’larda query count va p95 DB query ko‘rsatkichlari baseline’dan yaxshilangan yoki yuk maqsadiga mos.

### 5-bosqich — tezlik, barqarorlik va uzluksiz ishlash

**Ishlar**
- Realistik synthetic dataset va foydalanuvchi ssenariylari bilan k6/Locust benchmark: login, dashboard, course catalog, parallel autosave, submit, grades, admin ro‘yxati.
- Boshlang‘ich pilot maqsadi (muassasa tasdig‘idan keyin): oddiy API’lar p95 ≤500 ms; imtihon autosave p95 ≤300 ms; biznes xato foizi <1%; kamida kelishilgan parallel foydalanuvchi sig‘imi (pilotda 100 concurrent’dan boshlash, real talabga qarab ko‘tarish). Muhim: bu hozirgi natija emas, taklif etilayotgan qabul maqsadi.
- Load’dan keyin profiling: DB query, serialization, katta JSON, file transfer, frontend bundle/asset, connection pool. Cache faqat xususiy ma’lumot scope’i va invalidation bilan; security/session response’larni noto‘g‘ri cache qilmaslik.
- Celery worker/retry, Redis restart, DB restart, disk to‘lishi, proxy/API restart va tarmoq uzilishi ssenariylari.
- Imtihon offline/uzilish tajribasi: lokal draft, idempotent sync, conflict policy, vaqt nazorati va recovery. Tarmoqsiz lokal LAN talablari internet xizmatlariga bog‘lanmasin.
- Monitoring/alert: uptime, error rate, p95, DB pool, disk, queue age, backup age, certificate expiry; PII bo‘lmagan structured log.

**Qabul mezonlari**
- Tasdiqlangan concurrent user va p95/xato maqsadlari bo‘yicha 60 daqiqalik yuk sinovi o‘tgan; soak test va spike test natijasi hujjatlangan.
- Xizmat uzilishidan keyingi tiklanish, autosave va background task yo‘qolmasligi testda tasdiqlangan.
- Dashboard/health/alerts va navbatchi javob tartibi amalda tekshirilgan.

### 6-bosqich — imtihon sifati, AI va integratsiyalar

**Ishlar**
- IELTS Academic va General, CEFR/Uzbekistan Multilevel hamda ICAO bo‘yicha rasmiy talablar, item blueprint, bo‘lim va ball mapping’ini tegishli ekspert/muassasa bilan tasdiqlash. Manba va versiya har bir baholash formulasi bilan saqlansin.
- Kontent import/moderatsiya/versiyalash va rollback; savol media’si, javob kaliti va item statistikasi uchun ruxsatli workflow.
- AI/STT bo‘yicha muassasa tanlovi: lokal/private endpoint yoki tasdiqlangan provider; internet, xarajat, ma’lumot manzili, retention, model versiyasi va xato holatlari yozma qaror. Default off va teacher advisory workflow saqlansin.
- AI baholarini anonimlashtirilgan va rozilik bilan to‘plangan namunada ekspertlar bilan taqqoslash; til, accent, guruh va task turlari bo‘yicha bias/error o‘lchash. Yetarli aniqlik va adolat bo‘lmasa AI ballini rasmiy natija sifatida bermaslik.
- Video, SMS/email/Telegram, to‘lovlar va tashqi tizimlar uchun xavfsiz integration boundary, retry, audit, LAN fallback va provider o‘chgan holatni loyihalash.

**Qabul mezonlari**
- Rasmiy imtihon talabi va ball mapping’i imtihon egasi tomonidan tasdiqlangan; versiyalangan acceptance dataset va regression test mavjud.
- AI faqat privacy/security/model evaluation tasdiqlangach yoqiladi; modelning cheklovi foydalanuvchiga tushunarli, inson o‘qituvchi qarori nazoratda.
- Tashqi integratsiya ishlamay qolganda asosiy kurs va o‘quv jarayoni ishlayveradi.

### 7-bosqich — production pilot, mustaqil tekshiruv va qayta baholash

**Ishlar**
- Avval staging, so‘ng cheklangan muassasa pilot: synthetic/test accounts, keyin muassasa ruxsati bilan cheklangan haqiqiy foydalanuvchilar; bosqichlar orasida go/no-go qarori.
- Admin va support uchun provisioning, account lock, backup/restore, incident, privacy so‘rovi va versiya yangilash runbook’lari.
- Mustaqil UX usability qayta sinovi, accessibility audit, security retest, load test va restore drill.
- Pilotdan olingan xato/feedback va ko‘rsatkichlarni maxfiylikni saqlagan holda tahlil qilish; keyingi sprint backlog’iga aylantirish.
- Hisobotni yangilash: har bir ballning dalili, test sanasi, muhit, o‘lchov usuli, cheklov va qolgan risk.

**Qabul mezonlari**
- P0 xavfsizlik topilmalari yopilgan; PostgreSQL, restore, monitoring va release rollback tekshirilgan.
- Foydalanuvchi qabul mezonlari bajarilgan; hal qilinmagan blocker yo‘q yoki pilot doirasi ochiq cheklangan.
- Muassasa xizmat egasi va xavfsizlik mas’uli yozma go-live tasdig‘ini bergan.

---

## 4. 10/10 baho uchun dalil mezonlari

Ball 10 bo‘lishi “mukammal va hech qachon xato qilmaydi” degani emas. U kelishilgan scope’da eng yaxshi amaliyotlar bajarilgan, muhim xatarlar nazorat qilingan, sinovdan o‘tgan va qoldiq xatarlar oshkora ekanini bildiradi. Quyidagi mezonlarning hammasi audit dalili bilan tasdiqlanmasdan 10/10 qo‘yilmaydi.

| Yo‘nalish | 10/10 uchun minimal dalil |
|---|---|
| Barqarorlik | Release/regression suite, uzilish/recovery/soak test, kuzatuv/alert, verified backup restore va tasdiqlangan RPO/RTO. |
| Ma’lumotlar bazasi | Production bilan bir xil PostgreSQL’da CI, integrity/migration testlari, query profiling, indeks va tiklash dalillari. |
| Tezlik | Kelishilgan concurrent-user, p95/p99 va error SLO’lar yuk/soak testida bajarilgan; bottleneck’lar o‘lchov bilan bartaraf etilgan. |
| SOLID/kod | Domenlar va qatlamlar aniq, mustaqil testlanadi, CI lint/type/static checks bor, o‘zgarishlar regressiyasiz va review’dan o‘tadi. |
| Backend | To‘liq talablar matritsasi, server-side authz/tenant izolatsiya, kontrakt/regression testlari, audit/monitoring va barcha scope qabul mezonlari. |
| Frontend/UX | Vakil foydalanuvchi vazifalarida kelishilgan muvaffaqiyat, WCAG 2.2 AA, responsive/uch til, ishlaydigan barcha tugma va aniq loading/error/offline holatlari. |
| Xavfsizlik | Mustaqil threat model + pen-test retest, Critical/High topilma yo‘q, secure deployment/secret/dependency/upload/privacy tekshiruvi va incident/backup amaliyoti. |

**Umumiy ball hisoblash:** `Σ (yo‘nalish bali × Hisobat.md’dagi og‘irlik)`. Barcha yo‘nalishlarning qabul mezonlari bajarilgach mustaqil/ichki review’da qayta baholanadi. Mezon bajarilmagan bo‘limga dalilsiz 10 qo‘yilmaydi; audit natijasi bilan joriy ball va ochiq risk alohida saqlanadi.

## 5. Release gate — tekshiruvlar ro‘yxati

Har bir release candidate uchun:

- [ ] Backend unit/API/permission suite to‘liq o‘tdi.
- [ ] PostgreSQL migration, schema drift va backup/restore nazorati o‘tdi.
- [ ] Frontend unit/component/e2e smoke, uch til, responsive, keyboard/accessibility tekshirildi.
- [ ] OpenAPI schema va frontend-server contract mos.
- [ ] Secret/dependency/image/security scan bajarildi; ochiq Critical/High yo‘q.
- [ ] Staging deploy va production-like config audit o‘tdi; DEBUG o‘chiq, TLS/host/origin to‘g‘ri.
- [ ] Yuk testi tasdiqlangan SLO’larni bajardi yoki o‘zgarish ta’sirsizligi yozma asoslandi.
- [ ] Backup/restore, rollback va incident owner ko‘rsatilgan.
- [ ] Demo, not-yet-available va real server funksiyalari foydalanuvchiga aralash ko‘rinmaydi.
- [ ] Muassasa mahsulot egasi, texnik egasi va xavfsizlik mas’uli go/no-go qarorini qayd etdi.

## 6. Ishlarni tartiblash va bajarish usuli

1. **Birinchi navbat:** dizayn discovery/prototipi (2-bosqich) va P0 xavfsizlik tahdid modeli parallel boshlanadi. Noqulay interfeysni foydalanuvchi bilan tekshirmasdan kodni katta hajmda qayta yozish mumkin emas.
2. **Keyin:** eng yuqori trafikdagi learner oqimlari va admin provisioning UX’ni kichik, tekshiriladigan iteratsiyalarda chiqarish; har bir iteratsiyada e2e va foydalanuvchi qabul testi.
3. **Production bloklari:** PostgreSQL CI, restore drill, security review va deployment tekshiruvi bajarilmaguncha real o‘quvchi ma’lumotlari bilan keng pilotga o‘tilmaydi.
4. **Har vazifa uchun Definition of Done:** kod + test + log/monitoring (kerak bo‘lsa) + Uzbek/Ru/En + accessibility + hujjat + reviewer; UI vazifalarida prototip/foydalanuvchi sinovi va loading/error/offline holatlari.
5. **Har sprint yakuni:** bajarilgan ish, test natijasi, qolgan risk, o‘zgargan ball va keyingi eng muhim ish `Hisobat.md` yoki release audit qaydiga yangilanadi.

## 7. Kutilayotgan natija

Reja muvaffaqiyatli tugagach Smart English’ni “chiroyli ko‘rinadi” yoki “endpointlar ishlaydi” bilan emas, balki **foydalanuvchi vazifalarini oson bajarishi, server ruxsatlarining tekshirilishi, PostgreSQL va backup’ning amalda tasdiqlanishi, o‘lchangan tezlik, rasmiy mezonlarga mos baholash va mustaqil xavfsizlik/UX tekshiruvi** bilan baholash mumkin bo‘ladi. Shundagina barcha bo‘limni 10/10 deb ko‘rib chiqish asosli bo‘ladi; qolgan muhim xatar bo‘lsa, ball ham shunga mos halol qoladi.
