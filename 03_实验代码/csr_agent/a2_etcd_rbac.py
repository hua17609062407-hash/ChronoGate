"""Native RBAC transport around a disposable loopback etcd instance."""

import base64
import contextlib
import hashlib
import http.client
import json
import os
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path


def packed(value):
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def unpacked(value):
    return base64.b64decode(value).decode("utf-8")


def serial(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def end_of(prefix):
    return prefix[:-1] + chr(ord(prefix[-1]) + 1)


@dataclass(frozen=True)
class Cell:
    value: object
    create: int
    mod: int


@dataclass
class Identity:
    name: str
    actor: str
    password: str
    token: str | None = None


class RpcError(RuntimeError):
    def __init__(self, status, data, rpc):
        super().__init__(data.get("message", data.get("error", str(status))))
        self.status, self.data, self.rpc = status, data, rpc

    def reason(self):
        message = str(self)
        if "permission denied" in message:
            return "permission_denied"
        if "required revision has been compacted" in message:
            return "compacted"
        return "etcd_error"


class Etcd:
    def __init__(self, port, journal):
        self.port, self.log = port, journal
        self.root = Identity("root", "root", secrets.token_urlsafe(24))
        self.auth_lock = threading.RLock()
        self.compact_lock = threading.Lock()
        self.rpc_lock = threading.Lock()
        self.rpc_number = getattr(journal, "etcd_high", 0)

    def wire(self, path, body, identity, context, *, register=False):
        raw = serial(body) if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        redacted = headers.copy()
        if identity and identity.token:
            headers["Authorization"] = identity.token
            redacted["Authorization"] = "REDACTED"
        actor = identity.actor if identity else ("auth_subject" if register else "bootstrap")
        label = identity.name if identity else (body["name"] if register else actor)
        if body and "password" in body:
            self.log.protect(body["password"])
            logged = serial(body | {"password": "REDACTED"})
        else:
            logged = raw
        with self.rpc_lock:
            self.rpc_number += 1
            rpc = self.rpc_number
        self.log("etcd_request", rpc_id=rpc, endpoint=path, actor=actor, identity=label,
                 context=context, method="GET" if body is None else "POST", headers=redacted, wire=logged,
                 auth_digest=token_label(identity.token) if identity and identity.token else None)
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        status, wire = None, None
        try:
            client.request("GET" if body is None else "POST", path, body=raw, headers=headers)
            response = client.getresponse()
            status, wire = response.status, response.read().decode()
            result = json.loads(wire)
        except (OSError, ValueError, http.client.HTTPException) as error:
            self.log("etcd_response", rpc_id=rpc, endpoint=path, actor=actor, identity=label,
                     context=context, status=status, wire=None, error_type=type(error).__name__)
            raise
        finally:
            client.close()
        if register and 200 <= status < 300:
            token = result["token"]
            self.log.protect(token)
            wire = serial(result | {"token": token_label(token)})
        self.log("etcd_response", rpc_id=rpc, endpoint=path, actor=actor, identity=label,
                 context=context, status=status, wire=wire)
        if not 200 <= status < 300:
            raise RpcError(status, result, rpc)
        return result

    def call(self, endpoint, body, actor, context):
        try:
            return self.wire(endpoint, body, actor, context)
        except RpcError as err:
            if actor is None or not any(s in str(err) for s in ("revision of auth store is old",
                                                                "invalid auth token")):
                raise
            self.authenticate(actor, context)
            return self.wire(endpoint, body, actor, context)

    def authenticate(self, principal, context):
        value = self.wire("/v3/auth/authenticate", {"name": principal.name, "password": principal.password},
                          None, context, register=True)
        principal.token = value["token"]

    def boot(self):
        observed = self.wire("/version", None, None, "stage0/version")
        assert observed["etcdserver"] == "3.5.5"
        for route, body in (("role/add", {"name": "root"}),
                            ("user/add", {"name": "root", "password": self.root.password}),
                            ("user/grant", {"user": "root", "role": "root"}), ("enable", {})):
            self.wire("/v3/auth/" + route, body, None, "stage0/native_auth")
        self.authenticate(self.root, "stage0/native_auth")
        return observed

    def principal(self, scope, actor, permissions):
        tag = hashlib.sha256(scope.encode()).hexdigest()[:20]
        role = f"{actor}_{tag}"
        principal = Identity(role, actor, secrets.token_urlsafe(24))
        context = scope + "/auth"
        def admin(route, body):
            return self.call("/v3/auth/" + route, body, self.root, context)
        with self.auth_lock:
            admin("role/add", {"name": role})
            for key, access, is_prefix in permissions:
                perm = {"permType": access, "key": packed(key)}
                if is_prefix:
                    perm["range_end"] = packed(end_of(key))
                admin("role/grant", {"name": role, "perm": perm})
            admin("user/add", {"name": role, "password": principal.password})
            admin("user/grant", {"user": role, "role": role})
            self.authenticate(principal, context)
        return principal

    @staticmethod
    def r_op(key, revision=None, *, prefix=False, keys_only=False):
        result = {"key": packed(key)}
        if revision is not None:
            assert revision > 0
            result["revision"] = str(revision)
        if prefix:
            result["range_end"] = packed(end_of(key))
        if keys_only:
            result["keys_only"] = True
        return {"request_range": result}

    @staticmethod
    def p_op(key, value):
        return {"request_put": {"key": packed(key), "value": packed(serial(value))}}

    @staticmethod
    def cells(result):
        return {unpacked(row["key"]): Cell(json.loads(unpacked(row["value"])) if row.get("value") else None,
                                          int(row["create_revision"]), int(row["mod_revision"]))
                for row in result.get("kvs", [])}

    def range(self, actor, key, context, *, revision=None, prefix=False, keys_only=False):
        wire = self.r_op(key, revision, prefix=prefix, keys_only=keys_only)["request_range"]
        result = self.call("/v3/kv/range", wire, actor, context)
        return version(result), self.cells(result)

    def put(self, actor, key, value, context):
        return self.call("/v3/kv/put", self.p_op(key, value)["request_put"], actor, context)

    def delete(self, actor, key, context):
        return self.call("/v3/kv/deleterange", {"key": packed(key)}, actor, context)

    def txn(self, actor, compares, operations, context):
        tests = [{"key": packed(key), "target": "MOD", "result": "EQUAL", "mod_revision": str(rev)}
                 for key, rev in sorted(compares.items())]
        return self.call("/v3/kv/txn", {"compare": tests, "success": operations, "failure": []}, actor, context)

    def snapshot(self, actor, keys, context, *, metadata=()):
        result = self.txn(actor, {}, [self.r_op(key, keys_only=key in metadata) for key in keys], context)
        out = {}
        for row in result.get("responses", []):
            out.update(self.cells(row["response_range"]))
        return version(result), out

    def compact(self, scope, context):
        with self.compact_lock:
            rev = version(self.put(self.root, scope + "compact-marker", True, context))
            return self.call("/v3/kv/compaction", {"revision": str(rev), "physical": True}, self.root, context)


def token_label(value):
    return "ETCD_TOKEN_SHA8:" + hashlib.sha256(value.encode()).hexdigest()[:8]


def version(response):
    return int(response["header"]["revision"])


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def lab(binary, journal, parent=None):
    port, private = free_port(), free_port()
    while port == private:
        private = free_port()
    local, peer = f"http://127.0.0.1:{port}", f"http://127.0.0.1:{private}"
    with tempfile.TemporaryDirectory(prefix="csr-a2-etcd-", dir=parent) as temp:
        directory = Path(temp)
        args = [str(binary.resolve()), "--name", "a2", "--data-dir", str(directory / "data"),
                "--listen-client-urls", local, "--advertise-client-urls", local,
                "--listen-peer-urls", peer, "--initial-advertise-peer-urls", peer,
                "--initial-cluster", f"a2={peer}", "--auth-token-ttl", "43200",
                "--bcrypt-cost", "4", "--log-level", "error"]
        env={key:value for key,value in os.environ.items()
             if key not in {"OPENCODE_API_KEY","OPENCODE_ZEN_API_KEY"}}
        with (directory / "server.log").open("wb") as server_output:
            with subprocess.Popen(args, stdout=server_output, stderr=server_output, env=env) as process:
                deadline = time.monotonic() + 15
                try:
                    while True:
                        assert process.poll() is None and time.monotonic() < deadline, "Dedicated etcd startup"
                        try:
                            with socket.create_connection(("127.0.0.1", port), timeout=.2):
                                break
                        except OSError:
                            time.sleep(.05)
                    journal("etcd_instance", bind="loopback", bcrypt_cost=4, token_ttl_seconds=43200)
                    yield Etcd(port, journal)
                finally:
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=8)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=5)
        journal("etcd_process_log", content=(directory / "server.log").read_text(errors="replace"))
