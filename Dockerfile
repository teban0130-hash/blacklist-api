FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NEW_RELIC_LOG=stderr \
    NEW_RELIC_LOG_LEVEL=info

WORKDIR /app

# Dependencias primero para aprovechar la cache de capas
COPY requirements.txt .
RUN pip install -r requirements.txt gunicorn==23.0.0

COPY application.py models.py ./

# Usuario sin privilegios
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 5000

# AUTH_TOKEN, RDS_* y NEW_RELIC_* se inyectan desde la Task Definition de ECS.
# newrelic-admin carga el agente antes que gunicorn para instrumentar Flask, SQLAlchemy y psycopg2
CMD ["newrelic-admin", "run-program", "gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "8", "application:application"]
