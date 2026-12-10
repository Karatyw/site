"""Run against the Docker service on localhost:8080."""
import json
import urllib.request
import urllib.error

BASE = "http://localhost:8080"

def call(path, expected=200, data=None, headers=None, method=None):
    req = urllib.request.Request(BASE + path, data=data, headers=headers or {}, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=15)
    except urllib.error.HTTPError as exc:
        resp = exc
    with resp:
        assert resp.status == expected, (path, resp.status, expected)
        return resp.read(), resp.headers

assert json.loads(call("/api/health")[0]) == {"ok": True}
gestures = json.loads(call("/api/gestures")[0])
assert len(gestures) == 10
for gesture in gestures:
    assert gesture["imageUrl"], gesture
    call(gesture["imageUrl"])
body = b"--test\r\nContent-Disposition: form-data; name=\"file\"; filename=\"frame.jpg\"\r\nContent-Type: image/jpeg\r\n\r\ninvalid\r\n--test--\r\n"
headers = {"Content-Type": "multipart/form-data; boundary=test", "X-Profile": "{}"}
call("/api/predict", 400, body, headers)
call("/api/calibrate?gesture=INVALID", 422, body, headers)
call("/api/predict", 400, body, {**headers, "X-Profile":"[]"})
call("/api/predict", 413, b"x"*1100001, headers)
# A legitimate preflight succeeds, a foreign origin is refused.
cors = {"Origin":"http://localhost:5173","Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"X-Profile"}
_, response = call("/api/predict", headers=cors, method="OPTIONS")
assert response.get("Access-Control-Allow-Origin") == cors["Origin"]
call("/api/predict", 400, headers={**cors, "Origin":"https://untrusted.example"}, method="OPTIONS")
print("HTTP smoke checks passed")
