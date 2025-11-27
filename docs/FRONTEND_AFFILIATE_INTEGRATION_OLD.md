# Frontend Affiliate Integration Guide

## Overview
This document outlines the frontend changes required to support the affiliate tracking system. The system captures UTM parameters, referral codes, and tracks conversions through cookies and API calls.

## Landing Page to App Flow

### How UTM Preservation Works

1. **User clicks affiliate link** → Lands on Webflow LP with UTM params
2. **LP captures UTM params** → Stores in sessionStorage/cookies
3. **User clicks "Go to App"** → LP redirects with UTM params preserved
4. **App receives UTM params** → Processes affiliate attribution
5. **User registers/converts** → Commission credited to affiliate

### Complete Webflow Footer Code

**Copy and paste this entire code block into your Webflow landing page:**

**Page Settings → Custom Code → Footer Code:**

```javascript
<!-- Zelta Affiliate Tracking System - Complete Footer Code -->
<script>
(function() {
  'use strict';

  // Configuration - Update these values for your setup
  const CONFIG = {
    appUrl: 'https://app.zeltadata.com',  // Your main app URL
    buttonClass: 'button_cta_toapp',      // Your CTA button class (matches your HTML)
    cookieExpiryDays: 30                  // Days to keep affiliate data
  };

  // Utility function to get URL parameters
  function getUrlParams() {
    return new URLSearchParams(window.location.search);
  }

  // Capture UTM parameters and referral codes
  function captureAffiliateData() {
    const urlParams = getUrlParams();
    const affiliateData = {
      utm_source: urlParams.get('utm_source'),
      utm_medium: urlParams.get('utm_medium'),
      utm_campaign: urlParams.get('utm_campaign'),
      utm_content: urlParams.get('utm_content'),
      ref: urlParams.get('ref'),
      timestamp: Date.now(),
      landing_page: window.location.href
    };

    // Only store if we have actual affiliate data
    const hasData = Object.values(affiliateData).some(value =>
      value !== null && value !== undefined && value !== ''
    );

    if (hasData) {
      // Store in sessionStorage (survives page refreshes)
      try {
        sessionStorage.setItem('affiliateData', JSON.stringify(affiliateData));
        console.log('✅ Affiliate data captured and stored in sessionStorage');
      } catch (e) {
        console.warn('⚠️ Failed to store in sessionStorage:', e);
      }

      // Also store in cookie (survives browser sessions)
      try {
        const cookieData = JSON.stringify(affiliateData);
        const expires = new Date();
        expires.setDate(expires.getDate() + CONFIG.cookieExpiryDays);
        document.cookie = `affiliate_data=${encodeURIComponent(cookieData)};expires=${expires.toUTCString()};path=/;SameSite=Lax`;
        console.log('✅ Affiliate data stored in cookie');
      } catch (e) {
        console.warn('⚠️ Failed to store cookie:', e);
      }

      return affiliateData;
    }

    return null;
  }

  // Get stored affiliate data (from sessionStorage or cookie)
  function getStoredAffiliateData() {
    // First try sessionStorage
    try {
      const sessionData = sessionStorage.getItem('affiliateData');
      if (sessionData) {
        const parsed = JSON.parse(sessionData);
        console.log('📋 Retrieved affiliate data from sessionStorage');
        return parsed;
      }
    } catch (e) {
      console.warn('⚠️ Failed to retrieve from sessionStorage:', e);
    }

    // Fallback to cookie
    try {
      const cookies = document.cookie.split(';');
      for (let cookie of cookies) {
        const [name, value] = cookie.trim().split('=');
        if (name === 'affiliate_data') {
          const parsed = JSON.parse(decodeURIComponent(value));
          console.log('🍪 Retrieved affiliate data from cookie');
          return parsed;
        }
      }
    } catch (e) {
      console.warn('⚠️ Failed to retrieve from cookie:', e);
    }

    return null;
  }

  // Build app URL with affiliate parameters
  function buildAppUrl(affiliateData) {
    let appUrl = CONFIG.appUrl;

    if (affiliateData) {
      const params = new URLSearchParams();
      Object.entries(affiliateData).forEach(([key, value]) => {
        // Skip internal fields
        if (value && !['timestamp', 'landing_page'].includes(key)) {
          params.set(key, value);
        }
      });

      if (params.toString()) {
        appUrl += '?' + params.toString();
        console.log('🔗 App URL with affiliate params:', appUrl);
      }
    }

    return appUrl;
  }

  // Handle CTA button clicks
  function handleButtonClick(e) {
    console.log('🎯 CTA button clicked - Event type:', e.type);
    console.log('🎯 Button target:', e.target);
    console.log('🎯 Current target:', e.currentTarget);

    // Prevent all default behaviors
    e.preventDefault();
    e.stopImmediatePropagation();
    e.stopPropagation();
    e.returnValue = false;

    const affiliateData = getStoredAffiliateData();
    console.log('📋 Affiliate data for redirect:', affiliateData);

    const appUrl = buildAppUrl(affiliateData);
    console.log('🔗 Final redirect URL:', appUrl);

    // Force redirect after a tiny delay
    setTimeout(() => {
      console.log('🚀 Executing redirect to:', appUrl);
      window.location.replace(appUrl);
    }, 10);
  }

  // Initialize the affiliate tracking system
  function initAffiliateTracking() {
    console.log('🚀 Initializing Zelta Affiliate Tracking System...');

    // Capture affiliate data on page load
    const capturedData = captureAffiliateData();

    // Find and attach click handlers to CTA buttons
    const ctaButtons = document.querySelectorAll(`.${CONFIG.buttonClass}`);

    if (ctaButtons.length > 0) {
      console.log(`✅ Found ${ctaButtons.length} CTA button(s) with class .${CONFIG.buttonClass}`);

      ctaButtons.forEach((button, index) => {
        // Log button details for debugging
        console.log(`🎯 Button ${index + 1} details:`, {
          tagName: button.tagName,
          href: button.href || 'No href',
          textContent: button.textContent?.trim(),
          allClasses: button.className
        });

        // Remove any existing click handlers first
        button.removeEventListener('click', handleButtonClick);
        // Add new click handler with multiple event types for better compatibility
        button.addEventListener('click', handleButtonClick, { capture: true, passive: false });
        button.addEventListener('mousedown', handleButtonClick, { capture: true });
        console.log(`🎯 Attached click handler to button ${index + 1}`);

        // Override the href to prevent default navigation
        if (button.tagName === 'A') {
          const originalHref = button.href;
          button.setAttribute('data-original-href', originalHref);
          button.href = '#affiliate-redirect';
        }
      });
    } else {
      console.warn(`⚠️ No buttons found with class .${CONFIG.buttonClass}`);
      console.log('💡 Make sure your CTA button has the class:', CONFIG.buttonClass);
      console.log('🔍 Your button HTML examples:');
      console.log('  <a href="https://app.zeltadata.com" class="button_cta_toapp w-button">Get started</a>');
      console.log('  <a href="https://app.zeltadata.com" class="button_cta_toapp absolute_nav log_in pc w-button">Log in</a>');

      // Debug: Show all buttons on page
      const allButtons = document.querySelectorAll('a[href*="app.zeltadata"], button');
      if (allButtons.length > 0) {
        console.log('📋 All buttons/links found on page:');
        allButtons.forEach((btn, i) => {
          console.log(`  ${i + 1}. ${btn.tagName} - "${btn.textContent?.trim()}" - classes: "${btn.className}"`);
        });
      }
    }

    // Log current affiliate data for debugging
    const storedData = getStoredAffiliateData();
    if (storedData) {
      console.log('📊 Current affiliate data:', storedData);
    }
  }

  // Error handling wrapper
  function safeInit() {
    try {
      initAffiliateTracking();
    } catch (error) {
      console.error('❌ Zelta Affiliate Tracking initialization failed:', error);
    }
  }

  // Initialize when DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', safeInit);
  } else {
    safeInit();
  }

  // Expose functions globally for debugging (optional)
  window.ZeltaAffiliate = {
    getData: getStoredAffiliateData,
    clearData: () => {
      sessionStorage.removeItem('affiliateData');
      document.cookie = 'affiliate_data=;expires=Thu, 01 Jan 1970 00:00:00 GMT;path=/';
      console.log('🧹 Affiliate data cleared');
    },
    testRedirect: () => {
      const data = getStoredAffiliateData();
      const url = buildAppUrl(data);
      console.log('🧪 Test redirect URL:', url);
      return url;
    }
  };

})();
</script>
<!-- End Zelta Affiliate Tracking System -->
```

