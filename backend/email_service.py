import os
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_EMAIL = os.getenv("SMTP_EMAIL")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
EMAIL_FROM = os.getenv("EMAIL_FROM", SMTP_EMAIL)


def enviar_email(destino, asunto, mensaje):
    if not SMTP_EMAIL or not SMTP_PASSWORD:
        print("[email_service] SMTP no configurado, no se envió el correo.")
        return

    remitente = EMAIL_FROM or SMTP_EMAIL
    msg = MIMEText(mensaje)
    msg["Subject"] = asunto
    msg["From"] = remitente
    msg["To"] = destino

    try:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
        server.starttls()
        server.login(SMTP_EMAIL, SMTP_PASSWORD)
        server.sendmail(remitente, destino, msg.as_string())
        server.quit()
    except Exception as err:
        print(f"[email_service] Error enviando correo: {err}")
