from functools import wraps
from flask import request, jsonify, g
from datetime import datetime, timedelta
import re
import secrets
import hashlib
from models import db, User, UserSession, UserBookmark, UserSearchHistory, UserTokenUsage, EmailVerificationToken
from google_oauth import verify_google_token

# Session configuration
SESSION_DURATION_DAYS = 30
# MAX_SESSIONS_PER_USER = 1  # Removed - now dynamic based on subscription tier

def validate_email(email):
    """Validate email format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_password(password):
    """Validate password strength."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number"
    return True, "Password is valid"

def validate_username(username):
    """Validate username format."""
    if len(username) < 3:
        return False, "Username must be at least 3 characters long"
    if len(username) > 20:
        return False, "Username must be less than 20 characters long"
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return False, "Username can only contain letters, numbers, and underscores"
    return True, "Username is valid"

def get_client_info():
    """Get client IP address and user agent."""
    ip_address = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip_address and ',' in ip_address:
        ip_address = ip_address.split(',')[0].strip()
    user_agent = request.headers.get('User-Agent', '')
    return ip_address, user_agent

def create_user_session(user, ip_address=None, user_agent=None):
    """Create a new session for a user with tier-based session limits."""
    # Get the user's session limit based on their subscription tier
    max_sessions = get_user_session_limit(user)
    
    # Clean up old sessions if user has too many
    active_sessions = UserSession.query.filter_by(
        user_id=user.id, 
        is_active=True
    ).filter(UserSession.expires_at > datetime.utcnow()).all()
    
    if len(active_sessions) >= max_sessions:
        # Remove oldest session(s) to make room for new one
        # Sort by creation time (oldest first)
        sorted_sessions = sorted(active_sessions, key=lambda s: s.created_at)
        
        # Calculate how many sessions to remove
        sessions_to_remove = len(active_sessions) - max_sessions + 1
        
        # Remove oldest sessions
        for i in range(sessions_to_remove):
            if i < len(sorted_sessions):
                session_to_remove = sorted_sessions[i]
                session_to_remove.is_active = False
                print(f"Removed old session for user {user.id} (tier: {user.subscription_tier}, limit: {max_sessions})")
        
        db.session.commit()
    
    # Create new session
    session = UserSession(
        user_id=user.id,
        session_token=UserSession.generate_token(),
        expires_at=datetime.utcnow() + timedelta(days=SESSION_DURATION_DAYS),
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    db.session.add(session)
    db.session.commit()
    
    print(f"Created session for user {user.id} (tier: {user.subscription_tier}, active sessions: {len(UserSession.query.filter_by(user_id=user.id, is_active=True).filter(UserSession.expires_at > datetime.utcnow()).all())}/{max_sessions})")
    
    return session

def get_user_from_session(session_token):
    """Get user from session token."""
    if not session_token:
        return None
    
    session = UserSession.query.filter_by(
        session_token=session_token,
        is_active=True
    ).first()
    
    if not session or session.is_expired():
        if session:
            session.is_active = False
            db.session.commit()
        return None
    
    return session.user

def require_auth(f):
    """Decorator to require authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]  # Remove 'Bearer ' prefix
        
        user = get_user_from_session(session_token)
        if not user:
            try:
                print(f"[auth] require_auth failed: origin={request.headers.get('Origin')}, has_auth_header={bool(request.headers.get('Authorization'))}")
            except Exception:
                pass
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        g.current_user = user
        return f(*args, **kwargs)
    
    return decorated_function

def optional_auth(f):
    """Decorator for optional authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]  # Remove 'Bearer ' prefix
        
        user = get_user_from_session(session_token)
        g.current_user = user
        return f(*args, **kwargs)
    
    return decorated_function

