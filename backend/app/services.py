import smtplib
from email.message import EmailMessage
from pathlib import Path
from .config import settings

def send_verification_email(email: str, token: str) -> None:
    link = f"{settings.public_base_url.rstrip('/')}/?verify={token}"
    if not settings.smtp_host:
        if settings.app_env == "development":
            print(f"[DEV ONLY] Verify {email}: {link}")
            return
        raise RuntimeError("SMTP is required to send verification emails.")
    msg = EmailMessage()
    msg["Subject"] = "Verify your AB DEV APP STORE account"
    msg["From"] = settings.smtp_from
    msg["To"] = email
    msg.set_content(f"Welcome! Verify your email using this link:\n{link}")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
        if settings.smtp_tls:
            server.starttls()
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(msg)

def clamav_scan(path: Path) -> str:
    if not settings.clamav_host:
        return "manual_review"
    try:
        import socket
        with socket.create_connection((settings.clamav_host, settings.clamav_port), timeout=8) as sock:
            sock.sendall(b"zINSTREAM\\0")
            with path.open("rb") as handle:
                while chunk := handle.read(1024 * 1024):
                    sock.sendall(len(chunk).to_bytes(4, "big") + chunk)
            sock.sendall((0).to_bytes(4, "big"))
            result = sock.recv(4096).decode("utf-8", "replace")
        return "clean" if "OK" in result else "infected"
    except Exception:
        return "scan_error"
