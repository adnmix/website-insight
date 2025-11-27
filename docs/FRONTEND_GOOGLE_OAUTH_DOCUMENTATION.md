# Google OAuth Integration - Frontend Documentation

## Overview

This documentation covers the complete implementation of Google OAuth authentication for the Website Insight Analyzer frontend. The integration allows users to sign in using their Google accounts, providing a seamless authentication experience that works with the backend hosted at `dev.zeltadata.com`.

## Table of Contents

1. [Setup & Configuration](#setup--configuration)
2. [Components](#components)
3. [Authentication Flow](#authentication-flow)
4. [API Integration](#api-integration)
5. [State Management](#state-management)
6. [Protected Routes](#protected-routes)
7. [Error Handling](#error-handling)
8. [Styling](#styling)
9. [Testing](#testing)
10. [Troubleshooting](#troubleshooting)

## Setup & Configuration

### Environment Variables

Add these environment variables to your Vercel project dashboard:

```bash
REACT_APP_GOOGLE_CLIENT_ID=your_google_client_id_here
REACT_APP_BACKEND_URL=https://dev.zeltadata.com
```

### Google Cloud Console Configuration

1. **Authorized JavaScript Origins:**
   ```
   https://website-insight-analyzer.vercel.app
   ```

2. **Authorized Redirect URIs:**
   ```
   https://dev.zeltadata.com/auth/google/callback
   ```

### Project Structure

```
src/
├── components/
│   ├── GoogleSignIn.jsx
│   ├── LoginPage.jsx
│   ├── ProtectedRoute.jsx
│   └── Dashboard.jsx
├── hooks/
│   └── useAuth.js
├── services/
│   └── apiService.js
├── styles/
│   └── auth.css
└── App.js
```

## Components

### 1. GoogleSignIn Component

**File:** `src/components/GoogleSignIn.jsx`

```jsx
import React, { useEffect, useState } from 'react';

const GoogleSignIn = ({ onLoginSuccess, onLoginError }) => {
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    // Load Google Sign-In SDK
    const script = document.createElement('script');
    script.src = 'https://accounts.google.com/gsi/client';
    script.async = true;
    script.defer = true;
    document.body.appendChild(script);

    script.onload = () => {
      if (window.google) {
        window.google.accounts.id.initialize({
          client_id: process.env.REACT_APP_GOOGLE_CLIENT_ID,
          callback: handleCredentialResponse
        });

        window.google.accounts.id.renderButton(
          document.getElementById("google-signin-button"),
          { 
            theme: "outline", 
            size: "large",
            text: "signin_with",
            shape: "rectangular"
          }
        );
      }
    };

    return () => {
      if (document.body.contains(script)) {
        document.body.removeChild(script);
      }
    };
  }, []);

  const handleCredentialResponse = async (response) => {
    setIsLoading(true);
    
    try {
      const result = await fetch(`${process.env.REACT_APP_BACKEND_URL}/auth/google/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          id_token: response.credential
        })
      });

      const data = await result.json();

      if (data.success) {
        // Store session token and user data
        localStorage.setItem('session_token', data.session_token);
        localStorage.setItem('user', JSON.stringify(data.user));
        
        // Call success callback
        if (onLoginSuccess) {
          onLoginSuccess(data.user, data.session_token);
        }
        
        console.log('Google login successful:', data.user);
      } else {
        console.error('Google login failed:', data.message);
        if (onLoginError) {
          onLoginError(data.message);
        }
      }
    } catch (error) {
      console.error('Login error:', error);
      if (onLoginError) {
        onLoginError('Network error occurred');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="google-signin-container">
      <div id="google-signin-button"></div>
      {isLoading && <p>Signing in...</p>}
    </div>
  );
};

export default GoogleSignIn;
```

**Props:**
- `onLoginSuccess(user, sessionToken)`: Callback function called when login is successful
- `onLoginError(errorMessage)`: Callback function called when login fails

### 2. LoginPage Component

**File:** `src/components/LoginPage.jsx`

```jsx
import React, { useState } from 'react';
import GoogleSignIn from './GoogleSignIn';

const LoginPage = () => {
  const [error, setError] = useState('');
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  const handleLoginSuccess = (user, sessionToken) => {
    setIsLoggedIn(true);
    setError('');
    // Redirect to dashboard or update UI
    window.location.href = '/dashboard';
  };

  const handleLoginError = (errorMessage) => {
    setError(errorMessage);
  };

  return (
    <div className="login-page">
      <div className="login-container">
        <h1>Welcome to Website Insight Analyzer</h1>
        <p>Sign in to analyze websites and get insights</p>
        
        {error && (
          <div className="error-message">
            {error}
          </div>
        )}
        
        <GoogleSignIn 
          onLoginSuccess={handleLoginSuccess}
          onLoginError={handleLoginError}
        />
        
        <div className="login-info">
          <p>By signing in, you agree to our terms of service</p>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
```

### 3. ProtectedRoute Component

**File:** `src/components/ProtectedRoute.jsx`

```jsx
import React from 'react';
import { useAuth } from '../hooks/useAuth';
import LoginPage from './LoginPage';

const ProtectedRoute = ({ children }) => {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return <div className="loading">Loading...</div>;
  }

  if (!isAuthenticated()) {
    return <LoginPage />;
  }

  return children;
};

export default ProtectedRoute;
```

## Authentication Flow

### 1. User Journey

1. **User visits the app** → Redirected to login page if not authenticated
2. **User clicks Google Sign-In** → Google OAuth popup/redirect opens
3. **User completes Google authentication** → Google returns ID token
4. **Frontend sends ID token to backend** → `/auth/google/login` endpoint
5. **Backend verifies token and creates session** → Returns session token
6. **Frontend stores session token** → User is authenticated
7. **User redirected to dashboard** → Protected content accessible

### 2. Session Management

```javascript
// Store authentication data
localStorage.setItem('session_token', sessionToken);
localStorage.setItem('user', JSON.stringify(userData));

// Retrieve authentication data
const token = localStorage.getItem('session_token');
const user = JSON.parse(localStorage.getItem('user'));

// Clear authentication data (logout)
localStorage.removeItem('session_token');
localStorage.removeItem('user');
```

## API Integration

### 1. API Service

**File:** `src/services/apiService.js`

```javascript
class ApiService {
  constructor() {
    this.baseUrl = process.env.REACT_APP_BACKEND_URL;
  }

  getHeaders() {
    const token = localStorage.getItem('session_token');
    return {
      'Content-Type': 'application/json',
      'Authorization': token ? `Bearer ${token}` : '',
    };
  }

  async makeRequest(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const config = {
      ...options,
      headers: {
        ...this.getHeaders(),
        ...options.headers,
      },
    };

    try {
      const response = await fetch(url, config);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || 'API request failed');
      }

      return data;
    } catch (error) {
      console.error('API Error:', error);
      throw error;
    }
  }

  // Authentication methods
  async getUserProfile() {
    return this.makeRequest('/auth/me');
  }

  async logout() {
    return this.makeRequest('/auth/logout', { method: 'POST' });
  }

  // Website analysis methods
  async analyzeWebsite(domain, analysisType = 'combined') {
    return this.makeRequest('/analyze', {
      method: 'POST',
      body: JSON.stringify({
        website: domain,
        analysis_type: analysisType
      })
    });
  }

  // User data methods
  async getUserBookmarks() {
    return this.makeRequest('/auth/bookmarks');
  }

  async addBookmark(companyId, notes) {
    return this.makeRequest('/auth/bookmarks', {
      method: 'POST',
      body: JSON.stringify({ company_id: companyId, notes })
    });
  }

  async removeBookmark(companyId) {
    return this.makeRequest(`/auth/bookmarks/${companyId}`, {
      method: 'DELETE'
    });
  }

  async getSearchHistory() {
    return this.makeRequest('/auth/history');
  }

  // Token management
  async checkTokens() {
    return this.makeRequest('/auth/tokens');
  }
}

export const apiService = new ApiService();
```

### 2. Usage Examples

```javascript
import { apiService } from '../services/apiService';

// Analyze a website
const analyzeWebsite = async (domain) => {
  try {
    const result = await apiService.analyzeWebsite(domain, 'combined');
    console.log('Analysis result:', result);
    return result;
  } catch (error) {
    console.error('Analysis failed:', error);
    throw error;
  }
};

// Get user bookmarks
const getBookmarks = async () => {
  try {
    const bookmarks = await apiService.getUserBookmarks();
    return bookmarks;
  } catch (error) {
    console.error('Failed to get bookmarks:', error);
    return [];
  }
};
```

## State Management

### 1. Authentication Hook

**File:** `src/hooks/useAuth.js`

```javascript
import { useState, useEffect } from 'react';
import { apiService } from '../services/apiService';

export const useAuth = () => {
  const [user, setUser] = useState(null);
  const [sessionToken, setSessionToken] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // Check for existing session on app load
    const token = localStorage.getItem('session_token');
    const userData = localStorage.getItem('user');

    if (token && userData) {
      setSessionToken(token);
      setUser(JSON.parse(userData));
      
      // Verify token is still valid
      verifyToken(token);
    } else {
      setIsLoading(false);
    }
  }, []);

  const verifyToken = async (token) => {
    try {
      const userData = await apiService.getUserProfile();
      setUser(userData.user);
      setIsLoading(false);
    } catch (error) {
      // Token is invalid, clear storage
      logout();
    }
  };

  const login = (userData, token) => {
    setUser(userData);
    setSessionToken(token);
    localStorage.setItem('session_token', token);
    localStorage.setItem('user', JSON.stringify(userData));
  };

  const logout = async () => {
    setUser(null);
    setSessionToken(null);
    localStorage.removeItem('session_token');
    localStorage.removeItem('user');
    
    // Call backend logout if needed
    try {
      await apiService.logout();
    } catch (error) {
      console.error('Logout error:', error);
    }
  };

  const isAuthenticated = () => {
    return !!user && !!sessionToken;
  };

  return {
    user,
    sessionToken,
    isLoading,
    login,
    logout,
    isAuthenticated
  };
};
```

### 2. Usage in Components

```jsx
import { useAuth } from '../hooks/useAuth';

const Dashboard = () => {
  const { user, logout, isAuthenticated } = useAuth();

  if (!isAuthenticated()) {
    return <LoginPage />;
  }

  return (
    <div>
      <h1>Welcome, {user.username}!</h1>
      <button onClick={logout}>Logout</button>
      {/* Dashboard content */}
    </div>
  );
};
```

## Protected Routes

### 1. Route Configuration

**File:** `src/App.js`

```jsx
import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from './hooks/useAuth';
import LoginPage from './components/LoginPage';
import Dashboard from './components/Dashboard';
import ProtectedRoute from './components/ProtectedRoute';

function App() {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return <div className="loading">Loading...</div>;
  }

  return (
    <Router>
      <div className="App">
        <Routes>
          <Route 
            path="/login" 
            element={isAuthenticated() ? <Navigate to="/dashboard" /> : <LoginPage />} 
          />
          <Route 
            path="/dashboard" 
            element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/analyze" 
            element={
              <ProtectedRoute>
                <AnalyzePage />
              </ProtectedRoute>
            } 
          />
          <Route 
            path="/" 
            element={isAuthenticated() ? <Navigate to="/dashboard" /> : <LoginPage />} 
          />
        </Routes>
      </div>
    </Router>
  );
}

export default App;
```

### 2. Route Guards

```jsx
// Redirect authenticated users away from login page
const LoginGuard = ({ children }) => {
  const { isAuthenticated } = useAuth();
  
  if (isAuthenticated()) {
    return <Navigate to="/dashboard" replace />;
  }
  
  return children;
};

// Require authentication for protected pages
const AuthGuard = ({ children }) => {
  const { isAuthenticated, isLoading } = useAuth();
  
  if (isLoading) {
    return <div>Loading...</div>;
  }
  
  if (!isAuthenticated()) {
    return <Navigate to="/login" replace />;
  }
  
  return children;
};
```

## Error Handling

### 1. Error Types

```javascript
// Authentication errors
const AUTH_ERRORS = {
  INVALID_TOKEN: 'Invalid or expired session token',
  NETWORK_ERROR: 'Network connection failed',
  GOOGLE_AUTH_FAILED: 'Google authentication failed',
  SERVER_ERROR: 'Server error occurred'
};

// API errors
const API_ERRORS = {
  UNAUTHORIZED: 'You are not authorized to perform this action',
  FORBIDDEN: 'Access denied',
  NOT_FOUND: 'Resource not found',
  RATE_LIMITED: 'Too many requests, please try again later'
};
```

### 2. Error Handling Components

```jsx
const ErrorBoundary = ({ children }) => {
  const [hasError, setHasError] = useState(false);
  const [error, setError] = useState(null);

  if (hasError) {
    return (
      <div className="error-boundary">
        <h2>Something went wrong</h2>
        <p>{error?.message || 'An unexpected error occurred'}</p>
        <button onClick={() => window.location.reload()}>
          Reload Page
        </button>
      </div>
    );
  }

  return children;
};

const ErrorMessage = ({ error, onRetry }) => {
  return (
    <div className="error-message">
      <p>{error}</p>
      {onRetry && (
        <button onClick={onRetry}>Try Again</button>
      )}
    </div>
  );
};
```

### 3. Global Error Handler

```javascript
// Add to your main App component
useEffect(() => {
  const handleUnhandledRejection = (event) => {
    console.error('Unhandled promise rejection:', event.reason);
    // Log to error reporting service
  };

  const handleError = (event) => {
    console.error('Global error:', event.error);
    // Log to error reporting service
  };

  window.addEventListener('unhandledrejection', handleUnhandledRejection);
  window.addEventListener('error', handleError);

  return () => {
    window.removeEventListener('unhandledrejection', handleUnhandledRejection);
    window.removeEventListener('error', handleError);
  };
}, []);
```

## Styling

### 1. CSS Styles

**File:** `src/styles/auth.css`

```css
/* Login Page Styles */
.login-page {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  font-family: 'Inter', sans-serif;
}

.login-container {
  background: white;
  padding: 2.5rem;
  border-radius: 12px;
  box-shadow: 0 10px 25px rgba(0,0,0,0.1);
  text-align: center;
  max-width: 400px;
  width: 90%;
}

.login-container h1 {
  color: #333;
  margin-bottom: 0.5rem;
  font-size: 1.8rem;
  font-weight: 600;
}

.login-container p {
  color: #666;
  margin-bottom: 2rem;
  font-size: 1rem;
}

/* Google Sign-In Button Container */
.google-signin-container {
  margin: 1.5rem 0;
  display: flex;
  justify-content: center;
}

/* Error Message Styles */
.error-message {
  background: #fee;
  color: #c53030;
  padding: 0.75rem;
  border-radius: 6px;
  margin: 1rem 0;
  border: 1px solid #fed7d7;
  font-size: 0.9rem;
}

/* Loading Styles */
.loading {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  font-size: 1.1rem;
  color: #666;
}

/* Login Info */
.login-info {
  margin-top: 1.5rem;
  padding-top: 1rem;
  border-top: 1px solid #eee;
}

.login-info p {
  font-size: 0.8rem;
  color: #999;
  margin: 0;
}

/* Dashboard Styles */
.dashboard-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem 2rem;
  background: white;
  border-bottom: 1px solid #eee;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  object-fit: cover;
}

