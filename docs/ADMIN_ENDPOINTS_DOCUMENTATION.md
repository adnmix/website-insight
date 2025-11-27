
# 🔐 Comprehensive Admin Endpoints Documentation

## 📋 Overview

This document provides complete documentation for all admin endpoints in the Zelta SaaS platform. These endpoints provide comprehensive administrative control over users, companies, subscriptions, and system operations.

## 🚀 Quick Start

**Base URL**: `https://dev.zeltadata.com` 


**Authentication**: All admin endpoints require admin privileges. Include the admin session token in the Authorization header:
```
Authorization: Bearer <admin_session_token>
```

## 👥 User Management Endpoints

### 1. Create User
**POST** `/admin/users`

Create a new user with full control over subscription and access settings.

**Request Body:**
```json
{
  "username": "john_doe",
  "email": "john@example.com",
  "password": "SecurePass123!",
  "is_admin": false,
  "subscription_tier": "business",
  "subscription_status": "active",
  "subscription_interval": "monthly",
  "tokens_remaining": 100,
  "lovable_prompts_remaining": 100
}
```

**Response:**
```json
{
  "success": true,
  "user": {
    "id": 123,
    "username": "john_doe",
    "email": "john@example.com",
    "subscription_tier": "business",
    "subscription_status": "active",
    "subscription_interval": "monthly",
    "tokens_remaining": 100,
    "lovable_prompts_remaining": 100
  },
  "message": "User created successfully with business plan",
  "subscription_details": {
    "tier": "business",
    "status": "active",
    "interval": "monthly",
    "end_date": "2024-02-15T10:30:00Z",
    "concurrent_sessions": 2,
    "lovable_prompts": 100
  }
}
```

**Subscription Tiers & Limits:**
- `none`: 1 concurrent session, 0 lovable prompts
- `starter`: 1 concurrent session, 30 lovable prompts
- `business`: 2 concurrent sessions, 100 lovable prompts
- `enterprise`: 4 concurrent sessions, unlimited lovable prompts

### 2. Get All Users
**GET** `/admin/users`

Retrieve all users with pagination and filtering.

**Query Parameters:**
- `page` (int): Page number (default: 1)
- `per_page` (int): Items per page (default: 20)
- `search` (string): Search by username or email
- `status` (string): Filter by status (`active`, `inactive`, `all`)
- `admin_only` (boolean): Show only admin users

**Response:**
```json
{
  "success": true,
  "users": [
    {
      "id": 123,
      "username": "john_doe",
      "email": "john@example.com",
      "subscription_tier": "business",
      "subscription_status": "active",
      "is_admin": false,
      "created_at": "2024-01-15T10:30:00Z"
    }
  ],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 150,
    "pages": 8
  }
}
```

### 3. Get Specific User
**GET** `/admin/users/<user_id>`

Get detailed information about a specific user.

**Response:**
```json
{
  "success": true,
  "user": {
    "id": 123,
    "username": "john_doe",
    "email": "john@example.com",
    "subscription_tier": "business",
    "subscription_status": "active",
    "subscription_interval": "monthly",
    "tokens_remaining": 100,
    "tokens_used": 50,
    "tokens_purchased": 150,
    "lovable_prompts_remaining": 100,
    "created_at": "2024-01-15T10:30:00Z",
    "last_login": "2024-01-20T15:45:00Z"
  }
}
```

### 4. Update User
**PUT** `/admin/users/<user_id>`

Update user information including subscription details.

**Request Body:**
```json
{
  "subscription_tier": "enterprise",
  "subscription_status": "active",
  "tokens_remaining": 500,
  "lovable_prompts_remaining": 999999
}
```

**Response:**
```json
{
  "success": true,
  "user": {
    "id": 123,
    "subscription_tier": "enterprise",
    "tokens_remaining": 500
  },
  "message": "User updated successfully"
}
```

### 5. Delete User
**DELETE** `/admin/users/<user_id>`

Delete a user and all associated data.

**Response:**
```json
{
  "success": true,
  "message": "User deleted successfully"
}
```

### 6. Bulk Update Users
**POST** `/admin/users/bulk-update`

Update multiple users simultaneously.

