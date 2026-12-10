# DevBridge

**Connecting business needs with software engineering solutions.**

DevBridge is a client intake, proposal, and project-delivery platform built as a modular monolith with **Django 5.2 LTS + Django REST Framework**, **MySQL 8**, and a **React (Vite) SPA** styled with **Bootstrap 5** via shared SCSS design tokens.

## Features

- **Modular Django 5.2 + DRF Backend:** Split environment settings (`base`, `dev`, `test`, `prod`), standardized JSON error envelope (`{"error": {"code", "message", "fields"}}`), page-number pagination, UUID public identifiers, and OpenAPI 3 schema (`/api/v1/schema/`).
- **Concurrency-Safe Reference Generator:** Yearly-resetting `ReferenceCounter` (`ENQ`, `REQ`, `PRP`, `PRJ`, `CHG`) locked via `SELECT ... FOR UPDATE` on MySQL 8 InnoDB.
- **Role-Based Session + CSRF & Magic-Link Authentication:** Custom email-based `User` model (`CLIENT` and single `ENGINEER` roles), `ClientProfile`, `EngineerProfile`, single-use 15-minute hashed `MagicLinkToken` sign-in & guest request verification (`/api/v1/auth/magic-link/*`), single-engineer provisioning (`create_engineer`), and queryset-level ownership scoping (`scope_for_user`).
- **Guided Guest & Client Request Wizard:** 4-step intake wizard (`/start-request`) with browser-autosaved drafts, per-service `IntakeQuestion` / `RequestAnswer` capture, budget range, timeline, and magic-link guest verification (`UNVERIFIED → SUBMITTED`).
- **Proposal PDF Export & Threaded Engagement Conversations:** Branded PDF export (`GET /api/v1/proposals/{uuid}/pdf/`) powered by WeasyPrint, and participant-scoped engagement/general conversations (`/api/v1/conversations/`) that automatically transition `AWAITING_CLIENT → IN_REVIEW` when a client replies.
- **Full Client Portal (`/portal/*`) & Engineer Workspace (`/workspace/*`):** Single React JS SPA with Vite dev proxy for same-origin cookies/CSRF, Axios error normalization, TanStack Query, role-aware route guards, and shared Bootstrap 5 SCSS design tokens:
  - **Client Portal:** "Needs your attention" dashboard, service requests & status history, proposal review/PDF/acceptance, milestone approvals, change requests, messaging, private document library, notifications, and profile/privacy controls.
  - **Engineer Workspace:** Daily Today view, stage Pipeline board with ageing indicators, Enquiries conversion (magic-link invite + pre-filled request), Client directory with manual invites & private `INTERNAL` notes, Proposal editor with reusable `ProposalTemplate`s & PDF preview, Project delivery (milestones, `INTERNAL`/`CLIENT` tasks & updates, change requests, audited overrides), Messages with `CannedReply` templates, operational Reports (pipeline, win rate, response time, UTM sources), read-only Audit Log viewer, and external link to Content Admin (`/manage-devbridge/`).
- **End-to-End Engagement Lifecycle & State Machines:** Client service request intake (`/api/v1/requests/`), versioned engineer proposals with Draft editing/deletion, withdrawal, validity extension, milestone pricing validation, and single-`SENT` superseding (`/api/v1/proposals/`), and atomic, idempotent proposal acceptance converting into a single `Project` with copied milestones, tasks, updates, change requests (`CHG-YYYY-NNNN`), audited engineer overrides, strict `INTERNAL` vs. `CLIENT` visibility isolation, and automatic request closure (`/api/v1/projects/`).
- **Append-Only Audit & Activity Trails:** Immutable `AuditLog` (`/api/v1/workspace/audit-logs/`), `RequestStatusHistory`, `MilestoneApproval`, and `ProjectActivity` recording every transition and override.
- **Unified Private Versioned Documents:** `Document` and `DocumentVersion` (`/api/v1/documents/`) stored under `PRIVATE_MEDIA_ROOT` with randomised UUID filenames, 20 MB cap, extension allowlist, magic-byte validation, visibility boundaries, and authorised download streaming.
- **In-App Notifications, Preferences & Email Outbox:** Event-driven in-app `Notification` (`/api/v1/notifications/`), `NotificationPreference` (`/api/v1/profile/notifications/` with locked security events), and database-backed `EmailOutbox` with bounded retry backoff.
- **Client Privacy (POPIA/GDPR):** Self-service client data export (`/api/v1/profile/export/`) and confirmed PII anonymisation (`/api/v1/profile/delete-request/`) preserving business records and audit logs.
- **Scheduled Maintenance Commands:** `process_email_outbox`, `expire_proposals`, and `purge_unverified_requests`.
- **Server-Rendered Public Website & Django Admin CMS:** SEO-ready Django template pages (`/`, `/about/`, `/services/`, `/portfolio/`, `/process/`, `/contact/`), Open Graph tags, JSON-LD structured data, `/sitemap.xml`, `/robots.txt`, and public read/enquiry APIs (`/api/v1/public/*`) styled with shared compiled Bootstrap 5 SCSS design tokens and managed via customised Django Admin (`/manage-devbridge/`).
- **General Enquiries & Anti-Spam:** Contact form and `POST /api/v1/public/enquiries/` generating `ENQ-YYYY-NNNN` references with UTM attribution, consent capture, honeypot protection, DRF throttling, Cloudflare Turnstile hook, and engineer notifications.
- **Health Check & Admin Isolation:** `/health/` endpoint verifying MySQL connectivity and non-default Django Admin path configurable via `.env`.

## Prerequisites

- **Python 3.12**
- **Node.js 22+ LTS** and npm
- **MySQL 8.0** (InnoDB, `utf8mb4`)
- **Git**

## Local Setup (Windows PowerShell)

### 1. Clone the repository

```powershell
git clone <repository-url>
cd DevBridge
```

### 2. Configure MySQL 8

Create a `utf8mb4` database (and grant privileges for the Django test database):

```sql
CREATE DATABASE devbridge_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 3. Backend setup

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
# Edit backend\.env with your local MySQL credentials and SECRET_KEY
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py create_engineer
.\.venv\Scripts\python.exe manage.py seed_dev_data              # Optional sample local data
.\.venv\Scripts\python.exe manage.py process_email_outbox        # Deliver queued local emails
.\.venv\Scripts\python.exe manage.py expire_proposals            # Expire overdue proposals
.\.venv\Scripts\python.exe manage.py purge_unverified_requests   # Purge stale unverified guest requests
.\.venv\Scripts\python.exe manage.py runserver
```

Django runs at `http://127.0.0.1:8000` (health check at `/health/`, API schema at `/api/v1/schema/`).

### 4. Frontend setup

```powershell
cd frontend
npm.cmd install
npm.cmd run build:public-css # Compile shared Bootstrap 5 SCSS tokens for Django public templates
Copy-Item .env.example .env
npm.cmd run dev
```

Vite runs at `http://localhost:5173` and proxies `/api/*` and `/health/` to Django (`http://127.0.0.1:8000`) for same-origin session cookies and CSRF protection.

## Running Tests & Quality Checks

### Backend (MySQL 8)

```powershell
backend\.venv\Scripts\python.exe backend\manage.py test --settings=config.settings.test
backend\.venv\Scripts\ruff.exe check backend
backend\.venv\Scripts\black.exe --check backend
```

### Frontend

```powershell
cd frontend
npm.cmd run lint
npm.cmd run test
npm.cmd run build
```

