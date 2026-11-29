"""Entrypoint de desenvolvimento local do Elos."""

import os

from dotenv import load_dotenv

from app import create_app
from app.utils.env_parser import parse_bool, parse_int

load_dotenv()

app = create_app()

host = os.environ.get("FLASK_HOST", "0.0.0.0")
port = parse_int(os.environ.get("FLASK_PORT"), 5000)
debug = parse_bool(os.environ.get("FLASK_DEBUG"), default=True)

if __name__ == "__main__":
    app.run(host=host, port=port, debug=debug)
