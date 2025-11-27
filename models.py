from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import secrets
import hashlib
import os

db = SQLAlchemy()

class User(db.Model):
    """
    User model for authentication and user management.
    """
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=True, index=True)  # Made nullable for Google OAuth
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)  # Made nullable for Google OAuth
    salt = db.Column(db.String(255), nullable=True)  # Made nullable for Google OAuth
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False)
    email_verified = db.Column(db.Boolean, default=False)  # Track email verification status
    
    # Google OAuth fields
    google_id = db.Column(db.String(255), unique=True, nullable=True, index=True)
    google_picture = db.Column(db.String(500), nullable=True)
    auth_provider = db.Column(db.String(20), default='google')  # 'local' or 'google'
    
    # Subscription tier system fields
    subscription_tier = db.Column(db.String(50), default='none')  # 'none', 'starter', 'business', 'enterprise'
    subscription_interval = db.Column(db.String(20), default='monthly')  # 'monthly', 'annually'
    lovable_prompts_remaining = db.Column(db.Integer, default=0)  # Lovable prompts remaining
    lovable_prompts_used = db.Column(db.Integer, default=0)  # Total lovable prompts used
    
    # Legacy token fields (for backward compatibility)
    tokens_remaining = db.Column(db.Integer, default=0)  # Available tokens for searches
    tokens_used = db.Column(db.Integer, default=0)  # Total tokens used historically
    tokens_purchased = db.Column(db.Integer, default=0)  # Total tokens purchased
    
    # Stripe fields
    stripe_customer_id = db.Column(db.String(255), unique=True, nullable=True)
    subscription_status = db.Column(db.String(50), default='none')  # none, active, canceled, past_due, trialing, authentication_required
    subscription_end_date = db.Column(db.DateTime, nullable=True)
    subscription_id = db.Column(db.String(255), nullable=True)

    # Free trial fields
    trial_status = db.Column(db.String(20), default='none')  # 'none', 'active', 'expired', 'converted'
    trial_start_date = db.Column(db.DateTime, nullable=True)
    trial_end_date = db.Column(db.DateTime, nullable=True)
    trial_tier = db.Column(db.String(50), nullable=True)  # Track which tier they chose for trial
    trial_converted_to_subscription = db.Column(db.Boolean, default=False)

    # Freemium fields - lifetime limits for free users (no resets, no prompts)
    free_searches_remaining = db.Column(db.Integer, default=3)  # Free searches total
    free_prompts_remaining = db.Column(db.Integer, default=0)   # No free lovable prompts
    free_tier_reset_date = db.Column(db.DateTime, default=datetime.utcnow)  # Not used for resets
    free_searches_used_total = db.Column(db.Integer, default=0)  # Track total usage
    free_prompts_used_total = db.Column(db.Integer, default=0)   # Track total usage

    # Payment verification fields (for trial-to-paid conversion)
    payment_verified = db.Column(db.Boolean, default=False)  # Has payment been verified recently?
    last_payment_verification = db.Column(db.DateTime, nullable=True)  # When was it last verified?

    # Affiliate tracking fields
    affiliate_id = db.Column(db.Integer, db.ForeignKey('affiliates.id'), nullable=True)
    utm_source = db.Column(db.String(100))
    utm_medium = db.Column(db.String(100))
    utm_campaign = db.Column(db.String(100))
    utm_content = db.Column(db.String(100))
    referral_code = db.Column(db.String(100))
    conversion_date = db.Column(db.DateTime)
    first_conversion_amount = db.Column(db.Float, default=0)
    lifetime_value = db.Column(db.Float, default=0)
    commission_pending = db.Column(db.Float, default=0)
    

    
    # Relationships
    sessions = db.relationship('UserSession', backref='user', lazy=True, cascade='all, delete-orphan')
    bookmarks = db.relationship('UserBookmark', backref='user', lazy=True, cascade='all, delete-orphan')
    search_history = db.relationship('UserSearchHistory', backref='user', lazy=True, cascade='all, delete-orphan')
    token_usage = db.relationship('UserTokenUsage', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<User {self.username}>'
    
    def set_password(self, password):
        """Hash password with salt and store."""
        self.salt = secrets.token_hex(16)
        self.password_hash = self._hash_password(password, self.salt)
    
    def check_password(self, password):
        """Check if provided password matches stored hash."""
        return self.password_hash == self._hash_password(password, self.salt)
    
    def _hash_password(self, password, salt):
        """Hash password with salt using SHA-256."""
        return hashlib.sha256((password + salt).encode()).hexdigest()
    
    def to_dict(self):
        """Convert user to dictionary (excluding sensitive data)."""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'is_active': self.is_active,
            'is_admin': self.is_admin,
            'email_verified': self.email_verified,
            # Subscription tier information
            'subscription_tier': self.subscription_tier,
            'subscription_interval': self.subscription_interval,
            'subscription_status': self.subscription_status,
            'subscription_end_date': self.subscription_end_date.isoformat() if self.subscription_end_date else None,
            'lovable_prompts_remaining': self.lovable_prompts_remaining,
            'lovable_prompts_used': self.lovable_prompts_used,
            # Trial information
            'trial_status': self.trial_status,
            'trial_start_date': self.trial_start_date.isoformat() if self.trial_start_date else None,
            'trial_end_date': self.trial_end_date.isoformat() if self.trial_end_date else None,
            'trial_tier': self.trial_tier,
            'trial_converted_to_subscription': self.trial_converted_to_subscription,
            # Legacy token information (for backward compatibility)
            'tokens_remaining': self.tokens_remaining,
            'tokens_used': self.tokens_used,
            'tokens_purchased': self.tokens_purchased,
            'auth_provider': self.auth_provider,
            'google_picture': self.google_picture,
            # Affiliate information
            'affiliate_id': self.affiliate_id,
            'utm_source': self.utm_source,
            'utm_medium': self.utm_medium,
            'utm_campaign': self.utm_campaign,
            'utm_content': self.utm_content,
            'referral_code': self.referral_code,
            'conversion_date': self.conversion_date.isoformat() if self.conversion_date else None,
            'first_conversion_amount': self.first_conversion_amount,
            'lifetime_value': self.lifetime_value,
            'commission_pending': self.commission_pending,
            # Freemium information
            'free_searches_remaining': self.free_searches_remaining,
            'free_prompts_remaining': self.free_prompts_remaining,
            'free_tier_reset_date': self.free_tier_reset_date.isoformat() if self.free_tier_reset_date else None,
            'free_searches_used_total': self.free_searches_used_total,
            'free_prompts_used_total': self.free_prompts_used_total
        }
    
    def create_session(self):
        """Create a new session for the user."""
        session = UserSession(user_id=self.id)
        db.session.add(session)
        db.session.commit()
        return session
    
    def has_tokens_remaining(self):
        """Check if user has tokens available for searches or active subscription."""
        # If user has active subscription, they can search unlimited
        if self.subscription_status == 'active' and self.subscription_end_date and self.subscription_end_date > datetime.utcnow():
            return True
        # Otherwise check token balance
        return self.tokens_remaining > 0
    
    def can_search(self):
        """Check if user can perform searches based on subscription tier, trial, or free tier."""
        # Admin users have unlimited searches
        if self.is_admin:
            return True, "Admin user - unlimited searches"

        # Check if user has active trial
        if (self.trial_status == 'active' and
            self.trial_end_date and
            self.trial_end_date > datetime.utcnow()):
            return True, f"Active {self.trial_tier} trial - unlimited searches"

        # Check if subscription is active - paid users get unlimited searches
        if self.subscription_status == 'active' and self.subscription_end_date and self.subscription_end_date > datetime.utcnow():
            if self.subscription_tier in ['starter', 'business', 'enterprise']:
                return True, "Unlimited searches"

        # Check free tier limits - no resets, lifetime limits
        if self.free_searches_remaining > 0:
            return True, f"Free tier - {self.free_searches_remaining} searches remaining"

        return False, "Free tier limit reached - upgrade to continue searching"
    
    def can_use_lovable_prompt(self):
        """Check if user can use a lovable prompt based on tier limits or trial (no free tier access)."""
        # Admin users have unlimited lovable prompts
        if self.is_admin:
            return True, "Admin user - unlimited lovable prompts"

        # Check if user has active trial
        if (self.trial_status == 'active' and
            self.trial_end_date and
            self.trial_end_date > datetime.utcnow()):
            # During trial, give full access to lovable prompts based on trial tier
            tier_limits = self.get_tier_limits()
            trial_limits = tier_limits.get(self.trial_tier, {})
            if trial_limits.get('lovable_prompts') == 'unlimited':
                return True, f"Active {self.trial_tier} trial - unlimited lovable prompts"
            else:
                return True, f"Active {self.trial_tier} trial - full access to lovable prompts"

        # Check if subscription is active - paid users get their tier limits
        if self.subscription_status == 'active' and self.subscription_end_date and self.subscription_end_date > datetime.utcnow():
            # Enterprise has unlimited lovable prompts
            if self.subscription_tier == 'enterprise':
                return True, "Unlimited lovable prompts"

            # Check remaining lovable prompts for other tiers
            if self.lovable_prompts_remaining > 0:
                return True, f"{self.lovable_prompts_remaining} lovable prompts remaining"

            return False, "No lovable prompts remaining"

        # Free tier users cannot use lovable prompts
        return False, "Lovable prompts require a paid subscription - upgrade to continue"

