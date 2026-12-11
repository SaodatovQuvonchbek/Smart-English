# Smart English — IELTS / CEFR platform (Go + TypeScript)

0 dan qayta qurilgan MVP: **Go (Gin) backend + Vite/React/TypeScript frontend**, bitta `RUN-SERVER.exe` (frontend binary ichiga ko‘milgan), SQLite default.

## Tuzilma

```
backend-go/   Go API (Gin, JWT, SQLite/Postgres) — main.go, internal/{config,db,auth,handlers,seed}
frontend/     Vite + React + TS (yangi dizayn, uz/ru/en)
deploy/       BUILD.BAT (Go+Node avto-install → dist/RUN-SERVER.exe), README, .env.example
```

## Ishga tushirish (Windows)

1. `deploy/BUILD.BAT` ni ikki marta bosing → `dist/RUN-SERVER.exe`
2. EXE ni administrator sifatida oching → `http://<LAN-IP>:80/`
3. Kirish: `admin / Admin-2026-ChangeMe!`, `teacher / Demo-Teacher-2026!`, `student / Demo-Student-2026!`

Batafsil: [`deploy/README.md`](deploy/README.md).

## Dev rejimi

```bash
# Backend (Go 1.22+)
cd backend-go && go run .          # :80 (data/ da SQLite + seed)

# Frontend (Node 18+)
cd frontend && npm install && npm run dev   # :5173, /api → :80 proxy
```

## API (MVP)

`POST /api/auth/login`, `GET /api/me`, `GET /api/dashboard`, `GET/POST /api/tracks`,
`GET/POST /api/courses`, `GET /api/courses/:id`, `GET /api/modules`, `GET /api/lessons`,
`POST /api/lessons/:id/progress`, `GET/POST /api/question-bank`, `GET/POST /api/assessments`,
`POST /api/assessments/:id/start`, `POST /api/attempts/:id/save`, `POST /api/attempts/:id/submit`,
`GET /api/attempts`, `GET/POST /api/submissions`, `POST /api/submissions/:id/grade`,
`GET/POST /api/users`, `POST /api/users/:id/deactivate`, `GET/POST /api/enrollments`,
`GET/POST /api/groups`, `GET/POST /api/live-sessions`, `POST /api/attendance/check-in`,
`GET/POST /api/vocabulary`, `POST /api/vocabulary/:id/review`, `GET /api/recommendations`, `GET /health`.

## Registratsiya

- **O‘quvchi**: login sahifasidan “Ro‘yxatdan o‘tish” — login, parol (8+), ism, yo‘nalish va maqsadli band tanlaydi; avtomatik kiradi va yo‘nalishga yoziladi. Rol faqat `student`.
- **Admin**: “Foydalanuvchilar” bo‘limidan o‘quvchi/o‘qituvchi yaratadi (parol 12+), bloklaydi, yo‘nalish biriktiradi.

## Optimallashtirish

- Backend: DB indekslar, Postgres connection pool (10), gzip siqish, hashlangan assetlarga 1 yillik kesh
- Frontend: code splitting (sahifalar alohida chunk), Vite production build

## Qarorlar

- Frontend: Vite + React + TS (yengil SPA, EXE ga embed)
- Backend: Gin + `database/sql` (SQLite `modernc.org/sqlite` pure-Go, Postgres `pgx` ixtiyoriy)
- Auth: JWT (24 soat) + bcrypt
- MOCK: taymer + 10 son autosave, band/CEFR cut-score jadvali, 60% tavsiya qoidasi
- AI baholash, video HLS, to‘lov, SMS/Telegram — keyingi bosqich (TZ 9.3 ochiq savollar)
