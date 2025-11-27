# Zelta - SaaS Analytics Platform (Backend)

A Flask-based backend API for analyzing SaaS companies and providing business intelligence insights.

## ⚠️ Important Notice

This is a backend API service. It requires proper configuration and should not be run with production credentials in a public environment.

## 🚀 Features

- **SaaS Company Analysis**: Analyze websites to extract business metrics and insights
- **User Authentication**: Secure authentication with session management and Google OAuth
- **Subscription Management**: Stripe integration for payment processing
- **Email Verification**: User email verification system
- **Affiliate Tracking**: Built-in affiliate tracking system
- **Geographic Pricing**: Location-based discount system
- **API Rate Limiting**: Token-based usage tracking

## 📋 Prerequisites

- Python 3.8+
- PostgreSQL database
- Stripe account (for payments)
- OpenAI API key (for AI analysis)
- Apify account (for web scraping)
- RapidAPI account (for additional data sources)

## 🔧 Installation

1. **Clone the repository**
```bash
git clone <your-repo-url>
cd Backend
```

2. **Create a virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Set up environment variables**

Copy `env.example` to `.env` and fill in your actual values:

```bash
cp env.example .env
```

Required environment variables:
- `SECRET_KEY` - Flask secret key (generate a strong random key)
- `DATABASE_URL` - PostgreSQL connection string
- `OPENAI_API_KEY` - OpenAI API key for AI analysis
- `APIFY_API_TOKEN` - Apify token for web scraping
- `RAPIDAPI_KEY` - RapidAPI key
- `STRIPE_SECRET_KEY` - Stripe secret key
- `STRIPE_PUBLISHABLE_KEY` - Stripe publishable key
- `MAIL_SERVER`, `MAIL_USERNAME`, `MAIL_PASSWORD` - Email configuration

See `env.example` for a complete list.

5. **Initialize the database**
```bash
python -c "from app import db; db.create_all()"
```

6. **Run the application**
```bash
python app.py
```

The API will be available at `http://localhost:5000`

## 🏗️ Project Structure

```
Backend/
├── app.py              # Main Flask application
├── auth.py             # Authentication logic
├── models.py           # Database models
├── email_service.py    # Email sending service
├── google_oauth.py     # Google OAuth integration
├── affiliate_tracking.py # Affiliate system
├── requirements.txt    # Python dependencies
├── env.example        # Environment variables template
└── docs/              # Documentation
```

## 🔒 Security Notes

- **Never commit `.env` files** - They contain sensitive credentials
- **Use environment variables** - All secrets are loaded from environment
- **Database backups** - Keep database backups private and secure
- **Customer data** - This repo contains no customer data (see .gitignore)
- **API keys** - Rotate API keys regularly

## 📚 API Documentation

### Authentication Endpoints
- `POST /register` - Register a new user
- `POST /login` - User login
- `POST /logout` - User logout
- `GET /auth/google` - Google OAuth login

### Analysis Endpoints
- `POST /api/analyze` - Analyze a SaaS website
- `GET /api/user/searches` - Get user's search history

### Subscription Endpoints
- `POST /create-checkout-session` - Create Stripe checkout
- `POST /webhook` - Stripe webhook handler
- `GET /subscription-status` - Check subscription status

See the full API documentation in `/docs` directory.

## 🧪 Testing

```bash
# Run tests
python -m pytest

# Test specific endpoint
python test_analyze_simple.py
```

## 🚀 Deployment

For production deployment, see:
- `docs/PRODUCTION_DEPLOYMENT_GUIDE.md`
- `aws/CUSTOM_DOMAIN_SETUP.md`

**Note**: This is a development/educational project. For production use, additional security hardening is recommended.

## 📝 License

[Add your license here]

## 👤 Author

[Your name/contact]

## 🤝 Contributing

This is a personal/educational project. If you'd like to contribute or have questions, feel free to open an issue.

## ⚠️ Disclaimer

This project is for educational purposes. Ensure you comply with all relevant laws and regulations when scraping websites and processing user data.

