"""Create the first administrator for a real (non-demo) installation."""
from getpass import getpass

from hackverse import create_app
from hackverse.auth import create_user

with create_app().app_context():
    name = input("Admin name: ").strip() or "Administrator"
    email = input("Admin email: ").strip()
    try:
        create_user(name, email, getpass("Password: "), "admin")
    except ValueError as err:
        raise SystemExit(str(err))
    print("Admin account created.")
