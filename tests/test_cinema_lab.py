import base64,io,json,os,tempfile,unittest
from unittest.mock import patch
from qaf_video.studio_api import lab

class CinemaLabTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=patch.dict(os.environ,{"CINEMA_DATA_DIR":self.tmp.name,"CINEMA_TENANT_ID":"tenant","CINEMA_ALLOWED_OIDS":"a,b","CINEMA_CSRF_SECRET":"x"*40,"CINEMA_ORIGIN":"https://lab.example"})
        self.p.start();self.addCleanup(self.p.stop)
    def call(self,path,method="GET",data=None,oid="a",headers=None):
        raw=json.dumps(data).encode() if data is not None else b""
        principal=base64.b64encode(json.dumps({"auth_typ":"aad","claims":[{"typ":"tid","val":"tenant"},{"typ":"oid","val":oid}]}).encode()).decode() if oid else ""
        env={"PATH_INFO":path,"REQUEST_METHOD":method,"CONTENT_LENGTH":str(len(raw)),"CONTENT_TYPE":"application/json","wsgi.input":io.BytesIO(raw),
             "HTTP_X_MS_CLIENT_PRINCIPAL":principal,"HTTP_ORIGIN":"https://lab.example","HTTP_X_CINEMA_CSRF":lab.csrf("tenant:"+str(oid))}
        env.update(headers or {})
        got=[]
        result=b"".join(lab.application(env,lambda status,h:got.append((int(status.split()[0]),dict(h)))))
        return got[0][0],json.loads(result) if result and got[0][1]["Content-Type"].startswith("application/json") else result
    def create(self):
        code,p=self.call("/api/v1/projects","POST",{"purpose":"Prueba de Cinema","duration":15,"format":"horizontal"})
        self.assertEqual(code,201);return p
    def test_auth_and_owner(self):
        self.assertEqual(self.call("/api/v1/projects",oid=None)[0],401)
        self.assertEqual(self.call("/api/v1/projects",oid="other")[0],403)
        p=self.create();self.assertEqual(self.call("/api/v1/projects/"+p["id"],oid="b")[0],404)
        self.assertEqual(self.call("/api/v1/projects","POST",{},headers={"HTTP_ORIGIN":"https://evil.example"})[0],403)
    def test_revision_and_queue(self):
        p=self.create();path="/api/v1/projects/"+p["id"]
        d={k:p[k] for k in ("purpose","audience","duration","format","style","scenes")}
        self.assertEqual(self.call(path,"PATCH",d,headers={"HTTP_IF_MATCH":'"0"'})[0],412)
        self.assertEqual(self.call(path,"PATCH",d,headers={"HTTP_IF_MATCH":'"1"'})[0],200)
        req={"project_id":p["id"],"revision":2,"required_methods":["motion"],"accept_conceptual":True}
        h={"HTTP_IDEMPOTENCY_KEY":"test-key-1234567890"}
        self.assertEqual(self.call("/api/v1/jobs","POST",req,headers=h)[0],409)
        req["required_methods"]=[]
        with patch.object(lab,"preflight",return_value={"can_render":True}):
            code,j=self.call("/api/v1/jobs","POST",req,headers=h);self.assertEqual(code,202)
            self.assertEqual(self.call("/api/v1/jobs","POST",req,headers=h)[1]["id"],j["id"])
            req["revision"]=1
            self.assertEqual(self.call("/api/v1/jobs","POST",req,headers=h)[0],409)
        self.assertEqual(self.call("/api/v1/jobs/"+j["id"]+"/cancel","POST",{})[1]["state"],"cancel_requested")
        self.assertFalse(lab.worker_once())
        self.assertEqual(self.call("/api/v1/jobs/"+j["id"])[1]["state"],"cancelled")
    def test_range(self):
        from pathlib import Path
        p=Path(self.tmp.name)/"file.mp4";p.write_bytes(b"0123456789")
        status,_,stream,headers=lab.media({"REQUEST_METHOD":"GET","HTTP_RANGE":"bytes=2-5"},p)
        self.assertEqual(status,206);self.assertEqual(b"".join(stream),b"2345")
        self.assertEqual(dict(headers)["Content-Range"],"bytes 2-5/10")
    def test_no_private_cache(self):
        self.assertEqual(self.call("/api/v1/session")[0],200)
        self.assertNotIn(b"/api/v1/jobs",self.call("/sw.js")[1])

    def test_real_render_worker(self):
        import shutil
        if not all(shutil.which(x) for x in ("ffmpeg","ffprobe")):self.skipTest("FFmpeg unavailable")
        p=self.create()
        # A short internal fixture; the UI continues to allow 15/30/60 s.
        from qaf_video.core import atomic_json
        p["duration"]=2
        p["scenes"]=[{"title":"Cinema","body":"Prueba."},{"title":"Evidencia","body":"Borrador."}]
        atomic_json(lab.record("tenant:a","projects",p["id"]),p)
        req={"project_id":p["id"],"revision":1,"required_methods":[],"accept_conceptual":True}
        code,j=self.call("/api/v1/jobs","POST",req,headers={"HTTP_IDEMPOTENCY_KEY":"real-render-key-123"})
        self.assertEqual(code,202)
        with lab.lock("worker",nonblocking=True):self.assertTrue(lab.worker_once())
        code,j=self.call("/api/v1/jobs/"+j["id"])
        self.assertEqual(j["state"],"ready_for_review",j)
        code,e=self.call("/api/v1/jobs/"+j["id"]+"/evidence")
        self.assertEqual(code,200);self.assertTrue(e["technical"]["technical"]["technical_passed"])
        self.assertEqual(e["technical"]["frames"],24)
        self.assertEqual(self.call("/api/v1/jobs/"+j["id"]+"/video",oid="b")[0],404)
        self.assertEqual(self.call("/api/v1/jobs/"+j["id"]+"/video",headers={"HTTP_RANGE":"bytes=0-31"})[0],206)

    def test_lab_basic_without_entra(self):
        import hashlib
        pwd="operator-test-password"
        with patch.dict(os.environ,{"CINEMA_AUTH_MODE":"lab_basic","CINEMA_LAB_PASSWORD_SHA256":hashlib.sha256(pwd.encode()).hexdigest()}):
            self.assertEqual(self.call("/api/v1/session")[0],401)
            token=base64.b64encode(("cinema:"+pwd).encode()).decode()
            headers={"HTTP_AUTHORIZATION":"Basic "+token,"HTTP_X_CINEMA_CSRF":lab.csrf("private-lab:operator")}
            self.assertEqual(self.call("/api/v1/session",oid=None,headers=headers)[0],200)
            code,p=self.call("/api/v1/projects","POST",{"purpose":"Cinema acceptance","duration":60,"format":"horizontal","style":"research"},oid=None,headers=headers)
            self.assertEqual(code,201);self.assertEqual(len(p["scenes"]),6)
            req={"project_id":p["id"],"revision":1,"required_methods":["M%02d"%i for i in range(1,13)],"accept_conceptual":True}
            with patch.object(lab,"preflight",return_value={"can_render":False}):
                self.assertEqual(self.call("/api/v1/jobs","POST",req,oid=None,headers={**headers,"HTTP_IDEMPOTENCY_KEY":"research-test-key-123"})[0],409)
    def test_research_scope_and_bundle_missing(self):
        from qaf_video.studio_api import research_film
        with patch.dict(os.environ,{"CINEMA_MODEL_DIR":self.tmp.name}):
            self.assertFalse(research_film.preflight()["available"])
            self.assertFalse(lab.preflight({"style":"research","format":"horizontal","duration":60})["can_render"])

    def test_private_ip_mode_is_explicit_and_preserves_owner(self):
        with patch.dict(os.environ,{"CINEMA_AUTH_MODE":"lab_ip","WEBSITE_SITE_NAME":"gotogym-cinema-studio","CINEMA_IP_GATE_CONFIRMED":"0"}):
            self.assertEqual(self.call("/api/v1/session",oid=None)[0],503)
            with patch.dict(os.environ,{"CINEMA_IP_GATE_CONFIRMED":"1"}):
                self.assertEqual(self.call("/api/v1/session",oid=None)[1]["auth_mode"],"lab_ip")
                self.assertEqual(lab.principal({}),"private-lab:operator")
            with patch.dict(os.environ,{"CINEMA_IP_GATE_CONFIRMED":"1","WEBSITE_SITE_NAME":"other-app"}):
                self.assertEqual(self.call("/api/v1/session",oid=None)[0],503)

    def test_cinematic_long_prompt_and_distinct_drafts(self):
        a="Una mujer explica GoToGym en una ciudad futurista. "*150
        b="Un atleta corre por una playa tropical. "*150
        for brief in (a,b):
            code,p=self.call("/api/v1/projects","POST",{"purpose":brief,"duration":5,"format":"horizontal","style":"cinematic"})
            self.assertEqual(code,201);self.assertEqual(p["purpose"],brief.strip())
            self.assertEqual(len(p["scenes"]),1);self.assertIn(brief[:60],p["scenes"][0]["body"])
            code,r=self.call("/api/v1/projects/"+p["id"]+"/preflight")
            self.assertEqual(code,200);self.assertFalse(r["can_render"]);self.assertEqual(r["scope"],"imported_motion_assembly")
            req={"project_id":p["id"],"revision":1,"required_methods":[],"accept_conceptual":True}
            self.assertEqual(self.call("/api/v1/jobs","POST",req,headers={"HTTP_IDEMPOTENCY_KEY":"cinematic-missing-123"})[1]["error"],"CINEMATIC_MEDIA_REQUIRED")
        self.assertEqual(self.call("/api/v1/projects","POST",{"purpose":"x"*20001,"duration":5,"format":"horizontal","style":"cinematic"})[0],400)

    def test_cinematic_real_clip_worker(self):
        import shutil,subprocess
        from pathlib import Path
        from qaf_video.studio_api import cinematic_assembly as ca
        if not all(shutil.which(x) for x in ("ffmpeg","ffprobe")):self.skipTest("FFmpeg unavailable")
        code,p=self.call("/api/v1/projects","POST",{"purpose":"Test pattern only, no cinematic claim","duration":5,"format":"horizontal","style":"cinematic"})
        self.assertEqual(code,201)
        clip=Path(self.tmp.name)/"moving-fixture.mp4"
        subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-f","lavfi","-i","testsrc2=size=320x180:rate=30","-t","5","-c:v","libx264","-threads","1","-pix_fmt","yuv420p",str(clip)],check=True)
        raw=clip.read_bytes()
        headers={"CONTENT_TYPE":"video/mp4","CONTENT_LENGTH":str(len(raw)),"wsgi.input":io.BytesIO(raw),"HTTP_IF_MATCH":'"1"',"HTTP_X_CINEMA_RIGHTS":"attested","HTTP_X_CINEMA_SOURCE":"recorded"}
        url="/api/v1/projects/"+p["id"]+"/media/0"
        self.assertEqual(self.call(url,"POST",headers={**headers,"HTTP_X_CINEMA_RIGHTS":""})[0],409)
        self.assertEqual(self.call(url,"POST",oid="b",headers=headers)[0],404)
        code,row=self.call(url,"POST",headers=headers)
        self.assertEqual(code,201,row);self.assertEqual(row["sha256"],ca.hashfile(clip))
        self.assertTrue(self.call("/api/v1/projects/"+p["id"]+"/preflight")[1]["can_render"])
        req={"project_id":p["id"],"revision":1,"required_methods":[],"accept_conceptual":True}
        code,j=self.call("/api/v1/jobs","POST",req,headers={"HTTP_IDEMPOTENCY_KEY":"cinematic-real-12345"})
        self.assertEqual(code,202,j)
        with lab.lock("worker",nonblocking=True):self.assertTrue(lab.worker_once())
        code,j=self.call("/api/v1/jobs/"+j["id"])
        self.assertEqual(j["state"],"ready_for_review",j)
        code,e=self.call("/api/v1/jobs/"+j["id"]+"/evidence")
        self.assertEqual(code,200);self.assertEqual(e["technical"]["frames"],150)
        self.assertFalse(e["methods"]["neural_video_generation"])
        self.assertFalse(e["methods"]["qaf_checkpoints_invoked"])
        self.assertEqual(self.call("/api/v1/jobs/"+j["id"]+"/video",headers={"HTTP_RANGE":"bytes=0-31"})[0],206)
        d={k:p[k] for k in ("purpose","audience","duration","format","style","scenes")}
        d["scenes"]=[{"title":"Different","body":"New direction"}]
        self.assertEqual(self.call("/api/v1/projects/"+p["id"],"PATCH",d,headers={"HTTP_IF_MATCH":'"1"'})[0],200)
        self.assertFalse(self.call("/api/v1/projects/"+p["id"]+"/preflight")[1]["can_render"])

    def test_reference_image_is_not_video(self):
        from PIL import Image
        code,p=self.call("/api/v1/projects","POST",{"purpose":"Personaje de referencia","duration":5,"format":"horizontal","style":"cinematic"})
        self.assertEqual(code,201)
        data=io.BytesIO();Image.new("RGB",(320,180),"#124568").save(data,"PNG");raw=data.getvalue()
        url="/api/v1/projects/"+p["id"]+"/reference/0"
        h={"CONTENT_TYPE":"image/png","CONTENT_LENGTH":str(len(raw)),"wsgi.input":io.BytesIO(raw),"HTTP_IF_MATCH":'"1"',"HTTP_X_CINEMA_RIGHTS":"attested"}
        self.assertEqual(self.call(url,"POST",headers=h)[0],201)
        self.assertEqual(self.call(url)[0],200)
        self.assertEqual(self.call(url,oid="b")[0],404)
        pre=self.call("/api/v1/projects/"+p["id"]+"/preflight")[1]
        self.assertFalse(pre["can_render"]);self.assertIsNotNone(pre["references"][0]);self.assertEqual(pre["assets"],[None])

    def test_automatic_mode_is_not_research_fallback(self):
        from qaf_video.studio_api import automatic_cinema as auto
        with patch.dict(os.environ,{"CINEMA_AUTO_ENABLED":"0"}):
            code,caps=self.call("/api/v1/capabilities")
            self.assertEqual(code,200);self.assertFalse(caps["automatic"]["configured"])
            code,p=self.call("/api/v1/projects","POST",{"purpose":"Enséñame a sacar en squash","duration":15,"format":"horizontal","style":"automatic"})
            self.assertEqual(code,201);self.assertEqual(p["style"],"automatic")
            self.assertEqual(len(p["scenes"]),3)
            self.assertEqual(len({s["body"] for s in p["scenes"]}),3)
            self.assertIn("pared frontal",p["scenes"][1]["body"])
            pre=self.call("/api/v1/projects/"+p["id"]+"/preflight")[1]
            self.assertFalse(pre["can_render"]);self.assertEqual(pre["generator_status"],"GENERATOR_NOT_CONFIGURED")
            req={"project_id":p["id"],"revision":1,"required_methods":[],"accept_conceptual":True}
            code,e=self.call("/api/v1/jobs","POST",req,headers={"HTTP_IDEMPOTENCY_KEY":"automatic-blocked-123"})
            self.assertEqual(code,409);self.assertEqual(e["error"],"GENERATOR_NOT_READY")
            self.assertEqual(self.call("/api/v1/jobs")[1],[])
            self.assertEqual(len(auto.plan("Mujer explica tecnología en ciudad futurista",5)),1)
            self.assertNotEqual(auto.plan("Mujer explica tecnología en ciudad futurista",15),p["scenes"])
            self.assertEqual(auto.plan("00:00–00:05: escena única",5)[0]["body"],"escena única")
            self.assertEqual(self.call("/api/v1/projects","POST",{"purpose":"test","duration":60,"format":"horizontal","style":"automatic"})[0],400)

    def test_automatic_worker_dispatch_never_research(self):
        from qaf_video.core import atomic_json
        from qaf_video.studio_api import automatic_cinema as auto
        from pathlib import Path
        code,p=self.call("/api/v1/projects","POST",{"purpose":"Piloto automático de movimiento","duration":5,"format":"horizontal","style":"automatic"})
        self.assertEqual(code,201)
        req={"project_id":p["id"],"revision":1,"required_methods":[],"accept_conceptual":True}
        with patch.object(lab,"preflight",return_value={"can_render":True}):
            code,j=self.call("/api/v1/jobs","POST",req,headers={"HTTP_IDEMPOTENCY_KEY":"automatic-dispatch-123"})
        self.assertEqual(code,202)
        self.assertEqual(j["mode"],"automatic")
        self.assertEqual(j["purpose_preview"],p["purpose"])
        path=lab.record("tenant:a","jobs",j["id"])
        # Mock only verifies routing, NOT actual neural inference.
        with patch.object(auto,"produce") as producer:
            lab.render_child(path)
            producer.assert_called_once()
        self.assertEqual(lab.read(path)["state"],"verifying")