def require_admin(f):
    """Decorator to require admin privileges."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]
        
        user = get_user_from_session(session_token)
        if not user:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        if not user.is_admin:
            return jsonify({
                'error': 'Admin access required',
                'message': 'You do not have permission to access this resource'
            }), 403
        
        g.current_user = user
        return f(*args, **kwargs)
    
    return decorated_function

def register_user(username, email, password, utm_params=None):
    """Register a new user with email verification and UTM tracking."""
    from email_service import email_service

    # Validate input
    username_valid, username_msg = validate_username(username)
    if not username_valid:
        return False, username_msg

    if not validate_email(email):
        return False, "Invalid email format"

    password_valid, password_msg = validate_password(password)
    if not password_valid:
        return False, password_msg

    # Check if user already exists
    if User.query.filter_by(username=username).first():
        return False, "Username already exists"

    if User.query.filter_by(email=email).first():
        return False, "Email already registered"

    # Check if verification token already exists
    existing_token = EmailVerificationToken.query.filter_by(email=email).first()
    if existing_token and not existing_token.is_expired():
        return False, "Verification email already sent. Please check your email."

    # Hash password for temporary storage
    salt = secrets.token_hex(16)
    password_hash = hashlib.sha256((password + salt).encode()).hexdigest()

    # Create verification token
    token_record, verification_token = email_service.create_verification_token(
        username=username,
        email=email,
        password_hash=password_hash,
        salt=salt,
        utm_params=utm_params
    )

    if not token_record:
        return False, verification_token  # Error message

    # Send verification email
    email_sent, email_message = email_service.send_verification_email(
        email, username, verification_token
    )

    if not email_sent:
        # Clean up token if email failed
        db.session.delete(token_record)
        db.session.commit()
        return False, email_message

    return True, {
        'message': 'Registration initiated. Please check your email for verification instructions.',
        'email_sent': True,
        'verification_expires_hours': email_service.verification_expiry_hours
    }

def login_user(username_or_email, password):
    """Login a user."""
    # Find user by username or email
    user = User.query.filter(
        (User.username == username_or_email) | (User.email == username_or_email)
    ).first()
    
    if not user:
        return False, "Invalid username/email or password"
    
    if not user.is_active:
        return False, "Account is deactivated"
    
    if not user.check_password(password):
        return False, "Invalid username/email or password"

    # Check if email is verified
    if not user.email_verified:
        return False, "Please verify your email before logging in. Check your email for verification instructions."

    # Update last login
    user.last_login = datetime.utcnow()
    
    # Create session
    ip_address, user_agent = get_client_info()
    session = create_user_session(user, ip_address, user_agent)
    
    db.session.commit()

    try:
        user_dict = user.to_dict()
    except Exception as e:
        print(f"Error in user.to_dict(): {e}")
        return False, f"User serialization error: {e}"

    try:
        expires_at_str = session.expires_at.isoformat()
    except Exception as e:
        print(f"Error in session.expires_at.isoformat(): {e}")
        return False, f"Session serialization error: {e}"

    return True, {
        'user': user_dict,
        'session_token': session.session_token,
        'expires_at': expires_at_str
    }

def logout_user(session_token):
    """Logout a user by deactivating their session."""
    session = UserSession.query.filter_by(
        session_token=session_token,
        is_active=True
    ).first()
    
    if session:
        session.is_active = False
        db.session.commit()
        return True, "Logged out successfully"
    
    return False, "Session not found"

def get_user_bookmarks(user_id, limit=300):
    """Get user's bookmarked companies."""
    bookmarks = UserBookmark.query.filter_by(user_id=user_id)\
        .order_by(UserBookmark.created_at.desc())\
        .limit(limit)\
        .all()
    
    return [bookmark.to_dict() for bookmark in bookmarks]

def add_user_bookmark(user_id, company_id, notes=None):
    """Add a company to user's bookmarks."""
    # Check if bookmark already exists
    existing = UserBookmark.query.filter_by(
        user_id=user_id,
        company_id=company_id
    ).first()
    
    if existing:
        return False, "Company is already bookmarked"
    
    # Check if company exists
    from models import SaasCompany
    company = SaasCompany.query.get(company_id)
    if not company:
        return False, "Company not found"
    
    # Create bookmark
    bookmark = UserBookmark(
        user_id=user_id,
        company_id=company_id,
        notes=notes
    )
    
    db.session.add(bookmark)
    db.session.commit()
    
    return True, bookmark.to_dict()

def remove_user_bookmark(user_id, company_id):
    """Remove a company from user's bookmarks."""
    bookmark = UserBookmark.query.filter_by(
        user_id=user_id,
        company_id=company_id
    ).first()
    
    if not bookmark:
        return False, "Bookmark not found"
    
    db.session.delete(bookmark)
    db.session.commit()
    
    return True, "Bookmark removed successfully"

def get_user_search_history(user_id, limit=300):
    """Get user's search history."""
    history = UserSearchHistory.query.filter_by(user_id=user_id)\
        .order_by(UserSearchHistory.created_at.desc())\
        .limit(limit)\
        .all()
    
    return [entry.to_dict() for entry in history]

def add_search_to_history(user_id, domain, analysis_type):
    """Add a search to user's history."""
    ip_address, user_agent = get_client_info()
    
    history_entry = UserSearchHistory(
        user_id=user_id,
        domain=domain,
        analysis_type=analysis_type,
        ip_address=ip_address,
        user_agent=user_agent
    )
    
    db.session.add(history_entry)
    db.session.commit()
    
    return history_entry

def cleanup_expired_sessions():
    """Clean up expired sessions."""
    expired_sessions = UserSession.query.filter(
        UserSession.expires_at < datetime.utcnow(),
        UserSession.is_active == True
    ).all()
    
    for session in expired_sessions:
        session.is_active = False
    
    db.session.commit()
    return len(expired_sessions)