**Request Body:**
```json
{
  "user_ids": [123, 124, 125],
  "updates": {
    "subscription_tier": "business",
    "tokens_remaining": 200
  }
}
```

**Response:**
```json
{
  "success": true,
  "message": "Updated 3 users",
  "updated_users": ["john@example.com", "jane@example.com", "bob@example.com"],
  "failed_updates": [],
  "total_processed": 3
}
```

### 7. Get User Sessions
**GET** `/admin/users/<user_id>/sessions`

View all active sessions for a user.

**Response:**
```json
{
  "success": true,
  "sessions": [
    {
      "id": 456,
      "session_token": "abc123...",
      "created_at": "2024-01-20T15:45:00Z",
      "expires_at": "2024-01-27T15:45:00Z",
      "ip_address": "192.168.1.100",
      "user_agent": "Mozilla/5.0..."
    }
  ]
}
```

### 8. Revoke User Sessions
**DELETE** `/admin/users/<user_id>/sessions`

Revoke all sessions for a user.

**Response:**
```json
{
  "success": true,
  "message": "All sessions revoked successfully"
}
```

## 🏢 Company Management Endpoints

### 1. Get All Companies
**GET** `/admin/companies`

Retrieve all companies with pagination.

**Query Parameters:**
- `page` (int): Page number
- `per_page` (int): Items per page
- `status` (string): Filter by status

**Response:**
```json
{
  "success": true,
  "companies": [
    {
      "id": 789,
      "domain": "example.com",
      "company_name": "Example Corp",
      "status": "active",
      "saas_type": "B2B",
      "standardized_category": {
        "name": "Marketing Automation",
        "source": "ai_analysis",
        "saas_type": "B2B"
      }
    }
  ],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 1682,
    "pages": 85
  }
}
```

### 2. Get Specific Company
**GET** `/admin/companies/<company_id>`

Get detailed company information.

**Response:**
```json
{
  "success": true,
  "company": {
    "id": 789,
    "domain": "example.com",
    "company_name": "Example Corp",
    "apify_data": {...},
    "ai_analysis": {...},
    "standardized_category": {
      "name": "Marketing Automation",
      "source": "ai_analysis",
      "saas_type": "B2B"
    },
    "status": "active",
    "saas_type": "B2B",
    "created_at": "2024-01-15T10:30:00Z"
  }
}
```

### 3. Update Company
**PUT** `/admin/companies/<company_id>`

Update company information including category and classification.

**Request Body:**
```json
{
  "company_name": "Updated Company Name",
  "status": "active",
  "saas_type": "B2B",
  "standardized_category": {
    "name": "Customer Relationship Management",
    "source": "admin_override",
    "saas_type": "B2B"
  }
}
```

**Response:**
```json
{
  "success": true,
  "company": {...},
  "message": "Company updated successfully",
  "updated_fields": ["company_name", "standardized_category"]
}
```

### 4. Delete Company
**DELETE** `/admin/companies/<company_id>`

Delete a company and all associated data.

**Response:**
```json
{
  "success": true,
  "message": "Company deleted successfully"
}
```

### 5. Bulk Update Companies
**POST** `/admin/companies/bulk-update`

Update multiple companies simultaneously.

**Request Body:**
```json
{
  "company_ids": [789, 790, 791],
  "updates": {
    "status": "active",
    "standardized_category": {
      "name": "Marketing Automation",
      "source": "admin_override",
      "saas_type": "B2B"
    }
  }
}
```

**Response:**
```json
{
  "success": true,
  "message": "Updated 3 companies",
  "updated_companies": ["example.com", "test.com", "demo.com"],
  "failed_updates": [],
  "total_processed": 3
}
```

### 6. Get Company Categories
**GET** `/admin/companies/categories`

Get all unique company categories with counts.

**Response:**
```json
{
  "success": true,
  "categories": {
    "summary": {
      "Marketing Automation": 45,
      "Customer Relationship Management": 32,
      "Project Management": 28
    },
    "details": {
      "Marketing Automation": {
        "source": "ai_analysis",
        "saas_type": "B2B",
        "companies": [
          {
            "id": 789,
            "domain": "example.com",
            "company_name": "Example Corp"
          }
        ]
      }
    },
    "total_categorized": 105,
    "total_companies": 1682
  }
}
```

