FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMR_DB=/data/omr.sqlite3 PORT=8080
WORKDIR /srv/omrdesk
COPY requirements-hosted.txt .
RUN pip install --no-cache-dir -r requirements-hosted.txt && \
    useradd --system --uid 10001 --create-home omrdesk && \
    mkdir -p /data && chown omrdesk /data
COPY app.py omr.py answer_list.py web.py ./
COPY static ./static
USER omrdesk
VOLUME ["/data"]
EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120 web:app"]