# ======= Token Management Functions =======
def check_user_tokens(user_id):
    """Check user's token status."""
    user = User.query.get(user_id)
    if not user:
        return False, "User not found"
    
    return True, {
        'tokens_remaining': user.tokens_remaining,
        'tokens_used': user.tokens_used,
        'tokens_purchased': user.tokens_purchased
    }

def can_user_search(user_id, domain, analysis_type):
    """Check if user can perform a search."""
    user = User.query.get(user_id)
    if not user:
        return False, "User not found"

    # Check if user can search (includes subscription and free tier checks)
    can_search, message = user.can_search()
    if not can_search:
        return False, message

    return True, message

def use_token_for_search(user_id, domain, analysis_type):
    """Track search usage for subscription-based system."""
    user = User.query.get(user_id)
    if not user:
        return False, "User not found"
    
    # Add search to history
    search_history = UserSearchHistory(
        user_id=user_id,
        domain=domain,
        analysis_type=analysis_type
    )
    db.session.add(search_history)
    db.session.commit()
    
    return True, "Search tracked successfully"

def add_tokens_to_user(user_id, amount):
    """Add tokens to a user's account (admin function)."""
    user = User.query.get(user_id)
    if not user:
        return False, "User not found"
    
    return user.add_tokens(amount)

def get_user_token_usage(user_id, limit=100):
    """Get user's token usage history."""
    usage = UserTokenUsage.query.filter_by(user_id=user_id)\
        .order_by(UserTokenUsage.created_at.desc())\
        .limit(limit)\
        .all()
    
    return [entry.to_dict() for entry in usage]

# ======= Google OAuth Functions =======
def register_user_with_google(google_data, utm_params=None):
    """Register a new user with Google OAuth data and UTM tracking."""
    from affiliate_tracking import link_user_to_affiliate

    google_id = google_data['google_id']
    email = google_data['email']
    name = google_data.get('name', '')
    picture = google_data.get('picture', '')

    # Check if user already exists with this Google ID
    existing_user = User.query.filter_by(google_id=google_id).first()
    if existing_user:
        return False, "User already exists with this Google account"

    # Check if user already exists with this email
    existing_user = User.query.filter_by(email=email).first()
    if existing_user:
        return False, "Email already registered"

    # Create username from name or email
    username = name.replace(' ', '_').lower() if name else email.split('@')[0]

    # Ensure username is unique
    base_username = username
    counter = 1
    while User.query.filter_by(username=username).first():
        username = f"{base_username}_{counter}"
        counter += 1

    # Create user
    user = User(
        username=username,
        email=email,
        google_id=google_id,
        google_picture=picture,
        auth_provider='google'
    )

    # Link user to affiliate if UTM parameters provided
    if utm_params:
        link_user_to_affiliate(user, utm_params)

    db.session.add(user)
    db.session.commit()

    return True, user

def login_user_with_google(google_data):
    """Login a user with Google OAuth data."""
    google_id = google_data['google_id']
    email = google_data['email']
    
    # Find user by Google ID first
    user = User.query.filter_by(google_id=google_id).first()
    
    # If not found by Google ID, try by email
    if not user:
        user = User.query.filter_by(email=email).first()
        if user:
            # Link existing account to Google
            user.google_id = google_id
            user.google_picture = google_data.get('picture', '')
            user.auth_provider = 'google'
            db.session.commit()
    
    if not user:
        return False, "User not found"
    
    if not user.is_active:
        return False, "Account is deactivated"
    
    # Update last login
    user.last_login = datetime.utcnow()
    
    # Create session
    ip_address, user_agent = get_client_info()
    session = create_user_session(user, ip_address, user_agent)
    
    db.session.commit()
    
    return True, {
        'user': user.to_dict(),
        'session_token': session.session_token,
        'expires_at': session.expires_at.isoformat()
    }

def authenticate_google_token(google_token):
    """Authenticate user with Google ID token and UTM tracking."""
    from affiliate_tracking import extract_utm_params

    # Verify the Google token
    google_data = verify_google_token(google_token)

    if not google_data.get('verified'):
        return False, "Invalid Google token"

    # Extract UTM parameters
    utm_params = extract_utm_params()

    # Try to login existing user
    success, result = login_user_with_google(google_data)

    if success:
        return True, result

    # If login failed, try to register new user
    if "User not found" in result:
        success, result = register_user_with_google(google_data, utm_params)
        if success:
            # Now login the newly created user
            return login_user_with_google(google_data)

    return False, result

