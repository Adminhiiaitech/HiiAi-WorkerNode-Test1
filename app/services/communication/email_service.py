import smtplib
import ssl
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.services.processing.batch_service import get_batch_notification_email, mark_email_sent

SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
FROM_EMAIL = SMTP_USERNAME


async def send_email(batch_id: str):
    """
    Send batch completion email
    """

    to_email = await get_batch_notification_email(batch_id)
    
    dashboard_link = os.getenv("DASHBOARD_URL")
    
    if not to_email:
        print(f"❌ No email found for batch {batch_id}")
        return

    subject = "Batch Processing Completed - HiiAI"

    text = f"""
                Hello,

                Your batch processing has been completed successfully.

                Batch ID: {batch_id}

                You can now view results in the dashboard.

                Regards,
                HiiAI Team
            """

    html = f"""
                <!DOCTYPE html>
                <html>
                <head>
                <meta charset="UTF-8">
                <title>Batch Completed</title>
                </head>
                <body style="margin:0; padding:0; background-color:#f4f6f8; font-family:Arial, sans-serif;">

                <div style="max-width:420px; margin:40px auto; padding:20px;">
                    
                    <!-- Card -->
                    <div style="background:#ffffff; border-radius:16px; padding:20px; box-shadow:0 4px 12px rgba(0,0,0,0.08);">
                    
                    <!-- Header -->
                    <div style="font-size:18px; font-weight:bold; margin-bottom:10px;">
                        🎉 Batch Completed
                    </div>

                    <!-- Message -->
                    <div style="font-size:14px; color:#555; margin-bottom:20px;">
                        Your resume analysis is ready. You can now view the results in your dashboard.
                    </div>

                    <!-- Batch ID Box -->
                    <div style="background:#f1f3f5; padding:12px; border-radius:8px; font-size:14px; margin-bottom:20px;">
                        <strong>Batch ID:</strong> {batch_id}
                    </div>

                    <!-- CTA Button -->
                    <a href="{dashboard_link}" 
                        style="display:block; text-align:center; background:#4CAF50; color:#ffffff; text-decoration:none; padding:12px; border-radius:8px; font-weight:bold;">
                        View Results
                    </a>

                    <!-- Footer -->
                    <div style="margin-top:20px; font-size:12px; color:#999; text-align:center;">
                        – HiiAI Team
                    </div>

                    </div>

                </div>

                </body>
                </html>
            """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = FROM_EMAIL
    msg["To"] = to_email

    msg.attach(MIMEText(text.strip(), "plain"))
    msg.attach(MIMEText(html.strip(), "html"))

    try:
        context = ssl.create_default_context()

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(msg)
            
        marked = await mark_email_sent(batch_id)

        if not marked:
            raise RuntimeError(
                f"Email was sent but email_sent could not be updated "
                f"for batch {batch_id}"
            )
        
        print(f"✅ Batch email sent for {batch_id}")

    except Exception as e:
        print(f"❌ Email failed for batch {batch_id}: {e}")
        raise