# Removed: use_free_search and use_free_prompt - free users cannot purchase additional access

    def get_tier_limits(self):
        """Get the limits for the user's current tier."""
        limits = {
            'starter': {
                'lovable_prompts': 30,
                'searches': 'unlimited',
                'users': 1
            },
            'business': {
                'lovable_prompts': 100,
                'searches': 'unlimited',
                'users': 2
            },
            'enterprise': {
                'lovable_prompts': 'unlimited',
                'searches': 'unlimited',
                'users': 4
            }
        }
        return limits.get(self.subscription_tier, {})
    
    def can_search_domain(self, domain, analysis_type):
        """Check if user can search a specific domain (has tokens and hasn't searched before)."""
        if not self.has_tokens_remaining():
            return False, "No tokens remaining"
        
        # Check if user has already searched this exact domain + analysis_type combination
        existing_usage = UserTokenUsage.query.filter_by(
            user_id=self.id,
            domain=domain,
            analysis_type=analysis_type
        ).first()
        
        if existing_usage:
            return True, "Already searched this domain, no token deduction"
        
        return True, "New search, will deduct token"
    
    def use_token_for_search(self, domain, analysis_type):
        """Use a token for a search and track the usage."""
        # Check if already searched
        existing_usage = UserTokenUsage.query.filter_by(
            user_id=self.id,
            domain=domain,
            analysis_type=analysis_type
        ).first()
        
        if existing_usage:
            return True, "Already searched this domain, no token deduction"
        
        # Deduct token and track usage
        if self.tokens_remaining <= 0:
            return False, "No tokens remaining"
        
        self.tokens_remaining -= 1
        self.tokens_used += 1
        
        # Create usage record
        usage = UserTokenUsage(
            user_id=self.id,
            domain=domain,
            analysis_type=analysis_type
        )
        
        db.session.add(usage)
        db.session.commit()
        
        return True, "Token used successfully"
    
    def add_tokens(self, amount):
        """Add tokens to user account."""
        self.tokens_remaining += amount
        self.tokens_purchased += amount
        db.session.commit()
        return True, f"Added {amount} tokens to account"

    # ======= Free Trial Methods =======

    def can_start_trial(self):
        """Check if user can start a free trial."""
        # Admin users can start trials
        if self.is_admin:
            return True, "Admin user - can start trial"

        # Check if user already has active trial
        if self.trial_status == 'active':
            return False, "User already has an active trial"

        # Check if user already had a trial before
        if self.trial_status == 'expired':
            return False, "User has already used their free trial"

        # Check if user has active subscription
        if (self.subscription_status == 'active' and
            self.subscription_end_date and
            self.subscription_end_date > datetime.utcnow()):
            return False, "User already has an active subscription"

        return True, "User can start free trial"

    def start_trial(self, tier):
        """Start a free trial for the user."""
        from datetime import timedelta

        can_start, message = self.can_start_trial()
        if not can_start:
            return False, message

        # Set trial parameters
        self.trial_status = 'active'
        self.trial_start_date = datetime.utcnow()
        self.trial_end_date = datetime.utcnow() + timedelta(days=3)
        self.trial_tier = tier
        self.trial_converted_to_subscription = False

        # Set lovable prompts for trial (full tier limits)
        tier_limits = self.get_tier_limits()
        if tier_limits.get(tier, {}).get('lovable_prompts') != 'unlimited':
            self.lovable_prompts_remaining = tier_limits.get(tier, {}).get('lovable_prompts', 30)

        db.session.commit()
        return True, f"Started {tier} trial - expires on {self.trial_end_date.isoformat()}"

    def check_trial_status(self):
        """Check and update trial status if expired."""
        if self.trial_status != 'active':
            return self.trial_status

        # Check if trial has expired
        if self.trial_end_date and self.trial_end_date <= datetime.utcnow():
            self.trial_status = 'expired'
            db.session.commit()
            return 'expired'

        return 'active'

    def convert_trial_to_subscription(self, tier, interval):
        """Convert trial to paid subscription."""
        if self.trial_status != 'active':
            return False, "No active trial to convert"

        # Update trial status
        self.trial_status = 'converted'
        self.trial_converted_to_subscription = True

        # Set subscription details
        self.subscription_tier = tier
        self.subscription_interval = interval
        self.subscription_status = 'active'

        db.session.commit()
        return True, f"Trial converted to {tier} {interval} subscription"

