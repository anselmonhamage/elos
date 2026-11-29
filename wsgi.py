"""Entrypoint WSGI para produção self-hosted (Gunicorn)."""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run()