## 1. URL Parameter Handling

### Capture UTM Parameters on Page Load
```javascript
// Capture UTM parameters and referral codes
function captureAffiliateParams() {
  const urlParams = new URLSearchParams(window.location.search);
  const affiliateData = {
    utm_source: urlParams.get('utm_source'),
    utm_medium: urlParams.get('utm_medium'),
    utm_campaign: urlParams.get('utm_campaign'),
    utm_content: urlParams.get('utm_content'),
    ref: urlParams.get('ref')
  };

  // Store in sessionStorage for form submission
  if (Object.values(affiliateData).some(value => value !== null)) {
    sessionStorage.setItem('affiliateData', JSON.stringify(affiliateData));
  }

  return affiliateData;
}

// Call on page load
document.addEventListener('DOMContentLoaded', captureAffiliateParams);
```

## 2. Registration Form Integration

### Modify Registration API Calls
```javascript
// Update registration function to include affiliate data
async function registerUser(userData) {
  const affiliateData = JSON.parse(sessionStorage.getItem('affiliateData') || '{}');

  // Include affiliate parameters in registration URL
  const registrationUrl = new URL('/auth/register', window.location.origin);

  // Add UTM parameters to URL
  Object.entries(affiliateData).forEach(([key, value]) => {
    if (value) registrationUrl.searchParams.set(key, value);
  });

  try {
    const response = await fetch(registrationUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(userData)
    });

    const result = await response.json();

    if (response.ok) {
      // Clear affiliate data after successful registration
      sessionStorage.removeItem('affiliateData');
    }

    return result;
  } catch (error) {
    console.error('Registration error:', error);
    return { error: 'Registration failed' };
  }
}
```

