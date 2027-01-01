"""Isolated Alertmanager test fixtures. Never package this module as a receiver."""

import secrets

from notification_profile import PRODUCTION_HOST, profile
from test_monitor import HERE, ROUTER

# No request bodies or authorization headers in logs. Only validated names and
# status are retained in an ephemeral filesystem. An invalid call fails the test.
SINK = r"""
import http.server, json, ssl, hmac
from pathlib import Path
token=Path('/run/secrets/delivery_token').read_text().strip()
attempts=0
events=Path('/tmp/events')
events.touch()
class Receiver(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args): pass
 def do_POST(self):
  global attempts
  code=400
  event={'invalid':True}
  try:
   assert self.path=='/v1/alerts'
   assert hmac.compare_digest(self.headers['Authorization'],'Bearer '+token)
   n=int(self.headers['Content-Length'])
   assert 1<=n<=1024
   raw=self.rfile.read(n)
   assert token.encode() not in raw and b'PRIVATE_SENTINEL' not in raw
   doc=json.loads(raw)
   assert set(doc)=={'schema','severity','environment','status','firing','resolved'}
   assert doc['environment']==EXPECTED and doc['schema']=='fv.ops.v1'
   assert doc['severity'] in ['page','warn']
   assert isinstance(doc['firing'],list) and isinstance(doc['resolved'],list)
   active=sorted(doc['firing'])
   cleared=sorted(doc['resolved'])
   assert active or cleared
   assert doc['status']==('firing' if active else 'resolved')
   assert all(x in NAMES for x in active+cleared)
   assert doc['severity']==('warn' if (active or cleared)[0] in ['NearCapacity','SlowRequests'] else 'page')
   if doc['severity']=='warn' and active:
    attempts+=1
    code=503 if attempts<=2 else 204
   else:code=204
   event={'code':code,'level':doc['severity'],'active':active,'cleared':cleared}
  except Exception as exc:
   print('Rejected at line',exc.__traceback__.tb_lineno,type(exc).__name__,flush=True)
  finally:
   with events.open('a') as out:print(json.dumps(event),file=out)
   self.send_response(code)
   self.end_headers()
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain('/run/secrets/delivery_ca','/run/secrets/test_key')
server=http.server.HTTPServer(('0.0.0.0',9443),Receiver)
server.socket=ctx.wrap_socket(server.socket,server_side=True)
server.serve_forever()
"""

POST = r"""
import datetime as dt,json,sys,urllib.request
now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
start=now.isoformat() if len(sys.argv)==1 else sys.argv[1]
end=(now+dt.timedelta(seconds=-1 if 'resolve' in sys.argv else 300)).isoformat()
alerts=[]
for name in ['NearCapacity','SlowRequests','PRIVATE_SENTINEL']:
 alerts.append(dict(labels=dict(environment=EXPECTED,severity='warn',alertname=name,store='PRIVATE_SENTINEL'),
        annotations={'comment':'PRIVATE_SENTINEL'},startsAt=start,endsAt=end))
alerts.append(dict(labels=dict(environment="production" if EXPECTED=="staging" else "staging",severity="warn",alertname="SlowRequests",store="WRONG_ENVIRONMENT"),startsAt=start,endsAt=end))
req=urllib.request.Request('http://alertmanager:9093/api/v2/alerts',
    data=json.dumps(alerts).encode(),headers={'Content-Type':'application/json'})
with urllib.request.urlopen(req,timeout=4) as r:assert r.status==200
print(start)
"""

WAIT = r"""
from pathlib import Path
import json,sys,time
for _ in range(180):
 if Path('/tmp/events').exists():
  events=[json.loads(line) for line in Path('/tmp/events').read_text().splitlines()]
  assert all('invalid' not in e for e in events)
  warns=[e for e in events if e['level']=='warn']
  pair=['NearCapacity','SlowRequests']
  if sys.argv[1]=='stock':
   if any('StockQuarantined' in e['active'] and e['code']==204 for e in events):break
  elif len(warns)>=(4 if sys.argv[1]=='resolved' else 3):
   assert [e['code'] for e in warns[:3]]==[503,503,204]
   assert all(e['active']==pair and e['cleared']==[] for e in warns[:3])
   if sys.argv[1]=='resolved':
    assert len(warns)==4 and warns[-1]==dict(level='warn',active=[],cleared=pair,code=204)
   else:assert len(warns)==3
   break
 time.sleep(0.25)
else:raise SystemExit(1)
"""

