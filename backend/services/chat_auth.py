import os
import secrets
import logging
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import HTTPException, Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from backend.database import get_connection


def secret():
    key = os.getenv('JWT_SECRET', '')
    if len(key) < 32:
        raise HTTPException(503, 'Authentication is not configured.')
    return key


def password_version(password_hash):
    return hmac.new(secret().encode(), password_hash.encode(), hashlib.sha256).hexdigest()


def issue_token(student_id, password_hash):
    now = datetime.now(timezone.utc)
    return jwt.encode({'sub': student_id, 'iat': now, 'exp': now + timedelta(hours=12),
                       'jti': secrets.token_urlsafe(24), 'iss': 'acadai', 'aud': 'acadai-chat', 'pv': password_version(password_hash)}, secret(), algorithm='HS256')


bearer = HTTPBearer(auto_error=False)

def require_owner(student_id: str, authorization: HTTPAuthorizationCredentials | str | None = Depends(bearer)):
    if isinstance(authorization, HTTPAuthorizationCredentials):
        authorization = authorization.scheme + ' ' + authorization.credentials
    if not isinstance(authorization, str):
        authorization = ''
    try:
        scheme, token = authorization.split(' ', 1)
        if scheme.lower() != 'bearer':
            raise ValueError()
        claims = jwt.decode(token, secret(), algorithms=['HS256'], audience='acadai-chat', issuer='acadai', options={'require':['exp','iat','sub','pv','jti']})
    except (ValueError, jwt.InvalidTokenError):
        raise HTTPException(401, 'Please sign in again.') from None
    if claims['sub'] != student_id.strip().upper():
        raise HTTPException(403, 'Access denied.')
    conn = get_connection()
    try:
        cur = conn.cursor(); cur.execute('SELECT password_hash FROM users WHERE student_id = ? AND NOT EXISTS (SELECT 1 FROM revoked_sessions WHERE token_id = ?)', (claims['sub'], claims['jti'])); row = cur.fetchone()
    finally:
        conn.close()
    if not row or not hmac.compare_digest(claims['pv'], password_version(row['password_hash'])):
        raise HTTPException(401, 'Please sign in again.')
    return claims['sub']


def revoke_session(student_id: str, authorization: HTTPAuthorizationCredentials = Depends(bearer)):
    require_owner(student_id, authorization)
    claims = jwt.decode(authorization.credentials, secret(), algorithms=['HS256'], audience='acadai-chat', issuer='acadai')
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute('DELETE FROM revoked_sessions WHERE expires_at <= NOW()')
        cur.execute('INSERT INTO revoked_sessions (token_id, expires_at) VALUES (?, to_timestamp(?)) ON CONFLICT DO NOTHING', (claims['jti'], claims['exp']))
        conn.commit()
    finally:
        conn.close()
    logging.getLogger('acadai.security').info('session_revoked')
    return {'success': True}
