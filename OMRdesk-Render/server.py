"""Prepare the public sample without accessing the private database."""
from app import app, admin_enabled, sample

sample()
if not admin_enabled():
    app.logger.warning("Admin disabled. Configure DATABASE_URL and a 16+ character OMR_ADMIN_PASSWORD.")
