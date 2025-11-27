# Simple Affiliate System

## Overview
This is a clean, simple affiliate tracking system that tracks user registrations and payments per affiliate. No complex calculations - just basic tracking for manual review.

## Features
- ✅ UTM parameter capture and storage
- ✅ Referral code linking
- ✅ Basic affiliate management
- ✅ User attribution tracking
- ✅ Simple admin interface

## API Endpoints

### Affiliate Management
- `GET /admin/affiliates` - List all affiliates
- `POST /admin/affiliates` - Create new affiliate
- `PUT /admin/affiliates/<id>` - Update affiliate
- `GET /admin/affiliates/<id>/users` - Get users linked to affiliate

### Usage Examples

#### 1. Create Affiliate
```bash
curl -X POST http://localhost:5000/admin/affiliates \
  -H "Authorization: Bearer YOUR_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "TechGuru",
    "email": "guru@tech.com",
    "referral_code": "TECHGURU123",
    "platform": "youtube",
    "platform_username": "@TechGuru"
  }'
```

#### 2. User Registration with Affiliate
```
http://localhost:5000/auth/register?ref=TECHGURU123&utm_source=youtube
```

#### 3. View Affiliate Users
```bash
curl http://localhost:5000/admin/affiliates/1/users \
  -H "Authorization: Bearer YOUR_ADMIN_TOKEN"
```

## Database Schema

### Affiliates Table
- `id` - Primary key
- `name` - Affiliate name
- `email` - Contact email
- `referral_code` - Unique referral code
- `platform` - Platform (youtube, tiktok, etc.)
- `platform_username` - @Username
- `is_active` - Active status
- `created_at` - Creation timestamp

### Users Table (Extended)
- `affiliate_id` - Links to affiliate
- `utm_source`, `utm_medium`, `utm_campaign`, `utm_content` - UTM parameters
- `referral_code` - Referral code used

## Files
- `models.py` - Database models
- `affiliate_tracking.py` - Simple tracking functions
- `app.py` - API endpoints
- `test_simple_affiliate.py` - Test script

## Testing
Run the test script to verify everything works:
```bash
python test_simple_affiliate.py
```

## Manual Review Process
1. Create affiliates via admin interface
2. Affiliates share links with their referral codes
3. Users register using affiliate links
4. Manually check `/admin/affiliates/<id>/users` to see conversions
5. Process payments manually based on user registrations/payments

## Frontend Integration
Use the existing frontend code from `FRONTEND_AFFILIATE_INTEGRATION_OLD.md` but simplify it to only capture `ref` parameter and redirect with it.

## What's Removed (vs Complex System)
- ❌ Commission calculations
- ❌ Automatic payout processing
- ❌ Complex conversion tracking
- ❌ Payout management
- ❌ Advanced analytics
- ❌ Cookie-based delayed attribution

This keeps things simple and manual, perfect for your needs!