HEALTH = r"""
import json,sys,time,urllib.parse,urllib.request
for _ in range(80):
 try:
  expr='up{job="delivery"} == 1' if len(sys.argv)==1 else 'ALERTS{alertname="'+sys.argv[1]+'",alertstate="firing"} == 1'
  query=urllib.parse.urlencode({'query':expr})
  result=json.load(urllib.request.urlopen('http://monitor:9090/api/v1/query?'+query,timeout=3))
  if result['data']['result']:break
 except OSError:pass
 time.sleep(1)
else:raise SystemExit(1)
"""


def settings(root, certificate, environment="staging"):
    folder = root / "notification"
    folder.mkdir()
    tls = certificate(
        folder,
        PRODUCTION_HOST if profile(environment) == "production" else "fv-alert-sink",
    )
    (folder / "token").write_text(secrets.token_hex(32))
    return {
        "FV_DELIVERY_TOKEN": str(folder / "token"),
        "FV_DELIVERY_CA": tls["ssl_certfile"],
    }


def fixtures(config, root, image, environment="staging"):
    label = profile(environment)
    services = config["services"]
    am = services["alertmanager"]
    if (
        am["image"] != ROUTER
        or set(am["networks"]) != {"dispatch", "paging"}
        or set(services["monitor"]["networks"]) != {"dispatch", "probes"}
        or am.get("ports")
        or not am["read_only"]
    ):
        raise ValueError("Unexpected router boundary")
    config["secrets"]["test_key"] = {"file": str(root / "notification/key.pem")}
    fixed = {
        "image": image,
        "pull_policy": "never",
        "restart": "no",
        "read_only": True,
        "security_opt": ["no-new-privileges:true"],
        "cap_drop": ["ALL"],
        "tmpfs": ["/tmp:rw,noexec,nosuid,nodev,size=8m"],
        "healthcheck": {"disable": True},
    }
    names = [
        line.split()[-1]
        for line in (HERE / "alerts.yml").read_text().splitlines()
        if "- alert:" in line and "Delivery" not in line
    ]
    services["fv-alert-sink"] = {
        **fixed,
        "networks": {"paging": {"aliases": [PRODUCTION_HOST]}}
        if label == "production"
        else ["paging"],
        "secrets": ["delivery_ca", "delivery_token", "test_key"],
        "command": [
            "python",
            "-c",
            "NAMES=" + repr(names) + "\nEXPECTED=" + repr(label) + "\n" + SINK,
        ],
    }
    services["delivery-probe"] = {
        **fixed,
        "networks": ["dispatch"],
        "command": ["python", "-c", "import time; time.sleep(600)"],
    }


def simulate(compose, path, environment="staging"):
    post = "EXPECTED=" + repr(profile(environment)) + "\n" + POST

    def execute(service, code, *args):
        return (
            compose(path, "exec", "-T", service, "python", "-c", code, *args)
            .decode()
            .strip()
        )

    execute("api", HEALTH)
    start = execute("delivery-probe", post)
    execute("fv-alert-sink", WAIT, "active")
    execute("delivery-probe", post, start)
    execute("api", HEALTH, "DeliveryRequestsFailed")
    # Span a complete aggregation interval before resolving repeated inputs.
    execute("delivery-probe", "import time;time.sleep(17)")
    execute("fv-alert-sink", WAIT, "active")
    execute("delivery-probe", post, start, "resolve")
    execute("fv-alert-sink", WAIT, "resolved")
    print(
        "HTTPS receiver: grouped warn, 503/503/204, failure metric firing, duplicate suppressed, resolution delivered",
        flush=True,
    )


def check_stock(compose, path):
    compose(path, "exec", "-T", "fv-alert-sink", "python", "-c", WAIT, "stock")
    print("Real stock quarantine delivered to isolated HTTPS receiver", flush=True)


def check_outage(compose, path):
    compose(path, "stop", "alertmanager")
    compose(path, "exec", "-T", "api", "python", "-c", HEALTH, "DeliveryUnavailable")
    print("Router stopped: independent Prometheus outage alarm firing", flush=True)
