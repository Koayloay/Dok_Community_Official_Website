FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DOK_ENV=production DOK_INSTANCE_DIR=/data
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
VOLUME ["/data"]
EXPOSE 8000
CMD ["gunicorn", "-w", "3", "--timeout", "120", "-b", "0.0.0.0:8000", "--access-logfile", "-", "wsgi:app"]
