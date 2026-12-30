"""Local etcd v3 JSON gateway client with an audit trail per exchange."""

import base64
import http.client
import json
from itertools import count
from urllib.parse import urlsplit

from version_proof import Cell


def b64(value):
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def wire_json(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, ensure_ascii=True)


class EtcdError(RuntimeError):
    def __init__(self, status, body, rpc_id):
        super().__init__(body.get("message", body.get("error", str(status))))
        self.status = status
        self.body = body
        self.rpc_id = rpc_id

    @property
    def compacted(self):
        return "mvcc: required revision has been compacted" in str(self)


class Etcd:
    def __init__(self, url, log):
        endpoint = urlsplit(url)
        if (endpoint.scheme != "http" or endpoint.hostname not in {"127.0.0.1", "::1"}
                or endpoint.path not in {"", "/"} or endpoint.username is not None
                or endpoint.query or endpoint.fragment):
            raise ValueError("Use a dedicated loopback HTTP etcd endpoint")
        self.host = endpoint.hostname
        self.port = endpoint.port or 2379
        self.log = log
        self.sequence = count(1)

    def request(self, path, body=None, *, context):
        rpc_id = next(self.sequence)
        method = "GET" if body is None else "POST"
        wire = None if body is None else wire_json(body)
        request_headers = {} if body is None else {"Content-Type": "application/json"}
        conn = http.client.HTTPConnection(self.host, self.port, timeout=10)
        self.log("etcd_request", rpc_id=rpc_id, context=context, method=method, endpoint=path,
                 headers=request_headers, wire=wire)
        try:
            conn.request(method, path, body=wire, headers=request_headers)
            response = conn.getresponse()
            status = response.status
            headers = response.getheaders()
            raw = response.read().decode("utf-8")
        except (OSError, http.client.HTTPException) as exc:
            self.log("etcd_response", rpc_id=rpc_id, context=context, status=None,
                     headers=[], wire=None, transport_error=type(exc).__name__)
            raise
        finally:
            conn.close()

        self.log("etcd_response", rpc_id=rpc_id, context=context, status=status,
                 headers=headers, wire=raw)
        result = json.loads(raw)
        if not 200 <= status < 300:
            raise EtcdError(status, result, rpc_id)
        return result

    @staticmethod
    def put_op(key, value):
        return {"request_put": {"key": b64(key), "value": b64(wire_json(value))}}

    @staticmethod
    def range_op(key, revision=None, *, keys_only=False):
        request = {"key": b64(key)}
        if revision is not None:
            if revision <= 0:
                raise ValueError("A historic Range needs a positive revision")
            request["revision"] = str(revision)
        if keys_only:
            request["keys_only"] = True
        return {"request_range": request}

    @staticmethod
    def cells(response):
        result = {}
        for kv in response.get("kvs", []):
            key = base64.b64decode(kv["key"]).decode()
            value = json.loads(base64.b64decode(kv["value"])) if kv.get("value") else None
            result[key] = Cell(value, int(kv["create_revision"]), int(kv["mod_revision"]))
        return result

    def range(self, key, *, context, revision=None, keys_only=False):
        body = self.range_op(key, revision, keys_only=keys_only)["request_range"]
        result = self.request("/v3/kv/range", body, context=context)
        return int(result["header"]["revision"]), self.cells(result).get(key)

    def snapshot(self, keys, *, context, metadata=()):
        reads = [self.range_op(key, keys_only=key in metadata) for key in keys]
        result = self.txn({}, reads, context=context)
        cells = {}
        for response in result["responses"]:
            cells.update(self.cells(response["response_range"]))
        return int(result["header"]["revision"]), cells

    def put(self, key, value, *, context):
        return self.request("/v3/kv/put", self.put_op(key, value)["request_put"], context=context)

    def delete(self, key, *, context):
        return self.request("/v3/kv/deleterange", {"key": b64(key)}, context=context)

    def txn(self, compares, success, *, context):
        tests = [{"key": b64(key), "target": "MOD", "result": "EQUAL", "mod_revision": str(rev)}
                 for key, rev in sorted(compares.items())]
        return self.request("/v3/kv/txn", {"compare": tests, "success": success, "failure": []},
                            context=context)

    def compact(self, revision, *, context):
        return self.request("/v3/kv/compaction", {"revision": str(revision), "physical": True},
                            context=context)