class UserSession(db.Model):
    """
    User session model for managing user sessions and authentication.
    """
    __tablename__ = 'user_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    session_token = db.Column(db.String(255), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    ip_address = db.Column(db.String(45))  # IPv6 compatible
    user_agent = db.Column(db.Text)
    
    def __repr__(self):
        return f'<UserSession {self.session_token[:8]}...>'
    
    @staticmethod
    def generate_token():
        """Generate a secure session token."""
        return secrets.token_urlsafe(32)
    
    def is_expired(self):
        """Check if session has expired."""
        return datetime.utcnow() > self.expires_at
    
    def to_dict(self):
        """Convert session to dictionary."""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'session_token': self.session_token,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'is_active': self.is_active,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent
        }

class UserBookmark(db.Model):
    """
    User bookmark model for storing favorite companies.
    """
    __tablename__ = 'user_bookmarks'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('saas_companies.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text)  # Optional user notes about the bookmark
    
    # Relationship to company
    company = db.relationship('SaasCompany', backref='bookmarks')
    
    # Ensure unique user-company combinations
    __table_args__ = (db.UniqueConstraint('user_id', 'company_id', name='unique_user_company_bookmark'),)
    
    def __repr__(self):
        return f'<UserBookmark {self.user_id}:{self.company_id}>'
    
    def to_dict(self):
        """Convert bookmark to dictionary."""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'company_id': self.company_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'notes': self.notes,
            'company': self.company.to_dict() if self.company else None
        }