.logout-button {
  background: #dc2626;
  color: white;
  border: none;
  padding: 0.5rem 1rem;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.9rem;
  transition: background-color 0.2s;
}

.logout-button:hover {
  background: #b91c1c;
}

/* Responsive Design */
@media (max-width: 768px) {
  .login-container {
    padding: 2rem;
    margin: 1rem;
  }
  
  .login-container h1 {
    font-size: 1.5rem;
  }
  
  .dashboard-header {
    padding: 1rem;
    flex-direction: column;
    gap: 1rem;
  }
}
```

### 2. Theme Configuration

```css
:root {
  /* Colors */
  --primary-color: #667eea;
  --secondary-color: #764ba2;
  --success-color: #10b981;
  --error-color: #ef4444;
  --warning-color: #f59e0b;
  --text-primary: #1f2937;
  --text-secondary: #6b7280;
  --background: #f9fafb;
  
  /* Spacing */
  --spacing-xs: 0.25rem;
  --spacing-sm: 0.5rem;
  --spacing-md: 1rem;
  --spacing-lg: 1.5rem;
  --spacing-xl: 2rem;
  
  /* Border Radius */
  --radius-sm: 4px;
  --radius-md: 6px;
  --radius-lg: 8px;
  --radius-xl: 12px;
  
  /* Shadows */
  --shadow-sm: 0 1px 2px rgba(0,0,0,0.05);
  --shadow-md: 0 4px 6px rgba(0,0,0,0.1);
  --shadow-lg: 0 10px 15px rgba(0,0,0,0.1);
}
```

## Testing

### 1. Unit Tests

**File:** `src/components/__tests__/GoogleSignIn.test.js`

```javascript
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import GoogleSignIn from '../GoogleSignIn';

