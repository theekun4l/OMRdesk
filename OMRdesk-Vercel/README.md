# OMRdesk on Vercel

Use this directory as the repository root. It contains the web app, public assets and a synthetic 80-question demo. It does not need a local database, a Dockerfile or a build command.

1. Import the private GitHub repository into Vercel as a Flask project. Set the project root to this directory.
2. Use a dedicated PostgreSQL database for OMRdesk. Connect a Postgres integration in Vercel or set the pooled connection string in the server environment as `DATABASE_URL`. Use TLS. The app also accepts `POSTGRES_URL`. The first authenticated API request creates tables and seeds the demo.
3. In project environment variables, set `OMR_ADMIN_PASSWORD` to a strong private password of at least 16 characters. Keep both variables out of Git and chat. Scope live database credentials to Production. Redeploy after changing environment variables.
4. Sign in to the HTTPS deployment as `admin`. Verify that the 80-question example opens, change a mark and refresh. Try **New exam** for a separate key.

Access to sheets and results requires the password. Templates, demo images and frontend code are public. New scans and scores persist in Postgres. Each file in a batch is sent separately. The browser compresses larger scans before sending them. Use a key list under 4 MB.

Local smoke test with Python 3.12 and a dedicated test database

```
python -m pip install -r requirements.txt
python -m flask --app app run
```

The server returns a setup message while the required environment variables are missing.
