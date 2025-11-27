# Session Invalidation API Documentation

## Overview

This document describes the admin endpoint for invalidating all session tokens system-wide. This is a critical security feature that allows administrators to forcefully log out all users and affiliates from the system.

## Endpoint

### Invalidate All Sessions

**POST** `/admin/sessions/invalidate-all`

Invalidates ALL active session tokens in the system, including both user sessions and affiliate sessions. This will immediately log out all users and affiliates.

#### Authentication

- Requires admin authentication
- Must provide valid admin session token in the Authorization header

#### Request

```http
POST /admin/sessions/invalidate-all HTTP/1.1
Host: api.zeltadata.com
Authorization: Bearer <ADMIN_SESSION_TOKEN>
Content-Type: application/json
```

#### Response

**Success (200 OK)**

```json
{
  "success": true,
  "message": "Successfully invalidated all 42 active sessions",
  "details": {
    "user_sessions_invalidated": 35,
    "affiliate_sessions_invalidated": 7,
    "total_invalidated": 42
  }
}
```

**Unauthorized (401)**

```json
{
  "error": "Authentication required",
  "message": "Please log in to access this resource"
}
```

**Forbidden (403)**

```json
{
  "error": "Admin access required",
  "message": "You don't have permission to access this resource"
}
```

**Server Error (500)**

```json
{
  "error": "Failed to invalidate all sessions",
  "detail": "Database connection error"
}
```

## Use Cases

### 1. Security Breach Response

If you suspect that session tokens have been compromised or leaked:

```bash
curl -X POST https://api.zeltadata.com/admin/sessions/invalidate-all \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -H "Content-Type: application/json"
```

### 2. API Key Rotation

After rotating sensitive API keys or credentials (like the ones shared), invalidate all sessions to ensure users re-authenticate with the new security context:

```bash
# Step 1: Update environment variables with new API keys
# Step 2: Invalidate all sessions
curl -X POST https://api.zeltadata.com/admin/sessions/invalidate-all \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -H "Content-Type: application/json"
```

### 3. Maintenance Window

Before performing critical maintenance that might affect user data or sessions:

```bash
curl -X POST https://api.zeltadata.com/admin/sessions/invalidate-all \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -H "Content-Type: application/json"
```

## Testing

Use the provided test script to verify the endpoint works correctly:

```bash
# Edit the script with your admin credentials
python test_invalidate_all_sessions.py
```

The test script will:
1. Login as admin
2. Get current session statistics
3. Ask for confirmation before invalidating sessions
4. Invalidate all sessions
5. Verify the old session token no longer works
6. Re-login with a new session
7. Show updated session statistics

## Python Example

```python
import requests

# Admin login
response = requests.post(
    "https://api.zeltadata.com/auth/login",
    json={
        "email": "admin@example.com",
        "password": "admin_password"
    }
)
admin_token = response.json()["session_token"]

# Invalidate all sessions
response = requests.post(
    "https://api.zeltadata.com/admin/sessions/invalidate-all",
    headers={
        "Authorization": f"Bearer {admin_token}",
        "Content-Type": "application/json"
    }
)

if response.status_code == 200:
    result = response.json()
    print(f"Invalidated {result['details']['total_invalidated']} sessions")
    print(f"  - User sessions: {result['details']['user_sessions_invalidated']}")
    print(f"  - Affiliate sessions: {result['details']['affiliate_sessions_invalidated']}")
```

## JavaScript/Node.js Example

```javascript
const axios = require('axios');

async function invalidateAllSessions() {
  // Login as admin
  const loginResponse = await axios.post(
    'https://api.zeltadata.com/auth/login',
    {
      email: 'admin@example.com',
      password: 'admin_password'
    }
  );
  
  const adminToken = loginResponse.data.session_token;
  
  // Invalidate all sessions
  const response = await axios.post(
    'https://api.zeltadata.com/admin/sessions/invalidate-all',
    {},
    {
      headers: {
        'Authorization': `Bearer ${adminToken}`,
        'Content-Type': 'application/json'
      }
    }
  );
  
  console.log(`Invalidated ${response.data.details.total_invalidated} sessions`);
  console.log(`  - User sessions: ${response.data.details.user_sessions_invalidated}`);
  console.log(`  - Affiliate sessions: ${response.data.details.affiliate_sessions_invalidated}`);
}

invalidateAllSessions();
```

## Important Notes

### ⚠️ Critical Warnings

1. **This action is immediate and irreversible**: All users and affiliates will be immediately logged out.

2. **Admin will also be logged out**: The admin's own session will be invalidated as well. You'll need to log in again after calling this endpoint.

3. **No confirmation required**: The endpoint executes immediately upon request. Implement confirmation dialogs in your frontend.

4. **Production use**: Be extremely careful when using this in production. Notify users beforehand if possible.

### Session Types Affected

This endpoint invalidates:
- ✅ **User Sessions** (`UserSession` model): Regular user authentication sessions
- ✅ **Affiliate Sessions** (`AffiliateSession` model): Affiliate dashboard authentication sessions

### What Happens After Invalidation

1. All active sessions are marked as `is_active = False`
2. Any subsequent API requests with old tokens will receive `401 Unauthorized`
3. Users must log in again to get new session tokens
4. Affiliates must log in again to access their dashboard

### Database Impact

The endpoint performs the following operations:
```sql
-- Mark all user sessions as inactive
UPDATE user_sessions SET is_active = FALSE WHERE is_active = TRUE;

-- Mark all affiliate sessions as inactive  
UPDATE affiliate_sessions SET is_active = FALSE WHERE is_active = TRUE;
```

## Related Endpoints

### Revoke Sessions for Specific User

If you only need to log out a specific user:

```bash
DELETE /admin/users/<user_id>/sessions
```

### Get User Sessions

To view all sessions for a specific user:

```bash
GET /admin/users/<user_id>/sessions
```

## Security Considerations

1. **Audit Logging**: Consider adding audit logs when this endpoint is called to track who invalidated sessions and when.

2. **Rate Limiting**: This endpoint is protected by admin authentication, but consider adding rate limiting to prevent abuse.

3. **Notification**: Consider sending notifications to users when their sessions are invalidated (email, push notification, etc.).

4. **Backup Admin Access**: Ensure you have alternative admin access methods before invalidating all sessions.

## Monitoring

After invalidating sessions, monitor:
- Login traffic (expect spike as users re-authenticate)
- Support tickets (users may be confused about being logged out)
- Error rates (temporary increase in 401 errors is expected)
- Database performance (check for any lock contention during invalidation)

## Troubleshooting

### "Failed to invalidate all sessions" Error

**Possible causes:**
1. Database connection issues
2. Database locks or timeouts
3. Permission issues

**Solution:**
- Check database connectivity
- Check application logs for detailed error messages
- Verify admin permissions in the database

### Sessions Still Active After Invalidation

**Possible causes:**
1. Cached session data in application
2. Race condition during invalidation

**Solution:**
- Restart the application servers
- Call the endpoint again
- Check database to verify `is_active` field is FALSE

## Version History

- **v1.0** (2025-10-28): Initial implementation
  - Support for invalidating all user sessions
  - Support for invalidating all affiliate sessions
  - Returns detailed statistics about invalidation

