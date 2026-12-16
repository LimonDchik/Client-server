import argparse
import getpass
import json
import subprocess
from urllib.parse import quote

parser = argparse.ArgumentParser()
parser.add_argument("namespace")
args = parser.parse_args()
database = input("Имя базы: ").strip()
user = input("Пользователь PostgreSQL: ").strip()
password = getpass.getpass("Пароль PostgreSQL: ")
if not all((database, user, password)):
    raise SystemExit("Заполните все три поля.")
u, p, d = (quote(value, safe="") for value in (user, password, database))
secret = {
    "apiVersion": "v1",
    "kind": "Secret",
    "metadata": {"name": "database-auth", "namespace": args.namespace},
    "stringData": {
        "database-name": database,
        "database-user": user,
        "password": password,
        "database-url": f"postgresql://{u}:{p}@postgres:5432/{d}",
    },
}
subprocess.run(["kubectl", "create", "-f", "-"], input=json.dumps(secret), text=True, check=True)
