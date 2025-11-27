# Geo-Based Discount API Documentation

## Overview

The Geo-Based Discount API allows you to automatically offer location-based discounts to users from emerging markets. This helps retain customers from price-sensitive regions by offering them a significant discount (70% off by default).

## Endpoint

### Check Discount Eligibility

**URL:** `/api/geo/check-discount`

**Method:** `GET`

**Authentication:** Not required (public endpoint)

**Description:** Determines if a user is eligible for an emerging market discount based on their IP address geolocation.

---

## Request

### Headers

No special headers required. The endpoint automatically detects the user's IP address from:
1. `X-Forwarded-For` header (for users behind proxies/load balancers)
2. `request.remote_addr` (direct connection)

### Example Request

```bash
curl https://dev.zeltadata.com/api/geo/check-discount
```

```javascript
// Frontend example
fetch('https://dev.zeltadata.com/api/geo/check-discount')
  .then(response => response.json())
  .then(data => {
    if (data.eligible) {
      console.log(`${data.discount_percent}% discount available!`);
      console.log(`Use code: ${data.discount_code}`);
    }
  });
```

---

## Response

### Success Response (Eligible User)

**Status Code:** `200 OK`

```json
{
  "eligible": true,
  "country": "IN",
  "country_name": "India",
  "discount_code": "EMERGING70",
  "discount_percent": 70,
  "message": "🎉 Special 70% discount for India!",
  "ip": "103.21.124.0",
  "currency": "INR",
  "region": "Maharashtra"
}
```

### Success Response (Not Eligible)

**Status Code:** `200 OK`

```json
{
  "eligible": false,
  "country": "US",
  "country_name": "United States",
  "discount_code": null,
  "discount_percent": 0,
  "message": null,
  "ip": "8.8.8.8",
  "currency": "USD",
  "region": "California"
}
```

### Local Development Response

**Status Code:** `200 OK`

```json
{
  "eligible": false,
  "country": "US",
  "country_name": "United States",
  "discount_code": null,
  "discount_percent": 0,
  "message": null,
  "ip": "127.0.0.1",
  "note": "Local development IP detected"
}
```

### Error Response

**Status Code:** `500 Internal Server Error` or `200 OK` (with error field)

```json
{
  "eligible": false,
  "error": "Geolocation service unavailable",
  "message": "Unable to verify location at this time"
}
```

---

## Response Fields

| Field | Type | Description |
|-------|------|-------------|
| `eligible` | boolean | Whether the user is eligible for the discount |
| `country` | string | ISO 3166-1 alpha-2 country code (e.g., "IN", "US") |
| `country_name` | string | Full country name (e.g., "India", "United States") |
| `discount_code` | string\|null | Discount code to use (e.g., "EMERGING70") or null if not eligible |
| `discount_percent` | number | Discount percentage (70 if eligible, 0 otherwise) |
| `message` | string\|null | User-friendly message about the discount |
| `ip` | string | The IP address used for geolocation |
| `currency` | string | Local currency code (e.g., "INR", "USD") |
| `region` | string | Geographic region within the country |
| `error` | string | (Optional) Error message if something went wrong |
| `note` | string | (Optional) Additional information (e.g., for local dev) |

---

## Eligible Countries

The following countries are eligible for the 70% emerging market discount:

### South Asia
- 🇮🇳 India (IN)
- 🇵🇰 Pakistan (PK)
- 🇧🇩 Bangladesh (BD)
- 🇱🇰 Sri Lanka (LK)
- 🇳🇵 Nepal (NP)

### Southeast Asia
- 🇻🇳 Vietnam (VN)
- 🇵🇭 Philippines (PH)
- 🇮🇩 Indonesia (ID)
- 🇹🇭 Thailand (TH)
- 🇲🇾 Malaysia (MY)

### Africa
- 🇳🇬 Nigeria (NG)
- 🇪🇬 Egypt (EG)
- 🇲🇦 Morocco (MA)
- 🇰🇪 Kenya (KE)
- 🇬🇭 Ghana (GH)
- 🇿🇦 South Africa (ZA)

### Latin America
- 🇦🇷 Argentina (AR)
- 🇨🇴 Colombia (CO)
- 🇵🇪 Peru (PE)
- 🇨🇱 Chile (CL)
- 🇲🇽 Mexico (MX)
- 🇧🇷 Brazil (BR)

### Eastern Europe
- 🇹🇷 Turkey (TR)
- 🇺🇦 Ukraine (UA)
- 🇷🇴 Romania (RO)
- 🇧🇬 Bulgaria (BG)

To modify this list, edit the `ELIGIBLE_DISCOUNT_COUNTRIES` array in `app.py`.

