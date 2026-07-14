import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

from app.digest import fetch_recent_papers, build_digest_text, save_digest, group_by_priority

load_dotenv()


def send_email(subject: str, body: str):
    sender = os.getenv("EMAIL_SENDER")
    app_password = os.getenv("EMAIL_APP_PASSWORD")
    recipient = os.getenv("EMAIL_RECIPIENT")

    if not sender or not app_password or not recipient:
        raise ValueError("EMAIL_SENDER / EMAIL_APP_PASSWORD / EMAIL_RECIPIENT must be set.")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, app_password)
        smtp.send_message(msg)


def main():
    days = 7
    rows = fetch_recent_papers(days=days, limit=50)

    if not rows:
        print("No recent summarized papers found.")
        return

    digest_text = build_digest_text(rows, days=days)
    out_path = save_digest(digest_text)

    grouped = group_by_priority(rows)
    subject = (
        f"[Weekly CAR-T Digest] "
        f"{len(rows)} papers | High {len(grouped['High'])} | "
        f"Medium {len(grouped['Medium'])} | Low {len(grouped['Low'])}"
    )

    send_email(subject, digest_text)
    print("Email sent successfully.")
    print("Saved digest to:", out_path)


if __name__ == "__main__":
    main()
