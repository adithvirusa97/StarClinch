# Notification System

A Django and React notification administration project. The backend currently includes notification models and a health endpoint.

## Run with Docker

From the repository root

```bash
docker compose up --build
```

If port 8000 is busy, run `BACKEND_PORT=8001 docker compose up --build` and use port 8001 in the URLs below.

Visit http://127.0.0.1:8000/api/health/ to check the API. The development container applies migrations on startup. SQLite data persists in the `django_data` volume.

```bash
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py test
docker compose down
```

The Django admin is at http://127.0.0.1:8000/admin/. This Compose setup is for local development. Stopping the containers preserves the database volume.

## Run without Docker

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python backend/manage.py migrate
python backend/manage.py runserver
```

## Tests

```bash
cd backend
python manage.py test
```

Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, and `DJANGO_ALLOWED_HOSTS` for a deployed environment. Never commit credentials.

## Admin API

Create a staff account with `python manage.py createsuperuser` inside `backend`, or use the Docker command above. Log in with a JSON POST to `/api/auth/login/` containing `username` and `password`. Include the returned token in the `Authorization: Token <token>` header.

| Endpoint | Methods |
| --- | --- |
| `/api/auth/me/` | GET |
| `/api/auth/logout/` | POST |
| `/api/triggers/` | GET, POST |
| `/api/triggers/<id>/` | GET, PUT, PATCH, DELETE |
| `/api/templates/` | GET, POST |
| `/api/templates/<id>/` | GET, PUT, PATCH, DELETE |

Trigger and template management requires a staff account. Template channels are `whatsapp`, `email`, and `web_push`. Use placeholders such as `{{name}}` with a matching `variable_mapping` such as `{"name": "username"}`. Supported sources are `username`, `email`, `phone`, and `trigger_name`.

Rebuild the image after dependency changes with `docker compose up --build`.
