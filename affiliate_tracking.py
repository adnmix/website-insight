"""
Simple Affiliate Tracking System for Zelta SaaS
Basic UTM parameter tracking and affiliate linking - no complex calculations.
"""

from flask import request
from models import db, User, Affiliate


def extract_utm_params():
    """Extract UTM parameters from request."""
    utm_params = {
        'utm_source': request.args.get('utm_source'),
        'utm_medium': request.args.get('utm_medium'),
        'utm_campaign': request.args.get('utm_campaign'),
        'utm_content': request.args.get('utm_content'),
        'ref': request.args.get('ref')
    }

    # Filter out None values
    return {k: v for k, v in utm_params.items() if v is not None}


def link_user_to_affiliate(user, utm_params):
    """Link a user to an affiliate based on referral code."""
    if not utm_params:
        return False, "No UTM parameters provided"

    affiliate = None

    # Try to find affiliate by referral code first
    if utm_params.get('ref'):
        affiliate = Affiliate.query.filter_by(referral_code=utm_params['ref']).first()

    # If affiliate found and active, link the user
    if affiliate and affiliate.is_active:
        user.affiliate_id = affiliate.id
        user.utm_source = utm_params.get('utm_source')
        user.utm_medium = utm_params.get('utm_medium')
        user.utm_campaign = utm_params.get('utm_campaign')
        user.utm_content = utm_params.get('utm_content')
        user.referral_code = utm_params.get('ref')

        db.session.add(user)
        db.session.commit()

        return True, f"User linked to affiliate: {affiliate.name}"

    # If no affiliate found, just store UTM data
    else:
        user.utm_source = utm_params.get('utm_source')
        user.utm_medium = utm_params.get('utm_medium')
        user.utm_campaign = utm_params.get('utm_campaign')
        user.utm_content = utm_params.get('utm_content')
        user.referral_code = utm_params.get('ref')

        db.session.add(user)
        db.session.commit()

        return False, "UTM data stored but no affiliate linked"


def get_affiliate_users(affiliate_id):
    """Get all users linked to an affiliate by affiliate_id OR referral_code."""
    # First get the affiliate to find its referral_code
    affiliate = Affiliate.query.get(affiliate_id)
    if not affiliate:
        return []

    # Get users linked by affiliate_id OR by referral_code
    users_by_id = User.query.filter_by(affiliate_id=affiliate_id).all()
    users_by_code = User.query.filter_by(referral_code=affiliate.referral_code).all()

    # Combine and deduplicate users
    all_users = list(set(users_by_id + users_by_code))

    return [user.to_dict() for user in all_users]


def get_affiliate_stats_simple(affiliate_id):
    """Get simple stats for an affiliate."""
    affiliate = Affiliate.query.get(affiliate_id)
    if not affiliate:
        return None

    users = get_affiliate_users(affiliate_id)

    return {
        'affiliate': affiliate.to_dict(),
        'total_users': len(users),
        'users': users
    }
