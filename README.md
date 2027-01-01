# Notification System

A Django and React notification administration project with authenticated workspaces and channel delivery integrations.

## Live assessment demo

- Frontend and notification admin: https://star-clinch-zeta.vercel.app/
- Backend: https://signaldesk-api-cabo.onrender.com/api/health/

Sign in with a staff account, then open **Notification settings**. Login and Logout are wired to website events. Each row has WhatsApp, Email and Web Push templates. Use **Account settings** to save the demo user's email and phone and link their browser. Create a local administrator with `python manage.py createsuperuser` from `backend`.

The deployed email provider is Brevo. Set `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY` and `BREVO_FROM_EMAIL` to the verified sender on the backend. The README's Postmark settings remain available for local alternatives.

## Run with Docker

From the repository root

```bash
docker compose up --build
```

If port 8000 is busy, run `BACKEND_PORT=8001 docker compose up --build` and use port 8001 in the URLs below.

Open http://127.0.0.1:5173 for the React console. Visit http://127.0.0.1:8000/api/health/ to check the API. The backend applies migrations on startup. SQLite data persists in the `django_data` volume. Use the superuser command below to create an administrator.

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

## Frontend development without Docker

With the backend running on port 8000, run

```bash
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies `/api` to the backend. Set `VITE_API_PROXY_TARGET` to change the development target. For a deployed frontend, set `VITE_API_BASE_URL` to the backend API URL including `/api`, and set the backend's `CORS_ALLOWED_ORIGINS` to the frontend origin.

Build the static frontend with `npm run build` in `frontend`. The output is in `frontend/dist`.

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

## Delivery providers

Copy `.env.example` to `.env` and fill in your sandbox/free-tier credentials. Compose passes them to Django. For a non-Docker run, export the same variables in your shell before starting Django.

- WhatsApp requires a test phone number ID, temporary access token and WhatsApp Business Account ID (`WHATSAPP_BUSINESS_ACCOUNT_ID`). Publish and sync the template through the admin API. Body placeholders map to positional parameters in first-appearance order.
- Postmark requires a server token and verified sender email.
- OneSignal requires a web app ID, REST API key and the recipient's browser subscription ID.

Send a test with `POST /api/templates/<id>/test-send/` as staff. Supply the channel's recipient in JSON, for example `{"email":"you@example.com"}`, `{"phone":"+15551234567"}`, or `{"push_subscription_id":"<uuid>"}`. An optional `username` supplies the name for placeholders. Test sends work even when the template is disabled. An accepted response means the provider accepted the request; it does not confirm receipt.

Provider references: [Meta](https://www.postman.com/meta/whatsapp-business-platform/request/o65u5m5/send-message-template-text), [Postmark](https://www.postmarkapp.com/developer/api/email-api), [OneSignal](https://documentation.onesignal.com/reference/create-message).

## Website events

Login and logout now send each enabled template for the corresponding trigger. Provider failures are recorded and do not reject the login or logout. Delivery currently runs synchronously during the request.

| Endpoint | Methods | Purpose |
| --- | --- | --- |
| `/api/auth/register/` | POST | Create a regular user with username, email and password |
| `/api/auth/profile/` | GET, PATCH | Read or update the signed-in user's email, phone and browser subscription ID |

Use an E.164 phone number such as `+15551234567` and a OneSignal subscription UUID. A user needs the relevant contact information for each enabled channel. To connect another website event, call `fire_trigger("<slug>", user)` from `alerts.events` where that event occurs.

## WhatsApp template approval

Create a WhatsApp template with a body and optional named placeholders, leaving the subject blank. Set `whatsapp_language` to a Meta language code such as `en_US`.

- `POST /api/templates/<id>/publish-whatsapp/` submits a utility text template to Meta.
- `POST /api/templates/<id>/sync-whatsapp/` refreshes its approval status.
- Once `whatsapp_status` is `APPROVED`, use test send or enable the template.

Editing the body, mapping, language or channel resets the local publication state. Publishing again creates a new Meta template version. Older remote templates remain in the Meta account. Meta may reject templates or require additional account permissions.

## Notification settings in the console

Sign in as staff and open **Notification settings**. Add a trigger or create a template in a channel cell. Edit its message and select a source for each placeholder. Use the cell checkbox to enable or disable delivery.

For WhatsApp, save the template, select **Publish**, then **Sync** until Meta approves it. Enable the channel after approval. **Test** opens a recipient form for each channel. Test sends require the provider credentials and a valid recipient.

## Browser push and contact settings

1. Configure a OneSignal **Web Push** app for your frontend origin. For local testing, use `http://localhost:5173` and enable localhost testing in OneSignal. Deployed sites need HTTPS.
2. Set `ONESIGNAL_APP_ID` and `ONESIGNAL_REST_API_KEY` in the root `.env` for Compose, then rebuild with `docker compose up --build`. For a standalone Vite build, set `VITE_ONESIGNAL_APP_ID` to the public app ID before building. Keep the REST API key on the backend only.
3. Sign in, open **Account settings**, save your email and WhatsApp phone, then select **Enable & link browser** and allow notifications.
4. In **Notification settings**, create and enable a Web Push template. Use **Test** with the subscription ID from OneSignal, or sign in again to fire the Login trigger after linking.

The service worker is served at `/OneSignalSDKWorker.js`. Each account stores one browser subscription. Unlink the account before sharing the browser with another user. Unlinking removes the backend association; browser permission remains controlled by the browser.

## Deploy

The repository includes a Render Blueprint in `render.yaml` and a Vercel configuration in `frontend/vercel.json`.

1. Push the repository to GitHub. In Render, create a Blueprint from the repository. Review plan availability and costs before applying it. The Blueprint defines a Django web service and PostgreSQL database.
2. Set `CORS_ALLOWED_ORIGINS` to your Vercel frontend origin, including `https://`. Set the sandbox provider credentials and all three `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, and `DJANGO_SUPERUSER_PASSWORD` values. The startup command creates the admin if absent. Remove all three superuser variables after the first successful deployment.
3. In Vercel, import the repository with **Root Directory** set to `frontend`. Set `VITE_API_BASE_URL` to the Render URL followed by `/api` and `VITE_ONESIGNAL_APP_ID` to the public OneSignal app ID. Deploy and update the Render CORS origin to the final frontend URL if necessary.
4. Configure OneSignal for the deployed HTTPS origin and verify the service worker is available at `/OneSignalSDKWorker.js`. Test each provider with a permitted sandbox recipient.
5. Check `https://<render-host>/api/health/` and sign in at the Vercel URL. Once HTTPS is confirmed, you can set `DJANGO_HSTS_SECONDS=3600` and increase it after verifying the deployment. HSTS is disabled by default to allow a staged rollout.

Render runs migrations at startup. Production requires `DATABASE_URL` and a non-default Django secret. Keep provider tokens in Render environment variables and never in Vercel's public `VITE_` variables.

See [the assessment demo checklist](docs/assessment-demo.md) for the final manual walkthrough. Deployment and actual message receipt require your accounts.

## Brevo free-tier email

To use Brevo instead of Postmark, verify a sender in Brevo and set
`EMAIL_PROVIDER=brevo`, `BREVO_API_KEY`, and `BREVO_FROM_EMAIL` on the backend.
The sender address must match the verified sender. Keep the API key out of
frontend variables and Git. Brevo's transactional endpoint is documented in
the [Brevo API reference](https://developers.brevo.com/reference/send-transac-email).
Postmark sandbox servers do not deliver to inboxes, so Brevo's free plan is
useful for an inbox-based assessment demonstration.
