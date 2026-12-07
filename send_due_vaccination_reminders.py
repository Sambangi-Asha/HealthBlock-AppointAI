"""Send due vaccination reminder emails. Run this script once daily (Task Scheduler/cron)."""
import os
import smtplib
import ssl
from html import escape
from datetime import date, datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import pymysql
from dotenv import load_dotenv

load_dotenv()

def parse_date(value):
    value = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None

def main():
    required = ["EMAIL_USER", "EMAIL_PASSWORD"]
    if any(not os.getenv(key) for key in required):
        raise SystemExit("Configure EMAIL_USER and EMAIL_PASSWORD in .env first.")

    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DB", "healthcare"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT r.id, r.vaccine_name, r.reminder_date, u.name, u.email
                FROM vaccination_reminders r
                JOIN users u ON u.id = r.user_id
                WHERE r.email_reminder_sent = 0
            """)
            rows = cur.fetchall()

        today = date.today()
        sent = 0
        for row in rows:
            due = parse_date(row["reminder_date"])
            if due != today:
                continue

            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"Vaccination reminder due today: {row['vaccine_name']}"
            msg["From"] = os.environ["EMAIL_USER"]
            msg["To"] = row["email"]
            html = f"""
            <html><body style="font-family:Arial,sans-serif;color:#333">
              <h2 style="color:#2878b8">Vaccination Reminder</h2>
              <p>Dear {escape(str(row['name']))},</p>
              <p>This is a reminder that your <b>{escape(str(row['vaccine_name']))}</b> is scheduled for today ({escape(str(row['reminder_date']))}).</p>
              <p>Please follow your healthcare provider's advice and contact your clinic if you need to reschedule.</p>
              <p>HealthBlock Team</p>
            </body></html>"""
            msg.attach(MIMEText(html, "html"))
            with smtplib.SMTP(os.getenv("EMAIL_SERVER", "smtp.gmail.com"),
                              int(os.getenv("EMAIL_PORT", "587")), timeout=20) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(os.environ["EMAIL_USER"], os.environ["EMAIL_PASSWORD"])
                server.send_message(msg)

            with conn.cursor() as cur:
                cur.execute("UPDATE vaccination_reminders SET email_reminder_sent=1 WHERE id=%s", (row["id"],))
            conn.commit()
            sent += 1
        print(f"Due vaccination reminder emails sent: {sent}")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
