import os
import smtplib
import imaplib
import email
import secrets
import hashlib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from flask import current_app
import imap_tools
from models import db, EmailVerificationToken, User
from affiliate_tracking import link_user_to_affiliate


class EmailVerificationService:
    """Service for handling email verification with IMAP checking."""

    def __init__(self):
        self.smtp_server = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
        self.smtp_port = int(os.getenv('MAIL_PORT', '587'))
        self.smtp_username = os.getenv('MAIL_USERNAME')
        self.smtp_password = os.getenv('MAIL_PASSWORD')

        # IMAP settings for verification checking
        self.imap_server = os.getenv('IMAP_SERVER', 'imap.gmail.com')
        self.imap_port = int(os.getenv('IMAP_PORT', '993'))
        self.imap_username = os.getenv('IMAP_USERNAME', self.smtp_username)
        self.imap_password = os.getenv('IMAP_PASSWORD', self.smtp_password)

        # Email verification settings
        self.verification_expiry_hours = int(os.getenv('VERIFICATION_EXPIRY_HOURS', '24'))
        self.max_verification_attempts = int(os.getenv('MAX_VERIFICATION_ATTEMPTS', '5'))

    def generate_verification_token(self):
        """Generate a 6-digit verification code."""
        import random
        return ''.join([str(random.randint(0, 9)) for _ in range(6)])

    def send_verification_email(self, email_address, username, verification_token):
        """Send verification email to user."""
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = 'Verify Your Ciegle Account'
            msg['From'] = self.smtp_username
            msg['To'] = email_address

            # HTML content
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Verify Your Account</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f5f5f5; }}
                    .container {{ max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }}
                    .header {{ text-align: center; margin-bottom: 30px; }}
                    .logo {{ font-size: 24px; font-weight: bold; color: #2563eb; }}
                    .content {{ line-height: 1.6; color: #374151; }}
                    .button {{ display: inline-block; background-color: #2563eb; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; margin: 20px 0; }}
                    .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #e5e7eb; font-size: 12px; color: #6b7280; }}
                    .token {{ background-color: #f3f4f6; padding: 10px; border-radius: 4px; font-family: monospace; margin: 10px 0; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <div class="logo">Ciegle</div>
                        <h1>Verify Your Account</h1>
                    </div>

                    <div class="content">
                        <p>Hi {username},</p>

                        <p>Welcome to Ciegle! To complete your registration and start analyzing SaaS companies, please verify your email address.</p>

                        <p><strong>Your 6-digit verification code:</strong></p>
                        <div class="token" style="font-size: 24px; font-weight: bold; letter-spacing: 4px;">{verification_token}</div>

                        <p>Enter this code on the verification page to complete your registration.</p>

                        <p>This verification code will expire in {self.verification_expiry_hours} hours.</p>

                        <p>If you didn't create an account with Ciegle, you can safely ignore this email.</p>
                    </div>

                    <div class="footer">
                        <p>This email was sent by Ciegle. If you have any questions, please contact our support team.</p>
                    </div>
                </div>
            </body>
            </html>
            """

            # Plain text content as fallback
            text = f"""
            Hi {username},

            Welcome to Ciegle! To complete your registration, please verify your email address.

            Your 6-digit verification code: {verification_token}

            Enter this code on the verification page to complete your registration.

            This verification code will expire in {self.verification_expiry_hours} hours.

            If you didn't create an account with Ciegle, you can safely ignore this email.
            """

            # Attach parts
            part1 = MIMEText(text, 'plain')
            part2 = MIMEText(html, 'html')
            msg.attach(part1)
            msg.attach(part2)

            # Send email using SSL (required for Zoho on port 465)
            server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port)
            server.login(self.smtp_username, self.smtp_password)
            server.sendmail(self.smtp_username, email_address, msg.as_string())
            server.quit()

            current_app.logger.info(f"Verification email sent to {email_address}")
            return True, "Verification email sent successfully"

        except Exception as e:
            current_app.logger.error(f"Failed to send verification email to {email_address}: {e}")
            return False, f"Failed to send email: {str(e)}"

    def create_verification_token(self, username, email, password_hash, salt, utm_params=None, google_data=None):
        """Create a verification token entry in the database."""
        try:
            # Generate token
            verification_token = self.generate_verification_token()
            expires_at = datetime.utcnow() + timedelta(hours=self.verification_expiry_hours)

            # Create verification token record
            token_record = EmailVerificationToken(
                email=email,
                username=username,
                password_hash=password_hash,
                salt=salt,
                verification_token=verification_token,
                token_expires_at=expires_at
            )

            # Add Google OAuth data if provided
            if google_data:
                token_record.google_id = google_data.get('google_id')
                token_record.google_picture = google_data.get('picture')
                token_record.auth_provider = 'google'

            # Add UTM parameters if provided
            if utm_params:
                token_record.utm_source = utm_params.get('utm_source')
                token_record.utm_medium = utm_params.get('utm_medium')
                token_record.utm_campaign = utm_params.get('utm_campaign')
                token_record.utm_content = utm_params.get('utm_content')
                token_record.referral_code = utm_params.get('referral_code')

            db.session.add(token_record)
            db.session.commit()

            current_app.logger.info(f"Created verification token for {email}")
            return token_record, verification_token

        except Exception as e:
            current_app.logger.error(f"Failed to create verification token for {email}: {e}")
            db.session.rollback()
            return None, f"Failed to create verification token: {str(e)}"

    def verify_email_token(self, token):
        """Verify email using token and create user account."""
        try:
            # Find token
            token_record = EmailVerificationToken.query.filter_by(verification_token=token).first()

            if not token_record:
                return False, "Invalid verification token"

            if token_record.is_expired():
                return False, "Verification token has expired"

            if token_record.attempts >= self.max_verification_attempts:
                return False, "Too many verification attempts"

            # Increment attempts
            token_record.increment_attempts()

            # Check if user already exists
            existing_user = User.query.filter_by(email=token_record.email).first()
            if existing_user:
                return False, "Email already registered"

            # Create user account
            user = User(
                username=token_record.username,
                email=token_record.email,
                password_hash=token_record.password_hash,
                salt=token_record.salt,
                google_id=token_record.google_id,
                google_picture=token_record.google_picture,
                auth_provider=token_record.auth_provider,
                email_verified=True
            )

            # Add UTM tracking if available
            if token_record.utm_source:
                user.utm_source = token_record.utm_source
                user.utm_medium = token_record.utm_medium
                user.utm_campaign = token_record.utm_campaign
                user.utm_content = token_record.utm_content
                user.referral_code = token_record.referral_code

                # Link to affiliate if referral code provided
                utm_params = {
                    'utm_source': token_record.utm_source,
                    'utm_medium': token_record.utm_medium,
                    'utm_campaign': token_record.utm_campaign,
                    'utm_content': token_record.utm_content,
                    'referral_code': token_record.referral_code
                }
                link_user_to_affiliate(user, utm_params)

            db.session.add(user)
            db.session.delete(token_record)  # Remove used token
            db.session.commit()

            current_app.logger.info(f"Email verified and account created for {user.email}")
            return True, {
                'user': user.to_dict(),
                'message': 'Email verified successfully. Account created.'
            }

        except Exception as e:
            current_app.logger.error(f"Failed to verify email token: {e}")
            db.session.rollback()
            return False, f"Verification failed: {str(e)}"

    def resend_verification_email(self, email):
        """Resend verification email for an existing unverified token."""
        try:
            # Find existing token
            token_record = EmailVerificationToken.query.filter_by(email=email).first()

            if not token_record:
                return False, "No verification request found for this email"

            if token_record.is_expired():
                # Generate new token
                verification_token = self.generate_verification_token()
                token_record.verification_token = verification_token
                token_record.token_expires_at = datetime.utcnow() + timedelta(hours=self.verification_expiry_hours)
                token_record.attempts = 0  # Reset attempts
                db.session.commit()
            else:
                verification_token = token_record.verification_token

            # Send email
            success, message = self.send_verification_email(email, token_record.username, verification_token)

            if success:
                current_app.logger.info(f"Verification email resent to {email}")
                return True, "Verification email sent successfully"
            else:
                return False, message

        except Exception as e:
            current_app.logger.error(f"Failed to resend verification email to {email}: {e}")
            return False, f"Failed to resend email: {str(e)}"

    def check_email_verification_via_imap(self, email_address, expected_token):
        """
        Check if verification email was received and processed via IMAP.
        This is useful for automated testing or when users reply to verification emails.
        """
        try:
            # Connect to IMAP server
            with imap_tools.MailBox(self.imap_server).login(self.imap_username, self.imap_password) as mailbox:
                # Search for emails from our verification system
                messages = mailbox.fetch(
                    imap_tools.AND(from_=self.smtp_username, to=email_address),
                    limit=10,
                    reverse=True
                )

                for msg in messages:
                    # Check if this email contains our verification token
                    if expected_token in msg.text or expected_token in msg.html:
                        # Check if user replied or if this is the verification email
                        if 'verify' in msg.subject.lower() or 'verification' in msg.subject.lower():
                            current_app.logger.info(f"Found verification email for {email_address}")
                            return True, "Verification email found in inbox"

                return False, "Verification email not found in recent messages"

        except Exception as e:
            current_app.logger.error(f"IMAP check failed for {email_address}: {e}")
            return False, f"IMAP check failed: {str(e)}"

    def cleanup_expired_tokens(self):
        """Clean up expired verification tokens."""
        try:
            expired_tokens = EmailVerificationToken.query.filter(
                EmailVerificationToken.token_expires_at < datetime.utcnow()
            ).all()

            count = len(expired_tokens)
            for token in expired_tokens:
                db.session.delete(token)

            db.session.commit()
            current_app.logger.info(f"Cleaned up {count} expired verification tokens")
            return count

        except Exception as e:
            current_app.logger.error(f"Failed to cleanup expired tokens: {e}")
            return 0


# Global service instance
email_service = EmailVerificationService()
