"""Persistent fixed-window counters; atomic across workers and restarts."""
import os
import hashlib
import logging
import psycopg
from fastapi import HTTPException
from backend.database import get_connection

logger = logging.getLogger(__name__)

def setting(name, default):
    value = int(os.getenv('RATE_' + name, str(default)))
    if value < 1:
        raise ValueError('RATE_' + name + ' must be positive')
    return value

def initialize_rate_limits():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS api_rate_limits (bucket TEXT PRIMARY KEY, hits INTEGER NOT NULL, expires_at TIMESTAMPTZ NOT NULL)")
        cur.execute("CREATE INDEX IF NOT EXISTS api_rate_limits_expiry ON api_rate_limits(expires_at)")
        conn.commit()
    finally:
        conn.close()

def consume(rules):
    """All counters charged together or none; database clock controls expiry."""
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SET LOCAL statement_timeout = '5s'")
        cur.execute("SET LOCAL lock_timeout = '3s'")
        for name, identity, limit, seconds in sorted(rules):
            bucket = name + ':' + hashlib.sha256(identity.encode()).hexdigest()
            cur.execute("""INSERT INTO api_rate_limits AS r (bucket,hits,expires_at)
                VALUES (?,1,statement_timestamp() + ? * INTERVAL '1 second')
                ON CONFLICT (bucket) DO UPDATE SET
                hits=CASE WHEN r.expires_at <= statement_timestamp() THEN 1 ELSE r.hits+1 END,
                expires_at=CASE WHEN r.expires_at <= statement_timestamp() THEN EXCLUDED.expires_at ELSE r.expires_at END
                WHERE r.expires_at <= statement_timestamp() OR r.hits < ? RETURNING hits""", (bucket,seconds,limit))
            if cur.fetchone() is None:
                cur.execute("SELECT GREATEST(1, CEIL(EXTRACT(EPOCH FROM expires_at-statement_timestamp()))) AS wait FROM api_rate_limits WHERE bucket=?", (bucket,))
                wait = int(cur.fetchone()['wait'])
                raise HTTPException(429, 'Too many requests. Please try again later.', headers={'Retry-After':str(wait)})
        # Bounded opportunistic cleanup; no background worker required.
        import random
        if random.randrange(100) == 0:
            cur.execute("DELETE FROM api_rate_limits WHERE bucket IN (SELECT bucket FROM api_rate_limits WHERE expires_at < statement_timestamp() - INTERVAL '1 day' LIMIT 200 FOR UPDATE SKIP LOCKED)")
        conn.commit()
    except psycopg.Error:
        logger.warning('Rate limit database unavailable')
        raise HTTPException(503, 'Request protection temporarily unavailable.', headers={'Retry-After':'10'}) from None
    finally:
        if conn is not None:
            conn.close()

def user_limit(name, identity, default, seconds=60):
    consume([(name, str(identity), setting(name.upper(), default), seconds)])

def provider_limit(provider):
    name = provider.upper()
    defaults = (12, 450) if provider == 'gemini' else (10, 45)
    consume([(provider+'_minute','global',setting(name+'_RPM',defaults[0]),60),
             (provider+'_day','global',setting(name+'_DAILY',defaults[1]),86400)])