### 7. Search Companies
**GET** `/admin/companies/search`

Advanced company search with filters.

**Query Parameters:**
- `search` (string): Search by domain or company name
- `category` (string): Filter by category
- `saas_type` (string): Filter by SaaS type (`B2B`, `B2C`, `Unknown`)
- `status` (string): Filter by status
- `page` (int): Page number
- `per_page` (int): Items per page

**Response:**
```json
{
  "success": true,
  "companies": [...],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 45,
    "pages": 3
  }
}
```

## 📊 System Management Endpoints

### 1. System Statistics
**GET** `/admin/system/stats`

Get comprehensive system statistics.

**Response:**
```json
{
  "success": true,
  "stats": {
    "database": {
      "total_users": 162,
      "total_companies": 1682,
      "total_sessions": 577,
      "active_sessions": 166
    },
    "tokens": {
      "remaining": 200061,
      "used": 161,
      "purchased": 200155
    },
    "subscriptions": {
      "by_status": {
        "active": 15,
        "none": 146
      },
      "by_tier": {
        "none": 146,
        "starter": 8,
        "business": 5,
        "enterprise": 3
      }
    },
    "companies": {
      "by_type": {
        "B2B": 1200,
        "B2C": 400,
        "Unknown": 82
      },
      "by_category": {
        "Marketing Automation": 45,
        "CRM": 32
      },
      "total_categorized": 105
    },
    "recent_activity": {
      "new_users_week": 12,
      "new_companies_week": 45,
      "active_users_week": 89
    }
  }
}
```

### 2. Admin Dashboard
**GET** `/admin/dashboard`

Get admin dashboard overview.

**Response:**
```json
{
  "success": true,
  "dashboard": {
    "users": {
      "total": 162,
      "active": 150,
      "admins": 3,
      "new_this_month": 25
    },
    "companies": {
      "total": 1682,
      "active": 1650,
      "new_this_month": 120
    },
    "tokens": {
      "remaining": 200061,
      "used": 161,
      "purchased": 200155
    },
    "subscriptions": {
      "active": 15,
      "canceled": 2
    },
    "recent_users": [...],
    "recent_companies": [...]
  }
}
```

### 3. System Health
**GET** `/admin/system/health`

Get comprehensive system health check.

**Response:**
```json
{
  "success": true,
  "health": {
    "database": "healthy",
    "sessions": {
      "total": 577,
      "expired": 411,
      "healthy": 166
    },
    "users": {
      "total": 162,
      "active_week": 89,
      "activity_rate": 54.94
    },
    "companies": {
      "total": 1682,
      "with_ai_analysis": 1200,
      "with_apify_data": 1500,
      "data_coverage": 89.18
    },
    "timestamp": "2024-01-20T16:00:00Z"
  }
}
```

### 4. System Cleanup
**POST** `/admin/system/cleanup`

Perform system cleanup tasks.

**Request Body:**
```json
{
  "type": "sessions"
}
```

**Cleanup Types:**
- `sessions`: Clean expired sessions
- `all`: Perform all cleanup operations

**Response:**
```json
{
  "success": true,
  "results": {
    "sessions": {
      "cleaned": 411,
      "remaining": 166
    }
  }
}
```

## 🔑 Token Management Endpoints

### 1. Add Tokens
**POST** `/admin/tokens/add`

Add tokens to a user account.

**Request Body:**
```json
{
  "user_id": 123,
  "tokens": 100,
  "reason": "Admin bonus"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Added 100 tokens to user account",
  "user": {
    "id": 123,
    "tokens_remaining": 200,
    "tokens_purchased": 250
  }
}
```

### 2. Get User Tokens
**GET** `/admin/users/tokens`

Get token usage information for all users.

**Response:**
```json
{
  "success": true,
  "users": [
    {
      "id": 123,
      "email": "john@example.com",
      "tokens_remaining": 200,
      "tokens_used": 50,
      "tokens_purchased": 250
    }
  ]
}
```

## 🎯 Frontend Integration Guide

