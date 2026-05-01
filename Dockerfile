FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md /app/
COPY spotter /app/spotter
COPY core /app/core
COPY fuel /app/fuel
COPY routing /app/routing
COPY trips /app/trips
COPY templates /app/templates
COPY static /app/static
COPY manage.py /app/manage.py

RUN pip install --upgrade pip && pip install .

EXPOSE 8000

CMD ["gunicorn", "spotter.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60"]
