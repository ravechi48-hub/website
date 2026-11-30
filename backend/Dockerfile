FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Throwaway key: collectstatic needs settings to load, and it is not kept
RUN SECRET_KEY=build-only python manage.py collectstatic --noinput

RUN useradd --create-home app && chown -R app /app
USER app

CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn ravechi_backend.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 2 --threads 4 --access-logfile -"]
