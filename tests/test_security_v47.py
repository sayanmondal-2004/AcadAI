import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.services.security_service import Limiter, SecurityMiddleware, rule

class SecurityTests(unittest.TestCase):
    def test_limit_and_expiry(self):
        now=[0]; l=Limiter(clock=lambda:now[0]); self.assertTrue(l.allow('a',1,60)); self.assertFalse(l.allow('a',1,60)); now[0]=60; self.assertTrue(l.allow('a',1,60))
    def test_rules(self):
        self.assertEqual(rule('/quiz/generate','POST'),('quiz',5,60)); self.assertEqual(rule('/students/A/chat','POST'),('chat',15,60))
    def test_http(self):
        app=FastAPI(); app.add_middleware(SecurityMiddleware)
        @app.post('/auth/login')
        def login(): return {'ok':True}
        with TestClient(app) as c:
            for _ in range(5): self.assertEqual(c.post('/auth/login').status_code,200)
            self.assertEqual(c.post('/auth/login').status_code,429)
            r=c.post('/other',content=b'x'*(1024*1024+1)); self.assertEqual(r.status_code,413); self.assertEqual(r.headers['x-content-type-options'],'nosniff')
