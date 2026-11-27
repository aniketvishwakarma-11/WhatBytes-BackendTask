# Healthcare Backend — Django REST Framework + PostgreSQL

[![tests](https://github.com/aniketvishwakarma-11/WhatBytes-BackendTask/actions/workflows/tests.yml/badge.svg)](https://github.com/aniketvishwakarma-11/WhatBytes-BackendTask/actions/workflows/tests.yml)

JWT-secured API for managing patients, doctors and patient–doctor assignments.

**Stack:** Django 5.2 LTS · DRF 3.18 · djangorestframework-simplejwt 5.5 · PostgreSQL 16 (Docker) · pytest 9

**Status:** 56 API tests passing, 97% coverage of the application code (every
view at 100%), excluding Django boilerplate and the dev-only `seed_demo` command.

## Reviewer quick check

- `Postman-Collections-Runs/` contains the exported Postman collection plus
  screenshots of the verification run — 14 assertions, 14 passed, 0 failed —
  against the API running locally on port 8001.
- Import `Healthcare Backend (Postman).postman_collection.json`, keep
  `{{baseUrl}}` at `http://127.0.0.1:8001`, and run `Login` first; it stores the
  token and every later request reuses it.
- `pytest` runs the 56-case suite; every endpoint, access rule and error code
  is documented below.

## Project layout

```
config/       settings (env-driven), root URLs, health view, JSON exception handler
accounts/     custom user (email login), register / login / refresh / me
clinic/       Patient, Doctor, PatientDoctorMapping, viewsets, seed_demo command
tests/        pytest API suite (auth, patients, doctors, mappings, health)
Postman-Collections-Runs/  exported Postman collection (v2.1) + run screenshots
docker-compose.yml
```

## Data model

```
User 1───N Patient            User 1───N Doctor
              │                              │
              └────N PatientDoctorMapping N──┘
                    unique(patient, doctor) · assigned_by · created_at
```

Access rules (deliberately stricter than the spec's silence):

| Resource | Read | Write |
|---|---|---|
| Patient | creator only — a foreign id is a **404** | creator only |
| Doctor | every authenticated user | creator only — a foreign write is a **403** |
| Mapping | only mappings of your own patients | assign only to your own patients |

Patients use 404 because the record is invisible; doctors use 403 because every
user can already see the record. Assigning a foreign patient returns the same
400 as an unknown id, so nothing about another user's records is confirmed.

## Running locally (Windows)

### Prerequisites

- Python 3.13
- Docker Desktop running (Postgres 16 container)

### 1. Install and configure

```bash
python -m venv .venv
source .venv/Scripts/activate        # PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt  # runtime only: requirements.txt
cp .env.example .env
```

Generate the two secrets and put them in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"   # SECRET_KEY
openssl rand -hex 16                                            # POSTGRES_PASSWORD
```

`DATABASE_URL` must repeat the same password:
`postgres://healthcare:<password>@127.0.0.1:5432/healthcare`.

### 2. Database

```bash
docker compose up -d --wait
```

The container writes its data to `./.pgdata` through a bind mount (on the D
drive in this checkout) and listens on `127.0.0.1:5432` only. The `pgdata`
subdirectory inside the mount is what Postgres initialises, which avoids
NTFS permission failures in `initdb`. Docker's *image* still lives in Docker's
own store on C (~250 MB for `postgres:16-alpine`); only the data lives on D.

### 3. Schema and demo data

```bash
python manage.py migrate
python manage.py seed_demo          # demo@example.com / DemoPass!2026
```

### 4. Run

```bash
python manage.py runserver 8001
curl http://127.0.0.1:8001/api/health/
# {"status":"ok","database":"ok"}
```

Port 8001 is used here because another local container already publishes
port 8000 on this machine; any free port works, just keep the Postman
`{{baseUrl}}` variable in sync.

## Environment variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django signing key (required) |
| `DEBUG` | `True` locally, `False` anywhere else |
| `ALLOWED_HOSTS` | Comma-separated host list |
| `POSTGRES_PASSWORD` | Password for the `healthcare` role, read by Compose |
| `DATABASE_URL` | Full DSN used by Django |

`.env` is gitignored; `.env.example` documents every key.

## API

All endpoints are JSON. Field errors return `{"field": ["message"]}`;
other failures return `{"detail": "..."}`; any unhandled exception is logged and
returned as a JSON 500 instead of an HTML error page.

### Auth — public

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| POST | `/api/auth/register/` | `name`, `email`, `password` | 201 + user + access + refresh | 400 duplicate email (case-insensitive) / weak password |
| POST | `/api/auth/login/` | `email`, `password` | 200 + access + refresh + user | 401, 429 |
| POST | `/api/auth/token/refresh/` | `refresh` | 200 + access | 401 |
| GET | `/api/auth/me/` | — (Bearer) | 200 profile | 401 |
| GET | `/api/health/` | — | 200, or 503 if the DB is unreachable | — |

```bash
curl -X POST http://127.0.0.1:8001/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"name":"Aniket","email":"aniket@example.com","password":"Str0ngPass!23"}'
```

Passwords pass Django's four default validators. Register and login are
throttled at 10 requests/minute per IP; access tokens last 30 minutes,
refresh tokens 7 days. Emails are matched case-insensitively end to end, so
`Aniket@Example.com` logs into the account registered as `aniket@example.com`.

### Patients — Bearer required

| Method | Path | Notes |
|---|---|---|
| POST | `/api/patients/` | owner comes from the token, never the body |
| GET | `/api/patients/` | only your patients; `?search=` on name/phone, `?ordering=`, paginated (`PAGE_SIZE=20`) |
| GET | `/api/patients/<id>/` | 404 if it is not yours |
| PUT / PATCH | `/api/patients/<id>/` | 404 if not yours |
| DELETE | `/api/patients/<id>/` | 204; 404 if not yours |

```json
{"name": "Ramesh Patil", "age": 45, "gender": "M",
 "phone": "+91 98765 43210", "address": "Mumbai",
 "medical_history": "Hypertension"}
```

`age` is 0–120, `gender` is `M`/`F`/`O`, `phone` allows digits, spaces, `-`
and an optional leading `+`.

### Doctors — Bearer required

| Method | Path | Notes |
|---|---|---|
| POST | `/api/doctors/` | you become the creator |
| GET | `/api/doctors/` | **all** doctors, as the spec requires; search/ordering/pagination |
| GET | `/api/doctors/<id>/` | any authenticated user |
| PUT / PATCH | `/api/doctors/<id>/` | creator only, otherwise 403 |
| DELETE | `/api/doctors/<id>/` | creator only, otherwise 403; **409** while the doctor still has patient assignments |

```json
{"name": "Meera Iyer", "specialization": "Cardiology",
 "email": "meera.iyer@clinic.example.com",
 "phone": "9876511111", "experience_years": 12}
```

Emails are unique case-insensitively; `experience_years` is 0–60. Responses
carry an `is_owner` boolean instead of the internal creator id, so clients can
decide whether to show edit controls without leaking user ids.

### Mappings — Bearer required

| Method | Path | Meaning |
|---|---|---|
| POST | `/api/mappings/` | `{"patient": <id>, "doctor": <id>}` — patient must be yours |
| GET | `/api/mappings/` | mappings for **your** patients only |
| GET | `/api/mappings/<patient_id>/` | doctors assigned to that patient, each with its `mapping_id` |
| DELETE | `/api/mappings/<id>/` | removes the **mapping** whose id is `<id>` |

The last two rows are the spec's one genuine trap: `GET` treats the URL
segment as a **patient id**, `DELETE` treats it as a **mapping id**. The two
namespaces can collide numerically — that is the specified contract, handled
in one view and documented here. A mapping list response looks like:

```json
{"count": 1, "results": [{"id": 7, "patient": 1, "patient_name": "Ramesh Patil",
  "doctor": 2, "doctor_name": "Meera Iyer", "created_at": "..."}]}
```

Assigning the same doctor to the same patient twice returns
400 `{"detail": ["This doctor is already assigned to this patient."]}`,
backed by a unique constraint in the database. A patient id that belongs to
someone else is rejected with the same 400 `{"patient": ["Invalid pk ..."]}`
as a nonexistent id — the request cannot be used to probe other users' records.

### Error codes used

| Code | When |
|---|---|
| 400 | validation, duplicate mapping, unknown or foreign patient/doctor |
| 401 | missing/expired/invalid token, bad credentials |
| 403 | doctor write by a non-creator |
| 404 | patient outside your scope, unknown id |
| 409 | deleting a doctor who still has patient assignments |
| 429 | auth throttle exceeded |
| 503 | health check with an unreachable database |

## Tests

```bash
pytest                                              # 56 tests, fresh test DB
pytest --reuse-db                                   # faster repeat runs
coverage run --source=accounts,clinic,config \
  --omit="*/asgi.py,*/wsgi.py,clinic/management/commands/seed_demo.py" \
  -m pytest && coverage report -m
```

The suite needs a Postgres role that can create databases; the Compose
`healthcare` role is the cluster superuser, so the default setup works.

CI runs the same suite on every push and pull request:
`.github/workflows/tests.yml` starts a Postgres 16 service container, installs
`requirements-dev.txt` and runs pytest with coverage. The badge above shows the
latest result.

Cases cover register/login/refresh/me, every CRUD verb, owner isolation for
patients and mappings, creator-only doctor writes, validation boundaries,
throttle-safe duplicate checks, duplicate-insert races (the DB constraint is
what returns the 400), the 409 on deleting a mapped doctor, probe resistance
for foreign patient ids and the JSON 500 handler.

## Postman

`Postman-Collections-Runs/Healthcare Backend (Postman).postman_collection.json`
is the collection exported from Postman (v2.1) after the run whose screenshots
sit in the same folder — 14 tests, 14 passed, 0 failed. Bearer auth is set once
at collection level as `{{access_token}}`, and `{{baseUrl}}` is
`http://127.0.0.1:8001`.

Run it top to bottom:

1. **Login** (`demo@example.com` / `DemoPass!2026`) stores `{{access_token}}`
   and `{{refresh_token}}`; **Refresh Access Token** rotates the access token.
2. **Create Patient**, **Create Doctor** and **Assign Doctor to Patient** store
   `{{patient_id}}`, `{{doctor_id}}` and `{{mapping_id}}`; the Get/Update/Delete
   requests read those ids from the variables.
3. **Delete Patient** and **Delete Doctor** are left out of a run — they would
   remove the records the mapping requests operate on, and a mapped doctor
   deliberately returns 409.

Before a rerun, change the email in **Create Doctor** and **Update Doctor**:
doctor emails are unique, so a repeat returns 400. **Register** is a one-off —
it re-registers `postman.user1@example.com` and returns 400 once that account
exists.

## Design notes

- The custom `User` (email as `USERNAME_FIELD`) exists before the first
  migration, because `AUTH_USER_MODEL` cannot be swapped afterwards.
- `created_by` and `assigned_by` are always taken from the request user —
  a `created_by` key in the body is ignored.
- DRF's `PUT` requires all required fields but keeps existing values for
  omitted optional fields (e.g. `address`); use `PATCH` for true partial updates.
- Empty data is scoped at the queryset level (`get_queryset`), not in the view
  body, so list, retrieve, update and delete all share one isolation rule.
- Uniqueness is enforced twice: serializer validation gives clean 400s, and the
  database constraint is caught in `perform_create`/`perform_update` so two
  simultaneous duplicate requests get a 400 instead of a 500.
- Mappings point at doctors with `on_delete=PROTECT`; deleting a mapped doctor
  returns 409 instead of silently deleting assignments other users rely on.
- No token blacklist app: the spec has no logout endpoint, so revocation is
  deliberately out of scope (refresh lifetime is 7 days).

## Possible next steps

- `drf-spectacular` for `/api/docs/` (a five-minute add on this layout)
- refresh-token blacklist plus a logout endpoint
- GitHub Actions running `pytest` on push, containerized app image, deploy