class UserSearchHistory(db.Model):
    """
    User search history model for tracking user searches.
    """
    __tablename__ = 'user_search_history'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    domain = db.Column(db.String(100), nullable=False)
    analysis_type = db.Column(db.String(20), nullable=False)  # 'apify', 'ai', 'combined'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    
    def __repr__(self):
        return f'<UserSearchHistory {self.user_id}:{self.domain}>'
    
    def to_dict(self):
        """Convert search history to dictionary."""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'domain': self.domain,
            'analysis_type': self.analysis_type,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent
        }

class UserTokenUsage(db.Model):
    """
    User token usage model for tracking token consumption per search.
    This tracks which domains a user has searched to avoid duplicate token charges.
    """
    __tablename__ = 'user_token_usage'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    domain = db.Column(db.String(100), nullable=False)
    analysis_type = db.Column(db.String(20), nullable=False)  # 'apify', 'ai', 'combined'
    tokens_used = db.Column(db.Integer, default=1)  # Always 1 token per search
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    
    # Ensure unique user-domain-analysis_type combinations
    __table_args__ = (db.UniqueConstraint('user_id', 'domain', 'analysis_type', name='unique_user_domain_analysis'),)
    
    def __repr__(self):
        return f'<UserTokenUsage {self.user_id}:{self.domain}:{self.analysis_type}>'
    
    def to_dict(self):
        """Convert token usage to dictionary."""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'domain': self.domain,
            'analysis_type': self.analysis_type,
            'tokens_used': self.tokens_used,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent
        }