---

## Frontend Integration

### React Example

```typescript
import { useState, useEffect } from 'react';

interface DiscountInfo {
  eligible: boolean;
  country: string;
  country_name: string;
  discount_code: string | null;
  discount_percent: number;
  message: string | null;
}

export function useGeoDiscount() {
  const [discountInfo, setDiscountInfo] = useState<DiscountInfo | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('https://dev.zeltadata.com/api/geo/check-discount')
      .then(res => res.json())
      .then(data => {
        setDiscountInfo(data);
        setLoading(false);
      })
      .catch(err => {
        console.error('Failed to check discount:', err);
        setLoading(false);
      });
  }, []);

  return { discountInfo, loading };
}

// Usage in component
function PricingPage() {
  const { discountInfo, loading } = useGeoDiscount();

  if (loading) return <div>Loading...</div>;

  return (
    <div>
      {discountInfo?.eligible && (
        <div className="discount-banner">
          <h3>{discountInfo.message}</h3>
          <p>Use code: <strong>{discountInfo.discount_code}</strong></p>
          <p>{discountInfo.discount_percent}% off all plans!</p>
        </div>
      )}
      {/* Rest of pricing page */}
    </div>
  );
}
```

### Vanilla JavaScript Example

```javascript
// Check discount on page load
window.addEventListener('DOMContentLoaded', async () => {
  try {
    const response = await fetch('https://dev.zeltadata.com/api/geo/check-discount');
    const data = await response.json();
    
    if (data.eligible) {
      // Show discount banner
      const banner = document.createElement('div');
      banner.className = 'discount-banner';
      banner.innerHTML = `
        <h3>${data.message}</h3>
        <p>Use code: <strong>${data.discount_code}</strong></p>
        <p>${data.discount_percent}% off all plans!</p>
      `;
      document.body.prepend(banner);
      
      // Auto-apply discount code to checkout
      localStorage.setItem('discount_code', data.discount_code);
    }
  } catch (error) {
    console.error('Failed to check discount:', error);
  }
});
```

---

## Integration with Stripe Checkout

You can automatically apply the discount code to Stripe checkout:

```python
# In your Stripe checkout creation endpoint
@app.route("/checkout/create-session", methods=["POST"])
def create_checkout_session():
    data = request.json
    discount_code = data.get('discount_code')
    
    # If user has EMERGING70 code, create/retrieve the Stripe coupon
    discounts = []
    if discount_code == 'EMERGING70':
        # Create or retrieve the coupon in Stripe
        try:
            coupon = stripe.Coupon.retrieve('EMERGING70')
        except:
            coupon = stripe.Coupon.create(
                id='EMERGING70',
                percent_off=70,
                duration='forever',
                name='Emerging Market Discount'
            )
        
        discounts = [{'coupon': coupon.id}]
    
    # Create checkout session with discount
    session = stripe.checkout.Session.create(
        # ... other params ...
        discounts=discounts
    )
    
    return jsonify({'sessionId': session.id})
```

---

## Rate Limits

The endpoint uses ipapi.co for geolocation, which has the following limits:

- **Free tier:** 1,000 requests per day
- **No API key required** for basic usage

If you exceed these limits, consider:
1. Caching results in your database by IP
2. Implementing your own IP geolocation database
3. Upgrading to ipapi.co paid tier

---

## Testing

Use the provided test script:

```bash
python test_geo_discount.py
```

Or test manually with curl:

```bash
# Test from your current location
curl https://dev.zeltadata.com/api/geo/check-discount

# Test with specific IP (simulate different location)
curl -H "X-Forwarded-For: 103.21.124.0" https://dev.zeltadata.com/api/geo/check-discount
```

---

## Security Considerations

1. **IP Spoofing:** Users can potentially spoof their IP using VPNs or proxies to get discounts. Consider:
   - Validating against Stripe billing address
   - Requiring phone number verification for the region
   - Monitoring for abuse patterns

2. **Privacy:** The endpoint logs IPs for debugging. Ensure compliance with GDPR/privacy laws.

3. **Caching:** Consider caching geolocation results to reduce API calls and improve performance.

---

## Future Enhancements

Potential improvements:
- [ ] Add database caching for IP lookups
- [ ] Support different discount percentages per country
- [ ] Add discount expiration dates
- [ ] Integrate with user accounts to persist discount eligibility
- [ ] Add A/B testing for discount percentages
- [ ] Support multiple discount tiers (e.g., 50%, 60%, 70%)
- [ ] Add analytics tracking for discount usage

---

## Support

For questions or issues, contact the development team or refer to the main API documentation.






