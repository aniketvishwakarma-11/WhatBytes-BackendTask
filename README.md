# Healthcare Backend — Django REST Framework + PostgreSQL

JWT-secured API for managing patients, doctors and patient–doctor assignments.

**Stack:** Django 5.2 LTS · DRF 3.18 · djangorestframework-simplejwt 5.5 · PostgreSQL 16 (Docker) · pytest 9

**Status:** 46 API tests passing, 96% line coverage, every view at 100%.

## Project layout

```
config/       settings (env-driven), root URLs, health view, JSON exception handler
accounts/     custom user (email login), register / login / refresh / me
clinic/       Patient, Doctor, PatientDoctorMapping, viewsets, seed_demo command
tests/        pytest API suite (auth, patients, doctors, mappings, health)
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
user can already see the record. Neither ever confirms another user's *patient* exists.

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
refresh tokens 7 days.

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
| DELETE | `/api/doctors/<id>/` | creator only, otherwise 403 |

```json
{"name": "Meera Iyer", "specialization": "Cardiology",
 "email": "meera.iyer@clinic.example.com",
 "phone": "9876511111", "experience_years": 12}
```

Emails are unique case-insensitively; `experience_years` is 0–60.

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
backed by a unique constraint in the database.

### Error codes used

| Code | When |
|---|---|
| 400 | validation, duplicate mapping, unknown doctor |
| 401 | missing/expired/invalid token, bad credentials |
| 403 | doctor write by a non-creator |
| 404 | patient outside your scope, unknown id |
| 429 | auth throttle exceeded |
| 503 | health check with an unreachable database |

## Tests

```bash
pytest                                              # 46 tests, fresh test DB
pytest --reuse-db                                   # faster repeat runs
coverage run -m pytest && coverage report -m
```

The suite needs a Postgres role that can create databases; the Compose
`healthcare` role is the cluster superuser, so the default setup works.

Cases cover register/login/refresh/me, every CRUD verb, owner isolation for
patients and mappings, creator-only doctor writes, validation boundaries,
throttle-safe duplicate checks and the JSON 500 handler.

## Postman

Import `Healthcare.postman_collection.json`, keep `{{baseUrl}}` at
`http://127.0.0.1:8001`, then run **Auth → Login** first: its test script stores
`{{access_token}}` / `{{refresh_token}}`. The create requests store
`{{patient_id}}`, `{{doctor_id}}` and `{{mapping_id}}` automatically, so the
rest of the collection runs top to bottom.

## Design notes

- The custom `User` (email as `USERNAME_FIELD`) exists before the first
  migration, because `AUTH_USER_MODEL` cannot be swapped afterwards.
- `created_by` and `assigned_by` are always taken from the request user —
  a `created_by` key in the body is ignored.
- DRF's `PUT` requires all required fields but keeps existing values for
  omitted optional fields (e.g. `address`); use `PATCH` for true partial updates.
- Empty data is scoped at the queryset level (`get_queryset`), not in the view
  body, so list, retrieve, update and delete all share one isolation rule.
- No token blacklist app: the spec has no logout endpoint, so revocation is
  deliberately out of scope (refresh lifetime is 7 days).

## Possible next steps

- `drf-spectacular` for `/api/docs/` (a five-minute add on this layout)
- refresh-token blacklist plus a logout endpoint
- GitHub Actions running `pytest` on push, containerized app image, deploy
