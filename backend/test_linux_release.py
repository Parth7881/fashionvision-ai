"""No host ports, external network, bind mounts, live database or provider."""

import argparse
import json
import re
import secrets
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
POSTGRES = (
    "postgres@sha256:b05ed042e6779f57c6a9b67eb475035c254a7ac8b6dfb1280491aa5bd83da3b8"
)


def docker(*cmd, data=None):
    result = subprocess.run(
        ["docker", "--context", "desktop-linux", *cmd],
        input=data,
        capture_output=True,
        check=False,
        timeout=90,
    )
    if result.returncode:
        # Do not echo container arguments or environment values.
        raise RuntimeError(result.stderr.decode(errors="replace")[-800:])
    return result.stdout.decode().strip()


@contextmanager
def temporary(*args):
    instance = docker("run", "--pull=never", "--rm", "-d", *args)
    if not re.fullmatch("[a-f0-9]{64}", instance):
        raise RuntimeError("Unexpected container ID")
    try:
        yield instance
    finally:
        docker("stop", "--time", "5", instance)


def wait_for(check):
    for _ in range(65):
        if check():
            return
        time.sleep(1)
    raise RuntimeError("Readiness timed out")


def smoke(image, *, setup=False):
    if not __debug__:
        raise RuntimeError("Run release checks without Python optimization")
    info = json.loads(docker("image", "inspect", image))[0]
    assert (
        info["Os"] == "linux"
        and info["Architecture"] == "amd64"
        and info["Config"]["User"] == "65532:65532"
    )
    password = secrets.token_hex(24)
    with temporary(
        "--network=none",
        "--tmpfs",
        "/var/lib/postgresql/data:rw,size=384m",
        "-e",
        "POSTGRES_PASSWORD=" + secrets.token_hex(24),
        POSTGRES,
    ) as db:
        wait_for(
            lambda: (
                "accepting connections"
                in docker(
                    "exec",
                    db,
                    "sh",
                    "-c",
                    "pg_isready -h 127.0.0.1 -U postgres || true",
                )
            )
        )

        def sql(statement):
            docker(
                "exec",
                "-i",
                db,
                "psql",
                "-X",
                "-q",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "postgres",
                data=statement,
            )

        migrations = sorted((ROOT / "database/migrations").glob("*.sql"))
        sql(b"\n".join(p.read_bytes() for p in migrations))
        sql(
            f"CREATE ROLE fv_smoke LOGIN NOINHERIT PASSWORD '{password}' IN ROLE fv_backend;".encode()
        )
        env = {
            "FV_DATABASE_URL": "postgresql://fv_smoke:"
            + password
            + "@127.0.0.1/postgres",
            "FV_TRY_ON": "1",
            "FV_STAFF_DESKTOP": "1",
            "FV_OUTFIT_RANKING": "1",
            "FV_OUTFIT_REVIEWS": "1",
            "FV_TRY_ORIGIN": "https://store.invalid",
            "FV_TRY_KEY": secrets.token_hex(32),
            "FV_HANDOFF_KEY": secrets.token_hex(32),
            "FV_TRY_MAX": "1",
            "FV_TRY_PROFILE": "tryon-v1.6",
            "FV_TRY_PROVIDER_TOKEN": "offline",
            "FV_TRY_IMAGE_SHA256": info["Id"].split(":")[1],
        }
        if setup:
            sys.path.insert(0, str(ROOT / "backend" / ".deps"))
            import jwt
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric import ec

            signing = ec.generate_private_key(ec.SECP256R1())
            issuer = "https://smoke.invalid/auth/v1"
            sub, approval = uuid4(), uuid4()
            env.update(
                FV_STAFF_ISSUER=issuer,
                FV_STAFF_JWT_KID="temporary",
                FV_STAFF_JWT_PUBLIC_KEY=signing.public_key()
                .public_bytes(
                    serialization.Encoding.PEM,
                    serialization.PublicFormat.SubjectPublicKeyInfo,
                )
                .decode()
                .strip()
                .replace("\n", "\\n"),
                FV_STAFF_TOKEN_KEY=secrets.token_hex(32),
                FV_STAFF_SETUP="1",
                FV_BRANCH_DESK="1",
                FV_CATALOGUE_IMPORT="1",
                FV_RECEIVING="1",
                FV_COUNTER="1",
            )
            sql(
                f"SET ROLE fv_setup; SELECT fv.approve_branch('{approval}','{issuer}','{sub}','Local branch');".encode()
            )
        with temporary(
            "--network=container:" + db,
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--tmpfs",
            "/tmp:size=32m",
            *(v for k, val in env.items() for v in ("-e", k + "=" + val)),
            info["Id"],
        ) as api:
            wait_for(
                lambda: (
                    docker("inspect", "--format", "{{.State.Health.Status}}", api)
                    == "healthy"
                )
            )
            probe = """import httpx,os,json,hashlib
assert os.getuid()==65532
with httpx.Client(base_url='http://127.0.0.1:8080',trust_env=False) as client:
 assert client.get("/health/live").status_code==204
 assert client.get("/health/ready").status_code==200
 assert client.get("/internal/metrics").status_code==404
 for path,name in [('/try-on','try_on.html'),('/try-on/client.js','try_on.js')]:
  res=client.get(path)
  assert res.status_code==200 and res.headers['cache-control']=='no-store'
  assert hashlib.sha256(res.content).hexdigest()==json.load(open('manifest.json'))['fashion_api/'+name]
 assert client.post('/try-on/claim',json={'code':'0'*64}).status_code==409
 assert client.post('/try-on/review/next',json={}).status_code==401
 assert client.get('/v1/catalogue').status_code==401
 assert client.post('/v2/outfit-pairs/inspect',json={'shirt_code':'s','trousers_code':'t'}).status_code==401
 assert client.options('/v2/outfit-pairs/publish',headers={'Origin':'https://tauri.localhost','Access-Control-Request-Method':'POST'}).status_code==200
print('healthy, no-store, assets matched, false claim and anonymous reads denied')"""
            print(docker("exec", api, "python", "-c", probe))
            if setup:
                reader_probe = r"""import os,sys,io
if os.getenv("FV_READER_DEPS"):
 sys.path.insert(0,os.environ["FV_READER_DEPS"])
 import openpyxl
 from PIL import Image,ImageDraw,ImageFont
 from fashion_api.imports import extract
 from fashion_api.supplier_reader import FIELDS
 book=openpyxl.Workbook()
 book.active.append(FIELDS)
 book.active.append(['A']*len(FIELDS))
 buf=io.BytesIO()
 book.save(buf)
 rows,err=extract('xlsx',buf.getvalue())
 assert not err and rows[0]['fields']['brand']=='A'
 image=Image.new('RGB',(800,360),'white')
 ImageDraw.Draw(image).multiline_text((32,42),'Brand: Acme\nColour: Blue\nCategory: formal',fill='black',font=ImageFont.load_default(size=42),spacing=20)
 for fmt in ('PNG','PDF'):
  out=io.BytesIO()
  image.save(out,format=fmt)
  rows,err=extract(fmt.lower(),out.getvalue())
  assert not err and rows[0]['fields']['brand']=='Acme'
 print('reader overlay passed XLSX, PNG and scanned PDF')
"""
                print(docker("exec", api, "python", "-c", reader_probe))
                now = int(time.time())
                token = jwt.encode(
                    {
                        "iss": issuer,
                        "sub": str(sub),
                        "iat": now - 1,
                        "exp": now + 120,
                        "aud": "authenticated",
                        "role": "authenticated",
                        "is_anonymous": False,
                        "session_id": str(uuid4()),
                    },
                    signing,
                    algorithm="ES256",
                    headers={"kid": "temporary"},
                )
                check = """import httpx,sys,uuid
with httpx.Client(base_url='http://127.0.0.1:8080/v2/setup/',trust_env=False,
                  headers={'Authorization':'Bearer '+sys.stdin.read()}) as c:
 state=c.get('inbox').json()
 assert not state['branches'] and len(state['offers'])==1
 item=state['offers'][0]
 assert item['role']=='owner' and item['name']=='Local branch'
 body={'id':item['id']}
 branch=c.post('accept',json=body).json()['store_id']
 assert c.post('accept',json=body).status_code==409
 assert c.get('inbox').json()['branches']==[dict(name='Local branch',store_id=branch,staff_role='owner')]
 base='http://127.0.0.1:8080/v2/'
 grant=c.post(base+'sessions/select-store',headers={'Idempotency-Key':str(uuid.uuid4())},json={'store_id':branch}).json()
 auth={'Authorization':'Bearer '+grant['access_token']}
 view=c.get(base+'desk/overview',headers=auth).json()
 assert c.get(base+'imports/queue',headers=auth).json()['batches']==[]
 import base64,time
 sample='supplier_key,display_code,brand,style_id,collection,category,garment_type,colour,size_label,size_system,size_market,basis,dimension,landmark,source_unit,source_value'+chr(10)+'B101,BLUE,Sample,B1,men,formal,shirt,Blue,M,alpha,IN,body,chest,underarm,in,36-38'
 def submit(endpoint,payload):
  r=c.post(base+'imports/'+endpoint,headers={**auth,'Idempotency-Key':str(uuid.uuid4())},json=payload)
  assert r.status_code==200,r.status_code
  return r.json()
 batch=submit('upload',{'name':'test.csv','content':base64.b64encode(sample.encode()).decode()})['batch']
 for _ in range(60):
  data=c.get(base+'imports/review?batch='+batch,headers=auth).json()
  if data['rows']:break
  time.sleep(.1)
 assert data['rows'][0]['bounds']==['91.440','96.520']
 submit('action',dict(batch=batch,line=1,version=1,action='approve',confirm='36-38'))
 assert submit('action',dict(batch=batch,line=1,version=2,action='publish'))['variant']
 assert c.get(base+'desk/overview',headers=auth).json()['unreceived']==1
 print('supplier review, chart conversion and zero-stock publication passed')
 def intake(path,body):
  r=c.post(base+'receiving/'+path,headers={**auth,'Idempotency-Key':str(uuid.uuid4())},json=body)
  assert r.status_code==200,(path,r.status_code)
  return r.json()
 item=intake('search',{'query':''})['items'][0]
 target=dict(variant=item['variant'], revision=item['revision'],tag='FV0123456789ABCDEF0123')
 prepared=intake('action',dict(target,action='prepare'))
 receipt=intake('action',dict(action='receive',intent=prepared['id']))
 for _ in range(2):
  assert intake('label',target)['piece']==receipt['piece']
 assert intake('detail',dict(variant=item['variant']))['item']['quantity']==1
 print('committed intake and two QR renders for one piece passed')
 def counter_step(payload):
  r=c.post(base+'counter/action',headers={**auth,'Idempotency-Key':str(uuid.uuid4())},json=payload)
  assert r.status_code==200,r.status_code
  return r.json()
 sale=None
 for kind,expected in [('sale',0),('hold',0),('release',1)]:
  draft=counter_step(dict(action='prepare',kind=kind,tags=[target['tag']],sale=sale,inspected=bool(sale),reason='check' if sale else None))
  job=counter_step(dict(action='confirm',job=draft['id']))
  sale=sale or job['operation']
  assert job['state']=='committed'
  counter_step(dict(action='close',job=draft['id']))
  assert intake('detail',dict(variant=item['variant']))['item']['quantity']==expected
 report=c.get(base+'desk/report?days=7',headers=auth)
 assert report.status_code==200,report.status_code
 rows=report.json()['days']
 assert len(rows)==7 and [sum(d[k] for d in rows) for k in ('sold','returned','held','released')]==[1,1,1,1]
 print('sale, inspection hold, release and report passed')
 assert view['available']==0 and view['store_id']==branch and view['roster']['members'][0]['self']
 assert c.post(base+'desk/change',headers={**auth,'Idempotency-Key':str(uuid.uuid4())},
    json={'action':'zone','zone':'Asia/Kolkata','version':view['version']}).status_code==204
 assert c.get(base+'desk/overview',headers=auth).json()['zone']=='Asia/Kolkata'
 assert c.post('end-access',json={}).status_code==204
 assert c.get(base+'desk/overview',headers=auth).status_code==401
 assert c.get('inbox').status_code==403
 print('one new store, replay refused, branch overview and timezone verified, access ended')"""
                print(
                    docker(
                        "exec", "-i", api, "python", "-c", check, data=token.encode()
                    )
                )
            print(info["Id"], migrations[-1].name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("--staff-setup", action="store_true")
    args = parser.parse_args()
    smoke(args.image, setup=args.staff_setup)
