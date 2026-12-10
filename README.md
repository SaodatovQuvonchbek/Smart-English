# Smart English — IELTS / CEFR platform

Smart English is being built against the supplied technical assignment. The repository now contains a learner-facing PWA prototype and a Django REST backend foundation for an institution-hosted deployment. Target decisions recorded for the build: Uzbekistan Multilevel/CEFR, both recorded and live Speaking mock formats, AI scoring through institution-approved private/local services, school-LAN hosting, and institution-owned course/question content.

## Current capabilities

### Learner-facing prototype
- Responsive student dashboard, learning plan, course catalogue, analytics, vocabulary, mock-practice and live-class screens.
- Uzbek, Russian and English interface selector.
- Demo learner interactions and offline app-shell caching after the first visit.

### Backend foundation (`backend/`)
- Django 5.2 + DRF API, OpenAPI schema, Django admin, PostgreSQL configuration, Redis/Celery configuration and optional private MinIO object storage.
- Institution-provisioned user accounts; no public registration endpoint.
- Argon2-first password hashing, JWT access/refresh, revoked-device tracking and a two-active-device limit.
- Roles: learner, teacher, admin and super-admin; serializers and API permissions enforce server-side boundaries.
- Data models for tracks/enrolments, groups, courses/modules/lessons/materials, question bank, assessments/attempts/answers, Writing/Speaking submissions, skill profiles/recommendations, live sessions/attendance, notifications, payments, audit logs, translations and content versions.
- Assessment attempt start, 10-second-capable answer-save API, objective scoring, configured IELTS/CEFR cut-score conversion and weakness recommendation rules.
- Teacher rubric grading endpoint; AI scoring/STT hooks are advisory-only and disabled until a school-managed endpoint is configured.
- Local-LAN Compose blueprint with Caddy internal TLS, PostgreSQL, Redis, MinIO, Celery and daily database backups (30-day retention).

## Local development

The static PWA can still be previewed independently:

```bash
python3 -m http.server 4173 --bind 0.0.0.0
```

For the API, from the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend
DJANGO_DEBUG=1 ../.venv/bin/python manage.py migrate
DJANGO_DEBUG=1 ../.venv/bin/python manage.py runserver 0.0.0.0:8000
```

API root: `http://localhost:8000/api/`; health: `/health/`; OpenAPI: `/api/schema/`; Swagger UI: `/api/docs/`. The local SQLite database and runtime files are ignored by Git.

Run checks/tests:

```bash
cd backend
DJANGO_DEBUG=1 ../.venv/bin/python manage.py check
DJANGO_DEBUG=1 ../.venv/bin/python manage.py test core
DJANGO_DEBUG=1 ../.venv/bin/python manage.py spectacular --validate --file openapi.yaml
```

## School-LAN deployment blueprint

1. Use a school-owned Linux host in Uzbekistan; configure internal DNS for `smartenglish.lan` and `media.smartenglish.lan`, and restrict ports 80/443 to the institution LAN.
2. Copy `.env.example` to `.env`, set file permissions to `600`, generate a unique `DJANGO_SECRET_KEY`, database/MinIO credentials, trusted origins, an independent 50+ character `BACKUP_ENCRYPTION_PASSPHRASE`, and bootstrap-superadmin credentials. Do not leave example values. Keep the backup key in a separate, access-controlled secret store; without it encrypted database dumps cannot be restored.
3. Confirm the S3 endpoint is `https://media.smartenglish.lan`, and that internal DNS routes both hostnames to this server.
4. Start with `docker compose up -d --build`. Caddy uses its internal CA; install its root certificate on managed learner devices before use. Do not expose PostgreSQL/Redis/MinIO console to the public internet.
5. After the initial superadmin has been provisioned, remove the bootstrap password from `.env`; retain encrypted, access-controlled backups and test restoration. Dumps are encrypted with OpenSSL AES-256-CBC/PBKDF2; restore by decrypting an approved `*.dump.enc` with the separate backup passphrase into a temporary file, then run `pg_restore` against a protected database. A restore has not yet been validated in this repository.

Example key generation: `python3 -c 'import secrets; print(secrets.token_urlsafe(64))'`.

## Important completion boundary

This is **not yet a production-complete implementation of every item in the technical assignment**. The frontend still uses sample/localStorage data and is not yet wired to the API; the demo role switcher is not production authentication. Backend endpoints and core models are foundations, not proof of a production-ready LMS. Still required before accepting real students include: connecting every UI workflow to the API; full content authoring/import/version restore/trash; section-by-section timed mocks with true reconnect/anti-cheat behavior; official Uzbekistan Multilevel question blueprints and verified cut scores; live video integration (Jitsi/BigBlueButton); complete translation-management and reporting/export; configured SMS/email/Telegram and payment providers; AI/STT service selection, privacy/legal review and evaluation validation; penetration/load/accessibility tests; verified Uzbekistan data residency; and a tested backup/restore runbook. Do not use the frontend prototype or SQLite/localStorage for real student records or secure examination.
