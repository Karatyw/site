import io
import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from app import app, MAX_BYTES

def jpeg(size=(64,64)):
    buf = io.BytesIO()
    Image.new("RGB",size).save(buf,format="JPEG")
    return buf.getvalue()

class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None)

    def setUp(self):
        app.state.clients.clear()

    def test_health_and_images(self):
        self.assertEqual(self.client.get("/api/health").json(),{"ok":True})
        gestures = self.client.get("/api/gestures").json()
        self.assertEqual(len(gestures),10)
        for gesture in gestures:
            self.assertEqual(self.client.get(gesture["imageUrl"]).status_code,200)

    def test_bad_inputs(self):
        for body,ctype,status in [(b"x","text/plain",415),(b"x","image/jpeg",400),
                                  (b"x"*(MAX_BYTES+1),"image/jpeg",413),
                                  (jpeg((1281,721)),"image/jpeg",400)]:
            with self.subTest(status=status):
                r=self.client.post("/api/predict",content=body,headers={"Content-Type":ctype})
                self.assertEqual(r.status_code,status)
        r=self.client.post("/api/calibrate?gesture=INVALID",content=jpeg(),
                           headers={"Content-Type":"image/jpeg"})
        self.assertEqual(r.status_code,400)
        r=self.client.post("/api/predict",content=jpeg(),
                           headers={"Content-Type":"image/jpeg","X-Profile":"[]"})
        self.assertEqual(r.status_code,400)

    def test_blank_image(self):
        r=self.client.post("/api/predict",content=jpeg(),headers={"Content-Type":"image/jpeg"})
        self.assertEqual(r.status_code,200)
        self.assertIsNone(r.json()["gesture"])

    def test_profile_roundtrip(self):
        profile={"OK":{"vector":[0,0,1,1,1,0.1,0],"count":5}}
        with patch("app.landmarks",return_value=[(0,0)]*21), patch("app.calibrate_update",side_effect=lambda p,g,l:p):
            r=self.client.post("/api/calibrate?gesture=OK",content=jpeg(),
                               headers={"Content-Type":"image/jpeg","X-Profile":json.dumps(profile)})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json(),{"accepted":True,"profile":profile})

    def test_rate_limit(self):
        for _ in range(12):
            self.client.post("/api/predict",content=b"x",headers={"Content-Type":"image/jpeg"})
        r=self.client.post("/api/predict",content=b"x",headers={"Content-Type":"image/jpeg"})
        self.assertEqual(r.status_code,429)

    def test_cors(self):
        for origin,allowed in [("http://localhost:5173",True),("https://untrusted.example",False)]:
            r=self.client.options("/api/predict",headers={"Origin":origin,
                "Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"content-type,x-profile"})
            self.assertEqual(r.headers.get("access-control-allow-origin")==origin,allowed)
