"""Sets your own admin login. It is saved only on this computer, in ".env"."""
import re
import secrets
from getpass import getpass
from pathlib import Path

ENV = Path(__file__).resolve().parent / ".env"
WEAK = ("admin", "password", "nila", "nilea", "12345", "qwerty")


def ask_email() -> str:
    while True:
        email = input("Your admin email: ").strip().lower()
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return email
        print("  This is not a full email address. Try again.")


def problem(password: str) -> str | None:
    if len(password) < 10:
        return "Use at least 10 letters or numbers."
    if password != "".join(password.split()):
        return "Do not use spaces."
    if any(word in password.lower() for word in WEAK):
        return "This is easy to guess. Do not use admin, password, nila or 12345."
    return None


def ask_password() -> str:
    print("\nNow type a new password. You will NOT see it while typing. That is normal.")
    while True:
        password = getpass("New password: ")
        error = problem(password)
        if error:
            print(" ", error)
        elif getpass("Type it again: ") != password:
            print("  The two are different. Try again.")
        else:
            return password


def save(values: dict[str, str]) -> None:
    """Changes only these settings and keeps all other lines."""
    lines = ENV.read_text(encoding="utf-8-sig").splitlines() if ENV.exists() else []
    kept = [line for line in lines if line.split("=", 1)[0].strip() not in values]
    new = [f"{key}={value}" for key, value in values.items()]
    ENV.write_text("\n".join([*kept, *new]) + "\n", encoding="utf-8")


def main() -> None:
    email = ask_email()
    password = ask_password()
    save(
        {
            "ADMIN_EMAIL": email,
            "ADMIN_PASSWORD": password,
            # Nobody knows this one, so the demo customer account is closed.
            "CUSTOMER_PASSWORD": secrets.token_urlsafe(24),
        }
    )
    print("\nSAVED. Now stop the server and start it again.")
    print("Your admin login is:", email)


if __name__ == "__main__":
    main()