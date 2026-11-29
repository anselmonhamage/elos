"""Configuração do Gunicorn para implantação self-hosted do Elos."""

import os

bind = f"0.0.0.0:{os.environ.get('FLASK_PORT', '8000')}"
workers = int(os.environ.get("GUNICORN_WORKERS", 2))
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", 4))
timeout = int(os.environ.get("GUNICORN_TIMEOUT", 120))
keepalive = 5
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("LOG_LEVEL", "info")
preload_app = True
graceful_timeout = 60
max_requests = 1000
max_requests_jitter = 50