def get_user_session_limit(user):
    """Get the maximum concurrent sessions allowed for a user based on their subscription tier or trial."""
    if not user:
        return 1  # Default to 1 session for unauthenticated users

    # Check for active trial first
    has_active_trial = (
        user.trial_status == 'active' and
        user.trial_end_date and
        user.trial_end_date > datetime.utcnow()
    )

    if has_active_trial:
        # Use trial tier for session limits
        tier_limits = user.get_tier_limits()
        trial_tier_limits = tier_limits.get(user.trial_tier, {})
        max_users = trial_tier_limits.get('users', 1)
    else:
        # Get tier limits from user's subscription
        tier_limits = user.get_tier_limits()
        max_users = tier_limits.get('users', 1)

    # Convert to session limit (1 user = 1 session, 2 users = 2 sessions, etc.)
    return max_users

def get_user_session_info(user):
    """Get detailed session information for a user including current usage vs. limits."""
    if not user:
        return None
    
    # Get tier-based session limit
    max_sessions = get_user_session_limit(user)
    
    # Get current active sessions
    active_sessions = UserSession.query.filter_by(
        user_id=user.id, 
        is_active=True
    ).filter(UserSession.expires_at > datetime.utcnow()).all()
    
    # Get expired sessions (for cleanup info)
    expired_sessions = UserSession.query.filter_by(
        user_id=user.id, 
        is_active=True
    ).filter(UserSession.expires_at <= datetime.utcnow()).all()
    
    # Clean up expired sessions
    if expired_sessions:
        for session in expired_sessions:
            session.is_active = False
        db.session.commit()
    
    # Get fresh count after cleanup
    current_active_sessions = UserSession.query.filter_by(
        user_id=user.id, 
        is_active=True
    ).filter(UserSession.expires_at > datetime.utcnow()).all()
    
    return {
        'user_id': user.id,
        'subscription_tier': user.subscription_tier,
        'max_concurrent_sessions': max_sessions,
        'current_active_sessions': len(current_active_sessions),
        'sessions_available': max_sessions - len(current_active_sessions),
        'sessions_used': len(current_active_sessions),
        'can_create_new_session': len(current_active_sessions) < max_sessions,
        'active_sessions': [
            {
                'session_id': session.id,
                'created_at': session.created_at.isoformat(),
                'expires_at': session.expires_at.isoformat(),
                'ip_address': session.ip_address,
                'user_agent': session.user_agent[:100] + '...' if session.user_agent and len(session.user_agent) > 100 else session.user_agent
            }
            for session in current_active_sessions
        ]
    }

# ======= Affiliate Authentication Functions =======

AFFILIATE_SESSION_DURATION_DAYS = 30

def get_affiliate_from_session(session_token):
    """Get affiliate from session token."""
    if not session_token:
        return None

    from models import AffiliateSession
    session = AffiliateSession.query.filter_by(
        session_token=session_token,
        is_active=True
    ).first()

    if not session or session.is_expired():
        if session:
            session.is_active = False
            db.session.commit()
        return None

    return session.affiliate

def require_affiliate_auth(f):
    """Decorator to require affiliate authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]  # Remove 'Bearer ' prefix

        affiliate = get_affiliate_from_session(session_token)
        if not affiliate:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401

        g.current_affiliate = affiliate
        return f(*args, **kwargs)

    return decorated_function

def create_affiliate_session(affiliate, ip_address=None, user_agent=None):
    """Create a new session for an affiliate."""
    from models import AffiliateSession

    # Create new session
    session = AffiliateSession(
        affiliate_id=affiliate.id,
        session_token=AffiliateSession.generate_token(),
        expires_at=datetime.utcnow() + timedelta(days=AFFILIATE_SESSION_DURATION_DAYS),
        ip_address=ip_address,
        user_agent=user_agent
    )

    db.session.add(session)
    db.session.commit()

    return session

def affiliate_login(access_code):
    """Authenticate affiliate with access code."""
    import hashlib
    from models import AffiliateAuth

    if not access_code:
        return False, "Access code is required"

    # Hash the provided access code
    access_code_hash = hashlib.sha256(access_code.encode()).hexdigest()

    # Find matching affiliate auth record
    affiliate_auth = AffiliateAuth.query.filter_by(
        access_code_hash=access_code_hash,
        is_active=True
    ).first()

    if not affiliate_auth:
        return False, "Invalid access code"

    # Update last used timestamp
    affiliate_auth.last_used = datetime.utcnow()
    db.session.commit()

    # Create session
    ip_address, user_agent = get_client_info()
    session = create_affiliate_session(affiliate_auth.affiliate, ip_address, user_agent)

    return True, {
        'affiliate': affiliate_auth.affiliate.to_dict(),
        'session_token': session.session_token,
        'expires_at': session.expires_at.isoformat()
    }
