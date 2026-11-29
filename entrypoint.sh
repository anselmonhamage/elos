#!/bin/sh

set -e

if [ ! -d "migrations" ]; then
    echo "==> Pasta 'migrations' não encontrada. Inicializando migrações..."
    flask db init
    flask db migrate -m "Initial Elos schema"
fi

echo "==> Aplicando migrações de base de dados (flask db upgrade)..."
flask db upgrade

echo "==> Garantindo papéis e administrador inicial (flask init-db)..."
flask init-db

echo "==> Iniciando servidor Gunicorn (Self-Hosted)..."
exec gunicorn --config gunicorn.conf.py wsgi:app
