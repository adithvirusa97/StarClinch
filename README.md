# Notification System

A Django and React notification administration project. The backend foundation is the first step.

## Local backend setup

From the repository root

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python backend/manage.py migrate
python backend/manage.py runserver
```

Visit http://127.0.0.1:8000/api/health/ to check the API.

## Tests

```bash
python backend/manage.py test
```

Local development uses SQLite. Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, and `DJANGO_ALLOWED_HOSTS` for a deployed environment. Never commit credentials.