// Mock Google Sign-In SDK
global.google = {
  accounts: {
    id: {
      initialize: jest.fn(),
      renderButton: jest.fn()
    }
  }
};

// Mock fetch
global.fetch = jest.fn();

describe('GoogleSignIn Component', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('renders Google Sign-In button', () => {
    render(<GoogleSignIn />);
    expect(document.getElementById('google-signin-button')).toBeInTheDocument();
  });

  test('handles successful login', async () => {
    const mockOnLoginSuccess = jest.fn();
    const mockUser = { id: 1, username: 'testuser', email: 'test@example.com' };
    const mockSessionToken = 'mock-session-token';

    global.fetch.mockResolvedValueOnce({
      json: async () => ({
        success: true,
        user: mockUser,
        session_token: mockSessionToken
      })
    });

    render(<GoogleSignIn onLoginSuccess={mockOnLoginSuccess} />);

    // Simulate Google Sign-In response
    const mockResponse = { credential: 'mock-google-token' };
    
    // Trigger the callback
    const script = document.querySelector('script[src*="accounts.google.com"]');
    script.onload();

    await waitFor(() => {
      expect(mockOnLoginSuccess).toHaveBeenCalledWith(mockUser, mockSessionToken);
    });
  });

  test('handles login error', async () => {
    const mockOnLoginError = jest.fn();

    global.fetch.mockResolvedValueOnce({
      json: async () => ({
        success: false,
        message: 'Authentication failed'
      })
    });

    render(<GoogleSignIn onLoginError={mockOnLoginError} />);

    // Simulate Google Sign-In response
    const mockResponse = { credential: 'mock-google-token' };
    
    // Trigger the callback
    const script = document.querySelector('script[src*="accounts.google.com"]');
    script.onload();

    await waitFor(() => {
      expect(mockOnLoginError).toHaveBeenCalledWith('Authentication failed');
    });
  });
});
```

### 2. Integration Tests

```javascript
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import App from '../App';

