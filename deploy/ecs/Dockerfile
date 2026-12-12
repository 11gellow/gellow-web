FROM m.daocloud.io/docker.io/library/python:3.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GELLOW_DATABASE_PATH=/data/gellow.sqlite3
WORKDIR /site/backend
COPY wheels /wheels
COPY requirements.txt .
RUN pip install --disable-pip-version-check --no-index --find-links=/wheels --require-hashes -r requirements.txt
COPY backend/app ./app
COPY gellow-homepage/frontend /site/gellow-homepage/frontend
USER 16551:16551
HEALTHCHECK --interval=30s --timeout=4s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health',timeout=2)"
CMD ["waitress-serve","--listen=0.0.0.0:8080","--threads=4","--call","app:create_app"]
