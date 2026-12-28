FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    default-libmysqlclient-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

COPY requirements/ requirements/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements/prod.txt

COPY . .

RUN mkdir -p /app/media /app/logs \
    && DJANGO_SETTINGS_MODULE=config.settings.prod \
       SECRET_KEY=collectstatic-build-placeholder \
       ALLOWED_HOSTS=localhost \
       python manage.py collectstatic --noinput

CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py seed_demo && exec gunicorn config.wsgi:application --workers 2 --bind 0.0.0.0:${PORT:-8000}"]