### Authentication
```javascript
// Set admin session token
const adminToken = 'your_admin_session_token';
const headers = {
  'Authorization': `Bearer ${adminToken}`,
  'Content-Type': 'application/json'
};
```

### Example: Create User
```javascript
const createUser = async (userData) => {
  try {
    const response = await fetch('/admin/users', {
      method: 'POST',
      headers,
      body: JSON.stringify(userData)
    });
    
    const result = await response.json();
    
    if (result.success) {
      console.log('User created:', result.user);
      console.log('Subscription details:', result.subscription_details);
    } else {
      console.error('Error:', result.error);
    }
  } catch (error) {
    console.error('Request failed:', error);
  }
};

// Usage
createUser({
  username: 'new_user',
  email: 'user@example.com',
  password: 'SecurePass123!',
  subscription_tier: 'business',
  subscription_status: 'active',
  tokens_remaining: 100
});
```

### Example: Update Company Category
```javascript
const updateCompanyCategory = async (companyId, categoryData) => {
  try {
    const response = await fetch(`/admin/companies/${companyId}`, {
      method: 'PUT',
      headers,
      body: JSON.stringify({
        standardized_category: categoryData
      })
    });
    
    const result = await response.json();
    
    if (result.success) {
      console.log('Company updated:', result.company);
      console.log('Updated fields:', result.updated_fields);
    } else {
      console.error('Error:', result.error);
    }
  } catch (error) {
    console.error('Request failed:', error);
  }
};

// Usage
updateCompanyCategory(789, {
  name: 'Customer Relationship Management',
  source: 'admin_override',
  saas_type: 'B2B'
});
```

### Example: Bulk Operations
```javascript
const bulkUpdateUsers = async (userIds, updates) => {
  try {
    const response = await fetch('/admin/users/bulk-update', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        user_ids: userIds,
        updates: updates
      })
    });
    
    const result = await response.json();
    
    if (result.success) {
      console.log(`Updated ${result.updated_users.length} users`);
      console.log('Failed updates:', result.failed_updates);
    } else {
      console.error('Error:', result.error);
    }
  } catch (error) {
    console.error('Request failed:', error);
  }
};

// Usage
bulkUpdateUsers([123, 124, 125], {
  subscription_tier: 'business',
  tokens_remaining: 200
});
```

### Example: System Statistics Dashboard
```javascript
const loadSystemStats = async () => {
  try {
    const response = await fetch('/admin/system/stats', {
      headers
    });
    
    const result = await response.json();
    
    if (result.success) {
      const stats = result.stats;
      
      // Update dashboard UI
      document.getElementById('total-users').textContent = stats.database.total_users;
      document.getElementById('total-companies').textContent = stats.database.total_companies;
      document.getElementById('active-sessions').textContent = stats.database.active_sessions;
      
      // Update subscription charts
      updateSubscriptionChart(stats.subscriptions.by_tier);
      updateCompanyChart(stats.companies.by_category);
      
    } else {
      console.error('Error:', result.error);
    }
  } catch (error) {
    console.error('Request failed:', error);
  }
};
```

## 🚨 Error Handling

All endpoints return consistent error responses:

```json
{
  "error": "Error message",
  "detail": "Detailed error information"
}
```

**Common HTTP Status Codes:**
- `200`: Success
- `201`: Created
- `400`: Bad Request (validation error)
- `401`: Unauthorized (not authenticated)
- `403`: Forbidden (not admin)
- `404`: Not Found
- `500`: Internal Server Error

## 📝 Best Practices

1. **Always validate input** on the frontend before sending requests
2. **Handle errors gracefully** and show user-friendly messages
3. **Use pagination** for large datasets (users, companies)
4. **Implement search and filtering** for better user experience
5. **Cache frequently accessed data** like system statistics
6. **Log admin actions** for audit purposes
7. **Use bulk operations** for multiple updates to improve performance

## 🔒 Security Notes

- All admin endpoints require admin privileges
- Session tokens expire automatically
- Input validation is performed on both frontend and backend
- Database operations use parameterized queries
- Admin actions are logged for audit trails

---

**Last Updated**: January 2024  
**Version**: 2.0  
**Maintainer**: Zelta Development Team
