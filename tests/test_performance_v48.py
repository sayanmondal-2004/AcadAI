import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from backend.services import prerequisite_engine as pe, model_service as model
from backend.services.security_service import SecurityMiddleware

class PerformanceTests(unittest.TestCase):
    def test_catalog_reuse(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'catalog.json'; p.write_text('{"A": {"name": "A"}}')
            pe.load_course_catalog.cache_clear()
            try:
                with patch.object(pe,'COURSE_CATALOG_FILE',str(p)):
                    first=pe.load_course_catalog(); p.unlink()
                    self.assertIs(first,pe.load_course_catalog())
            finally: pe.load_course_catalog.cache_clear()
    def test_session_reuse(self):
        self.assertIs(model._http_session(),model._http_session())
    def test_body_replay(self):
        app=FastAPI(); app.add_middleware(SecurityMiddleware)
        @app.post('/echo')
        async def echo(request: Request): return await request.json()
        with TestClient(app) as c:
            self.assertEqual(c.post('/echo',json={'value':'test'}).json(),{'value':'test'})