class ApifyDataSnapshot(db.Model):
    """
    Historical snapshot of Apify data for preserving traffic data over time.
    This allows us to maintain historical data while keeping the current system intact.
    """
    __tablename__ = 'apify_data_snapshots'
    
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('saas_companies.id'), nullable=False)
    snapshot_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Store the complete Apify data snapshot
    apify_data = db.Column(db.JSON, nullable=False)
    
    # Store extracted metrics for easier querying
    monthly_visits = db.Column(db.JSON)  # Dictionary of date -> visits
    engagement_metrics = db.Column(db.JSON)  # bounce_rate, pages_per_visit, time_on_site
    churn_rate = db.Column(db.Float)
    
    # Metadata
    data_source = db.Column(db.String(50), default='apify')  # For future extensibility
    is_current = db.Column(db.Boolean, default=False)  # Mark the most recent snapshot
    
    def __repr__(self):
        return f'<ApifyDataSnapshot {self.company_id}:{self.snapshot_date}>'
    
    def to_dict(self):
        """Convert snapshot to dictionary."""
        return {
            'id': self.id,
            'company_id': self.company_id,
            'snapshot_date': self.snapshot_date.isoformat() if self.snapshot_date else None,
            'apify_data': self.apify_data,
            'monthly_visits': self.monthly_visits,
            'engagement_metrics': self.engagement_metrics,
            'churn_rate': self.churn_rate,
            'data_source': self.data_source,
            'is_current': self.is_current
        }