const renderWithRouter = (component) => {
  return render(
    <BrowserRouter>
      {component}
    </BrowserRouter>
  );
};

describe('Authentication Flow', () => {
  test('redirects to login when not authenticated', () => {
    renderWithRouter(<App />);
    expect(screen.getByText(/Welcome to Website Insight Analyzer/)).toBeInTheDocument();
  });

  test('redirects to dashboard when authenticated', () => {
    // Mock localStorage
    Storage.prototype.getItem = jest.fn((key) => {
      if (key === 'session_token') return 'mock-token';
      if (key === 'user') return JSON.stringify({ id: 1, username: 'testuser' });
      return null;
    });

    renderWithRouter(<App />);
    expect(screen.getByText(/Welcome, testuser/)).toBeInTheDocument();
  });
});
```

### 3. E2E Tests (Cypress)

**File:** `cypress/integration/auth.spec.js`

```javascript
describe('Google OAuth Authentication', () => {
  beforeEach(() => {
    cy.visit('/');
  });

  it('should show login page for unauthenticated users', () => {
    cy.get('h1').should('contain', 'Welcome to Website Insight Analyzer');
    cy.get('#google-signin-button').should('be.visible');
  });

  it('should handle Google Sign-In flow', () => {
    // Mock Google OAuth response
    cy.intercept('POST', 'https://dev.zeltadata.com/auth/google/login', {
      statusCode: 200,
      body: {
        success: true,
        user: {
          id: 1,
          username: 'testuser',
          email: 'test@example.com',
          auth_provider: 'google'
        },
        session_token: 'mock-session-token'
      }
    }).as('googleLogin');

    // Mock Google Sign-In
    cy.window().then((win) => {
      win.google = {
        accounts: {
          id: {
            initialize: cy.stub(),
            renderButton: cy.stub()
          }
        }
      };
    });

    // Trigger Google Sign-In
    cy.get('#google-signin-button').click();

    // Verify API call
    cy.wait('@googleLogin');

    // Verify redirect to dashboard
    cy.url().should('include', '/dashboard');
  });

  it('should handle authentication errors', () => {
    cy.intercept('POST', 'https://dev.zeltadata.com/auth/google/login', {
      statusCode: 400,
      body: {
        success: false,
        message: 'Invalid Google token'
      }
    }).as('googleLoginError');

    // Trigger Google Sign-In
    cy.get('#google-signin-button').click();

    // Verify error message
    cy.wait('@googleLoginError');
    cy.get('.error-message').should('contain', 'Invalid Google token');
  });
});
```

## Troubleshooting

### 1. Common Issues

#### **Google Sign-In Button Not Appearing**
```javascript
// Check if Google SDK loaded properly
console.log('Google object:', window.google);

