"""Bounded, process-local request protection; no credentials are logged."""
import os
import logging
import time
from collections import OrderedDict
from threading import Lock
from starlette.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders


def allowed_origins():
    return [x.strip().rstrip('/') for x in os.getenv('FRONTEND_ORIGINS', '').split(',') if x.strip() and x.strip() != '*']


def rule(path, method):
    if method == 'POST':
        if path == '/auth/login': return ('login', 20, 300)
        if path in ('/auth/update-password', '/auth/update-name'): return ('credential_update', 15, 300)
        if path == '/auth/forgot-password': return ('reset', 3, 3600)
        if path in ('/auth/verify-reset-code', '/auth/reset-password'): return ('verify', 10, 900)
        if path == '/auth/signup': return ('signup', 3, 3600)
        if path == '/quiz/generate': return ('quiz', 30, 60)
        if path == '/quiz/generate-document' or path.endswith('/document'): return ('document', 20, 60)
        if path.endswith('/chat'): return ('chat', 60, 60)
    if path.endswith('/study-plan'): return ('plan', 20, 60)
    return None


class Limiter:
    def __init__(self, clock=time.monotonic, capacity=20000):
        self.clock, self.capacity = clock, capacity
        self.entries = OrderedDict()
        self.lock = Lock()

    def allow(self, key, limit, window):
        now = self.clock()
        with self.lock:
            if key not in self.entries and len(self.entries) >= self.capacity:
                for k, (_, expiry) in list(self.entries.items()):
                    if expiry <= now: del self.entries[k]
                if len(self.entries) >= self.capacity: return False
            count, expiry = self.entries.get(key, (0, now + window))
            if expiry <= now: count, expiry = 0, now + window
            if count >= limit: return False
            self.entries[key] = (count + 1, expiry)
            return True


class SecurityMiddleware:
    def __init__(self, app):
        self.app = app
        self.limiter = Limiter()

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        path, method = scope['path'].rstrip('/'), scope['method']
        headers = Headers(scope=scope)
        async def secure_send(message):
            if message['type'] == 'http.response.start':
                h = MutableHeaders(scope=message)
                h['X-Content-Type-Options'] = 'nosniff'
                h['X-Frame-Options'] = 'DENY'
                h['Referrer-Policy'] = 'no-referrer'
                h['Cache-Control'] = 'no-store'
                h['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
            await send(message)
        async def reject(status, detail, extra=None):
            logging.getLogger('acadai.security').warning('request_rejected status=%s', status)
            await JSONResponse({'detail': detail}, status_code=status, headers=extra)(scope, receive, secure_send)
        if method != 'OPTIONS' and path not in ('/health', ''):
            ip = (scope.get('client') or ('unknown', 0))[0]
            specific = rule(path, method)
            if not self.limiter.allow((ip, 'general'), 120, 60):
                return await reject(429, 'Too many requests. Please try again later.', {'Retry-After': '60'})
            if specific and not self.limiter.allow((ip, specific[0]), specific[1], specific[2]):
                return await reject(429, 'Too many requests. Please try again later.', {'Retry-After': str(specific[2])})
        if method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            cap = 27*1024*1024 if path == '/quiz/generate-document' or path.endswith('/document') else 6*1024*1024 if '/profile-picture/' in path else 1024*1024
            try:
                if int(headers.get('content-length', '0')) > cap: return await reject(413, 'Request too large.')
            except ValueError:
                return await reject(400, 'Invalid content length.')
            body = bytearray()
            while True:
                msg = await receive()
                if msg['type'] == 'http.disconnect': return
                chunk = msg.get('body', b'')
                if len(body)+len(chunk)>cap: return await reject(413, 'Request too large.')
                body.extend(chunk)
                if not msg.get('more_body', False): break
            payload = bytes(body)
            del body
            delivered = False
            original_receive = receive
            async def replay():
                nonlocal delivered
                if delivered: return await original_receive()
                delivered = True
                return {'type':'http.request','body':payload,'more_body':False}
            receive = replay
        await self.app(scope, receive, secure_send)
