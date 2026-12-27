# OMRdesk on Render

Review cropped OMR responses beside a manually entered or uploaded answer key. Checks and scans are stored in PostgreSQL. The server calculates the marks and exports results to CSV.

## Publish

1. Put the contents of this folder at the top level of a private GitHub repository. Keep `render.yaml`, `server.py` and `requirements.txt` at the root. Keep `public/` intact.
2. Open the [Render dashboard](https://dashboard.render.com/), choose **New → Blueprint**, and select the repository. Grant Render access to that repository if requested.
3. Review the two free resources and enter a private password of at least 16 characters for `OMR_ADMIN_PASSWORD` directly in Render. Keep that password out of Git and chat. Apply the Blueprint.
4. Open the web service URL and sign in as `admin`. Check the 80-question demo or choose **New exam**. Only the health endpoint is accessible without credentials.

The sample exam appears once on the first boot. The server creates its tables under a transaction lock and starts serving traffic after database setup succeeds. Existing exams are preserved on restart.

## Data and costs

The Blueprint selects Singapore and provisions one free Python service and one free PostgreSQL database. [Render's free database](https://render.com/docs/free) expires after 30 days, is limited to 1 GB and has no managed backups. Export scores before expiry. CSV files contain results only, so retain original scans and answer lists separately. For real exams, use a durable database with backups. If your workspace already has a free database, connect a separate suitable database using the manual setup below.

## Existing Postgres

For a database you already manage, create just a Python Web Service and use the build command, start command and health path in `render.yaml`. Set `DATABASE_URL` to the connection string of a dedicated PostgreSQL database and configure `OMR_ADMIN_PASSWORD`. Use the internal connection URL for a Render database in the same region. Use TLS for an external database. The service account must be able to create its tables.