// Verify client ID
console.log('Client ID:', process.env.REACT_APP_GOOGLE_CLIENT_ID);
```

#### **CORS Errors**
```javascript
// Ensure backend allows your frontend domain
// Backend CORS configuration should include:
// origins: ['https://website-insight-analyzer.vercel.app']
```

#### **Invalid Redirect URI**
```
// Check Google Cloud Console configuration
// Authorized redirect URIs should include:
// https://dev.zeltadata.com/auth/google/callback
```

#### **Session Token Issues**
```javascript
// Check localStorage
console.log('Session token:', localStorage.getItem('session_token'));
console.log('User data:', localStorage.getItem('user'));

// Verify token format
const token = localStorage.getItem('session_token');
if (token && token.startsWith('Bearer ')) {
  console.log('Token format is correct');
}
```

### 2. Debug Mode

```javascript
// Enable debug logging
const DEBUG = process.env.NODE_ENV === 'development';

const debugLog = (message, data) => {
  if (DEBUG) {
    console.log(`[AUTH DEBUG] ${message}`, data);
  }
};

// Use in components
debugLog('Google Sign-In initialized', { clientId: process.env.REACT_APP_GOOGLE_CLIENT_ID });
```

### 3. Network Issues

```javascript
// Check API connectivity
const checkApiHealth = async () => {
  try {
    const response = await fetch(`${process.env.REACT_APP_BACKEND_URL}/health`);
    const data = await response.json();
    console.log('API health check:', data);
    return data.status === 'ok';
  } catch (error) {
    console.error('API health check failed:', error);
    return false;
  }
};
```

### 4. Environment Variable Issues

```javascript
// Verify environment variables are loaded
const verifyEnvVars = () => {
  const required = [
    'REACT_APP_GOOGLE_CLIENT_ID',
    'REACT_APP_BACKEND_URL'
  ];
  
  const missing = required.filter(key => !process.env[key]);
  
  if (missing.length > 0) {
    console.error('Missing environment variables:', missing);
    return false;
  }
  
  return true;
};
```

## Performance Optimization

### 1. Lazy Loading

```javascript
// Lazy load authentication components
const LoginPage = React.lazy(() => import('./components/LoginPage'));
const Dashboard = React.lazy(() => import('./components/Dashboard'));