## 3. Google OAuth Integration

### Modify Google OAuth Flow
```javascript
// Update Google OAuth URL generation
function generateGoogleAuthUrl() {
  const affiliateData = JSON.parse(sessionStorage.getItem('affiliateData') || '{}');
  let authUrl = '/auth/google/login';

  // Add affiliate parameters to Google OAuth URL
  const params = new URLSearchParams();
  Object.entries(affiliateData).forEach(([key, value]) => {
    if (value) params.set(key, value);
  });

  if (params.toString()) {
    authUrl += '?' + params.toString();
  }

  return authUrl;
}
```

## 4. Cookie Management

### Handle Affiliate Cookies (Optional Enhancement)
```javascript
// Read affiliate cookie for attribution
function getAffiliateCookie() {
  const cookies = document.cookie.split(';');
  for (let cookie of cookies) {
    const [name, value] = cookie.trim().split('=');
    if (name === 'affiliate_data') {
      try {
        return JSON.parse(decodeURIComponent(value));
      } catch (e) {
        return null;
      }
    }
  }
  return null;
}

// Use cookie data if no URL parameters
function getAffiliateData() {
  let affiliateData = JSON.parse(sessionStorage.getItem('affiliateData') || '{}');

  if (!Object.values(affiliateData).some(value => value)) {
    affiliateData = getAffiliateCookie() || {};
  }

  return affiliateData;
}
```

## 5. Admin Interface Components

