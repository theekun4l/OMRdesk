# OMRdesk on Render

Open `/` to review the bundled 80-question OMR sheet without signing in. Practice adjusting crops, checking responses, setting marks and exporting CSV results. Use sample data only.

Each browser gets a temporary SQLite database through `/demo/api/`. A secure, HTTP-only cookie identifies that workspace. It expires after 30 idle minutes by default (`OMR_DEMO_IDLE_MINUTES`). The server discards inactive databases on subsequent demo requests. Each database holds up to 16 MiB. A new visitor can displace the least recently used idle workspace when all 64 slots are occupied.

The demo supports 2,000 questions per exam. Answer list requests can contain up to 512 KiB including form data. Workbooks can expand to 2 MiB. The browser compresses large scans before upload.

For real exams, select **Admin sign in** or open `/admin` over HTTPS. Enter the existing Render admin password. Only signed-in admins can use `/api/` and access PostgreSQL. Sign out when finished. Admin sessions last up to four hours. Keep one Gunicorn worker as configured. Worker restarts clear demo workspaces and sign admins out.

## Publish

1. Keep this directory and its assets together under `OMRdesk-Render/` in the GitHub repository.
2. For a new service, open the [Render dashboard](https://dashboard.render.com/), choose **New → Blueprint**, select the repository and set the Blueprint path to `OMRdesk-Render/render.yaml`.
3. Review the two free resources and enter a private password of at least 16 characters for `OMR_ADMIN_PASSWORD` directly in Render. Keep that password out of Git and chat. Apply the Blueprint.
4. For updates to an existing service, deploy the latest commit manually. Verify the public demo, then sign in to check private access.

The public demo and `/healthz` work independently of PostgreSQL. Missing database configuration or a missing or short password disables admin access. The first authenticated API request initializes the database under a transaction lock and adds a sample only if there are no exams. Existing records are preserved.

## Data and costs

The Blueprint selects Singapore and provisions one free Python service and one free PostgreSQL database. [Render's free database](https://render.com/docs/free) expires after 30 days, is limited to 1 GB and has no managed backups. Export scores before expiry. CSV files contain results only, so retain original scans and answer lists separately. For real exams, use a durable database with backups. If your workspace already has a free database, connect a separate suitable database using the manual setup below.

## Existing Postgres

For a database you already manage, create just a Python Web Service and use the build command, start command and health path in `render.yaml`. Set `DATABASE_URL` to the connection string of a dedicated PostgreSQL database and configure `OMR_ADMIN_PASSWORD`. Use the internal connection URL for a Render database in the same region. Use TLS for an external database. The service account must be able to create its tables.
