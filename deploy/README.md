# Smart English — DEPLOY (Go + TS → bitta EXE)

Bitta fayl: **`RUN-SERVER.exe`** (Go backend + Vite/React/TS frontend ichiga ko‘milgan).

## 1. EXE ni yig‘ish (bir marta, Windows)

1. `deploy/BUILD.BAT` ni ikki marta bosing.
   - Go va Node tekshiriladi; yo‘q bo‘lsa **4 yo‘l bilan avto-o‘rnatiladi**: `winget` → `choco` → `scoop` → rasmiy saytdan portable yuklab olish (`tools/` papkasiga, administrator huquqisiz).
   - Frontend yig‘iladi, Go binary ichiga ko‘miladi.
2. Natija: `dist/RUN-SERVER.exe`

## 2. Ishga tushirish

1. `RUN-SERVER.exe` ni **administrator sifatida** oching (80-port uchun).
2. Konsolda manzil chiqadi:
   - Mahalliy: `http://127.0.0.1:80/`
   - LAN: `http://192.168.1.50:80/` — o‘quvchilar shu manzilga kiradi
3. Birinchi ishga tushishda avtomatik: SQLite baza (`data/smartenglish.db`), demo kontent, admin.
4. O‘chirish: konsolda `Ctrl+C`.

> 80-port band bo‘lsa `data/.env` ga `PORT=8000` yozing.

## 3. Birinchi kirish va registratsiya

| Login | Parol | Rol |
|---|---|---|
| `admin` | `Admin-2026-ChangeMe!` | Super admin |
| `teacher` | `Demo-Teacher-2026!` | O‘qituvchi |
| `student` | `Demo-Student-2026!` | O‘quvchi |

**Birinchi kirishda parollarni o‘zgartiring!**

O‘quvchilar o‘zlari ham ro‘yxatdan o‘tishi mumkin: login sahifasida **“Ro‘yxatdan o‘tish”** — login, parol (8+), ism, yo‘nalish va maqsadli band. Avtomatik kiradi. O‘qituvchi/admin akkauntlarini faqat admin yaratadi.

## 4. Ma’lumotlar

EXE yonidagi `data/` papkasida: `smartenglish.db` (SQLite), `.env` (ixtiyoriy sozlamalar).

Zaxira = `data/` ni nusxalash.

## 5. Postgres (ixtiyoriy)

`data/.env`:

```ini
DB_ENGINE=postgres
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=smartenglish
DB_USER=smartenglish
DB_PASSWORD=...
```

## 6. Yangilash

Kod o‘zgarsa `BUILD.BAT` ni qayta ishga tushiring → yangi EXE. `data/` o‘zgarmaydi.

## Arxitektura

```
frontend/ (Vite + React + TS)  →  npm run build  →  frontend/dist
backend-go/ (Gin + SQLite)     →  go:embed frontend/dist  →  RUN-SERVER.exe
```
