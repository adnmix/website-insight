# Google OAuth Frontend Fix

## 🚨 **Issue: "Google ID token required" Error**

The backend is working correctly, but the frontend is not sending the required data format.

## ✅ **Backend Status: WORKING**
- Route: `https://dev.zeltadata.com/auth/google` ✅
- Route: `https://dev.zeltadata.com/auth/google/login` ✅
- Data format validation: ✅
- Google OAuth verification: ✅

## 🔧 **Frontend Fix Required**

### **Current Error:**
```
Request URL: https://dev.zeltadata.com/auth/google
Status Code: 400 Bad Request
Error: "Google ID token required"
```

### **Required Data Format:**
```json
{
  "id_token": "your_google_id_token_here"
}
```

## 🛠️ **Frontend Code Fix**

### **1. Google Sign-In Component**

**File:** `src/components/GoogleSignIn.jsx`

```javascript
const handleCredentialResponse = async (response) => {
  setIsLoading(true);
  
  try {
    // ✅ CORRECT: Send to /auth/google with id_token
    const result = await fetch(`${process.env.REACT_APP_BACKEND_URL}/auth/google`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        id_token: response.credential  // ← This is the key!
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
```

### **2. Environment Variables**

**File:** `.env`

```env
REACT_APP_BACKEND_URL=https://dev.zeltadata.com
REACT_APP_GOOGLE_CLIENT_ID=your_google_client_id_here
```

### **3. Google OAuth Configuration**

**File:** `src/components/GoogleSignIn.jsx`

```javascript
useEffect(() => {
  // Load Google OAuth script
  const script = document.createElement('script');
  script.src = 'https://accounts.google.com/gsi/client';
  script.async = true;
  script.defer = true;
  document.body.appendChild(script);

  script.onload = () => {
    window.google.accounts.id.initialize({
      client_id: process.env.REACT_APP_GOOGLE_CLIENT_ID,
      callback: handleCredentialResponse,
    });

    window.google.accounts.id.renderButton(
      document.getElementById('google-signin-button'),
      { theme: 'outline', size: 'large' }
    );
  };

  return () => {
    if (document.body.contains(script)) {
      document.body.removeChild(script);
    }
  };
}, []);
```

## 🚫 **Common Mistakes to Avoid**

### **❌ Wrong: Missing id_token field**
```javascript
body: JSON.stringify({
  token: response.credential  // Wrong field name!
})
```

### **❌ Wrong: Wrong endpoint**
```javascript
fetch(`${process.env.REACT_APP_BACKEND_URL}/auth/google/login`, {  // Wrong endpoint!
```

### **❌ Wrong: No data sent**
```javascript
body: JSON.stringify({})  // Empty object!
```

### **❌ Wrong: Wrong content type**
```javascript
headers: {
  'Content-Type': 'text/plain',  // Wrong content type!
}
```

## ✅ **Correct Implementation**

### **✅ Right: Complete working example**
```javascript
const handleCredentialResponse = async (response) => {
  try {
    const result = await fetch(`${process.env.REACT_APP_BACKEND_URL}/auth/google`, {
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
      // Handle successful login
      localStorage.setItem('session_token', data.session_token);
      localStorage.setItem('user', JSON.stringify(data.user));
      // Redirect or update UI
    } else {
      // Handle error
      console.error('Login failed:', data.message);
    }
  } catch (error) {
    console.error('Network error:', error);
  }
};
```

## 🧪 **Testing**

### **1. Test with PowerShell:**
```powershell
Invoke-RestMethod -Uri "https://dev.zeltadata.com/auth/google" -Method POST -ContentType "application/json" -Body '{"id_token": "test_token"}'
```

### **2. Expected Response:**
```json
{
  "error": "Google authentication failed",
  "message": "Invalid Google token"
}
```

**Note:** This error is expected with a fake token. A real Google ID token will work.

## 🎯 **Summary**

**Problem:** Frontend not sending `id_token` field  
**Solution:** Ensure frontend sends `{"id_token": response.credential}`  
**Status:** Backend ✅ Working, Frontend ❌ Needs fix

---

**Backend Team:** No changes needed  
**Frontend Team:** Update data format to include `id_token` field
