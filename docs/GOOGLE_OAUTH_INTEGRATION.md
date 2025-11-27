# Google OAuth Integration Guide

This guide explains how to integrate Google Sign-In/Sign-Up with your Flask application.

## Overview

The integration provides three authentication flows:
1. **ID Token Flow** (Recommended) - Frontend gets Google ID token and sends to backend
2. **Authorization Code Flow** - Server-side OAuth flow with redirect
3. **Authorization URL Flow** - Get auth URL for frontend redirect

## Backend Setup

### 1. Environment Variables

Add these to your `.env` file:

```bash
GOOGLE_CLIENT_ID=your_google_client_id_here
GOOGLE_CLIENT_SECRET=your_google_client_secret_here
GOOGLE_REDIRECT_URI=http://localhost:5000/auth/google/callback
```

### 2. Install Dependencies

```bash
pip install google-auth google-auth-oauthlib google-auth-httplib2
```

### 3. Run Database Migration

```bash
python migrate_google_oauth.py
```

### 4. Google Cloud Console Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable Google+ API and Google OAuth2 API
4. Go to "Credentials" → "Create Credentials" → "OAuth 2.0 Client IDs"
5. Configure authorized redirect URIs:
   - `http://localhost:5000/auth/google/callback` (development)
   - `https://yourdomain.com/auth/google/callback` (production)

## Frontend Integration

### Method 1: ID Token Flow (Recommended)

This is the simplest and most secure method.

#### 1. Include Google Sign-In SDK

```html
<script src="https://accounts.google.com/gsi/client" async defer></script>
```

#### 2. Initialize Google Sign-In

```javascript
// Initialize Google Sign-In
google.accounts.id.initialize({
  client_id: 'YOUR_GOOGLE_CLIENT_ID',
  callback: handleCredentialResponse
});

// Render the button
google.accounts.id.renderButton(
  document.getElementById("google-signin-button"),
  { theme: "outline", size: "large" }
);
```

#### 3. Handle Google Response

```javascript
function handleCredentialResponse(response) {
  // Send the ID token to your backend
  fetch('/auth/google/login', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      id_token: response.credential
    })
  })
  .then(response => response.json())
  .then(data => {
    if (data.success) {
      // Store session token
      localStorage.setItem('session_token', data.session_token);
      localStorage.setItem('user', JSON.stringify(data.user));
      
      // Redirect or update UI
      window.location.href = '/dashboard';
    } else {
      console.error('Google login failed:', data.message);
    }
  })
  .catch(error => {
    console.error('Error:', error);
  });
}
```

#### 4. Complete HTML Example

```html
<!DOCTYPE html>
<html>
<head>
    <title>Google Sign-In</title>
    <script src="https://accounts.google.com/gsi/client" async defer></script>
</head>
<body>
    <div id="google-signin-button"></div>
    
    <script>
        google.accounts.id.initialize({
            client_id: 'YOUR_GOOGLE_CLIENT_ID',
            callback: handleCredentialResponse
        });

        google.accounts.id.renderButton(
            document.getElementById("google-signin-button"),
            { theme: "outline", size: "large" }
        );

        function handleCredentialResponse(response) {
            fetch('/auth/google/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    id_token: response.credential
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    localStorage.setItem('session_token', data.session_token);
                    localStorage.setItem('user', JSON.stringify(data.user));
                    window.location.href = '/dashboard';
                } else {
                    alert('Login failed: ' + data.message);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                alert('Login failed');
            });
        }
    </script>
</body>
</html>
```

### Method 2: Authorization URL Flow

For more control over the OAuth flow:

```javascript
// Get authorization URL from backend
fetch('/auth/google/url')
.then(response => response.json())
.then(data => {
    if (data.success) {
        // Redirect to Google OAuth
        window.location.href = data.auth_url;
    }
})
.catch(error => {
    console.error('Error getting auth URL:', error);
});
```

### Method 3: React Integration

```jsx
import React, { useEffect } from 'react';

const GoogleSignIn = () => {
  useEffect(() => {
    // Load Google Sign-In SDK
    const script = document.createElement('script');
    script.src = 'https://accounts.google.com/gsi/client';
    script.async = true;
    script.defer = true;
    document.body.appendChild(script);

    script.onload = () => {
      google.accounts.id.initialize({
        client_id: 'YOUR_GOOGLE_CLIENT_ID',
        callback: handleCredentialResponse
      });

      google.accounts.id.renderButton(
        document.getElementById("google-signin-button"),
        { theme: "outline", size: "large" }
      );
    };

    return () => {
      document.body.removeChild(script);
    };
  }, []);

  const handleCredentialResponse = (response) => {
    fetch('/auth/google/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        id_token: response.credential
      })
    })
    .then(response => response.json())
    .then(data => {
      if (data.success) {
        // Handle successful login
        console.log('Logged in user:', data.user);
      }
    })
    .catch(error => {
      console.error('Login error:', error);
    });
  };

  return (
    <div>
      <div id="google-signin-button"></div>
    </div>
  );
};

export default GoogleSignIn;
```

## API Endpoints

### POST /auth/google/login
Authenticate with Google ID token.

**Request:**
```json
{
  "id_token": "google_id_token_here"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Google authentication successful",
  "user": {
    "id": 1,
    "username": "john_doe",
    "email": "john@example.com",
    "auth_provider": "google",
    "google_picture": "https://...",
    "tokens_remaining": 10
  },
  "session_token": "session_token_here",
  "expires_at": "2024-01-01T12:00:00Z"
}
```

### GET /auth/google/url
Get Google OAuth authorization URL.

**Response:**
```json
{
  "success": true,
  "auth_url": "https://accounts.google.com/o/oauth2/auth?...",
  "state": "state_parameter"
}
```

### GET /auth/google/callback
Handle OAuth callback (for server-side flow).

**Query Parameters:**
- `code`: Authorization code from Google
- `state`: State parameter
- `redirect_uri`: Frontend URL to redirect to

## User Model Changes

The User model now includes these Google OAuth fields:

- `google_id`: Unique Google user ID
- `google_picture`: User's Google profile picture URL
- `auth_provider`: Authentication provider ('local' or 'google')
- `username`: Made nullable for Google users
- `password_hash`: Made nullable for Google users
- `salt`: Made nullable for Google users

## Security Considerations

1. **Token Verification**: Always verify Google ID tokens on the backend
2. **HTTPS**: Use HTTPS in production
3. **State Parameter**: Use state parameter to prevent CSRF attacks
4. **Session Management**: Use secure session tokens
5. **Environment Variables**: Keep Google credentials secure

## Testing

1. Set up Google OAuth credentials
2. Run database migration
3. Test with Google Sign-In button
4. Verify user creation and login
5. Test session management

## Troubleshooting

### Common Issues:

1. **"Invalid Google token"**: Check Google Client ID configuration
2. **"Database error"**: Run migration script
3. **"Redirect URI mismatch"**: Update Google Cloud Console settings
4. **"CORS error"**: Check CORS configuration in Flask app

### Debug Steps:

1. Check browser console for JavaScript errors
2. Check Flask app logs for backend errors
3. Verify environment variables are set correctly
4. Test with Google's OAuth playground

## Production Deployment

1. Update `GOOGLE_REDIRECT_URI` to production domain
2. Use HTTPS for all OAuth flows
3. Set secure session configuration
4. Monitor authentication logs
5. Implement proper error handling