// Use Suspense
<Suspense fallback={<div>Loading...</div>}>
  <LoginPage />
</Suspense>
```

### 2. Token Refresh

```javascript
// Implement token refresh logic
const refreshToken = async () => {
  try {
    const response = await apiService.makeRequest('/auth/refresh', {
      method: 'POST'
    });
    
    if (response.success) {
      localStorage.setItem('session_token', response.session_token);
      return response.session_token;
    }
  } catch (error) {
    console.error('Token refresh failed:', error);
    logout();
  }
};
```

### 3. Caching

```javascript
// Cache user data
const cacheUserData = (user) => {
  sessionStorage.setItem('cached_user', JSON.stringify(user));
};

const getCachedUserData = () => {
  const cached = sessionStorage.getItem('cached_user');
  return cached ? JSON.parse(cached) : null;
};
```

## Security Considerations

### 1. Token Security

```javascript
// Secure token storage
const secureStorage = {
  setItem: (key, value) => {
    // Consider using httpOnly cookies for production
    localStorage.setItem(key, value);
  },
  
  getItem: (key) => {
    return localStorage.getItem(key);
  },
  
  removeItem: (key) => {
    localStorage.removeItem(key);
  }
};
```

### 2. XSS Protection

```javascript
// Sanitize user input
const sanitizeInput = (input) => {
  return input.replace(/[<>]/g, '');
};

// Use in components
const userInput = sanitizeInput(userProvidedInput);
```

### 3. CSRF Protection

```javascript
// Add CSRF token to requests
const getCsrfToken = () => {
  return document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
};

// Include in API requests
const headers = {
  ...this.getHeaders(),
  'X-CSRF-Token': getCsrfToken()
};
```

This comprehensive documentation provides everything needed to implement and maintain Google OAuth authentication in your frontend application.
