# FedX Express Tracker

A responsive independent courier tracking website with public tracking pages and a password-protected shipment administration dashboard.

## What works
- Public homepage and tracking-number lookup.
- Admin login (no public registration).
- Create shipments with automatically generated `FX...` tracking numbers.
- Update shipment status, location, delivery estimate and customer-facing notes.
- Customer-facing shipment detail page and event history.
- Responsive mobile layout and CSRF-protected forms.

## Important operating note
This app records shipment updates entered by an authorized administrator. It does **not** obtain GPS location or carrier scan events automatically. For true carrier-network or GPS live tracking, a separate carrier API / device integration is required.

## Run locally
1. Install Python 3.11 or newer.
2. In this folder, create a virtual environment and install dependencies:
   `python -m venv .venv`
   `source .venv/bin/activate` (Windows: `.venv\\Scripts\\activate`)
   `pip install -r requirements.txt`
3. Set environment variables before starting:
   - `SECRET_KEY`: long random secret.
   - `ADMIN_USERNAME`: your private admin username.
   - `ADMIN_PASSWORD`: a strong unique password.
   - `DATABASE_URL`: defaults to local SQLite.
4. Start with `python app.py`, then open `http://127.0.0.1:5000`.

The first run creates the database and the admin account if `ADMIN_USERNAME` and `ADMIN_PASSWORD` are set. Changing the environment password later does not automatically change an existing admin password.

## Deploy online
This is a deployable Flask app. Use a Python host such as Render, Railway, or a VPS:
- Build/install command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Set `SECRET_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` in the host's private environment settings.
- Attach a persistent disk or managed PostgreSQL database and set `DATABASE_URL`. Do not rely on an ephemeral filesystem for SQLite in production.
- Add your own domain and enable HTTPS.
- Keep admin credentials private; do not share the admin URL/password publicly.

## Brand and customer trust
This project is an independent courier tracking platform and is not affiliated with or endorsed by FedEx. Before public launch, confirm that the business name and logo are legally available and do not create confusion with another courier brand. Use accurate shipment events only.
