"""Cloudflare Turnstile verification. Never log tokens or secrets."""
import os
import requests
from fastapi import HTTPException


def configuration():
    mode = os.getenv('TURNSTILE_ENABLED', 'false').strip().lower()
    if mode not in ('true', 'false'):
        raise HTTPException(503, 'Bot protection configuration is invalid.')
    enabled = mode == 'true'
    site = os.getenv('TURNSTILE_SITE_KEY', '').strip()
    secret = os.getenv('TURNSTILE_SECRET_KEY', '').strip()
    hosts = {h.strip().lower() for h in os.getenv('TURNSTILE_HOSTNAMES', '').split(',') if h.strip()}
    if enabled and not (site and secret and hosts):
        raise HTTPException(503, 'Bot protection is temporarily unavailable.')
    return enabled, site, secret, hosts


def verify_turnstile(token, action):
    enabled, _, secret, hosts = configuration()
    if not enabled:
        return
    if not token or len(token) > 2048:
        raise HTTPException(400, 'Complete the security verification and try again.')
    try:
        response = requests.post('https://challenges.cloudflare.com/turnstile/v0/siteverify',
                                 data={'secret': secret, 'response': token}, timeout=(3, 8))
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError('Invalid verification response')
    except (requests.RequestException, ValueError):
        raise HTTPException(503, 'Security verification unavailable. Please try again.') from None
    if (result.get('success') is not True or result.get('action') != action
            or str(result.get('hostname', '')).lower() not in hosts):
        raise HTTPException(400, 'Security verification failed or expired. Please try again.')
