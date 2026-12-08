from pathlib import Path
from secrets import token_urlsafe

RUNTIME = Path(__file__).resolve().parent / "runtime"
RUNTIME.mkdir(exist_ok=True)
secret_file = RUNTIME / "secret-key"
try:
    with secret_file.open("x") as handle:
        secret_file.chmod(0o600)
        handle.write(token_urlsafe(48))
except FileExistsError:
    pass

SECRET_KEY = secret_file.read_text().strip()
SQLALCHEMY_DATABASE_URI = f"sqlite:///{RUNTIME / 'superset.sqlite'}"
DATA_CACHE_CONFIG = {"CACHE_TYPE": "NullCache"}
APP_NAME = "Superset · TuBes Big Data"
