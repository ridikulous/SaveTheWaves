
import smtplib
import random
import string
from email.mime.text import MIMEText

def generate_verification_code(length=6):
    """Generate a random verification code"""
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

def send_email(recipient_email, subject, body):
    """Send an email using SMTP"""
    # Email account credentials
    sender_email = 'no-reply@savethewaves.us'
    sender_password = 'savedawave25'
    
    # Compose the email
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = sender_email
    msg['To'] = recipient_email
    
    # Connect to the SMTP server and send the email
    try:
        with smtplib.SMTP_SSL('mail.privateemail.com', 465) as server:
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, recipient_email, msg.as_string())
        return True
    except Exception as e:
        print(f'An error occurred: {e}')
        return False
