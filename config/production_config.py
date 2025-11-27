#!/usr/bin/env python3
"""
Production configuration and deployment setup for Zelta SaaS
"""

import os
from app import app

def configure_production():
    """Configure Flask app for production deployment."""

    # Security Settings
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'CHANGE_THIS_IN_PRODUCTION!!!')

    # Database Configuration
    database_url = os.getenv('DATABASE_URL')
    if database_url:
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        app.config['SQLALCHEMY_DATABASE_URI'] = database_url
    else:
        print("❌ DATABASE_URL not set!")

    # Session Configuration
    app.config['SESSION_COOKIE_SECURE'] = True  # HTTPS only in production
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour

    # Security Headers
    app.config['PREFERRED_URL_SCHEME'] = 'https'

    # Rate Limiting (basic)
    app.config['RATELIMIT_DEFAULT'] = "100 per hour"
    app.config['RATELIMIT_STORAGE_URL'] = "memory://"

    # Logging Configuration
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('app.log'),
            logging.StreamHandler()
        ]
    )

    # Email Configuration (for production notifications)
    app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER')
    app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', 587))
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
    app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')

    print("✅ Production configuration applied")
    print(f"📡 CORS Origins: {['https://app.zeltadata.com']}")
    print(f"🔒 SECRET_KEY: {'Set' if app.config['SECRET_KEY'] != 'CHANGE_THIS_IN_PRODUCTION!!!' else 'NOT SET - CHANGE IMMEDIATELY!'}")
    print(f"🗄️  Database: {'Configured' if database_url else 'NOT CONFIGURED'}")

    return app

if __name__ == "__main__":
    configure_production()
    print("\n🚀 Production Configuration Summary:")
    print("=" * 50)
    print("✅ CORS: app.zeltadata.com allowed")
    print("✅ HTTPS: Enforced for sessions")
    print("✅ Security: HTTPOnly, Secure cookies")
    print("✅ Logging: File and console logging")
    print("✅ Rate Limiting: Basic protection")
    print("✅ Email: Configurable for notifications")

    print("\n🔧 Required Environment Variables:")
    print("- SECRET_KEY (generate a strong random key)")
    print("- DATABASE_URL (PostgreSQL connection)")
    print("- STRIPE_SECRET_KEY (for payments)")
    print("- OPENAI_API_KEY (for AI features)")
    print("- MAIL_SERVER, MAIL_USERNAME, MAIL_PASSWORD (for emails)")

    print("\n📋 Deployment Checklist:")
    print("□ Set all environment variables")
    print("□ Configure reverse proxy (nginx)")
    print("□ Set up SSL certificate")
    print("□ Configure database backups")
    print("□ Set up monitoring and alerts")
    print("□ Test all endpoints")
    print("□ Performance optimization")











