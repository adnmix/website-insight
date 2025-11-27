# Concurrent Session Limits Based on Subscription Tier

## Overview

This system enforces concurrent session limits based on the user's subscription tier, allowing multiple people to use the same account simultaneously according to their plan limits.

## How It Works

### 1. **Tier-Based Session Limits**

| **Plan Tier** | **Users Allowed** | **Concurrent Sessions** | **Use Case** |
|----------------|-------------------|-------------------------|--------------|
| **Starter** | 1 user | 1 session | Single user account |
| **Business** | 2 users | 2 sessions | Small team (2 people) |
| **Enterprise** | 4 users | 4 sessions | Team account (4 people) |

### 2. **Automatic Session Management**

- **New Session Creation**: When a user logs in, the system checks their tier limit
- **Old Session Cleanup**: If the limit is reached, oldest sessions are automatically removed
- **Smart Enforcement**: Sessions are managed based on creation time (FIFO)

### 3. **Session Lifecycle**

```
User Logs In → Check Tier Limit → Create New Session → Cleanup Old Sessions (if needed)
```

## API Endpoints

### **Get Session Information**
```http
GET /user/sessions
Authorization: Bearer <session_token>
```

**Response:**
```json
{
  "success": true,
  "session_info": {
    "user_id": 123,
    "subscription_tier": "business",
    "max_concurrent_sessions": 2,
    "current_active_sessions": 1,
    "sessions_available": 1,
    "sessions_used": 1,
    "can_create_new_session": true,
    "active_sessions": [
      {
        "session_id": 456,
        "created_at": "2025-01-27T10:30:00",
        "expires_at": "2025-02-26T10:30:00",
        "ip_address": "192.168.1.100",
        "user_agent": "Mozilla/5.0..."
      }
    ]
  }
}
```

### **Revoke Specific Session**
```http
POST /user/sessions/revoke
Authorization: Bearer <session_token>
Content-Type: application/json

{
  "session_id": 456
}
```

### **Revoke All Other Sessions**
```http
POST /user/sessions/revoke-all
Authorization: Bearer <session_token>
```

## Updated Endpoints

### **Enhanced User Plan Endpoint**
The `/user/plan` endpoint now includes session information:

```json
{
  "sessions": {
    "max_concurrent_sessions": 2,
    "current_active_sessions": 1,
    "sessions_available": 1,
    "can_create_new_session": true
  }
}
```

## Implementation Details

### **Core Functions**

#### **`get_user_session_limit(user)`**
- Gets the maximum concurrent sessions from user's subscription tier
- Falls back to 1 session for unauthenticated users

#### **`create_user_session(user, ip_address, user_agent)`**
- Creates new session with tier-based limits
- Automatically removes oldest sessions when limit is reached
- Logs session creation and cleanup activities

#### **`get_user_session_info(user)`**
- Provides comprehensive session information
- Automatically cleans up expired sessions
- Returns detailed session metadata

### **Database Changes**

No new database tables required. The system uses existing:
- `users` table (subscription_tier field)
- `user_sessions` table (existing session management)

### **Session Cleanup Logic**

```python
if len(active_sessions) >= max_sessions:
    # Sort by creation time (oldest first)
    sorted_sessions = sorted(active_sessions, key=lambda s: s.created_at)
    
    # Calculate sessions to remove
    sessions_to_remove = len(active_sessions) - max_sessions + 1
    
    # Remove oldest sessions
    for i in range(sessions_to_remove):
        session_to_remove = sorted_sessions[i]
        session_to_remove.is_active = False
```

## Testing

### **Test Script**
Run the test script to verify functionality:

```bash
python test_concurrent_sessions.py
```

### **Manual Testing**
1. **Login with Starter Plan**: Should allow 1 concurrent session
2. **Login with Business Plan**: Should allow 2 concurrent sessions
3. **Login with Enterprise Plan**: Should allow 4 concurrent sessions
4. **Exceed Limits**: Oldest sessions should be automatically removed

## Use Cases

### **Starter Plan (1 Session)**
- Single user account
- One device/browser at a time
- Automatic logout on new login

### **Business Plan (2 Sessions)**
- Small team of 2 people
- Can work simultaneously
- Each person can have their own session

### **Enterprise Plan (4 Sessions)**
- Team of up to 4 people
- Multiple concurrent users
- Collaborative work environment

## Security Features

- **Session Expiration**: Sessions expire after 30 days
- **IP Tracking**: Each session tracks IP address
- **User Agent Tracking**: Browser/device information stored
- **Automatic Cleanup**: Expired sessions automatically deactivated
- **Tier Enforcement**: Limits enforced at session creation

## Monitoring & Logging

The system logs all session activities:

```
🔄 Removed old session for user 123 (tier: business, limit: 2)
✅ Created session for user 123 (tier: business, active sessions: 2/2)
🔄 User 123 revoked session 456
```

## Frontend Integration

### **Session Status Display**
Show users their current session usage:

```javascript
// Example frontend code
const sessionInfo = await fetch('/user/sessions').then(r => r.json());
const { current_active_sessions, max_concurrent_sessions } = sessionInfo.session_info;

console.log(`Using ${current_active_sessions}/${max_concurrent_sessions} sessions`);
```

### **Session Management UI**
Provide controls for users to manage their sessions:

```javascript
// Revoke specific session
await fetch('/user/sessions/revoke', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ session_id: 456 })
});

// Revoke all other sessions
await fetch('/user/sessions/revoke-all', { method: 'POST' });
```

## Benefits

1. **Team Collaboration**: Multiple people can work simultaneously
2. **Tier Differentiation**: Clear value proposition for higher tiers
3. **Security**: Automatic session management and cleanup
4. **User Experience**: Seamless session handling
5. **Scalability**: Easy to adjust limits per tier

## Future Enhancements

- **Session Sharing**: Allow users to share session tokens
- **Device Management**: Better device identification and management
- **Session Analytics**: Track session usage patterns
- **Admin Controls**: Admin panel for session management
- **Webhook Notifications**: Notify users of new sessions
