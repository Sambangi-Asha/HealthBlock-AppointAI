import os
import smtplib
import ssl
from dotenv import load_dotenv
from email.mime.text import MIMEText

load_dotenv()

EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")

# Enter your own email address to receive the test
RECEIVER_EMAIL = "YOUR_PERSONAL_EMAIL@gmail.com"

msg = MIMEText(
    "Hello! This is a test email from HealthBlock Appoint."
)

msg["Subject"] = "HealthBlock Appoint - Email Test"
msg["From"] = EMAIL_USER
msg["To"] = RECEIVER_EMAIL

try:
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
        server.ehlo()
        server.starttls(context=ssl.create_default_context())
        server.ehlo()
        server.login(EMAIL_USER, EMAIL_PASSWORD)
        server.send_message(msg)

    print("Test email sent successfully!")

except Exception as e:
    print(f"Email failed: {type(e).__name__}: {e}")