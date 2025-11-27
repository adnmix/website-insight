import os
from google.oauth2 import id_token
from google.auth.transport import requests
from google_auth_oauthlib.flow import Flow
from flask import current_app, session, redirect, url_for, request
import json

# Google OAuth configuration
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET')
GOOGLE_REDIRECT_URI = os.environ.get('GOOGLE_REDIRECT_URI', 'http://localhost:5000/auth/google/callback')

# OAuth 2.0 scopes
SCOPES = [
    'https://www.googleapis.com/auth/userinfo.profile',
    'https://www.googleapis.com/auth/userinfo.email'
]

def create_flow():
    """Create OAuth flow for Google authentication."""
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [GOOGLE_REDIRECT_URI]
            }
        },
        scopes=SCOPES
    )
    flow.redirect_uri = GOOGLE_REDIRECT_URI
    return flow

def verify_google_token(token):
    """Verify Google ID token and return user info."""
    try:
        # Verify the token
        idinfo = id_token.verify_oauth2_token(
            token, 
            requests.Request(), 
            GOOGLE_CLIENT_ID
        )
        
        # ID token is valid. Get the user's Google Account ID and profile info
        google_id = idinfo['sub']
        email = idinfo['email']
        name = idinfo.get('name', '')
        picture = idinfo.get('picture', '')
        
        return {
            'google_id': google_id,
            'email': email,
            'name': name,
            'picture': picture,
            'verified': True
        }
    except ValueError as e:
        # Invalid token
        return {'verified': False, 'error': str(e)}

def get_google_auth_url():
    """Get Google OAuth authorization URL."""
    flow = create_flow()
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true',
        prompt='consent'
    )
    return authorization_url, state

def exchange_code_for_token(code):
    """Exchange authorization code for access token and get user info."""
    flow = create_flow()
    flow.fetch_token(code=code)
    
    # Get user info from Google
    session = flow.authorized_session()
    user_info = session.get('https://www.googleapis.com/oauth2/v2/userinfo').json()
    
    return {
        'google_id': user_info['id'],
        'email': user_info['email'],
        'name': user_info.get('name', ''),
        'picture': user_info.get('picture', ''),
        'verified': True
    }
