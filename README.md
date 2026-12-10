# Smart English — IELTS & CEFR platform prototype

Offline-capable, responsive front-end MVP based on the supplied technical assignment. It is a static web app and runs without a package manager or external runtime dependencies.

## Run locally

```bash
python3 -m http.server 4173 --bind 0.0.0.0
```

Open `http://localhost:4173`. For installation/offline support, open it once in a browser over HTTP/HTTPS; service workers are not available from `file://` URLs.

## Included in this prototype

- Responsive student dashboard and navigation for courses, study plan, mock exams, analytics, vocabulary, and live lessons.
- Uzbek, Russian, and English interface language switcher; selected language is remembered locally.
- Sample IELTS progress, four-skill profile, weekly plan and targeted recommendation.
- Interactive task completion, vocabulary review/save, mock-exam preparation and a sample timed question with local autosave.
- PWA manifest and service-worker app-shell caching for offline use after the first visit.
- Demo role preview for learner, teacher and administrator, with guarded management navigation.
- Local demo user provisioning, user search/status toggling, CSV export, course draft creation and IELTS rubric-based Writing/Speaking grading queue.
- No external fonts, APIs, or hosted media; demo records stay in the browser's localStorage.

## Prototype boundary

This repository contains the product brief and a front-end prototype. The role selector is a UI preview only—not authentication or secure RBAC. There is no backend/database, real course media, live video, AI scoring, payment processing, production mock-exam workflow, multi-device session enforcement, or secure learner-data storage. Demo user/course/submission records and interactions use localStorage and are not suitable for real learner records, authoritative grading, or secure exam delivery.

## Recommended next delivery stages

1. Confirm the CEFR exam provider/format, institution identity and offline network deployment model; approve branding and content ownership.
2. Build a NestJS or Django API with PostgreSQL, RBAC, admin-provisioned accounts, audit logs and OpenAPI documentation.
3. Add content authoring, question bank, course progression, assessment engine, recommendations and teacher/admin dashboards.
4. Integrate local/institution-hosted media, offline sync, live-class tooling and optional AI assessment after privacy and data-residency review.
5. Load-test timed mocks and complete security, accessibility, backup/restore and device compatibility validation before production use.