### Affiliate Management Dashboard
```javascript
// Admin component to manage affiliates
class AffiliateManager extends React.Component {
  state = {
    affiliates: [],
    payouts: []
  };

  componentDidMount() {
    this.loadAffiliates();
    this.loadPayouts();
  }

  loadAffiliates = async () => {
    try {
      const response = await fetch('/admin/affiliates', {
        headers: {
          'Authorization': `Bearer ${this.props.adminToken}`
        }
      });
      const data = await response.json();
      this.setState({ affiliates: data.affiliates });
    } catch (error) {
      console.error('Failed to load affiliates:', error);
    }
  };

  createAffiliate = async (affiliateData) => {
    try {
      const response = await fetch('/admin/affiliates', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${this.props.adminToken}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(affiliateData)
      });
      const result = await response.json();
      if (result.success) {
        this.loadAffiliates(); // Refresh list
      }
    } catch (error) {
      console.error('Failed to create affiliate:', error);
    }
  };

  processCommissions = async () => {
    try {
      const response = await fetch('/admin/process-commissions', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${this.props.adminToken}`
        }
      });
      const result = await response.json();
      alert(`Processed ${result.processed_commissions.length} commission payouts`);
    } catch (error) {
      console.error('Failed to process commissions:', error);
    }
  };

  render() {
    return (
      <div className="affiliate-manager">
        <h2>Affiliate Management</h2>

        {/* Create Affiliate Form */}
        <div className="create-affiliate">
          <h3>Create New Affiliate</h3>
          <form onSubmit={this.handleCreateAffiliate}>
            <input name="name" placeholder="Affiliate Name" required />
            <input name="email" type="email" placeholder="Email" required />
            <input name="referral_code" placeholder="Referral Code" required />
            <input name="commission_rate" type="number" step="0.01" placeholder="Commission Rate (0.20 = 20%)" />
            <select name="platform">
              <option value="">Select Platform</option>
              <option value="youtube">YouTube</option>
              <option value="tiktok">TikTok</option>
              <option value="instagram">Instagram</option>
              <option value="twitter">Twitter</option>
            </select>
            <button type="submit">Create Affiliate</button>
          </form>
        </div>

        {/* Affiliates List */}
        <div className="affiliates-list">
          <h3>Current Affiliates</h3>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Referral Code</th>
                <th>Commission Rate</th>
                <th>Signups</th>
                <th>Conversions</th>
                <th>Pending Commission</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {this.state.affiliates.map(affiliate => (
                <tr key={affiliate.id}>
                  <td>{affiliate.name}</td>
                  <td>{affiliate.referral_code}</td>
                  <td>{(affiliate.commission_rate * 100).toFixed(1)}%</td>
                  <td>{affiliate.total_signups}</td>
                  <td>{affiliate.total_conversions}</td>
                  <td>${affiliate.pending_commission.toFixed(2)}</td>
                  <td>
                    <button onClick={() => this.viewAffiliateStats(affiliate.id)}>
                      View Stats
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Process Commissions Button */}
        <div className="commission-actions">
          <button onClick={this.processCommissions} className="primary">
            Process Pending Commissions
          </button>
        </div>
      </div>
    );
  }
}
```

## 6. Affiliate Link Generation

### Create Affiliate Link Builder
```javascript
// Generate affiliate links for sharing
function generateAffiliateLink(baseUrl, affiliateCode, utmParams = {}) {
  const url = new URL(baseUrl);

  // Add referral code
  url.searchParams.set('ref', affiliateCode);

  // Add UTM parameters
  const defaultUtmParams = {
    utm_source: 'affiliate',
    utm_medium: 'referral',
    utm_campaign: affiliateCode,
    ...utmParams
  };

  Object.entries(defaultUtmParams).forEach(([key, value]) => {
    url.searchParams.set(key, value);
  });

  return url.toString();
}

// Example usage
const affiliateLink = generateAffiliateLink(
  'https://yourapp.com/auth/register',
  'TECHGURU123',
  { utm_content: 'youtube_video' }
);
// Result: https://yourapp.com/auth/register?ref=TECHGURU123&utm_source=affiliate&utm_medium=referral&utm_campaign=TECHGURU123&utm_content=youtube_video
```

## 7. Error Handling & Validation

### Add Affiliate Parameter Validation
```javascript
// Validate affiliate parameters
function validateAffiliateParams(params) {
  const errors = [];

  if (params.referral_code && params.referral_code.length > 50) {
    errors.push('Referral code too long (max 50 characters)');
  }

  if (params.commission_rate && (params.commission_rate < 0 || params.commission_rate > 1)) {
    errors.push('Commission rate must be between 0 and 1');
  }

  return errors;
}

// Display validation errors
function displayValidationErrors(errors) {
  const errorContainer = document.getElementById('affiliate-errors');
  errorContainer.innerHTML = errors.map(error =>
    `<div class="error-message">${error}</div>`
  ).join('');
}
```

## 8. Testing Checklist

### Frontend Testing Requirements
- [ ] UTM parameters captured correctly from URL
- [ ] Affiliate data stored in sessionStorage
- [ ] Registration API calls include UTM parameters
- [ ] Google OAuth flow preserves affiliate data
- [ ] Affiliate cookies handled properly
- [ ] Admin interface loads affiliate data
- [ ] Affiliate creation form works
- [ ] Commission processing functions correctly
- [ ] Error handling displays appropriate messages
- [ ] Affiliate link generation works
- [ ] Mobile responsiveness maintained

## 9. Performance Considerations

### Optimize Affiliate Tracking
```javascript
// Lazy load affiliate tracking code
function initAffiliateTracking() {
  // Only load if user might be coming from affiliate
  if (window.location.search.includes('ref=') ||
      window.location.search.includes('utm_') ||
      document.cookie.includes('affiliate_data')) {

    import('./affiliate-tracking.js')
      .then(module => {
        module.init();
      })
      .catch(error => {
        console.warn('Affiliate tracking failed to load:', error);
      });
  }
}

// Call on page load
document.addEventListener('DOMContentLoaded', initAffiliateTracking);
```

## 10. Security Considerations

### Validate Affiliate Data
- Always validate affiliate codes server-side
- Use HTTPS for all affiliate links
- Implement rate limiting on affiliate endpoints
- Sanitize user inputs in admin forms
- Use secure cookies for affiliate data

## Webflow Implementation Steps

### Step 1: Add Custom Code to Landing Page
1. Go to **Page Settings** → **Custom Code** → **Footer Code**
2. Paste the JavaScript code above
3. Save and publish

### Step 2: Update CTA Buttons
1. Add class `button_cta_toapp` to your call-to-action buttons that go to the app
2. The script will automatically attach click handlers to buttons with this class
3. Make sure your button has this exact class name (case-sensitive)
4. Your button HTML should look like: `<a href="https://app.zeltadata.com" class="button_cta_toapp w-button">Get started</a>`

### Step 3: Test the Flow
1. Visit your landing page with UTM parameters:
   ```
   https://yourlandingpage.com?utm_source=youtube&utm_medium=video&ref=TECHGURU123
   ```
2. Click your CTA button
3. Verify the app receives the UTM parameters in the URL

### Alternative: Manual Button Links
If you prefer not to use custom code, you can manually update button links in Webflow:

```
Button URL: https://app.zeltadata.com?utm_source=youtube&utm_medium=video&ref=TECHGURU123
```

**Note:** This won't be dynamic - you'll need to manually update each button link with the appropriate UTM parameters.

## UTM Parameter Examples

### Affiliate Links for UGC Creators:
```
https://yourlp.com?utm_source=youtube&utm_medium=video&utm_campaign=summer_launch&ref=CREATOR123
https://yourlp.com?utm_source=tiktok&utm_medium=story&ref=INFLUENCER456
https://yourlp.com?utm_source=instagram&utm_medium=reel&ref=CONTENT789
```

### Simple Referral Links:
```
https://yourlp.com?ref=TECHGURU123
https://yourlp.com?ref=SAASINSIDER456
```

## API Endpoints Reference

### Affiliate Endpoints
- `GET /admin/affiliates` - List all affiliates
- `POST /admin/affiliates` - Create new affiliate
- `PUT /admin/affiliates/<id>` - Update affiliate
- `GET /admin/affiliates/<id>/stats` - Get affiliate statistics
- `POST /admin/process-commissions` - Process pending commissions
- `GET /admin/payouts` - List all payouts
- `POST /admin/create-sample-affiliates` - Create sample affiliates

### Registration Endpoints
- `POST /auth/register` - User registration (supports UTM params)
- `POST /auth/google/login` - Google OAuth (supports UTM params)

## Implementation Priority

1. **High Priority**: URL parameter capture and registration integration
2. **Medium Priority**: Google OAuth affiliate parameter support
3. **Medium Priority**: Basic admin affiliate management
4. **Low Priority**: Advanced analytics and reporting features
5. **Low Priority**: Performance optimizations and lazy loading

---

**Note**: All changes should maintain backward compatibility and include proper error handling. Test thoroughly across different browsers and devices.
