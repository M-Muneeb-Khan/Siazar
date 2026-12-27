import unittest
from fastapi.testclient import TestClient
from backend.public_demo import make_public_demo

ROOT = "/api/v1/runs"


class PublicDemoTests(unittest.TestCase):
    def test_sessions_and_sample_workflow(self):
        app = make_public_demo()
        with TestClient(app, base_url="https://testserver") as one:
            two = TestClient(app, base_url="https://testserver")
            self.assertEqual(one.post(ROOT, json={"sample": False}).status_code, 403)
            run = one.post(ROOT, json={"sample": True})
            self.assertEqual(run.status_code, 201, run.text)
            run = run.json()
            path = ROOT + "/" + run["id"]
            self.assertEqual(one.get(ROOT).json()["total"], 1)
            self.assertEqual(two.get(ROOT).json()["total"], 0)
            for method, target in [("GET", path), ("DELETE", path),
                ("POST", path + "/compare"), ("GET", path + "/export/inventory"),
                ("GET", path + "/items")]:
                result = two.request(method, target, json={"revision": run["revision"]} if method=="POST" else None)
                self.assertEqual(result.status_code, 404, result.text)
            self.assertEqual(one.put(path + "/files/inventory", files={"file": ("real.csv", b"secret")}).status_code, 403)
            compared = one.post(path + "/compare", json={"revision":run["revision"]})
            self.assertEqual(compared.status_code, 200, compared.text)
            compared = compared.json()
            changed = one.get(path+"/items?classification=changed").json()["items"][0]
            decided = one.put(path+"/decisions", json={"revision":compared["revision"], "decisions":[{"item_id":changed["id"], "decision":"approve"}]}).json()
            done = one.post(path+"/finalize", json={"revision":decided["revision"]})
            self.assertEqual(done.status_code, 200, done.text)
            exported = one.get(path+"/export/inventory")
            self.assertEqual(exported.status_code, 200)
            self.assertEqual(exported.headers["cache-control"], "no-store")
            self.assertEqual(one.get(path+"/export/inventory").content, exported.content)
            self.assertEqual(two.get(path+"/export/inventory").status_code, 404)

    def test_run_cap_and_reset(self):
        with TestClient(make_public_demo(), base_url="https://testserver") as one:
            ids = []
            for _index in range(5):
                response = one.post(ROOT, json={"sample": True})
                self.assertEqual(response.status_code, 201, response.text)
                ids.append(response.json()["id"])
            self.assertEqual(one.post(ROOT, json={"sample": True}).status_code, 429)
            self.assertEqual(one.delete(ROOT + "/" + ids[0]).status_code, 204)
            self.assertEqual(one.post(ROOT, json={"sample": True}).status_code, 201)

    def test_expiration_capacity_rate_and_origin(self):
        tick = [0]
        app = make_public_demo(ttl=60,capacity=1,requests_per_minute=3,clock=lambda:tick[0])
        with TestClient(app, base_url="https://testserver") as one:
            two = TestClient(app, base_url="https://testserver")
            self.assertEqual(one.post(ROOT,json={"sample":True},headers={"origin":"https://other.example"}).status_code,403)
            self.assertEqual(one.post(ROOT,content=b"x"*32769).status_code,413)
            run = one.post(ROOT,json={"sample":True})
            self.assertEqual(run.status_code,201,run.text)
            self.assertIn("HttpOnly",run.headers["set-cookie"])
            self.assertIn("Secure",run.headers["set-cookie"])
            run=run.json()
            self.assertEqual(two.get(ROOT).status_code,503)
            self.assertEqual(one.get(ROOT).status_code,200)
            self.assertEqual(one.get(ROOT).status_code,200)
            self.assertEqual(one.get(ROOT).status_code,429)
            tick[0]=61
            self.assertEqual(two.get(ROOT).json()["total"],0)
            self.assertEqual(two.get(ROOT+"/"+run["id"]).status_code,404)
