# 🚀 PRODUCTION MODE - Debug disabled for performance

# Fix Windows console encoding to support emojis
import sys
if sys.platform == 'win32':
    try:
        # Try to set UTF-8 encoding for stdout/stderr
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass  # If it fails, emojis will be stripped but app will still work

import json
import re
import requests
import time
import concurrent.futures
import os
import ipinfo
import csv
import io
import copy
import uuid
import threading
import hashlib
import http.client
from datetime import datetime, timedelta
import math
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from openai import OpenAI
from flask import Flask, request, jsonify, make_response, Response, g
from flask_cors import CORS
from apify_client import ApifyClient
import praw
import stripe
from auth import (
    require_auth, optional_auth, require_admin, require_affiliate_auth,
    register_user, login_user, logout_user, affiliate_login,
    get_user_bookmarks, add_user_bookmark, remove_user_bookmark,
    get_user_search_history, add_search_to_history, cleanup_expired_sessions,
    authenticate_google_token,
    check_user_tokens, can_user_search, use_token_for_search, add_tokens_to_user, get_user_token_usage,
    get_user_from_session, validate_username, validate_email, validate_password
)

def filter_apify_data_for_frontend(apify_data):
    """
    Filter apify_data to remove unnecessary fields that make the response too large.
    Removes: Countries array (not needed for frontend)
    """
    if not apify_data or not isinstance(apify_data, list):
        return apify_data

    print(f"🔧 Filtering apify_data: removing Countries field from {len(apify_data)} items")

    filtered_data = []
    for item in apify_data:
        if isinstance(item, dict):
            # Create a copy and remove the Countries field
            filtered_item = item.copy()
            if 'Countries' in filtered_item:
                print(f"✅ Removed Countries field (contained {len(filtered_item['Countries'])} countries)")
                filtered_item.pop('Countries', None)
            filtered_data.append(filtered_item)
        else:
            filtered_data.append(item)

    return filtered_data

def format_large_numbers_for_frontend(data):
    """
    Format large numbers to prevent frontend crashes and ensure proper display
    """
    def format_number(value):
        if isinstance(value, (int, float)):
            # Check for extremely large values first
            if abs(value) > 1e12:  # 1 trillion
                print(f"⚠️  Warning: Extremely large value detected: {value}")
                # Cap the value to prevent frontend crashes
                if value > 0:
                    return f"{1e12:,.0f}+"  # Show as "1,000,000,000,000+"
                else:
                    return f"-{1e12:,.0f}+"  # Show as "-1,000,000,000,000+"
            # If number is large but not extreme, format it as string with commas
            elif abs(value) > 999999:
                return f"{value:,.0f}"
            # Round to 2 decimal places for currency values
            elif isinstance(value, float) and value != int(value):
                return round(value, 2)
            else:
                return value
        elif isinstance(value, str) and value.isdigit():
            # Convert string numbers to formatted strings if they're large
            num_value = int(value)
            if abs(num_value) > 1e12:  # 1 trillion
                return f"{1e12:,.0f}+"
            elif abs(num_value) > 999999:
                return f"{num_value:,}"
        return value
    
    def check_for_extreme_values(obj):
        """Check for extreme values that might cause frontend crashes"""
        if isinstance(obj, dict):
            for key, value in obj.items():
                if isinstance(value, (int, float)):
                    # Check for extremely large values that might cause JavaScript issues
                    if abs(value) > 1e12:  # 1 trillion
                        print(f"⚠️  Warning: Extremely large value detected in {key}: {value}")
                        # Cap the value to prevent frontend crashes
                        if value > 0:
                            return f"{1e12:,.0f}+"  # Show as "1,000,000,000,000+"
                        else:
                            return f"-{1e12:,.0f}+"  # Show as "-1,000,000,000,000+"
                elif isinstance(value, (dict, list)):
                    check_for_extreme_values(value)
        elif isinstance(obj, list):
            for item in obj:
                check_for_extreme_values(item)
        return None
    
    def format_nested_data(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                # Handle specific fields that commonly cause frontend issues
                if key in ['estimated_mrr', 'estimated_arr', 'very_estimated_mrr', 'very_estimated_arr', 
                          'Visits', 'Visits', 'abv', 'cvr', 'median_visits', 'regular_mean_visits',
                          'geometric_mean_visits', 'monthly_visits_used', 'estimated_avg_price']:
                    obj[key] = format_number(value)
                # Special handling for traffic data that might be extremely large
                elif key in ['EstimatedMonthlyVisits', 'monthly_visits_used'] and isinstance(value, dict):
                    # Format each month's visit count
                    for month_key, visit_count in value.items():
                        if isinstance(visit_count, (int, float)) and abs(visit_count) > 1e12:
                            value[month_key] = f"{1e12:,.0f}+"
                        elif isinstance(visit_count, (int, float)) and abs(visit_count) > 999999:
                            value[month_key] = f"{visit_count:,}"
                elif isinstance(value, (dict, list)):
                    format_nested_data(value)
        elif isinstance(obj, list):
            for item in obj:
                format_nested_data(item)
    
    # Deep copy to avoid modifying original data
    formatted_data = copy.deepcopy(data)

    # Filter apify_data to remove unnecessary fields (like Countries)
    if isinstance(formatted_data, dict):
        # Check for direct apify_data (used in combined analysis)
        if 'apify_data' in formatted_data:
            formatted_data['apify_data'] = filter_apify_data_for_frontend(
                formatted_data['apify_data']
            )
        # Check for nested apify_data (used in some other responses)
        elif 'data' in formatted_data and isinstance(formatted_data['data'], dict) and 'apify_data' in formatted_data['data']:
            formatted_data['data']['apify_data'] = filter_apify_data_for_frontend(
                formatted_data['data']['apify_data']
            )

    format_nested_data(formatted_data)
    
    # Additional safety check for nested structures
    if isinstance(formatted_data, dict) and 'data' in formatted_data:
        if isinstance(formatted_data['data'], dict) and 'ai_analysis' in formatted_data['data']:
            ai_analysis = formatted_data['data']['ai_analysis']
            if isinstance(ai_analysis, dict) and 'metrics' in ai_analysis:
                metrics = ai_analysis['metrics']
                if isinstance(metrics, dict):
                    # Ensure all metric values are properly formatted
                    for key in ['estimated_mrr', 'estimated_arr', 'abv', 'cvr']:
                        if key in metrics:
                            metrics[key] = format_number(metrics[key])
    
    return formatted_data

def validate_data_for_frontend(data):
    """
    Validate that data is safe for frontend consumption
    Returns True if safe, False if potential issues detected
    """
    def check_value(value):
        if isinstance(value, (int, float)):
            # Check for extremely large numbers that might cause issues
            if abs(value) > 1e15:  # 1 quadrillion
                return False
            # Check for NaN or infinite values
            if math.isnan(value) or math.isinf(value):
                return False
        elif isinstance(value, str):
            # Check for extremely long strings
            if len(value) > 10000:
                return False
        return True
    
    def validate_nested(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if not check_value(value):
                    return False
                if isinstance(value, (dict, list)):
                    if not validate_nested(value):
                        return False
        elif isinstance(obj, list):
            for item in obj:
                if not validate_nested(item):
                    return False
        return True
    
    return validate_nested(data)

# ======= Facebook CAPI Helper Functions =======

def hash_user_data(data):
    """
    Hash user data for Facebook CAPI privacy compliance
    """
    if not data:
        return None
    
    # Convert to lowercase and strip whitespace
    data = str(data).lower().strip()
    
    # Hash with SHA256
    return hashlib.sha256(data.encode('utf-8')).hexdigest()

def validate_capi_event(event):
    """
    Validate Facebook CAPI event structure
    """
    required_fields = ['event_name']
    
    # Check required fields
    for field in required_fields:
        if field not in event:
            return False, f"Missing required field: {field}"
    
    # Facebook CAPI requires user_data for proper event matching
    if 'user_data' not in event or not event['user_data']:
        return False, "user_data is required for Facebook CAPI event matching"
    
    # Check for at least one user identifier
    user_data = event['user_data']
    required_user_fields = ['email', 'phone', 'client_ip', 'user_agent', 'fbc', 'fbp']
    has_user_identifier = any(field in user_data and user_data[field] for field in required_user_fields)
    
    if not has_user_identifier:
        return False, "At least one user identifier is required (email, phone, client_ip, user_agent, fbc, or fbp)"
    
    # Validate event_name
    valid_events = [
        'PageView', 'ViewContent', 'Search', 'AddToCart', 'AddToWishlist',
        'InitiateCheckout', 'AddPaymentInfo', 'Purchase', 'Lead',
        'CompleteRegistration', 'Contact', 'CustomizeProduct', 'Donate',
        'FindLocation', 'Schedule', 'StartTrial', 'SubmitApplication',
        'Subscribe'
    ]
    
    if event['event_name'] not in valid_events:
        return False, f"Invalid event_name: {event['event_name']}"
    
    # Validate event_time if provided
    if 'event_time' in event:
        try:
            event_time = int(event['event_time'])
            current_time = int(time.time())
            # Event time should not be more than 7 days old or in the future
            if event_time < (current_time - 604800) or event_time > current_time:
                return False, "event_time should be within the last 7 days and not in the future"
        except (ValueError, TypeError):
            return False, "event_time must be a valid Unix timestamp"
    
    return True, "Valid event"

def prepare_capi_event(event):
    """
    Prepare event data for Facebook CAPI
    """
    prepared_event = {
        'event_name': event['event_name'],
        'event_time': event.get('event_time', int(time.time())),
        'action_source': 'website'
    }
    
    # Add event_id if provided (for deduplication)
    if 'event_id' in event:
        prepared_event['event_id'] = event['event_id']
    
    # Process user_data
    if 'user_data' in event:
        user_data = {}
        
        # Hash sensitive data
        if 'email' in event['user_data']:
            user_data['em'] = hash_user_data(event['user_data']['email'])
        
        if 'phone' in event['user_data']:
            user_data['ph'] = hash_user_data(event['user_data']['phone'])
        
        if 'first_name' in event['user_data']:
            user_data['fn'] = hash_user_data(event['user_data']['first_name'])
        
        if 'last_name' in event['user_data']:
            user_data['ln'] = hash_user_data(event['user_data']['last_name'])
        
        # Add non-sensitive data directly (with proper field mapping)
        if 'client_ip' in event['user_data']:
            user_data['client_ip_address'] = event['user_data']['client_ip']
        
        if 'user_agent' in event['user_data']:
            user_data['client_user_agent'] = event['user_data']['user_agent']
        
        # Support both formats for IP and user agent
        if 'client_ip_address' in event['user_data']:
            user_data['client_ip_address'] = event['user_data']['client_ip_address']
        
        if 'client_user_agent' in event['user_data']:
            user_data['client_user_agent'] = event['user_data']['client_user_agent']
        
        if 'fbc' in event['user_data']:
            user_data['fbc'] = event['user_data']['fbc']
        
        if 'fbp' in event['user_data']:
            user_data['fbp'] = event['user_data']['fbp']
        
        if user_data:
            prepared_event['user_data'] = user_data
    
    # Add custom_data if provided
    if 'custom_data' in event:
        prepared_event['custom_data'] = event['custom_data']
    
    return prepared_event

def send_to_facebook_capi(events, test_event_code=None):
    """
    Send events to Facebook Conversions API
    """
    if not FACEBOOK_PIXEL_ID or not FACEBOOK_ACCESS_TOKEN:
        return {
            'success': False,
            'error': 'Facebook CAPI credentials not configured',
            'events_processed': 0
        }
    
    try:
        # Prepare the payload
        payload = {
            'data': events
        }
        
        # Add test event code if provided
        if test_event_code:
            payload['test_event_code'] = test_event_code
        
        # Make request to Facebook CAPI
        url = f"https://graph.facebook.com/v18.0/{FACEBOOK_PIXEL_ID}/events"
        headers = {
            'Authorization': f'Bearer {FACEBOOK_ACCESS_TOKEN}',
            'Content-Type': 'application/json'
        }
        
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        # Try to parse JSON response
        try:
            result = response.json()
        except ValueError:
            # If JSON parsing fails, use text response
            result = {'error': 'Invalid JSON response', 'text': response.text}
        
        # Log the response for debugging
        if response.status_code != 200:
            logger.error(f"❌ CAPI: Facebook API error - Status: {response.status_code}, Response: {result}")
        
        return {
            'success': response.status_code == 200,
            'status_code': response.status_code,
            'facebook_response': result,
            'events_processed': len(events)
        }
        
    except requests.exceptions.Timeout:
        return {
            'success': False,
            'error': 'Facebook CAPI request timed out',
            'events_processed': 0
        }
    except Exception as e:
        return {
            'success': False,
            'error': f'Facebook CAPI request failed: {str(e)}',
            'events_processed': 0
        }

app = Flask(__name__)
# CORS for production with specific origin
CORS(app,
     resources={r"/*": {
         "origins": ["https://app.ciegle.com", "http://localhost:3000", "http://localhost:8080", "http://localhost:5000"],
         "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
         "allow_headers": ["Content-Type", "Authorization", "X-Requested-With", "Origin", "Accept"]
     }}, 
     supports_credentials=False)

# Add mobile-specific headers
@app.before_request
def add_mobile_headers():
    if request.method == 'OPTIONS':
        response = make_response()
        origin = request.headers.get('Origin')
        allowed_origins = ["https://app.ciegle.com", "http://localhost:3000", "http://localhost:8080", "http://localhost:5000"]
        if origin in allowed_origins:
            response.headers['Access-Control-Allow-Origin'] = origin
        else:
            response.headers['Access-Control-Allow-Origin'] = 'https://app.ciegle.com'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With, Origin, Accept'
        response.headers['Access-Control-Max-Age'] = '86400'
        return response

# Configure logging for production
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('app.log')
    ]
)
logger = logging.getLogger(__name__)

# ======= Config =======
# OpenAI API key
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
if not OPENAI_API_KEY:
    print("WARNING: OPENAI_API_KEY environment variable is required")
    # Don't raise error in development, just warn


# Apify token setup
APIFY_TOKEN = os.getenv("APIFY_API_TOKEN")
if not APIFY_TOKEN:
    print("⚠️  WARNING: APIFY_API_TOKEN is not set in environment")
    # Don't raise error in development, just warn
else:
    apify_client = ApifyClient(APIFY_TOKEN)

# RapidAPI key setup for SimilarWeb
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
if not RAPIDAPI_KEY:
    print("⚠️  WARNING: RAPIDAPI_KEY is not set in environment")
    # Don't raise error in development, just warn

# New Apify Actor Configuration
NEW_APIFY_ACTOR_ID = "NRzGu7xR83tudau6J"
OLD_APIFY_ACTOR_ID = "Brl9Ujb20GGFnppeV"

def transform_new_apify_data(new_data):
    """
    Transform new actor data format to match existing data structure
    This ensures API response format remains unchanged for frontend
    """
    if not new_data or not new_data.get('success'):
        return None
    
    analytics = new_data.get('analytics', {})
    if not analytics:
        return None
        
    raw_response = analytics.get('rawResponse', {})
    
    # Create structure compatible with existing frontend expectations
    transformed = {
        # Basic Info
        "domain": new_data.get('target'),
        "Title": analytics.get('title'),
        "Description": analytics.get('description'),
        "Category": analytics.get('category'),
        "SiteName": analytics.get('siteName'),
        
        # Traffic Data (KEY for MRR calculations)
        "EstimatedMonthlyVisits": analytics.get('estimatedMonthlyVisits', {}),
        
        # Engagement Metrics (ENHANCED - Better quality than old actor)
        "Engagments": raw_response.get('Engagments', {}),
        
        # Rankings (NEW - Not in old actor)
        "GlobalRank": raw_response.get('GlobalRank', {}),
        "CountryRank": raw_response.get('CountryRank', {}),
        "CategoryRank": raw_response.get('CategoryRank', {}),
        
        # Traffic Sources (ENHANCED - More detailed)
        "TrafficSources": analytics.get('trafficSources', {}),
        
        # Geographic Data (NEW)
        "TopCountryShares": raw_response.get('TopCountryShares', [])[:5],
        
        # Keywords (NEW - Extremely valuable)
        "TopKeywords": raw_response.get('TopKeywords', [])[:10],
        
        # Competitors (if available)
        "Competitors": raw_response.get('Competitors', {}),
        
        # Metadata
        "SnapshotDate": raw_response.get('SnapshotDate'),
        "totalMonthlyVisits": analytics.get('totalMonthlyVisits'),
        "LargeScreenshot": raw_response.get('LargeScreenshot'),
        
        # Keep table formats for display
        "monthlyVisitsTable": analytics.get('monthlyVisitsTable'),
        "trafficSourcesTable": analytics.get('trafficSourcesTable'),
        
        # Keep Countries list (limit to avoid huge payloads)
        "Countries": raw_response.get('Countries', [])[:10] if raw_response.get('Countries') else []
    }
    
    return transformed

def get_similarweb_data_from_rapidapi(domain):
    """
    Fetch SimilarWeb traffic data using RapidAPI
    Returns the raw JSON response from SimilarWeb API
    """
    try:
        if not RAPIDAPI_KEY:
            print("❌ RAPIDAPI_KEY not configured")
            return None
        
        print(f"🔍 Fetching SimilarWeb data from RapidAPI for: {domain}")
        
        conn = http.client.HTTPSConnection("similarweb-traffic.p.rapidapi.com")
        
        headers = {
            'x-rapidapi-key': RAPIDAPI_KEY,
            'x-rapidapi-host': "similarweb-traffic.p.rapidapi.com"
        }
        
        conn.request("GET", f"/traffic?domain={domain}", headers=headers)
        
        res = conn.getresponse()
        data = res.read()
        
        if res.status != 200:
            print(f"❌ RapidAPI returned status {res.status}: {res.reason}")
            return None
        
        response_data = json.loads(data.decode("utf-8"))
        print(f"✅ Successfully fetched SimilarWeb data for {domain}")
        return response_data
        
    except Exception as e:
        print(f"❌ Error fetching SimilarWeb data from RapidAPI: {e}")
        import traceback
        traceback.print_exc()
        return None


def get_website_analysis_data(domain):
    """
    Fetch website analysis data using RapidAPI SimilarWeb
    Returns data in the format expected by the existing system
    """
    try:
        print(f"🔍 Fetching website analysis data for: {domain}")

        # Fetch data from RapidAPI SimilarWeb
        rapidapi_data = get_similarweb_data_from_rapidapi(domain)
        
        if not rapidapi_data:
            print(f"❌ No data returned from RapidAPI for {domain}")
            return []

        # Transform RapidAPI response to match expected format
        # The format should match what the existing code expects (similar to Apify response)
        transformed_item = {
            "domain": domain,
            "analysis": {
                "SiteName": rapidapi_data.get("SiteName", ""),
                "Description": rapidapi_data.get("Description", ""),
                "Title": rapidapi_data.get("Title", ""),
                "Category": rapidapi_data.get("Category", ""),
                "EstimatedMonthlyVisits": rapidapi_data.get("EstimatedMonthlyVisits", {}),
                "Engagments": rapidapi_data.get("Engagments", {}),
                "GlobalRank": rapidapi_data.get("GlobalRank", {}),
                "CountryRank": rapidapi_data.get("CountryRank", {}),
                "CategoryRank": rapidapi_data.get("CategoryRank", {}),
                "TrafficSources": rapidapi_data.get("TrafficSources", {}),
                "TopCountryShares": rapidapi_data.get("TopCountryShares", []),
                "TopKeywords": rapidapi_data.get("TopKeywords", []),
                "Competitors": rapidapi_data.get("Competitors", {}),
                "Countries": rapidapi_data.get("Countries", []),
                "SnapshotDate": rapidapi_data.get("SnapshotDate", ""),
                "IsSmall": rapidapi_data.get("IsSmall", False),
                "Policy": rapidapi_data.get("Policy", 0),
                "LargeScreenshot": rapidapi_data.get("LargeScreenshot", ""),
                "IsDataFromGa": rapidapi_data.get("IsDataFromGa", False),
                "Notification": rapidapi_data.get("Notification", {}),
                "Version": rapidapi_data.get("Version", 1)
            },
            "similarSites": {}  # Empty for now, can be populated if needed
        }

        print(f"✅ Successfully transformed RapidAPI data for {domain}")
        return [transformed_item]

    except Exception as e:
        print(f"❌ Error in get_website_analysis_data: {e}")
        import traceback
        traceback.print_exc()
        return []


def load_new_scraper_data(domain):
    """
    Call new scraper service using Apify client
    """
    try:
        print(f"🔍 Calling new scraper for: {domain}")

        # Initialize the ApifyClient with your API token
        client = ApifyClient(APIFY_TOKEN)

        # Prepare the Actor input
        run_input = {
            "urls": [f"https://{domain}"],
            "include_indepth_data": False,
            "proxySettings": {
                "useApifyProxy": True,
                "apifyProxyGroups": ["RESIDENTIAL"],
                "apifyProxyCountry": "GB",
            },
        }

        # Run the Actor and wait for it to finish
        run = client.actor("rweZ63HKWUzaoiQ7j").call(run_input=run_input)

        # Fetch results from the run's dataset
        results = []
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            results.append(item)

        if not results:
            print(f"❌ No results from scraper for {domain}")
            return None

        # Take the first result and transform it
        scraper_data = results[0]

        # Transform to match expected Apify API response format
        # Safely extract title and handle None values
        title = scraper_data.get("title") or ""
        site_name = title.split("|")[0].strip() if title and "|" in title else title

        apify_response = {
            "target": domain,
            "success": True,
            "analytics": {
                "siteName": site_name,
                "title": title,
                "description": scraper_data.get("description") or "",
                "category": scraper_data.get("category") or "",
                "estimatedMonthlyVisits": scraper_data.get("monthlyVisitsDateFormat", {}),
                "trafficSources": {
                    "Social": scraper_data.get("socialTraffic", 0),
                    "Paid Referrals": scraper_data.get("paidReferralsTraffic", 0),
                    "Mail": scraper_data.get("mailTraffic", 0),
                    "Referrals": scraper_data.get("referralTraffic", 0),
                    "Search": scraper_data.get("searchTraffic", 0),
                    "Direct": scraper_data.get("directTraffic", 0)
                },
                "totalMonthlyVisits": scraper_data.get("totalVisits", 0),
                "rawResponse": {
                    "Engagments": {
                        "BounceRate": str(scraper_data.get("engagement", {}).get("bounceRate", 0.5)),
                        "PagePerVisit": str(scraper_data.get("engagement", {}).get("pagesPerVisit", 2.0)),
                        "TimeOnSite": str(scraper_data.get("engagement", {}).get("timeOnSite", 120))
                    },
                    "TopCountryShares": [
                        {
                            "CountryCode": country.get("country"),
                            "Value": country.get("share", 0)
                        } for country in scraper_data.get("countryShare", [])
                    ],
                    "TopKeywords": scraper_data.get("topKeywords", []),
                    "GlobalRank": scraper_data.get("rankGlobal"),
                    "CountryRank": scraper_data.get("countryRank"),
                    "CategoryRank": scraper_data.get("categoryRank")
                }
            },
            "timestamp": scraper_data.get("data_captured_at", "")
        }

        return apify_response

    except Exception as e:
        print(f"❌ Error calling new scraper: {e}")
        import traceback
        traceback.print_exc()
        return None

def get_traffic_data_new(domain):
    """
    Get traffic data using the new scraper instead of Apify actor
    Returns enhanced analytics data in compatible format
    """
    try:
        print(f"🔍 Fetching analytics for: {domain}")

        # Load data from new scraper instead of API
        scraper_result = load_new_scraper_data(domain)

        if not scraper_result:
            print(f"❌ No results from new scraper for {domain}")
            return []

        print(f"📊 Loaded scraper data: success={scraper_result.get('success')}")

        if not scraper_result.get('success'):
            error_msg = scraper_result.get('error', 'Unknown error')
            print(f"⚠️  Scraper returned unsuccessful result: {error_msg}")
            return []

        transformed = transform_new_apify_data(scraper_result)
        if transformed:
            return [transformed]

        return []

    except Exception as e:
        print(f"❌ Error fetching new scraper data: {e}")
        import traceback
        traceback.print_exc()
        return []

# Stripe configuration
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")

if not STRIPE_SECRET_KEY:
    print("⚠️  WARNING: STRIPE_SECRET_KEY is not set in environment")
    # Don't raise error in development, just warn
else:
    stripe.api_key = STRIPE_SECRET_KEY

# Facebook Conversions API configuration
FACEBOOK_PIXEL_ID = os.getenv("FACEBOOK_PIXEL_ID")
FACEBOOK_ACCESS_TOKEN = os.getenv("FACEBOOK_ACCESS_TOKEN")
FACEBOOK_APP_ID = os.getenv("FACEBOOK_APP_ID")
FACEBOOK_TEST_EVENT_CODE = os.getenv("FACEBOOK_TEST_EVENT_CODE")

if not FACEBOOK_PIXEL_ID or not FACEBOOK_ACCESS_TOKEN:
    print("⚠️  WARNING: Facebook CAPI credentials not set (FACEBOOK_PIXEL_ID, FACEBOOK_ACCESS_TOKEN)")
    print("   CAPI endpoint will be available but won't send events to Facebook")

# ipinfo.io configuration
IPINFO_ACCESS_TOKEN = os.getenv("IPINFO_ACCESS_TOKEN", "3b9167f97f898b")
ipinfo_handler = ipinfo.getHandler(IPINFO_ACCESS_TOKEN)

# Database configuration
DATABASE_URL = os.getenv('DATABASE_URL')
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Production settings - Mobile compatible (temporarily relaxed)
app.config['PREFERRED_URL_SCHEME'] = 'https'
app.config['SESSION_COOKIE_SECURE'] = False  # Temporarily disabled for mobile testing
app.config['SESSION_COOKIE_HTTPONLY'] = False  # Temporarily disabled for mobile testing
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # Temporarily relaxed for mobile testing

# Force HTTPS redirect for Heroku
@app.before_request
def force_https():
    if request.headers.get('X-Forwarded-Proto') == 'http':
        url = request.url.replace('http://', 'https://', 1)
        return redirect(url, code=301)

# Import and initialize database AFTER app config
from models import db, SaasCompany, User, UserSession, UserBookmark, UserSearchHistory, UserTokenUsage, ApifyDataSnapshot, AnalysisJob, AsyncJob
db.init_app(app)

def get_allowed_origin():
    """Get the allowed origin based on environment."""
    origin = request.headers.get("Origin")
    allowed_origins = [
        "https://app.ciegle.com",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:5000"
    ]
    
    if origin in allowed_origins:
        return origin
    return "https://app.ciegle.com"  # Default to main production domain

# Ensure CORS headers are present on all responses for mobile compatibility
@app.after_request
def add_cors_headers(response):
    try:
        allowed_origin = get_allowed_origin()
        response.headers["Access-Control-Allow-Origin"] = allowed_origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Credentials"] = "false"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, Origin, Accept"

        # Add Heroku-specific headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"

    except Exception:
        pass
    return response

# ======= Stripe Configuration =======
# Stripe Price IDs from your production products
STRIPE_PRICES = {

    'starter_monthly': 'price_1SPYgn2RSrCxunGvKGaczaQY',      # Starter Plan - Monthly ($15)
    'starter_annually': 'price_1SPYgl2RSrCxunGvWqpDkZrr',     # Starter Plan - Annual ($144)
    'business_monthly': 'price_1SPYgk2RSrCxunGvqdgJzCgl',     # Business Plan - Monthly ($25)
    'business_annually': 'price_1SPYgi2RSrCxunGvwr6Kvzqg',    # Business Plan - Annual ($240)
    'enterprise_monthly': 'price_1SPYgg2RSrCxunGvviqGYgbA',   # Enterprise Plan - Monthly ($49)
    'enterprise_annually': 'price_1SPYge2RSrCxunGvtNYftIG4'   # Enterprise Plan - Annual ($471)
}

# ======= Stripe Payment Routes =======
@app.route("/stripe/config", methods=["GET"])
def get_stripe_config():
    """Get Stripe publishable key and available plans for frontend."""
    return jsonify({
        "publishableKey": STRIPE_PUBLISHABLE_KEY,
        "plans": {
            "starter": {
                "monthly": {"priceId": STRIPE_PRICES['starter_monthly'], "price": 15, "currency": "usd"},
                "annually": {"priceId": STRIPE_PRICES['starter_annually'], "price": 144, "currency": "usd", "savings": 36}  # 144 vs 180 (15*12) = saves $36
            },
            "business": {
                "monthly": {"priceId": STRIPE_PRICES['business_monthly'], "price": 25, "currency": "usd"},
                "annually": {"priceId": STRIPE_PRICES['business_annually'], "price": 240, "currency": "usd", "savings": 60}  # 240 vs 300 (25*12) = saves $60
            },
            "enterprise": {
                "monthly": {"priceId": STRIPE_PRICES['enterprise_monthly'], "price": 49, "currency": "usd"},
                "annually": {"priceId": STRIPE_PRICES['enterprise_annually'], "price": 471, "currency": "usd", "savings": 81}  # 471 vs 588 (49*12) = saves $81
            }
        }
    })

@app.route("/stripe/create-subscription", methods=["POST"])
def create_subscription():
    """Create Stripe subscription for any tier, with optional free trial and promo code."""
    try:
        data = request.json
        user_id = data.get("user_id")
        tier = data.get("tier")  # 'starter', 'business', 'enterprise'
        interval = data.get("interval")  # 'monthly', 'annually'
        is_trial = data.get("is_trial", False)  # New parameter for trial
        promo_code = data.get("promo_code")  # Optional promo code to pre-apply

        if not all([user_id, tier, interval]):
            return jsonify({"error": "User ID, tier, and interval required"}), 400

        if tier not in ['starter', 'business', 'enterprise']:
            return jsonify({"error": "Invalid tier"}), 400

        if interval not in ['monthly', 'annually']:
            return jsonify({"error": "Invalid interval"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # For trials, check if user can start a trial
        if is_trial:
            can_start, message = user.can_start_trial()
            if not can_start:
                return jsonify({"error": message}), 400

        # Create or get Stripe customer
        if not user.stripe_customer_id:
            customer = stripe.Customer.create(
                email=user.email,
                metadata={"user_id": user.id}
            )
            user.stripe_customer_id = customer.id
            db.session.commit()
        else:
            # Verify the customer still exists in Stripe
            try:
                customer = stripe.Customer.retrieve(user.stripe_customer_id)
            except stripe.error.InvalidRequestError as e:
                if "No such customer" in str(e):
                    print(f"⚠️  Customer {user.stripe_customer_id} not found in Stripe, creating new customer for user {user.id}")
                    # Customer doesn't exist, create a new one
                    customer = stripe.Customer.create(
                        email=user.email,
                        metadata={"user_id": user.id}
                    )
                    user.stripe_customer_id = customer.id
                    db.session.commit()
                else:
                    raise e

        # Get the correct price ID
        price_key = f"{tier}_{interval}"
        if price_key not in STRIPE_PRICES:
            return jsonify({"error": "Invalid tier/interval combination"}), 400

        price_id = STRIPE_PRICES[price_key]

        # Prepare subscription data
        subscription_data = {
            'metadata': {
                "user_id": user.id,
                "tier": tier,
                "interval": interval,
                "type": "subscription",
                "is_trial": is_trial
            }
        }

        # Add trial period if this is a trial
        if is_trial:
            subscription_data['trial_period_days'] = 3
            print(f"🎯 Creating {tier} {interval} TRIAL subscription for user {user.id}")
        else:
            print(f"🔧 Creating {tier} {interval} subscription for user {user.id}")

        # Prepare checkout session parameters
        session_params = {
            'customer': user.stripe_customer_id,
            'payment_method_types': ['card'],
            'line_items': [{
                'price': price_id,
                'quantity': 1,
            }],
            'mode': 'subscription',
            'success_url': 'https://app.ciegle.com/subscription-success?session_id={CHECKOUT_SESSION_ID}',
            'cancel_url': 'https://app.ciegle.com/subscription-cancel',
            'subscription_data': subscription_data,
            'metadata': {
                "user_id": user.id,
                "tier": tier,
                "interval": interval,
                "type": "subscription",
                "is_trial": is_trial
            }
        }

        # Add pre-applied promo code if provided
        if promo_code:
            try:
                # Get promotion code details from Stripe
                promotion_codes = stripe.PromotionCode.list(code=promo_code, active=True)
                if promotion_codes.data:
                    promo_code_obj = promotion_codes.data[0]
                    coupon = promo_code_obj.coupon

                    # Add discount to session (but don't allow additional promo codes)
                    session_params['discounts'] = [{
                        'promotion_code': promo_code_obj.id
                    }]

                    print(f"🎫 Pre-applying promo code '{promo_code}' ({promo_code_obj.id}) to checkout")
                else:
                    return jsonify({"error": f"Invalid or inactive promo code: {promo_code}"}), 400
            except Exception as e:
                print(f"Error validating promo code: {e}")
                return jsonify({"error": f"Error validating promo code: {promo_code}"}), 400
        else:
            # Only allow manual promo code entry if no pre-applied code
            session_params['allow_promotion_codes'] = True

        # Create checkout session for subscription
        checkout_session = stripe.checkout.Session.create(**session_params)

        print(f"✅ Subscription checkout session created: {checkout_session.id}")
        print(f"🔗 Checkout URL: {checkout_session.url}")

        return jsonify({
            "sessionId": checkout_session.id,
            "url": checkout_session.url,
            "is_trial": is_trial
        })

    except Exception as e:
        print(f"Error creating subscription: {e}")
        return jsonify({"error": "Failed to create subscription"}), 500

# ======= Lovable Prompts Routes =======
@app.route("/lovable-prompts/use", methods=["POST"])
def use_lovable_prompt():
    """Use a lovable prompt for the user."""
    try:
        data = request.json
        user_id = data.get("user_id")
        prompt_text = data.get("prompt_text")
        
        if not user_id or not prompt_text:
            return jsonify({"error": "User ID and prompt text required"}), 400
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404
        
        # Check if user can use lovable prompt
        can_use, message = user.can_use_lovable_prompt()
        if not can_use:
            return jsonify({"error": message}), 403

        # Use the lovable prompt - deduct from subscription prompts (free users blocked above)
        if user.subscription_tier != 'enterprise':  # Enterprise has unlimited
            user.lovable_prompts_remaining -= 1
            user.lovable_prompts_used += 1

        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Lovable prompt used successfully",
            "lovable_prompts_remaining": user.lovable_prompts_remaining,
            "lovable_prompts_used": user.lovable_prompts_used
        })
        
    except Exception as e:
        print(f"Error using lovable prompt: {e}")
        return jsonify({"error": "Failed to use lovable prompt"}), 500

@app.route("/lovable-prompts/status", methods=["GET"])
def get_lovable_prompt_status():
    """Get user's lovable prompt status."""
    try:
        user_id = request.args.get("user_id")
        
        if not user_id:
            return jsonify({"error": "User ID required"}), 400
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404
        
        tier_limits = user.get_tier_limits()
        
        return jsonify({
            "subscription_tier": user.subscription_tier,
            "subscription_status": user.subscription_status,
            "lovable_prompts_remaining": user.lovable_prompts_remaining,
            "lovable_prompts_used": user.lovable_prompts_used,
            "tier_limits": tier_limits,
            "can_use_lovable_prompt": user.can_use_lovable_prompt()[0]
        })
        
    except Exception as e:
        print(f"Error getting lovable prompt status: {e}")
        return jsonify({"error": "Failed to get lovable prompt status"}), 500

# Removed: All freemium purchase endpoints - users must subscribe for additional access

@app.route("/freemium/status", methods=["GET"])
@require_auth
def get_freemium_status():
    """Get user's freemium status and available purchase options."""
    try:
        user_id = request.args.get("user_id")

        if not user_id:
            return jsonify({"error": "User ID required"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Check and reset limits if needed
        user.check_and_reset_free_tier_limits()

        # Determine if user is on free tier
        is_free_tier = not (user.subscription_status == 'active' and
                           user.subscription_end_date and
                           user.subscription_end_date > datetime.utcnow())

        # Get next reset date
        next_reset = None
        if user.free_tier_reset_date:
            next_reset = user.free_tier_reset_date + timedelta(days=7)

        return jsonify({
            "success": True,
            "is_free_tier": is_free_tier,
            "free_searches_remaining": user.free_searches_remaining,
            "free_prompts_remaining": user.free_prompts_remaining,  # Always 0 for free users
            "free_searches_used_total": user.free_searches_used_total,
            "free_prompts_used_total": user.free_prompts_used_total,
            "subscription_tier": user.subscription_tier,
            "subscription_status": user.subscription_status,
            "can_purchase_upgrades": False,  # No micro-purchases - must subscribe
            "search_packs_available": False,  # No search packs available
            "prompt_packs_available": False,  # No prompt packs available
            "prompts_not_available_free": True,  # Explicit flag that prompts require paid subscription
            "must_subscribe_for_more": True  # Users must subscribe for additional access
        })

    except Exception as e:
        print(f"Error getting freemium status: {e}")
        return jsonify({"error": "Failed to get freemium status"}), 500

@app.route("/stripe/webhook", methods=["GET", "POST"])
def stripe_webhook():
    """Handle Stripe webhook events and test endpoint."""
    if request.method == "GET":
        # Test endpoint to verify webhook route is accessible
        return jsonify({
            "status": "webhook_endpoint_accessible",
            "webhook_secret_configured": bool(STRIPE_WEBHOOK_SECRET),
            "timestamp": datetime.utcnow().isoformat()
        })

    # POST request - handle webhook
    payload = request.get_data()
    sig_header = request.headers.get('Stripe-Signature')

    # Debug webhook (without exposing secrets)
    print(f"🔐 Webhook secret configured: {bool(STRIPE_WEBHOOK_SECRET)}")
    print(f"📝 Payload length: {len(payload)}")
    print(f"📝 Signature header present: {bool(sig_header)}")

    # Check if webhook secret is configured
    if not STRIPE_WEBHOOK_SECRET:
        print("❌ Webhook secret not configured")
        return jsonify({"error": "Webhook secret not configured"}), 500

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SECRET
        )
    except ValueError as e:
        print(f"❌ ValueError: {e}")
        return jsonify({"error": "Invalid payload"}), 400
    except stripe.error.SignatureVerificationError as e:
        print(f"❌ SignatureVerificationError: {e}")
        return jsonify({"error": "Invalid signature"}), 400
    
    # Handle the event
    print(f"Processing webhook event: {event['type']}")
    
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        handle_checkout_completed(session)
    elif event['type'] == 'customer.subscription.created':
        subscription = event['data']['object']
        handle_subscription_created(subscription)
    elif event['type'] == 'customer.subscription.updated':
        subscription = event['data']['object']
        handle_subscription_updated(subscription)
    elif event['type'] == 'customer.subscription.deleted':
        subscription = event['data']['object']
        handle_subscription_deleted(subscription)
    elif event['type'] == 'customer.subscription.trial_will_end':
        subscription = event['data']['object']
        handle_trial_will_end(subscription)
    elif event['type'] == 'invoice.created':
        invoice = event['data']['object']
        handle_invoice_created(invoice)
    elif event['type'] == 'invoice.finalized':
        invoice = event['data']['object']
        handle_invoice_finalized(invoice)
    elif event['type'] == 'invoice.payment_succeeded':
        invoice = event['data']['object']
        handle_invoice_payment_succeeded(invoice)
    elif event['type'] == 'invoice.payment_failed':
        invoice = event['data']['object']
        handle_invoice_payment_failed(invoice)
    elif event['type'] == 'payment_intent.succeeded':
        payment_intent = event['data']['object']
        handle_payment_intent_succeeded(payment_intent)
    elif event['type'] == 'payment_intent.payment_failed':
        payment_intent = event['data']['object']
        handle_payment_intent_failed(payment_intent)
    elif event['type'] == 'promotion_code.created':
        promotion_code = event['data']['object']
        handle_promotion_code_created(promotion_code)
    elif event['type'] == 'promotion_code.updated':
        promotion_code = event['data']['object']
        handle_promotion_code_updated(promotion_code)
    elif event['type'] == 'coupon.created':
        coupon = event['data']['object']
        handle_coupon_created(coupon)
    else:
        print(f"Unhandled event type: {event['type']}")
    
    return jsonify({"status": "success"})

def handle_checkout_completed(session):
    """Handle completed checkout session."""
    try:
        user_id = session.metadata.get('user_id')
        payment_type = session.metadata.get('type')
        
        # Debug discount information
        print(f"🔍 Checkout completed - Session ID: {session.id}")
        print(f"💰 Amount total: {session.amount_total}")
        print(f"💰 Amount subtotal: {session.amount_subtotal}")
        print(f"💰 Total discount amounts: {session.total_details.amount_discount if hasattr(session, 'total_details') else 'None'}")
        
        # Check for discount information
        if hasattr(session, 'total_details') and session.total_details:
            print(f"🎫 Discount applied: {session.total_details.amount_discount}")
            try:
                print(f"🎫 Discount breakdown: {session.total_details.breakdown}")
            except AttributeError:
                print(f"🎫 No breakdown attribute available")
        
        user = User.query.get(user_id)
        if not user:
            print(f"User not found: {user_id}")
            return
        
        if payment_type == 'one_time':
            # Add tokens for one-time payment
            tokens = int(session.metadata.get('tokens', 10))
            user.tokens_remaining += tokens
            user.tokens_purchased += tokens
            db.session.commit()
            print(f"Added {tokens} tokens to user {user_id}")

        # Removed: additional_searches and additional_prompts handling - no micro-purchases allowed

        elif payment_type == 'trial_verification' or payment_type == 'trial_verification_short':
            # Handle the $1 verification payment completion
            is_short_trial = payment_type == 'trial_verification_short'
            trial_days = 1 if is_short_trial else 3
            
            print(f"🔐 Verification payment completed for user {user_id}")
            print(f"   Amount: ${session.amount_total / 100}")
            print(f"   Tier: {session.metadata.get('tier', 'starter')}")
            print(f"   Trial type: {'1-day' if is_short_trial else '3-day'} trial")

            # Step 1: Refund the $1 verification charge immediately
            try:
                if hasattr(session, 'payment_intent') and session.payment_intent:
                    refund = stripe.Refund.create(
                        payment_intent=session.payment_intent,
                        amount=100,  # Refund the full $1.00
                        metadata={
                            "user_id": user_id,
                            "reason": "trial_verification_refund",
                            "tier": session.metadata.get('tier', 'starter'),
                            "purpose": "card_verification_for_free_trial"
                        }
                    )
                    print(f"💸 Refunded $1 verification charge: {refund.id}")
                    print(f"   Refund will appear on user's statement as 'Zeltadata'")
                else:
                    print(f"⚠️ Warning: No payment intent found for verification refund")
            except Exception as e:
                print(f"❌ Error refunding verification charge: {e}")

            # Step 2: Start FREE TRIAL in database after card verification
            try:
                tier = session.metadata.get('tier', 'starter')
                interval = session.metadata.get('interval', 'monthly')
                
                # Start the trial in our database - gives user immediate access
                # For short trials, we need to modify the trial duration manually
                if is_short_trial:
                    # Manually set 1-day trial
                    from datetime import timedelta
                    success, message = user.start_trial(tier)
                    if success:
                        # Override the trial end date to 1 day
                        user.trial_end_date = user.trial_start_date + timedelta(days=1)
                        db.session.commit()
                        print(f"🎯 Started FREE 1-day trial in database: {message}")
                        print(f"   User now has access to the app for 1 day")
                        print(f"   Trial ends: {user.trial_end_date}")
                    else:
                        print(f"❌ Failed to start 1-day trial: {message}")
                else:
                    success, message = user.start_trial(tier)
                    if success:
                        print(f"🎯 Started FREE trial in database: {message}")
                        print(f"   User now has access to the app for 3 days")
                    else:
                        print(f"❌ Failed to start trial: {message}")

                # Create the subscription for future billing (after trial ends)
                price_key = f"{tier}_{interval}"
                price_id = STRIPE_PRICES[price_key]

                # Check if there was a discount applied to the verification charge
                discount_id = None
                if hasattr(session, 'total_details') and session.total_details and hasattr(session.total_details, 'breakdown'):
                    if hasattr(session.total_details.breakdown, 'discounts') and session.total_details.breakdown.discounts:
                        # Get the first discount applied
                        discount_id = session.total_details.breakdown.discounts[0].discount.coupon.id
                        print(f"🎫 Discount code applied to verification: {discount_id}")

                subscription_data = {
                    'customer': user.stripe_customer_id,
                    'items': [{'price': price_id}],
                    'trial_period_days': trial_days,  # 1-day or 3-day trial based on type
                    'metadata': {
                        "user_id": user.id,
                        "tier": tier,
                        "interval": interval,
                        "type": "subscription",
                        "is_trial": True,
                        "verified_via_checkout": True,
                        "verification_charge_refunded": True,
                        "trial_days": trial_days
                    }
                }

                # Apply discount to the subscription if one was used during verification
                if discount_id:
                    subscription_data['coupon'] = discount_id
                    print(f"🎫 Applying discount {discount_id} to subscription")

                subscription = stripe.Subscription.create(**subscription_data)

                print(f"✅ Created subscription for post-trial billing: {subscription.id}")
                print(f"   Trial ends: {subscription.trial_end}")
                print(f"   Status: {subscription.status}")
                print(f"   Will auto-charge ${15 if tier == 'starter' else (25 if tier == 'business' else 49)} after trial")

            except Exception as e:
                print(f"❌ Error setting up trial: {e}")
        
        elif payment_type == 'subscription':
            # Check if this is a trial subscription
            is_trial = session.metadata.get('is_trial', 'false').lower() == 'true'

            if is_trial:
                # DON'T start trial here - wait for webhook
                # The subscription creation webhook will handle trial setup
                print(f"🎯 Checkout completed for trial - waiting for subscription webhook")
                print(f"   User: {user_id}, Tier: {session.metadata.get('tier', 'starter')}")
            else:
                # Track conversion for paid subscription payments
                from affiliate_tracking import track_conversion
                amount = session.amount_total / 100  # Convert from cents to dollars
                success, message = track_conversion(user_id, amount, 'subscription')
                if success:
                    print(f"✅ Conversion tracked for user {user_id}: ${amount}")
                else:
                    print(f"❌ Conversion tracking failed for user {user_id}: {message}")
        
    except Exception as e:
        print(f"Error handling checkout completed: {e}")

def handle_promotion_code_created(promotion_code):
    """Handle promotion code creation."""
    try:
        # Handle both dict and object formats
        if isinstance(promotion_code, dict):
            code = promotion_code.get('code')
            coupon = promotion_code.get('coupon', {})
            coupon_id = coupon.get('id')
            percent_off = coupon.get('percent_off')
            active = promotion_code.get('active')
        else:
            code = promotion_code.code
            coupon_id = promotion_code.coupon.id
            percent_off = promotion_code.coupon.percent_off
            active = promotion_code.active
            
        print(f"🎫 Promotion code created: {code}")
        print(f"🎫 Coupon ID: {coupon_id}")
        print(f"🎫 Discount: {percent_off}% off")
        print(f"🎫 Active: {active}")
    except Exception as e:
        print(f"Error handling promotion code created: {e}")

def handle_promotion_code_updated(promotion_code):
    """Handle promotion code updates."""
    try:
        # Handle both dict and object formats
        if isinstance(promotion_code, dict):
            code = promotion_code.get('code')
            times_redeemed = promotion_code.get('times_redeemed')
        else:
            code = promotion_code.code
            times_redeemed = promotion_code.times_redeemed
            
        print(f"🎫 Promotion code updated: {code}")
        print(f"🎫 Times redeemed: {times_redeemed}")
    except Exception as e:
        print(f"Error handling promotion code updated: {e}")

def handle_coupon_created(coupon):
    """Handle coupon creation."""
    try:
        # Handle both dict and object formats
        if isinstance(coupon, dict):
            name = coupon.get('name')
            percent_off = coupon.get('percent_off')
            amount_off = coupon.get('amount_off')
        else:
            name = coupon.name
            percent_off = coupon.percent_off
            amount_off = coupon.amount_off
            
        print(f"🎫 Coupon created: {name}")
        if percent_off:
            print(f"🎫 Discount: {percent_off}% off")
        elif amount_off:
            print(f"🎫 Discount: {amount_off} cents off")
    except Exception as e:
        print(f"Error handling coupon created: {e}")

def handle_subscription_created(subscription):
    """Handle new subscription creation."""
    try:
        customer_id = subscription.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            user.subscription_id = subscription.id

            # Get tier and interval from subscription metadata or checkout session
            tier = 'starter'  # Default
            interval = 'monthly'  # Default
            is_trial = False

            # Try to get from subscription metadata
            if hasattr(subscription, 'metadata') and subscription.metadata:
                tier = subscription.metadata.get('tier', 'starter')
                interval = subscription.metadata.get('interval', 'monthly')
                is_trial = subscription.metadata.get('is_trial', 'false').lower() == 'true'

            # If still not found, try to determine from the price ID
            if tier == 'starter':
                try:
                    # Get the price ID from the subscription
                    if hasattr(subscription, 'items') and subscription.items.data:
                        price_id = subscription.items.data[0].price.id
                        # Map price ID to tier
                        for price_key, price_value in STRIPE_PRICES.items():
                            if price_value == price_id:
                                tier = price_key.split('_')[0]  # Extract tier from price_key
                                interval = price_key.split('_')[1] if '_' in price_key else 'monthly'
                                break
                except Exception as e:
                    print(f"Warning: Could not determine tier from price ID: {e}")

            # CRITICAL: Ensure default payment method is set for off-session billing
            if hasattr(subscription, 'default_payment_method') and subscription.default_payment_method:
                print(f"✅ Default payment method already set: {subscription.default_payment_method}")
            else:
                # Get customer's default payment method and set it on subscription
                try:
                    customer = stripe.Customer.retrieve(user.stripe_customer_id)
                    if customer.invoice_settings and customer.invoice_settings.default_payment_method:
                        stripe.Subscription.modify(
                            subscription.id,
                            default_payment_method=customer.invoice_settings.default_payment_method
                        )
                        print(f"✅ Set default payment method for subscription {subscription.id}")
                    else:
                        print(f"⚠️  Warning: No default payment method found for customer {user.stripe_customer_id}")
                except Exception as e:
                    print(f"❌ Error setting default payment method: {e}")

            if is_trial:
                # For trial subscriptions, set up both Stripe and database
                user.subscription_status = 'trialing'

                # Start trial in our database
                success, message = user.start_trial(tier)
                if success:
                    print(f"🎯 Trial subscription created for user {user.id} - Tier: {tier}, Interval: {interval}")
                    print(f"   Database trial: {message}")
                else:
                    print(f"❌ Failed to start trial for user {user.id}: {message}")
            else:
                # For paid subscriptions, activate immediately
                user.subscription_status = 'active'
                user.subscription_tier = tier
                user.subscription_interval = interval

                # Set lovable prompts based on tier
                tier_limits = user.get_tier_limits()
                if tier_limits.get('lovable_prompts') != 'unlimited':
                    user.lovable_prompts_remaining = tier_limits.get('lovable_prompts', 30)

                print(f"💳 Paid subscription created for user {user.id} - Tier: {tier}, Interval: {interval}")

            # Safely get current_period_end
            if hasattr(subscription, 'current_period_end') and subscription.current_period_end:
                user.subscription_end_date = datetime.fromtimestamp(subscription.current_period_end)
            else:
                # Fallback: set to 30 days from now
                user.subscription_end_date = datetime.utcnow() + timedelta(days=30)
                print(f"Warning: No current_period_end found, using fallback date")

            db.session.commit()
    except Exception as e:
        print(f"Error handling subscription created: {e}")

def handle_subscription_updated(subscription):
    """Handle subscription updates."""
    try:
        customer_id = subscription.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            previous_status = user.subscription_status
            user.subscription_status = subscription.status

            # Check if this is a trial converting to active
            if (previous_status == 'trialing' and subscription.status == 'active' and
                user.trial_status == 'active'):
                # Trial has converted to paid subscription
                user.trial_status = 'converted'
                user.trial_converted_to_subscription = True
                user.subscription_tier = user.trial_tier  # Use the trial tier

                # Set lovable prompts based on the paid tier
                tier_limits = user.get_tier_limits()
                if tier_limits.get('lovable_prompts') != 'unlimited':
                    user.lovable_prompts_remaining = tier_limits.get('lovable_prompts', 30)

                print(f"Trial converted to paid subscription for user {user.id} - Tier: {user.subscription_tier}")

            # Safely get current_period_end
            if hasattr(subscription, 'current_period_end') and subscription.current_period_end:
                user.subscription_end_date = datetime.fromtimestamp(subscription.current_period_end)
            else:
                # Fallback: set to 30 days from now
                user.subscription_end_date = datetime.utcnow() + timedelta(days=30)
                print(f"Warning: No current_period_end found, using fallback date")

            db.session.commit()
            print(f"Subscription updated for user {user.id} - Status: {subscription.status}")
    except Exception as e:
        print(f"Error handling subscription updated: {e}")

def handle_subscription_deleted(subscription):
    """Handle subscription cancellation."""
    try:
        customer_id = subscription.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            user.subscription_status = 'canceled'

            # Safely get current_period_end
            if hasattr(subscription, 'current_period_end') and subscription.current_period_end:
                user.subscription_end_date = datetime.fromtimestamp(subscription.current_period_end)
            else:
                # Fallback: set to now (immediate cancellation)
                user.subscription_end_date = datetime.utcnow()
                print(f"Warning: No current_period_end found, using immediate cancellation")

            db.session.commit()
            print(f"Subscription canceled for user {user.id}")
    except Exception as e:
        print(f"Error handling subscription deleted: {e}")

def handle_trial_will_end(subscription):
    """Handle trial ending notification (3 days before trial ends) with proactive communication."""
    try:
        customer_id = subscription.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            print(f"🎯 Trial ending soon for user {user.id}")
            print(f"📧 User email: {user.email}")
            print(f"🏷️  Trial tier: {user.trial_tier}")
            print(f"⏰ Trial end date: {user.trial_end_date}")

            # Get trial details for notification
            trial_info = {
                'tier': user.trial_tier,
                'end_date': user.trial_end_date.isoformat() if user.trial_end_date else None,
                'days_remaining': 3
            }

            # TODO: Send proactive email notification 72 hours before trial ends
            # This should include:
            # - Plan details and pricing
            # - Link to update payment method
            # - Link to upgrade/downgrade
            # - Clear call-to-action to avoid service interruption

            print(f"📧 TODO: Send trial ending notification email to {user.email}")
            print(f"   Trial details: {trial_info}")
            print("💡 Trial will end in 3 days - implement email notification system")

            # You could also send SMS notification for critical communications
            # or update frontend notifications

            # For now, we'll log the event and prepare for email integration
            # Consider integrating with services like SendGrid, Mailgun, or similar
    except Exception as e:
        print(f"Error handling trial will end: {e}")

def handle_invoice_created(invoice):
    """Handle invoice creation (including trial conversion invoices)."""
    try:
        customer_id = invoice.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            # Check if this is a trial conversion invoice
            if hasattr(invoice, 'subscription') and invoice.subscription:
                subscription_id = invoice.subscription
                print(f"📄 Invoice created for user {user.id}")

                # Check subscription status to see if it's a trial conversion
                if user.subscription_status == 'trialing':
                    print(f"💰 Trial conversion invoice for user {user.id}")
                    print(f"   Amount: ${invoice.amount_due / 100 if hasattr(invoice, 'amount_due') else 'Unknown'}")
                    # Could send pre-conversion email here
    except Exception as e:
        print(f"Error handling invoice created: {e}")

def handle_invoice_finalized(invoice):
    """Handle invoice finalization (when invoice is ready for payment)."""
    try:
        customer_id = invoice.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            print(f"📋 Invoice finalized for user {user.id}")
            print(f"   Status: {invoice.status}")
            print(f"   Amount: ${invoice.amount_due / 100}")

            # For trial conversions, this is when Stripe is about to attempt payment
            if user.subscription_status == 'trialing':
                print(f"⚡ Trial conversion payment attempt for user {user.id}")
    except Exception as e:
        print(f"Error handling invoice finalized: {e}")

def handle_invoice_payment_succeeded(invoice):
    """Handle successful invoice payment."""
    try:
        customer_id = invoice.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            # Extend subscription if it's a recurring payment
            if hasattr(invoice, 'subscription') and invoice.subscription:
                try:
                    subscription = stripe.Subscription.retrieve(invoice.subscription)
                    user.subscription_end_date = datetime.fromtimestamp(subscription.current_period_end)
                    user.subscription_status = 'active'
                    db.session.commit()
                    print(f"Invoice payment succeeded for user {user.id}")
                except Exception as sub_error:
                    print(f"Error retrieving subscription: {sub_error}")
            else:
                print(f"Invoice payment succeeded for user {user.id} (no subscription)")
    except Exception as e:
        print(f"Error handling invoice payment succeeded: {e}")

def handle_invoice_payment_failed(invoice):
    """Handle failed invoice payment with authentication_required logic."""
    try:
        customer_id = invoice.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            # Check if this is an authentication_required error
            requires_authentication = False
            error_details = None

            if hasattr(invoice, 'payment_intent') and invoice.payment_intent:
                try:
                    payment_intent = stripe.PaymentIntent.retrieve(invoice.payment_intent)
                    if hasattr(payment_intent, 'last_payment_error') and payment_intent.last_payment_error:
                        error_code = payment_intent.last_payment_error.get('code')
                        error_details = payment_intent.last_payment_error

                        if error_code == 'authentication_required':
                            requires_authentication = True
                            print(f"🔐 Authentication required for user {user.id}")
                            print(f"   Error: {error_details.get('message', 'Unknown authentication error')}")

                            # TODO: Send user to payment completion page with specific instructions
                            # This should include a link to complete authentication
                            # Could integrate with Stripe Customer Portal or custom payment page
                except Exception as e:
                    print(f"Warning: Could not retrieve payment intent details: {e}")

            if requires_authentication:
                # Don't mark as past_due yet - give user chance to authenticate
                print(f"💳 User {user.id} needs to authenticate payment - not marking as past_due")
                user.subscription_status = 'authentication_required'  # Custom status
            else:
                # Regular payment failure
                user.subscription_status = 'past_due'

            db.session.commit()
            print(f"❌ Invoice payment failed for user {user.id}")
    except Exception as e:
        print(f"Error handling invoice payment failed: {e}")

def handle_payment_intent_succeeded(payment_intent):
    """Handle successful payment intent."""
    try:
        customer_id = payment_intent.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            print(f"Payment intent succeeded for user {user.id}")
    except Exception as e:
        print(f"Error handling payment intent succeeded: {e}")

def handle_payment_intent_failed(payment_intent):
    """Handle failed payment intent."""
    try:
        customer_id = payment_intent.customer
        user = User.query.filter_by(stripe_customer_id=customer_id).first()
        if user:
            print(f"Payment intent failed for user {user.id}")
    except Exception as e:
        print(f"Error handling payment intent failed: {e}")

# ======= Mobile Debug Endpoint =======
@app.route("/mobile-test", methods=["GET", "POST", "OPTIONS"])
def mobile_test():
    """Test endpoint for mobile debugging."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        origin = request.headers.get('Origin')
        if origin == 'https://app.ciegle.com':
            response.headers["Access-Control-Allow-Origin"] = origin
        else:
            response.headers["Access-Control-Allow-Origin"] = "https://app.ciegle.com"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, Origin, Accept"
        return response
    
    return jsonify({
        "success": True,
        "message": "Mobile test successful",
        "method": request.method,
        "headers": dict(request.headers),
        "timestamp": datetime.utcnow().isoformat()
    })

# ======= Website Validation =======
def validate_website(website):
    """
    Validate if a website domain is valid
    Returns: (is_valid, error_message)
    """
    try:
        # Clean the website URL
        if not website:
            return False, "Website URL is required"
        
        # Remove protocol if present
        website = website.lower().strip()
        if website.startswith(('http://', 'https://')):
            website = website.split('://', 1)[1]
        
        # Remove trailing slash
        website = website.rstrip('/')
        
        # Basic domain validation
        if '.' not in website:
            return False, "Invalid domain format"
        
        # Check for common invalid patterns
        invalid_patterns = [
            'localhost', '127.0.0.1', '0.0.0.0', '::1',
            'example.com', 'test.com', 'invalid.com',
            'hsajshasja.com', 'fake.com', 'dummy.com'
        ]
        
        for pattern in invalid_patterns:
            if pattern in website:
                return False, f"Domain appears to be invalid or test domain"
        
        # Try to resolve DNS
        import socket
        try:
            socket.gethostbyname(website)
        except socket.gaierror:
            return False, "Domain does not exist or cannot be resolved"
        
        # Domain is valid if DNS resolves
        return True, None
        
    except Exception as e:
        return False, f"Validation error: {str(e)}"

# ======= Trending Data Sources =======
def get_reddit_trending_saas():
    """Get trending SaaS posts from Reddit"""
    try:
        trending_posts = []
        
        # Focus on SaaS-specific subreddits
        subreddits = ['SaaS', 'startups', 'entrepreneur', 'webdev', 'indiehackers', 'sidehustle']
        
        # Keywords that indicate SaaS-relevant content
        saas_keywords = [
            'saas', 'software', 'app', 'platform', 'tool', 'service', 'startup', 'business',
            'revenue', 'mrr', 'arr', 'subscription', 'billing', 'pricing', 'customer',
            'product', 'launch', 'beta', 'funding', 'investment', 'growth', 'marketing',
            'conversion', 'churn', 'retention', 'acquisition', 'metrics', 'analytics',
            'api', 'integration', 'automation', 'workflow', 'dashboard', 'admin',
            'b2b', 'b2c', 'enterprise', 'sme', 'freemium', 'trial', 'demo'
        ]
        
        for subreddit_name in subreddits:
            try:
                url = f"https://www.reddit.com/r/{subreddit_name}/hot.json?limit=15"
                headers = {'User-Agent': 'SaaS_Trending_Bot/1.0'}
                response = requests.get(url, headers=headers, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    posts = data.get('data', {}).get('children', [])
                    
                    for post in posts:
                        post_data = post.get('data', {})
                        title = post_data.get('title', '').lower()
                        selftext = post_data.get('selftext', '').lower()
                        
                        # Check if post is SaaS-relevant
                        is_saas_relevant = any(keyword in title or keyword in selftext for keyword in saas_keywords)
                        
                        # Additional relevance checks
                        is_relevant = (
                            is_saas_relevant or
                            'saas' in title or
                            'startup' in title or
                            'business' in title or
                            'revenue' in title or
                            'launch' in title or
                            'funding' in title or
                            'growth' in title
                        )
                        
                        if is_relevant:
                            trending_posts.append({
                                'title': post_data.get('title', ''),
                                'score': post_data.get('score', 0),
                                'num_comments': post_data.get('num_comments', 0),
                                'subreddit': post_data.get('subreddit', ''),
                                'url': f"https://reddit.com{post_data.get('permalink', '')}",
                                'created_utc': post_data.get('created_utc', 0),
                                'author': post_data.get('author', ''),
                                'selftext': post_data.get('selftext', '')[:150] + '...' if post_data.get('selftext', '') else '',
                                'relevance_score': sum(1 for keyword in saas_keywords if keyword in title or keyword in selftext)
                            })
                        
            except Exception as e:
                print(f"Error fetching from r/{subreddit_name}: {e}")
                continue
        
        # Sort by relevance score first, then by Reddit score
        trending_posts.sort(key=lambda x: (x['relevance_score'], x['score']), reverse=True)
        
        # Return top 15 most relevant posts
        return trending_posts[:15]
        
    except Exception as e:
        print(f"Error in Reddit trending: {e}")
        return []



def calculate_trending_score(monthly_visits):
    """Calculate trending score based on traffic growth"""
    if len(monthly_visits) < 3:
        return 0
    
    try:
        # Calculate month-over-month growth rates
        growth_rates = []
        for i in range(1, len(monthly_visits)):
            if monthly_visits[i-1] > 0:
                growth = (monthly_visits[i] - monthly_visits[i-1]) / monthly_visits[i-1]
                growth_rates.append(growth)
        
        if not growth_rates:
            return 0
        
        # Trending score based on:
        # 1. Recent growth rate (weighted higher)
        # 2. Acceleration (growth rate increasing)
        # 3. Absolute traffic level
        recent_growth = growth_rates[-1] if growth_rates else 0
        acceleration = growth_rates[-1] - growth_rates[-2] if len(growth_rates) > 1 else 0
        current_traffic = monthly_visits[-1]
        
        trending_score = (recent_growth * 0.5) + (acceleration * 0.3) + (min(current_traffic/1000000, 1) * 0.2)
        return max(0, trending_score)  # Ensure non-negative
        
    except Exception as e:
        print(f"Error calculating trending score: {e}")
        return 0

def get_traffic_based_trending():
    """Get trending companies based on traffic growth"""
    try:
        companies = SaasCompany.query.all()
        trending_data = []
        
        for company in companies:
            if company.apify_data:
                # Use chronological order for trending analysis
                monthly_visits = extract_monthly_visits_chronological(company.apify_data)
                trending_score = calculate_trending_score(monthly_visits)
                
                if trending_score > 0.1:  # Only show significant growth
                    # Calculate growth rate for display
                    if len(monthly_visits) >= 2:
                        growth_rate = ((monthly_visits[-1] - monthly_visits[-2]) / monthly_visits[-2]) * 100
                    else:
                        growth_rate = 0
                    
                    trending_data.append({
                        'domain': company.domain,
                        'company_name': company.company_name,
                        'trending_score': round(trending_score, 3),
                        'growth_rate': round(growth_rate, 1),
                        'current_traffic': monthly_visits[-1] if monthly_visits else 0,
                        'last_updated': company.updated_at.isoformat() if company.updated_at else None,
                        'source': 'traffic_growth'
                    })
        
        # Sort by trending score
        trending_data.sort(key=lambda x: x['trending_score'], reverse=True)
        return trending_data[:20]
        
    except Exception as e:
        print(f"Error in traffic-based trending: {e}")
        return []

# ======= Business Categories & Benchmarks =======
BUSINESS_CATEGORIES_BENCHMARKS = {
    "General B2B SaaS": {"cvr": 3.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "General B2C SaaS": {"cvr": 6.0, "benchmark_abv": 200.0, "type": "B2C"},
    "B2B SMB": {"cvr": 5.0, "benchmark_abv": 360.0, "type": "B2B"},
    "B2B Mid-Market": {"cvr": 4.0, "benchmark_abv": 1200.0, "type": "B2B"},
    "B2B Enterprise": {"cvr": 2.0, "benchmark_abv": 3600.0, "type": "B2B"},
    "CRM Software": {"cvr": 4.0, "benchmark_abv": 1860.0, "type": "B2B"},
    "Marketing Automation Software": {"cvr": 4.0, "benchmark_abv": 2620.0, "type": "B2B"},
    "Sales Engagement Software": {"cvr": 4.0, "benchmark_abv": 2400.0, "type": "B2B"},
    "Email Marketing Software": {"cvr": 5.0, "benchmark_abv": 3500.0, "type": "B2B"},
    "Social Media Management Software": {"cvr": 5.0, "benchmark_abv": 3500.0, "type": "B2B"},
    "SEO Software": {"cvr": 5.0, "benchmark_abv": 2400.0, "type": "B2B"},
    "Affiliate Marketing Platforms": {"cvr": 5.0, "benchmark_abv": 3000.0, "type": "B2B"},
    "Influencer Marketing Platforms": {"cvr": 4.0, "benchmark_abv": 2800.0, "type": "B2B"},
    "AI Art Generators": {"cvr": 7.0, "benchmark_abv": 65.0, "type": "B2C"},
    "Text to Speech Software": {"cvr": 6.0, "benchmark_abv": 50.0, "type": "B2C"},
    "AI Code Assistants": {"cvr": 5.0, "benchmark_abv": 4000.0, "type": "B2B"},
    "Predictive Analytics Software": {"cvr": 2.5, "benchmark_abv": 500.0, "type": "B2B"},
    "AI Chat Assistants": {"cvr": 6.0, "benchmark_abv": 50.0, "type": "B2C"},
    "AI Video Generation Software": {"cvr": 5.0, "benchmark_abv": 2500.0, "type": "B2B"},
    "AI Image Editing Tools": {"cvr": 6.0, "benchmark_abv": 2500.0, "type": "B2C"},
    "Ecommerce Software (B2B)": {"cvr": 3.5, "benchmark_abv": 25250.0, "type": "B2B"},
    "Ecommerce Software (B2C App)": {"cvr": 6.0, "benchmark_abv": 50.0, "type": "B2C"},
    "Ecommerce Boutique": {"cvr": 3.0, "benchmark_abv": 70.0, "type": "B2B"},
    "Inventory Management Software": {"cvr": 4.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Payment Gateway SaaS": {"cvr": 4.0, "benchmark_abv": 1500.0, "type": "B2B"},
    "Subscription Billing Software": {"cvr": 4.0, "benchmark_abv": 1800.0, "type": "B2B"},
    "Accounting Software": {"cvr": 4.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Payroll Software": {"cvr": 4.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Personal Finance Software": {"cvr": 8.0, "benchmark_abv": 50.0, "type": "B2C"},
    "Financial Research Software": {"cvr": 3.0, "benchmark_abv": 30850.0, "type": "B2B"},
    "Cryptocurrency Wallets": {"cvr": 7.0, "benchmark_abv": 5000.0, "type": "B2C"},
    "Crypto Trading Platforms": {"cvr": 6.0, "benchmark_abv": 6000.0, "type": "B2C"},
    "B2B Collaboration/Productivity Tools": {"cvr": 4.0, "benchmark_abv": 500.0, "type": "B2B"},
    "Project Management Software for Freelancers": {"cvr": 5.0, "benchmark_abv": 45.0, "type": "B2B"},
    "Product Management Software": {"cvr": 4.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Note-Taking & Knowledge Management": {"cvr": 5.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Whiteboard Collaboration Tools": {"cvr": 5.0, "benchmark_abv": 1800.0, "type": "B2B"},
    "Low Code Development Platforms": {"cvr": 3.0, "benchmark_abv": 50000.0, "type": "B2B"},
    "API Management Platforms": {"cvr": 3.0, "benchmark_abv": 4000.0, "type": "B2B"},
    "Cloud Management Platform": {"cvr": 2.0, "benchmark_abv": 5000.0, "type": "B2B"},
    "Bug Tracking Software": {"cvr": 4.0, "benchmark_abv": 3500.0, "type": "B2B"},
    "Version Control Hosting": {"cvr": 4.0, "benchmark_abv": 2500.0, "type": "B2B"},
    "Mobile Device Management": {"cvr": 2.0, "benchmark_abv": 5000.0, "type": "B2B"},
    "Identity & Access Management": {"cvr": 3.0, "benchmark_abv": 5000.0, "type": "B2B"},
    "Cybersecurity Threat Detection": {"cvr": 3.0, "benchmark_abv": 8000.0, "type": "B2B"},
    "VPN Services": {"cvr": 6.0, "benchmark_abv": 100.0, "type": "B2B"},
    "Graphic Design Software": {"cvr": 6.0, "benchmark_abv": 2501.0, "type": "B2C"},
    "Video Editing Software": {"cvr": 5.0, "benchmark_abv": 2501.0, "type": "B2C"},
    "3D Modeling Software": {"cvr": 3.5, "benchmark_abv": 50.0, "type": "B2B"},
    "UI/UX Design Tools": {"cvr": 5.0, "benchmark_abv": 2500.0, "type": "B2B"},
    "Digital Asset Management": {"cvr": 2.0, "benchmark_abv": 5000.0, "type": "B2B"},
    "Chatbots Software": {"cvr": 5.0, "benchmark_abv": 50.0, "type": "B2B"},
    "Help Desk Software": {"cvr": 5.0, "benchmark_abv": 2400.0, "type": "B2B"},
    "Customer Feedback & Survey Tools": {"cvr": 5.0, "benchmark_abv": 1500.0, "type": "B2B"},
    "Healthcare Analytics Software": {"cvr": 2.0, "benchmark_abv": 5000.0, "type": "B2B"},
    "Field Service Management Software": {"cvr": 3.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Electronic Signature Software": {"cvr": 5.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Legal Case Management Software": {"cvr": 3.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Property Management Software": {"cvr": 4.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Construction Project Management Software": {"cvr": 3.5, "benchmark_abv": 3000.0, "type": "B2B"},
    "Learning Management Systems": {"cvr": 5.0, "benchmark_abv": 2000.0, "type": "B2B"},
    "Online Course Platforms": {"cvr": 6.0, "benchmark_abv": 1500.0, "type": "B2C"},
    "Corporate Training Platforms": {"cvr": 4.0, "benchmark_abv": 3000.0, "type": "B2B"}
}

BUSINESS_CATEGORIES = list(BUSINESS_CATEGORIES_BENCHMARKS.keys())

# SaaS benchmarks for calculations
SAAS_BENCHMARKS = {
    'estimated_cvr': 0.02,  # 2% conversion rate (standard for SaaS)
    'estimated_avg_price': 50,  # $50/month average price
    'default_churn_rate': 0.05  # 5% monthly churn rate (if not found in data)
}

# Pricing extraction config (prioritize dedicated pricing pages)
COMMON_PATHS = ["/pricing", "/", "/plans",  "/subscribe", "/start", "/get-started", "/products" ]
KEYWORDS = ["plan", "pricing", "per month", "$", "billed", "subscription", "annually", "monthly", "price", "cost"]

# Initialize OpenAI client (lazy initialization)
client = None

def get_openai_client():
    global client
    if client is None:
        client = OpenAI(api_key=OPENAI_API_KEY)
    return client

def extract_standardized_category(analysis_data, analysis_type):
    """
    Extract standardized category information from analysis data.
    Returns a consistent category object with name, source, and saas_type.
    """
    try:
        category_info = {
            "name": "Unknown",
            "source": "unknown",
            "saas_type": "Unknown"
        }
        
        # First, check if there's already a standardized category stored in the data
        # This handles migrated data from the database
        if isinstance(analysis_data, dict):
            # Check for migrated standardized category in AI analysis
            if analysis_data.get("ai_analysis") and isinstance(analysis_data["ai_analysis"], dict):
                if "_standardized_category" in analysis_data["ai_analysis"]:
                    return analysis_data["ai_analysis"]["_standardized_category"]
            
            # Check for migrated standardized category in the root of the data
            if "_standardized_category" in analysis_data:
                return analysis_data["_standardized_category"]
        
        if analysis_type == "ai" and analysis_data:
            # For AI analysis, check the metrics data
            if isinstance(analysis_data, dict) and analysis_data.get("metrics"):
                metrics = analysis_data["metrics"]
                
                # Check for forced_category first
                data_sources = metrics.get("data_sources", {})
                if data_sources.get("forced_category"):
                    category_name = data_sources["forced_category"]
                    category_info.update({
                        "name": category_name,
                        "source": "forced"
                    })
                    if category_name in BUSINESS_CATEGORIES_BENCHMARKS:
                        category_info["saas_type"] = BUSINESS_CATEGORIES_BENCHMARKS[category_name].get("type", "Unknown")
                    return category_info
                
                # Check for benchmark_data.category
                if metrics.get("benchmark_data") and metrics["benchmark_data"].get("category"):
                    category_name = metrics["benchmark_data"]["category"]
                    category_info.update({
                        "name": category_name,
                        "source": "ai_categorisation"
                    })
                    if category_name in BUSINESS_CATEGORIES_BENCHMARKS:
                        category_info["saas_type"] = BUSINESS_CATEGORIES_BENCHMARKS[category_name].get("type", "Unknown")
                    return category_info
        
        elif analysis_type == "combined" and analysis_data:
            # For combined analysis, check AI analysis first, then Apify data
            if isinstance(analysis_data, dict):
                # Check AI analysis part
                ai_analysis = analysis_data.get("ai_analysis", {})
                if ai_analysis and isinstance(ai_analysis, dict) and ai_analysis.get("metrics"):
                    metrics = ai_analysis["metrics"]
                    
                    # Check for forced_category in data_sources first
                    data_sources = metrics.get("data_sources", {})
                    if data_sources.get("forced_category"):
                        category_name = data_sources["forced_category"]
                        category_info.update({
                            "name": category_name,
                            "source": "forced"
                        })
                        if category_name in BUSINESS_CATEGORIES_BENCHMARKS:
                            category_info["saas_type"] = BUSINESS_CATEGORIES_BENCHMARKS[category_name].get("type", "Unknown")
                        return category_info
                    
                    # Check for benchmark_data.category
                    if metrics.get("benchmark_data") and metrics["benchmark_data"].get("category"):
                        category_name = metrics["benchmark_data"]["category"]
                        category_info.update({
                            "name": category_name,
                            "source": "ai_categorisation"
                        })
                        if category_name in BUSINESS_CATEGORIES_BENCHMARKS:
                            category_info["saas_type"] = BUSINESS_CATEGORIES_BENCHMARKS[category_name].get("type", "Unknown")
                        return category_info
                
                # Check Apify data for any category information
                apify_data = analysis_data.get("apify_data", [])
                if apify_data and len(apify_data) > 0:
                    apify_item = apify_data[0]
                    if isinstance(apify_item, dict):
                        category = apify_item.get("Category") or apify_item.get("category")
                        if category:
                            category_info.update({
                                "name": category,
                                "source": "apify"
                            })
                            if category in BUSINESS_CATEGORIES_BENCHMARKS:
                                category_info["saas_type"] = BUSINESS_CATEGORIES_BENCHMARKS[category].get("type", "Unknown")
                            return category_info
        
        elif analysis_type == "apify" and analysis_data:
            # For Apify analysis, check if there's any category information
            if isinstance(analysis_data, list) and len(analysis_data) > 0:
                apify_item = analysis_data[0]
                if isinstance(apify_item, dict):
                    category = apify_item.get("Category") or apify_item.get("category")
                    if category:
                        category_info.update({
                            "name": category,
                            "source": "apify"
                        })
                        if category in BUSINESS_CATEGORIES_BENCHMARKS:
                            category_info["saas_type"] = BUSINESS_CATEGORIES_BENCHMARKS[category].get("type", "Unknown")
                        return category_info
        
        return category_info
        
    except Exception as e:
        print(f"Error extracting standardized category: {e}")
        return {
            "name": "Unknown",
            "source": "unknown",
            "saas_type": "Unknown"
        }

def extract_saas_type(analysis_data, analysis_type):
    """Extract SaaS type (B2B or B2C) from analysis data"""
    try:
        if analysis_type == "ai" and analysis_data:
            # For AI analysis, check the metrics data
            if isinstance(analysis_data, dict) and analysis_data.get("metrics"):
                metrics = analysis_data["metrics"]
                if metrics.get("benchmark_data") and metrics["benchmark_data"].get("category"):
                    category = metrics["benchmark_data"]["category"]
                    if category in BUSINESS_CATEGORIES_BENCHMARKS:
                        return BUSINESS_CATEGORIES_BENCHMARKS[category].get("type", "Unknown")
        
        elif analysis_type == "combined" and analysis_data:
            # For combined analysis, check AI analysis first, then Apify data
            if isinstance(analysis_data, dict):
                # Check AI analysis part
                ai_analysis = analysis_data.get("ai_analysis", {})
                if ai_analysis and isinstance(ai_analysis, dict) and ai_analysis.get("metrics"):
                    metrics = ai_analysis["metrics"]
                    
                    # Check for forced_category in data_sources first
                    data_sources = metrics.get("data_sources", {})
                    if data_sources.get("forced_category"):
                        category = data_sources["forced_category"]
                        if category in BUSINESS_CATEGORIES_BENCHMARKS:
                            return BUSINESS_CATEGORIES_BENCHMARKS[category].get("type", "Unknown")
                    
                    # Check for benchmark_data.category
                    if metrics.get("benchmark_data") and metrics["benchmark_data"].get("category"):
                        category = metrics["benchmark_data"]["category"]
                        if category in BUSINESS_CATEGORIES_BENCHMARKS:
                            return BUSINESS_CATEGORIES_BENCHMARKS[category].get("type", "Unknown")
                
                # Check Apify data for any category information
                apify_data = analysis_data.get("apify_data", [])
                if apify_data and len(apify_data) > 0:
                    # Look for any category information in Apify data
                    apify_item = apify_data[0]
                    if isinstance(apify_item, dict):
                        # Check if there's any category field in Apify data
                        category = apify_item.get("Category") or apify_item.get("category")
                        if category and category in BUSINESS_CATEGORIES_BENCHMARKS:
                            return BUSINESS_CATEGORIES_BENCHMARKS[category].get("type", "Unknown")
        
        elif analysis_type == "apify" and analysis_data:
            # For Apify analysis, check if there's any category information
            if isinstance(analysis_data, list) and len(analysis_data) > 0:
                apify_item = analysis_data[0]
                if isinstance(apify_item, dict):
                    # Check if there's any category field in Apify data
                    category = apify_item.get("Category") or apify_item.get("category")
                    if category and category in BUSINESS_CATEGORIES_BENCHMARKS:
                        return BUSINESS_CATEGORIES_BENCHMARKS[category].get("type", "Unknown")
        
        return "Unknown"
        
    except Exception as e:
        print(f"Error extracting SaaS type: {e}")
        return "Unknown"

# ======= Utility Functions =======
def normalize_domain(website_input):
    """Normalize domain to avoid duplicates like domain.com vs www.domain.com"""
    domain = website_input.replace('https://', '').replace('http://', '')
    domain = domain.split('/')[0]
    if domain.startswith('www.'):
        domain = domain[4:]
    return domain.lower().strip()

def normalize_url(url: str) -> str:
    """Add https:// if no protocol provided"""
    parsed = urlparse(url)
    if not parsed.scheme:
        url = "https://" + url
    return url

def calculate_geometric_mean(values):
    """Calculate geometric mean of a list of values"""
    if not values or any(v <= 0 for v in values):
        return 0
    product = 1
    for value in values:
        product *= value
    return product ** (1.0 / len(values))

def clamp(value, min_value, max_value):
    """Clamp a numeric value between min_value and max_value"""
    try:
        return max(min_value, min(max_value, float(value)))
    except Exception:
        return min_value

def median_of_last_n(values, n=3):
    """Return the median of the first n values (assumes values already in desired order)"""
    if not values:
        return 0
    sample = values[:n]
    if not sample:
        return 0
    sorted_sample = sorted(sample)
    m = len(sorted_sample)
    mid = m // 2
    if m % 2 == 1:
        return float(sorted_sample[mid])
    return float((sorted_sample[mid - 1] + sorted_sample[mid]) / 2)

def calculate_blended_visits(values, n=3):
    """
    Calculate blended traffic metric: mean of median and latest traffic.
    This balances stability (median) with recency (latest month).
    """
    if not values:
        return 0
    sample = values[:n]
    if not sample:
        return 0
    
    median_visits = median_of_last_n(values, n)
    latest_visits = float(sample[0])  # Most recent month
    
    blended = (median_visits + latest_visits) / 2
    return blended

def calculate_confidence_score(monthly_visits, cvr_source, abv_source, has_engagement_data, total_months_available):
    """
    Calculate confidence score (0-100) based on data quality factors.
    Higher score = more reliable estimate.
    """
    confidence = 100
    
    # 1. Traffic data availability
    if total_months_available < 3:
        confidence -= 30
    elif total_months_available < 6:
        confidence -= 15
    elif total_months_available < 12:
        confidence -= 5
    
    # 2. Traffic volatility (coefficient of variation)
    if len(monthly_visits) >= 3:
        visits_sample = monthly_visits[:3]
        mean_visits = sum(visits_sample) / len(visits_sample)
        if mean_visits > 0:
            variance = sum((x - mean_visits) ** 2 for x in visits_sample) / len(visits_sample)
            std_dev = variance ** 0.5
            cv = std_dev / mean_visits
            
            if cv > 0.5:  # High volatility
                confidence -= 20
            elif cv > 0.3:  # Moderate volatility
                confidence -= 10
    
    # 3. CVR source quality
    if cvr_source == "benchmark":
        confidence -= 25
    elif cvr_source == "estimated":
        confidence -= 10
    
    # 4. ABV source quality
    if abv_source == "benchmark":
        confidence -= 25
    elif abv_source == "single_price":
        confidence -= 10
    elif abv_source == "estimated":
        confidence -= 5
    
    # 5. Engagement data availability
    if not has_engagement_data:
        confidence -= 15
    
    # 6. Traffic trend (declining is less reliable)
    if len(monthly_visits) >= 3:
        latest = monthly_visits[0]
        oldest = monthly_visits[2]
        if oldest > 0 and latest < oldest * 0.7:  # Declining >30%
            confidence -= 10
    
    return max(confidence, 20)  # Minimum 20% confidence

def calculate_mrr_range(mrr, confidence_score):
    """
    Calculate MRR range (low/high) based on confidence score.
    Lower confidence = wider range.
    """
    # Uncertainty margin: 10% at 100% confidence, up to 70% at 20% confidence
    uncertainty_margin = 0.1 + (0.7 * (100 - confidence_score) / 80)
    
    mrr_low = mrr * (1 - uncertainty_margin)
    mrr_high = mrr * (1 + uncertainty_margin)
    
    return round(mrr_low, 2), round(mrr_high, 2), round(uncertainty_margin * 100, 1)

def extract_engagement_metrics(apify_data):
    """Extract engagement metrics (bounce rate, pages per visit, time on site seconds) from Apify data.
    Supports both top-level fields and nested under 'Engagments'/'Engagements'.
    Returns a tuple (bounce_rate, pages_per_visit, time_on_site_seconds) or (None, None, None) if missing.
    """
    try:
        if not apify_data or not isinstance(apify_data, list) or len(apify_data) == 0:
            return None, None, None
        data = apify_data[0]

        candidate_sources = [data]
        # Apify sometimes nests under 'Engagments' (sic) or 'Engagements'
        for key in ('Engagments', 'Engagements', 'Engagement'):
            nested = data.get(key)
            if isinstance(nested, dict):
                candidate_sources.append(nested)

        def to_float(x):
            if x is None:
                return None
            try:
                if isinstance(x, str):
                    x = x.replace(',', '')
                return float(x)
            except Exception:
                return None

        bounce = pages = time_on_site = None
        for source in candidate_sources:
            if bounce is None:
                bounce = to_float(source.get('BounceRate'))
            if pages is None:
                pages = to_float(source.get('PagePerVisit') or source.get('PagesPerVisit'))
            if time_on_site is None:
                time_on_site = to_float(source.get('TimeOnSite') or source.get('AverageVisitDuration'))

        if bounce is not None and bounce > 1:
            # Convert percent to decimal if needed
            bounce = bounce / 100.0

        # Validate non-negative reasonable values
        if bounce is None or bounce < 0 or bounce > 1:
            bounce = None
        if pages is None or pages <= 0:
            pages = None
        if time_on_site is None or time_on_site <= 0:
            time_on_site = None

        return bounce, pages, time_on_site
    except Exception:
        return None, None, None

def compute_q_quality_and_f_dim(median_visits, bounce_rate, pages_per_visit, time_on_site_seconds):
    """Compute engagement quality (q_quality) and diminishing returns factor (f_dim).
    If any metric is missing, return (None, None) to signal caller to fallback.
    """
    if median_visits <= 0:
        return None, None
    if bounce_rate is None or pages_per_visit is None or time_on_site_seconds is None:
        return None, None
    try:
        # Engagement quality factor with gentle exponents
        q_quality_raw = ((1.0 - bounce_rate) ** 0.6) * ((pages_per_visit / 3.0) ** 0.2) * ((time_on_site_seconds / 120.0) ** 0.2)
        q_quality = clamp(q_quality_raw, 0.5, 1.5)
        # Diminishing returns factor based on scale
        f_dim = 1.0 / (1.0 + 0.25 * math.log(1.0 + (median_visits / 100000.0)))
        return q_quality, f_dim
    except Exception:
        return None, None

def extract_monthly_visits(apify_data):
    """Extract monthly visits from apify data and return list of values"""
    if not apify_data or not isinstance(apify_data, list) or len(apify_data) == 0:
        return []
    
    data = apify_data[0]
    estimated_visits = data.get('EstimatedMonthlyVisits', {})
    
    if not estimated_visits:
        return []
    
    visits = []
    for date, visit_count in estimated_visits.items():
        try:
            if isinstance(visit_count, str):
                visit_count = visit_count.replace(',', '')
            visits.append(int(float(visit_count)))
        except (ValueError, TypeError):
            continue
    
    return visits

def extract_monthly_visits_for_mrr(apify_data):
    """
    Extract monthly visits for MRR/ARR calculations.
    Returns only the most recent 3 months to maintain consistency with original behavior.
    """
    if not apify_data or not isinstance(apify_data, list) or len(apify_data) == 0:
        return []
    
    data = apify_data[0]
    estimated_visits = data.get('EstimatedMonthlyVisits', {})
    
    if not estimated_visits:
        return []
    
    # Convert to list of (date, visits) tuples and sort by date (most recent first)
    visits_list = []
    for date, visit_count in estimated_visits.items():
        try:
            if isinstance(visit_count, str):
                visit_count = visit_count.replace(',', '')
            visits_list.append((date, int(float(visit_count))))
        except (ValueError, TypeError):
            continue
    
    # Sort by date (most recent first) and take only the first 3
    visits_list.sort(key=lambda x: x[0], reverse=True)
    recent_visits = [visit for _, visit in visits_list[:3]]
    
    return recent_visits

def extract_monthly_visits_chronological(apify_data):
    """
    Extract monthly visits in chronological order (oldest first).
    Used for historical data analysis and trending.
    """
    if not apify_data or not isinstance(apify_data, list) or len(apify_data) == 0:
        return []
    
    data = apify_data[0]
    estimated_visits = data.get('EstimatedMonthlyVisits', {})
    
    if not estimated_visits:
        return []
    
    # Convert to list of (date, visits) tuples and sort by date (oldest first)
    visits_list = []
    for date, visit_count in estimated_visits.items():
        try:
            if isinstance(visit_count, str):
                visit_count = visit_count.replace(',', '')
            visits_list.append((date, int(float(visit_count))))
        except (ValueError, TypeError):
            continue
    
    # Sort by date (oldest first)
    visits_list.sort(key=lambda x: x[0])
    chronological_visits = [visit for _, visit in visits_list]
    
    return chronological_visits

def extract_churn_rate(apify_data):
    """Extract churn rate from apify data, return default if not found"""
    if not apify_data or not isinstance(apify_data, list) or len(apify_data) == 0:
        return SAAS_BENCHMARKS['default_churn_rate']
    
    data = apify_data[0]
    churn_fields = ['ChurnRate', 'churn_rate', 'Churn', 'churn']
    
    for field in churn_fields:
        if field in data and data[field]:
            try:
                churn = float(data[field])
                if churn > 1:
                    churn = churn / 100
                return churn
            except (ValueError, TypeError):
                continue
    
    return SAAS_BENCHMARKS['default_churn_rate']

def calculate_mrr_arr(monthly_visits, churn_rate):
    """Calculate MRR and ARR using available data.
    New approach: attempt median-of-3 with engagement quality and diminishing returns (no churn inside).
    Fallback: previous formula using benchmarks and churn if engagement data not available.
    Note: This function does not receive engagement data directly, so we keep legacy behavior here.
    """
    if len(monthly_visits) < 3:
        return 0, 0, "insufficient_data"
    
    # Ensure we're using the most recent 3 months for MRR calculation
    visits_sample = monthly_visits[:3]
    
    # Use regular mean if any of the 3 last monthly visits equals 0
    # Otherwise use geometric mean
    if 0 in visits_sample:
        # Use regular mean when there's a 0 in the data
        visits_mean = sum(visits_sample) / len(visits_sample)
        mean_type = "regular_mean"
    else:
        # Use geometric mean when all values are > 0
        visits_mean = calculate_geometric_mean(visits_sample)
        mean_type = "geometric_mean"
    
    if visits_mean == 0:
        return 0, 0, "zero_traffic"
    
    # Handle None churn_rate
    if churn_rate is None:
        churn_rate = 0.05  # Default churn rate
    
    # Legacy baseline formula (kept for fallback compatibility in contexts that lack engagement metrics)
    mrr = (visits_mean *
           SAAS_BENCHMARKS['estimated_cvr'] *
           SAAS_BENCHMARKS['estimated_avg_price'] *
           (1 - (churn_rate / 2)))
    
    arr = mrr * 12
    
    return round(mrr, 2), round(arr, 2), mean_type

def get_most_recent_monthly_visits(apify_data, months=3):
    """
    Get the most recent N months of monthly visits data.
    This ensures the analyze endpoint returns consistent data regardless of historical data.
    
    Args:
        apify_data: The Apify data
        months: Number of most recent months to return (default: 3)
        
    Returns:
        dict: Most recent monthly visits data
    """
    if not apify_data or not isinstance(apify_data, list) or len(apify_data) == 0:
        return {}
    
    data = apify_data[0]
    estimated_visits = data.get('EstimatedMonthlyVisits', {})
    
    if not estimated_visits:
        return {}
    
    # Convert to list of (date, visits) tuples and sort by date (most recent first)
    visits_list = []
    for date, visit_count in estimated_visits.items():
        try:
            if isinstance(visit_count, str):
                visit_count = visit_count.replace(',', '')
            visits_list.append((date, int(float(visit_count))))
        except (ValueError, TypeError):
            continue
    
    # Sort by date (most recent first) and take only the specified number of months
    visits_list.sort(key=lambda x: x[0], reverse=True)
    recent_visits = dict(visits_list[:months])
    
    return recent_visits

def add_financial_estimates(data):
    """Add MRR and ARR estimates to the response data"""
    try:
        if not data or not isinstance(data, list) or len(data) == 0:
            print("⚠️  No valid data provided to add_financial_estimates")
            return data
        
        # Ensure data[0] is a dictionary
        if not isinstance(data[0], dict):
            print(f"⚠️  data[0] is not a dictionary: {type(data[0])}")
            return data
        
        # Use the MRR-specific function to get only the most recent 3 months
        monthly_visits_for_mrr = extract_monthly_visits_for_mrr(data)
        churn_rate = extract_churn_rate(data)
        mrr, arr, mean_type = calculate_mrr_arr(monthly_visits_for_mrr, churn_rate)
        
        # Calculate the appropriate mean for display
        visits_sample = monthly_visits_for_mrr[:3] if len(monthly_visits_for_mrr) >= 3 else monthly_visits_for_mrr
        if mean_type == "regular_mean":
            visits_mean = sum(visits_sample) / len(visits_sample) if visits_sample else 0
            formula_used = f"{mean_type}_visits * cvr * avg_price * (1 - churn_rate/2)"
        else:
            visits_mean = calculate_geometric_mean(visits_sample) if visits_sample else 0
            formula_used = f"{mean_type}_visits * cvr * avg_price * (1 - churn_rate/2)"
        
        # Calculate very_estimated_mrr using basic SaaS benchmarks
        # Define basic SaaS benchmarks regardless of visits_mean value
        basic_cvr = 0.05  # 5%
        basic_abv = 50.0  # $50
        basic_churn = 0.05  # 5%

        very_estimated_mrr = 0
        very_estimated_arr = 0
        if visits_mean > 0:
            very_estimated_mrr = (visits_mean *
                                 basic_cvr *
                                 basic_abv *
                                 (1 - (basic_churn / 2)))
            very_estimated_arr = very_estimated_mrr * 12
        
        # Get total available months for context
        total_monthly_visits = extract_monthly_visits(data)
        total_available_months = len(total_monthly_visits)
        
        financial_estimates = {
            'estimated_mrr': mrr,
            'estimated_arr': arr,
            'very_estimated_mrr': round(very_estimated_mrr, 2),
            'very_estimated_arr': round(very_estimated_arr, 2),
            'calculation_details': {
                'monthly_visits_used': visits_sample,
                f'{mean_type}_visits': visits_mean,
                'mean_type_used': mean_type,
                'estimated_cvr': SAAS_BENCHMARKS['estimated_cvr'],
                'estimated_avg_price': SAAS_BENCHMARKS['estimated_avg_price'],
                'churn_rate_used': churn_rate,
                'formula_used': formula_used,
                'data_context': {
                    'total_available_months': total_available_months,
                    'months_used_for_mrr': len(visits_sample),
                    'note': f'MRR calculation uses the {len(visits_sample)} most recent months out of {total_available_months} total months available'
                },
                'very_estimated_calculation': {
                    'cvr_used': basic_cvr,
                    'abv_used': basic_abv,
                    'churn_rate_used': basic_churn,
                    'formula_used': f"{mean_type}_visits * 0.05 * 50 * (1 - 0.05/2)",
                    'note': 'Basic SaaS benchmarks: 5% CVR, $50 ABV, 5% churn'
                }
            }
        }
        
        data[0]['financial_estimates'] = financial_estimates
        print(f"✅ Added financial estimates: MRR=${mrr}, ARR=${arr}")
        print(f"   Used {len(visits_sample)} months out of {total_available_months} available")
        
        return data
        
    except Exception as e:
        print(f"❌ Error in add_financial_estimates: {e}")
        return data

# ======= AI Analysis Functions =======
def fetch_website_html(url):
    """Fetch HTML from a website and clean it for analysis"""
    try:
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        print(f"Fetching: {url}")
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        for element in soup(['script', 'style', 'noscript']):
            element.decompose()
        
        html_content = str(soup)
        
        max_length = 15000
        if len(html_content) > max_length:
            html_content = html_content[:max_length] + "\n<!-- HTML truncated for processing -->"
        
        print(f"HTML fetched successfully ({len(html_content)} characters)")
        return html_content
                
    except Exception as e:
        print(f"Error fetching website: {e}")
        return None

def find_pricing_section(soup: BeautifulSoup):
    """Find the most relevant pricing section on the page"""
    candidates = []
    
    for tag in soup.find_all(["section", "div", "main"]):
        text = tag.get_text(separator=" ", strip=True)
        score = sum(1 for kw in KEYWORDS if kw in text.lower())
        
        if tag.get('class'):
            class_text = ' '.join(tag['class']).lower()
            if any(kw in class_text for kw in ['pricing', 'plan', 'price']):
                score += 3
                
        if tag.get('id'):
            id_text = tag['id'].lower()
            if any(kw in id_text for kw in ['pricing', 'plan', 'price']):
                score += 3
        
        if score > 0:
            candidates.append((score, tag))
    
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1] if candidates else None

def get_pricing_html(base_url: str):
    """Try to find pricing information from common pricing pages"""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    checked_urls = set()

    for path in COMMON_PATHS:
        full_url = urljoin(base_url, path)
        if full_url in checked_urls:
            continue
        checked_urls.add(full_url)

        try:
            print(f"Checking: {full_url}")
            res = requests.get(full_url, headers=headers, timeout=10)
            if res.status_code != 200:
                continue

            soup = BeautifulSoup(res.text, "html.parser")

            for tag in soup(["script", "style", "noscript", "svg"]):
                tag.decompose()

            pricing_section = find_pricing_section(soup)
            if pricing_section:
                pricing_html = str(pricing_section)
                # Limit pricing section size to prevent token limit issues
                max_section_chars = 500000  # ~125k tokens
                if len(pricing_html) > max_section_chars:
                    print(f"⚠️  Pricing section truncated from {len(pricing_html)} to {max_section_chars} characters")
                    pricing_html = pricing_html[:max_section_chars] + "\n<!-- Pricing section truncated -->"
                
                print(f"✅ Pricing section found at: {full_url} ({len(pricing_html)} characters)")
                return pricing_html, full_url

        except Exception as e:
            print(f"Error checking {full_url}: {e}")
            continue

    return None, None

def run_parallel_analyses(html_content, pricing_html):
    """Run both API calls concurrently"""
    print("\n⚡ Running both analyses in parallel...")
    
    start_time = time.time()
    
    def run_general_analysis():
        """Wrapper to run general analysis synchronously with retry logic"""
        max_retries = 3
        retry_delay = 2  # seconds
        
        for attempt in range(max_retries):
            try:
                print(f"🔄 Starting general website analysis (attempt {attempt + 1}/{max_retries})...")
                
                system_message = f"""You are a SaaS website classifier.

IMPORTANT: You must choose the category from ONLY these exact options (case-sensitive):
{chr(10).join([f"- {cat}" for cat in BUSINESS_CATEGORIES])}

For category selection, focus on the primary business model and target audience. Choose the most specific and accurate category.

Return ONLY a valid JSON object with this exact structure:
{{
    "categories": [
        {{
            "category": "Category Name",
            "certainty": 85.5
        }},
        {{
            "category": "Category Name", 
            "certainty": 72.3
        }},
        {{
            "category": "Category Name",
            "certainty": 45.1
        }}
    ]
}}

Choose the top 3 most likely categories with confidence scores."""

                user_prompt = f"""Analyze this website HTML and determine the most likely business categories.

Main Website HTML (first 2000 chars):
{html_content[:2000]}

"""

                try:
                    # Use Chat Completions API with gpt-5-mini
                    print(f"🔄 Calling Chat Completions (gpt-5-mini) attempt {attempt + 1}...")
                    response = get_openai_client().chat.completions.create(
                        model="gpt-5-mini",
                        messages=[
                            {"role": "system", "content": system_message},
                            {"role": "user", "content": user_prompt}
                        ]
                    )
                    result = response.choices[0].message.content or ""
                    result = result.strip()
                    if result.startswith("```"):
                        result = re.sub(r"```(?:json)?\s*([\s\S]*?)```", r"\1", result, flags=re.DOTALL).strip()
                    print(f"✅ Chat Completions successful on attempt {attempt + 1}")
                    return result
                except Exception as openai_error:
                    print(f"❌ OpenAI API error on attempt {attempt + 1}: {openai_error}")
                    if attempt < max_retries - 1:
                        print(f"⏳ Retrying in {retry_delay} seconds...")
                        time.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                    else:
                        print("❌ All retry attempts failed for general analysis")
                        return None
            
            except Exception as e:
                print(f"❌ Error with general analysis API on attempt {attempt + 1}: {e}")
                if attempt < max_retries - 1:
                    print(f"⏳ Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    print("❌ All retry attempts failed for general analysis")
                    return None
        
        return None
    
    def run_pricing_analysis():
        """Wrapper to run pricing analysis synchronously with retry logic"""
        if not pricing_html:
            return None
        
        max_retries = 3
        retry_delay = 1  # seconds (reduced for faster retries)
        
        for attempt in range(max_retries):
            try:
                print(f"🔄 Starting pricing extraction (attempt {attempt + 1}/{max_retries})...")
                
                system_prompt = """You are a SaaS pricing extractor.

You will receive raw HTML from a website. Your task is to extract all available pricing plans and return them in structured JSON format.

Each plan should include:
- plan_name (e.g., "Basic", "Pro", "Enterprise")
- price (numeric value only, e.g., "19" not "$19")
- currency (e.g., "$", "€", "£")
- billing_period (e.g., "monthly", "annually", "one-time")
- features (array of key features or descriptions for this plan)

If there are multiple billing periods for the same plan, create separate entries.

Return as JSON array of plan objects. Respond ONLY with valid JSON - no markdown, no explanations."""

                try:
                    # Use Chat Completions API with gpt-4o-mini (stable)
                    print(f"🔄 Calling Chat Completions for pricing (gpt-4o-mini) attempt {attempt + 1}...")
                    
                    # Truncate pricing HTML to prevent token limit exceeded error and improve performance
                    # Limit to ~30k tokens = ~120k characters to leave room for system prompt and reduce processing time
                    max_pricing_chars = 120000
                    truncated_pricing_html = pricing_html[:max_pricing_chars]
                    if len(pricing_html) > max_pricing_chars:
                        print(f"⚠️  Pricing HTML truncated from {len(pricing_html)} to {max_pricing_chars} characters to prevent token limit exceeded")
                        truncated_pricing_html += "\n<!-- HTML truncated for processing -->"
                    
                    # Debug: estimate token count for both system prompt and user content
                    system_tokens = len(system_prompt) // 4
                    user_tokens = len(truncated_pricing_html) // 4
                    total_estimated = system_tokens + user_tokens
                    print(f"📊 Estimated tokens - System: ~{system_tokens:,}, User: ~{user_tokens:,}, Total: ~{total_estimated:,}")
                    
                    if total_estimated > 60000:
                        print(f"⚠️  WARNING: Total estimated tokens ({total_estimated:,}) is close to limit (128,000)")
                        # Further truncate if needed
                        remaining_chars = (60000 - system_tokens) * 4
                        if remaining_chars < len(truncated_pricing_html):
                            truncated_pricing_html = truncated_pricing_html[:remaining_chars] + "\n<!-- Further truncated for safety -->"
                            print(f"⚠️  Further truncated to {remaining_chars:,} characters for safety")
                    
                    res = get_openai_client().chat.completions.create(
                        model="gpt-4.1-nano",
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"Extract pricing plans from this HTML:\n\n{truncated_pricing_html}"}
                        ],
                        temperature=0.1
                    )
                    content = (res.choices[0].message.content or "").strip()
                    if content.startswith("```"):
                        content = re.sub(r"```(?:json)?\s*([\s\S]*?)```", r"\1", content).strip()

                    # More robust JSON extraction - try to find complete JSON array
                    original_content = content

                    # First, try to parse the entire content as JSON
                    try:
                        data = json.loads(content)
                        if isinstance(data, list):
                            return data
                    except json.JSONDecodeError:
                        pass

                    # If that fails, try to extract the first complete JSON array
                    # Use a more precise regex that looks for balanced brackets
                    import re
                    # Find the first complete JSON array by counting brackets
                    start_idx = content.find('[')
                    if start_idx != -1:
                        bracket_count = 0
                        in_string = False
                        escape_next = False

                        for i in range(start_idx, len(content)):
                            char = content[i]

                            if escape_next:
                                escape_next = False
                                continue

                            if char == '\\' and in_string:
                                escape_next = True
                                continue

                            if char == '"' and not escape_next:
                                in_string = not in_string
                                continue

                            if not in_string:
                                if char == '[':
                                    bracket_count += 1
                                elif char == ']':
                                    bracket_count -= 1
                                    if bracket_count == 0:
                                        # Found the end of a complete JSON array
                                        json_str = content[start_idx:i+1]
                                        try:
                                            data = json.loads(json_str)
                                            if isinstance(data, list):
                                                return data
                                        except json.JSONDecodeError:
                                            continue

                    # If all else fails, try the original regex as fallback
                    match = re.search(r"\[.*\]", content, flags=re.DOTALL)
                    if match:
                        content = match.group(0)
                    data = json.loads(content)
                    print(f"✅ Chat Completions pricing extraction successful on attempt {attempt + 1}")
                    return data
                except Exception as openai_error:
                    print(f"❌ OpenAI pricing analysis error on attempt {attempt + 1}: {openai_error}")
                    if attempt < max_retries - 1:
                        print(f"⏳ Retrying in {retry_delay} seconds...")
                        time.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                    else:
                        print("❌ All retry attempts failed for pricing analysis")
                        return None

            except json.JSONDecodeError as e:
                print(f"❌ JSON decoding failed on attempt {attempt + 1}:", e)
                if attempt < max_retries - 1:
                    print(f"⏳ Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    print("❌ All retry attempts failed for pricing analysis")
                    return None
            except Exception as e:
                print(f"❌ Pricing extraction error on attempt {attempt + 1}:", e)
                if attempt < max_retries - 1:
                    print(f"⏳ Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    print("❌ All retry attempts failed for pricing analysis")
                    return None

        return None
    
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            general_future = executor.submit(run_general_analysis)
            pricing_future = executor.submit(run_pricing_analysis)
            
            general_data = general_future.result()
            pricing_data = pricing_future.result()
        
        end_time = time.time()
        api_time = end_time - start_time
        print(f"⚡ Parallel API calls completed in {api_time:.2f} seconds")
        
        return general_data, pricing_data, api_time
    except Exception as e:
        print(f"❌ Critical error in parallel analyses: {e}")
        end_time = time.time()
        api_time = end_time - start_time
        print(f"⚡ Parallel API calls failed after {api_time:.2f} seconds")
        return None, None, api_time

def calculate_metrics(general_data, pricing_data):
    """Calculate CVR, ABV, and MRR/ARR based on category and pricing data"""
    metrics = {
        "cvr": None,
        "abv": None,
        "abv_source": None,
        "estimated_mrr": None,
        "estimated_arr": None,
        "benchmark_data": None,
        "data_sources": {
            "cvr_source": None,
            "abv_source": None,
            "pricing_plans_used": [],
            "benchmark_used": None,
            "mrr_calculation": None
        }
    }
    
    if not general_data:
        return metrics
    
    # Extract category from the new categorization format (highest certainty first)
    category = None
    if general_data.get('categories') and len(general_data['categories']) > 0:
        # Sort by certainty (highest first) and take the top one
        sorted_categories = sorted(general_data['categories'], key=lambda x: x['certainty'], reverse=True)
        category = sorted_categories[0]['category']
        certainty = sorted_categories[0]['certainty']
        print(f"✅ Classified as: {category} ({certainty}% certainty) - highest confidence")
    else:
        category = general_data.get('category')  # Fallback to old format
    
    if not category or category not in BUSINESS_CATEGORIES_BENCHMARKS:
        return metrics
    
    benchmark = BUSINESS_CATEGORIES_BENCHMARKS[category]
    
    # Set CVR from benchmark
    metrics["cvr"] = benchmark["cvr"]
    metrics["data_sources"]["cvr_source"] = f"benchmark_{category}"
    metrics["benchmark_data"] = {
        "category": category,
        "benchmark_cvr": benchmark["cvr"],
        "benchmark_abv": benchmark["benchmark_abv"]
    }
    
    # Calculate ABV from AI pricing data if available
    ai_prices = []
    pricing_plans_used = []
    
    if pricing_data and isinstance(pricing_data, list):
        for plan in pricing_data:
            try:
                price = float(plan.get('price', 0))
                if price > 0:
                    billing_period = str(plan.get('billing_period', '')).lower()
                    original_price = price
                    
                    # Convert to monthly pricing
                    if 'year' in billing_period or 'annual' in billing_period:
                        price = price / 12  # Convert yearly to monthly
                    elif 'week' in billing_period:
                        price = price * 4.33  # Convert weekly to monthly (52/12)
                    elif 'day' in billing_period:
                        price = price * 30  # Convert daily to monthly
                    
                    ai_prices.append(price)
                    pricing_plans_used.append({
                        "plan_name": plan.get('plan_name', 'Unknown'),
                        "original_price": original_price,
                        "billing_period": plan.get('billing_period', 'monthly'),
                        "monthly_price": price
                    })
            except (ValueError, TypeError):
                continue
    
    # Determine ABV source and calculate
    if ai_prices:
        # Use mean of AI pricing data
        metrics["abv"] = round(sum(ai_prices) / len(ai_prices), 2)
        metrics["abv_source"] = f"ai_pricing_mean_from_{len(ai_prices)}_plans"
        metrics["data_sources"]["abv_source"] = "ai_pricing_extraction"
        metrics["data_sources"]["pricing_plans_used"] = pricing_plans_used
        metrics["data_sources"]["benchmark_used"] = None
    elif benchmark["benchmark_abv"] is not None:
        # Fallback to benchmark (benchmark_abv values are already monthly)
        metrics["abv"] = round(benchmark["benchmark_abv"], 2)
        metrics["abv_source"] = "benchmark_fallback"
        metrics["data_sources"]["abv_source"] = "benchmark_fallback"
        metrics["data_sources"]["benchmark_used"] = category
        metrics["data_sources"]["pricing_plans_used"] = []
    else:
        # Fallback to general SaaS benchmark when no pricing data available
        general_abv = SAAS_BENCHMARKS['estimated_avg_price']
        metrics["abv"] = general_abv
        metrics["abv_source"] = "general_saas_benchmark_fallback"
        metrics["data_sources"]["abv_source"] = "general_saas_benchmark_fallback"
        metrics["data_sources"]["benchmark_used"] = "general_saas"
        metrics["data_sources"]["pricing_plans_used"] = []
    
    # MRR/ARR calculation will be handled in analyze_website_ai function
    # using real traffic data from Apify analysis when available
    metrics["data_sources"]["mrr_calculation"] = {
        "note": "MRR calculation will be performed using real traffic data from Apify analysis"
    }
    
    return metrics

def analyze_website_ai(url):
    """AI-based website analysis function with real traffic data for MRR calculation"""
    if not url:
        return {"error": "URL is required"}
    
    url = normalize_url(url)
    domain = normalize_domain(url)
    
    total_start_time = time.time()
    
    print("\n🔍 STEP 1: Fetching website content...")
    fetch_start = time.time()
    html_content = fetch_website_html(url)
    fetch_time = time.time() - fetch_start
    
    # Track HTML fetch success
    html_base = html_content is not None and len(html_content) > 0
    
    if not html_content:
        return {"error": "Failed to fetch website content"}
    
    print("\n💰 STEP 2: Searching for pricing information...")
    pricing_search_start = time.time()
    pricing_html, final_url = get_pricing_html(url)
    pricing_search_time = time.time() - pricing_search_start
    
    # Track pricing HTML fetch success
    html_pricing = pricing_html is not None and len(pricing_html) > 0
    
    print(f"\n🚀 STEP 3: Processing AI analyses...")
    general_data, pricing_data, api_time = run_parallel_analyses(html_content, pricing_html)
    
    final_results = {"url": url}
    
    # Add HTML fetch status flags
    final_results["html_base"] = html_base
    final_results["html_pricing"] = html_pricing
    
    parsed_general_data = None
    category = None
    if general_data:
         try:
             cleaned = general_data.strip()
             if cleaned.startswith("```"):
                 cleaned = re.sub(r"```(?:json)?\s*([\s\S]*?)```", r"\1", cleaned).strip()
             obj_match = re.search(r"\{[\s\S]*\}", cleaned)
             if obj_match:
                 cleaned = obj_match.group(0)
             parsed_general_data = json.loads(cleaned)
             final_results["general_data"] = parsed_general_data
             
             # Extract the category with highest certainty from classification
             if parsed_general_data.get('categories') and len(parsed_general_data['categories']) > 0:
                 # Sort by certainty (highest first) and take the top one
                 sorted_categories = sorted(parsed_general_data['categories'], key=lambda x: x['certainty'], reverse=True)
                 category = sorted_categories[0]['category']
                 certainty = sorted_categories[0]['certainty']
                 print(f"✅ Classified as: {category} ({certainty}% certainty) - highest confidence")
                 
                 if category not in BUSINESS_CATEGORIES:
                     print(f"⚠️  WARNING: Category '{category}' not in predefined list!")
             else:
                 print("⚠️  No categories found in classification data")
                 
         except Exception as e:
             print(f"❌ Failed to parse general data JSON: {e}")
             final_results["general_data"] = None
    else:
        final_results["general_data"] = None
    
    if pricing_data:
        final_results["pricing_data"] = pricing_data
    else:
        final_results["pricing_data"] = None
    
    # Calculate metrics
    metrics = calculate_metrics(parsed_general_data, pricing_data)
    
    # STEP 4: Check for existing Apify data to get real traffic for MRR calculation
    print("\n📊 STEP 4: Checking for existing traffic data...")
    try:
        existing_company = SaasCompany.query.filter_by(domain=domain).first()
        if existing_company and existing_company.apify_data:
            print("✅ Found existing Apify data, using real traffic for MRR calculation")
            
            monthly_visits = extract_monthly_visits(existing_company.apify_data)
            churn_rate = extract_churn_rate(existing_company.apify_data)
            
            if monthly_visits and len(monthly_visits) >= 3 and metrics["cvr"] and metrics["abv"]:
                # Use real traffic data for MRR/ARR calculation
                visits_sample = monthly_visits[:3]
                regular_mean = sum(visits_sample) / len(visits_sample)
                cvr_decimal = metrics["cvr"] / 100  # Convert percentage to decimal
                
                # New formula inputs - use blended visits (mean of median and latest)
                median_visits = median_of_last_n(visits_sample, 3)
                blended_visits = calculate_blended_visits(visits_sample, 3)
                bounce_rate, pages_per_visit, time_on_site_seconds = extract_engagement_metrics(existing_company.apify_data)
                q_quality, f_dim = compute_q_quality_and_f_dim(blended_visits, bounce_rate, pages_per_visit, time_on_site_seconds)

                if q_quality is not None and f_dim is not None and blended_visits > 0:
                    mrr = (blended_visits * cvr_decimal * metrics["abv"] * q_quality * f_dim)
                    formula_str = "blended_visits * cvr_decimal * abv * q_quality * f_dim"
                else:
                    # Fallback to legacy formula when engagement data is missing/invalid
                    mrr = (regular_mean * cvr_decimal * metrics["abv"] * (1 - (churn_rate / 2)))
                    formula_str = "regular_mean_visits * cvr_decimal * abv * (1 - churn_rate/2)"
                
                arr = mrr * 12

                # Calculate confidence score
                cvr_source = metrics.get("data_sources", {}).get("cvr", {}).get("source", "extracted")
                abv_source = metrics.get("data_sources", {}).get("abv", {}).get("source", "extracted")
                has_engagement = q_quality is not None and f_dim is not None
                total_months = len(monthly_visits)

                confidence_score = calculate_confidence_score(
                    monthly_visits, cvr_source, abv_source, has_engagement, total_months
                )

                # Calculate MRR range based on confidence
                mrr_low, mrr_high, uncertainty_pct = calculate_mrr_range(mrr, confidence_score)

                # Organize metrics in clean structure
                metrics["estimated_mrr"] = round(mrr, 2)
                metrics["estimated_arr"] = round(arr, 2)

                # Core values at top level
                metrics["cvr"] = metrics.get("cvr", cvr_decimal * 100)  # Ensure CVR is at top level
                metrics["abv"] = metrics.get("abv", 0)  # Ensure ABV is at top level

                # Confidence and ranges at top level for easy access
                metrics["confidence"] = {
                    "score": confidence_score,
                    "mrr_range": {
                        "low": mrr_low,
                        "high": mrr_high
                    },
                    "arr_range": {
                        "low": round(mrr_low * 12, 2),
                        "high": round(mrr_high * 12, 2)
                    },
                    "uncertainty_margin_pct": uncertainty_pct
                }

                # Key inputs used in calculation
                metrics["inputs"] = {
                    "cvr": metrics["cvr"],
                    "abv": metrics["abv"],
                    "traffic_data": {
                        "median_visits": median_visits,
                        "latest_visits": visits_sample[0],
                        "blended_visits": blended_visits,
                        "monthly_visits_used": visits_sample,
                        "total_months_available": total_months
                    }
                }

                # Detailed calculation info (for debugging/advanced users)
                metrics["calculation_details"] = {
                    "formula_used": formula_str,
                    "quality_factors": {
                        "q_quality": q_quality,
                        "f_dim": f_dim,
                        "bounce_rate": bounce_rate,
                        "pages_per_visit": pages_per_visit,
                        "time_on_site_seconds": time_on_site_seconds
                    },
                    "data_sources": {
                        "cvr_source": metrics.get("data_sources", {}).get("cvr", {}).get("source", "extracted"),
                        "abv_source": metrics.get("data_sources", {}).get("abv", {}).get("source", "extracted")
                    },
                    "source": "real_traffic_data_from_apify",
                    "note": "Using blended traffic (mean of median and latest) for better trend sensitivity"
                }
                
                print(f"✅ Calculated MRR: ${metrics['estimated_mrr']} (range: ${mrr_low}-${mrr_high}, confidence: {confidence_score}%)")
            else:
                print("⚠️  Apify data found but insufficient for MRR calculation")
                metrics["data_sources"]["mrr_calculation"] = {
                    "note": "Cannot calculate MRR - insufficient traffic data from Apify analysis"
                }
        else:
            print("ℹ️  No existing Apify data found")
            metrics["data_sources"]["mrr_calculation"] = {
                "note": "Cannot calculate MRR - no traffic data available. Use combined analysis for accurate MRR calculation with real traffic data."
            }
            
    except Exception as e:
        print(f"❌ Error checking existing data: {e}")
        metrics["data_sources"]["mrr_calculation"] = {
            "note": "Error accessing traffic data - cannot calculate MRR"
        }
    
    final_results["metrics"] = metrics
    
    total_time = time.time() - total_start_time
    final_results["performance"] = {
        "fetch_time": round(fetch_time, 2),
        "pricing_search_time": round(pricing_search_time, 2),
        "api_time": round(api_time, 2),
        "total_time": round(total_time, 2)
    }
    
    return final_results

def analyze_website_combined(url):
    """Combined analysis: runs both NEW Apify and AI analysis together"""
    if not url:
        return {"error": "URL is required"}
    
    url = normalize_url(url)
    domain = normalize_domain(url)
    
    total_start_time = time.time()
    
    print(f"\n🚀 Starting combined analysis for: {url}")
    
    # Step 1: Run NEW Apify analysis with enhanced actor
    print("\n📊 STEP 1: Running NEW Apify analytics with enhanced actor...")
    apify_start = time.time()
    apify_results = []
    apify_time = 0

    try:
        # Use the new enhanced actor that returns data in the format from format file
        raw_apify_results = get_website_analysis_data(domain)

        # Transform the new actor's response format to match existing system expectations
        if raw_apify_results and len(raw_apify_results) > 0:
            transformed_results = []
            for item in raw_apify_results:
                # The new actor returns data with "domain", "analysis", and "similarSites" keys
                if "analysis" in item:
                    # Extract the analysis data and restructure it to match old format expectations
                    analysis_data = item["analysis"]

                    # Create a transformed item that matches the expected structure
                    transformed_item = {
                        "domain": item.get("domain", domain),
                        "Title": analysis_data.get("Title", ""),
                        "Description": analysis_data.get("Description", ""),
                        "SiteName": analysis_data.get("SiteName", ""),
                        "Category": analysis_data.get("Category", ""),
                        "EstimatedMonthlyVisits": analysis_data.get("EstimatedMonthlyVisits", {}),
                        "Engagments": analysis_data.get("Engagments", {}),
                        "GlobalRank": analysis_data.get("GlobalRank", {}),
                        "CountryRank": analysis_data.get("CountryRank", {}),
                        "CategoryRank": analysis_data.get("CategoryRank", {}),
                        "TrafficSources": analysis_data.get("TrafficSources", {}),
                        "TopCountryShares": analysis_data.get("TopCountryShares", []),
                        "TopKeywords": analysis_data.get("TopKeywords", []),
                        "Competitors": analysis_data.get("Competitors", {}),
                        "Countries": analysis_data.get("Countries", []),
                        "SnapshotDate": analysis_data.get("SnapshotDate", ""),
                        "IsSmall": analysis_data.get("IsSmall", False),
                        "Policy": analysis_data.get("Policy", 0),
                        "Category": analysis_data.get("Category", ""),
                        "LargeScreenshot": analysis_data.get("LargeScreenshot", ""),
                        "IsDataFromGa": analysis_data.get("IsDataFromGa", False),
                        "Notification": analysis_data.get("Notification", {}),
                        # Add similarSites data for enhanced functionality
                        "similarSites": item.get("similarSites", {})
                    }

                    transformed_results.append(transformed_item)

            apify_results = transformed_results

        apify_time = time.time() - apify_start

        if apify_results and len(apify_results) > 0:
            print(f"✅ Enhanced Apify analysis completed in {apify_time:.2f}s")
        else:
            print(f"⚠️  Enhanced Apify analysis returned no data in {apify_time:.2f}s")

    except Exception as e:
        print(f"❌ Enhanced Apify analysis failed: {e}")
        apify_time = time.time() - apify_start
    
    # Step 2: Run AI analysis
    print("\n🤖 STEP 2: Running AI analysis...")
    ai_start = time.time()
    
    # Initialize default AI results
    ai_results = {"url": url, "general_data": None, "pricing_data": None}
    
    # Initialize HTML flags
    html_base = False
    html_pricing = False
    metrics = {
        "cvr": None,
        "abv": None,
        "estimated_mrr": None,
        "estimated_arr": None,
        "data_sources": {
            "note": "AI analysis failed - using Apify data only"
        }
    }
    
    try:
        # Fetch website content for AI analysis
        html_content = fetch_website_html(url)
        
        # Track HTML fetch success
        html_base = html_content is not None and len(html_content) > 0
        
        if html_content:
            try:
                # Get pricing information
                pricing_html, final_url = get_pricing_html(url)
                
                # Track pricing HTML fetch success
                html_pricing = pricing_html is not None and len(pricing_html) > 0
                
                # Run AI analyses
                general_data, pricing_data, ai_api_time = run_parallel_analyses(html_content, pricing_html)
                
                # Process AI results
                parsed_general_data = None
                if general_data:
                    try:
                        cleaned = general_data.strip()
                        if cleaned.startswith("```"):
                            cleaned = re.sub(r"```(?:json)?\s*([\s\S]*?)```", r"\1", cleaned).strip()
                        obj_match = re.search(r"\{[\s\S]*\}", cleaned)
                        if obj_match:
                            cleaned = obj_match.group(0)
                        parsed_general_data = json.loads(cleaned)
                        ai_results["general_data"] = parsed_general_data
                        print("✅ AI general analysis successful")
                    except Exception as e:
                        print(f"❌ Failed to parse general data JSON: {e}")
                        ai_results["general_data"] = None
                else:
                    print("⚠️  AI general analysis failed")
                    ai_results["general_data"] = None
                
                if pricing_data:
                    ai_results["pricing_data"] = pricing_data
                    print("✅ AI pricing analysis successful")
                else:
                    print("⚠️  AI pricing analysis failed")
                    ai_results["pricing_data"] = None
                
                # Calculate metrics with AI data if available
                if parsed_general_data or pricing_data:
                    metrics = calculate_metrics(parsed_general_data, pricing_data)
                    print("✅ AI metrics calculated successfully")
                else:
                    print("⚠️  No AI data available for metrics calculation")
                    
            except Exception as ai_error:
                print(f"❌ AI analysis failed with error: {ai_error}")
                print("⚠️  Continuing with Apify data only")
        else:
            print("⚠️  AI analysis failed to fetch website content, but continuing with Apify data only")
    except Exception as e:
        print(f"❌ Critical error in AI analysis: {e}")
        print("⚠️  Continuing with Apify data only")
    
    # If we have Apify data, use it for MRR/ARR calculation
    if apify_results and len(apify_results) > 0:
        apify_data = apify_results[0]
        monthly_visits = extract_monthly_visits(apify_results)
        churn_rate = extract_churn_rate(apify_results)
        
        if monthly_visits and len(monthly_visits) >= 3:
            visits_sample = monthly_visits[:3]
            regular_mean = sum(visits_sample) / len(visits_sample)
            
            # Check if we have AI metrics (CVR and ABV)
            if metrics.get("cvr") and metrics.get("abv"):
                # Use AI-detected metrics with real traffic data
                cvr_decimal = metrics["cvr"] / 100

                # New formula inputs - use blended visits
                median_visits = median_of_last_n(visits_sample, 3)
                blended_visits = calculate_blended_visits(visits_sample, 3)
                bounce_rate, pages_per_visit, time_on_site_seconds = extract_engagement_metrics(apify_results)
                q_quality, f_dim = compute_q_quality_and_f_dim(blended_visits, bounce_rate, pages_per_visit, time_on_site_seconds)

                if q_quality is not None and f_dim is not None and blended_visits > 0:
                    mrr = (blended_visits * cvr_decimal * metrics["abv"] * q_quality * f_dim)
                    formula_str = "blended_visits * cvr_decimal * abv * q_quality * f_dim"
                else:
                    # Fallback to legacy formula when engagement data is missing/invalid
                    mrr = (regular_mean * cvr_decimal * metrics["abv"] * (1 - (churn_rate / 2)))
                    formula_str = "regular_mean_visits * cvr_decimal * abv * (1 - churn_rate/2)"

                arr = mrr * 12

                # Calculate confidence score
                cvr_source = metrics.get("data_sources", {}).get("cvr", {}).get("source", "extracted")
                abv_source = metrics.get("data_sources", {}).get("abv", {}).get("source", "extracted")
                has_engagement = q_quality is not None and f_dim is not None
                total_months = len(monthly_visits)

                confidence_score = calculate_confidence_score(
                    monthly_visits, cvr_source, abv_source, has_engagement, total_months
                )

                # Calculate MRR range based on confidence
                mrr_low, mrr_high, uncertainty_pct = calculate_mrr_range(mrr, confidence_score)

                # Organize metrics in clean structure
                metrics["estimated_mrr"] = round(mrr, 2)
                metrics["estimated_arr"] = round(arr, 2)

                # Core values at top level
                metrics["cvr"] = metrics.get("cvr", cvr_decimal * 100)  # Ensure CVR is at top level
                metrics["abv"] = metrics.get("abv", 0)  # Ensure ABV is at top level

                # Confidence and ranges at top level for easy access
                metrics["confidence"] = {
                    "score": confidence_score,
                    "mrr_range": {
                        "low": mrr_low,
                        "high": mrr_high
                    },
                    "arr_range": {
                        "low": round(mrr_low * 12, 2),
                        "high": round(mrr_high * 12, 2)
                    },
                    "uncertainty_margin_pct": uncertainty_pct
                }

                # Key inputs used in calculation
                metrics["inputs"] = {
                    "cvr": metrics["cvr"],
                    "abv": metrics["abv"],
                    "traffic_data": {
                        "median_visits": median_visits,
                        "latest_visits": visits_sample[0],
                        "blended_visits": blended_visits,
                        "monthly_visits_used": visits_sample,
                        "total_months_available": total_months
                    }
                }

                # Detailed calculation info (for debugging/advanced users)
                metrics["calculation_details"] = {
                    "formula_used": formula_str,
                    "quality_factors": {
                        "q_quality": q_quality,
                        "f_dim": f_dim,
                        "bounce_rate": bounce_rate,
                        "pages_per_visit": pages_per_visit,
                        "time_on_site_seconds": time_on_site_seconds
                    },
                    "data_sources": {
                        "cvr_source": metrics.get("data_sources", {}).get("cvr", {}).get("source", "extracted"),
                        "abv_source": metrics.get("data_sources", {}).get("abv", {}).get("source", "extracted")
                    },
                    "source": "apify_traffic_data_with_ai_metrics",
                    "note": "Using blended traffic (mean of median and latest) with AI-detected metrics"
                }
                print(f"✅ MRR calculated: ${metrics['estimated_mrr']} (range: ${mrr_low}-${mrr_high}, confidence: {confidence_score}%)")
            else:
                # AI analysis failed, use basic SaaS benchmarks
                basic_cvr = 0.05  # 5%
                basic_abv = 50.0  # $50
                
                # Try new formula with benchmarks as well - use blended visits
                median_visits = median_of_last_n(visits_sample, 3)
                blended_visits = calculate_blended_visits(visits_sample, 3)
                bounce_rate, pages_per_visit, time_on_site_seconds = extract_engagement_metrics(apify_results)
                q_quality, f_dim = compute_q_quality_and_f_dim(blended_visits, bounce_rate, pages_per_visit, time_on_site_seconds)

                if q_quality is not None and f_dim is not None and blended_visits > 0:
                    mrr = (blended_visits * basic_cvr * basic_abv * q_quality * f_dim)
                    formula_str = "blended_visits * 0.05 * 50 * q_quality * f_dim"
                else:
                    mrr = (regular_mean * basic_cvr * basic_abv * (1 - (churn_rate / 2)))
                    formula_str = "regular_mean_visits * 0.05 * 50 * (1 - churn_rate/2)"

                arr = mrr * 12

                # Calculate confidence score (lower confidence due to benchmark usage)
                has_engagement = q_quality is not None and f_dim is not None
                total_months = len(monthly_visits)

                confidence_score = calculate_confidence_score(
                    monthly_visits, "benchmark", "benchmark", has_engagement, total_months
                )

                # Calculate MRR range based on confidence
                mrr_low, mrr_high, uncertainty_pct = calculate_mrr_range(mrr, confidence_score)

                # Organize metrics in clean structure
                metrics["estimated_mrr"] = round(mrr, 2)
                metrics["estimated_arr"] = round(arr, 2)

                # Core values at top level
                metrics["cvr"] = metrics.get("cvr", cvr_decimal * 100)  # Ensure CVR is at top level
                metrics["abv"] = metrics.get("abv", 0)  # Ensure ABV is at top level

                # Confidence and ranges at top level for easy access
                metrics["confidence"] = {
                    "score": confidence_score,
                    "mrr_range": {
                        "low": mrr_low,
                        "high": mrr_high
                    },
                    "arr_range": {
                        "low": round(mrr_low * 12, 2),
                        "high": round(mrr_high * 12, 2)
                    },
                    "uncertainty_margin_pct": uncertainty_pct
                }

                # Key inputs used in calculation
                metrics["inputs"] = {
                    "cvr": basic_cvr,
                    "abv": basic_abv,
                    "traffic_data": {
                        "median_visits": median_visits,
                        "latest_visits": visits_sample[0],
                        "blended_visits": blended_visits,
                        "monthly_visits_used": visits_sample,
                        "total_months_available": total_months
                    }
                }

                # Detailed calculation info (for debugging/advanced users)
                metrics["calculation_details"] = {
                    "formula_used": formula_str,
                    "quality_factors": {
                        "q_quality": q_quality,
                        "f_dim": f_dim,
                        "bounce_rate": bounce_rate,
                        "pages_per_visit": pages_per_visit,
                        "time_on_site_seconds": time_on_site_seconds
                    },
                    "data_sources": {
                        "cvr_source": "benchmark",
                        "abv_source": "benchmark"
                    },
                    "source": "apify_traffic_data_with_basic_benchmarks",
                    "note": "AI analysis failed - using basic SaaS benchmarks (5% CVR, $50 ABV) with blended traffic"
                }
                print(f"✅ MRR calculated: ${metrics['estimated_mrr']} (range: ${mrr_low}-${mrr_high}, confidence: {confidence_score}%)")
        else:
            # No Apify data available for MRR calculation
            metrics["data_sources"]["mrr_calculation"] = {
                "note": "Cannot calculate MRR - no traffic data available from Apify analysis"
            }
            print("⚠️  No traffic data available for MRR calculation")
    else:
        print("⚠️  No Apify data available")
        metrics["data_sources"]["mrr_calculation"] = {
            "note": "Cannot calculate MRR - no Apify data available"
        }
    
    ai_results["metrics"] = metrics
    
    # Add HTML fetch status flags to AI results
    ai_results["html_base"] = html_base
    ai_results["html_pricing"] = html_pricing
    
    ai_time = time.time() - ai_start
    print(f"✅ AI analysis completed in {ai_time:.2f}s")
    
    # Step 3: Combine results
    print("\n🔗 STEP 3: Combining results...")
    
    # Add financial estimates to Apify data - with error handling
    try:
        apify_results_with_estimates = add_financial_estimates(apify_results.copy()) if apify_results else []
        print(f"✅ Added financial estimates to {len(apify_results_with_estimates)} Apify results")
    except Exception as e:
        print(f"❌ Error adding financial estimates: {e}")
        apify_results_with_estimates = apify_results if apify_results else []
    
    # Determine what data we have
    has_apify_data = len(apify_results) > 0
    has_ai_analysis = ai_results.get("general_data") is not None
    has_pricing_data = ai_results.get("pricing_data") is not None
    has_traffic_data = has_apify_data and apify_results[0].get("EstimatedMonthlyVisits") if apify_results else False
    has_financial_estimates = metrics.get("estimated_mrr") is not None
    
    print(f"📊 Data summary: Apify={has_apify_data}, AI={has_ai_analysis}, Pricing={has_pricing_data}, Traffic={has_traffic_data}")
    
    combined_results = {
        "url": url,
        "domain": domain,
        "analysis_type": "combined",
        "apify_data": apify_results_with_estimates,
        "ai_analysis": ai_results,
        "performance": {
            "apify_time": round(apify_time, 2),
            "ai_time": round(ai_time, 2),
            "total_time": round(time.time() - total_start_time, 2)
        },
        "summary": {
            "has_apify_data": has_apify_data,
            "has_ai_analysis": has_ai_analysis,
            "has_pricing_data": has_pricing_data,
            "has_traffic_data": has_traffic_data,
            "has_financial_estimates": has_financial_estimates
        }
    }
    
    # Log the final status
    if has_apify_data and has_ai_analysis:
        print("✅ Combined analysis successful - both Apify and AI data available")
    elif has_apify_data and not has_ai_analysis:
        print("✅ Combined analysis completed - Apify data available, AI analysis failed")
    elif not has_apify_data and has_ai_analysis:
        print("⚠️  Combined analysis completed - AI data available, Apify analysis failed")
    else:
        print("❌ Combined analysis failed - no data available")
    
    print(f"✅ Combined analysis completed in {combined_results['performance']['total_time']}s")
    
    # Final safety check - ensure we always return valid data
    try:
        return combined_results
    except Exception as e:
        print(f"❌ Error returning combined results: {e}")
        # Return minimal valid response with whatever data we have
        return {
            "url": url,
            "domain": domain,
            "analysis_type": "combined",
            "apify_data": apify_results if apify_results else [],
            "ai_analysis": ai_results,
            "error": "Error in final response formatting",
            "partial_data": True,
            "note": "Returning raw Apify data due to processing error"
        }


# ======= Background Job Processing Functions =======

def process_analysis_job(job_id, app):
    """Process an analysis job in the background"""
    print(f"🚀 Starting background job processing for {job_id}")

    try:
        with app.app_context():
            from models import AnalysisJob
            from datetime import datetime

            # Get job from database
            job = AnalysisJob.query.filter_by(id=job_id).first()
            if not job:
                print(f"❌ Job {job_id} not found in database")
                return

            print(f"✅ Found job {job_id}, status: {job.status}, domain: {job.domain}")

            # Update job status to processing
            job.status = 'processing'
            job.started_at = datetime.utcnow()
            job.progress_message = "Analysis started"
            job.progress_percent = 10
            db.session.commit()

            # Clean domain - remove https:// prefix if present
            clean_domain = job.domain.replace('https://', '').replace('http://', '').split('/')[0]
            print(f"🔄 Processing domain: {clean_domain}")

            # Determine which analysis function to call
            if job.analysis_type == "ai":
                print("🤖 Running AI analysis...")
                job.progress_message = "Running AI analysis"
                job.progress_percent = 25
                db.session.commit()
                results = analyze_website_ai(clean_domain)
            elif job.analysis_type == "apify":
                print("📊 Running Apify analysis...")
                job.progress_message = "Running Apify analysis"
                job.progress_percent = 25
                db.session.commit()
                results = analyze_website_apify(clean_domain)
            elif job.analysis_type == "combined":
                print("🚀 Running combined analysis...")
                job.progress_message = "Running combined analysis"
                job.progress_percent = 25
                db.session.commit()
                results = analyze_website_combined(clean_domain)
            else:
                print(f"❌ Invalid analysis type: {job.analysis_type}")
                job.status = 'failed'
                job.error_message = f"Invalid analysis type: {job.analysis_type}"
                job.completed_at = datetime.utcnow()
                db.session.commit()
                return

            if "error" in results:
                print(f"❌ Analysis failed: {results['error']}")
                job.status = 'failed'
                job.error_message = results["error"]
                job.completed_at = datetime.utcnow()
                db.session.commit()
            else:
                print("✅ Analysis completed successfully")
                
                # SAVE TO DATABASE - Critical for historical data preservation
                try:
                    print("💾 Saving analysis results to database...")
                    
                    # Extract company name from results if available
                    company_name = None
                    if results.get("ai_analysis"):
                        company_name = results["ai_analysis"].get("general_data", {}).get("company_name")
                    
                    # Get or create company record
                    existing_company = SaasCompany.query.filter_by(domain=clean_domain).first()
                    
                    if existing_company:
                        print(f"📝 Updating existing company: {clean_domain}")
                        
                        # Update based on analysis type
                        if job.analysis_type == "combined":
                            # For combined analysis, update both AI and Apify data
                            if results.get("ai_analysis"):
                                existing_company.ai_analysis = results["ai_analysis"]
                                print("✅ Updated AI analysis")
                            
                            if results.get("apify_data") and len(results["apify_data"]) > 0:
                                # HISTORICAL DATA: Merge with existing data to preserve old months
                                merged_apify_data = merge_historical_apify_data(existing_company.id, results["apify_data"])
                                existing_company.apify_data = merged_apify_data
                                
                                # CREATE SNAPSHOT for historical tracking
                                create_apify_snapshot(existing_company.id, merged_apify_data)
                                print("✅ Updated Apify data with historical merge + snapshot")
                            
                        elif job.analysis_type == "ai":
                            existing_company.ai_analysis = results
                            print("✅ Updated AI analysis only")
                            
                        elif job.analysis_type == "apify":
                            apify_data = results.get("apify_data", [])
                            if apify_data and len(apify_data) > 0:
                                # HISTORICAL DATA: Merge with existing data
                                merged_apify_data = merge_historical_apify_data(existing_company.id, apify_data)
                                existing_company.apify_data = merged_apify_data
                                
                                # CREATE SNAPSHOT for historical tracking
                                create_apify_snapshot(existing_company.id, merged_apify_data)
                                print("✅ Updated Apify data with historical merge + snapshot")
                        
                        existing_company.last_updated = datetime.utcnow()
                        
                    else:
                        print(f"🆕 Creating new company: {clean_domain}")
                        
                        # Create new company record
                        new_company = SaasCompany(
                            domain=clean_domain,
                            company_name=company_name,
                            status='active'
                        )
                        
                        # Set data based on analysis type
                        if job.analysis_type == "combined":
                            new_company.ai_analysis = results.get("ai_analysis")
                            new_company.apify_data = results.get("apify_data", [])
                            
                        elif job.analysis_type == "ai":
                            new_company.ai_analysis = results
                            
                        elif job.analysis_type == "apify":
                            new_company.apify_data = results.get("apify_data", [])
                        
                        db.session.add(new_company)
                        db.session.commit()  # Commit to get company ID
                        
                        # CREATE INITIAL SNAPSHOT if we have Apify data
                        if new_company.apify_data and len(new_company.apify_data) > 0:
                            create_apify_snapshot(new_company.id, new_company.apify_data)
                            print("✅ Created initial Apify snapshot")
                    
                    db.session.commit()
                    print("✅ Successfully saved analysis to database")
                    
                except Exception as db_error:
                    print(f"❌ Database save error: {db_error}")
                    import traceback
                    traceback.print_exc()
                    db.session.rollback()
                    # Continue even if database save fails - results are still in job
                
                # Update job status
                job.progress_message = "Analysis completed successfully"
                job.progress_percent = 100
                job.status = 'completed'
                job.result_data = results
                job.completed_at = datetime.utcnow()
                db.session.commit()

    except Exception as e:
        print(f"❌ Error processing job {job_id}: {e}")
        import traceback
        traceback.print_exc()

def start_background_analysis(user_id, domain, analysis_type):
    """Start a background analysis job and return the job ID"""
    try:
        # Create unique job ID
        job_id = str(uuid.uuid4())
        print(f"🎯 Creating background job {job_id} for user {user_id}, domain {domain}, type {analysis_type}")

        # Create job record
        job = AnalysisJob(
            id=job_id,
            user_id=user_id,
            domain=domain,
            analysis_type=analysis_type,
            status='pending'
        )

        db.session.add(job)
        db.session.commit()
        print(f"✅ Job {job_id} saved to database")

        # Start background thread
        print(f"🧵 Starting background thread for job {job_id}")
        thread = threading.Thread(target=process_analysis_job, args=(job_id, app))
        thread.daemon = True
        thread.start()
        print(f"🚀 Background thread started for job {job_id}")

        return job_id

    except Exception as e:
        print(f"❌ Error starting background analysis: {e}")
        import traceback
        traceback.print_exc()
        return None

def analyze_website_apify(url):
    """Apify-only analysis function using NEW actor"""
    try:
        url = normalize_url(url)
        domain = normalize_domain(url)

        print(f"\n🔍 Running NEW Apify analysis for: {domain}")

        # Get NEW Apify data
        apify_results = get_traffic_data_new(domain)
        if not apify_results or len(apify_results) == 0:
            return {"error": "No analytics data found for this domain"}

        # Add financial estimates
        apify_results_with_estimates = add_financial_estimates(apify_results.copy())

        return {
            "apify_data": apify_results_with_estimates,
            "domain": domain,
            "analysis_type": "apify"
        }

    except Exception as e:
        print(f"❌ Error in NEW Apify analysis: {e}")
        return {"error": str(e)}


# ======= Job Status Endpoints =======

@app.route("/analysis/status/<job_id>", methods=["GET", "OPTIONS"])
def get_analysis_status(job_id):
    """Get the status of an analysis job"""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response

    try:
        # Get the job
        job = AnalysisJob.query.filter_by(id=job_id).first()
        if not job:
            return jsonify({"error": "Job not found"}), 404

        # Check if user owns this job
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]

        user = get_user_from_session(session_token)
        if not user or user.id != job.user_id:
            return jsonify({"error": "Unauthorized"}), 403

        # Return job status
        response_data = {
            "job_id": job.id,
            "status": job.status,
            "progress_percent": job.progress_percent,
            "progress_message": job.progress_message,
            "domain": job.domain,
            "analysis_type": job.analysis_type,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        }

        # If completed, include results
        if job.status == 'completed' and job.result_data:
            response_data["results"] = job.result_data
        elif job.status == 'failed':
            response_data["error"] = job.error_message

        return jsonify(response_data)

    except Exception as e:
        print(f"❌ Error getting job status: {e}")
        return jsonify({"error": "Internal server error"}), 500

@app.route("/analysis/create-tables", methods=["POST"])
def create_analysis_tables():
    """Create analysis job tables if they don't exist"""
    try:
        db.create_all()
        return jsonify({"success": True, "message": "Analysis tables created"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def analyze_website_with_forced_category(url, forced_category):
    """Analyze website using forced category instead of AI categorization"""
    if not url:
        return {"error": "URL is required"}
    
    url = normalize_url(url)
    domain = normalize_domain(url)
    
    total_start_time = time.time()
    
    print(f"\n🚀 Starting forced category analysis for: {url}")
    print(f"🎯 Forced Category: {forced_category}")
    
    # Step 1: Run Apify analysis
    print("\n📊 STEP 1: Running Apify analysis...")
    apify_start = time.time()
    apify_results = []
    apify_time = 0
    
    try:
        run_input = {
            "websites": [domain],
            "proxy": {
                "useApifyProxy": True,
                "apifyProxyGroups": ["RESIDENTIAL"]
            }
        }
        
        run = apify_client.actor("Brl9Ujb20GGFnppeV").call(run_input=run_input)
        
        for item in apify_client.dataset(run["defaultDatasetId"]).iterate_items():
            if "Countries" in item and isinstance(item["Countries"], list):
                item["Countries"] = item["Countries"][:3]
            apify_results.append(item)
        
        apify_time = time.time() - apify_start
        print(f"✅ Apify analysis completed in {apify_time:.2f}s")
        
    except Exception as e:
        print(f"❌ Apify analysis failed: {e}")
        apify_time = time.time() - apify_start
    
    # Step 2: Run AI pricing analysis (skip categorization)
    print("\n🤖 STEP 2: Running AI pricing analysis (skip categorization)...")
    ai_start = time.time()
    
    # Initialize AI results for pricing only
    ai_results = {"url": url, "pricing_data": None}
    
    # Initialize HTML flags
    html_base = False
    html_pricing = False
    
    try:
        # Fetch website content for AI analysis
        html_content = fetch_website_html(url)
        
        # Track HTML fetch success
        html_base = html_content is not None and len(html_content) > 0
        
        if html_content:
            try:
                # Get pricing information
                pricing_html, final_url = get_pricing_html(url)
                
                # Track pricing HTML fetch success
                html_pricing = pricing_html is not None and len(pricing_html) > 0
                
                # Run AI pricing analysis only (skip categorization)
                _, pricing_data, ai_api_time = run_parallel_analyses(html_content, pricing_html)
                
                if pricing_data:
                    ai_results["pricing_data"] = pricing_data
                    print("✅ AI pricing analysis successful")
                else:
                    print("⚠️  AI pricing analysis failed")
                    ai_results["pricing_data"] = None
                    
            except Exception as e:
                print(f"❌ AI pricing analysis failed: {e}")
                ai_results["pricing_data"] = None
        else:
            print("❌ Failed to fetch HTML content")
            ai_results["pricing_data"] = None
            
    except Exception as e:
        print(f"❌ AI analysis failed: {e}")
        ai_results["pricing_data"] = None
    
    # Step 3: Calculate MRR/ARR with forced category
    print(f"\n🧮 STEP 3: Calculating MRR/ARR with forced category: {forced_category}")
    
    # Get category benchmarks
    category_benchmark = BUSINESS_CATEGORIES_BENCHMARKS[forced_category]
    forced_cvr = category_benchmark["cvr"] / 100  # Convert to decimal
    forced_abv = category_benchmark["benchmark_abv"]
    
    # Use AI pricing if available, otherwise use benchmark ABV
    if ai_results.get("pricing_data") and isinstance(ai_results["pricing_data"], list):
        ai_prices = []
        for plan in ai_results["pricing_data"]:
            try:
                price = float(plan.get('price', 0))
                if price > 0:
                    billing_period = str(plan.get('billing_period', '')).lower()
                    # Convert to monthly pricing
                    if 'year' in billing_period or 'annual' in billing_period:
                        price = price / 12
                    elif 'week' in billing_period:
                        price = price * 4.33
                    elif 'day' in billing_period:
                        price = price * 30
                    ai_prices.append(price)
            except (ValueError, TypeError):
                continue
        
        if ai_prices:
            forced_abv = sum(ai_prices) / len(ai_prices)
            print(f"💰 Using AI pricing: ${forced_abv:.2f} (from {len(ai_prices)} plans)")
        else:
            print(f"💰 Using category benchmark ABV: ${forced_abv}")
    else:
        print(f"💰 Using category benchmark ABV: ${forced_abv}")
    
    # Calculate MRR/ARR using advanced formula with forced category
    metrics = {
        "cvr": category_benchmark["cvr"],
        "abv": round(forced_abv, 2),
        "estimated_mrr": None,
        "estimated_arr": None,
        "data_sources": {
            "cvr_source": f"forced_category_{forced_category}",
            "abv_source": "ai_pricing" if ai_results.get("pricing_data") else "category_benchmark",
            "forced_category": forced_category
        }
    }
    
    if apify_results and len(apify_results) > 0:
        # Extract traffic data
        monthly_visits = extract_monthly_visits_for_mrr(apify_results)
        churn_rate = extract_churn_rate(apify_results)
        
        if monthly_visits and len(monthly_visits) >= 3:
            visits_sample = monthly_visits[:3]
            regular_mean = sum(visits_sample) / len(visits_sample)
            
            # Use advanced formula with forced category - use blended visits
            median_visits = median_of_last_n(visits_sample, 3)
            blended_visits = calculate_blended_visits(visits_sample, 3)
            bounce_rate, pages_per_visit, time_on_site_seconds = extract_engagement_metrics(apify_results)
            q_quality, f_dim = compute_q_quality_and_f_dim(blended_visits, bounce_rate, pages_per_visit, time_on_site_seconds)

            if q_quality is not None and f_dim is not None and blended_visits > 0:
                mrr = (blended_visits * forced_cvr * forced_abv * q_quality * f_dim)
                formula_str = "blended_visits * cvr * abv * q_quality * f_dim"
            else:
                mrr = (regular_mean * forced_cvr * forced_abv * (1 - (churn_rate / 2)))
                formula_str = "regular_mean_visits * cvr * abv * (1 - churn_rate/2)"

            arr = mrr * 12

            # Calculate confidence score
            cvr_source = "forced_category"
            abv_source = "ai_pricing" if ai_results.get("pricing_data") else "category_benchmark"
            has_engagement = q_quality is not None and f_dim is not None
            total_months = len(monthly_visits)

            confidence_score = calculate_confidence_score(
                monthly_visits, cvr_source, abv_source, has_engagement, total_months
            )

            # Calculate MRR range based on confidence
            mrr_low, mrr_high, uncertainty_pct = calculate_mrr_range(mrr, confidence_score)

            # Organize metrics in clean structure
            metrics["estimated_mrr"] = round(mrr, 2)
            metrics["estimated_arr"] = round(arr, 2)

            # Confidence and ranges at top level for easy access
            metrics["confidence"] = {
                "score": confidence_score,
                "mrr_range": {
                    "low": mrr_low,
                    "high": mrr_high
                },
                "arr_range": {
                    "low": round(mrr_low * 12, 2),
                    "high": round(mrr_high * 12, 2)
                },
                "uncertainty_margin_pct": uncertainty_pct
            }

            # Key inputs used in calculation
            metrics["inputs"] = {
                "cvr": category_benchmark["cvr"] / 100,  # Convert back to decimal
                "abv": forced_abv,
                "traffic_data": {
                    "median_visits": median_visits,
                    "latest_visits": visits_sample[0],
                    "blended_visits": blended_visits,
                    "monthly_visits_used": visits_sample,
                    "total_months_available": total_months
                }
            }

            # Detailed calculation info (for debugging/advanced users)
            metrics["calculation_details"] = {
                "formula_used": formula_str,
                "quality_factors": {
                    "q_quality": q_quality,
                    "f_dim": f_dim,
                    "bounce_rate": bounce_rate,
                    "pages_per_visit": pages_per_visit,
                    "time_on_site_seconds": time_on_site_seconds
                },
                "data_sources": {
                    "cvr_source": cvr_source,
                    "abv_source": abv_source,
                    "forced_category": forced_category
                },
                "source": "forced_category_with_advanced_formula",
                "note": f"Using forced category '{forced_category}' with blended traffic formula"
            }
            print(f"✅ MRR calculated: ${metrics['estimated_mrr']} (range: ${mrr_low}-${mrr_high}, confidence: {confidence_score}%)")
        else:
            metrics["data_sources"]["mrr_calculation"] = {
                "note": "Cannot calculate MRR - insufficient traffic data"
            }
            print("⚠️  Insufficient traffic data for MRR calculation")
    else:
        metrics["data_sources"]["mrr_calculation"] = {
            "note": "Cannot calculate MRR - no Apify data available"
        }
        print("⚠️  No Apify data available for MRR calculation")
    
    ai_results["metrics"] = metrics
    
    # Add HTML fetch status flags to AI results
    ai_results["html_base"] = html_base
    ai_results["html_pricing"] = html_pricing
    
    ai_time = time.time() - ai_start
    print(f"✅ AI pricing analysis completed in {ai_time:.2f}s")
    
    # Step 4: Combine results
    print("\n🔗 STEP 4: Combining results...")
    
    # Add financial estimates to Apify data
    try:
        apify_results_with_estimates = add_financial_estimates(apify_results.copy()) if apify_results else []
        print(f"✅ Added financial estimates to {len(apify_results_with_estimates)} Apify results")
    except Exception as e:
        print(f"❌ Error adding financial estimates: {e}")
        apify_results_with_estimates = apify_results if apify_results else []
    
    # Determine what data we have
    has_apify_data = len(apify_results) > 0
    has_pricing_data = ai_results.get("pricing_data") is not None
    has_traffic_data = has_apify_data and apify_results[0].get("EstimatedMonthlyVisits") if apify_results else False
    has_financial_estimates = metrics.get("estimated_mrr") is not None
    
    print(f"📊 Data summary: Apify={has_apify_data}, Pricing={has_pricing_data}, Traffic={has_traffic_data}")
    
    combined_results = {
        "url": url,
        "domain": domain,
        "analysis_type": "combined",
        "forced_category": forced_category,
        "apify_data": apify_results_with_estimates,
        "ai_analysis": ai_results,
        "performance": {
            "apify_time": round(apify_time, 2),
            "ai_time": round(ai_time, 2),
            "total_time": round(time.time() - total_start_time, 2)
        },
        "summary": {
            "has_apify_data": has_apify_data,
            "has_ai_analysis": True,  # Always true since we have pricing data
            "has_pricing_data": has_pricing_data,
            "has_traffic_data": has_traffic_data,
            "has_financial_estimates": has_financial_estimates
        }
    }
    
    print(f"✅ Forced category analysis completed in {combined_results['performance']['total_time']}s")
    print(f"🎯 Used category: {forced_category} (CVR: {category_benchmark['cvr']}%, ABV: ${category_benchmark['benchmark_abv']})")
    
    return combined_results

# ======= Authentication Routes =======
@app.route("/auth/register", methods=["POST", "OPTIONS"])
def register():
    """Register a new user account with UTM tracking."""
    from affiliate_tracking import extract_utm_params

    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        data = request.json
        username = data.get("username", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")

        if not username or not email or not password:
            return jsonify({
                "error": "Missing required fields",
                "message": "Username, email, and password are required"
            }), 400

        # Extract UTM parameters from request
        utm_params = extract_utm_params()

        success, result = register_user(username, email, password, utm_params)

        if success:
            return jsonify({
                "success": True,
                "message": result.get("message", "Registration initiated"),
                "email_sent": result.get("email_sent", False),
                "verification_expires_hours": result.get("verification_expires_hours", 24)
            })
        else:
            return jsonify({
                "error": "Registration failed",
                "message": result
            }), 400

    except Exception as e:
        print(f"Registration error: {e}")
        return jsonify({
            "error": "Registration failed",
            "detail": str(e)
        }), 500

@app.route("/auth/verify-email", methods=["POST", "OPTIONS"])
def verify_email():
    """Verify user email with verification token."""
    from email_service import email_service

    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        data = request.json
        token = data.get("token", "").strip()

        if not token:
            return jsonify({
                "error": "Missing token",
                "message": "Verification token is required"
            }), 400

        success, result = email_service.verify_email_token(token)

        if success:
            return jsonify({
                "success": True,
                "message": result.get("message", "Email verified successfully"),
                "user": result.get("user")
            })
        else:
            return jsonify({
                "error": "Verification failed",
                "message": result
            }), 400

    except Exception as e:
        print(f"Email verification error: {e}")
        return jsonify({
            "error": "Verification failed",
            "detail": str(e)
        }), 500

@app.route("/auth/resend-verification", methods=["POST", "OPTIONS"])
def resend_verification():
    """Resend verification email to user."""
    from email_service import email_service

    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        data = request.json
        email = data.get("email", "").strip().lower()

        if not email:
            return jsonify({
                "error": "Missing email",
                "message": "Email address is required"
            }), 400

        success, result = email_service.resend_verification_email(email)

        if success:
            return jsonify({
                "success": True,
                "message": result
            })
        else:
            return jsonify({
                "error": "Resend failed",
                "message": result
            }), 400

    except Exception as e:
        print(f"Resend verification error: {e}")
        return jsonify({
            "error": "Resend failed",
            "detail": str(e)
        }), 500

@app.route("/auth/login", methods=["POST", "OPTIONS"])
def login():
    """Login user and create session."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            return response

        data = request.json
        username_or_email = data.get("username_or_email", "").strip()
        password = data.get("password", "")

        if not username_or_email or not password:
            return jsonify({
                "error": "Missing credentials",
                "message": "Username/email and password are required"
            }), 400

        success, result = login_user(username_or_email, password)

        if success:
            return jsonify({
                "success": True,
                "message": "Login successful",
                **result
            })
        else:
            return jsonify({
                "error": "Login failed",
                "message": result
            }), 401

    except Exception as e:
        return jsonify({
            "error": "Login failed",
            "detail": str(e)
        }), 500

@app.route("/auth/logout", methods=["POST", "OPTIONS"])
@require_auth
def logout():
    """Logout user and invalidate session."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]

        success, message = logout_user(session_token)
        
        if success:
            return jsonify({
                "success": True,
                "message": message
            })
        else:
            return jsonify({
                "error": "Logout failed",
                "message": message
            }), 400

    except Exception as e:
        return jsonify({
            "error": "Logout failed",
            "detail": str(e)
        }), 500

@app.route("/affiliate/login", methods=["POST", "OPTIONS"])
def handle_affiliate_login():
    """Login affiliate with access code."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            return response

        data = request.json
        access_code = data.get("access_code", "").strip()

        if not access_code:
            return jsonify({
                "error": "Missing access code",
                "message": "Access code is required"
            }), 400

        success, result = affiliate_login(access_code)

        if success:
            return jsonify({
                "success": True,
                "message": "Login successful",
                **result
            })
        else:
            return jsonify({
                "error": "Login failed",
                "message": result
            }), 401

    except Exception as e:
        return jsonify({
            "error": "Login failed",
            "detail": str(e)
        }), 500

@app.route("/auth/me", methods=["GET", "OPTIONS"])
def get_current_user():
    """Get current user information."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        # Manual auth check
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]
        
        from auth import get_user_from_session
        user = get_user_from_session(session_token)
        if not user:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        g.current_user = user

        return jsonify({
            "success": True,
            "user": g.current_user.to_dict()
        })

    except Exception as e:
        return jsonify({
            "error": "Failed to get user info",
            "detail": str(e)
        }), 500

@app.route("/auth/bookmarks", methods=["GET", "OPTIONS"])
def get_bookmarks():
    """Get user's bookmarked companies."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        # Manual auth check
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]
        
        from auth import get_user_from_session
        user = get_user_from_session(session_token)
        if not user:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        g.current_user = user

        limit = request.args.get('limit', 300, type=int)
        limit = min(limit, 300)  # Cap at 300 max
        bookmarks = get_user_bookmarks(g.current_user.id, limit)
        
        return jsonify({
            "success": True,
            "bookmarks": bookmarks,
            "count": len(bookmarks)
        })

    except Exception as e:
        return jsonify({
            "error": "Failed to get bookmarks",
            "detail": str(e)
        }), 500

@app.route("/auth/bookmarks", methods=["POST", "OPTIONS"])
def add_bookmark():
    """Add a company to user's bookmarks."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        # Manual auth check
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]
        
        from auth import get_user_from_session
        user = get_user_from_session(session_token)
        if not user:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        g.current_user = user

        data = request.json
        company_id = data.get("company_id")
        notes = data.get("notes")

        if not company_id:
            return jsonify({
                "error": "Missing company_id",
                "message": "Company ID is required"
            }), 400

        success, result = add_user_bookmark(g.current_user.id, company_id, notes)
        
        if success:
            return jsonify({
                "success": True,
                "message": "Bookmark added successfully",
                "bookmark": result
            })
        else:
            return jsonify({
                "error": "Failed to add bookmark",
                "message": result
            }), 400

    except Exception as e:
        return jsonify({
            "error": "Failed to add bookmark",
            "detail": str(e)
        }), 500

@app.route("/auth/bookmarks/<int:company_id>", methods=["DELETE", "OPTIONS"])
def remove_bookmark(company_id):
    """Remove a company from user's bookmarks."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        # Manual auth check
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]
        
        from auth import get_user_from_session
        user = get_user_from_session(session_token)
        if not user:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        g.current_user = user

        success, message = remove_user_bookmark(g.current_user.id, company_id)
        
        if success:
            return jsonify({
                "success": True,
                "message": message
            })
        else:
            return jsonify({
                "error": "Failed to remove bookmark",
                "message": message
            }), 400

    except Exception as e:
        return jsonify({
            "error": "Failed to remove bookmark",
            "detail": str(e)
        }), 500

def handle_auth_options():
    """Handle OPTIONS requests for auth endpoints"""
    response = make_response("", 204)
    origin = request.headers.get("Origin", "*")
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response

@app.route("/auth/history", methods=["GET", "OPTIONS"])
def get_search_history():
    """Get user's search history."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        # Manual auth check
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]
        
        from auth import get_user_from_session
        user = get_user_from_session(session_token)
        if not user:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        g.current_user = user

        limit = request.args.get('limit', 300, type=int)
        limit = min(limit, 300)  # Cap at 300 max
        history = get_user_search_history(g.current_user.id, limit)
        try:
            print(f"[auth] history count for user_id={g.current_user.id}: {len(history)}")
        except Exception:
            pass
        
        return jsonify({
            "success": True,
            "history": history,
            "count": len(history)
        })

    except Exception as e:
        return jsonify({
            "error": "Failed to get search history",
            "detail": str(e)
        }), 500

@app.route("/auth/cleanup-sessions", methods=["POST", "OPTIONS"])
@require_admin
def cleanup_sessions():
    """Clean up expired sessions (admin only)."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        cleaned_count = cleanup_expired_sessions()
        
        return jsonify({
            "success": True,
            "message": f"Cleaned up {cleaned_count} expired sessions",
            "cleaned_count": cleaned_count
        })

    except Exception as e:
        return jsonify({
            "error": "Failed to cleanup sessions",
            "detail": str(e)
        }), 500

@app.route("/auth/create-admin", methods=["POST", "OPTIONS"])
def create_admin():
    """Create an admin user (for initial setup)."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            return response

        data = request.json
        username = data.get("username", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")
        admin_secret = data.get("admin_secret", "")

        # Check admin secret (you should set this as an environment variable)
        expected_secret = os.environ.get('ADMIN_SECRET', 'your-admin-secret-here')
        if admin_secret != expected_secret:
            return jsonify({
                "error": "Invalid admin secret",
                "message": "Admin secret is required to create admin users"
            }), 403

        if not username or not email or not password:
            return jsonify({
                "error": "Missing required fields",
                "message": "Username, email, and password are required"
            }), 400

        success, result = register_user(username, email, password)
        
        if success:
            # Make the user an admin
            result.is_admin = True
            db.session.commit()
            
            return jsonify({
                "success": True,
                "message": "Admin user created successfully",
                "user": result.get("user")
            })
        else:
            return jsonify({
                "error": "Admin creation failed",
                "message": result
            }), 400

    except Exception as e:
        return jsonify({
            "error": "Admin creation failed",
            "detail": str(e)
        }), 500

# ======= Flask Routes =======

# OLD ANALYZE ENDPOINT (BACKUP) - Uses old Apify actor
# Kept for emergency rollback if needed
@app.route("/analyze_old", methods=["POST", "OPTIONS"])
def analyze_old():
    """OLD VERSION: Backup endpoint using old Apify actor (Brl9Ujb20GGFnppeV)"""
    return jsonify({
        "error": "Old endpoint deprecated",
        "message": "This endpoint uses the old Apify actor and is kept for emergency rollback only. Please use /analyze endpoint.",
        "instructions": "If you need to use the old actor, please contact support."
    }), 410  # Gone status code

@app.route("/analyze", methods=["POST", "OPTIONS"])
def analyze():
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        print(f"\n🔍 Starting analysis request...")
        
        # Manual auth check for POST request
        session_token = request.headers.get('Authorization')
        if session_token and session_token.startswith('Bearer '):
            session_token = session_token[7:]
        
        user = get_user_from_session(session_token)
        if not user:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Please log in to access this resource'
            }), 401
        
        g.current_user = user
        
        data = request.json
        website_input = data.get("website", "").strip()
        force_refresh = data.get("force_refresh", False)
        analysis_type = data.get("analysis_type", "apify")  # "apify", "ai", or "combined"
        async_mode = data.get("async", False)  # NEW: Async mode flag
        
        print(f"📝 Request data: website={website_input}, type={analysis_type}, force_refresh={force_refresh}, async={async_mode}")
        
        if not website_input:
            return jsonify({"error": "Missing website parameter"}), 400

        domain = normalize_domain(website_input)
        company_name = domain.split('.')[0].title()
        
        print(f"🏢 Processing domain: {domain}, company: {company_name}")

        # Token validation - check if user can perform this search
        current_user = g.current_user
        can_search, search_message = can_user_search(current_user.id, domain, analysis_type)

        if not can_search:
            return jsonify({
                "error": "Search not allowed",
                "message": search_message,
                "subscription_tier": current_user.subscription_tier,
                "subscription_status": current_user.subscription_status
            }), 402  # Payment Required

        # Deduct free search for free tier users
        if (current_user.subscription_status != 'active' or
            not current_user.subscription_end_date or
            current_user.subscription_end_date <= datetime.utcnow()):
            # This is a free user - deduct one search
            if current_user.free_searches_remaining > 0:
                current_user.free_searches_remaining -= 1
                current_user.free_searches_used_total += 1
                db.session.commit()
                print(f"📉 Deducted free search for user {current_user.id}: {current_user.free_searches_remaining} remaining")

        print(f"✅ Token validation passed: {search_message}")

        # Check database first (unless force_refresh)
        if not force_refresh:
            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    # Check if ai_analysis column exists and has data
                    has_ai_analysis = hasattr(existing_company, 'ai_analysis') and existing_company.ai_analysis
                    has_apify_data = hasattr(existing_company, 'apify_data') and existing_company.apify_data
                    
                    if analysis_type == "ai" and has_ai_analysis:
                        # Track search history if user is authenticated (even for cached results)
                        if hasattr(g, 'current_user') and g.current_user:
                            try:
                                add_search_to_history(g.current_user.id, domain, analysis_type)
                            except Exception as e:
                                print(f"Warning: Failed to track search history: {e}")
                        
                        # Ensure company exists in database for bookmarking
                        if not existing_company.id:
                            existing_company.id = db.session.query(db.func.max(SaasCompany.id)).scalar() + 1
                            db.session.commit()
                        
                        # Use token for this cached search and track usage
                        token_success, token_message = use_token_for_search(current_user.id, domain, analysis_type)
                        if not token_success:
                            print(f"Warning: Token usage failed: {token_message}")
                        
                        # Return cached AI analysis
                        total_searches = SaasCompany.query.count()
                        saas_type = extract_saas_type(existing_company.ai_analysis, "ai")
                        category_info = extract_standardized_category(existing_company.ai_analysis, "ai")
                        return jsonify({
                            "success": True,
                            "data": format_large_numbers_for_frontend(existing_company.ai_analysis),
                            "cached": True,
                            "last_updated": existing_company.last_updated.isoformat(),
                            "total_searches_in_db": total_searches,
                            "message": f"Returned cached AI analysis for {domain}",
                            "analysis_type": "ai",
                            "company_id": existing_company.id,
                            "category": category_info,
                            "saas_type": saas_type,
                            "subscription_tier": current_user.subscription_tier, "subscription_status": current_user.subscription_status
                        })
                    elif analysis_type == "apify" and has_apify_data:
                        # Use token for this cached search and track usage
                        token_success, token_message = use_token_for_search(current_user.id, domain, analysis_type)
                        if not token_success:
                            print(f"Warning: Token usage failed: {token_message}")
                        
                        # Track search history if user is authenticated (even for cached results)
                        if hasattr(g, 'current_user') and g.current_user:
                            try:
                                add_search_to_history(g.current_user.id, domain, analysis_type)
                            except Exception as e:
                                print(f"Warning: Failed to track search history: {e}")
                        
                        # Ensure company exists in database for bookmarking
                        if not existing_company.id:
                            existing_company.id = db.session.query(db.func.max(SaasCompany.id)).scalar() + 1
                            db.session.commit()
                        
                        # Return cached Apify data with financial estimates
                        # Keep all historical data for charts, but ensure MRR calculations use most recent 3 months
                        cached_data = existing_company.apify_data.copy()
                        
                        # Add note about historical data if available
                        total_months = len(extract_monthly_visits(cached_data))
                        if total_months > 3:
                            cached_data[0]['_historical_data_note'] = f"All {total_months} months of data available for charts. MRR calculation uses the 3 most recent months."
                        
                        data_with_estimates = add_financial_estimates(cached_data)
                        total_searches = SaasCompany.query.count()
                        saas_type = extract_saas_type(data_with_estimates, "apify")
                        category_info = extract_standardized_category(data_with_estimates, "apify")
                        return jsonify({
                            "success": True,
                            "data": format_large_numbers_for_frontend(data_with_estimates),
                            "cached": True,
                            "last_updated": existing_company.last_updated.isoformat(),
                            "total_searches_in_db": total_searches,
                            "message": f"Returned cached Apify data for {domain}",
                            "analysis_type": "apify",
                            "company_id": existing_company.id,
                            "category": category_info,
                            "saas_type": saas_type,
                            "subscription_tier": current_user.subscription_tier, "subscription_status": current_user.subscription_status
                        })
                    elif analysis_type == "combined" and has_ai_analysis and has_apify_data:
                        # Use token for this cached search and track usage
                        token_success, token_message = use_token_for_search(current_user.id, domain, analysis_type)
                        if not token_success:
                            print(f"Warning: Token usage failed: {token_message}")
                        
                        # Track search history if user is authenticated (even for cached results)
                        if hasattr(g, 'current_user') and g.current_user:
                            try:
                                add_search_to_history(g.current_user.id, domain, analysis_type)
                            except Exception as e:
                                print(f"Warning: Failed to track search history: {e}")
                        
                        # Ensure company exists in database for bookmarking
                        if not existing_company.id:
                            existing_company.id = db.session.query(db.func.max(SaasCompany.id)).scalar() + 1
                            db.session.commit()
                        
                        # Return cached combined data
                        # Keep all historical data for charts, but ensure MRR calculations use most recent 3 months
                        cached_apify_data = existing_company.apify_data.copy()

                        # Add note about historical data if available
                        total_months = len(extract_monthly_visits(cached_apify_data))
                        if total_months > 3:
                            cached_apify_data[0]['_historical_data_note'] = f"All {total_months} months of data available for charts. MRR calculation uses the 3 most recent months."

                        # Recalculate confidence data for cached metrics
                        cached_ai_analysis = existing_company.ai_analysis.copy() if existing_company.ai_analysis else {}
                        if cached_ai_analysis.get("metrics"):
                            metrics = cached_ai_analysis["metrics"]

                            # Only add confidence if we have the necessary data
                            if (metrics.get("cvr") and metrics.get("abv") and
                                cached_apify_data and len(cached_apify_data) > 0):

                                monthly_visits = extract_monthly_visits_for_mrr(cached_apify_data)
                                if monthly_visits and len(monthly_visits) >= 3:
                                    # RECALCULATE MRR using new blended visits formula for cached data
                                    visits_sample = monthly_visits[:3]
                                    regular_mean = sum(visits_sample) / len(visits_sample)
                                    median_visits = median_of_last_n(visits_sample, 3)
                                    blended_visits = calculate_blended_visits(visits_sample, 3)

                                    # Get engagement metrics
                                    bounce_rate, pages_per_visit, time_on_site_seconds = extract_engagement_metrics(cached_apify_data)
                                    q_quality, f_dim = compute_q_quality_and_f_dim(blended_visits, bounce_rate, pages_per_visit, time_on_site_seconds)

                                    # Use blended formula if engagement data available, otherwise fallback
                                    cvr_decimal = metrics.get("cvr", 3.5) / 100  # Convert to decimal
                                    abv = metrics.get("abv", 50)

                                    if q_quality is not None and f_dim is not None and blended_visits > 0:
                                        recalculated_mrr = (blended_visits * cvr_decimal * abv * q_quality * f_dim)
                                        formula_used = "blended_visits * cvr_decimal * abv * q_quality * f_dim"
                                    else:
                                        recalculated_mrr = (regular_mean * cvr_decimal * abv * (1 - (0.05 / 2)))  # Use 5% churn default
                                        formula_used = "regular_mean_visits * cvr_decimal * abv * (1 - churn_rate/2)"

                                    # Calculate confidence score
                                    cvr_source = metrics.get("data_sources", {}).get("cvr", {}).get("source", "extracted")
                                    abv_source = metrics.get("data_sources", {}).get("abv", {}).get("source", "extracted")
                                    has_engagement = q_quality is not None and f_dim is not None
                                    total_months_available = len(monthly_visits)

                                    confidence_score = calculate_confidence_score(
                                        monthly_visits, cvr_source, abv_source, has_engagement, total_months_available
                                    )

                                    # Calculate MRR range based on recalculated MRR
                                    mrr_low, mrr_high, uncertainty_pct = calculate_mrr_range(recalculated_mrr, confidence_score)

                                    # Update metrics with recalculated values
                                    metrics["estimated_mrr"] = round(recalculated_mrr, 2)
                                    metrics["estimated_arr"] = round(recalculated_mrr * 12, 2)

                                    # Ensure core values are at top level
                                    metrics["cvr"] = metrics.get("cvr", 3.5)
                                    metrics["abv"] = metrics.get("abv", abv)

                                    # Add confidence data
                                    metrics["confidence"] = {
                                        "score": confidence_score,
                                        "mrr_range": {
                                            "low": mrr_low,
                                            "high": mrr_high
                                        },
                                        "arr_range": {
                                            "low": round(mrr_low * 12, 2),
                                            "high": round(mrr_high * 12, 2)
                                        },
                                        "uncertainty_margin_pct": uncertainty_pct
                                    }

                                    # Add inputs section with complete traffic data
                                    metrics["inputs"] = {
                                        "cvr": metrics["cvr"],
                                        "abv": metrics["abv"],
                                        "traffic_data": {
                                            "median_visits": median_visits,
                                            "latest_visits": visits_sample[0],
                                            "blended_visits": blended_visits,
                                            "monthly_visits_used": visits_sample,
                                            "total_months_available": total_months_available
                                        }
                                    }

                                    # Add calculation_details with full formula info
                                    metrics["calculation_details"] = {
                                        "formula_used": formula_used,
                                        "quality_factors": {
                                            "q_quality": q_quality,
                                            "f_dim": f_dim,
                                            "bounce_rate": bounce_rate,
                                            "pages_per_visit": pages_per_visit,
                                            "time_on_site_seconds": time_on_site_seconds
                                        },
                                        "data_sources": {
                                            "cvr_source": cvr_source,
                                            "abv_source": abv_source
                                        },
                                        "source": "cached_recalculation_with_blended_formula"
                                    }

                        combined_data = {
                            "ai_analysis": cached_ai_analysis,
                            "apify_data": add_financial_estimates(cached_apify_data),
                            "analysis_type": "combined",
                            "url": f"https://{domain}",
                            "domain": domain,
                            "performance": {
                                "ai_time": 0,
                                "apify_time": 0,
                                "total_time": 0
                            },
                            "summary": {
                                "has_ai_analysis": True,
                                "has_apify_data": True,
                                "has_financial_estimates": True,
                                "has_pricing_data": cached_ai_analysis.get("pricing_data") is not None,
                                "has_traffic_data": cached_apify_data[0].get("EstimatedMonthlyVisits") if cached_apify_data else None
                            }
                        }
                        total_searches = SaasCompany.query.count()
                        saas_type = extract_saas_type(combined_data, "combined")
                        category_info = extract_standardized_category(combined_data, "combined")
                        return jsonify({
                            "success": True,
                            "data": format_large_numbers_for_frontend(combined_data),
                            "cached": True,
                            "last_updated": existing_company.last_updated.isoformat(),
                            "total_searches_in_db": total_searches,
                            "message": f"Returned cached combined analysis for {domain}",
                            "analysis_type": "combined",
                            "company_id": existing_company.id,
                            "category": category_info,
                            "saas_type": saas_type,
                            "subscription_tier": current_user.subscription_tier, "subscription_status": current_user.subscription_status
                        })
            except Exception as e:
                print(f"Database error: {e}")

        # Validate website before fresh analysis (only if not using cache)
        is_valid, error_message = validate_website(website_input)
        if not is_valid:
            return jsonify({"error": error_message}), 400

        # Handle async mode
        if async_mode:
            print(f"🚀 Starting async analysis for {domain}")

            # Start background job
            job_id = start_background_analysis(current_user.id, domain, analysis_type)
            if not job_id:
                return jsonify({"error": "Failed to start analysis job"}), 500

            # Return job ID immediately
            return jsonify({
                "success": True,
                "async": True,
                "job_id": job_id,
                "message": f"Analysis started for {domain}",
                "domain": domain,
                "analysis_type": analysis_type,
                "status_endpoint": f"/analysis/status/{job_id}"
            })

        # Process the analysis based on type
        if analysis_type == "ai":
            # Use AI analysis
            results = analyze_website_ai(website_input)
            if "error" in results:
                return jsonify(results), 500
            
            # Save AI analysis to database
            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    existing_company.ai_analysis = results
                    existing_company.last_updated = datetime.utcnow()
                    print(f"Updated AI analysis for {domain}")
                else:
                    company = SaasCompany(
                        domain=domain,
                        company_name=company_name,
                        ai_analysis=results,
                        status='active'
                    )
                    db.session.add(company)
                    print(f"Created new company with AI analysis {domain}")
                
                db.session.commit()
                total_searches = SaasCompany.query.count()
                saved_company = SaasCompany.query.filter_by(domain=domain).first()
                saved_company_id = saved_company.id if saved_company else None
                
            except Exception as db_error:
                print(f"Database save error: {db_error}")
                db.session.rollback()
                total_searches = "unknown"

            # Use token for this search and track usage
            token_success, token_message = use_token_for_search(current_user.id, domain, analysis_type)
            if not token_success:
                print(f"Warning: Token usage failed: {token_message}")

            # Track search history if user is authenticated
            if hasattr(g, 'current_user') and g.current_user:
                try:
                    add_search_to_history(g.current_user.id, domain, analysis_type)
                except Exception as e:
                    print(f"Warning: Failed to track search history: {e}")

            saas_type = extract_saas_type(results, "ai")
            category_info = extract_standardized_category(results, "ai")
            return jsonify({
                "success": True,
                "data": format_large_numbers_for_frontend(results),
                "cached": False,
                "domain": domain,
                "company_name": company_name,
                "total_searches_in_db": total_searches,
                "message": f"AI analysis completed for {domain}",
                "analysis_type": "ai",
                "company_id": saved_company_id,
                "category": category_info,
                "saas_type": saas_type,
                "subscription_tier": current_user.subscription_tier, "subscription_status": current_user.subscription_status
            })

        elif analysis_type == "combined":
            # Use combined analysis (both Apify and AI)
            results = analyze_website_combined(website_input)
            if "error" in results:
                return jsonify(results), 500
            
            # Save both Apify and AI data to database with historical preservation
            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    # Create snapshot of current data before updating
                    if existing_company.apify_data:
                        create_apify_snapshot(existing_company.id, existing_company.apify_data)
                    
                    # Merge new Apify data with historical data
                    merged_apify_data = merge_historical_apify_data(existing_company.id, results.get("apify_data", []))
                    
                    # Update both data types
                    existing_company.apify_data = merged_apify_data
                    existing_company.ai_analysis = results.get("ai_analysis", {})
                    existing_company.last_updated = datetime.utcnow()
                    print(f"Updated combined analysis for {domain} with historical data preservation")
                else:
                    company = SaasCompany(
                        domain=domain,
                        company_name=company_name,
                        apify_data=results.get("apify_data", []),
                        ai_analysis=results.get("ai_analysis", {}),
                        status='active'
                    )
                    db.session.add(company)
                    db.session.flush()  # Get the ID
                    
                    # Create initial snapshot
                    if results.get("apify_data"):
                        create_apify_snapshot(company.id, results.get("apify_data", []))
                    
                    print(f"Created new company with combined analysis {domain}")
                
                db.session.commit()
                total_searches = SaasCompany.query.count()
                saved_company = SaasCompany.query.filter_by(domain=domain).first()
                saved_company_id = saved_company.id if saved_company else None
                
            except Exception as db_error:
                print(f"Database save error: {db_error}")
                db.session.rollback()
                total_searches = "unknown"

            # Use token for this search and track usage
            token_success, token_message = use_token_for_search(current_user.id, domain, analysis_type)
            if not token_success:
                print(f"Warning: Token usage failed: {token_message}")

            # Track search history if user is authenticated
            if hasattr(g, 'current_user') and g.current_user:
                try:
                    add_search_to_history(g.current_user.id, domain, analysis_type)
                except Exception as e:
                    print(f"Warning: Failed to track search history: {e}")

            saas_type = extract_saas_type(results, "combined")
            category_info = extract_standardized_category(results, "combined")
            return jsonify({
                "success": True,
                "data": format_large_numbers_for_frontend(results),
                "cached": False,
                "domain": domain,
                "company_name": company_name,
                "total_searches_in_db": total_searches,
                "message": f"Combined analysis completed for {domain}",
                "analysis_type": "combined",
                "company_id": saved_company_id,
                "category": category_info,
                "saas_type": saas_type,
                "subscription_tier": current_user.subscription_tier, "subscription_status": current_user.subscription_status
            })

        else:
            # Use NEW Apify analysis (default) - replaced with new actor that matches format file
            print(f"🔍 Running NEW Apify analysis with enhanced actor for: {domain}")

            # Use the new actor that returns data in the format specified in format file
            results = get_website_analysis_data(domain)

            if not results:
                return jsonify({
                    "error": "No data found for the website",
                    "domain": domain
                }), 404

            # Transform the new actor's response format to match existing system expectations
            # The new actor returns data in the format from format file, so we need to extract
            # the analysis data and make it compatible with the existing processing pipeline

            transformed_results = []
            for item in results:
                # The new actor returns data with "domain", "analysis", and "similarSites" keys
                if "analysis" in item:
                    # Extract the analysis data and restructure it to match old format expectations
                    analysis_data = item["analysis"]

                    # Create a transformed item that matches the expected structure
                    transformed_item = {
                        "domain": item.get("domain", domain),
                        "Title": analysis_data.get("Title", ""),
                        "Description": analysis_data.get("Description", ""),
                        "SiteName": analysis_data.get("SiteName", ""),
                        "Category": analysis_data.get("Category", ""),
                        "EstimatedMonthlyVisits": analysis_data.get("EstimatedMonthlyVisits", {}),
                        "Engagments": analysis_data.get("Engagments", {}),
                        "GlobalRank": analysis_data.get("GlobalRank", {}),
                        "CountryRank": analysis_data.get("CountryRank", {}),
                        "CategoryRank": analysis_data.get("CategoryRank", {}),
                        "TrafficSources": analysis_data.get("TrafficSources", {}),
                        "TopCountryShares": analysis_data.get("TopCountryShares", []),
                        "TopKeywords": analysis_data.get("TopKeywords", []),
                        "Competitors": analysis_data.get("Competitors", {}),
                        "Countries": analysis_data.get("Countries", []),
                        "SnapshotDate": analysis_data.get("SnapshotDate", ""),
                        "IsSmall": analysis_data.get("IsSmall", False),
                        "Policy": analysis_data.get("Policy", 0),
                        "Category": analysis_data.get("Category", ""),
                        "LargeScreenshot": analysis_data.get("LargeScreenshot", ""),
                        "IsDataFromGa": analysis_data.get("IsDataFromGa", False),
                        "Notification": analysis_data.get("Notification", {}),
                        # Add similarSites data for enhanced functionality
                        "similarSites": item.get("similarSites", {})
                    }

                    transformed_results.append(transformed_item)

            if not transformed_results:
                return jsonify({
                    "error": "Failed to transform analysis data",
                    "domain": domain
                }), 500

            results_with_estimates = add_financial_estimates(transformed_results.copy())

            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    # Create snapshot of current data before updating
                    if existing_company.apify_data:
                        create_apify_snapshot(existing_company.id, existing_company.apify_data)
                    
                    # Merge new Apify data with historical data
                    merged_apify_data = merge_historical_apify_data(existing_company.id, results)
                    
                    existing_company.apify_data = merged_apify_data
                    existing_company.last_updated = datetime.utcnow()
                    existing_company.status = 'active'
                    print(f"Updated existing company {domain} with historical data preservation")
                else:
                    company = SaasCompany(
                        domain=domain,
                        company_name=company_name,
                        apify_data=results,
                        status='active'
                    )
                    db.session.add(company)
                    db.session.flush()  # Get the ID
                    
                    # Create initial snapshot
                    create_apify_snapshot(company.id, results)
                    
                    print(f"Created new company {domain}")
                
                db.session.commit()
                print(f"Successfully saved data for {domain}")
                total_searches = SaasCompany.query.count()
                saved_company = SaasCompany.query.filter_by(domain=domain).first()
                saved_company_id = saved_company.id if saved_company else None
                
            except Exception as db_error:
                print(f"Database save error: {db_error}")
                db.session.rollback()
                total_searches = "unknown"

            # Use token for this search and track usage
            token_success, token_message = use_token_for_search(current_user.id, domain, analysis_type)
            if not token_success:
                print(f"Warning: Token usage failed: {token_message}")

            # Track search history if user is authenticated
            if hasattr(g, 'current_user') and g.current_user:
                try:
                    add_search_to_history(g.current_user.id, domain, analysis_type)
                except Exception as e:
                    print(f"Warning: Failed to track search history: {e}")

            saas_type = extract_saas_type(results_with_estimates, "apify")
            category_info = extract_standardized_category(results_with_estimates, "apify")
            return jsonify({
                "success": True, 
                "data": format_large_numbers_for_frontend(results_with_estimates),
                "cached": False,
                "domain": domain,
                "company_name": company_name,
                "total_searches_in_db": total_searches,
                "message": f"Fresh data retrieved and saved for {domain}",
                "analysis_type": "apify",
                "company_id": saved_company_id,
                "category": category_info,
                "saas_type": saas_type,
                "subscription_tier": current_user.subscription_tier, "subscription_status": current_user.subscription_status
            })

    except Exception as e:
        print(f"❌ Critical error in analyze endpoint: {e}")
        
        # Additional error handling for frontend crashes
        if "overflow" in str(e).lower() or "large" in str(e).lower():
            return jsonify({
                "error": "Data processing error - values too large for display",
                "detail": "The website data contains values that are too large to process safely. Please try a different website or contact support.",
                "domain": domain if 'domain' in locals() else "unknown"
            }), 500
        
        return jsonify({
            "error": "Failed to analyze website", 
            "detail": str(e),
            "domain": domain if 'domain' in locals() else "unknown"
        }), 500


@app.route("/no_auth_analyze", methods=["POST", "OPTIONS"])
def no_auth_analyze():
    """Unauthenticated version of the analyze endpoint"""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()

        print(f"\n🔍 Starting unauthenticated analysis request...")

        data = request.json
        website_input = data.get("website", "").strip()
        force_refresh = data.get("force_refresh", False)
        analysis_type = data.get("analysis_type", "combined")  # Default to combined
        forced_category = data.get("forced_category", None)  # Optional forced category
        
        print(f"📝 Request data: website={website_input}, type={analysis_type}, force_refresh={force_refresh}, forced_category={forced_category}")
        
        if not website_input:
            return jsonify({"error": "Missing website parameter"}), 400

        domain = normalize_domain(website_input)
        company_name = domain.split('.')[0].title()
        
        print(f"🏢 Processing domain: {domain}, company: {company_name}")

        # Check database first (unless force_refresh)
        if not force_refresh:
            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    # Check if ai_analysis column exists and has data
                    has_ai_analysis = hasattr(existing_company, 'ai_analysis') and existing_company.ai_analysis
                    has_apify_data = hasattr(existing_company, 'apify_data') and existing_company.apify_data
                    
                    if analysis_type == "ai" and has_ai_analysis:
                        # Return cached AI analysis
                        total_searches = SaasCompany.query.count()
                        saas_type = extract_saas_type(existing_company.ai_analysis, "ai")
                        category_info = extract_standardized_category(existing_company.ai_analysis, "ai")
                        return jsonify({
                            "success": True,
                            "data": format_large_numbers_for_frontend(existing_company.ai_analysis),
                            "cached": True,
                            "last_updated": existing_company.last_updated.isoformat(),
                            "total_searches_in_db": total_searches,
                            "message": f"Returned cached AI analysis for {domain}",
                            "analysis_type": "ai",
                            "company_id": existing_company.id,
                            "category": category_info,
                            "saas_type": saas_type,
                        })
                    elif analysis_type == "apify" and has_apify_data:
                        # Return cached Apify data with financial estimates
                        cached_data = existing_company.apify_data.copy()
                        
                        # Add note about historical data if available
                        total_months = len(extract_monthly_visits(cached_data))
                        if total_months > 3:
                            cached_data[0]['_historical_data_note'] = f"All {total_months} months of data available for charts. MRR calculation uses the 3 most recent months."
                        
                        data_with_estimates = add_financial_estimates(cached_data)
                        total_searches = SaasCompany.query.count()
                        saas_type = extract_saas_type(data_with_estimates, "apify")
                        category_info = extract_standardized_category(data_with_estimates, "apify")
                        return jsonify({
                            "success": True,
                            "data": format_large_numbers_for_frontend(data_with_estimates),
                            "cached": True,
                            "last_updated": existing_company.last_updated.isoformat(),
                            "total_searches_in_db": total_searches,
                            "message": f"Returned cached Apify data for {domain}",
                            "analysis_type": "apify",
                            "company_id": existing_company.id,
                            "category": category_info,
                            "saas_type": saas_type,
                        })
                    elif analysis_type == "combined" and has_ai_analysis and has_apify_data:
                        # Return cached combined data
                        cached_apify_data = existing_company.apify_data.copy()

                        # Add note about historical data if available
                        total_months = len(extract_monthly_visits(cached_apify_data))
                        if total_months > 3:
                            cached_apify_data[0]['_historical_data_note'] = f"All {total_months} months of data available for charts. MRR calculation uses the 3 most recent months."

                        # Recalculate confidence data for cached metrics
                        cached_ai_analysis = existing_company.ai_analysis.copy() if existing_company.ai_analysis else {}
                        if cached_ai_analysis.get("metrics"):
                            metrics = cached_ai_analysis["metrics"]

                            # Only add confidence if we have the necessary data
                            if (metrics.get("cvr") and metrics.get("abv") and
                                cached_apify_data and len(cached_apify_data) > 0):

                                monthly_visits = extract_monthly_visits_for_mrr(cached_apify_data)
                                if monthly_visits and len(monthly_visits) >= 3:
                                    # RECALCULATE MRR using new blended visits formula for cached data
                                    visits_sample = monthly_visits[:3]
                                    regular_mean = sum(visits_sample) / len(visits_sample)
                                    median_visits = median_of_last_n(visits_sample, 3)
                                    blended_visits = calculate_blended_visits(visits_sample, 3)

                                    # Get engagement metrics
                                    bounce_rate, pages_per_visit, time_on_site_seconds = extract_engagement_metrics(cached_apify_data)
                                    q_quality, f_dim = compute_q_quality_and_f_dim(blended_visits, bounce_rate, pages_per_visit, time_on_site_seconds)

                                    # Use blended formula if engagement data available, otherwise fallback
                                    cvr_decimal = metrics.get("cvr", 3.5) / 100  # Convert to decimal
                                    abv = metrics.get("abv", 50)

                                    if q_quality is not None and f_dim is not None and blended_visits > 0:
                                        recalculated_mrr = (blended_visits * cvr_decimal * abv * q_quality * f_dim)
                                        formula_used = "blended_visits * cvr_decimal * abv * q_quality * f_dim"
                                    else:
                                        recalculated_mrr = (regular_mean * cvr_decimal * abv * (1 - (0.05 / 2)))  # Use 5% churn default
                                        formula_used = "regular_mean_visits * cvr_decimal * abv * (1 - churn_rate/2)"

                                    # Calculate confidence score
                                    cvr_source = metrics.get("data_sources", {}).get("cvr", {}).get("source", "extracted")
                                    abv_source = metrics.get("data_sources", {}).get("abv", {}).get("source", "extracted")
                                    has_engagement = q_quality is not None and f_dim is not None
                                    total_months_available = len(monthly_visits)

                                    confidence_score = calculate_confidence_score(
                                        monthly_visits, cvr_source, abv_source, has_engagement, total_months_available
                                    )

                                    # Calculate MRR range based on recalculated MRR
                                    mrr_low, mrr_high, uncertainty_pct = calculate_mrr_range(recalculated_mrr, confidence_score)

                                    # Update metrics with recalculated values
                                    metrics["estimated_mrr"] = round(recalculated_mrr, 2)
                                    metrics["estimated_arr"] = round(recalculated_mrr * 12, 2)

                                    # Ensure core values are at top level
                                    metrics["cvr"] = metrics.get("cvr", 3.5)
                                    metrics["abv"] = metrics.get("abv", abv)

                                    # Add confidence data
                                    metrics["confidence"] = {
                                        "score": confidence_score,
                                        "mrr_range": {
                                            "low": mrr_low,
                                            "high": mrr_high
                                        },
                                        "arr_range": {
                                            "low": round(mrr_low * 12, 2),
                                            "high": round(mrr_high * 12, 2)
                                        },
                                        "uncertainty_margin_pct": uncertainty_pct
                                    }

                                    # Add inputs section with complete traffic data
                                    metrics["inputs"] = {
                                        "cvr": metrics["cvr"],
                                        "abv": metrics["abv"],
                                        "traffic_data": {
                                            "median_visits": median_visits,
                                            "latest_visits": visits_sample[0],
                                            "blended_visits": blended_visits,
                                            "monthly_visits_used": visits_sample,
                                            "total_months_available": total_months_available
                                        }
                                    }

                                    # Add calculation_details with full formula info
                                    metrics["calculation_details"] = {
                                        "formula_used": formula_used,
                                        "quality_factors": {
                                            "q_quality": q_quality,
                                            "f_dim": f_dim,
                                            "bounce_rate": bounce_rate,
                                            "pages_per_visit": pages_per_visit,
                                            "time_on_site_seconds": time_on_site_seconds
                                        },
                                        "data_sources": {
                                            "cvr_source": cvr_source,
                                            "abv_source": abv_source
                                        },
                                        "source": "cached_recalculation_with_blended_formula"
                                    }

                        combined_data = {
                            "ai_analysis": cached_ai_analysis,
                            "apify_data": add_financial_estimates(cached_apify_data),
                            "analysis_type": "combined",
                            "url": f"https://{domain}",
                            "domain": domain,
                            "performance": {
                                "ai_time": 0,
                                "apify_time": 0,
                                "total_time": 0
                            },
                            "summary": {
                                "has_ai_analysis": True,
                                "has_apify_data": True,
                                "has_financial_estimates": True,
                                "has_pricing_data": cached_ai_analysis.get("pricing_data") is not None,
                                "has_traffic_data": cached_apify_data[0].get("EstimatedMonthlyVisits") if cached_apify_data else None
                            }
                        }
                        total_searches = SaasCompany.query.count()

                        # Always calculate saas_type from benchmarks, not from database
                        if forced_category and forced_category in BUSINESS_CATEGORIES_BENCHMARKS:
                            saas_type = BUSINESS_CATEGORIES_BENCHMARKS[forced_category]["type"]
                        else:
                            saas_type = extract_saas_type(combined_data, "combined")

                        category_info = extract_standardized_category(combined_data, "combined")

                        return jsonify({
                            "success": True,
                            "data": format_large_numbers_for_frontend(combined_data),
                            "cached": True,
                            "last_updated": existing_company.last_updated.isoformat(),
                            "total_searches_in_db": total_searches,
                            "message": f"Returned cached combined analysis for {domain}",
                            "analysis_type": "combined",
                            "company_id": existing_company.id,
                            "category": category_info,
                            "saas_type": saas_type,
                        })
            except Exception as e:
                print(f"Database error: {e}")

        # Validate website before fresh analysis (only if not using cache)
        is_valid, error_message = validate_website(website_input)
        if not is_valid:
            return jsonify({"error": error_message}), 400

        # Process the analysis based on type
        if analysis_type == "ai":
            # Use AI analysis
            results = analyze_website_ai(website_input)
            if "error" in results:
                return jsonify(results), 500
            
            # Save AI analysis to database
            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    # Get saas_type for database saving
                    db_saas_type = extract_saas_type(results, "ai")

                    existing_company.ai_analysis = results
                    existing_company.saas_type = db_saas_type
                    existing_company.last_updated = datetime.utcnow()
                    print(f"Updated AI analysis for {domain}")
                else:
                    company = SaasCompany(
                        domain=domain,
                        company_name=company_name,
                        ai_analysis=results,
                        status='active'
                    )
                    db.session.add(company)
                    print(f"Created new company with AI analysis {domain}")
                
                db.session.commit()
                total_searches = SaasCompany.query.count()
                saved_company = SaasCompany.query.filter_by(domain=domain).first()
                saved_company_id = saved_company.id if saved_company else None
                
            except Exception as db_error:
                print(f"Database save error: {db_error}")
                db.session.rollback()
                total_searches = "unknown"

            saas_type = extract_saas_type(results, "ai")
            category_info = extract_standardized_category(results, "ai")
            return jsonify({
                "success": True,
                "data": format_large_numbers_for_frontend(results),
                "cached": False,
                "domain": domain,
                "company_name": company_name,
                "total_searches_in_db": total_searches,
                "message": f"AI analysis completed for {domain}",
                "analysis_type": "ai",
                "company_id": saved_company_id,
                "category": category_info,
                "saas_type": saas_type,
                "authenticated": True
            })

        elif analysis_type == "combined":
            # Use combined analysis (both Apify and AI)
            if forced_category and forced_category in BUSINESS_CATEGORIES_BENCHMARKS:
                # Use forced category analysis
                print(f"🎯 Using forced category: {forced_category}")
                results = analyze_website_with_forced_category(website_input, forced_category)
            else:
                # Use existing AI categorization
                results = analyze_website_combined(website_input)
            if "error" in results:
                return jsonify(results), 500
            
            # Save both Apify and AI data to database with historical preservation
            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    # Create snapshot of current data before updating
                    if existing_company.apify_data:
                        create_apify_snapshot(existing_company.id, existing_company.apify_data)

                    # Merge new Apify data with historical data
                    merged_apify_data = merge_historical_apify_data(existing_company.id, results.get("apify_data", []))

                    # Update both data types
                    existing_company.apify_data = merged_apify_data
                    existing_company.ai_analysis = results.get("ai_analysis", {})
                    existing_company.last_updated = datetime.utcnow()
                    print(f"Updated combined analysis for {domain} with historical data preservation")
                else:
                    company = SaasCompany(
                        domain=domain,
                        company_name=company_name,
                        apify_data=results.get("apify_data", []),
                        ai_analysis=results.get("ai_analysis", {}),
                        status='active'
                    )
                    db.session.add(company)
                    db.session.flush()  # Get the ID

                    # Create initial snapshot
                    if results.get("apify_data"):
                        create_apify_snapshot(company.id, results.get("apify_data", []))

                    print(f"Created new company with combined analysis {domain}")
                
                db.session.commit()
                total_searches = SaasCompany.query.count()
                saved_company = SaasCompany.query.filter_by(domain=domain).first()
                saved_company_id = saved_company.id if saved_company else None
                
            except Exception as db_error:
                print(f"Database save error: {db_error}")
                db.session.rollback()
                total_searches = "unknown"

            # Get saas_type - use forced category if available, otherwise extract from results
            if forced_category and forced_category in BUSINESS_CATEGORIES_BENCHMARKS:
                saas_type = BUSINESS_CATEGORIES_BENCHMARKS[forced_category]["type"]
            else:
                saas_type = extract_saas_type(results, "combined")
            
            category_info = extract_standardized_category(results, "combined")
                
            return jsonify({
                "success": True,
                "data": format_large_numbers_for_frontend(results),
                "cached": False,
                "domain": domain,
                "company_name": company_name,
                "total_searches_in_db": total_searches,
                "message": f"Combined analysis completed for {domain}",
                "analysis_type": "combined",
                "company_id": saved_company_id,
                "category": category_info,
                "saas_type": saas_type,
                "authenticated": True
            })

        else:
            # Use Apify analysis (default)
            results = analyze_website_apify(website_input)
            if "error" in results:
                return jsonify(results), 500

            results_with_estimates = results["apify_data"]

            try:
                existing_company = SaasCompany.query.filter_by(domain=domain).first()
                if existing_company:
                    # Create snapshot of current data before updating
                    if existing_company.apify_data:
                        create_apify_snapshot(existing_company.id, existing_company.apify_data)

                    # Merge new Apify data with historical data
                    merged_apify_data = merge_historical_apify_data(existing_company.id, results_with_estimates)

                    existing_company.apify_data = merged_apify_data
                    existing_company.last_updated = datetime.utcnow()
                    existing_company.status = 'active'
                    print(f"Updated existing company {domain} with historical data preservation")
                else:
                    company = SaasCompany(
                        domain=domain,
                        company_name=company_name,
                        apify_data=results_with_estimates,
                        status='active'
                    )
                    db.session.add(company)
                    db.session.flush()  # Get the ID

                    # Create initial snapshot
                    create_apify_snapshot(company.id, results_with_estimates)
                    
                    print(f"Created new company {domain}")

                db.session.commit()
                print(f"Successfully saved data for {domain}")
                total_searches = SaasCompany.query.count()
                saved_company = SaasCompany.query.filter_by(domain=domain).first()
                saved_company_id = saved_company.id if saved_company else None
                
            except Exception as db_error:
                print(f"Database save error: {db_error}")
                db.session.rollback()
                total_searches = "unknown"

            saas_type = extract_saas_type(results_with_estimates, "apify")
            category_info = extract_standardized_category(results_with_estimates, "apify")
            return jsonify({
                "success": True, 
                "data": format_large_numbers_for_frontend(results_with_estimates),
                "cached": False,
                "domain": domain,
                "company_name": company_name,
                "total_searches_in_db": total_searches,
                "message": f"Fresh data retrieved and saved for {domain}",
                "analysis_type": "apify",
                "company_id": saved_company_id,
                "category": category_info,
                "saas_type": saas_type,
                "authenticated": True
            })

    except Exception as e:
        print(f"❌ Critical error in unauthenticated analyze endpoint: {e}")
        
        # Additional error handling for frontend crashes
        if "overflow" in str(e).lower() or "large" in str(e).lower():
            return jsonify({
                "error": "Data processing error - values too large for display",
                "detail": "The website data contains values that are too large to process safely. Please try a different website or contact support.",
                "domain": domain if 'domain' in locals() else "unknown"
            }), 500
        
        return jsonify({
            "error": "Failed to analyze website", 
            "detail": str(e),
            "domain": domain if 'domain' in locals() else "unknown"
        }), 500

@app.route("/raw-html", methods=["POST", "OPTIONS"])
def get_raw_html():
    """Endpoint to fetch and return raw HTML and pricing HTML for a website"""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            return response

        print(f"\n🔍 Starting raw HTML fetch...")
        data = request.json
        website_input = data.get("website", "").strip()
        
        print(f"📝 Request data: website={website_input}")
        
        if not website_input:
            return jsonify({"error": "Missing website parameter"}), 400

        domain = normalize_domain(website_input)
        url = f"https://{domain}"
        
        print(f"🌐 Fetching HTML from: {url}")

        # Fetch main HTML
        try:
            html_content = fetch_website_html(url)
            if not html_content:
                return jsonify({"error": "Failed to fetch main HTML content"}), 500
        except Exception as e:
            print(f"❌ Error fetching main HTML: {e}")
            return jsonify({"error": f"Failed to fetch main HTML: {str(e)}"}), 500

        # Fetch pricing HTML
        try:
            pricing_html = get_pricing_html(url)
            if not pricing_html:
                pricing_html = "No pricing section found"
        except Exception as e:
            print(f"❌ Error fetching pricing HTML: {e}")
            pricing_html = f"Error fetching pricing HTML: {str(e)}"

        # Return both HTML contents
        return jsonify({
            "success": True,
            "domain": domain,
            "url": url,
            "main_html": html_content,
            "pricing_html": pricing_html,
            "main_html_length": len(html_content),
            "pricing_html_length": len(pricing_html) if pricing_html else 0,
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        print(f"❌ Unexpected error in raw-html endpoint: {e}")
        return jsonify({"error": f"Unexpected error: {str(e)}"}), 500

@app.route("/companies", methods=["GET"])
def get_companies():
    try:
        companies = SaasCompany.query.order_by(SaasCompany.last_updated.desc()).all()
        
        companies_data = []
        for company in companies:
            company_dict = company.to_dict()
            if company_dict.get('apify_data'):
                company_dict['apify_data'] = add_financial_estimates(company_dict['apify_data'].copy())
            companies_data.append(company_dict)
        
        return jsonify({
            "success": True,
            "data": companies_data,
            "count": len(companies_data)
        })
    except Exception as e:
        return jsonify({"error": "Database not available", "detail": str(e)}), 500

@app.route("/admin/cleanup-duplicates", methods=["POST"])
def cleanup_duplicates():
    """Remove duplicate domains (keep the one with most recent data)"""
    try:
        companies = SaasCompany.query.all()
        duplicates_removed = 0
        
        domain_groups = {}
        for company in companies:
            normalized = normalize_domain(company.domain)
            if normalized not in domain_groups:
                domain_groups[normalized] = []
            domain_groups[normalized].append(company)
        
        for domain, group in domain_groups.items():
            if len(group) > 1:
                group.sort(key=lambda x: (
                    bool(x.apify_data),
                    x.last_updated or datetime.min
                ), reverse=True)
                
                keep = group[0]
                keep.domain = domain
                
                for duplicate in group[1:]:
                    db.session.delete(duplicate)
                    duplicates_removed += 1
                    print(f"Removing duplicate: {duplicate.domain}")
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Cleaned up {duplicates_removed} duplicate entries",
            "duplicates_removed": duplicates_removed
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to cleanup duplicates", "detail": str(e)}), 500

@app.route("/admin/give-infinite-access", methods=["POST"])
@require_admin
def give_infinite_access():
    """Give a user infinite searches and lovable prompts access."""
    try:
        data = request.json
        user_id = data.get("user_id")
        
        if not user_id:
            return jsonify({
                "error": "Missing user_id parameter"
            }), 400
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                "error": "User not found"
            }), 404
        
        # Set infinite tokens
        user.tokens_remaining = 999999
        user.tokens_used = 0
        user.tokens_purchased = 999999
        
        # Set infinite lovable prompts
        user.lovable_prompts_remaining = 999999
        user.lovable_prompts_used = 0
        
        # Set subscription to active with enterprise tier (which has unlimited access)
        user.subscription_status = 'active'
        user.subscription_tier = 'enterprise'
        user.subscription_end_date = datetime.utcnow() + timedelta(days=3650)  # 10 years from now
        
        db.session.commit()
        
        # Check capabilities after update
        can_search, search_message = user.can_search()
        can_lovable, lovable_message = user.can_use_lovable_prompt()
        
        return jsonify({
            "success": True,
            "message": f"Successfully gave infinite access to user {user.username}",
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "tokens_remaining": user.tokens_remaining,
                "lovable_prompts_remaining": user.lovable_prompts_remaining,
                "can_search": can_search,
                "can_lovable_prompts": can_lovable,
                "search_message": search_message,
                "lovable_message": lovable_message,
                "subscription_status": user.subscription_status,
                "subscription_tier": user.subscription_tier,
                "subscription_end_date": user.subscription_end_date.isoformat() if user.subscription_end_date else None
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to give infinite access", "detail": str(e)}), 500

@app.route("/admin/delete-last-company", methods=["DELETE"])
def delete_last_company():
    """Delete the most recently created company (by created_at DESC)."""
    try:
        last_company = SaasCompany.query.order_by(SaasCompany.created_at.desc()).first()
        if not last_company:
            return jsonify({
                "success": True,
                "message": "No companies found to delete",
                "deleted": None,
                "remaining_count": 0
            })

        deleted_info = {
            "id": last_company.id,
            "domain": last_company.domain,
            "company_name": last_company.company_name,
            "created_at": last_company.created_at.isoformat() if last_company.created_at else None
        }

        db.session.delete(last_company)
        db.session.commit()

        remaining = SaasCompany.query.count()

        return jsonify({
            "success": True,
            "message": "Successfully deleted the last company",
            "deleted": deleted_info,
            "remaining_count": remaining
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Failed to delete last company", "detail": str(e)}), 500

@app.route("/admin/force-refresh-all", methods=["POST"])
@require_admin
def force_refresh_all_companies():
    """Force refresh all companies in the database with fresh analysis."""
    try:
        print(f"\n🔄 Starting force refresh of all companies...")
        
        # Get all companies from database
        companies = SaasCompany.query.all()
        total_companies = len(companies)
        
        if total_companies == 0:
            return jsonify({
                "success": True,
                "message": "No companies found to refresh",
                "total_companies": 0,
                "refreshed": 0,
                "failed": 0,
                "results": []
            })
        
        print(f"📊 Found {total_companies} companies to refresh")
        
        refreshed_count = 0
        failed_count = 0
        results = []
        
        for i, company in enumerate(companies, 1):
            try:
                print(f"\n🔄 Refreshing {i}/{total_companies}: {company.domain}")
                
                # Determine what type of analysis to run based on existing data
                has_ai_analysis = company.ai_analysis is not None
                has_apify_data = company.apify_data is not None
                
                if has_ai_analysis and has_apify_data:
                    analysis_type = "combined"
                elif has_ai_analysis:
                    analysis_type = "ai"
                else:
                    analysis_type = "apify"
                
                print(f"   Using analysis type: {analysis_type}")
                
                # Run the appropriate analysis
                if analysis_type == "combined":
                    results_data = analyze_website_combined(f"https://{company.domain}")
                elif analysis_type == "ai":
                    results_data = analyze_website_ai(f"https://{company.domain}")
                else:
                    # For Apify analysis, we need to run it manually
                    run_input = {
                        "websites": [company.domain],
                        "proxy": {
                "useApifyProxy": True,
                "apifyProxyGroups": ["RESIDENTIAL"]
            }
                    }
                    
                    run = apify_client.actor("Brl9Ujb20GGFnppeV").call(run_input=run_input)
                    
                    apify_results = []
                    for item in apify_client.dataset(run["defaultDatasetId"]).iterate_items():
                        if "Countries" in item and isinstance(item["Countries"], list):
                            item["Countries"] = item["Countries"][:3]
                        apify_results.append(item)
                    
                    if apify_results:
                        results_data = add_financial_estimates(apify_results.copy())
                    else:
                        results_data = {"error": "No Apify data found"}
                
                # Update the company data
                if "error" not in results_data:
                    if analysis_type == "combined":
                        # Create snapshot of current data before updating
                        if company.apify_data:
                            create_apify_snapshot(company.id, company.apify_data)
                        
                        # Merge new Apify data with historical data
                        merged_apify_data = merge_historical_apify_data(company.id, results_data.get("apify_data", []))
                        
                        company.apify_data = merged_apify_data
                        company.ai_analysis = results_data.get("ai_analysis", {})
                    elif analysis_type == "ai":
                        company.ai_analysis = results_data
                    else:
                        # Create snapshot of current data before updating
                        if company.apify_data:
                            create_apify_snapshot(company.id, company.apify_data)
                        
                        # Merge new Apify data with historical data
                        merged_apify_data = merge_historical_apify_data(company.id, results_data)
                        
                        company.apify_data = merged_apify_data
                    
                    company.last_updated = datetime.utcnow()
                    company.status = 'active'
                    
                    refreshed_count += 1
                    results.append({
                        "domain": company.domain,
                        "status": "success",
                        "analysis_type": analysis_type,
                        "message": f"Successfully refreshed {analysis_type} analysis"
                    })
                    
                    print(f"   ✅ Successfully refreshed {company.domain}")
                else:
                    failed_count += 1
                    results.append({
                        "domain": company.domain,
                        "status": "failed",
                        "analysis_type": analysis_type,
                        "message": f"Failed to refresh: {results_data.get('error', 'Unknown error')}"
                    })
                    
                    print(f"   ❌ Failed to refresh {company.domain}: {results_data.get('error', 'Unknown error')}")
                
                # Commit after each company to avoid losing all progress if one fails
                db.session.commit()
                
                # Add a small delay to avoid overwhelming the APIs
                time.sleep(2)
                
            except Exception as e:
                failed_count += 1
                results.append({
                    "domain": company.domain,
                    "status": "failed",
                    "analysis_type": "unknown",
                    "message": f"Exception: {str(e)}"
                })
                
                print(f"   ❌ Exception refreshing {company.domain}: {str(e)}")
                db.session.rollback()
                continue
        
        print(f"\n✅ Force refresh completed!")
        print(f"   Total companies: {total_companies}")
        print(f"   Successfully refreshed: {refreshed_count}")
        print(f"   Failed: {failed_count}")
        
        return jsonify({
            "success": True,
            "message": f"Force refresh completed. {refreshed_count}/{total_companies} companies refreshed successfully.",
            "total_companies": total_companies,
            "refreshed": refreshed_count,
            "failed": failed_count,
            "results": results
        })
        
    except Exception as e:
        print(f"❌ Critical error in force refresh: {e}")
        return jsonify({
            "error": "Failed to force refresh companies",
            "detail": str(e)
        }), 500

@app.route("/export/csv", methods=["GET"])
def export_csv():
    try:
        companies = SaasCompany.query.all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        writer.writerow([
            'ID', 'Domain', 'Company Name', 'Status', 'Created At', 'Last Updated',
            'Category', 'Category Rank', 'Global Rank', 'Site Name', 'Title',
            'Monthly Visits (Latest)', 'Top Countries', 'Traffic Sources', 
            'Estimated MRR', 'Estimated ARR', 'Churn Rate Used', 'Raw Data'
        ])
        
        for company in companies:
            apify_data = company.apify_data[0] if company.apify_data and len(company.apify_data) > 0 else {}
            
            category = apify_data.get('Category', '')
            category_rank = ''
            if apify_data.get('CategoryRank'):
                category_rank = str(apify_data.get('CategoryRank', {}).get('Rank', ''))
            
            global_rank = ''
            if apify_data.get('GlobalRank'):
                global_rank = str(apify_data.get('GlobalRank', {}).get('Rank', ''))
            
            site_name = apify_data.get('SiteName', '')
            title = apify_data.get('Title', '')
            
            monthly_visits = ''
            if apify_data.get('EstimatedMonthlyVisits'):
                visits_data = apify_data.get('EstimatedMonthlyVisits', {})
                if visits_data:
                    latest_date = max(visits_data.keys()) if visits_data.keys() else ''
                    if latest_date:
                        monthly_visits = str(visits_data.get(latest_date, ''))
            
            top_countries = ''
            if apify_data.get('Countries'):
                countries = apify_data.get('Countries', [])[:3]
                country_names = []
                for c in countries:
                    if isinstance(c, dict):
                        name = c.get('Name', '')
                        share = c.get('TrafficShare', '')
                        if name:
                            country_names.append(f"{name} ({share}%)" if share else name)
                top_countries = ', '.join(country_names)
            
            traffic_sources = ''
            if apify_data.get('TrafficSources'):
                sources = apify_data.get('TrafficSources', {})
                if isinstance(sources, dict):
                    source_list = []
                    for source_type, percentage in sources.items():
                        if percentage:
                            source_list.append(f"{source_type}: {percentage}%")
                    traffic_sources = ', '.join(source_list)
            
            data_with_estimates = add_financial_estimates(company.apify_data.copy() if company.apify_data else [])
            estimated_mrr = ''
            estimated_arr = ''
            churn_rate_used = ''
            
            if data_with_estimates and len(data_with_estimates) > 0:
                financial_estimates = data_with_estimates[0].get('financial_estimates', {})
                estimated_mrr = financial_estimates.get('estimated_mrr', '')
                estimated_arr = financial_estimates.get('estimated_arr', '')
                calculation_details = financial_estimates.get('calculation_details', {})
                churn_rate_used = calculation_details.get('churn_rate_used', '')
            
            writer.writerow([
                company.id,
                company.domain,
                company.company_name,
                company.status,
                company.created_at.strftime('%Y-%m-%d %H:%M:%S') if company.created_at else '',
                company.last_updated.strftime('%Y-%m-%d %H:%M:%S') if company.last_updated else '',
                category,
                category_rank,
                global_rank,
                site_name,
                title,
                monthly_visits,
                top_countries,
                traffic_sources,
                estimated_mrr,
                estimated_arr,
                churn_rate_used,
                str(company.apify_data)
            ])
        
        output.seek(0)
        csv_data = output.getvalue()
        output.close()
        
        response = Response(
            csv_data,
            mimetype='text/csv',
            headers={
                'Content-Disposition': 'attachment; filename=saas_companies.csv',
                'Content-Type': 'text/csv; charset=utf-8'
            }
        )
        
        return response
        
    except Exception as e:
        return jsonify({"error": "Failed to export CSV", "detail": str(e)}), 500

@app.route("/export/json", methods=["GET"])
def export_json():
    """Export all companies data as JSON file"""
    try:
        companies = SaasCompany.query.all()
        
        companies_data = []
        for company in companies:
            company_dict = company.to_dict()
            if company_dict.get('apify_data'):
                company_dict['apify_data'] = add_financial_estimates(company_dict['apify_data'].copy())
            companies_data.append(company_dict)
        
        response = Response(
            json.dumps(companies_data, indent=2, default=str),
            mimetype='application/json',
            headers={
                'Content-Disposition': 'attachment; filename=saas_companies.json',
                'Content-Type': 'application/json; charset=utf-8'
            }
        )
        
        return response
        
    except Exception as e:
        return jsonify({"error": "Failed to export JSON", "detail": str(e)}), 500

@app.route("/stats", methods=["GET"])
def get_stats():
    try:
        total_companies = SaasCompany.query.count()
        active_companies = SaasCompany.query.filter_by(status='active').count()
        
        recent_companies = SaasCompany.query.order_by(SaasCompany.created_at.desc().nullslast()).limit(20).all()
        
        return jsonify({
            "success": True,
            "stats": {
                "total_searches": total_companies,
                "active_companies": active_companies,
                "database_status": "Connected ✅",
                "benchmarks_used": SAAS_BENCHMARKS
            },
            "recent_searches": [
                {
                    "domain": company.domain,
                    "company_name": company.company_name,
                    "status": company.status,
                    "created_at": company.created_at.isoformat() if company.created_at else None
                }
                for company in recent_companies
            ]
        })
    except Exception as e:
        return jsonify({
            "success": True,
            "total_searches": 0,
            "database_status": "Error ❌",
            "error": str(e)
        })

@app.route("/trending", methods=["GET"])
def get_trending_companies():
    """Get trending SaaS companies from Reddit"""
    try:
        print("🔍 Fetching trending SaaS data from Reddit...")
        
        # Get data from Reddit only
        reddit_trending = get_reddit_trending_saas()
        
        # Format data for frontend trending tab
        formatted_posts = []
        for post in reddit_trending:
            # Extract potential company names from title
            title_words = post['title'].split()
            potential_companies = [word for word in title_words if word.isupper() or word[0].isupper()]
            
            formatted_posts.append({
                'id': f"reddit_{post['created_utc']}",
                'title': post['title'],
                'score': post['score'],
                'comments': post['num_comments'],
                'subreddit': post['subreddit'],
                'url': post['url'],
                'author': post['author'],
                'preview': post['selftext'],
                'relevance_score': post['relevance_score'],
                'potential_companies': potential_companies[:3],  # Top 3 potential company names
                'source': 'reddit',
                'timestamp': datetime.fromtimestamp(post['created_utc']).isoformat(),
                'engagement': post['score'] + (post['num_comments'] * 2)  # Weighted engagement score
            })
        
        # Return trending data optimized for frontend
        return jsonify({
            'success': True,
            'trending_posts': formatted_posts,
            'metadata': {
                'total_posts': len(formatted_posts),
                'sources': ['reddit'],
                'last_updated': datetime.now().isoformat(),
                'description': 'SaaS-relevant trending posts from Reddit'
            }
        })
        
    except Exception as e:
        print(f"❌ Error in trending endpoint: {e}")
        return jsonify({"error": f"Failed to fetch trending data: {str(e)}"}), 500

@app.route("/benchmarks", methods=["GET", "POST"])
def manage_benchmarks():
    """Get or update SaaS benchmarks used for calculations"""
    global SAAS_BENCHMARKS
    
    if request.method == "GET":
        return jsonify({
            "success": True,
            "benchmarks": SAAS_BENCHMARKS,
            "description": {
                "estimated_cvr": "Conversion rate (decimal, e.g., 0.02 = 2%)",
                "estimated_avg_price": "Average price per month in USD",
                "default_churn_rate": "Default monthly churn rate (decimal, e.g., 0.05 = 5%)"
            }
        })
    
    elif request.method == "POST":
        try:
            new_benchmarks = request.json
            
            required_keys = ['estimated_cvr', 'estimated_avg_price', 'default_churn_rate']
            for key in required_keys:
                if key not in new_benchmarks:
                    return jsonify({"error": f"Missing required field: {key}"}), 400
                
                try:
                    float(new_benchmarks[key])
                except (ValueError, TypeError):
                    return jsonify({"error": f"Invalid value for {key}, must be a number"}), 400
            
            SAAS_BENCHMARKS.update(new_benchmarks)
            
            return jsonify({
                "success": True,
                "message": "Benchmarks updated successfully",
                "updated_benchmarks": SAAS_BENCHMARKS
            })
            
        except Exception as e:
            return jsonify({"error": "Failed to update benchmarks", "detail": str(e)}), 500

@app.route("/", methods=["GET"])
def home():
    try:
        total_searches = SaasCompany.query.count()
        return jsonify({
            "title": "One Dashboard",
            "service": "SaaS Website Analyzer API",
            "description": "Extract SaaS information, pricing intelligence, and financial estimates from any website",
            "version": "2.0",
            "features": {
                "apify_analysis": "Traffic and SEO data via Apify",
                "ai_analysis": "AI-powered website and pricing analysis",
                "financial_estimates": "MRR/ARR calculations with benchmarks",
                "database_storage": "Persistent data storage with caching"
            },
            "endpoints": {
                "POST /analyze": {
                    "description": "Analyze a website (Apify, AI, or Combined)",
                    "payload": {
                        "website": "example.com",
                        "analysis_type": "apify|ai|combined",
                        "force_refresh": "boolean"
                    }
                },
                "GET /companies": "Get all analyzed companies",
                "GET /export/csv": "Export data as CSV",
                "GET /export/json": "Export data as JSON",
                "GET /stats": "Get API statistics",
                "GET /trending": "Get trending SaaS companies and topics",
                "GET /benchmarks": "Get current benchmarks",
                "POST /benchmarks": "Update benchmarks"
            },
            "total_searches_in_db": total_searches
        })
    except:
        return jsonify({
            "title": "One Dashboard",
            "service": "SaaS Website Analyzer API",
            "status": "Database initializing...",
            "message": "Use POST /analyze to start analyzing websites"
        })

@app.route("/health")
def health():
    return jsonify({
        "status": "healthy", 
        "openai_configured": bool(OPENAI_API_KEY),
        "apify_configured": bool(APIFY_TOKEN),
        "database_configured": bool(DATABASE_URL),
        "webhook_secret_exists": bool(STRIPE_WEBHOOK_SECRET),
        "webhook_secret": STRIPE_WEBHOOK_SECRET[:10] + "..." if STRIPE_WEBHOOK_SECRET else None,
        "timestamp": datetime.utcnow().isoformat()
    })

@app.route("/test_ai", methods=["GET", "POST", "OPTIONS"])
def test_ai():
    """Simple test endpoint to run a chat completion with a user-provided prompt using gpt-5-mini."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()

        if request.method == "GET":
            payload = {
                "prompt": request.args.get("prompt"),
                "system": request.args.get("system")
            }
        else:
            payload = request.get_json(silent=True) or {}

        user_prompt = (payload.get("prompt") or "").strip()
        system_prompt = (payload.get("system") or "You are a coding assistant.").strip()

        if not user_prompt:
            return jsonify({
                "success": False,
                "error": "Missing 'prompt' in request. Provide JSON {prompt: string} or ?prompt=..."
            }), 400

        try:
            res = get_openai_client().chat.completions.create(
                model="gpt-5-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ]
            )
            content = (res.choices[0].message.content or "").strip()
            return jsonify({
                "success": True,
                "model": "gpt-5-mini",
                "system": system_prompt,
                "prompt": user_prompt,
                "response": content
            })
        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e)
            }), 500

    except Exception as e:
        return jsonify({
            "success": False,
            "error": "Unexpected server error",
            "detail": str(e)
        }), 500

@app.route("/debug/activity", methods=["GET", "OPTIONS"])
def get_recent_activity():
    """Get recent activity for real-time debugging."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        # Get recent search history (last 10)
        recent_searches = UserSearchHistory.query\
            .order_by(UserSearchHistory.created_at.desc())\
            .limit(10)\
            .all()
        
        # Get recent sessions (last 5)
        recent_sessions = UserSession.query\
            .filter_by(is_active=True)\
            .order_by(UserSession.created_at.desc())\
            .limit(5)\
            .all()
        
        # Get recent bookmarks (last 5)
        recent_bookmarks = UserBookmark.query\
            .order_by(UserBookmark.created_at.desc())\
            .limit(5)\
            .all()
        
        return jsonify({
            "success": True,
            "timestamp": datetime.utcnow().isoformat(),
            "recent_searches": [
                {
                    "domain": search.domain,
                    "analysis_type": search.analysis_type,
                    "user_id": search.user_id,
                    "created_at": search.created_at.isoformat(),
                    "ip_address": search.ip_address
                } for search in recent_searches
            ],
            "recent_sessions": [
                {
                    "user_id": session.user_id,
                    "created_at": session.created_at.isoformat(),
                    "ip_address": session.ip_address,
                    "expires_at": session.expires_at.isoformat()
                } for session in recent_sessions
            ],
            "recent_bookmarks": [
                {
                    "user_id": bookmark.user_id,
                    "company_id": bookmark.company_id,
                    "created_at": bookmark.created_at.isoformat(),
                    "notes": bookmark.notes
                } for bookmark in recent_bookmarks
            ],
            "stats": {
                "total_searches": UserSearchHistory.query.count(),
                "active_sessions": UserSession.query.filter_by(is_active=True).count(),
                "total_bookmarks": UserBookmark.query.count(),
                "total_users": User.query.count()
            }
        })
        
    except Exception as e:
        return jsonify({
            "error": "Failed to get activity data",
            "detail": str(e)
        }), 500

# Initialize database tables
@app.before_request
def create_tables():
    if not hasattr(create_tables, 'done'):
        try:
            db.create_all()
            create_tables.done = True
        except Exception as e:
            print(f"Database initialization error: {e}")

# Temporary route to fix database schema
@app.route("/fix-db")
def fix_db():
    """Temporary route to fix database schema - remove after use"""
    try:
        import psycopg2
        from urllib.parse import urlparse
        
        database_url = os.getenv('DATABASE_URL')
        if not database_url:
            return "DATABASE_URL not found"
        
        parsed = urlparse(database_url)
        conn = psycopg2.connect(
            host=parsed.hostname,
            database=parsed.path[1:],
            user=parsed.username,
            password=parsed.password,
            port=parsed.port
        )
        
        cursor = conn.cursor()
        
        # Check if ai_analysis column exists
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'saas_companies' 
            AND column_name = 'ai_analysis'
        """)
        
        if cursor.fetchone():
            result = "ai_analysis column already exists"
        else:
            cursor.execute("ALTER TABLE saas_companies ADD COLUMN ai_analysis JSON")
            result = "ai_analysis column added successfully"
        
        conn.commit()
        cursor.close()
        conn.close()
        
        return f"Database fixed: {result}"
        
    except Exception as e:
        return f"Database fix error: {str(e)}"

# ======= Historical Data Management Functions =======
def create_apify_snapshot(company_id, apify_data):
    """
    Create a historical snapshot of Apify data for a company.
    
    Args:
        company_id (int): The company ID
        apify_data (list): The Apify data to snapshot
        
    Returns:
        ApifyDataSnapshot: The created snapshot
    """
    try:
        # Extract metrics for easier querying
        monthly_visits = {}
        if apify_data and isinstance(apify_data, list) and len(apify_data) > 0:
            data = apify_data[0]
            estimated_visits = data.get('EstimatedMonthlyVisits', {})
            if estimated_visits:
                monthly_visits = estimated_visits.copy()
        
        # Extract engagement metrics
        bounce_rate, pages_per_visit, time_on_site = extract_engagement_metrics(apify_data)
        engagement_metrics = {
            'bounce_rate': bounce_rate,
            'pages_per_visit': pages_per_visit,
            'time_on_site_seconds': time_on_site
        }
        
        # Extract churn rate
        churn_rate = extract_churn_rate(apify_data)
        
        # Mark all existing snapshots as not current
        ApifyDataSnapshot.query.filter_by(company_id=company_id, is_current=True).update({'is_current': False})
        
        # Create new snapshot
        snapshot = ApifyDataSnapshot(
            company_id=company_id,
            apify_data=apify_data,
            monthly_visits=monthly_visits,
            engagement_metrics=engagement_metrics,
            churn_rate=churn_rate,
            is_current=True
        )
        
        db.session.add(snapshot)
        db.session.commit()
        
        print(f"✅ Created Apify snapshot for company {company_id}")
        return snapshot
        
    except Exception as e:
        print(f"❌ Error creating Apify snapshot: {e}")
        db.session.rollback()
        return None

def merge_historical_apify_data(company_id, new_apify_data):
    """
    Merge new Apify data with existing historical data to preserve old data points.
    
    Args:
        company_id (int): The company ID
        new_apify_data (list): New Apify data to merge
        
    Returns:
        list: Merged Apify data with historical data preserved
    """
    try:
        # Get the current snapshot to preserve historical data
        current_snapshot = ApifyDataSnapshot.query.filter_by(
            company_id=company_id, 
            is_current=True
        ).first()
        
        if not current_snapshot or not current_snapshot.monthly_visits:
            # No historical data, just use new data
            return new_apify_data
        
        # Extract new monthly visits
        new_monthly_visits = {}
        if new_apify_data and isinstance(new_apify_data, list) and len(new_apify_data) > 0:
            new_data = new_apify_data[0]
            new_estimated_visits = new_data.get('EstimatedMonthlyVisits', {})
            if new_estimated_visits:
                new_monthly_visits = new_estimated_visits.copy()
        
        # Merge historical and new data
        merged_monthly_visits = current_snapshot.monthly_visits.copy()
        
        # Add new data points, but preserve historical data for dates not in new data
        for date, visits in new_monthly_visits.items():
            merged_monthly_visits[date] = visits
        
        # Create merged Apify data
        merged_apify_data = new_apify_data.copy()
        if merged_apify_data and isinstance(merged_apify_data, list) and len(merged_apify_data) > 0:
            merged_apify_data[0]['EstimatedMonthlyVisits'] = merged_monthly_visits
        
        print(f"✅ Merged historical data for company {company_id}")
        return merged_apify_data
        
    except Exception as e:
        print(f"❌ Error merging historical data: {e}")
        return new_apify_data

def get_enhanced_apify_data(company_id, include_historical=True):
    """
    Get Apify data with optional historical data enhancement.
    
    Args:
        company_id (int): The company ID
        include_historical (bool): Whether to include historical data
        
    Returns:
        dict: Enhanced Apify data with historical information
    """
    try:
        company = SaasCompany.query.get(company_id)
        if not company:
            return None
        
        result = {
            'current_data': company.apify_data,
            'has_historical_data': len(company.apify_snapshots) > 1
        }
        
        if include_historical and company.apify_snapshots:
            # Get historical data for the last 12 months
            historical_data = company.get_historical_data(months_back=12)
            if historical_data:
                result['historical_data'] = historical_data
                
                # Add summary statistics
                if historical_data.get('monthly_visits_evolution'):
                    visits_evolution = historical_data['monthly_visits_evolution']
                    result['historical_summary'] = {
                        'total_data_points': len(visits_evolution),
                        'date_range': {
                            'earliest': min(visits_evolution.keys()) if visits_evolution else None,
                            'latest': max(visits_evolution.keys()) if visits_evolution else None
                        }
                    }
        
        return result
        
    except Exception as e:
        print(f"❌ Error getting enhanced Apify data: {e}")
        return None

def cleanup_old_snapshots(company_id, keep_months=12):
    """
    Clean up old snapshots to prevent database bloat.
    
    Args:
        company_id (int): The company ID
        keep_months (int): Number of months of data to keep
    """
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=keep_months * 30)
        
        # Delete old snapshots but keep the current one
        old_snapshots = ApifyDataSnapshot.query.filter(
            ApifyDataSnapshot.company_id == company_id,
            ApifyDataSnapshot.snapshot_date < cutoff_date,
            ApifyDataSnapshot.is_current == False
        ).all()
        
        for snapshot in old_snapshots:
            db.session.delete(snapshot)
        
        db.session.commit()
        print(f"🧹 Cleaned up {len(old_snapshots)} old snapshots for company {company_id}")
        
    except Exception as e:
        print(f"❌ Error cleaning up old snapshots: {e}")
        db.session.rollback()

# ======= Facebook CAPI Endpoints =======
@app.route("/api/facebook/events", methods=["POST", "OPTIONS"])
def facebook_capi_events():
    """
    Facebook Conversions API endpoint to receive events from frontend
    and forward them to Facebook's CAPI
    """
    try:
        # Handle preflight requests
        if request.method == 'OPTIONS':
            response = make_response()
            response.headers['Access-Control-Allow-Origin'] = '*'
            response.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
            response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
            return response
        
        # Get request data
        data = request.get_json()
        if not data:
            return jsonify({
                "success": False,
                "error": "No JSON data provided"
            }), 400
        
        # Extract events and test code
        events = data.get('events', [])
        test_event_code = data.get('test_event_code', FACEBOOK_TEST_EVENT_CODE)
        
        # Validate events array
        if not events or not isinstance(events, list):
            return jsonify({
                "success": False,
                "error": "Invalid events format - must be an array"
            }), 400
        
        if len(events) == 0:
            return jsonify({
                "success": False,
                "error": "At least one event is required"
            }), 400
        
        # Validate and prepare each event
        prepared_events = []
        validation_errors = []
        
        for i, event in enumerate(events):
            # Validate event structure
            is_valid, error_message = validate_capi_event(event)
            if not is_valid:
                validation_errors.append(f"Event {i + 1}: {error_message}")
                continue
            
            # Prepare event for Facebook CAPI
            try:
                prepared_event = prepare_capi_event(event)
                prepared_events.append(prepared_event)
            except Exception as e:
                validation_errors.append(f"Event {i + 1}: Error preparing event - {str(e)}")
        
        # Return validation errors if any
        if validation_errors:
            return jsonify({
                "success": False,
                "error": "Event validation failed",
                "validation_errors": validation_errors
            }), 400
        
        if not prepared_events:
            return jsonify({
                "success": False,
                "error": "No valid events to process"
            }), 400
        
        # Log the request (for debugging)
        logger.info(f"📊 CAPI: Processing {len(prepared_events)} events")
        
        # Send events to Facebook CAPI
        try:
            # Send to Facebook CAPI (synchronous)
            capi_result = send_to_facebook_capi(prepared_events, test_event_code)
            
        except Exception as e:
            logger.error(f"❌ CAPI: Error sending to Facebook: {str(e)}")
            return jsonify({
                "success": False,
                "error": f"Failed to send events to Facebook: {str(e)}",
                "events_received": len(events),
                "events_processed": 0
            }), 500
        
        # Prepare response
        response_data = {
            "success": capi_result.get('success', False),
            "events_received": len(events),
            "events_processed": capi_result.get('events_processed', 0),
            "facebook_response": capi_result.get('facebook_response', {}),
            "message": "Events processed successfully" if capi_result.get('success') else "Failed to send events to Facebook"
        }
        
        # Add error details if failed
        if not capi_result.get('success'):
            response_data["error"] = capi_result.get('error', 'Unknown error')
            response_data["status_code"] = capi_result.get('status_code')
            response_data["facebook_error_details"] = capi_result.get('facebook_response', {})
        
        # Log success/failure
        if capi_result.get('success'):
            logger.info(f"✅ CAPI: Successfully sent {len(prepared_events)} events to Facebook")
        else:
            error_msg = capi_result.get('error', 'Unknown error')
            fb_response = capi_result.get('facebook_response', {})
            logger.warning(f"⚠️ CAPI: Failed to send events - {error_msg}")
            logger.warning(f"⚠️ CAPI: Facebook response - {fb_response}")
        
        return jsonify(response_data), 200 if capi_result.get('success') else 500
        
    except Exception as e:
        logger.error(f"❌ CAPI: Unexpected error in endpoint: {str(e)}")
        return jsonify({
            "success": False,
            "error": "Internal server error",
            "events_received": len(data.get('events', [])) if 'data' in locals() else 0,
            "events_processed": 0
        }), 500

@app.route("/api/facebook/test", methods=["GET", "OPTIONS"])
def facebook_capi_test():
    """
    Test endpoint to verify Facebook CAPI configuration
    """
    try:
        # Handle preflight requests
        if request.method == 'OPTIONS':
            response = make_response()
            response.headers['Access-Control-Allow-Origin'] = '*'
            response.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
            response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
            return response
        
        # Check configuration status
        config_status = {
            "pixel_id_configured": bool(FACEBOOK_PIXEL_ID),
            "access_token_configured": bool(FACEBOOK_ACCESS_TOKEN),
            "app_id_configured": bool(FACEBOOK_APP_ID),
            "test_event_code_configured": bool(FACEBOOK_TEST_EVENT_CODE),
            "endpoint_ready": bool(FACEBOOK_PIXEL_ID and FACEBOOK_ACCESS_TOKEN)
        }
        
        # Mask sensitive data for security
        masked_config = {
            "pixel_id": f"{FACEBOOK_PIXEL_ID[:4]}...{FACEBOOK_PIXEL_ID[-4:]}" if FACEBOOK_PIXEL_ID else None,
            "access_token": f"{'*' * 10}...{FACEBOOK_ACCESS_TOKEN[-4:]}" if FACEBOOK_ACCESS_TOKEN else None,
            "app_id": f"{FACEBOOK_APP_ID[:4]}...{FACEBOOK_APP_ID[-4:]}" if FACEBOOK_APP_ID else None,
            "test_event_code": f"{FACEBOOK_TEST_EVENT_CODE[:4]}..." if FACEBOOK_TEST_EVENT_CODE else None
        }
        
        return jsonify({
            "success": True,
            "message": "Facebook CAPI configuration status",
            "status": config_status,
            "configuration": masked_config,
            "endpoint_url": "/api/facebook/events",
            "supported_events": [
                'PageView', 'ViewContent', 'Search', 'AddToCart', 'AddToWishlist',
                'InitiateCheckout', 'AddPaymentInfo', 'Purchase', 'Lead',
                'CompleteRegistration', 'Contact', 'CustomizeProduct', 'Donate',
                'FindLocation', 'Schedule', 'StartTrial', 'SubmitApplication',
                'Subscribe'
            ]
        }), 200
        
    except Exception as e:
        logger.error(f"❌ CAPI Test: Error checking configuration: {str(e)}")
        return jsonify({
            "success": False,
            "error": "Failed to check CAPI configuration"
        }), 500

# ======= Historical Data Endpoints =======
@app.route("/api/company/<int:company_id>/historical", methods=["GET"])
@optional_auth
def get_company_historical_data(company_id):
    """
    Get historical Apify data for a company.
    
    Args:
        company_id (int): The company ID
        months_back (int, optional): Number of months to look back (default: 12)
        
    Returns:
        JSON: Historical data with monthly visits and engagement metrics evolution
    """
    try:
        months_back = request.args.get('months_back', 12, type=int)
        
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404
        
        historical_data = company.get_historical_data(months_back=months_back)
        
        if not historical_data:
            return jsonify({
                "success": True,
                "company_id": company_id,
                "domain": company.domain,
                "has_historical_data": False,
                "message": "No historical data available"
            })
        
        return jsonify({
            "success": True,
            "company_id": company_id,
            "domain": company.domain,
            "has_historical_data": True,
            "historical_data": historical_data,
            "months_back": months_back
        })
        
    except Exception as e:
        return jsonify({
            "error": "Failed to get historical data",
            "detail": str(e)
        }), 500

@app.route("/api/company/<int:company_id>/enhanced", methods=["GET"])
@optional_auth
def get_enhanced_company_data(company_id):
    """
    Get enhanced company data including current and historical information.
    
    Args:
        company_id (int): The company ID
        include_historical (bool, optional): Whether to include historical data (default: True)
        
    Returns:
        JSON: Enhanced company data with historical information
    """
    try:
        include_historical = request.args.get('include_historical', 'true').lower() == 'true'
        
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404
        
        # Get basic company data
        company_data = company.to_dict()
        
        # Get enhanced Apify data
        enhanced_apify_data = get_enhanced_apify_data(company_id, include_historical)
        
        # Combine data
        enhanced_data = {
            "success": True,
            "company": company_data,
            "apify_data": enhanced_apify_data
        }
        
        return jsonify(enhanced_data)
        
    except Exception as e:
        return jsonify({
            "error": "Failed to get enhanced company data",
            "detail": str(e)
        }), 500

@app.route("/api/company/<int:company_id>/snapshots", methods=["GET"])
@optional_auth
def get_company_snapshots(company_id):
    """
    Get all Apify data snapshots for a company.
    
    Args:
        company_id (int): The company ID
        
    Returns:
        JSON: List of all snapshots with metadata
    """
    try:
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404
        
        snapshots = ApifyDataSnapshot.query.filter_by(company_id=company_id)\
            .order_by(ApifyDataSnapshot.snapshot_date.desc())\
            .all()
        
        return jsonify({
            "success": True,
            "company_id": company_id,
            "domain": company.domain,
            "snapshots": [snapshot.to_dict() for snapshot in snapshots],
            "total_snapshots": len(snapshots)
        })
        
    except Exception as e:
        return jsonify({
            "error": "Failed to get snapshots",
            "detail": str(e)
        }), 500

@app.route("/api/company/<int:company_id>/cleanup", methods=["POST"])
@require_admin
def cleanup_company_snapshots(company_id):
    """
    Clean up old snapshots for a company (admin only).
    
    Args:
        company_id (int): The company ID
        keep_months (int, optional): Number of months to keep (default: 12)
        
    Returns:
        JSON: Cleanup results
    """
    try:
        keep_months = request.json.get('keep_months', 12) if request.json else 12
        
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404
        
        # Get count before cleanup
        before_count = ApifyDataSnapshot.query.filter_by(company_id=company_id).count()
        
        # Perform cleanup
        cleanup_old_snapshots(company_id, keep_months)
        
        # Get count after cleanup
        after_count = ApifyDataSnapshot.query.filter_by(company_id=company_id).count()
        
        return jsonify({
            "success": True,
            "company_id": company_id,
            "domain": company.domain,
            "cleanup_results": {
                "snapshots_before": before_count,
                "snapshots_after": after_count,
                "snapshots_removed": before_count - after_count,
                "keep_months": keep_months
            }
        })
        
    except Exception as e:
        return jsonify({
            "error": "Failed to cleanup snapshots",
            "detail": str(e)
        }), 500

# Modify existing company data endpoint to include historical information
@app.route("/api/company/<int:company_id>", methods=["GET"])
@optional_auth
def get_company_data(company_id):
    """
    Get company data with optional historical information.
    
    Args:
        company_id (int): The company ID
        include_historical (bool, optional): Whether to include historical data (default: False)
        
    Returns:
        JSON: Company data with optional historical information
    """
    try:
        include_historical = request.args.get('include_historical', 'false').lower() == 'true'
        
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404
        
        # Get basic company data
        company_data = company.to_dict()
        
        # Add historical information if requested
        if include_historical:
            historical_data = company.get_historical_data(months_back=12)
            if historical_data:
                company_data['historical_data'] = historical_data
        
        return jsonify({
            "success": True,
            "company": company_data
        })
        
    except Exception as e:
        return jsonify({
            "error": "Failed to get company data",
            "detail": str(e)
        }), 500

# ======= Exploration/Analytics Endpoints =======
@app.route("/api/explore/categories", methods=["GET"])
def get_categories():
    """Get all available business categories with company counts and MRR filtering."""
    try:
        # Get query parameters for MRR filtering
        mrr_tranche = request.args.get('mrr_tranche', 'all')  # Default: all companies
        
        # Define MRR tranches
        mrr_tranches = {
            '0-100k': (0, 100000),
            '100k-250k': (100000, 250000),
            '250k-500k': (250000, 500000),
            '500k-1m': (500000, 1000000),
            '1m-3m': (1000000, 3000000),
            '3m-10m': (3000000, 10000000),
            '10m+': (10000000, float('inf')),
            'all': None  # No filtering
        }
        
        if mrr_tranche not in mrr_tranches:
            return jsonify({
                "error": f"Invalid mrr_tranche. Valid options: {list(mrr_tranches.keys())}"
            }), 400
        
        # Get MRR range if filtering
        mrr_range = mrr_tranches[mrr_tranche]
        
        # Get all categories from our benchmarks
        categories = list(BUSINESS_CATEGORIES_BENCHMARKS.keys())
        categories = list(BUSINESS_CATEGORIES_BENCHMARKS.keys())
        
        # Helper function to get company MRR
        def get_company_mrr(company):
            """Extract MRR from company data"""
            try:
                if company.apify_data and len(company.apify_data) > 0:
                    financial_estimates = company.apify_data[0].get('financial_estimates', {})
                    if financial_estimates:
                        return financial_estimates.get('estimated_mrr', 0)
                return 0
            except:
                return 0
        
        # Helper function to check if company is in MRR range
        def is_company_in_mrr_range(company):
            """Check if company's MRR is within the specified range"""
            if mrr_range is None:  # 'all' tranche
                return True
            
            company_mrr = get_company_mrr(company)
            min_mrr, max_mrr = mrr_range
            return min_mrr <= company_mrr < max_mrr
        
        # Get company count for each category
        category_stats = []
        for category in categories:
            try:
                # Count companies that have this category (AI or Apify)
                # First, get all companies with AI analysis
                ai_companies = db.session.query(SaasCompany).filter(
                    SaasCompany.ai_analysis.isnot(None),
                    SaasCompany.status == 'active'
                ).all()
                
                # Count companies that match this category and MRR range
                count = 0
                for company in ai_companies:
                    # Skip if company is not in MRR range
                    if not is_company_in_mrr_range(company):
                        continue
                    
                    business_category = get_company_category(company)
                    
                    # Check if this company matches the category
                    if business_category == category:
                        count += 1
                
                category_stats.append({
                    "category": category,
                    "company_count": count,
                    "benchmark_cvr": BUSINESS_CATEGORIES_BENCHMARKS[category]["cvr"],
                    "benchmark_abv": BUSINESS_CATEGORIES_BENCHMARKS[category]["benchmark_abv"]
                })
            except Exception as category_error:
                print(f"❌ Error processing category {category}: {category_error}")
                # Add category with 0 count if there's an error
                category_stats.append({
                    "category": category,
                    "company_count": 0,
                    "benchmark_cvr": BUSINESS_CATEGORIES_BENCHMARKS[category]["cvr"],
                    "benchmark_abv": BUSINESS_CATEGORIES_BENCHMARKS[category]["benchmark_abv"]
                })
        
        # Get B2B/B2C statistics and group categories
        b2b_count = 0
        b2c_count = 0
        other_count = 0
        
        # Get all active companies
        all_companies = db.session.query(SaasCompany).filter(
            SaasCompany.status == 'active'
        ).all()
        
        for company in all_companies:
            # Skip if company is not in MRR range
            if not is_company_in_mrr_range(company):
                continue
                
            saas_type = getattr(company, 'saas_type', None)
            if saas_type == "B2B":
                b2b_count += 1
            elif saas_type == "B2C":
                b2c_count += 1
            else:
                other_count += 1
        
        # Group categories by B2B/B2C type
        b2b_categories = []
        b2c_categories = []
        other_categories = []
        
        # Track which categories we've already processed
        processed_categories = set()
        
        for category_stat in category_stats:
            category_name = category_stat["category"]
            processed_categories.add(category_name)
            
            if category_name in BUSINESS_CATEGORIES_BENCHMARKS:
                category_type = BUSINESS_CATEGORIES_BENCHMARKS[category_name].get("type", "Unknown")
                
                if category_type == "B2B":
                    b2b_categories.append(category_stat)
                elif category_type == "B2C":
                    b2c_categories.append(category_stat)
                else:
                    other_categories.append(category_stat)
            else:
                other_categories.append(category_stat)
        
        # Add Apify categories for companies that don't have AI analysis
        apify_categories = {}
        for company in all_companies:
            # Skip if company is not in MRR range
            if not is_company_in_mrr_range(company):
                continue
                
            saas_type = getattr(company, 'saas_type', None)
            
            # Only process companies that are in "other" category (Unknown saas_type)
            if saas_type == "Unknown" or saas_type is None:
                if company.apify_data and len(company.apify_data) > 0:
                    apify_category = company.apify_data[0].get("Category")
                    if apify_category and apify_category not in processed_categories:
                        if apify_category not in apify_categories:
                            apify_categories[apify_category] = 0
                        apify_categories[apify_category] += 1
        
        # Add Apify categories to other_categories
        for apify_category, count in apify_categories.items():
            other_categories.append({
                "category": apify_category,
                "company_count": count,
                "benchmark_cvr": 0,
                "benchmark_abv": 0,
                "source": "apify_only"
            })
        
        # Sort each group by company count (highest first)
        b2b_categories.sort(key=lambda x: x["company_count"], reverse=True)
        b2c_categories.sort(key=lambda x: x["company_count"], reverse=True)
        other_categories.sort(key=lambda x: x["company_count"], reverse=True)
        
        return jsonify({
            "success": True,
            "mrr_tranche": mrr_tranche,
            "mrr_range": mrr_range,
            "available_tranches": list(mrr_tranches.keys()),
            "b2b": {
                "summary": {
                    "total_companies": b2b_count,
                    "total_categories": len(b2b_categories)
                },
                "categories": b2b_categories
            },
            "b2c": {
                "summary": {
                    "total_companies": b2c_count,
                    "total_categories": len(b2c_categories)
                },
                "categories": b2c_categories
            },
            "other": {
                "summary": {
                    "total_companies": other_count,
                    "total_categories": len(other_categories)
                },
                "categories": other_categories
            },
            "overall_summary": {
                "total_companies": len(all_companies),
                "total_categories": len(categories),
                "filtered_companies": sum([b2b_count, b2c_count, other_count])
            }
        })
        
    except Exception as e:
        print(f"❌ Error getting categories: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Failed to get categories: {str(e)}"}), 500

@app.route("/api/explore/category-names", methods=["GET"])
def get_category_names():
    """Get just the category names for filtering dropdowns."""
    try:
        # Get all category names from our benchmarks
        category_names = list(BUSINESS_CATEGORIES_BENCHMARKS.keys())
        
        return jsonify({
            "success": True,
            "categories": category_names,
            "total_categories": len(category_names)
        })
        
    except Exception as e:
        print(f"❌ Error getting category names: {e}")
        return jsonify({"error": f"Failed to get category names: {str(e)}"}), 500

@app.route("/api/explore/category/<category_name>", methods=["GET"])
def get_companies_by_category(category_name):
    """Get all companies in a specific category with sorting and filtering."""
    try:
        # Get query parameters
        sort_by = request.args.get('sort_by', 'estimated_mrr')  # Default sort by MRR
        sort_order = request.args.get('sort_order', 'desc')  # Default descending
        limit = request.args.get('limit', type=int, default=50)  # Default 50 companies
        offset = request.args.get('offset', type=int, default=0)  # Default offset 0
        
        # Validate sort_by parameter
        valid_sort_fields = [
            'estimated_mrr', 'estimated_arr', 'very_estimated_mrr', 'very_estimated_arr',
            'bounce_rate', 'pages_per_visit', 'time_on_site', 'churn_rate',
            'monthly_visits', 'domain', 'company_name', 'last_updated'
        ]
        
        if sort_by not in valid_sort_fields:
            return jsonify({"error": f"Invalid sort_by field. Valid options: {valid_sort_fields}"}), 400
        
        # Validate sort_order
        if sort_order not in ['asc', 'desc']:
            return jsonify({"error": "sort_order must be 'asc' or 'desc'"}), 400
        
        # Get all companies and filter by category using the same logic as other endpoints
        all_companies = db.session.query(SaasCompany).filter(
            SaasCompany.status == 'active',
            SaasCompany.apify_data.isnot(None)
        ).all()
        
        # Filter companies by category using standardized category system
        companies = []
        for company in all_companies:
            business_category = get_company_category(company)
            
            # Check if this company matches the category
            if business_category == category_name:
                companies.append(company)
        
        if not companies:
            return jsonify({
                "success": True,
                "category": category_name,
                "companies": [],
                "total_count": 0,
                "sort_by": sort_by,
                "sort_order": sort_order
            })
        
        # Process companies and extract metrics
        companies_data = []
        for company in companies:
                company_data = {
                    "id": company.id,
                    "domain": company.domain,
                    "company_name": company.company_name,
                    "last_updated": company.last_updated.isoformat() if company.last_updated else None,
                    "business_category": category_name,
                    "has_apify_data": company.apify_data is not None,
                    "has_ai_analysis": company.ai_analysis is not None
                }
                
                # Extract Apify metrics if available
                if company.apify_data and len(company.apify_data) > 0:
                    apify_data = company.apify_data[0]
                    
                    # Get most recent monthly visits
                    monthly_visits = extract_monthly_visits_for_mrr(company.apify_data)
                    if monthly_visits:
                        company_data["monthly_visits"] = monthly_visits[0] if monthly_visits else 0
                    
                    # Extract engagement metrics from the Engagments field
                    if apify_data.get("Engagments"):
                        engagements = apify_data["Engagments"]
                        company_data["bounce_rate"] = float(engagements.get("BounceRate")) if engagements.get("BounceRate") else None
                        company_data["pages_per_visit"] = float(engagements.get("PagePerVisit")) if engagements.get("PagePerVisit") else None
                        company_data["time_on_site"] = float(engagements.get("TimeOnSite")) if engagements.get("TimeOnSite") else None
                    else:
                        company_data["bounce_rate"] = None
                        company_data["pages_per_visit"] = None
                        company_data["time_on_site"] = None
                    
                    company_data["churn_rate"] = apify_data.get("ChurnRate")
                    
                    # Calculate financial estimates
                    if monthly_visits:
                        mrr, arr, mean_type = calculate_mrr_arr(monthly_visits, company_data.get("churn_rate", 0.05))
                        company_data["estimated_mrr"] = mrr
                        company_data["estimated_arr"] = arr
                        
                        # Calculate very estimated MRR (basic benchmarks)
                        if monthly_visits[0] > 0:
                            basic_cvr = 0.05
                            basic_abv = 50.0
                            basic_churn = 0.05
                            very_estimated_mrr = (monthly_visits[0] * basic_cvr * basic_abv * (1 - (basic_churn / 2)))
                            company_data["very_estimated_mrr"] = round(very_estimated_mrr, 2)
                            company_data["very_estimated_arr"] = round(very_estimated_mrr * 12, 2)
                
                # Extract business category: AI category first, then Apify category as fallback
                business_category = None
                
                # Try AI category first
                business_category = get_company_category(company)
                
                # Extract AI analysis data if available
                if company.ai_analysis:
                    company_data["ai_analysis"] = {
                        "business_category": business_category,
                        "pricing_data": company.ai_analysis.get("pricing_data"),
                        "summary": company.ai_analysis.get("summary")
                    }
                
                companies_data.append(company_data)
        
        # Sort companies based on the specified field
        reverse_sort = sort_order == 'desc'
        
        # Handle different sort fields
        if sort_by in ['estimated_mrr', 'estimated_arr', 'very_estimated_mrr', 'very_estimated_arr', 'monthly_visits']:
            # Numeric fields - handle None values
            companies_data.sort(
                key=lambda x: (x.get(sort_by, 0) or 0), 
                reverse=reverse_sort
            )
        elif sort_by in ['bounce_rate', 'pages_per_visit', 'time_on_site', 'churn_rate']:
            # Float fields - handle None values
            companies_data.sort(
                key=lambda x: (x.get(sort_by, 0.0) or 0.0), 
                reverse=reverse_sort
            )
        elif sort_by in ['domain', 'company_name']:
            # String fields - handle None values
            companies_data.sort(
                key=lambda x: (x.get(sort_by, '') or ''), 
                reverse=reverse_sort
            )
        elif sort_by == 'last_updated':
            # Date field - handle None values
            companies_data.sort(
                key=lambda x: (x.get(sort_by, '1970-01-01') or '1970-01-01'), 
                reverse=reverse_sort
            )
        
                # Apply pagination
        total_count = len(companies_data)
        paginated_companies = companies_data[offset:offset + limit]
        
        return jsonify({
                "success": True,
                "category": category_name,
                "companies": paginated_companies,
                "total_count": total_count,
                "limit": limit,
                "offset": offset,
                "sort_by": sort_by,
                "sort_order": sort_order,
                "has_more": offset + limit < total_count,
                "benchmark": {
                    "cvr": BUSINESS_CATEGORIES_BENCHMARKS.get(category_name, {}).get("cvr"),
                    "abv": BUSINESS_CATEGORIES_BENCHMARKS.get(category_name, {}).get("benchmark_abv")
                }
            })
            
    except Exception as e:
        print(f"❌ Error getting companies by category: {e}")
        return jsonify({"error": "Failed to get companies by category"}), 500

@app.route("/api/explore/top-performers", methods=["GET"])
def get_top_performers():
    """Get top performing companies across all categories."""
    try:
        # Get query parameters
        metric = request.args.get('metric', 'estimated_mrr')  # Default metric
        limit = request.args.get('limit', type=int, default=20)  # Default 20 companies
        category = request.args.get('category')  # Optional category filter
        
        # Validate metric parameter
        valid_metrics = [
            'estimated_mrr', 'estimated_arr', 'very_estimated_mrr', 'very_estimated_arr',
            'monthly_visits', 'bounce_rate', 'pages_per_visit', 'time_on_site'
        ]
        
        if metric not in valid_metrics:
            return jsonify({"error": f"Invalid metric. Valid options: {valid_metrics}"}), 400
        
        with app.app_context():
            # Build query
            query = db.session.query(SaasCompany).filter(
                SaasCompany.status == 'active',
                SaasCompany.apify_data.isnot(None)
            )
            
            # Get all companies first, then filter by category if specified
            companies = query.all()
            
            # Filter by category if specified
            if category:
                filtered_companies = []
                for company in companies:
                    business_category = None
                    
                    # Try AI category first
                    business_category = get_company_category(company)
                    
                    # Check if this company matches the category
                    if business_category == category:
                        filtered_companies.append(company)
                
                companies = filtered_companies
            
            # Process companies and extract metrics
            companies_data = []
            for company in companies:
                company_data = {
                    "id": company.id,
                    "domain": company.domain,
                    "company_name": company.company_name,
                    "business_category": None
                }
                
                # Extract business category using standardized category system
                business_category = get_company_category(company)
                company_data["business_category"] = business_category
                
                # Extract Apify metrics
                if company.apify_data and len(company.apify_data) > 0:
                    apify_data = company.apify_data[0]
                    
                    # Get most recent monthly visits
                    monthly_visits = extract_monthly_visits_for_mrr(company.apify_data)
                    if monthly_visits:
                        company_data["monthly_visits"] = monthly_visits[0] if monthly_visits else 0
                    
                    # Extract engagement metrics from the Engagments field
                    if apify_data.get("Engagments"):
                        engagements = apify_data["Engagments"]
                        company_data["bounce_rate"] = float(engagements.get("BounceRate")) if engagements.get("BounceRate") else None
                        company_data["pages_per_visit"] = float(engagements.get("PagePerVisit")) if engagements.get("PagePerVisit") else None
                        company_data["time_on_site"] = float(engagements.get("TimeOnSite")) if engagements.get("TimeOnSite") else None
                    else:
                        company_data["bounce_rate"] = None
                        company_data["pages_per_visit"] = None
                        company_data["time_on_site"] = None
                    
                    company_data["churn_rate"] = apify_data.get("ChurnRate")
                    
                    # Calculate financial estimates
                    if monthly_visits:
                        mrr, arr, mean_type = calculate_mrr_arr(monthly_visits, company_data.get("churn_rate", 0.05))
                        company_data["estimated_mrr"] = mrr
                        company_data["estimated_arr"] = arr
                        
                        # Calculate very estimated MRR
                        if monthly_visits[0] > 0:
                            basic_cvr = 0.05
                            basic_abv = 50.0
                            basic_churn = 0.05
                            very_estimated_mrr = (monthly_visits[0] * basic_cvr * basic_abv * (1 - (basic_churn / 2)))
                            company_data["very_estimated_mrr"] = round(very_estimated_mrr, 2)
                            company_data["very_estimated_arr"] = round(very_estimated_mrr * 12, 2)
                
                # For bounce_rate, only include companies that have valid data (not None and not 0)
                # For other metrics, include all companies (None values will be sorted to the end)
                if metric == 'bounce_rate' and (company_data.get(metric) is None or company_data.get(metric) == 0):
                    continue  # Skip companies without bounce rate data or with 0 bounce rate
                
                companies_data.append(company_data)
            
            # Sort by the specified metric
            # Handle None values properly for different metric types
            def sort_key(company):
                value = company.get(metric)
                if value is None:
                    return float('inf') if metric == 'bounce_rate' else -1  # Put None values at the end
                return value
            
            # For bounce_rate, lower is better (ascending order)
            # For other metrics, higher is better (descending order)
            reverse_sort = metric != 'bounce_rate'
            companies_data.sort(key=sort_key, reverse=reverse_sort)
            
            # Take top N companies
            top_companies = companies_data[:limit]
            
            return jsonify({
                "success": True,
                "metric": metric,
                "category_filter": category,
                "companies": top_companies,
                "total_found": len(companies_data),
                "limit": limit
            })
            
    except Exception as e:
        print(f"❌ Error getting top performers: {e}")
        return jsonify({"error": "Failed to get top performers"}), 500

@app.route("/api/explore/metrics-summary", methods=["GET"])
def get_metrics_summary():
    """Get summary statistics for all metrics across all companies."""
    try:
        with app.app_context():
            # Get all active companies with Apify data
            companies = db.session.query(SaasCompany).filter(
                SaasCompany.status == 'active',
                SaasCompany.apify_data.isnot(None)
            ).all()
            
            # Initialize metrics collection
            metrics = {
                'estimated_mrr': [],
                'estimated_arr': [],
                'monthly_visits': [],
                'bounce_rate': [],
                'pages_per_visit': [],
                'time_on_site': [],
                'churn_rate': []
            }
            
            # Collect metrics from all companies
            for company in companies:
                if company.apify_data and len(company.apify_data) > 0:
                    apify_data = company.apify_data[0]
                    
                    # Get monthly visits
                    monthly_visits = extract_monthly_visits_for_mrr(company.apify_data)
                    if monthly_visits:
                        metrics['monthly_visits'].append(monthly_visits[0])
                        
                        # Calculate financial estimates
                        mrr, arr, mean_type = calculate_mrr_arr(monthly_visits, apify_data.get("ChurnRate", 0.05))
                        metrics['estimated_mrr'].append(mrr)
                        metrics['estimated_arr'].append(arr)
                    
                    # Collect engagement metrics from the Engagments field
                    if apify_data.get("Engagments"):
                        engagements = apify_data["Engagments"]
                        if engagements.get("BounceRate"):
                            metrics['bounce_rate'].append(float(engagements["BounceRate"]))
                        if engagements.get("PagePerVisit"):
                            metrics['pages_per_visit'].append(float(engagements["PagePerVisit"]))
                        if engagements.get("TimeOnSite"):
                            metrics['time_on_site'].append(float(engagements["TimeOnSite"]))
                    if apify_data.get("ChurnRate"):
                        metrics['churn_rate'].append(apify_data["ChurnRate"])
            
            # Calculate summary statistics
            summary = {}
            for metric_name, values in metrics.items():
                if values:
                    values = [v for v in values if v is not None and v > 0]
                    if values:
                        summary[metric_name] = {
                            'count': len(values),
                            'min': min(values),
                            'max': max(values),
                            'mean': sum(values) / len(values),
                            'median': sorted(values)[len(values) // 2]
                        }
            
            return jsonify({
                "success": True,
                "total_companies": len(companies),
                "metrics_summary": summary
            })
            
    except Exception as e:
        print(f"❌ Error getting metrics summary: {e}")
        return jsonify({"error": "Failed to get metrics summary"}), 500

@app.route("/admin/add-saas-types", methods=["POST"])
def add_saas_types_to_all_companies():
    """Add saas_type (B2B/B2C) to all companies that don't have it yet"""
    try:
        # Get all companies
        companies = SaasCompany.query.all()
        updated_count = 0
        skipped_count = 0
        
        for company in companies:
            # Check if company already has saas_type
            if hasattr(company, 'saas_type') and company.saas_type:
                skipped_count += 1
                continue
            
            # Try to determine saas_type from existing ai_analysis
            saas_type = None
            if company.ai_analysis:
                try:
                    # Extract category from ai_analysis
                    general_data = company.ai_analysis.get('general_data', {})
                    if general_data and general_data.get('categories'):
                        # Get the top category
                        categories = general_data['categories']
                        if categories and len(categories) > 0:
                            # Sort by certainty and get the top one
                            sorted_categories = sorted(categories, key=lambda x: x.get('certainty', 0), reverse=True)
                            top_category = sorted_categories[0]['category']
                            
                            # Look up the type from BUSINESS_CATEGORIES_BENCHMARKS
                            if top_category in BUSINESS_CATEGORIES_BENCHMARKS:
                                saas_type = BUSINESS_CATEGORIES_BENCHMARKS[top_category].get('type', 'Unknown')
                            else:
                                saas_type = 'Unknown'
                        else:
                            saas_type = 'Unknown'
                    else:
                        saas_type = 'Unknown'
                except Exception as e:
                    print(f"Error processing ai_analysis for {company.domain}: {e}")
                    saas_type = 'Unknown'
            else:
                saas_type = 'Unknown'
            
            # Update the company with saas_type
            company.saas_type = saas_type
            updated_count += 1
            
            print(f"Updated {company.domain}: {saas_type}")
        
        # Commit all changes
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Successfully added saas_type to {updated_count} companies, skipped {skipped_count} companies that already had saas_type",
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "total_companies": len(companies)
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            "error": "Failed to add saas_types to companies",
            "detail": str(e)
        }), 500

# ======= Econometrics & Prediction Endpoints =======
@app.route("/api/econometrics/predict-visits", methods=["POST", "OPTIONS"])
@optional_auth
def predict_monthly_visits():
    """
    Predict future monthly visits for a company based on historical data.
    
    Expected payload:
    {
        "company_id": 397,
        "months_ahead": 3,  # Optional, default 3
        "prediction_method": "linear"  # Optional: "linear", "exponential", "moving_average"
    }
    
    Returns:
    {
        "success": true,
        "company_id": 397,
        "domain": "example.com",
        "historical_data": [...],
        "predictions": [...],
        "model_info": {...},
        "confidence_interval": {...}
    }
    """
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        data = request.json
        company_id = data.get("company_id")
        months_ahead = data.get("months_ahead", 3)  # Default 3 months
        prediction_method = data.get("prediction_method", "linear")  # Default linear
        
        if not company_id:
            return jsonify({"error": "company_id is required"}), 400
        
        # Validate prediction method
        valid_methods = ["linear", "exponential", "moving_average", "seasonal_adjusted"]
        if prediction_method not in valid_methods:
            return jsonify({
                "error": f"Invalid prediction_method. Valid options: {valid_methods}"
            }), 400
        
        # Get company data
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404
        
        # Extract historical monthly visits
        if not company.apify_data or len(company.apify_data) == 0:
            return jsonify({
                "error": "No historical data available for this company"
            }), 400
        
        # Get chronological monthly visits (oldest first)
        monthly_visits = extract_monthly_visits_chronological(company.apify_data)
        
        if len(monthly_visits) < 2:
            return jsonify({
                "error": "Insufficient historical data. Need at least 2 months of data."
            }), 400
        
        # Prepare historical data with dates
        historical_data = []
        if company.apify_data and len(company.apify_data) > 0:
            estimated_visits = company.apify_data[0].get('EstimatedMonthlyVisits', {})
            if estimated_visits:
                # Convert to list of (date, visits) and sort chronologically
                visits_list = []
                for date, visits in estimated_visits.items():
                    try:
                        visits_list.append((date, int(float(str(visits).replace(',', '')))))
                    except (ValueError, TypeError):
                        continue
                
                visits_list.sort(key=lambda x: x[0])  # Sort by date
                
                for i, (date, visits) in enumerate(visits_list):
                    historical_data.append({
                        "month": i + 1,
                        "date": date,
                        "visits": visits,
                        "month_index": i
                    })
        
        if len(historical_data) < 2:
            return jsonify({
                "error": "Insufficient valid historical data points"
            }), 400
        
        # Generate predictions based on method
        predictions = []
        model_info = {}
        confidence_interval = {}
        
        if prediction_method == "linear":
            predictions, model_info, confidence_interval = predict_linear_trend(
                historical_data, months_ahead
            )
        elif prediction_method == "exponential":
            predictions, model_info, confidence_interval = predict_exponential_trend(
                historical_data, months_ahead
            )
        elif prediction_method == "moving_average":
            predictions, model_info, confidence_interval = predict_moving_average(
                historical_data, months_ahead
            )
        elif prediction_method == "seasonal_adjusted":
            predictions, model_info, confidence_interval = predict_seasonal_adjusted(
                historical_data, months_ahead
            )
        
        return jsonify({
            "success": True,
            "company_id": company_id,
            "domain": company.domain,
            "company_name": company.company_name,
            "historical_data": historical_data,
            "predictions": predictions,
            "model_info": model_info,
            "confidence_interval": confidence_interval,
            "prediction_method": prediction_method,
            "months_ahead": months_ahead,
            "data_points_used": len(historical_data),
            "last_updated": company.last_updated.isoformat() if company.last_updated else None
        })
        
    except Exception as e:
        print(f"❌ Error in predict_monthly_visits: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "error": "Failed to generate predictions",
            "detail": str(e)
        }), 500

def predict_linear_trend(historical_data, months_ahead):
    """
    Predict using linear regression trend.
    Best for steady growth/decline patterns.
    """
    try:
        # Extract visits and month indices
        visits = [d["visits"] for d in historical_data]
        months = [d["month_index"] for d in historical_data]
        
        # Simple linear regression: y = mx + b
        n = len(visits)
        sum_x = sum(months)
        sum_y = sum(visits)
        sum_xy = sum(x * y for x, y in zip(months, visits))
        sum_x2 = sum(x * x for x in months)
        
        # Calculate slope and intercept
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)
        intercept = (sum_y - slope * sum_x) / n
        
        # Generate predictions
        predictions = []
        for i in range(1, months_ahead + 1):
            next_month = max(months) + i
            predicted_visits = slope * next_month + intercept
            predictions.append({
                "month_ahead": i,
                "month_index": next_month,
                "predicted_visits": max(0, round(predicted_visits)),
                "growth_rate": slope if i == 1 else None
            })
        
        # Calculate R-squared for model quality
        y_mean = sum_y / n
        ss_tot = sum((y - y_mean) ** 2 for y in visits)
        ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(months, visits))
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        # Calculate confidence interval (simplified)
        std_error = (ss_res / (n - 2)) ** 0.5 if n > 2 else 0
        confidence_margin = 1.96 * std_error  # 95% confidence interval
        
        model_info = {
            "method": "linear_regression",
            "slope": slope,
            "intercept": intercept,
            "r_squared": r_squared,
            "trend_direction": "increasing" if slope > 0 else "decreasing" if slope < 0 else "stable",
            "growth_rate_per_month": slope,
            "model_quality": "good" if r_squared > 0.7 else "fair" if r_squared > 0.4 else "poor"
        }
        
        confidence_interval = {
            "margin": confidence_margin,
            "confidence_level": 0.95,
            "note": "Based on standard error of regression"
        }
        
        return predictions, model_info, confidence_interval
        
    except Exception as e:
        print(f"Error in linear prediction: {e}")
        return [], {}, {}

def predict_exponential_trend(historical_data, months_ahead):
    """
    Predict using exponential growth model.
    Best for accelerating growth patterns.
    """
    try:
        visits = [d["visits"] for d in historical_data]
        months = [d["month_index"] for d in historical_data]
        
        # Use log-linear regression: ln(y) = mx + b
        # This gives us exponential growth: y = e^(mx + b)
        log_visits = [math.log(v) if v > 0 else 0 for v in visits]
        
        n = len(log_visits)
        sum_x = sum(months)
        sum_y = sum(log_visits)
        sum_xy = sum(x * y for x, y in zip(months, log_visits))
        sum_x2 = sum(x * x for x in months)
        
        # Calculate slope and intercept for log-linear model
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)
        intercept = (sum_y - slope * sum_x) / n
        
        # Generate predictions
        predictions = []
        for i in range(1, months_ahead + 1):
            next_month = max(months) + i
            log_predicted = slope * next_month + intercept
            predicted_visits = math.exp(log_predicted)
            predictions.append({
                "month_ahead": i,
                "month_index": next_month,
                "predicted_visits": max(0, round(predicted_visits)),
                "growth_rate": slope if i == 1 else None
            })
        
        # Calculate compound monthly growth rate
        if len(visits) >= 2:
            cmgr = (visits[-1] / visits[0]) ** (1 / (len(visits) - 1)) - 1
        else:
            cmgr = 0
        
        model_info = {
            "method": "exponential_growth",
            "growth_rate": slope,
            "compound_monthly_growth_rate": cmgr,
            "trend_direction": "accelerating" if slope > 0 else "decelerating" if slope < 0 else "stable",
            "note": "Assumes exponential growth pattern"
        }
        
        confidence_interval = {
            "confidence_level": 0.90,
            "note": "Exponential models have higher uncertainty"
        }
        
        return predictions, model_info, confidence_interval
        
    except Exception as e:
        print(f"Error in exponential prediction: {e}")
        return [], {}, {}

def predict_moving_average(historical_data, months_ahead):
    """
    Predict using moving average with trend adjustment.
    Best for stable patterns with some trend.
    """
    try:
        visits = [d["visits"] for d in historical_data]
        
        if len(visits) < 2:
            return [], {}, {}
        
        # Calculate simple moving average
        ma_period = min(3, len(visits))  # Use 3 months or all available data
        moving_avg = sum(visits[-ma_period:]) / ma_period
        
        # Calculate trend (simple difference between last two points)
        trend = visits[-1] - visits[-2] if len(visits) >= 2 else 0
        
        # Generate predictions
        predictions = []
        for i in range(1, months_ahead + 1):
            predicted_visits = moving_avg + (trend * i)
            predictions.append({
                "month_ahead": i,
                "predicted_visits": max(0, round(predicted_visits)),
                "trend_adjustment": trend * i
            })
        
        # Calculate volatility
        if len(visits) >= 2:
            volatility = sum(abs(visits[i] - visits[i-1]) for i in range(1, len(visits))) / (len(visits) - 1)
        else:
            volatility = 0
        
        model_info = {
            "method": "moving_average",
            "moving_average_period": ma_period,
            "trend": trend,
            "volatility": volatility,
            "trend_direction": "increasing" if trend > 0 else "decreasing" if trend < 0 else "stable",
            "note": "Based on recent average with trend adjustment"
        }
        
        confidence_interval = {
            "margin": volatility * 1.5,  # Use volatility as confidence margin
            "confidence_level": 0.85,
            "note": "Based on historical volatility"
        }
        
        return predictions, model_info, confidence_interval
        
    except Exception as e:
        print(f"Error in moving average prediction: {e}")
        return [], {}, {}

def predict_seasonal_adjusted(historical_data, months_ahead):
    """
    Predict using seasonal adjustment (simplified).
    Best for data with potential seasonal patterns.
    """
    try:
        visits = [d["visits"] for d in historical_data]
        
        if len(visits) < 3:
            # Fall back to simple average if insufficient data
            avg_visits = sum(visits) / len(visits)
            predictions = []
            for i in range(1, months_ahead + 1):
                predictions.append({
                    "month_ahead": i,
                    "predicted_visits": max(0, round(avg_visits)),
                    "note": "Insufficient data for seasonal analysis"
                })
            
            model_info = {
                "method": "seasonal_adjusted",
                "note": "Fell back to simple average due to insufficient data",
                "data_points": len(visits)
            }
            
            confidence_interval = {
                "confidence_level": 0.70,
                "note": "Low confidence due to limited data"
            }
            
            return predictions, model_info, confidence_interval
        
        # Calculate trend using linear regression
        months = [d["month_index"] for d in historical_data]
        n = len(visits)
        sum_x = sum(months)
        sum_y = sum(visits)
        sum_xy = sum(x * y for x, y in zip(months, visits))
        sum_x2 = sum(x * x for x in months)
        
        slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)
        intercept = (sum_y - slope * sum_x) / n
        
        # Calculate seasonal factors (simplified - using month-over-month ratios)
        seasonal_factors = []
        for i in range(1, len(visits)):
            if visits[i-1] > 0:
                factor = visits[i] / visits[i-1]
                seasonal_factors.append(factor)
        
        # Use average seasonal factor if available
        avg_seasonal_factor = sum(seasonal_factors) / len(seasonal_factors) if seasonal_factors else 1.0
        
        # Generate predictions with seasonal adjustment
        predictions = []
        for i in range(1, months_ahead + 1):
            next_month = max(months) + i
            base_prediction = slope * next_month + intercept
            
            # Apply seasonal adjustment (simplified)
            seasonal_adjustment = avg_seasonal_factor ** i
            predicted_visits = base_prediction * seasonal_adjustment
            
            predictions.append({
                "month_ahead": i,
                "month_index": next_month,
                "predicted_visits": max(0, round(predicted_visits)),
                "seasonal_adjustment": seasonal_adjustment,
                "base_prediction": base_prediction
            })
        
        model_info = {
            "method": "seasonal_adjusted",
            "trend_slope": slope,
            "avg_seasonal_factor": avg_seasonal_factor,
            "seasonal_factors_used": len(seasonal_factors),
            "trend_direction": "increasing" if slope > 0 else "decreasing" if slope < 0 else "stable",
            "note": "Combines trend with seasonal patterns"
        }
        
        confidence_interval = {
            "confidence_level": 0.80,
            "note": "Seasonal models have moderate uncertainty"
        }
        
        return predictions, model_info, confidence_interval
        
    except Exception as e:
        print(f"Error in seasonal prediction: {e}")
        return [], {}, {}

@app.route("/api/econometrics/compare-methods", methods=["POST", "OPTIONS"])
@optional_auth
def compare_prediction_methods():
    """
    Compare different prediction methods for a company.
    
    Expected payload:
    {
        "company_id": 397,
        "months_ahead": 3
    }
    """
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        data = request.json
        company_id = data.get("company_id")
        months_ahead = data.get("months_ahead", 3)
        
        if not company_id:
            return jsonify({"error": "company_id is required"}), 400
        
        # Get company data
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({"error": "Company not found"}), 404
        
        # Extract historical data
        if not company.apify_data or len(company.apify_data) == 0:
            return jsonify({"error": "No historical data available"}), 400
        
        monthly_visits = extract_monthly_visits_chronological(company.apify_data)
        
        if len(monthly_visits) < 2:
            return jsonify({"error": "Insufficient historical data"}), 400
        
        # Prepare historical data
        historical_data = []
        if company.apify_data and len(company.apify_data) > 0:
            estimated_visits = company.apify_data[0].get('EstimatedMonthlyVisits', {})
            if estimated_visits:
                visits_list = []
                for date, visits in estimated_visits.items():
                    try:
                        visits_list.append((date, int(float(str(visits).replace(',', '')))))
                    except (ValueError, TypeError):
                        continue
                
                visits_list.sort(key=lambda x: x[0])
                
                for i, (date, visits) in enumerate(visits_list):
                    historical_data.append({
                        "month": i + 1,
                        "date": date,
                        "visits": visits,
                        "month_index": i
                    })
        
        # Test all prediction methods
        methods = ["linear", "exponential", "moving_average", "seasonal_adjusted"]
        comparison = {}
        
        for method in methods:
            try:
                predictions, model_info, confidence_interval = globals()[f"predict_{method.replace('_', '_')}"](historical_data, months_ahead)
                comparison[method] = {
                    "predictions": predictions,
                    "model_info": model_info,
                    "confidence_interval": confidence_interval
                }
            except Exception as e:
                comparison[method] = {
                    "error": str(e),
                    "predictions": [],
                    "model_info": {},
                    "confidence_interval": {}
                }
        
        # Calculate summary statistics
        summary = {
            "total_methods": len(methods),
            "successful_methods": len([m for m in comparison.values() if "error" not in m]),
            "recommended_method": None,
            "method_comparison": {}
        }
        
        # Find recommended method based on model quality
        best_method = None
        best_quality = 0
        
        for method, result in comparison.items():
            if "error" not in result and result["model_info"]:
                quality_score = 0
                model_info = result["model_info"]
                
                # Score based on R-squared for linear, or other quality indicators
                if method == "linear" and "r_squared" in model_info:
                    quality_score = model_info["r_squared"]
                elif method == "exponential" and "growth_rate" in model_info:
                    quality_score = abs(model_info["growth_rate"])  # Higher growth = better fit
                elif method == "moving_average":
                    quality_score = 0.5  # Default score for moving average
                elif method == "seasonal_adjusted":
                    quality_score = 0.6  # Default score for seasonal
                
                if quality_score > best_quality:
                    best_quality = quality_score
                    best_method = method
        
        summary["recommended_method"] = best_method
        summary["best_quality_score"] = best_quality
        
        return jsonify({
            "success": True,
            "company_id": company_id,
            "domain": company.domain,
            "company_name": company.company_name,
            "historical_data": historical_data,
            "comparison": comparison,
            "summary": summary,
            "months_ahead": months_ahead,
            "data_points_used": len(historical_data)
        })
        
    except Exception as e:
        print(f"❌ Error in compare_prediction_methods: {e}")
        return jsonify({
            "error": "Failed to compare prediction methods",
            "detail": str(e)
        }), 500

# ======= Company Filtering Endpoints =======
@app.route("/api/companies", methods=["GET"])
def get_filtered_companies():
    """
    Get companies with flexible filtering system.
    
    Query Parameters:
    - business_model (optional): B2B, B2C, or "Unknown"
    - category (optional): Specific business category
    - mrr_min (optional): Minimum MRR value
    - mrr_max (optional): Maximum MRR value
    - mrr_tranche (optional): Predefined MRR range (overrides mrr_min/mrr_max)
    - sort_by (optional): Field to sort by (default: estimated_mrr)
    - sort_order (optional): asc or desc (default: desc)
    - limit (optional): Number of results (default: 50, max: 200)
    - offset (optional): Pagination offset (default: 0)
    
    Examples:
    - GET /api/companies?business_model=B2B
    - GET /api/companies?business_model=B2B&category=Project Management Software
    - GET /api/companies?business_model=B2B&mrr_min=0&mrr_max=100000
    - GET /api/companies?mrr_tranche=1m-3m
    - GET /api/companies?business_model=B2B&category=SaaS&mrr_tranche=500k-1m
    """
    try:
        # Get query parameters
        business_model = request.args.get('business_model')
        category = request.args.get('category')
        mrr_min = request.args.get('mrr_min', type=float)
        mrr_max = request.args.get('mrr_max', type=float)
        mrr_tranche = request.args.get('mrr_tranche')
        sort_by = request.args.get('sort_by', 'estimated_mrr')
        sort_order = request.args.get('sort_order', 'desc')
        limit = min(request.args.get('limit', type=int, default=100), 200)  # Max 200
        offset = request.args.get('offset', type=int, default=0)
        
        # Validate sort_by parameter
        valid_sort_fields = [
            'estimated_mrr', 'estimated_arr', 'very_estimated_mrr', 'very_estimated_arr',
            'bounce_rate', 'pages_per_visit', 'time_on_site', 'churn_rate',
            'monthly_visits', 'domain', 'company_name', 'last_updated', 'created_at'
        ]
        
        if sort_by not in valid_sort_fields:
            return jsonify({
                "error": f"Invalid sort_by field. Valid options: {valid_sort_fields}"
            }), 400
        
        # Validate sort_order
        if sort_order not in ['asc', 'desc']:
            return jsonify({"error": "sort_order must be 'asc' or 'desc'"}), 400
        
        # Validate business_model
        valid_business_models = ['B2B', 'B2C', 'Unknown']
        if business_model and business_model not in valid_business_models:
            return jsonify({
                "error": f"Invalid business_model. Valid options: {valid_business_models}"
            }), 400
        
        # Handle MRR tranche if provided
        if mrr_tranche:
            mrr_tranches = {
                '0-100k': (0, 100000),
                '100k-250k': (100000, 250000),
                '250k-500k': (250000, 500000),
                '500k-1m': (500000, 1000000),
                '1m-3m': (1000000, 3000000),
                '3m-10m': (3000000, 10000000),
                '10m+': (10000000, float('inf'))
            }
            
            if mrr_tranche not in mrr_tranches:
                return jsonify({
                    "error": f"Invalid mrr_tranche. Valid options: {list(mrr_tranches.keys())}"
                }), 400
            
            # Override mrr_min and mrr_max with tranche values
            mrr_min, mrr_max = mrr_tranches[mrr_tranche]
        
        # Get all active companies
        query = db.session.query(SaasCompany).filter(SaasCompany.status == 'active')
        
        # Apply business model filter
        if business_model:
            # We'll handle business model filtering in Python to check standardized_category
            pass  # Will handle this in the Python filtering below
        
        # Apply category filter
        if category:
            # We need to filter by category in the AI analysis or Apify data
            # This is more complex as we need to check the actual data
            pass  # Will handle this in the Python filtering below
        
        # Get companies from database
        companies = query.all()
        
        # Apply Python-level filtering for complex filters
        filtered_companies = []
        
        for company in companies:
            # Apply business model filter (if specified)
            if business_model:
                # Extract saas_type from standardized category data or analysis data
                company_saas_type = None

                # First try to get saas_type from standardized category
                if company.standardized_category:
                    try:
                        # Parse standardized category if it's JSON
                        if isinstance(company.standardized_category, str):
                            import json
                            if company.standardized_category.startswith('"') and company.standardized_category.endswith('"'):
                                category_name = company.standardized_category[1:-1]
                            else:
                                category_name = company.standardized_category

                            # Get saas_type from BUSINESS_CATEGORIES_BENCHMARKS
                            if category_name in BUSINESS_CATEGORIES_BENCHMARKS:
                                company_saas_type = BUSINESS_CATEGORIES_BENCHMARKS[category_name].get("type", "Unknown")
                    except:
                        pass

                # If not found in standardized category, try to extract from AI analysis
                if not company_saas_type and company.ai_analysis:
                    company_saas_type = extract_saas_type(company.ai_analysis, "ai")

                # Fall back to main saas_type field if still not found
                if not company_saas_type or company_saas_type == "Unknown":
                    company_saas_type = company.saas_type

                # Skip if business model doesn't match
                if company_saas_type != business_model:
                    continue
            
            # Apply category filter (if specified)
            if category:
                # Extract category from standardized data or analysis data
                company_category = None

                # First try to get category from standardized category
                if company.standardized_category:
                    try:
                        if isinstance(company.standardized_category, str):
                            if company.standardized_category.startswith('"') and company.standardized_category.endswith('"'):
                                company_category = company.standardized_category[1:-1]
                            else:
                                company_category = company.standardized_category
                    except:
                        pass

                # If not found in standardized category, try to extract from AI analysis
                if not company_category and company.ai_analysis:
                    category_info = extract_standardized_category(company.ai_analysis, "ai")
                    if category_info and isinstance(category_info, dict):
                        company_category = category_info.get("name")

                # Fall back to old method if still not found
                if not company_category:
                    company_category = get_company_category(company)

                # Skip if category doesn't match
                if company_category != category:
                    continue
            
            # Apply MRR filter
            if mrr_min is not None or mrr_max is not None:
                company_mrr = 0
                
                # Extract MRR from company data
                if company.apify_data and len(company.apify_data) > 0:
                    financial_estimates = company.apify_data[0].get('financial_estimates', {})
                    if financial_estimates:
                        company_mrr = financial_estimates.get('estimated_mrr', 0)
                
                # Apply MRR range filter
                if mrr_min is not None and company_mrr < mrr_min:
                    continue
                if mrr_max is not None and company_mrr >= mrr_max:
                    continue
            
            filtered_companies.append(company)
        
        # Sort companies
        reverse_sort = sort_order == 'desc'
        
        if sort_by == 'estimated_mrr':
            filtered_companies.sort(
                key=lambda c: get_company_mrr(c) if get_company_mrr(c) else 0,
                reverse=reverse_sort
            )
        elif sort_by == 'estimated_arr':
            filtered_companies.sort(
                key=lambda c: get_company_arr(c) if get_company_arr(c) else 0,
                reverse=reverse_sort
            )
        elif sort_by == 'monthly_visits':
            filtered_companies.sort(
                key=lambda c: get_company_monthly_visits(c) if get_company_monthly_visits(c) else 0,
                reverse=reverse_sort
            )
        elif sort_by == 'domain':
            filtered_companies.sort(
                key=lambda c: c.domain.lower() if c.domain else '',
                reverse=reverse_sort
            )
        elif sort_by == 'company_name':
            filtered_companies.sort(
                key=lambda c: c.company_name.lower() if c.company_name else '',
                reverse=reverse_sort
            )
        elif sort_by == 'last_updated':
            filtered_companies.sort(
                key=lambda c: c.last_updated if c.last_updated else datetime.min,
                reverse=reverse_sort
            )
        elif sort_by == 'created_at':
            filtered_companies.sort(
                key=lambda c: c.created_at if c.created_at else datetime.min,
                reverse=reverse_sort
            )
        
        # Apply pagination
        total_count = len(filtered_companies)
        paginated_companies = filtered_companies[offset:offset + limit]
        
        # Convert to dictionary format
        companies_data = []
        for company in paginated_companies:
            company_data = company.to_dict()
            
            # Add additional data
            company_data['estimated_mrr'] = get_company_mrr(company)
            company_data['estimated_arr'] = get_company_arr(company)
            company_data['monthly_visits'] = get_company_monthly_visits(company)
            
            # Extract both category and saas_type from the same source for consistency
            category_info = None
            saas_type = None

            # First try to get complete category info from standardized category
            if company.standardized_category:
                try:
                    if isinstance(company.standardized_category, str):
                        if company.standardized_category.startswith('"') and company.standardized_category.endswith('"'):
                            category_name = company.standardized_category[1:-1]
                        else:
                            category_name = company.standardized_category

                        # Create category info object like the analyze endpoint
                        category_info = {
                            "name": category_name,
                            "source": "standardized",
                            "saas_type": "Unknown"
                        }

                        # Get saas_type from BUSINESS_CATEGORIES_BENCHMARKS
                        if category_name in BUSINESS_CATEGORIES_BENCHMARKS:
                            category_info["saas_type"] = BUSINESS_CATEGORIES_BENCHMARKS[category_name].get("type", "Unknown")
                except:
                    pass

            # If not found in standardized category, try to extract from AI analysis
            if not category_info and company.ai_analysis:
                category_info = extract_standardized_category(company.ai_analysis, "ai")
                if category_info and isinstance(category_info, dict):
                    saas_type = extract_saas_type(company.ai_analysis, "ai")

            # Fall back to old method if still not found
            if not category_info:
                category_name = get_company_category(company)
                category_info = {
                    "name": category_name,
                    "source": "legacy",
                    "saas_type": company.saas_type or "Unknown"
                }

            # Add to company data
            company_data['business_category'] = category_info.get("name", "Unknown")
            company_data['category'] = category_info
            company_data['saas_type'] = category_info.get("saas_type", company.saas_type or "Unknown")
            
            companies_data.append(company_data)
        
        return jsonify({
            "success": True,
            "companies": companies_data,
            "pagination": {
                "total_count": total_count,
                "limit": limit,
                "offset": offset,
                "has_more": offset + limit < total_count
            },
            "filters_applied": {
                "business_model": business_model,
                "category": category,
                "mrr_min": mrr_min,
                "mrr_max": mrr_max,
                "mrr_tranche": mrr_tranche
            },
            "sorting": {
                "sort_by": sort_by,
                "sort_order": sort_order
            }
        })
        
    except Exception as e:
        print(f"❌ Error in get_filtered_companies: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "error": "Failed to get filtered companies",
            "detail": str(e)
        }), 500

@app.route("/api/companies/categories", methods=["GET"])
def get_available_categories():
    """
    Get available categories for filtering, optionally filtered by business model.
    
    Query Parameters:
    - business_model (optional): B2B, B2C, or "Unknown"
    
    Returns categories available for the specified business model (or all if not specified).
    """
    try:
        business_model = request.args.get('business_model')
        
        # Validate business_model
        valid_business_models = ['B2B', 'B2C', 'Unknown']
        if business_model and business_model not in valid_business_models:
            return jsonify({
                "error": f"Invalid business_model. Valid options: {valid_business_models}"
            }), 400
        
        # Get all active companies
        query = db.session.query(SaasCompany).filter(SaasCompany.status == 'active')
        
        # Apply business model filter if specified
        if business_model:
            query = query.filter(SaasCompany.saas_type == business_model)
        
        companies = query.all()
        
        # Extract categories from companies
        categories = {}
        
        for company in companies:
            # Use standardized category if available, otherwise fall back to old method
            if company.standardized_category:
                company_category = company.standardized_category[1:-1] if company.standardized_category.startswith('"') and company.standardized_category.endswith('"') else company.standardized_category
            else:
                company_category = get_company_category(company)
            
            if company_category:
                if company_category not in categories:
                    categories[company_category] = {
                        "category": company_category,
                        "company_count": 0,
                        "business_models": set()
                    }
                
                categories[company_category]["company_count"] += 1
                categories[company_category]["business_models"].add(
                    getattr(company, 'saas_type', 'Unknown')
                )
        
        # Convert sets to lists for JSON serialization
        categories_list = []
        for category_data in categories.values():
            category_data["business_models"] = list(category_data["business_models"])
            categories_list.append(category_data)
        
        # Sort by company count (highest first)
        categories_list.sort(key=lambda x: x["company_count"], reverse=True)
        
        return jsonify({
            "success": True,
            "business_model": business_model,
            "total_categories": len(categories_list),
            "categories": categories_list
        })
        
    except Exception as e:
        print(f"❌ Error in get_available_categories: {e}")
        return jsonify({
            "error": "Failed to get available categories",
            "detail": str(e)
        }), 500

# Helper functions for company data extraction
def get_company_mrr(company):
    """Extract MRR from company data"""
    try:
        if company.apify_data and len(company.apify_data) > 0:
            financial_estimates = company.apify_data[0].get('financial_estimates', {})
            if financial_estimates:
                return financial_estimates.get('estimated_mrr', 0)
        return 0
    except:
        return 0

def get_company_arr(company):
    """Extract ARR from company data"""
    try:
        if company.apify_data and len(company.apify_data) > 0:
            financial_estimates = company.apify_data[0].get('financial_estimates', {})
            if financial_estimates:
                return financial_estimates.get('estimated_arr', 0)
        return 0
    except:
        return 0

def get_company_monthly_visits(company):
    """Extract monthly visits from company data"""
    try:
        if company.apify_data and len(company.apify_data) > 0:
            estimated_visits = company.apify_data[0].get('EstimatedMonthlyVisits', {})
            if estimated_visits:
                # Get the most recent month's visits
                visits_list = []
                for date, visits in estimated_visits.items():
                    try:
                        visits_list.append((date, int(float(str(visits).replace(',', '')))))
                    except (ValueError, TypeError):
                        continue
                
                if visits_list:
                    visits_list.sort(key=lambda x: x[0], reverse=True)  # Sort by date, newest first
                    return visits_list[0][1]  # Return most recent visits
        return 0
    except:
        return 0

def get_company_category(company):
    """Extract business category from company data using standardized category system"""
    try:
        # First, check if we have a standardized category
        if company.standardized_category:
            return company.standardized_category[1:-1] if company.standardized_category.startswith('"') and company.standardized_category.endswith('"') else company.standardized_category
        
        # Fallback to old logic for companies that haven't been migrated yet
        if company.ai_analysis and company.ai_analysis.get("general_data") and company.ai_analysis["general_data"].get("categories"):
            categories_list = company.ai_analysis["general_data"]["categories"]
            if categories_list:
                # Sort by certainty and get the highest
                categories_list.sort(key=lambda x: x.get("certainty", 0), reverse=True)
                return categories_list[0].get("category")
        elif company.ai_analysis:
            return company.ai_analysis.get("business_category")
        
        # Fallback to Apify category
        if company.apify_data and len(company.apify_data) > 0:
            return company.apify_data[0].get("Category")
        
        return None
    except:
        return None

# ======= Token Management Endpoints =======
@app.route("/tokens/status", methods=["GET", "OPTIONS"])
def get_token_status():
    """Get current user's token status."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual GET request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    g.current_user = user
    
    try:
        current_user = g.current_user
        success, result = check_user_tokens(current_user.id)
        
        if not success:
            return jsonify({"error": result}), 404
        
        # Add subscription information
        subscription_info = {
            "subscription_status": current_user.subscription_status,
            "subscription_id": current_user.subscription_id,
            "subscription_end_date": current_user.subscription_end_date.isoformat() if current_user.subscription_end_date else None,
            "stripe_customer_id": current_user.stripe_customer_id
        }
        
        # Check if user has active subscription
        has_active_subscription = (
            current_user.subscription_status == 'active' and 
            current_user.subscription_end_date and 
            current_user.subscription_end_date > datetime.utcnow()
        )
        
        # Determine plan type
        if has_active_subscription:
            plan_type = "subscription"
            plan_name = "Monthly Subscription"
            can_search = True
        elif result['tokens_remaining'] > 0:
            plan_type = "pay_per_use"
            plan_name = "Pay-as-you-go"
            can_search = True
        else:
            plan_type = "none"
            plan_name = "No Plan"
            can_search = False
        
        return jsonify({
            "success": True,
            "tokens": result,
            "subscription": subscription_info,
            "plan": {
                "type": plan_type,
                "name": plan_name,
                "can_search": can_search
            }
        })
    except Exception as e:
        print(f"❌ Error in get_token_status: {e}")
        return jsonify({
            "error": "Failed to get token status",
            "detail": str(e)
        }), 500

@app.route("/tokens/usage", methods=["GET", "OPTIONS"])
def get_token_usage():
    """Get current user's token usage history."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual GET request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    g.current_user = user
    
    try:
        current_user = g.current_user
        usage = get_user_token_usage(current_user.id)
        
        return jsonify({
            "success": True,
            "usage": usage
        })
    except Exception as e:
        print(f"❌ Error in get_token_usage: {e}")
        return jsonify({
            "error": "Failed to get token usage",
            "detail": str(e)
        }), 500

@app.route("/user/plan", methods=["GET", "OPTIONS"])
def get_user_plan():
    """Get comprehensive user plan information including tokens and subscription."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual GET request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    g.current_user = user
    
    try:
        current_user = g.current_user
        
        # Initialize variables first
        is_canceled_at_period_end = False
        
        # Token information
        token_info = {
            'tokens_remaining': current_user.tokens_remaining,
            'tokens_used': current_user.tokens_used,
            'tokens_purchased': current_user.tokens_purchased
        }
        
        # Check if user has active subscription and if it's scheduled for cancellation
        has_active_subscription = (
            current_user.subscription_status == 'active' and 
            current_user.subscription_end_date and 
            current_user.subscription_end_date > datetime.utcnow()
        )
        
        # Check if subscription is scheduled for cancellation
        if has_active_subscription and current_user.subscription_id and STRIPE_SECRET_KEY:
            try:
                subscription = stripe.Subscription.retrieve(current_user.subscription_id)
                is_canceled_at_period_end = subscription.cancel_at_period_end
            except Exception as e:
                print(f"Warning: Could not check Stripe subscription status: {e}")
                is_canceled_at_period_end = False
        
        # Check for active trial first (needed for tier limits calculation)
        has_active_trial = (
            current_user.trial_status == 'active' and
            current_user.trial_end_date and
            current_user.trial_end_date > datetime.utcnow()
        )

        # Get tier limits and information (use trial tier if active trial)
        if has_active_trial:
            # For trials, get limits based on trial tier
            trial_limits = current_user.get_tier_limits()
            tier_limits = trial_limits.get(current_user.trial_tier, {})
        else:
            tier_limits = current_user.get_tier_limits()
        
        # Subscription information
        subscription_info = {
            "subscription_status": current_user.subscription_status,
            "subscription_id": current_user.subscription_id,
            "subscription_end_date": current_user.subscription_end_date.isoformat() if current_user.subscription_end_date else None,
            "stripe_customer_id": current_user.stripe_customer_id,
            "cancel_at_period_end": is_canceled_at_period_end,
            "subscription_tier": current_user.subscription_tier,
            "subscription_interval": current_user.subscription_interval
        }
        
        # Lovable prompts information
        lovable_prompt_limit = tier_limits.get('lovable_prompts', 0) if isinstance(tier_limits, dict) else 0
        lovable_prompts_info = {
            "remaining": current_user.lovable_prompts_remaining,
            "used": current_user.lovable_prompts_used,
            "limit": lovable_prompt_limit,
            "can_use": current_user.can_use_lovable_prompt()[0]
        }
        
        # Session information based on subscription tier
        from auth import get_user_session_info
        session_info = get_user_session_info(current_user)
        if session_info:
            session_info = {
                "max_concurrent_sessions": session_info['max_concurrent_sessions'],
                "current_active_sessions": session_info['current_active_sessions'],
                "sessions_available": session_info['sessions_available'],
                "can_create_new_session": session_info['can_create_new_session']
            }
        else:
            session_info = {
                "max_concurrent_sessions": 1,
                "current_active_sessions": 0,
                "sessions_available": 1,
                "can_create_new_session": True
            }

        # Determine plan type and details
        if has_active_subscription:
            plan_type = "subscription"
            plan_name = f"{current_user.subscription_tier.title()} Plan"
            if is_canceled_at_period_end:
                plan_description = f"{current_user.subscription_tier.title()} subscription (Canceled - ends at period end)"
            else:
                plan_description = f"{current_user.subscription_tier.title()} subscription"
            can_search = True
            search_limit = "Unlimited"
            plan_tier = current_user.subscription_tier
            plan_interval = current_user.subscription_interval
        elif has_active_trial:
            # User has active trial
            plan_type = "trial"
            plan_name = f"{current_user.trial_tier.title()} Trial"
            days_left = max(1, (current_user.trial_end_date - datetime.utcnow()).days)
            plan_description = f"{days_left} days remaining in trial"
            can_search = True
            search_limit = "Unlimited"
            plan_tier = current_user.trial_tier
            plan_interval = "monthly"  # Default for trials
        elif token_info['tokens_remaining'] > 0:
            plan_type = "pay_per_use"
            plan_name = "Pay-as-you-go"
            plan_description = f"{token_info['tokens_remaining']} searches remaining"
            can_search = True
            search_limit = f"{token_info['tokens_remaining']} searches"
            plan_tier = "none"
            plan_interval = "monthly"
        elif current_user.free_searches_remaining > 0:
            # Freemium free tier
            plan_type = "freemium"
            plan_name = "Free Plan"
            plan_description = f"{current_user.free_searches_remaining} free searches remaining"
            can_search = True
            search_limit = f"{current_user.free_searches_remaining} searches"
            plan_tier = "none"
            plan_interval = "monthly"
        else:
            plan_type = "none"
            plan_name = "No Plan"
            plan_description = "No searches available"
            can_search = False
            search_limit = "0 searches"
            plan_tier = "none"
            plan_interval = "monthly"
        
        return jsonify({
            "success": True,
            "user": {
                "id": current_user.id,
                "username": current_user.username,
                "email": current_user.email,
                "created_at": current_user.created_at.isoformat() if current_user.created_at else None
            },
            "tokens": token_info,
            "subscription": subscription_info,
            "lovable_prompts": lovable_prompts_info,
            "tier_limits": tier_limits,
            "sessions": session_info,
            "plan": {
                "type": plan_type,
                "name": plan_name,
                "description": plan_description,
                "can_search": can_search,
                "search_limit": search_limit,
                "tier": plan_tier,
                "interval": plan_interval
            }
        })
    except Exception as e:
        print(f"❌ Error in get_user_plan: {e}")
        return jsonify({
            "error": "Failed to get user plan",
            "detail": str(e)
        }), 500

# ======= Geo-based Discount Endpoint =======

# Eligible countries for emerging market discount (70% off)
ELIGIBLE_DISCOUNT_COUNTRIES = [
    'IN',  # India
    'PK',  # Pakistan
    'BD',  # Bangladesh
    'LK',  # Sri Lanka
    'NP',  # Nepal
    'VN',  # Vietnam
    'PH',  # Philippines
    'ID',  # Indonesia
    'NG',  # Nigeria
    'EG',  # Egypt
    'MA',  # Morocco
    'KE',  # Kenya
    'GH',  # Ghana
    'TH',  # Thailand
    'MY',  # Malaysia
    'AR',  # Argentina
    'CO',  # Colombia
    'PE',  # Peru
    'CL',  # Chile
    'MX',  # Mexico
    'BR',  # Brazil
    'ZA',  # South Africa
    'TR',  # Turkey
    'UA',  # Ukraine
    'RO',  # Romania
    'BG',  # Bulgaria
]

@app.route("/api/geo/check-discount", methods=["GET", "OPTIONS"])
@require_auth
def check_discount_eligibility():
    """
    Check if user is eligible for emerging market discount based on their geographic location.
    Uses IP geolocation to determine country and applies 70% discount for eligible countries.
    """
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    try:
        # Get user's IP from request headers (handles proxies and load balancers)
        ip = request.headers.get('X-Forwarded-For', request.remote_addr)
        if ip:
            ip = ip.split(',')[0].strip()
        else:
            ip = request.remote_addr
        
        # For local development/testing, use a default
        if ip in ['127.0.0.1', 'localhost', '::1']:
            print(f"⚠️ Local IP detected ({ip}), using test data")
            return jsonify({
                'eligible': False,
                'country': 'US',
                'country_name': 'United States',
                'discount_code': None,
                'discount_percent': 0,
                'message': None,
                'ip': ip,
                'note': 'Local development IP detected'
            })
        
        # Use ipinfo.io SDK for geolocation (with access token for higher limits)
        print(f"🌍 Checking geo-discount eligibility for IP: {ip}")
        
        try:
            # Get details using ipinfo SDK
            details = ipinfo_handler.getDetails(ip)
            
            # Extract location info from ipinfo response
            country_code = details.country  # 2-letter ISO code
            country_name = details.country_name  # Full country name (SDK provides this!)
            city = details.city
            region = details.region
            postal = getattr(details, 'postal', None)
            timezone = getattr(details, 'timezone', None)
            location = getattr(details, 'loc', None)  # "lat,lng" format
            
            # Check if country is eligible for discount
            is_eligible = country_code in ELIGIBLE_DISCOUNT_COUNTRIES
            
            discount_percent = 70 if is_eligible else 0
            discount_code = 'EMERGING70' if is_eligible else None
            
            result = {
                'eligible': is_eligible,
                'country': country_code,
                'country_name': country_name,
                'discount_code': discount_code,
                'discount_percent': discount_percent,
                'message': f"🎉 Special {discount_percent}% discount for {country_name}!" if is_eligible else None,
                'ip': ip,
                'city': city,
                'region': region,
                'postal': postal,
                'timezone': timezone,
                'location': location
            }
            
            print(f"✅ Geo-discount check: {country_name} ({country_code}) - Eligible: {is_eligible}")
            
            return jsonify(result)
            
        except Exception as e:
            print(f"❌ ipinfo.io error: {e}")
            return jsonify({
                'eligible': False,
                'error': 'Geolocation service unavailable',
                'message': 'Unable to verify location at this time',
                'ip': ip
            }), 200
        
    except requests.exceptions.Timeout:
        print(f"⚠️ Timeout while checking IP geolocation")
        return jsonify({
            'eligible': False,
            'error': 'Geolocation service timeout',
            'message': 'Unable to verify location at this time'
        }), 200
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching geolocation: {e}")
        return jsonify({
            'eligible': False,
            'error': 'Geolocation service unavailable',
            'message': 'Unable to verify location at this time'
        }), 200
        
    except Exception as e:
        print(f"❌ Error in check_discount_eligibility: {e}")
        return jsonify({
            'eligible': False,
            'error': str(e)
        }), 500

# ======= Trial Management Endpoints =======

@app.route("/trial/verify-payment", methods=["POST"])
def verify_trial_payment():
    """
    Verify payment method for trial users before trial ends.
    This prevents failed charges at trial-to-paid conversion.

    Uses $1 authorization that gets cancelled immediately.
    """
    try:
        data = request.json
        user_id = data.get("user_id")

        if not user_id:
            return jsonify({"error": "User ID required"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Check if user is in active trial
        if user.trial_status != 'active' or not user.trial_end_date:
            return jsonify({"error": "No active trial found"}), 400

        # Check if we have a Stripe customer
        if not user.stripe_customer_id:
            return jsonify({"error": "No Stripe customer account"}), 400

        # Get customer's payment methods (default or any available)
        try:
            customer = stripe.Customer.retrieve(user.stripe_customer_id)
        except stripe.error.InvalidRequestError as e:
            if "No such customer" in str(e):
                return jsonify({"error": "Stripe customer account not found. Please try creating a new subscription."}), 400
            else:
                raise e

        # First try to get the default payment method
        payment_method_id = customer.invoice_settings.default_payment_method

        # If no default payment method, look for any payment method attached to customer
        if not payment_method_id:
            payment_methods = stripe.PaymentMethod.list(
                customer=user.stripe_customer_id,
                type='card'
            )
            if payment_methods.data:
                # Use the most recent payment method
                payment_method_id = payment_methods.data[0].id
                print(f"📋 Using attached payment method: {payment_method_id}")
            else:
                return jsonify({"error": "No payment methods found for this customer"}), 400

        print(f"🔍 Verifying payment for trial user {user.id}")

        # Create $1 authorization with proper 3D Secure handling
        verification_payment = stripe.PaymentIntent.create(
            amount=100,  # $1.00
            currency='usd',
            customer=user.stripe_customer_id,
            payment_method=payment_method_id,
            off_session=True,  # This may require 3D Secure for some cards
            confirm=True,
            capture_method='manual',  # Don't capture funds
            description=f"Trial payment verification for {user.email}",
            metadata={
                "user_id": user.id,
                "type": "trial_verification",
                "trial_tier": user.trial_tier,
                "will_cancel": "true"
            }
        )

        # Handle 3D Secure requirements
        if verification_payment.status == 'requires_action':
            # Payment method requires additional authentication (3D Secure)
            return jsonify({
                "error": "Payment method requires 3D Secure verification",
                "requires_action": True,
                "payment_intent_client_secret": verification_payment.client_secret,
                "details": "This card requires additional security verification. Please complete the 3D Secure process."
            }), 400

        if verification_payment.status != 'requires_capture':
            return jsonify({
                "error": "Payment verification failed",
                "details": "Card declined verification"
            }), 400

        print(f"✅ Payment verification succeeded: {verification_payment.id}")

        # Immediately cancel the authorization (no funds captured)
        cancelled_payment = stripe.PaymentIntent.cancel(verification_payment.id)

        print(f"💰 Verification authorization cancelled: {cancelled_payment.id}")

        # Update user to mark payment as verified
        user.payment_verified = True
        user.last_payment_verification = datetime.utcnow()
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Payment method verified successfully",
            "verification": {
                "payment_intent_id": verification_payment.id,
                "status": "verified",
                "amount": "$1.00",
                "cancelled": True
            }
        }), 200

    except stripe.error.CardError as e:
        print(f"Card error during verification: {e}")
        return jsonify({
            "error": "Card verification failed",
            "details": str(e.user_message),
            "needs_update": True
        }), 400
    except Exception as e:
        print(f"Error verifying payment: {e}")
        return jsonify({"error": "Payment verification failed"}), 500

@app.route("/trial/verify-upcoming", methods=["POST"])
def verify_upcoming_trials():
    """
    Automated endpoint to verify payment methods for trials ending soon.
    Call this daily via cron job to prevent failed conversions.
    """
    try:
        from datetime import datetime, timedelta
        import stripe

        print("🔍 Starting batch verification...")

        # Find trials ending in next 48 hours
        print("Querying database for upcoming trials...")
        upcoming_trials = User.query.filter(
            User.trial_status == 'active',
            User.trial_end_date <= datetime.utcnow() + timedelta(hours=48),
            User.trial_end_date > datetime.utcnow()
        ).filter(
            # Check payment_verified is None or False
            db.or_(User.payment_verified.is_(None), User.payment_verified == False)
        ).all()
        print(f"Query completed, found {len(upcoming_trials)} trials")

        print(f"📊 Found {len(upcoming_trials)} trials to verify")

        results = []
        for user in upcoming_trials:
            try:
                print(f"🔄 Verifying upcoming trial for user {user.id}")

                # Check if user has required data
                if not user.stripe_customer_id:
                    results.append({
                        "user_id": user.id,
                        "email": user.email,
                        "success": False,
                        "error": "No Stripe customer ID"
                    })
                    continue

                # Get customer's payment methods (default or any available)
                try:
                    customer = stripe.Customer.retrieve(user.stripe_customer_id)
                except stripe.error.InvalidRequestError as e:
                    if "No such customer" in str(e):
                        results.append({
                            "user_id": user.id,
                            "email": user.email,
                            "success": False,
                            "error": "Stripe customer not found"
                        })
                        continue
                    else:
                        raise e

                # First try to get the default payment method
                payment_method_id = customer.invoice_settings.default_payment_method

                # If no default payment method, look for any payment method attached to customer
                if not payment_method_id:
                    payment_methods = stripe.PaymentMethod.list(
                        customer=user.stripe_customer_id,
                        type='card'
                    )
                    if payment_methods.data:
                        # Use the most recent payment method
                        payment_method_id = payment_methods.data[0].id
                        print(f"📋 User {user.id}: Using attached payment method {payment_method_id}")
                    else:
                        results.append({
                            "user_id": user.id,
                            "email": user.email,
                            "success": False,
                            "error": "No payment methods found"
                        })
                        continue

                # Perform $1 verification with 3D Secure handling
                verification_payment = stripe.PaymentIntent.create(
                    amount=100,  # $1.00
                    currency='usd',
                    customer=user.stripe_customer_id,
                    payment_method=payment_method_id,
                    off_session=True,
                    confirm=True,
                    capture_method='manual',
                    description=f"Trial payment verification for {user.email}",
                    metadata={
                        "user_id": user.id,
                        "type": "trial_verification",
                        "trial_tier": user.trial_tier,
                        "will_cancel": "true"
                    }
                )

                # Handle 3D Secure requirements
                if verification_payment.status == 'requires_action':
                    # Payment method requires 3D Secure - cannot verify off-session
                    results.append({
                        "user_id": user.id,
                        "email": user.email,
                        "success": False,
                        "error": "Payment method requires 3D Secure verification"
                    })
                    continue

                if verification_payment.status != 'requires_capture':
                    results.append({
                        "user_id": user.id,
                        "email": user.email,
                        "success": False,
                        "error": "Payment verification failed"
                    })
                    continue

                # Immediately cancel the authorization
                stripe.PaymentIntent.cancel(verification_payment.id)

                # Update user to mark payment as verified
                user.payment_verified = True
                user.last_payment_verification = datetime.utcnow()
                db.session.commit()

                results.append({
                    "user_id": user.id,
                    "email": user.email,
                    "success": True,
                    "error": None
                })

            except stripe.error.CardError as e:
                results.append({
                    "user_id": user.id,
                    "email": user.email,
                    "success": False,
                    "error": str(e.user_message)
                })
            except Exception as e:
                print(f"❌ Failed to verify user {user.id}: {e}")
                results.append({
                    "user_id": user.id,
                    "email": user.email,
                    "success": False,
                    "error": str(e)
                })

        return jsonify({
            "success": True,
            "processed": len(upcoming_trials),
            "results": results
        }), 200

    except Exception as e:
        print(f"❌ Error in batch verification: {e}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return jsonify({"error": "Batch verification failed"}), 500

@app.route("/trial/send-verification-reminder", methods=["POST"])
def send_verification_reminder():
    """
    Send email reminders to users whose payment verification failed.
    Call this after running batch verification to notify users who need to update cards.
    """
    try:
        data = request.json
        user_id = data.get("user_id")
        failed_reason = data.get("failed_reason", "Your card was declined")

        if not user_id:
            return jsonify({"error": "User ID required"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # In a real implementation, you'd integrate with your email service
        # For now, just log what the email would contain
        email_content = f"""
Subject: Update Your Payment Method - ZeltaData Trial Ending Soon

Hi {user.email},

We tried to verify your payment method for your upcoming subscription, but it was declined.

Reason: {failed_reason}

Your trial ends in 48 hours. To avoid losing access:

1. Update your payment method: [Stripe Portal Link]
2. Continue your subscription seamlessly

If you don't update your payment method, your trial will end and you'll lose access.

Questions? Reply to this email.

Best,
ZeltaData Team
        """

        print(f"📧 Would send verification reminder to {user.email}:")
        print(email_content.strip())

        return jsonify({
            "success": True,
            "message": "Verification reminder logged",
            "email_content": email_content.strip()
        })

    except Exception as e:
        print(f"Error sending reminder: {e}")
        return jsonify({"error": "Failed to send reminder"}), 500

@app.route("/trial/start", methods=["POST"])
def start_trial():
    """
    Start a free trial for a user with payment collection.

    This endpoint creates a Stripe checkout session that:
    1. Collects payment info upfront
    2. Starts a 3-day trial
    3. Automatically charges after trial ends
    """
    try:
        data = request.json
        user_id = data.get("user_id")
        tier = data.get("tier", "starter")
        interval = data.get("interval", "monthly")  # Default billing interval
        promo_code = data.get("promo_code")  # Optional promo code to pre-apply

        if not user_id:
            return jsonify({"error": "User ID required"}), 400

        if tier not in ['starter', 'business', 'enterprise']:
            return jsonify({"error": "Invalid tier"}), 400

        if interval not in ['monthly', 'annually']:
            return jsonify({"error": "Invalid interval"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Check if user can start a trial
        can_start, message = user.can_start_trial()
        if not can_start:
            return jsonify({"error": message}), 400

        # Create or get Stripe customer
        if not user.stripe_customer_id:
            customer = stripe.Customer.create(
                email=user.email,
                metadata={"user_id": user.id}
            )
            user.stripe_customer_id = customer.id
            db.session.commit()

        # Get the correct price ID
        price_key = f"{tier}_{interval}"
        if price_key not in STRIPE_PRICES:
            return jsonify({"error": "Invalid tier/interval combination"}), 400

        price_id = STRIPE_PRICES[price_key]

        # CARD VERIFICATION APPROACH: $1 charge that gets refunded immediately
        # This authenticates the card and saves it for future billing

        # Calculate pricing for checkout description based on actual Stripe prices
        print(f"🔍 DEBUG: tier={tier}, interval={interval}")

        if interval == "monthly":
            price = 15 if tier == "starter" else (25 if tier == "business" else 49)
            billing_period = "month"
        elif interval == "annually":
            price = 144 if tier == "starter" else (240 if tier == "business" else 471)
            billing_period = "year"
        else:
            # Fallback
            price = 15 if tier == "starter" else (25 if tier == "business" else 49)
            billing_period = "month"
            print(f"⚠️ WARNING: Unknown interval '{interval}', defaulting to monthly")
        
        print(f"🔍 DEBUG: Calculated price=${price}/{billing_period}")

        # Prepare checkout session parameters
        session_params = {
            'customer': user.stripe_customer_id,
            'payment_method_types': ['card'],
            'line_items': [{
                'price_data': {
                    'currency': 'usd',
                    'product_data': {
                        'name': f'{tier.title()} Trial Card Verification',
                        'description': f'One-time $1 card verification (refunded immediately). Get 3 days free, then ${price}/{billing_period} automatic billing begins.'
                    },
                    'unit_amount': 100,  # $1.00 for verification
                },
                'quantity': 1,
            }],
            'mode': 'payment',  # Payment mode for the $1 verification charge
            'payment_intent_data': {
                'setup_future_usage': 'off_session',  # Critical: saves card for future subscription charges
                'metadata': {
                    "user_id": user.id,
                    "tier": tier,
                    "interval": interval,
                    "type": "trial_verification",
                    "purpose": "card_verification_for_free_trial"
                }
            },
            'success_url': 'https://app.ciegle.com/trial-success?session_id={CHECKOUT_SESSION_ID}',
            'cancel_url': 'https://app.ciegle.com/subscription-cancel',
            'metadata': {
                "user_id": user.id,
                "tier": tier,
                "interval": interval,
                "type": "trial_verification",
                "is_trial": True,
                "verification_charge": True
            }
        }

        # Add pre-applied promo code if provided
        if promo_code:
            try:
                # Get promotion code details from Stripe
                promotion_codes = stripe.PromotionCode.list(code=promo_code, active=True)
                if promotion_codes.data:
                    promo_code_obj = promotion_codes.data[0]
                    # Add discount to session (but don't allow additional promo codes)
                    session_params['discounts'] = [{
                        'promotion_code': promo_code_obj.id
                    }]
                    print(f"🎫 Pre-applying promo code '{promo_code}' to trial checkout")
                else:
                    return jsonify({"error": f"Invalid or inactive promo code: {promo_code}"}), 400
            except Exception as e:
                print(f"Error validating promo code: {e}")
                return jsonify({"error": f"Error validating promo code: {promo_code}"}), 400
        else:
            # Only allow manual promo code entry if no pre-applied code
            session_params['allow_promotion_codes'] = True

        # Create checkout session with $1 verification charge
        checkout_session = stripe.checkout.Session.create(**session_params)

        print(f"🎯 Created trial checkout session for user {user.id}: {checkout_session.id}")

        # Calculate pricing for response based on actual Stripe prices
        if interval == "monthly":
            price = 15 if tier == 'starter' else (25 if tier == 'business' else 49)
            billing_period = "month"
        elif interval == "annually":
            price = 144 if tier == 'starter' else (240 if tier == 'business' else 471)
            billing_period = "year"
        else:
            # Fallback
            price = 15 if tier == 'starter' else (25 if tier == 'business' else 49)
            billing_period = "month"

        return jsonify({
            "success": True,
            "message": f"Starting {tier} trial - $1 verification refunded immediately, then ${price}/{billing_period} billing begins after 3 days",
            "checkout_url": checkout_session.url,
            "session_id": checkout_session.id,
            "trial_info": {
                "tier": tier,
                "interval": interval,
                "trial_days": 3,
                "verification_charge": "$1.00 (refunded immediately)",
                "will_auto_charge": True,
                "free_trial_after_verification": True
            }
        })

    except Exception as e:
        print(f"Error starting trial: {e}")
        return jsonify({"error": "Failed to start trial"}), 500

@app.route("/trial/start_short", methods=["POST"])
def start_short_trial():
    """
    Start a 1-day free trial for a user with payment collection.

    This endpoint creates a Stripe checkout session that:
    1. Collects payment info upfront
    2. Starts a 1-day trial
    3. Automatically charges after trial ends
    """
    try:
        data = request.json
        user_id = data.get("user_id")
        tier = data.get("tier", "starter")
        interval = data.get("interval", "monthly")  # Default billing interval
        promo_code = data.get("promo_code")  # Optional promo code to pre-apply

        if not user_id:
            return jsonify({"error": "User ID required"}), 400

        if tier not in ['starter', 'business', 'enterprise']:
            return jsonify({"error": "Invalid tier"}), 400

        if interval not in ['monthly', 'annually']:
            return jsonify({"error": "Invalid interval"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Check if user can start a trial
        can_start, message = user.can_start_trial()
        if not can_start:
            return jsonify({"error": message}), 400

        # Create or get Stripe customer
        if not user.stripe_customer_id:
            customer = stripe.Customer.create(
                email=user.email,
                metadata={"user_id": user.id}
            )
            user.stripe_customer_id = customer.id
            db.session.commit()

        # Get the correct price ID
        price_key = f"{tier}_{interval}"
        if price_key not in STRIPE_PRICES:
            return jsonify({"error": "Invalid tier/interval combination"}), 400

        price_id = STRIPE_PRICES[price_key]

        # CARD VERIFICATION APPROACH: $1 charge that gets refunded immediately
        # This authenticates the card and saves it for future billing

        # Calculate pricing for checkout description based on actual Stripe prices
        print(f"🔍 DEBUG SHORT TRIAL: tier={tier}, interval={interval}")
        
        if interval == "monthly":
            price = 15 if tier == "starter" else (25 if tier == "business" else 49)
            billing_period = "month"
        elif interval == "annually":
            price = 144 if tier == "starter" else (240 if tier == "business" else 471)
            billing_period = "year"
        else:
            # Fallback
            price = 15 if tier == "starter" else (25 if tier == "business" else 49)
            billing_period = "month"
            print(f"⚠️ WARNING: Unknown interval '{interval}', defaulting to monthly")
        
        print(f"🔍 DEBUG SHORT TRIAL: Calculated price=${price}/{billing_period}")

        # Prepare checkout session parameters
        session_params = {
            'customer': user.stripe_customer_id,
            'payment_method_types': ['card'],
            'line_items': [{
                'price_data': {
                    'currency': 'usd',
                    'product_data': {
                        'name': f'{tier.title()} 1-Day Trial Card Verification',
                        'description': f'One-time $1 card verification (refunded immediately). Get 1 day free, then ${price}/{billing_period} automatic billing begins.'
                    },
                    'unit_amount': 100,  # $1.00 for verification
                },
                'quantity': 1,
            }],
            'mode': 'payment',  # Payment mode for the $1 verification charge
            'payment_intent_data': {
                'setup_future_usage': 'off_session',  # Critical: saves card for future subscription charges
                'metadata': {
                    "user_id": user.id,
                    "tier": tier,
                    "interval": interval,
                    "type": "trial_verification_short",
                    "purpose": "card_verification_for_1day_trial"
                }
            },
            'success_url': 'https://app.ciegle.com/trial-success?session_id={CHECKOUT_SESSION_ID}',
            'cancel_url': 'https://app.ciegle.com/subscription-cancel',
            'metadata': {
                "user_id": user.id,
                "tier": tier,
                "interval": interval,
                "type": "trial_verification_short",
                "is_trial": True,
                "verification_charge": True,
                "trial_days": 1
            }
        }

        # Add pre-applied promo code if provided
        if promo_code:
            try:
                # Get promotion code details from Stripe
                promotion_codes = stripe.PromotionCode.list(code=promo_code, active=True)
                if promotion_codes.data:
                    promo_code_obj = promotion_codes.data[0]
                    # Add discount to session
                    session_params['discounts'] = [{
                        'promotion_code': promo_code_obj.id
                    }]
                    print(f"🎫 Pre-applying promo code '{promo_code}' to short trial checkout")
                else:
                    return jsonify({"error": f"Invalid or inactive promo code: {promo_code}"}), 400
            except Exception as e:
                print(f"Error validating promo code: {e}")
                return jsonify({"error": f"Error validating promo code: {promo_code}"}), 400
        else:
            # Only allow manual promo code entry if no pre-applied code
            session_params['allow_promotion_codes'] = True

        # Create checkout session with $1 verification charge
        checkout_session = stripe.checkout.Session.create(**session_params)

        print(f"🎯 Created 1-day trial checkout session for user {user.id}: {checkout_session.id}")

        # Calculate pricing for response based on actual Stripe prices
        if interval == "monthly":
            price = 15 if tier == 'starter' else (25 if tier == 'business' else 49)
            billing_period = "month"
        elif interval == "annually":
            price = 144 if tier == 'starter' else (240 if tier == 'business' else 471)
            billing_period = "year"
        else:
            # Fallback
            price = 15 if tier == 'starter' else (25 if tier == 'business' else 49)
            billing_period = "month"

        return jsonify({
            "success": True,
            "message": f"Starting {tier} 1-day trial - $1 verification refunded immediately, then ${price}/{billing_period} billing begins after 1 day",
            "checkout_url": checkout_session.url,
            "session_id": checkout_session.id,
            "trial_info": {
                "tier": tier,
                "interval": interval,
                "trial_days": 1,
                "verification_charge": "$1.00 (refunded immediately)",
                "will_auto_charge": True,
                "free_trial_after_verification": True
            }
        })

    except Exception as e:
        print(f"Error starting short trial: {e}")
        return jsonify({"error": "Failed to start short trial"}), 500

@app.route("/trial/status", methods=["GET"])
def get_trial_status():
    """Get user's trial status."""
    try:
        user_id = request.args.get("user_id")

        if not user_id:
            return jsonify({"error": "User ID required"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Update trial status if needed
        current_trial_status = user.check_trial_status()

        trial_info = None
        if user.trial_status != 'none':
            trial_info = {
                "status": user.trial_status,
                "tier": user.trial_tier,
                "start_date": user.trial_start_date.isoformat() if user.trial_start_date else None,
                "end_date": user.trial_end_date.isoformat() if user.trial_end_date else None,
                "converted_to_subscription": user.trial_converted_to_subscription,
                "can_search": user.can_search()[0],
                "can_use_lovable_prompt": user.can_use_lovable_prompt()[0]
            }

        return jsonify({
            "success": True,
            "trial": trial_info,
            "can_start_trial": user.can_start_trial()[0]
        })

    except Exception as e:
        print(f"Error getting trial status: {e}")
        return jsonify({"error": "Failed to get trial status"}), 500

@app.route("/trial/convert", methods=["POST"])
def convert_trial_to_subscription():
    """Convert trial to paid subscription (admin/manual conversion)."""
    try:
        data = request.json
        user_id = data.get("user_id")
        tier = data.get("tier")
        interval = data.get("interval", "monthly")

        if not user_id or not tier:
            return jsonify({"error": "User ID and tier required"}), 400

        if tier not in ['starter', 'business', 'enterprise']:
            return jsonify({"error": "Invalid tier"}), 400

        if interval not in ['monthly', 'annually']:
            return jsonify({"error": "Invalid interval"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Convert trial to subscription
        success, message = user.convert_trial_to_subscription(tier, interval)

        if success:
            return jsonify({
                "success": True,
                "message": message,
                "subscription": {
                    "tier": user.subscription_tier,
                    "interval": user.subscription_interval,
                    "status": user.subscription_status,
                    "trial_converted": user.trial_converted_to_subscription
                }
            })
        else:
            return jsonify({"error": message}), 400

    except Exception as e:
        print(f"Error converting trial: {e}")
        return jsonify({"error": "Failed to convert trial"}), 500

@app.route("/trial/cancel", methods=["POST"])
def cancel_trial():
    """Cancel an active free trial."""
    try:
        data = request.json
        user_id = data.get("user_id")

        if not user_id:
            return jsonify({"error": "User ID required"}), 400

        user = User.query.get(user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        # Check if user has an active trial
        if user.trial_status != 'active':
            return jsonify({"error": "No active trial to cancel"}), 400

        # Cancel the trial immediately (not at period end)
        print(f"🔄 Updating trial status for user {user.id}")
        user.trial_status = 'expired'
        user.trial_end_date = datetime.utcnow()
        print(f"   trial_status: {user.trial_status}")
        print(f"   trial_end_date: {user.trial_end_date}")

        # Commit trial status update immediately to ensure it's saved
        try:
            db.session.commit()
            print(f"✅ Trial status committed to database for user {user.id}")
        except Exception as db_error:
            print(f"❌ Failed to commit trial status: {db_error}")
            db.session.rollback()
            return jsonify({"error": "Failed to update trial status"}), 500

        # If there's a Stripe subscription in any state (trialing, active, etc.), cancel it
        if user.subscription_id:
            try:
                # First check the actual status on Stripe
                try:
                    stripe_subscription = stripe.Subscription.retrieve(user.subscription_id)
                    actual_stripe_status = stripe_subscription.status
                    print(f"🔍 Stripe subscription status: {actual_stripe_status}")
                except stripe.error.InvalidRequestError as stripe_error:
                    if "No such subscription" in str(stripe_error):
                        print(f"ℹ️  Subscription {user.subscription_id} already deleted in Stripe")
                        actual_stripe_status = 'deleted'
                    else:
                        raise stripe_error

                # Handle based on actual Stripe status
                if actual_stripe_status == 'trialing':
                    # Delete trial subscription entirely
                    deleted_subscription = stripe.Subscription.delete(user.subscription_id)
                    user.subscription_status = 'canceled'
                    print(f"✅ Successfully deleted trial subscription for user {user.id}")
                    print(f"   Subscription ID: {user.subscription_id}")
                    # Safely log deletion timestamp if available
                    try:
                        if hasattr(deleted_subscription, 'deleted') and deleted_subscription.deleted:
                            print(f"   Deleted at: {deleted_subscription.deleted}")
                    except:
                        print("   Deleted: True (timestamp not available)")
                elif actual_stripe_status in ['active', 'past_due']:
                    # Cancel paid subscription normally
                    stripe.Subscription.modify(
                        user.subscription_id,
                        cancel_at_period_end=False  # Cancel immediately, not at period end
                    )
                    user.subscription_status = 'canceled'
                    print(f"✅ Successfully canceled paid subscription for user {user.id}")
                    print(f"   Subscription ID: {user.subscription_id}")
                elif actual_stripe_status in ['canceled', 'deleted']:
                    # Already canceled/deleted, just update database
                    user.subscription_status = 'canceled'
                    print(f"ℹ️  Subscription {user.subscription_id} already canceled/deleted in Stripe")
                    print(f"   Updated database status for user {user.id}")
                else:
                    print(f"⚠️  Unexpected subscription status: {actual_stripe_status}")
                    # Still try to cancel as fallback
                    try:
                        stripe.Subscription.modify(
                            user.subscription_id,
                            cancel_at_period_end=False
                        )
                        user.subscription_status = 'canceled'
                        print(f"✅ Successfully canceled subscription with status {actual_stripe_status}")
                    except:
                        print(f"⚠️  Could not cancel subscription with status {actual_stripe_status}")
                        user.subscription_status = 'canceled'  # Update database anyway
            except stripe.error.InvalidRequestError as e:
                # Handle specific Stripe errors
                error_msg = str(e)
                if "No such subscription" in error_msg:
                    print(f"ℹ️  Subscription {user.subscription_id} already deleted in Stripe")
                    user.subscription_status = 'canceled'
                elif "already been canceled" in error_msg or "already been deleted" in error_msg:
                    print(f"ℹ️  Subscription {user.subscription_id} already canceled/deleted in Stripe")
                    user.subscription_status = 'canceled'
                else:
                    print(f"❌ Stripe API error: {error_msg}")
                    return jsonify({
                        "error": "Failed to cancel subscription on Stripe",
                        "detail": error_msg
                    }), 500
            except Exception as stripe_error:
                print(f"❌ Unexpected Stripe error: {stripe_error}")
                # Don't return error here - trial status is already updated, just log the Stripe error

        # Commit any remaining subscription status updates
        try:
            db.session.commit()
            print(f"✅ All database updates completed for user {user.id}")
        except Exception as db_error:
            print(f"❌ Final database commit failed: {db_error}")
            db.session.rollback()
            # Don't return error here since trial status was already committed successfully
            print("⚠️  Trial status was updated, but subscription status may not be synced")

        print(f"🎯 Trial canceled immediately for user {user.id}")

        return jsonify({
            "success": True,
            "message": "Trial canceled successfully",
            "canceled_at": user.trial_end_date.isoformat(),
            "access_revoked": True
        })

    except Exception as e:
        print(f"Error canceling trial: {e}")
        return jsonify({"error": "Failed to cancel trial"}), 500

@app.route("/stripe/cancel-subscription", methods=["POST", "OPTIONS"])
def cancel_subscription():
    """Cancel user's active subscription."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual POST request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    try:
        # Check if user has an active subscription
        if not user.subscription_id or user.subscription_status != 'active':
            return jsonify({
                "error": "No active subscription found",
                "message": "You don't have an active subscription to cancel"
            }), 400
        
        # Cancel subscription in Stripe
        subscription = stripe.Subscription.modify(
            user.subscription_id,
            cancel_at_period_end=True  # Cancel at the end of current billing period
        )
        
        # Update user's subscription status
        user.subscription_status = 'canceled'
        # Keep the same end date (subscription will end at the end of current period)
        db.session.commit()
        
        print(f"Subscription canceled for user {user.id} (subscription_id: {user.subscription_id})")
        
        return jsonify({
            "success": True,
            "message": "Subscription canceled successfully",
            "subscription": {
                "id": subscription.id,
                "status": subscription.status,
                "cancel_at_period_end": subscription.cancel_at_period_end,
                "current_period_end": subscription.current_period_end
            }
        })
        
    except stripe.error.StripeError as e:
        print(f"❌ Stripe error canceling subscription: {e}")
        return jsonify({
            "error": "Failed to cancel subscription",
            "message": str(e)
        }), 400
        
    except Exception as e:
        print(f"❌ Error canceling subscription: {e}")
        return jsonify({
            "error": "Failed to cancel subscription",
            "detail": str(e)
        }), 500

@app.route("/stripe/reactivate-subscription", methods=["POST", "OPTIONS"])
def reactivate_subscription():
    """Reactivate a canceled subscription."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual POST request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    try:
        # Check if user has a subscription that can be reactivated
        if not user.subscription_id:
            return jsonify({
                "error": "No subscription found",
                "message": "You don't have a subscription to reactivate"
            }), 400
        
        # Check if subscription is scheduled for cancellation (can be reactivated)
        try:
            subscription = stripe.Subscription.retrieve(user.subscription_id)
            if not subscription.cancel_at_period_end:
                return jsonify({
                    "error": "No canceled subscription found",
                    "message": "Your subscription is not scheduled for cancellation"
                }), 400
        except stripe.error.StripeError as e:
            return jsonify({
                "error": "Failed to check subscription status",
                "message": str(e)
            }), 400
        
        # Reactivate subscription in Stripe
        subscription = stripe.Subscription.modify(
            user.subscription_id,
            cancel_at_period_end=False  # Remove cancellation
        )
        
        # Update user's subscription status
        user.subscription_status = 'active'
        db.session.commit()
        
        print(f"Subscription reactivated for user {user.id} (subscription_id: {user.subscription_id})")
        
        return jsonify({
            "success": True,
            "message": "Subscription reactivated successfully",
            "subscription": {
                "id": subscription.id,
                "status": subscription.status,
                "cancel_at_period_end": subscription.cancel_at_period_end
            }
        })
        
    except stripe.error.StripeError as e:
        print(f"❌ Stripe error reactivating subscription: {e}")
        return jsonify({
            "error": "Failed to reactivate subscription",
            "message": str(e)
        }), 400
        
    except Exception as e:
        print(f"❌ Error reactivating subscription: {e}")
        return jsonify({
            "error": "Failed to reactivate subscription",
            "detail": str(e)
        }), 500

@app.route("/admin/tokens/add", methods=["POST"])
@require_admin
def add_tokens_to_user_admin():
    """Admin endpoint to add tokens to a user's account."""
    try:
        data = request.json
        user_id = data.get("user_id")
        amount = data.get("amount")
        
        if not user_id or not amount:
            return jsonify({
                "error": "Missing user_id or amount parameter"
            }), 400
        
        if amount <= 0:
            return jsonify({
                "error": "Amount must be positive"
            }), 400
        
        success, message = add_tokens_to_user(user_id, amount)
        
        if not success:
            return jsonify({"error": message}), 404
        
        return jsonify({
            "success": True,
            "message": message
        })
    except Exception as e:
        print(f"❌ Error in add_tokens_to_user_admin: {e}")
        return jsonify({
            "error": "Failed to add tokens",
            "detail": str(e)
        }), 500

@app.route("/admin/users/tokens", methods=["GET"])
@require_admin
def get_all_users_tokens():
    """Admin endpoint to get token status for all users."""
    try:
        users = User.query.all()
        users_tokens = []
        
        for user in users:
            users_tokens.append({
                "user_id": user.id,
                "username": user.username,
                "email": user.email,
                "tokens_remaining": user.tokens_remaining,
                "tokens_used": user.tokens_used,
                "tokens_purchased": user.tokens_purchased
            })
        
        return jsonify({
            "success": True,
            "users": users_tokens
        })
    except Exception as e:
        print(f"❌ Error in get_all_users_tokens: {e}")
        return jsonify({
            "error": "Failed to get users token status",
            "detail": str(e)
        }), 500

def process_lovable_prompt_async(job_id, saas_data, company_id, force_refresh, app):
    """
    Background function to process lovable prompt generation.
    """
    print(f"🚀 Starting lovable prompt async processing for job {job_id}")
    
    try:
        with app.app_context():
            from models import AsyncJob, SaasCompany
            from datetime import datetime
            
            # Get the job from database
            job = AsyncJob.query.get(job_id)
            if not job:
                print(f"❌ Job {job_id} not found")
                return
            
            print(f"✅ Found job {job_id}, marking as processing")
            
            # Mark job as processing
            job.status = 'processing'
            job.started_at = datetime.utcnow()
            job.progress_percentage = 10
            job.progress_message = "Starting prompt generation..."
            db.session.commit()
            print(f"🔄 Started processing job {job_id}")
            
            # Get the company
            company = SaasCompany.query.get(company_id)
            if not company:
                print(f"❌ Company {company_id} not found")
                job.status = 'failed'
                job.error_message = "Company not found"
                job.completed_at = datetime.utcnow()
                db.session.commit()
                return
            
            print(f"✅ Found company {company.domain}")
        
            # Check if we have a cached prompt and force_refresh is False
            if not force_refresh and company.lovable_prompt and company.lovable_prompt_cached:
                print(f"📋 Using cached prompt for company {company.domain}")
                job.status = 'completed'
                job.completed_at = datetime.utcnow()
                job.progress_percentage = 100
                job.progress_message = "Retrieved cached prompt"
                job.result = {
                    "success": True,
                    "lovable_prompt": company.lovable_prompt,
                    "model": "gpt-5-mini",
                    "cached": True,
                    "company_id": company_id,
                    "created_at": company.lovable_prompt_created_at.isoformat() if company.lovable_prompt_created_at else None
                }
                db.session.commit()
                print(f"✅ Job {job_id} completed with cached result")
                return
        
            # Update progress
            print(f"🔄 Generating new prompt for company {company.domain}")
            job.progress_percentage = 30
            job.progress_message = "Preparing prompt data..."
            db.session.commit()
            
            # System prompt for Lovable prompt generation
            system_prompt = """You are an assistant that generates Lovable app creation prompts from SaaS data.

I will provide structured JSON data describing a SaaS (including categories, description, features, pricing, financials, and traffic).

Your task:
1. Read and understand the JSON.
2. Generate a single Lovable app creation prompt in plain, directive language (not analysis).
   - Example style: "Build me a SaaS app that…"
3. The prompt must include:
   • A 1–2 sentence summary of what the company does (from description/categories).  
   • Core features (from description, pricing_data, or AI inference).  
   • Pricing tiers (plan names, monthly prices, and key features).  
   • Target audience (SMBs, ecommerce founders, agencies, etc.).  
   • The unique value proposition (what makes it stand out).  
   • Tech stack to use (React + Next.js frontend, Node.js/Express backend, PostgreSQL database, TailwindCSS for styling, Stripe for payments, AWS hosting).  
   • Best practices: optimized, scalable, and secure.  
   • Include authentication (OAuth + email login), role-based access, and API integration if relevant.  
   • End with:  
     "Make the UI clean and modern SaaS-style with dashboards, pricing page, and onboarding flow."

4. The output must be only the **Lovable prompt text** — no explanations, no JSON, no code block.  

5. Ensure the prompt is:
   - Extremely detailed so Lovable knows exactly what to build.  
   - Guiding everything step by step (features, stack, security, UX).  
   - Optimized and clear.  
   - Usable as a standalone prompt."""
        
            # Update progress
            job.progress_percentage = 50
            job.progress_message = "Calling OpenAI API..."
            db.session.commit()
            
            # Truncate SaaS data if too large to prevent timeout
            saas_data_str = json.dumps(saas_data, indent=2)
            max_chars = 50000  # Conservative limit to prevent timeout
            
            if len(saas_data_str) > max_chars:
                print(f"⚠️  SaaS data truncated from {len(saas_data_str)} to {max_chars} characters to prevent timeout")
                saas_data_str = saas_data_str[:max_chars] + "\n<!-- Data truncated for processing -->"
            
            # User prompt with the SaaS data
            user_prompt = f"""Here is the SaaS JSON data:

{saas_data_str}

Generate a Lovable app creation prompt based on this data."""
            
            # Update progress
            job.progress_percentage = 70
            job.progress_message = "Processing..."
            db.session.commit()
            
            # Call OpenAI API
            result = get_openai_client().responses.create(
                model="gpt-5-mini",
                input=user_prompt,
                reasoning={ "effort": "low" },
                text={ "verbosity": "low" },
            )
            
            lovable_prompt = result.output_text.strip()
            
            # Update progress
            job.progress_percentage = 90
            job.progress_message = "Saving results..."
            db.session.commit()
            
            # Save to database
            try:
                company.lovable_prompt = lovable_prompt
                company.lovable_prompt_cached = True
                company.lovable_prompt_created_at = datetime.utcnow()
                db.session.commit()
                print(f"✅ Saved Lovable prompt to database for company {company_id}")
            except Exception as e:
                print(f"❌ Failed to save Lovable prompt to database: {e}")
                db.session.rollback()
            
            # Mark job as completed
            job.status = 'completed'
            job.completed_at = datetime.utcnow()
            job.progress_percentage = 100
            job.progress_message = "Prompt generation completed"
            job.result = {
                "success": True,
                "lovable_prompt": lovable_prompt,
                "model": "gpt-5-mini",
                "cached": False,
                "company_id": company_id,
                "created_at": company.lovable_prompt_created_at.isoformat() if company.lovable_prompt_created_at else None
            }
            db.session.commit()
            print(f"✅ Job {job_id} completed successfully")
        
    except Exception as e:
        print(f"❌ Error in background job {job_id}: {e}")
        if job:
            job.status = 'failed'
            job.completed_at = datetime.utcnow()
            job.error_message = str(e)
            job.progress_message = f"Failed: {str(e)}"
            try:
                db.session.commit()
            except Exception as commit_error:
                print(f"❌ Failed to update job status: {commit_error}")

@app.route("/generate-lovable-prompt", methods=["POST", "OPTIONS"])
@optional_auth
def generate_lovable_prompt():
    """Start async generation of a Lovable app creation prompt from SaaS analysis data."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        data = request.json
        saas_data = data.get("saas_data")
        company_id = data.get("company_id")
        force_refresh = data.get("force_refresh", False)
        
        if not saas_data:
            return jsonify({
                "error": "Missing saas_data in request body"
            }), 400
        
        if not company_id:
            return jsonify({
                "error": "Missing company_id in request body"
            }), 400
        
        # Get the company
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({
                "error": "Company not found"
            }), 404
        
        # Check and use lovable prompt if user is authenticated (do this BEFORE checking cache)
        if hasattr(g, 'current_user') and g.current_user:
            try:
                # Check if user has already requested a lovable prompt for this company
                existing_usage = UserTokenUsage.query.filter_by(
                    user_id=g.current_user.id,
                    domain=company.domain,
                    analysis_type='lovable_prompt'
                ).first()
                
                if existing_usage:
                    print(f"✅ User {g.current_user.id} already requested lovable prompt for {company.domain}, no count decrement")
                else:
                    # Check if user can use lovable prompt
                    can_use, message = g.current_user.can_use_lovable_prompt()
                    if not can_use:
                        return jsonify({
                            "error": f"Cannot use lovable prompt: {message}"
                        }), 403
                    
                    # Use the lovable prompt (decrement count) - only for new company requests
                    if g.current_user.subscription_tier != 'enterprise':  # Enterprise has unlimited
                        g.current_user.lovable_prompts_remaining -= 1
                        g.current_user.lovable_prompts_used += 1
                        db.session.commit()
                        print(f"✅ Used lovable prompt for user {g.current_user.id}. Remaining: {g.current_user.lovable_prompts_remaining}")
                    
                    # Track usage in UserTokenUsage
                    usage = UserTokenUsage(
                        user_id=g.current_user.id,
                        domain=company.domain,
                        analysis_type='lovable_prompt',
                        tokens_used=1
                    )
                    db.session.add(usage)
                    db.session.commit()
                    print(f"✅ Tracked lovable prompt usage for user {g.current_user.id} and company {company.domain}")
                
                # Track usage in search history
                add_search_to_history(g.current_user.id, "lovable_prompt_generation", "ai")
            except Exception as e:
                print(f"Warning: Failed to track lovable prompt generation: {e}")
        
        # Check if we have a cached prompt and force_refresh is False
        if not force_refresh and company.lovable_prompt and company.lovable_prompt_cached:
            return jsonify({
                "success": True,
                "lovable_prompt": company.lovable_prompt,
                "model": "gpt-5-mini",
                "cached": True,
                "created_at": company.lovable_prompt_created_at.isoformat() if company.lovable_prompt_created_at else None
            })
        
        # Create async job
        job_id = str(uuid.uuid4())
        user_id = g.current_user.id if hasattr(g, 'current_user') and g.current_user else None
        
        job = AsyncJob(
            id=job_id,
            user_id=user_id,
            job_type='lovable_prompt',
            status='pending',
            parameters={
                'saas_data': saas_data,
                'company_id': company_id,
                'force_refresh': force_refresh
            },
            progress_message='Job created, waiting to start...'
        )
        
        db.session.add(job)
        db.session.commit()
        print(f"✅ Created async job {job_id} for lovable prompt generation")
        
        # Start background processing
        thread = threading.Thread(
            target=process_lovable_prompt_async,
            args=(job_id, saas_data, company_id, force_refresh, app),
            daemon=True
        )
        thread.start()
        print(f"🚀 Started background thread for job {job_id}")
        
        return jsonify({
            "success": True,
            "job_id": job_id,
            "status": "pending",
            "message": "Lovable prompt generation started. Use the job_id to check status.",
            "poll_url": f"/job-status/{job_id}"
        })
        
    except Exception as e:
        print(f"❌ Error starting Lovable prompt generation: {e}")
        return jsonify({
            "error": "Failed to start Lovable prompt generation",
            "detail": str(e)
        }), 500

@app.route("/job-status/<job_id>", methods=["GET", "OPTIONS"])
@optional_auth
def get_job_status(job_id):
    """Get the status of an async job."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        # Get the job from database
        job = AsyncJob.query.get(job_id)
        if not job:
            return jsonify({
                "error": "Job not found"
            }), 404
        
        # Check if user has access to this job (if authenticated)
        if hasattr(g, 'current_user') and g.current_user:
            if job.user_id and job.user_id != g.current_user.id:
                return jsonify({
                    "error": "Access denied to this job"
                }), 403
        
        # Return job status
        response_data = {
            "success": True,
            "job_id": job.id,
            "job_type": job.job_type,
            "status": job.status,
            "progress_percentage": job.progress_percentage,
            "progress_message": job.progress_message,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None
        }
        
        # Include result if completed
        if job.status == 'completed' and job.result:
            response_data['result'] = job.result
        
        # Include error if failed
        if job.status == 'failed' and job.error_message:
            response_data['error_message'] = job.error_message
        
        return jsonify(response_data)
        
    except Exception as e:
        print(f"❌ Error getting job status: {e}")
        return jsonify({
            "error": "Failed to get job status",
            "detail": str(e)
        }), 500

@app.route("/generate-saas-app", methods=["POST", "OPTIONS"])
@optional_auth
def generate_saas_app():
    """Generate a complete SaaS application from analysis data."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()

        data = request.json
        company_id = data.get("company_id")
        template_type = data.get("template_type", "saas_dashboard")

        if not company_id:
            return jsonify({
                "error": "Missing company_id in request body"
            }), 400

        # Get the company
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({
                "error": "Company not found"
            }), 404

        # Check and use lovable prompt if user is authenticated
        if hasattr(g, 'current_user') and g.current_user:
            can_use, message = g.current_user.can_use_lovable_prompt()
            if not can_use:
                return jsonify({
                    "error": f"Cannot generate SaaS app: {message}"
                }), 403

            # Use a lovable prompt (decrement count)
            if g.current_user.subscription_tier != 'enterprise':
                g.current_user.lovable_prompts_remaining -= 1
                g.current_user.lovable_prompts_used += 1
                db.session.commit()

        # Get analysis data
        analysis_data = {
            "domain": company.domain,
            "data": {
                "ai_analysis": {
                    "company_name": company.name or company.domain.replace('.com', '').title(),
                    "description": company.description or "",
                    "industry": company.industry or "SaaS",
                    "target_audience": "Businesses",
                    "features": company.features or []
                }
            }
        }

        # Import and use the SaaS app generator
        from saas_app_generator import SaaSAppGenerator
        generator = SaaSAppGenerator()

        # Generate the app
        result = generator.generate_app_code(analysis_data, template_type)

        # Deploy the app (simulated for MVP)
        deployment = generator.deploy_to_platform(result)

        return jsonify({
            "success": True,
            "app_generated": True,
            "template": result["template"],
            "company_info": result["company_info"],
            "features": result["features"],
            "deployment": deployment,
            "code_files": list(result["generated_code"].keys()),
            "preview_url": deployment["url"]
        })

    except Exception as e:
        print(f"❌ Error generating SaaS app: {e}")
        return jsonify({
            "error": "Failed to generate SaaS app",
            "detail": str(e)
        }), 500

@app.route("/test5", methods=["POST", "OPTIONS"])
@optional_auth
def test5():
    """Test endpoint using OpenAI responses API."""
    try:
        if request.method == "OPTIONS":
            return handle_auth_options()
        
        data = request.json
        prompt = data.get("prompt")
        
        if not prompt:
            return jsonify({
                "error": "Missing prompt in request body"
            }), 400
        
        # Use the exact syntax provided
        from openai import OpenAI
        client = OpenAI()
        
        result = client.responses.create(
            model="gpt-5-mini",
            input=prompt,
            reasoning={ "effort": "low" },
            text={ "verbosity": "low" },
        )
        
        return jsonify({
            "success": True,
            "output_text": result.output_text,
            "model": "gpt-5"
        })
        
    except Exception as e:
        print(f"❌ Error in test5: {e}")
        return jsonify({
            "error": "Failed to generate response",
            "detail": str(e)
        }), 500

# ======= ADMIN ENDPOINTS =======
# Comprehensive admin dashboard with user management, company management, and system statistics

@app.route("/admin/dashboard", methods=["GET"])
@require_admin
def admin_dashboard():
    """Get admin dashboard statistics and overview."""
    try:
        # User statistics
        total_users = User.query.count()
        active_users = User.query.filter_by(is_active=True).count()
        admin_users = User.query.filter_by(is_admin=True).count()
        users_this_month = User.query.filter(
            User.created_at >= datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        ).count()
        
        # Company statistics
        total_companies = SaasCompany.query.count()
        active_companies = SaasCompany.query.filter_by(status='active').count()
        companies_this_month = SaasCompany.query.filter(
            SaasCompany.created_at >= datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        ).count()
        
        # Token statistics
        total_tokens_remaining = db.session.query(db.func.sum(User.tokens_remaining)).scalar() or 0
        total_tokens_used = db.session.query(db.func.sum(User.tokens_used)).scalar() or 0
        total_tokens_purchased = db.session.query(db.func.sum(User.tokens_purchased)).scalar() or 0
        
        # Subscription statistics
        active_subscriptions = User.query.filter_by(subscription_status='active').count()
        canceled_subscriptions = User.query.filter_by(subscription_status='canceled').count()
        
        # Recent activity
        recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
        recent_companies = SaasCompany.query.order_by(SaasCompany.created_at.desc()).limit(5).all()
        
        return jsonify({
            "success": True,
            "dashboard": {
                "users": {
                    "total": total_users,
                    "active": active_users,
                    "admins": admin_users,
                    "new_this_month": users_this_month
                },
                "companies": {
                    "total": total_companies,
                    "active": active_companies,
                    "new_this_month": companies_this_month
                },
                "tokens": {
                    "remaining": total_tokens_remaining,
                    "used": total_tokens_used,
                    "purchased": total_tokens_purchased
                },
                "subscriptions": {
                    "active": active_subscriptions,
                    "canceled": canceled_subscriptions
                },
                "recent_users": [user.to_dict() for user in recent_users],
                "recent_companies": [company.to_dict() for company in recent_companies]
            }
        })
        
    except Exception as e:
        print(f"❌ Error in admin dashboard: {e}")
        return jsonify({
            "error": "Failed to get dashboard data",
            "detail": str(e)
        }), 500

@app.route("/admin/users", methods=["GET"])
@require_admin
def admin_get_users():
    """Get all users with pagination and filtering."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '')
        status = request.args.get('status', '')  # active, inactive, all
        admin_only = request.args.get('admin_only', 'false').lower() == 'true'
        
        # Build query
        query = User.query
        
        # Apply filters
        if search:
            query = query.filter(
                db.or_(
                    User.username.contains(search),
                    User.email.contains(search)
                )
            )
        
        if status == 'active':
            query = query.filter_by(is_active=True)
        elif status == 'inactive':
            query = query.filter_by(is_active=False)
        
        if admin_only:
            query = query.filter_by(is_admin=True)
        
        # Apply pagination
        pagination = query.order_by(User.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        users = pagination.items
        
        return jsonify({
            "success": True,
            "users": [user.to_dict() for user in users],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": pagination.total,
                "pages": pagination.pages,
                "has_next": pagination.has_next,
                "has_prev": pagination.has_prev
            }
        })
        
    except Exception as e:
        print(f"❌ Error getting users: {e}")
        return jsonify({
            "error": "Failed to get users",
            "detail": str(e)
        }), 500

@app.route("/admin/users/<int:user_id>", methods=["GET"])
@require_admin
def admin_get_user(user_id):
    """Get detailed information about a specific user."""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                "error": "User not found"
            }), 404
        
        # Get additional user data
        active_sessions = UserSession.query.filter_by(
            user_id=user.id, 
            is_active=True
        ).filter(UserSession.expires_at > datetime.utcnow()).count()
        
        total_bookmarks = UserBookmark.query.filter_by(user_id=user.id).count()
        total_searches = UserSearchHistory.query.filter_by(user_id=user.id).count()
        
        user_data = user.to_dict()
        user_data.update({
            "active_sessions": active_sessions,
            "total_bookmarks": total_bookmarks,
            "total_searches": total_searches,
            "subscription_status": user.subscription_status,
            "subscription_end_date": user.subscription_end_date.isoformat() if user.subscription_end_date else None,
            "stripe_customer_id": user.stripe_customer_id
        })
        
        return jsonify({
            "success": True,
            "user": user_data
        })
        
    except Exception as e:
        print(f"❌ Error getting user: {e}")
        return jsonify({
            "error": "Failed to get user",
            "detail": str(e)
        }), 500

@app.route("/admin/users", methods=["POST"])
@require_admin
def admin_create_user():
    """Create a new user with full control over subscription and access (admin only)."""
    try:
        data = request.json
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        is_admin = data.get('is_admin', False)
        tokens_remaining = data.get('tokens_remaining', 0)
        
        # Validate required fields
        if not all([username, email, password]):
            return jsonify({
                "error": "Missing required fields: username, email, password"
            }), 400
        
        # Validate input
        username_valid, username_msg = validate_username(username)
        if not username_valid:
            return jsonify({"error": username_msg}), 400
        
        if not validate_email(email):
            return jsonify({"error": "Invalid email format"}), 400
        
        password_valid, password_msg = validate_password(password)
        if not password_valid:
            return jsonify({"error": password_msg}), 400
        
        # Check if user already exists
        if User.query.filter_by(username=username).first():
            return jsonify({"error": "Username already exists"}), 400
        
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "Email already registered"}), 400
        
        # Validate subscription tier
        valid_tiers = ['none', 'starter', 'business', 'enterprise']
        subscription_tier = data.get('subscription_tier', 'none')
        if subscription_tier not in valid_tiers:
            return jsonify({"error": f"Invalid subscription tier. Must be one of: {', '.join(valid_tiers)}"}), 400
        
        # Validate subscription status
        valid_statuses = ['none', 'active', 'canceled', 'past_due', 'unpaid']
        subscription_status = data.get('subscription_status', 'none')
        if subscription_status not in valid_statuses:
            return jsonify({"error": f"Invalid subscription status. Must be one of: {', '.join(valid_statuses)}"}), 400
        
        # Validate subscription interval
        valid_intervals = ['monthly', 'annually']
        subscription_interval = data.get('subscription_interval', 'monthly')
        if subscription_interval not in valid_intervals:
            return jsonify({"error": f"Invalid subscription interval. Must be one of: {', '.join(valid_intervals)}"}), 400
        
        # Set subscription end date if active
        subscription_end_date = None
        if subscription_status == 'active':
            if subscription_interval == 'monthly':
                subscription_end_date = datetime.utcnow() + timedelta(days=30)
            elif subscription_interval == 'annually':
                subscription_end_date = datetime.utcnow() + timedelta(days=365)
        
        # Set lovable prompts based on tier
        lovable_prompts_remaining = data.get('lovable_prompts_remaining', 0)
        if subscription_tier == 'starter':
            lovable_prompts_remaining = data.get('lovable_prompts_remaining', 30)
        elif subscription_tier == 'business':
            lovable_prompts_remaining = data.get('lovable_prompts_remaining', 100)
        elif subscription_tier == 'enterprise':
            lovable_prompts_remaining = data.get('lovable_prompts_remaining', 999999)  # Unlimited
        
        # Create user with comprehensive settings
        user = User(
            username=username,
            email=email,
            is_admin=is_admin,
            tokens_remaining=tokens_remaining,
            tokens_purchased=tokens_remaining,
            subscription_tier=subscription_tier,
            subscription_status=subscription_status,
            subscription_interval=subscription_interval,
            subscription_end_date=subscription_end_date,
            lovable_prompts_remaining=lovable_prompts_remaining,
            auth_provider=data.get('auth_provider', 'local')
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        print(f"✅ Admin created user: {user.email} with tier: {subscription_tier}")
        
        return jsonify({
            "success": True,
            "user": user.to_dict(),
            "message": f"User created successfully with {subscription_tier} plan",
            "subscription_details": {
                "tier": subscription_tier,
                "status": subscription_status,
                "interval": subscription_interval,
                "end_date": subscription_end_date.isoformat() if subscription_end_date else None,
                "concurrent_sessions": get_tier_session_limit(subscription_tier),
                "lovable_prompts": lovable_prompts_remaining
            }
        })
        
    except Exception as e:
        print(f"❌ Error creating user: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to create user",
            "detail": str(e)
        }), 500

def get_tier_session_limit(tier):
    """Get the concurrent session limit for a subscription tier."""
    tier_limits = {
        'none': 1,
        'starter': 1,
        'business': 2,
        'enterprise': 4
    }
    return tier_limits.get(tier, 1)

@app.route("/admin/users/<int:user_id>", methods=["PUT"])
@require_admin
def admin_update_user(user_id):
    """Update user information (admin only)."""
    print(f"ADMIN UPDATE ENDPOINT CALLED for user_id: {user_id}")
    print(f"Request data: {request.get_json()}")
    
    try:
        user = User.query.get(user_id)
        if not user:
            print(f"User {user_id} not found")
            return jsonify({
                "error": "User not found"
            }), 404
        
        print(f"Found user: {user.username} (ID: {user.id})")
        print(f"Current subscription_tier: {user.subscription_tier}")
        
        data = request.json
        
        # Update fields if provided
        if 'username' in data:
            username_valid, username_msg = validate_username(data['username'])
            if not username_valid:
                return jsonify({"error": username_msg}), 400
            
            existing_user = User.query.filter_by(username=data['username']).first()
            if existing_user and existing_user.id != user_id:
                return jsonify({"error": "Username already exists"}), 400
            
            user.username = data['username']
        
        if 'email' in data:
            if not validate_email(data['email']):
                return jsonify({"error": "Invalid email format"}), 400
            
            existing_user = User.query.filter_by(email=data['email']).first()
            if existing_user and existing_user.id != user_id:
                return jsonify({"error": "Email already registered"}), 400
            
            user.email = data['email']
        
        if 'password' in data and data['password']:
            password_valid, password_msg = validate_password(data['password'])
            if not password_valid:
                return jsonify({"error": password_msg}), 400
            user.set_password(data['password'])
        
        if 'is_admin' in data:
            user.is_admin = bool(data['is_admin'])
        
        if 'is_active' in data:
            user.is_active = bool(data['is_active'])
        
        if 'tokens_remaining' in data:
            user.tokens_remaining = int(data['tokens_remaining'])
        
        if 'tokens_used' in data:
            user.tokens_used = int(data['tokens_used'])
        
        if 'tokens_purchased' in data:
            user.tokens_purchased = int(data['tokens_purchased'])
        
        if 'subscription_tier' in data:
            valid_tiers = ['none', 'starter', 'business', 'enterprise']
            if data['subscription_tier'] not in valid_tiers:
                return jsonify({"error": f"Invalid subscription tier. Must be one of: {', '.join(valid_tiers)}"}), 400
            
            print(f"Updating subscription_tier from '{user.subscription_tier}' to '{data['subscription_tier']}'")
            user.subscription_tier = data['subscription_tier']
            print(f"After assignment: user.subscription_tier = '{user.subscription_tier}'")
        
        if 'subscription_status' in data:
            valid_statuses = ['none', 'active', 'canceled', 'past_due', 'unpaid']
            if data['subscription_status'] not in valid_statuses:
                return jsonify({"error": f"Invalid subscription status. Must be one of: {', '.join(valid_statuses)}"}), 400
            user.subscription_status = data['subscription_status']
        
        if 'subscription_interval' in data:
            valid_intervals = ['monthly', 'annually']
            if data['subscription_interval'] not in valid_intervals:
                return jsonify({"error": f"Invalid subscription interval. Must be one of: {', '.join(valid_intervals)}"}), 400
            user.subscription_interval = data['subscription_interval']
        
        print(f"Before commit: user.subscription_tier = '{user.subscription_tier}'")
        db.session.commit()
        print(f"After commit: user.subscription_tier = '{user.subscription_tier}'")
        
        # Refresh the user object to get the latest data from database
        db.session.refresh(user)
        print(f"After refresh: user.subscription_tier = '{user.subscription_tier}'")
        
        return jsonify({
            "success": True,
            "user": user.to_dict(),
            "message": "User updated successfully"
        })
        
    except Exception as e:
        print(f"❌ Error updating user: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to update user",
            "detail": str(e)
        }), 500

@app.route("/admin/users/<int:user_id>", methods=["DELETE"])
@require_admin
def admin_delete_user(user_id):
    """Delete a user (admin only)."""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                "error": "User not found"
            }), 404
        
        # Prevent deleting the last admin
        if user.is_admin:
            admin_count = User.query.filter_by(is_admin=True).count()
            if admin_count <= 1:
                return jsonify({
                    "error": "Cannot delete the last admin user"
                }), 400
        
        # Delete user (cascade will handle related data)
        db.session.delete(user)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "User deleted successfully"
        })
        
    except Exception as e:
        print(f"❌ Error deleting user: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to delete user",
            "detail": str(e)
        }), 500

@app.route("/admin/companies", methods=["GET"])
@require_admin
def admin_get_companies():
    """Get all companies with pagination and filtering."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '')
        status = request.args.get('status', '')  # active, inactive, all
        saas_type = request.args.get('saas_type', '')  # B2B, B2C, Unknown
        
        # Build query
        query = SaasCompany.query
        
        # Apply filters
        if search:
            query = query.filter(
                db.or_(
                    SaasCompany.domain.contains(search),
                    SaasCompany.company_name.contains(search)
                )
            )
        
        if status == 'active':
            query = query.filter_by(status='active')
        elif status == 'inactive':
            query = query.filter_by(status='inactive')
        
        if saas_type:
            query = query.filter_by(saas_type=saas_type)
        
        # Apply pagination
        pagination = query.order_by(SaasCompany.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        companies = pagination.items
        
        # Add current category to each company
        companies_with_category = []
        for company in companies:
            company_data = company.to_dict()
            
            # Extract current category from AI analysis data
            current_category = None
            if company.ai_analysis and isinstance(company.ai_analysis, dict):
                # First check general_data.categories[0].category (primary category)
                general_data = company.ai_analysis.get('general_data', {})
                if general_data and isinstance(general_data, dict):
                    categories = general_data.get('categories', [])
                    if categories and len(categories) > 0 and isinstance(categories[0], dict):
                        current_category = categories[0].get('category')
                
                # Fallback to benchmark_data.category if not found in general_data
                if not current_category:
                    metrics = company.ai_analysis.get('metrics', {})
                    if metrics and isinstance(metrics, dict):
                        benchmark_data = metrics.get('benchmark_data', {})
                        if benchmark_data and isinstance(benchmark_data, dict):
                            current_category = benchmark_data.get('category')
            
            company_data['current_category'] = current_category
            companies_with_category.append(company_data)
        
        return jsonify({
            "success": True,
            "companies": companies_with_category,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": pagination.total,
                "pages": pagination.pages,
                "has_next": pagination.has_next,
                "has_prev": pagination.has_prev
            }
        })
        
    except Exception as e:
        print(f"❌ Error getting companies: {e}")
        return jsonify({
            "error": "Failed to get companies",
            "detail": str(e)
        }), 500

@app.route("/admin/companies/<int:company_id>", methods=["GET"])
@require_admin
def admin_get_company(company_id):
    """Get detailed information about a specific company."""
    try:
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({
                "error": "Company not found"
            }), 404
        
        # Extract current category from AI analysis data
        current_category = None
        if company.ai_analysis and isinstance(company.ai_analysis, dict):
            # First check general_data.categories[0].category (primary category)
            general_data = company.ai_analysis.get('general_data', {})
            if general_data and isinstance(general_data, dict):
                categories = general_data.get('categories', [])
                if categories and len(categories) > 0 and isinstance(categories[0], dict):
                    current_category = categories[0].get('category')
            
            # Fallback to benchmark_data.category if not found in general_data
            if not current_category:
                metrics = company.ai_analysis.get('metrics', {})
                if metrics and isinstance(metrics, dict):
                    benchmark_data = metrics.get('benchmark_data', {})
                    if benchmark_data and isinstance(benchmark_data, dict):
                        current_category = benchmark_data.get('category')
        
        company_data = company.to_dict()
        company_data['current_category'] = current_category
        
        return jsonify({
            "success": True,
            "company": company_data
        })
        
    except Exception as e:
        print(f"❌ Error getting company: {e}")
        return jsonify({
            "error": "Failed to get company",
            "detail": str(e)
        }), 500

@app.route("/admin/categories", methods=["GET"])
@require_admin
def admin_get_categories():
    """Get all available business categories for admin use."""
    try:
        return jsonify({
            "success": True,
            "categories": BUSINESS_CATEGORIES,
            "total": len(BUSINESS_CATEGORIES)
        })
        
    except Exception as e:
        print(f"❌ Error getting categories: {e}")
        return jsonify({
            "error": "Failed to get categories",
            "detail": str(e)
        }), 500

@app.route("/admin/companies/<int:company_id>", methods=["PUT"])
@require_admin
def admin_update_company(company_id):
    """Update company information (admin only)."""
    try:
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({
                "error": "Company not found"
            }), 404
        
        data = request.json
        
        # Update fields if provided
        if 'company_name' in data:
            company.company_name = data['company_name']
        
        if 'status' in data:
            company.status = data['status']
        
        if 'saas_type' in data:
            company.saas_type = data['saas_type']
        
        # Handle category update - this updates the AI analysis data
        if 'category' in data:
            new_category = data['category']
            
            # Validate category exists in our list
            if new_category not in BUSINESS_CATEGORIES:
                return jsonify({
                    "error": f"Invalid category. Must be one of: {', '.join(BUSINESS_CATEGORIES)}"
                }), 400
            
            # Update the category in AI analysis data
            if company.ai_analysis is None:
                company.ai_analysis = {}
            
            # Update metrics.benchmark_data.category
            if 'metrics' not in company.ai_analysis:
                company.ai_analysis['metrics'] = {}
            
            if 'benchmark_data' not in company.ai_analysis['metrics']:
                company.ai_analysis['metrics']['benchmark_data'] = {}
            
            # Update the category in benchmark_data
            company.ai_analysis['metrics']['benchmark_data']['category'] = new_category
            
            # Update the first category in general_data.categories array
            if 'general_data' not in company.ai_analysis:
                company.ai_analysis['general_data'] = {}
            
            if 'categories' not in company.ai_analysis['general_data']:
                company.ai_analysis['general_data']['categories'] = []
            
            # Update the first category (highest certainty) to the new category
            if len(company.ai_analysis['general_data']['categories']) > 0:
                # Update the first category with the new category and keep the same certainty
                old_certainty = company.ai_analysis['general_data']['categories'][0].get('certainty', 100.0)
                company.ai_analysis['general_data']['categories'][0] = {
                    "category": new_category,
                    "certainty": old_certainty
                }
            else:
                # If no categories exist, create the first one
                company.ai_analysis['general_data']['categories'] = [
                    {
                        "category": new_category,
                        "certainty": 100.0
                    }
                ]
            
            # Also update the SaaS type based on the new category
            if new_category in BUSINESS_CATEGORIES_BENCHMARKS:
                company.saas_type = BUSINESS_CATEGORIES_BENCHMARKS[new_category].get("type", "Unknown")
            
            print(f"✅ Updated company {company.domain} category to: {new_category}")
            print(f"   - Updated benchmark_data.category: {new_category}")
            print(f"   - Updated general_data.categories[0].category: {new_category}")
            print(f"   - Updated saas_type: {company.saas_type}")
        
        if 'ai_analysis' in data:
            company.ai_analysis = data['ai_analysis']
        
        if 'apify_data' in data:
            company.apify_data = data['apify_data']
        
        company.last_updated = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "company": company.to_dict(),
            "message": "Company updated successfully"
        })
        
    except Exception as e:
        print(f"❌ Error updating company: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to update company",
            "detail": str(e)
        }), 500

@app.route("/admin/companies/<int:company_id>", methods=["DELETE"])
@require_admin
def admin_delete_company(company_id):
    """Delete a company (admin only)."""
    try:
        company = SaasCompany.query.get(company_id)
        if not company:
            return jsonify({
                "error": "Company not found"
            }), 404
        
        # Delete company (cascade will handle related data)
        db.session.delete(company)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Company deleted successfully"
        })
        
    except Exception as e:
        print(f"❌ Error deleting company: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to delete company",
            "detail": str(e)
        }), 500

@app.route("/admin/system/stats", methods=["GET"])
@require_admin
def admin_system_stats():
    """Get comprehensive system statistics for admin dashboard."""
    try:
        # Database statistics
        total_users = User.query.count()
        total_companies = SaasCompany.query.count()
        total_sessions = UserSession.query.count()
        total_bookmarks = UserBookmark.query.count()
        total_searches = UserSearchHistory.query.count()
        
        # Active sessions
        active_sessions = UserSession.query.filter_by(is_active=True).filter(
            UserSession.expires_at > datetime.utcnow()
        ).count()
        
        # Token statistics
        total_tokens_remaining = db.session.query(db.func.sum(User.tokens_remaining)).scalar() or 0
        total_tokens_used = db.session.query(db.func.sum(User.tokens_used)).scalar() or 0
        total_tokens_purchased = db.session.query(db.func.sum(User.tokens_purchased)).scalar() or 0
        
        # Subscription statistics with tier breakdown
        subscription_stats = db.session.query(
            User.subscription_status,
            db.func.count(User.id)
        ).group_by(User.subscription_status).all()
        
        subscription_tier_stats = db.session.query(
            User.subscription_tier,
            db.func.count(User.id)
        ).group_by(User.subscription_tier).all()
        
        # Company type and category statistics
        company_type_stats = db.session.query(
            SaasCompany.saas_type,
            db.func.count(SaasCompany.id)
        ).group_by(SaasCompany.saas_type).all()
        
        # Get company categories from standardized_category field
        company_categories = {}
        companies_with_categories = SaasCompany.query.filter(
            SaasCompany.standardized_category.isnot(None)
        ).all()
        
        for company in companies_with_categories:
            if company.standardized_category and isinstance(company.standardized_category, dict):
                category_name = company.standardized_category.get('name', 'Unknown')
                if category_name not in company_categories:
                    company_categories[category_name] = 0
                company_categories[category_name] += 1
        
        # Recent activity (last 7 days)
        week_ago = datetime.utcnow() - timedelta(days=7)
        new_users_week = User.query.filter(User.created_at >= week_ago).count()
        new_companies_week = SaasCompany.query.filter(SaasCompany.created_at >= week_ago).count()
        
        # User activity statistics
        active_users_week = User.query.filter(User.last_login >= week_ago).count()
        
        # Convert subscription stats to dict, handling None values
        subscription_dict = {}
        for status, count in subscription_stats:
            key = status if status is not None else "none"
            subscription_dict[key] = count
        
        # Convert subscription tier stats to dict
        subscription_tier_dict = {}
        for tier, count in subscription_tier_stats:
            key = tier if tier is not None else "none"
            subscription_tier_dict[key] = count
        
        # Convert company type stats to dict, handling None values
        company_type_dict = {}
        for saas_type, count in company_type_stats:
            key = saas_type if saas_type is not None else "unknown"
            company_type_dict[key] = count
        
        # Top company categories (limit to top 10)
        sorted_categories = sorted(company_categories.items(), key=lambda x: x[1], reverse=True)[:10]
        top_categories = dict(sorted_categories)
        
        return jsonify({
            "success": True,
            "stats": {
                "database": {
                    "total_users": total_users,
                    "total_companies": total_companies,
                    "total_sessions": total_sessions,
                    "total_bookmarks": total_bookmarks,
                    "total_searches": total_searches,
                    "active_sessions": active_sessions
                },
                "tokens": {
                    "remaining": total_tokens_remaining,
                    "used": total_tokens_used,
                    "purchased": total_tokens_purchased
                },
                "subscriptions": {
                    "by_status": subscription_dict,
                    "by_tier": subscription_tier_dict
                },
                "companies": {
                    "by_type": company_type_dict,
                    "by_category": top_categories,
                    "total_categorized": sum(company_categories.values())
                },
                "recent_activity": {
                    "new_users_week": new_users_week,
                    "new_companies_week": new_companies_week,
                    "active_users_week": active_users_week
                }
            }
        })
        
    except Exception as e:
        print(f"❌ Error getting system stats: {e}")
        return jsonify({
            "error": "Failed to get system statistics",
            "detail": str(e)
        }), 500

@app.route("/admin/system/cleanup", methods=["POST"])
@require_admin
def admin_system_cleanup():
    """Perform system cleanup tasks."""
    try:
        data = request.json
        cleanup_type = data.get('type', 'all')
        
        results = {}
        
        if cleanup_type in ['sessions', 'all']:
            # Clean up expired sessions
            expired_sessions = UserSession.query.filter(
                UserSession.expires_at < datetime.utcnow()
            ).all()
            
            for session in expired_sessions:
                session.is_active = False
            
            db.session.commit()
            results['expired_sessions_cleaned'] = len(expired_sessions)
        
        if cleanup_type in ['duplicates', 'all']:
            # Clean up duplicate companies (keep the oldest)
            duplicates = db.session.query(
                SaasCompany.domain,
                db.func.count(SaasCompany.id)
            ).group_by(SaasCompany.domain).having(
                db.func.count(SaasCompany.id) > 1
            ).all()
            
            cleaned_duplicates = 0
            for domain, count in duplicates:
                companies = SaasCompany.query.filter_by(domain=domain).order_by(SaasCompany.created_at).all()
                # Keep the oldest, delete the rest
                for company in companies[1:]:
                    db.session.delete(company)
                    cleaned_duplicates += 1
            
            db.session.commit()
            results['duplicate_companies_cleaned'] = cleaned_duplicates
        
        return jsonify({
            "success": True,
            "cleanup_results": results,
            "message": "System cleanup completed"
        })
        
    except Exception as e:
        print(f"❌ Error in system cleanup: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to perform system cleanup",
            "detail": str(e)
        }), 500

@app.route("/admin/users/<int:user_id>/sessions", methods=["GET"])
@require_admin
def admin_get_user_sessions(user_id):
    """Get all sessions for a specific user."""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                "error": "User not found"
            }), 404
        
        sessions = UserSession.query.filter_by(user_id=user_id).order_by(
            UserSession.created_at.desc()
        ).all()
        
        return jsonify({
            "success": True,
            "sessions": [{
                "id": session.id,
                "session_token": session.session_token[:20] + "..." if session.session_token else None,
                "created_at": session.created_at.isoformat() if session.created_at else None,
                "expires_at": session.expires_at.isoformat() if session.expires_at else None,
                "is_active": session.is_active,
                "ip_address": session.ip_address,
                "user_agent": session.user_agent
            } for session in sessions]
        })
        
    except Exception as e:
        print(f"❌ Error getting user sessions: {e}")
        return jsonify({
            "error": "Failed to get user sessions",
            "detail": str(e)
        }), 500

@app.route("/admin/users/<int:user_id>/sessions", methods=["DELETE"])
@require_admin
def admin_revoke_user_sessions(user_id):
    """Revoke all sessions for a specific user."""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                "error": "User not found"
            }), 404
        
        sessions = UserSession.query.filter_by(
            user_id=user_id,
            is_active=True
        ).all()
        
        for session in sessions:
            session.is_active = False
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Revoked {len(sessions)} active sessions",
            "sessions_revoked": len(sessions)
        })
        
    except Exception as e:
        print(f"❌ Error revoking user sessions: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to revoke user sessions",
            "detail": str(e)
        }), 500

@app.route("/admin/sessions/invalidate-all", methods=["POST"])
@require_admin
def admin_invalidate_all_sessions():
    """
    Invalidate ALL session tokens system-wide (both user sessions and affiliate sessions).
    This is a critical security action that will log out all users and affiliates.
    """
    try:
        from models import AffiliateSession
        
        # Get counts before invalidation
        active_user_sessions = UserSession.query.filter_by(is_active=True).count()
        active_affiliate_sessions = AffiliateSession.query.filter_by(is_active=True).count()
        
        print(f"🔒 CRITICAL: Invalidating ALL sessions system-wide")
        print(f"   - Active user sessions: {active_user_sessions}")
        print(f"   - Active affiliate sessions: {active_affiliate_sessions}")
        
        # Invalidate all user sessions
        user_sessions = UserSession.query.filter_by(is_active=True).all()
        for session in user_sessions:
            session.is_active = False
        
        # Invalidate all affiliate sessions
        affiliate_sessions = AffiliateSession.query.filter_by(is_active=True).all()
        for session in affiliate_sessions:
            session.is_active = False
        
        # Commit all changes
        db.session.commit()
        
        total_invalidated = active_user_sessions + active_affiliate_sessions
        
        print(f"✅ Successfully invalidated {total_invalidated} sessions")
        print(f"   - User sessions: {active_user_sessions}")
        print(f"   - Affiliate sessions: {active_affiliate_sessions}")
        
        return jsonify({
            "success": True,
            "message": f"Successfully invalidated all {total_invalidated} active sessions",
            "details": {
                "user_sessions_invalidated": active_user_sessions,
                "affiliate_sessions_invalidated": active_affiliate_sessions,
                "total_invalidated": total_invalidated
            }
        })
        
    except Exception as e:
        print(f"❌ Error invalidating all sessions: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to invalidate all sessions",
            "detail": str(e)
        }), 500

# ======= Google OAuth Routes =======
@app.route("/auth/google", methods=["POST", "OPTIONS"])
def google_auth_redirect():
    """Redirect /auth/google to /auth/google/login for compatibility."""
    if request.method == "OPTIONS":
        return handle_auth_options()
    
    print(f"🔍 Google auth redirect called with data: {request.get_json()}")
    
    try:
        # Forward the request to the login endpoint
        return google_login()
    except ImportError as e:
        # Fallback if Google OAuth dependencies are not installed
        return jsonify({
            'error': 'Google OAuth not configured',
            'message': 'Google OAuth dependencies are not installed. Please install google-auth, google-auth-oauthlib, and google-auth-httplib2.',
            'detail': str(e)
        }), 503
    except Exception as e:
        print(f"❌ Error in google_auth_redirect: {e}")
        return jsonify({
            'error': 'Google OAuth error',
            'message': str(e)
        }), 500

@app.route("/auth/google/login", methods=["POST", "OPTIONS"])
def google_login():
    """Handle Google OAuth login/signup with ID token."""
    if request.method == "OPTIONS":
        return handle_auth_options()
    
    print(f"🔍 Google login called with method: {request.method}")
    print(f"🔍 Content-Type: {request.headers.get('Content-Type')}")

    try:
        # Handle both JSON and direct token in body
        if request.headers.get('Content-Type') == 'application/json':
            data = request.get_json()
            print(f"🔍 JSON data received: {data}")

            if not data:
                print("❌ No JSON data provided")
                return jsonify({'error': 'No data provided'}), 400

            # Try different possible field names for the token
            google_token = data.get('id_token') or data.get('token') or data.get('idToken') or data.get('credential')
        else:
            # Handle direct token in request body (plain text)
            google_token = request.get_data(as_text=True).strip()
            print(f"🔍 Raw token received: {google_token[:50]}...")

        if not google_token:
            print(f"❌ No token found. Content-Type: {request.headers.get('Content-Type')}")
            return jsonify({'error': 'Google ID token required. Send as JSON with id_token field or as plain text'}), 400
        
        # Authenticate with Google token
        success, result = authenticate_google_token(google_token)
        
        if success:
            # Extract UTM parameters
            from affiliate_tracking import extract_utm_params
            utm_params = extract_utm_params()

            return jsonify({
                'success': True,
                'message': 'Google authentication successful',
                'user': result['user'],
                'session_token': result['session_token'],
                'expires_at': result['expires_at']
            }), 200
        else:
            return jsonify({
                'error': 'Google authentication failed',
                'message': result
            }), 400
            
    except ImportError as e:
        # Fallback if Google OAuth dependencies are not installed
        return jsonify({
            'error': 'Google OAuth not configured',
            'message': 'Google OAuth dependencies are not installed. Please install google-auth, google-auth-oauthlib, and google-auth-httplib2.',
            'detail': str(e)
        }), 503
    except Exception as e:
        print(f"Error in Google login: {e}")
        return jsonify({
            'error': 'Internal server error',
            'message': 'An error occurred during Google authentication'
        }), 500

@app.route("/auth/google/url", methods=["GET", "OPTIONS"])
def get_google_auth_url():
    """Get Google OAuth authorization URL for frontend redirect flow."""
    if request.method == "OPTIONS":
        return handle_auth_options()
    
    try:
        from google_oauth import get_google_auth_url
        auth_url, state = get_google_auth_url()
        
        return jsonify({
            'success': True,
            'auth_url': auth_url,
            'state': state
        }), 200
        
    except Exception as e:
        print(f"Error getting Google auth URL: {e}")
        return jsonify({
            'error': 'Failed to generate Google auth URL',
            'message': str(e)
        }), 500

@app.route("/auth/google/callback", methods=["GET", "OPTIONS"])
def google_callback():
    """Handle Google OAuth callback (for server-side flow)."""
    if request.method == "OPTIONS":
        return handle_auth_options()
    
    try:
        code = request.args.get('code')
        state = request.args.get('state')
        
        if not code:
            return jsonify({'error': 'Authorization code not provided'}), 400
        
        from google_oauth import exchange_code_for_token
        google_data = exchange_code_for_token(code)
        
        if not google_data.get('verified'):
            return jsonify({'error': 'Invalid authorization code'}), 400
        
        # Authenticate with Google data
        success, result = authenticate_google_token(google_data)
        
        if success:
            # Redirect to frontend with session token
            frontend_url = request.args.get('redirect_uri', 'http://localhost:3000')
            return redirect(f"{frontend_url}?token={result['session_token']}&user={result['user']['id']}")
        else:
            return jsonify({
                'error': 'Google authentication failed',
                'message': result
            }), 400
            
    except Exception as e:
        print(f"Error in Google callback: {e}")
        return jsonify({
            'error': 'Internal server error',
            'message': 'An error occurred during Google callback'
        }), 500

@app.route("/auth/google/debug", methods=["POST", "OPTIONS"])
def google_debug():
    """Debug endpoint to test Google OAuth data format."""
    if request.method == "OPTIONS":
        return handle_auth_options()
    
    try:
        print(f"🔍 Debug endpoint called")
        print(f"📝 Headers: {dict(request.headers)}")
        print(f"📝 Data: {request.get_json()}")
        print(f"📝 Content-Type: {request.content_type}")
        
        return jsonify({
            'success': True,
            'message': 'Debug data received',
            'headers': dict(request.headers),
            'data': request.get_json(),
            
            'content_type': request.content_type
        }), 200
        
    except Exception as e:
        print(f"❌ Error in debug endpoint: {e}")
        return jsonify({
            'error': 'Debug error',
            'message': str(e)
        }), 500

# ======= Session Management Endpoints =======
@app.route("/user/sessions", methods=["GET", "OPTIONS"])
def get_user_sessions():
    """Get user's current session information and limits based on subscription tier."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual GET request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    try:
        from auth import get_user_session_info
        session_info = get_user_session_info(user)
        
        if not session_info:
            return jsonify({
                'error': 'Failed to get session information'
            }), 500
        
        return jsonify({
            "success": True,
            "session_info": session_info
        })
        
    except Exception as e:
        print(f"❌ Error getting user sessions: {e}")
        return jsonify({
            "error": "Failed to get session information",
            "detail": str(e)
        }), 500

@app.route("/user/sessions/revoke", methods=["POST", "OPTIONS"])
def revoke_user_session():
    """Revoke a specific session for the user."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual POST request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    try:
        data = request.json
        session_id = data.get('session_id')
        
        if not session_id:
            return jsonify({
                'error': 'Session ID is required'
            }), 400
        
        # Find and revoke the specific session
        session = UserSession.query.filter_by(
            id=session_id,
            user_id=user.id,
            is_active=True
        ).first()
        
        if not session:
            return jsonify({
                'error': 'Session not found or not accessible'
            }), 404
        
        # Revoke the session
        session.is_active = False
        db.session.commit()
        
        print(f"🔄 User {user.id} revoked session {session_id}")
        
        return jsonify({
            "success": True,
            "message": "Session revoked successfully"
        })
        
    except Exception as e:
        print(f"❌ Error revoking user session: {e}")
        return jsonify({
            "error": "Failed to revoke session",
            "detail": str(e)
        }), 500

@app.route("/user/sessions/revoke-all", methods=["POST", "OPTIONS"])
def revoke_all_user_sessions():
    """Revoke all sessions for the user except the current one."""
    if request.method == "OPTIONS":
        response = make_response("", 204)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # Require auth for actual POST request
    session_token = request.headers.get('Authorization')
    if session_token and session_token.startswith('Bearer '):
        session_token = session_token[7:]
    
    user = get_user_from_session(session_token)
    if not user:
        return jsonify({
            'error': 'Authentication required',
            'message': 'Please log in to access this resource'
        }), 401
    
    try:
        # Find all active sessions for the user except the current one
        current_session = UserSession.query.filter_by(
            session_token=session_token,
            user_id=user.id,
            is_active=True
        ).first()
        
        if not current_session:
            return jsonify({
                'error': 'Current session not found'
            }), 400
        
        # Revoke all other sessions
        other_sessions = UserSession.query.filter(
            UserSession.user_id == user.id,
            UserSession.is_active == True,
            UserSession.id != current_session.id
        ).all()
        
        revoked_count = 0
        for session in other_sessions:
            session.is_active = False
            revoked_count += 1
        
        db.session.commit()
        
        print(f"🔄 User {user.id} revoked {revoked_count} other sessions")
        
        return jsonify({
            "success": True,
            "message": f"Revoked {revoked_count} other sessions",
            "revoked_count": revoked_count
        })
        
    except Exception as e:
        print(f"❌ Error revoking all user sessions: {e}")
        return jsonify({
            "error": "Failed to revoke sessions",
            "detail": str(e)
        }), 500

# ============================================================================
# COMPREHENSIVE ADMIN ENDPOINTS
# ============================================================================

@app.route("/admin/companies/bulk-update", methods=["POST"])
@require_admin
def admin_bulk_update_companies():
    """Bulk update multiple companies with category and classification data."""
    try:
        data = request.json
        company_ids = data.get('company_ids', [])
        updates = data.get('updates', {})
        
        if not company_ids:
            return jsonify({"error": "company_ids array is required"}), 400
        
        if not updates:
            return jsonify({"error": "updates object is required"}), 400
        
        # Validate updates
        valid_fields = ['status', 'saas_type', 'standardized_category', 'ai_analysis']
        for field in updates.keys():
            if field not in valid_fields:
                return jsonify({"error": f"Invalid field: {field}"}), 400
        
        # Validate standardized_category structure if provided
        if 'standardized_category' in updates:
            category_data = updates['standardized_category']
            if not isinstance(category_data, dict) or 'name' not in category_data:
                return jsonify({"error": "standardized_category must have 'name' field"}), 400
        
        # Process updates
        updated_companies = []
        failed_updates = []
        
        for company_id in company_ids:
            try:
                company = SaasCompany.query.get(company_id)
                if not company:
                    failed_updates.append({
                        "id": company_id,
                        "error": "Company not found"
                    })
                    continue
                
                # Apply updates
                if 'status' in updates:
                    company.status = updates['status']
                
                if 'saas_type' in updates:
                    company.saas_type = updates['saas_type']
                
                if 'standardized_category' in updates:
                    company.standardized_category = updates['standardized_category']
                
                if 'ai_analysis' in updates:
                    company.ai_analysis = updates['ai_analysis']
                
                company.last_updated = datetime.utcnow()
                updated_companies.append(company.domain)
                
            except Exception as e:
                failed_updates.append({
                    "id": company_id,
                    "error": str(e)
                })
        
        # Commit all changes
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Updated {len(updated_companies)} companies",
            "updated_companies": updated_companies,
            "failed_updates": failed_updates,
            "total_processed": len(company_ids)
        })
        
    except Exception as e:
        print(f"❌ Error in bulk company update: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to perform bulk update",
            "detail": str(e)
        }), 500

@app.route("/admin/companies/categories", methods=["GET"])
@require_admin
def admin_get_company_categories():
    """Get all unique company categories with counts for admin management."""
    try:
        # Get all companies with categories
        companies_with_categories = SaasCompany.query.filter(
            SaasCompany.standardized_category.isnot(None)
        ).all()
        
        # Count categories
        category_counts = {}
        category_details = {}
        
        for company in companies_with_categories:
            if company.standardized_category and isinstance(company.standardized_category, dict):
                category_name = company.standardized_category.get('name', 'Unknown')
                category_source = company.standardized_category.get('source', 'Unknown')
                category_saas_type = company.standardized_category.get('saas_type', 'Unknown')
                
                if category_name not in category_counts:
                    category_counts[category_name] = 0
                    category_details[category_name] = {
                        "source": category_source,
                        "saas_type": category_saas_type,
                        "companies": []
                    }
                
                category_counts[category_name] += 1
                category_details[category_name]["companies"].append({
                    "id": company.id,
                    "domain": company.domain,
                    "company_name": company.company_name
                })
        
        # Sort by count
        sorted_categories = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)
        
        return jsonify({
            "success": True,
            "categories": {
                "summary": dict(sorted_categories),
                "details": category_details,
                "total_categorized": sum(category_counts.values()),
                "total_companies": SaasCompany.query.count()
            }
        })
        
    except Exception as e:
        print(f"❌ Error getting company categories: {e}")
        return jsonify({
            "error": "Failed to get company categories",
            "detail": str(e)
        }), 500

@app.route("/admin/companies/search", methods=["GET"])
@require_admin
def admin_search_companies():
    """Advanced company search for admin management."""
    try:
        # Get query parameters
        search = request.args.get('search', '')
        category = request.args.get('category', '')
        saas_type = request.args.get('saas_type', '')
        status = request.args.get('status', '')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        # Build query
        query = SaasCompany.query
        
        # Apply filters
        if search:
            query = query.filter(
                db.or_(
                    SaasCompany.domain.contains(search),
                    SaasCompany.company_name.contains(search)
                )
            )
        
        if category:
            query = query.filter(
                SaasCompany.standardized_category.contains({"name": category})
            )
        
        if saas_type:
            query = query.filter_by(saas_type=saas_type)
        
        if status:
            query = query.filter_by(status=status)
        
        # Pagination
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        companies = pagination.items
        
        return jsonify({
            "success": True,
            "companies": [company.to_dict() for company in companies],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": pagination.total,
                "pages": pagination.pages,
                "has_next": pagination.has_next,
                "has_prev": pagination.has_prev
            }
        })
        
    except Exception as e:
        print(f"❌ Error searching companies: {e}")
        return jsonify({
            "error": "Failed to search companies",
            "detail": str(e)
        }), 500

@app.route("/admin/users/bulk-update", methods=["POST"])
@require_admin
def admin_bulk_update_users():
    """Bulk update multiple users with subscription and access changes."""
    try:
        data = request.json
        user_ids = data.get('user_ids', [])
        updates = data.get('updates', {})
        
        if not user_ids:
            return jsonify({"error": "user_ids array is required"}), 400
        
        if not updates:
            return jsonify({"error": "updates object is required"}), 400
        
        # Validate updates
        valid_fields = ['subscription_tier', 'subscription_status', 'subscription_interval', 
                       'tokens_remaining', 'lovable_prompts_remaining', 'is_active']
        for field in updates.keys():
            if field not in valid_fields:
                return jsonify({"error": f"Invalid field: {field}"}), 400
        
        # Validate subscription tier if provided
        if 'subscription_tier' in updates:
            valid_tiers = ['none', 'starter', 'business', 'enterprise']
            if updates['subscription_tier'] not in valid_tiers:
                return jsonify({"error": f"Invalid subscription tier. Must be one of: {', '.join(valid_tiers)}"}), 400
        
        # Process updates
        updated_users = []
        failed_updates = []
        
        for user_id in user_ids:
            try:
                user = User.query.get(user_id)
                if not user:
                    failed_updates.append({
                        "id": user_id,
                        "error": "User not found"
                    })
                    continue
                
                # Apply updates
                for field, value in updates.items():
                    setattr(user, field, value)
                
                updated_users.append(user.email)
                
            except Exception as e:
                failed_updates.append({
                    "id": user_id,
                    "error": str(e)
                })
        
        # Commit all changes
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": f"Updated {len(updated_users)} users",
            "updated_users": updated_users,
            "failed_updates": failed_updates,
            "total_processed": len(user_ids)
        })
        
    except Exception as e:
        print(f"❌ Error in bulk user update: {e}")
        db.session.rollback()
        return jsonify({
            "error": "Failed to perform bulk update",
            "detail": str(e)
        }), 500

@app.route("/admin/system/health", methods=["GET"])
@require_admin
def admin_system_health():
    """Get comprehensive system health check."""
    try:
        # Database connectivity
        db_status = "healthy"
        try:
            db.session.execute("SELECT 1")
        except Exception as e:
            db_status = f"error: {str(e)}"
        
        # Session health
        total_sessions = UserSession.query.count()
        expired_sessions = UserSession.query.filter(
            UserSession.expires_at < datetime.utcnow()
        ).count()
        
        # User activity
        week_ago = datetime.utcnow() - timedelta(days=7)
        active_users_week = User.query.filter(User.last_login >= week_ago).count()
        total_users = User.query.count()
        
        # Company data health
        companies_with_ai = SaasCompany.query.filter(
            SaasCompany.ai_analysis.isnot(None)
        ).count()
        companies_with_apify = SaasCompany.query.filter(
            SaasCompany.apify_data.isnot(None)
        ).count()
        total_companies = SaasCompany.query.count()
        
        return jsonify({
            "success": True,
            "health": {
                "database": db_status,
                "sessions": {
                    "total": total_sessions,
                    "expired": expired_sessions,
                    "healthy": total_sessions - expired_sessions
                },
                "users": {
                    "total": total_users,
                    "active_week": active_users_week,
                    "activity_rate": round((active_users_week / total_users * 100), 2) if total_users > 0 else 0
                },
                "companies": {
                    "total": total_companies,
                    "with_ai_analysis": companies_with_ai,
                    "with_apify_data": companies_with_apify,
                    "data_coverage": round((max(companies_with_ai, companies_with_apify) / total_companies * 100), 2) if total_companies > 0 else 0
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        })
        
    except Exception as e:
        print(f"❌ Error checking system health: {e}")
        return jsonify({
            "error": "Failed to check system health",
            "detail": str(e)
        }), 500

# ======= GPT Pricing Fetch Task System =======

# Simple in-memory task storage for GPT pricing fetch jobs
gpt_pricing_tasks = {}

def generate_task_id():
    """Generate a unique task ID"""
    return str(uuid.uuid4())

# ======= GPT Pricing Fetch Endpoints =======

@app.route("/gpt_pricing_fetch", methods=["POST", "OPTIONS"])
@require_auth
@require_admin
def gpt_pricing_fetch():
    """Fetch pricing plans from a website using GPT-5-nano with web search (admin only)."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        data = request.json
        if not data or 'website' not in data:
            return jsonify({"error": "Website parameter is required"}), 400

        website_input = data['website'].strip()
        if not website_input:
            return jsonify({"error": "Website cannot be empty"}), 400

        # Normalize the website URL
        website_url = normalize_url(website_input)
        domain = normalize_domain(website_url)

        # Generate task ID
        task_id = generate_task_id()

        # Start the GPT pricing fetch task in background
        def fetch_pricing_task():
            try:
                gpt_pricing_tasks[task_id]['status'] = 'processing'

                # Use GPT-5-nano with web search as specified
                client = get_openai_client()

                prompt = f"""
Extract all subscription or pricing plans from the website: {website_url}.
For each plan, return a JSON array with:
- name
- price
- currency
- period (monthly, annually)
- main features
Return only the JSON array, no extra text.
"""

                print(f"🔄 Starting GPT pricing fetch for {website_url} (task: {task_id})")

                # Make the API call using gpt-5-nano with web search
                response = client.responses.create(
                    model="gpt-5-nano",
                    tools=[{"type": "web_search"}],
                    tool_choice="auto",
                    input=prompt
                )

                # Process the response
                pricing_data = []
                if hasattr(response, 'output_text') and response.output_text:
                    try:
                        # Try to parse as JSON
                        content = response.output_text.strip()
                        if content.startswith("```"):
                            content = re.sub(r"```(?:json)?\s*([\s\S]*?)```", r"\1", content)
                        match = re.search(r"\[.*\]", content, flags=re.DOTALL)
                        if match:
                            content = match.group(0)
                        pricing_data = json.loads(content)

                        # Transform to match current pricing format
                        transformed_data = []
                        for plan in pricing_data:
                            transformed_plan = {
                                "plan_name": plan.get("name", ""),
                                "price": plan.get("price", 0),
                                "currency": plan.get("currency", "$"),
                                "billing_period": plan.get("period", "monthly"),
                                "features": plan.get("main_features", [])  # Fixed: was "main features" (space) but GPT returns "main_features" (underscore)
                            }
                            transformed_data.append(transformed_plan)

                        gpt_pricing_tasks[task_id]['result'] = transformed_data
                        gpt_pricing_tasks[task_id]['status'] = 'completed'
                        print(f"✅ GPT pricing fetch completed for {website_url} (task: {task_id})")

                    except json.JSONDecodeError as e:
                        gpt_pricing_tasks[task_id]['error'] = f"Failed to parse GPT response as JSON: {str(e)}"
                        gpt_pricing_tasks[task_id]['status'] = 'failed'
                        print(f"❌ JSON parsing failed for task {task_id}: {e}")
                    except Exception as e:
                        gpt_pricing_tasks[task_id]['error'] = f"Error processing GPT response: {str(e)}"
                        gpt_pricing_tasks[task_id]['status'] = 'failed'
                        print(f"❌ Error processing GPT response for task {task_id}: {e}")
                else:
                    gpt_pricing_tasks[task_id]['error'] = "No response from GPT API"
                    gpt_pricing_tasks[task_id]['status'] = 'failed'
                    print(f"❌ No response from GPT API for task {task_id}")

            except Exception as e:
                gpt_pricing_tasks[task_id]['error'] = f"GPT API error: {str(e)}"
                gpt_pricing_tasks[task_id]['status'] = 'failed'
                print(f"❌ GPT API error for task {task_id}: {e}")

        # Initialize task
        gpt_pricing_tasks[task_id] = {
            'status': 'queued',
            'website': website_url,
            'domain': domain,
            'created_at': datetime.now(),
            'result': None,
            'error': None
        }

        # Start background task
        thread = threading.Thread(target=fetch_pricing_task)
        thread.daemon = True
        thread.start()

        return jsonify({
            "task_id": task_id,
            "status": "queued",
            "message": "GPT pricing fetch started",
            "website": website_url
        })

    except Exception as e:
        print(f"❌ Error in gpt_pricing_fetch: {e}")
        return jsonify({"error": "Failed to start GPT pricing fetch"}), 500

@app.route("/gpt_pricing_fetch/<task_id>", methods=["GET", "OPTIONS"])
@require_auth
@require_admin
def gpt_pricing_fetch_status(task_id):
    """Check the status of a GPT pricing fetch task (admin only)."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        if task_id not in gpt_pricing_tasks:
            return jsonify({"error": "Task not found"}), 404

        task = gpt_pricing_tasks[task_id]

        response_data = {
            "task_id": task_id,
            "status": task['status'],
            "website": task['website'],
            "created_at": task['created_at'].isoformat()
        }

        if task['status'] == 'completed':
            response_data['pricing_data'] = task['result']
        elif task['status'] == 'failed':
            response_data['error'] = task['error']

        return jsonify(response_data)

    except Exception as e:
        print(f"❌ Error checking GPT pricing task status: {e}")
        return jsonify({"error": "Failed to check task status"}), 500

# ======= Affiliate Management Endpoints =======

@app.route("/admin/affiliates", methods=["GET"])
@require_admin
def get_affiliates():
    """Get all affiliates."""
    try:
        from models import Affiliate
        affiliates = Affiliate.query.all()
        return jsonify({
            "success": True,
            "affiliates": [affiliate.to_dict() for affiliate in affiliates]
        })
    except Exception as e:
        print(f"Error getting affiliates: {e}")
        return jsonify({"error": "Failed to get affiliates"}), 500

@app.route("/admin/affiliates", methods=["POST"])
@require_admin
def create_affiliate():
    """Create a new affiliate."""
    try:
        from models import Affiliate, db
        data = request.get_json()

        # Validate required fields
        required_fields = ['name', 'email', 'referral_code']
        for field in required_fields:
            if field not in data:
                return jsonify({"error": f"Missing required field: {field}"}), 400

        # Check if referral code already exists
        existing = Affiliate.query.filter_by(referral_code=data['referral_code']).first()
        if existing:
            return jsonify({"error": "Referral code already exists"}), 400

        # Check if email already exists
        existing = Affiliate.query.filter_by(email=data['email']).first()
        if existing:
            return jsonify({"error": "Email already registered"}), 400

        affiliate = Affiliate(
            name=data['name'],
            email=data['email'],
            referral_code=data['referral_code'],
            platform=data.get('platform'),
            platform_username=data.get('platform_username'),
            profile_url=data.get('profile_url')
        )

        db.session.add(affiliate)
        db.session.commit()

        return jsonify({
            "success": True,
            "affiliate": affiliate.to_dict(),
            "message": "Affiliate created successfully"
        })

    except Exception as e:
        print(f"Error creating affiliate: {e}")
        db.session.rollback()
        return jsonify({"error": "Failed to create affiliate"}), 500

@app.route("/admin/affiliates/<int:affiliate_id>", methods=["PUT"])
@require_admin
def update_affiliate(affiliate_id):
    """Update an affiliate."""
    try:
        from models import Affiliate, db
        affiliate = Affiliate.query.get(affiliate_id)
        if not affiliate:
            return jsonify({"error": "Affiliate not found"}), 404

        data = request.get_json()

        # Update fields
        if 'name' in data:
            affiliate.name = data['name']
        if 'email' in data:
            # Check if email is already used by another affiliate
            existing = Affiliate.query.filter_by(email=data['email']).first()
            if existing and existing.id != affiliate_id:
                return jsonify({"error": "Email already registered"}), 400
            affiliate.email = data['email']
        if 'platform' in data:
            affiliate.platform = data['platform']
        if 'platform_username' in data:
            affiliate.platform_username = data['platform_username']
        if 'profile_url' in data:
            affiliate.profile_url = data['profile_url']
        if 'is_active' in data:
            affiliate.is_active = data['is_active']

        db.session.commit()

        return jsonify({
            "success": True,
            "affiliate": affiliate.to_dict(),
            "message": "Affiliate updated successfully"
        })

    except Exception as e:
        print(f"Error updating affiliate: {e}")
        db.session.rollback()
        return jsonify({"error": "Failed to update affiliate"}), 500

@app.route("/admin/affiliates/<int:affiliate_id>/users", methods=["GET"])
@require_admin
def get_affiliate_users(affiliate_id):
    """Get all users linked to an affiliate."""
    try:
        from models import Affiliate
        from affiliate_tracking import get_affiliate_users

        affiliate = Affiliate.query.get(affiliate_id)
        if not affiliate:
            return jsonify({"error": "Affiliate not found"}), 404

        users = get_affiliate_users(affiliate_id)

        return jsonify({
            "success": True,
            "affiliate": affiliate.to_dict(),
            "total_users": len(users),
            "users": users
        })

    except Exception as e:
        print(f"Error getting affiliate users: {e}")
        return jsonify({"error": "Failed to get affiliate users"}), 500

@app.route("/admin/create-sample-affiliates", methods=["POST"])
@require_admin
def create_sample_affiliates():
    """Create sample affiliates for testing."""
    try:
        from models import Affiliate, db

        sample_affiliates = [
            {
                'name': 'TechGuru',
                'email': 'guru@techreviews.com',
                'referral_code': 'TECHGURU123',
                'platform': 'youtube',
                'platform_username': '@TechGuru',
                'profile_url': 'https://youtube.com/@TechGuru'
            },
            {
                'name': 'SaaSInsider',
                'email': 'insider@saasinsider.com',
                'referral_code': 'SAASINSIDER456',
                'platform': 'tiktok',
                'platform_username': '@SaaSInsider',
                'profile_url': 'https://tiktok.com/@SaaSInsider'
            },
            {
                'name': 'CodeMaster',
                'email': 'master@codetutorials.com',
                'referral_code': 'CODEMASTER789',
                'platform': 'youtube',
                'platform_username': '@CodeMaster',
                'profile_url': 'https://youtube.com/@CodeMaster'
            }
        ]

        created = []
        skipped = []

        for affiliate_data in sample_affiliates:
            # Check if affiliate already exists
            existing = Affiliate.query.filter_by(referral_code=affiliate_data['referral_code']).first()
            if existing:
                skipped.append(affiliate_data['referral_code'])
                continue

            # Check if email already exists
            existing_email = Affiliate.query.filter_by(email=affiliate_data['email']).first()
            if existing_email:
                affiliate_data['email'] = f"sample_{affiliate_data['email']}"

            affiliate = Affiliate(**affiliate_data)
            db.session.add(affiliate)
            created.append(affiliate_data['referral_code'])

        if created:
            db.session.commit()

        return jsonify({
            "success": True,
            "message": f"Created {len(created)} affiliates, skipped {len(skipped)} existing ones",
            "created": created,
            "skipped": skipped,
            "sample_links": [
                f"http://localhost:5000/auth/register?ref={code}&utm_source={platform}"
                for code, platform in [
                    ('TECHGURU123', 'youtube'),
                    ('SAASINSIDER456', 'tiktok'),
                    ('CODEMASTER789', 'youtube')
                ]
            ]
        })

    except Exception as e:
        print(f"Error creating sample affiliates: {e}")
        db.session.rollback()
        return jsonify({"error": "Failed to create sample affiliates"}), 500

@app.route("/admin/affiliates/utm-mapping", methods=["GET"])
@require_admin
def get_affiliate_utm_mapping():
    """Get mapping between affiliate IDs and their UTM/referral codes."""
    try:
        from models import Affiliate, User, AffiliateAuth
        from collections import defaultdict

        affiliates = Affiliate.query.all()
        mapping = []

        for affiliate in affiliates:
            # Get some example users for this affiliate
            users = User.query.filter_by(affiliate_id=affiliate.id).limit(5).all()

            # Get UTM examples from users
            utm_examples = []
            for user in users:
                if user.utm_source or user.utm_medium or user.utm_campaign or user.referral_code:
                    utm_examples.append({
                        'utm_source': user.utm_source,
                        'utm_medium': user.utm_medium,
                        'utm_campaign': user.utm_campaign,
                        'utm_content': user.utm_content,
                        'referral_code': user.referral_code
                    })

            # Remove duplicates
            unique_examples = []
            seen = set()
            for example in utm_examples:
                key = (example['utm_source'], example['utm_medium'], example['utm_campaign'], example['referral_code'])
                if key not in seen:
                    seen.add(key)
                    unique_examples.append(example)

            mapping.append({
                'affiliate_id': affiliate.id,
                'affiliate_name': affiliate.name,
                'referral_code': affiliate.referral_code,
                'platform': affiliate.platform,
                'platform_username': affiliate.platform_username,
                'total_users': len(User.query.filter_by(affiliate_id=affiliate.id).all()),
                'utm_examples': unique_examples[:3],  # Show max 3 examples
                'has_dashboard_access': AffiliateAuth.query.filter_by(affiliate_id=affiliate.id, is_active=True).first() is not None
            })

        return jsonify({
            "success": True,
            "mapping": mapping,
            "explanation": "Each affiliate has a referral_code that should match the 'ref' parameter in UTM links"
        })

    except Exception as e:
        print(f"Error getting affiliate UTM mapping: {e}")
        return jsonify({"error": "Failed to get affiliate mapping"}), 500

@app.route("/admin/affiliates/<int:affiliate_id>/create-account", methods=["POST"])
@require_admin
def create_affiliate_account(affiliate_id):
    """Create a secure access code for an affiliate to access their dashboard."""
    try:
        from models import Affiliate, AffiliateAuth, db
        import secrets
        import hashlib

        # Check if affiliate exists
        affiliate = Affiliate.query.get(affiliate_id)
        if not affiliate:
            return jsonify({"error": "Affiliate not found"}), 404

        # Check if affiliate already has an active auth code
        existing_auth = AffiliateAuth.query.filter_by(affiliate_id=affiliate_id, is_active=True).first()
        if existing_auth:
            return jsonify({
                "error": "Affiliate already has an active access code",
                "existing_auth": existing_auth.to_dict()
            }), 400

        # Generate secure random passcode (16 characters, alphanumeric + symbols)
        passcode = secrets.token_urlsafe(16)

        # Hash the passcode for storage
        passcode_hash = hashlib.sha256(passcode.encode()).hexdigest()

        # Create affiliate auth record
        affiliate_auth = AffiliateAuth(
            affiliate_id=affiliate_id,
            access_code_hash=passcode_hash,
            is_active=True
        )

        db.session.add(affiliate_auth)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Affiliate account created successfully",
            "affiliate": affiliate.to_dict(),
            "access_code": passcode,  # This is shown only once to admin!
            "auth_record": affiliate_auth.to_dict(),
            "dashboard_url": f"https://app.ciegle.com/affiliate?code={passcode}",
            "warning": "Save this access code securely - it will not be shown again!"
        })

    except Exception as e:
        print(f"Error creating affiliate account: {e}")
        db.session.rollback()
        return jsonify({"error": "Failed to create affiliate account"}), 500

# ======= Affiliate Dashboard Endpoints =======

@app.route("/affiliate/dashboard", methods=["GET", "OPTIONS"])
@require_affiliate_auth
def get_affiliate_dashboard():
    """Get comprehensive affiliate dashboard metrics."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Authorization"
            return response

        affiliate_id = g.current_affiliate.id

        # Get basic user counts
        from models import User, Affiliate
        users = User.query.filter_by(affiliate_id=affiliate_id).all()

        total_users = len(users)
        active_users = len([u for u in users if u.subscription_status == 'active'])
        users_with_plans = len([u for u in users if u.subscription_tier not in ['none']])

        # Get recent users (last 10)
        recent_users = sorted(users, key=lambda x: x.created_at, reverse=True)[:10]

        return jsonify({
            "success": True,
            "affiliate": g.current_affiliate.to_dict(),
            "metrics": {
                "total_users": total_users,
                "active_users": active_users,
                "users_with_plans": users_with_plans,
                "inactive_users": total_users - active_users
            },
            "recent_users": [
                {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "subscription_tier": user.subscription_tier,
                    "subscription_status": user.subscription_status,
                    "created_at": user.created_at.isoformat() if user.created_at else None,
                    "has_plan": user.subscription_tier not in ['none']
                }
                for user in recent_users
            ]
        })

    except Exception as e:
        print(f"Error getting affiliate dashboard: {e}")
        return jsonify({"error": "Failed to get dashboard data"}), 500

@app.route("/affiliate/users", methods=["GET", "OPTIONS"])
@require_affiliate_auth
def get_affiliate_dashboard_users():
    """Get all users brought by the affiliate with pagination."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Authorization"
            return response

        affiliate_id = g.current_affiliate.id

        # Pagination parameters
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        offset = (page - 1) * per_page

        # Get users with pagination
        from models import User
        query = User.query.filter_by(affiliate_id=affiliate_id)

        # Filter by subscription status if provided
        status_filter = request.args.get('status')
        if status_filter:
            query = query.filter(User.subscription_status == status_filter)

        # Filter by subscription tier if provided
        tier_filter = request.args.get('tier')
        if tier_filter:
            query = query.filter(User.subscription_tier == tier_filter)

        total_users = query.count()
        users = query.order_by(User.created_at.desc()).offset(offset).limit(per_page).all()

        return jsonify({
            "success": True,
            "users": [
                {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "subscription_tier": user.subscription_tier,
                    "subscription_status": user.subscription_status,
                    "created_at": user.created_at.isoformat() if user.created_at else None,
                    "last_login": user.last_login.isoformat() if user.last_login else None,
                    "has_plan": user.subscription_tier not in ['none'],
                    "utm_source": user.utm_source,
                    "utm_medium": user.utm_medium,
                    "utm_campaign": user.utm_campaign
                }
                for user in users
            ],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total_users": total_users,
                "total_pages": (total_users + per_page - 1) // per_page
            }
        })

    except Exception as e:
        print(f"Error getting affiliate users: {e}")
        return jsonify({"error": "Failed to get users"}), 500

@app.route("/affiliate/analytics", methods=["GET", "OPTIONS"])
@require_affiliate_auth
def get_affiliate_analytics():
    """Get detailed analytics and trends for the affiliate."""
    try:
        if request.method == "OPTIONS":
            response = make_response("", 204)
            response.headers["Access-Control-Allow-Origin"] = get_allowed_origin()
            response.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Authorization"
            return response

        affiliate_id = g.current_affiliate.id
        from models import User
        from datetime import datetime, timedelta
        from collections import defaultdict

        # Get all users for this affiliate
        users = User.query.filter_by(affiliate_id=affiliate_id).all()

        # Calculate daily registrations for the last 30 days
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        daily_registrations = defaultdict(int)

        for user in users:
            if user.created_at and user.created_at >= thirty_days_ago:
                date_key = user.created_at.date().isoformat()
                daily_registrations[date_key] += 1

        # Fill in missing dates with 0
        current_date = thirty_days_ago.date()
        end_date = datetime.utcnow().date()
        while current_date <= end_date:
            date_key = current_date.isoformat()
            if date_key not in daily_registrations:
                daily_registrations[date_key] = 0
            current_date += timedelta(days=1)

        # Sort daily registrations
        sorted_daily = dict(sorted(daily_registrations.items()))

        # Calculate subscription tier breakdown
        tier_breakdown = defaultdict(int)
        for user in users:
            tier_breakdown[user.subscription_tier] += 1

        # Calculate UTM source breakdown
        source_breakdown = defaultdict(int)
        for user in users:
            source = user.utm_source or 'direct'
            source_breakdown[source] += 1

        return jsonify({
            "success": True,
            "analytics": {
                "daily_registrations": sorted_daily,
                "tier_breakdown": dict(tier_breakdown),
                "source_breakdown": dict(source_breakdown),
                "total_users": len(users),
                "conversion_rate": {
                    "with_plans": len([u for u in users if u.subscription_tier != 'none']),
                    "without_plans": len([u for u in users if u.subscription_tier == 'none'])
                }
            }
        })

    except Exception as e:
        print(f"Error getting affiliate analytics: {e}")
        return jsonify({"error": "Failed to get analytics"}), 500


if __name__ == "__main__":
    with app.app_context():
        try:
            db.create_all()
        except Exception as e:
            print(f"Database initialization error: {e}")
            pass
    port = int(os.environ.get('PORT', 5000))
    # Debug mode control - set to False to always disable debug
    debug_mode = False  # Always disabled for production

    # Performance optimizations for development
    if debug_mode:
        # Use threaded mode for better concurrency
        app.run(host='0.0.0.0', port=port, debug=debug_mode, threaded=True)
    else:
        app.run(host='0.0.0.0', port=port, debug=debug_mode)