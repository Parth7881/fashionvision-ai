"""Linux-only path on Docker. Synthetic driver and immutable API, no outside network."""

import hashlib
import json
import re
import secrets
import subprocess
import sys
import time
from types import SimpleNamespace
from uuid import uuid4

import services
from test_monitor import DOCKER, HERE

sys.path.insert(0, str(HERE.parent / "backend/.deps"))
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

sys.path.insert(0, str(HERE.parent / "backend"))
import test_registered as fixture

DRIVER = r"""
import json,sys,socket,time,pathlib
p=pathlib.Path('/run/fv-station')
cfg,packets=json.loads(sys.argv[1])
file=p/'rig.json'
file.write_text(cfg)
file.chmod(0o600)
socks=[]
for name in ('front','back'):
    s=socket.socket(socket.AF_UNIX)
    s.bind(str(p/(name+'.sock')))
    s.listen(1)
    socks.append(s)
for s,data in zip(socks,packets):
    with s.accept()[0] as conn:
        assert json.loads(conn.makefile('rb').readline())==data['visit']
        if s is socks[0]:
            utc=time.time_ns()-300000000
        for i,f in enumerate(data['frames']):
            f['utc_ns']=utc+i*100000000
        conn.sendall(json.dumps(data,separators=(',',':')).encode()+b'\n')
time.sleep(120)
"""
READ = r"""
import os,sys,pathlib
from fashion_api.station import configure, Visit, Report
v=Visit.model_validate_json(sys.argv[1])
p=pathlib.Path('/run/fv-station')
try:(p/'unexpected').touch()
except OSError:pass
else:raise AssertionError('Writable installation')
try:configure(dict(os.environ,FV_RIG_SHA256='0'*64))
except ValueError:pass
else:raise AssertionError('Unexpected rig accepted')
s=configure(os.environ)
report=Report.model_validate_json(s.read(v))
assert s.require_registered and report.visit==v and s.approved_survey==os.environ["FV_STATION_SURVEY"]
from unittest.mock import Mock
from fashion_api.camera import DepthAnalysis
from fashion_api.station import Failure
c=Mock()
c.execute.return_value.fetchone.return_value={"station":"different"}
try:s.bind(c,{"store_id":1,"device_id":2},DepthAnalysis.model_construct())
except Failure as err:assert err.status==403 and err.code=="station_unavailable"
else:raise AssertionError("Survey mismatch passed")
assert [x.exposure_ns for x in (*report.front,*report.side)]==[10**12+i*100000000 for i in range(4)]
print('registered')
"""


def run(image):
    if not re.fullmatch("sha256:[a-f0-9]{64}", image):
        raise ValueError("Supply immutable Linux candidate")
    v = fixture.t.visit()
    rig = fixture.rig(v)
    rig.forward.path = services.DIRECTORY + "/front.sock"
    rig.reverse.path = services.DIRECTORY + "/back.sock"
    cfg = "[" + rig.model_dump_json() + "]"
    digest = hashlib.sha256(cfg.encode()).hexdigest()
    volume = "fv-station-" + digest
    plan = {
        "station": {"survey": fixture.t.PROFILE, "rigSha256": digest},
        "services": {},
        "identity": "https://staff.retailfixture.dev",
        "outfits": False,
    }
    route = SimpleNamespace(state={"image": image[7:]})
    owner = uuid4().hex
    containers = []

    def docker(*args):
        p = subprocess.run(
            [*DOCKER, *args], capture_output=True, text=True, timeout=40, check=False
        )
        if p.returncode:
            raise RuntimeError(p.stderr[-600:])
        return p.stdout.strip()

    def start(mount, *args):
        cid = docker(
            "run",
            "-d",
            "--pull=never",
            "--network",
            "none",
            "--no-healthcheck",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt",
            "no-new-privileges:true",
            "-v",
            mount,
            *args,
        )
        containers.append(cid)
        return cid

    docker("volume", "create", "--label", "fvtest=" + owner, volume)
    if (
        docker("volume", "inspect", "--format", '{{index .Labels "fvtest"}}', volume)
        != owner
    ):
        raise RuntimeError("Not a new fixture volume")
    mount = volume + ":" + services.DIRECTORY
    try:
        docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--pull=never",
            "--read-only",
            "--cap-drop=ALL",
            "--cap-add=CHOWN",
            "--user",
            "0:0",
            "-v",
            mount,
            image,
            "python",
            "-c",
            "import os;p='/run/fv-station';os.chmod(p,0o700);os.chown(p,65532,65532)",
        )
        driver = start(
            mount,
            image,
            "python",
            "-B",
            "-c",
            DRIVER,
            json.dumps([cfg, fixture.packets(rig, v)], separators=(",", ":")),
        )
        key = (
            ec.generate_private_key(ec.SECP256R1())
            .public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode()
            .strip()
            .replace("\n", "\\n")
        )
        api = start(
            mount + ":ro",
            "-e",
            "FV_DEPTH_RIG=" + services.RIG,
            "-e",
            "FV_RIG_SHA256=" + digest,
            "-e",
            "FV_STATION_SURVEY=" + fixture.t.PROFILE,
            "-e",
            "FV_STAFF_DESKTOP=1",
            "-e",
            "FV_STAFF_ISSUER=" + plan["identity"] + "/auth/v1",
            "-e",
            "FV_STAFF_JWT_PUBLIC_KEY=" + key,
            "-e",
            "FV_STAFF_JWT_KID=temporary",
            "-e",
            "FV_STAFF_TOKEN_KEY=" + secrets.token_hex(32),
            image,
            "python",
            "-c",
            "import time;time.sleep(150)",
        )
        for _ in range(20):
            if (
                docker(
                    "exec",
                    api,
                    "python",
                    "-c",
                    "import pathlib;print(pathlib.Path('/run/fv-station/back.sock').is_socket())",
                )
                == "True"
            ):
                break
            time.sleep(0.2)
        edge = SimpleNamespace(docker=docker)
        services.verify(edge, api, route, plan)
        try:
            services.verify(
                edge, api, route, dict(plan, identity="https://wrong.retailfixture.dev")
            )
        except RuntimeError:
            pass
        else:
            raise AssertionError("Mismatched issuer passed")
        try:
            services.verify(edge, driver, route, plan)
        except ValueError:
            pass
        else:
            raise AssertionError("Writable mount passed")
        if (
            docker("exec", api, "python", "-B", "-c", READ, v.model_dump_json())
            != "registered"
        ):
            raise AssertionError("Lost registered capture")
        print(
            "Verified two Unix feeds, four exposures, immutable rig, wrong digest rejection and read-only volume"
        )
    finally:
        if containers:
            docker("rm", "-fv", *containers)
        docker("volume", "rm", volume)


if __name__ == "__main__":
    run(sys.argv[1])