class SaasCompany(db.Model):
    """
    Database model for storing SaaS company analysis data.
    
    Stores both Apify traffic data and AI analysis results including:
    - Website traffic and SEO metrics (Apify)
    - Business categorization and pricing extraction (AI)
    - Financial estimates (MRR/ARR calculations)
    - Data source tracking for transparency
    """
    __tablename__ = 'saas_companies'
    
    id = db.Column(db.Integer, primary_key=True)
    domain = db.Column(db.String(100), unique=True, nullable=False, index=True)
    company_name = db.Column(db.String(100))
    
    # Apify data - traffic and SEO metrics (current data)
    apify_data = db.Column(db.JSON)  # Store complete Apify response with financial estimates
    
    # AI analysis data - enhanced with metrics and data sources
    ai_analysis = db.Column(db.JSON)  # Store AI analysis results (category, pricing, metrics, data_sources)
    
    # Standardized category information
    standardized_category = db.Column(db.JSON)  # Store standardized category object with name, source, saas_type
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    status = db.Column(db.String(20), default='active')
    
    # Business classification
    saas_type = db.Column(db.String(10))  # B2B, B2C, or Unknown
    
    # Lovable prompt data
    lovable_prompt = db.Column(db.Text)  # Generated Lovable app creation prompt
    lovable_prompt_cached = db.Column(db.Boolean, default=False)  # Whether prompt is cached
    lovable_prompt_created_at = db.Column(db.DateTime, default=datetime.utcnow)  # When prompt was created
    
    # Relationship to historical snapshots
    apify_snapshots = db.relationship('ApifyDataSnapshot', backref='company', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<SaasCompany {self.domain}>'
    
    def to_dict(self):
        """
        Convert model to dictionary with all analysis data.
        
        Returns:
            dict: Complete company data including both Apify and AI analysis
        """
        return {
            'id': self.id,
            'domain': self.domain,
            'company_name': self.company_name,
            'apify_data': self.apify_data,
            'ai_analysis': self.ai_analysis,
            'standardized_category': self.standardized_category,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None,
            'status': self.status,
            'saas_type': self.saas_type,
            'has_historical_data': len(self.apify_snapshots) > 1,
            'lovable_prompt': self.lovable_prompt,
            'lovable_prompt_cached': self.lovable_prompt_cached,
            'lovable_prompt_created_at': self.lovable_prompt_created_at.isoformat() if self.lovable_prompt_created_at else None
        }
    
    def get_latest_analysis(self):
        """
        Get the most recent analysis data (Apify or AI).
        
        Returns:
            dict: The most recent analysis data available
        """
        if self.ai_analysis and self.apify_data:
            # Return AI analysis if it's more recent
            return self.ai_analysis
        elif self.ai_analysis:
            return self.ai_analysis
        elif self.apify_data:
            return self.apify_data
        else:
            return None
    
    def has_ai_analysis(self):
        """Check if AI analysis data exists."""
        return self.ai_analysis is not None
    
    def has_apify_data(self):
        """Check if Apify data exists."""
        return self.apify_data is not None
    
    def get_metrics_summary(self):
        """
        Get a summary of available metrics from both analyses.
        
        Returns:
            dict: Summary of available metrics and their sources
        """
        summary = {
            'has_apify_data': self.has_apify_data(),
            'has_ai_analysis': self.has_ai_analysis(),
            'metrics_available': []
        }
        
        # Check Apify metrics
        if self.apify_data and isinstance(self.apify_data, list) and len(self.apify_data) > 0:
            apify_data = self.apify_data[0]
            if apify_data.get('financial_estimates'):
                summary['metrics_available'].append('apify_mrr_arr')
        
        # Check AI metrics
        if self.ai_analysis and isinstance(self.ai_analysis, dict):
            if self.ai_analysis.get('metrics'):
                summary['metrics_available'].append('ai_cvr_abv')
        
        return summary
    
    def get_historical_data(self, months_back=12):
        """
        Get historical Apify data for the specified number of months.
        
        Args:
            months_back (int): Number of months of historical data to retrieve
            
        Returns:
            dict: Historical data with monthly visits and engagement metrics
        """
        if not self.apify_snapshots:
            return None
        
        # Get snapshots within the specified time range
        cutoff_date = datetime.utcnow() - timedelta(days=months_back * 30)
        recent_snapshots = [
            s for s in self.apify_snapshots 
            if s.snapshot_date >= cutoff_date
        ]
        
        if not recent_snapshots:
            return None
        
        # Sort by date and extract data
        recent_snapshots.sort(key=lambda x: x.snapshot_date)
        
        historical_data = {
            'snapshots': [s.to_dict() for s in recent_snapshots],
            'monthly_visits_evolution': {},
            'engagement_metrics_evolution': {}
        }
        
        # Aggregate monthly visits across snapshots
        for snapshot in recent_snapshots:
            if snapshot.monthly_visits:
                for date, visits in snapshot.monthly_visits.items():
                    if date not in historical_data['monthly_visits_evolution']:
                        historical_data['monthly_visits_evolution'][date] = []
                    historical_data['monthly_visits_evolution'][date].append({
                        'visits': visits,
                        'snapshot_date': snapshot.snapshot_date.isoformat()
                    })
        
        # Aggregate engagement metrics
        for snapshot in recent_snapshots:
            if snapshot.engagement_metrics:
                snapshot_date = snapshot.snapshot_date.isoformat()
                historical_data['engagement_metrics_evolution'][snapshot_date] = snapshot.engagement_metrics
        
        return historical_data


# ======= Affiliate Models =======

class Affiliate(db.Model):
    """
    Simple affiliate model for basic tracking.
    """
    __tablename__ = 'affiliates'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    referral_code = db.Column(db.String(50), unique=True, nullable=False)
    platform = db.Column(db.String(50))  # youtube, tiktok, instagram
    platform_username = db.Column(db.String(100))  # @CreatorName
    profile_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    users = db.relationship('User', backref='affiliate', lazy=True, foreign_keys='User.affiliate_id')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'referral_code': self.referral_code,
            'platform': self.platform,
            'platform_username': self.platform_username,
            'profile_url': self.profile_url,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class AffiliatePayout(db.Model):
    """
    Simple payout tracking (for future use).
    """
    __tablename__ = 'affiliate_payouts'

    id = db.Column(db.Integer, primary_key=True)
    affiliate_id = db.Column(db.Integer, db.ForeignKey('affiliates.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, paid, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime)

    # Relationships
    affiliate = db.relationship('Affiliate', backref='payouts', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'affiliate_id': self.affiliate_id,
            'affiliate_name': self.affiliate.name if self.affiliate else None,
            'amount': self.amount,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'paid_at': self.paid_at.isoformat() if self.paid_at else None
        }


class AffiliateAuth(db.Model):
    """
    Secure authentication for affiliate dashboard access.
    Stores hashed passcodes for affiliate login.
    """
    __tablename__ = 'affiliate_auth'

    id = db.Column(db.Integer, primary_key=True)
    affiliate_id = db.Column(db.Integer, db.ForeignKey('affiliates.id'), nullable=False)
    access_code_hash = db.Column(db.String(255), unique=True, nullable=False)  # Hashed passcode
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_used = db.Column(db.DateTime)
    expires_at = db.Column(db.DateTime)  # Optional expiration

    # Relationships
    affiliate = db.relationship('Affiliate', backref='auth_codes')

    def __repr__(self):
        return f'<AffiliateAuth {self.affiliate_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'affiliate_id': self.affiliate_id,
            'affiliate_name': self.affiliate.name if self.affiliate else None,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_used': self.last_used.isoformat() if self.last_used else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None
        }


class AffiliateSession(db.Model):
    """
    Session management for affiliate dashboard access.
    """
    __tablename__ = 'affiliate_sessions'

    id = db.Column(db.Integer, primary_key=True)
    affiliate_id = db.Column(db.Integer, db.ForeignKey('affiliates.id'), nullable=False)
    session_token = db.Column(db.String(255), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    ip_address = db.Column(db.String(45))  # IPv6 compatible
    user_agent = db.Column(db.Text)

    # Relationships
    affiliate = db.relationship('Affiliate', backref='sessions')

    def __repr__(self):
        return f'<AffiliateSession {self.session_token[:8]}...>'

    @staticmethod
    def generate_token():
        """Generate a secure session token."""
        return secrets.token_urlsafe(32)

    def is_expired(self):
        """Check if session has expired."""
        return datetime.utcnow() > self.expires_at

    def to_dict(self):
        """Convert session to dictionary."""
        return {
            'id': self.id,
            'affiliate_id': self.affiliate_id,
            'session_token': self.session_token,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'is_active': self.is_active,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent
        }


# ======= Analysis Job Models =======

class AnalysisJob(db.Model):
    """
    Model for tracking async analysis jobs to avoid Heroku timeouts.
    Supports polling-based status checking for long-running analyses.
    """
    __tablename__ = 'analysis_jobs'

    id = db.Column(db.String(50), primary_key=True)  # UUID or unique job ID
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    domain = db.Column(db.String(100), nullable=False, index=True)
    analysis_type = db.Column(db.String(20), nullable=False)  # 'ai', 'apify', 'combined'
    status = db.Column(db.String(20), default='pending')  # 'pending', 'processing', 'completed', 'failed'

    # Job metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    # Results storage
    result_data = db.Column(db.JSON, nullable=True)  # Store final results
    error_message = db.Column(db.Text, nullable=True)  # Store error details if failed

    # Progress tracking
    progress_message = db.Column(db.String(255), nullable=True)  # Current status message
    progress_percent = db.Column(db.Integer, default=0)  # 0-100

    # Relationships
    user = db.relationship('User', backref='analysis_jobs')

    def to_dict(self):
        return {
            'job_id': self.id,
            'user_id': self.user_id,
            'domain': self.domain,
            'analysis_type': self.analysis_type,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'progress_message': self.progress_message,
            'progress_percent': self.progress_percent,
            'error_message': self.error_message,
            'result_data': self.result_data
        }

    def update_progress(self, message, percent=None):
        """Update job progress and commit to database"""
        self.progress_message = message
        if percent is not None:
            self.progress_percent = percent
        try:
            db.session.commit()
        except Exception as e:
            print(f"Failed to update job progress: {e}")

    def mark_started(self):
        """Mark job as started"""
        self.status = 'processing'
        self.started_at = datetime.utcnow()
        self.update_progress("Analysis started", 10)

    def mark_completed(self, result_data):
        """Mark job as completed with results"""
        self.status = 'completed'
        self.completed_at = datetime.utcnow()
        self.result_data = result_data
        self.progress_message = "Analysis completed successfully"
        self.progress_percent = 100
        try:
            db.session.commit()
        except Exception as e:
            print(f"Failed to mark job completed: {e}")

    def mark_failed(self, error_message):
        """Mark job as failed with error"""
        self.status = 'failed'
        self.completed_at = datetime.utcnow()
        self.error_message = error_message
        self.progress_message = f"Analysis failed: {error_message}"
        self.progress_percent = 0
        try:
            db.session.commit()
        except Exception as e:
            print(f"Failed to mark job failed: {e}")

class AsyncJob(db.Model):
    """
    Async job tracking model for long-running tasks.
    """
    __tablename__ = 'async_jobs'

    id = db.Column(db.String(36), primary_key=True)  # UUID
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # Optional for anonymous users
    job_type = db.Column(db.String(50), nullable=False)  # 'lovable_prompt', etc.
    status = db.Column(db.String(20), default='pending')  # 'pending', 'processing', 'completed', 'failed'

    # Job parameters (stored as JSON)
    parameters = db.Column(db.JSON, nullable=False)

    # Results and error information
    result = db.Column(db.JSON, nullable=True)  # Job result when completed
    error_message = db.Column(db.Text, nullable=True)  # Error details if failed

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    # Progress tracking
    progress_percentage = db.Column(db.Integer, default=0)  # 0-100
    progress_message = db.Column(db.String(255), nullable=True)

    def __repr__(self):
        return f'<AsyncJob {self.id}:{self.job_type}:{self.status}>'

    def to_dict(self):
        """Convert job to dictionary."""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'job_type': self.job_type,
            'status': self.status,
            'parameters': self.parameters,
            'result': self.result,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'progress_percentage': self.progress_percentage,
            'progress_message': self.progress_message
        }


# ======= Email Verification Models =======

class EmailVerificationToken(db.Model):
    """
    Email verification token model for user email verification.
    Stores tokens sent to users for email verification before account activation.
    """
    __tablename__ = 'email_verification_tokens'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False, index=True)
    username = db.Column(db.String(80), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)  # Temporarily store hashed password
    salt = db.Column(db.String(255), nullable=False)  # Store salt for password

    # Google OAuth fields (for OAuth registration)
    google_id = db.Column(db.String(255), nullable=True)
    google_picture = db.Column(db.String(500), nullable=True)
    auth_provider = db.Column(db.String(20), default='local')

    # Verification token
    verification_token = db.Column(db.String(255), unique=True, nullable=False, index=True)
    token_expires_at = db.Column(db.DateTime, nullable=False)

    # UTM tracking (from registration)
    utm_source = db.Column(db.String(100))
    utm_medium = db.Column(db.String(100))
    utm_campaign = db.Column(db.String(100))
    utm_content = db.Column(db.String(100))
    referral_code = db.Column(db.String(100))

    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    attempts = db.Column(db.Integer, default=0)  # Track verification attempts

    def __repr__(self):
        return f'<EmailVerificationToken {self.email}:{self.verification_token[:8]}...>'

    def is_expired(self):
        """Check if token has expired."""
        return datetime.utcnow() > self.token_expires_at

    def increment_attempts(self):
        """Increment verification attempts counter."""
        self.attempts += 1
        db.session.commit()

    def to_dict(self):
        """Convert to dictionary (excluding sensitive data)."""
        return {
            'id': self.id,
            'email': self.email,
            'username': self.username,
            'verification_token': self.verification_token,
            'token_expires_at': self.token_expires_at.isoformat() if self.token_expires_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'attempts': self.attempts,
            'is_expired': self.is_expired()
        }

