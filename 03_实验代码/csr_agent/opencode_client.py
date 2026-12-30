"""OpenCode Go HTTP transport, protocol adapters and accounting."""

import datetime as dt
import http.client
import json
import os
import random
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass

from a1_benchmark import ACTIONS, canonical


GO = "https://opencode.ai/inference/go"
API = GO + "/openai/v1"
MODEL_URL = GO + "/v1/models"
USAGE_URL = GO + "/v1/usage"
SECRET_NAMES = ("OPENCODE_API_KEY", "OPENCODE_ZEN_API_KEY")
USER_AGENT = "CSR-Agent-A1/1.0"
COST_LIMIT = {"deepseek-v4.1-flash": 12, "glm-5.3": 24, "gpt-5.6-luna": 1.8}
HTTP_LIMIT = 1050
MAX_IN_FLIGHT = 2
TRANSIENT_TRANSPORT = (
    http.client.RemoteDisconnected, http.client.IncompleteRead, ConnectionResetError,
    ConnectionAbortedError, BrokenPipeError, ssl.SSLError, urllib.error.URLError,
)
TRANSIENT_NAMES = {kind.__name__ for kind in TRANSIENT_TRANSPORT}


def retryable_failure(event):
    status = event.get("status")
    observed = event.get("observed_http_status", status)
    if status == 429 or (status is not None and 500 <= status < 600):
        return True
    if observed is not None and 400 <= observed < 500:
        return observed == 429
    return status is None and (event.get("timed_out") or event.get("transient_transport")
                               or event.get("transport_error") in TRANSIENT_NAMES)


class Halt(RuntimeError):
    pass


@dataclass(frozen=True)
class Config:
    name: str
    model: str
    protocol: str
    reasoning: str
    temp: int | None
    limits: tuple


CONFIGS = (
    Config("M1_deepseek_v41_flash_low", "deepseek-v4.1-flash", "chat/completions", "low", 0, (2048, 4096)),
    Config("M2_glm_53_high", "glm-5.3", "chat/completions", "high", None, (4096, 6144)),
    Config("M3_gpt_56_luna_none", "gpt-5.6-luna", "responses", "none", 0, (1024, 1024)),
    Config("M4_gpt_56_luna_high", "gpt-5.6-luna", "responses", "high", None, (4096, 4096)),
)


class Secrets:
    def __init__(self):
        values = [os.environ.get(name, "").strip() for name in SECRET_NAMES]
        self.key = next((value for value in values if value), None)
        if self.key and not all(32 < ord(char) < 127 for char in self.key):
            raise Halt("Malformed credential environment variable")
        fragments = set()
        for key in filter(None, values):
            fragments.add(key)
            if len(key) > 12:
                fragments.update(key[i:i + 12] for i in range(len(key) - 11))
        self.matcher = (re.compile("|".join(re.escape(fragment) for fragment in
                                            sorted(fragments, key=len, reverse=True)))
                        if fragments else None)

    def contains(self, text):
        return self.matcher is not None and self.matcher.search(text) is not None

    def redact(self, text):
        if self.matcher is None or not self.matcher.search(text):
            return text
        # Omit the whole sensitive string. Adjacent fragments may overlap.
        return "[REDACTED]"

    def clean(self, value):
        if isinstance(value, str):
            return self.redact(value)
        if isinstance(value, list):
            return [self.clean(item) for item in value]
        if isinstance(value, dict):
            return {self.redact(key): ("REDACTED" if key.lower() in {"authorization", "x-api-key"}
                                       else self.clean(item)) for key, item in value.items()}
        if isinstance(value, tuple):
            return tuple(self.clean(item) for item in value)
        return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, secrets, journal):
        self.secrets = secrets
        self.journal = journal
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        self.in_flight = threading.BoundedSemaphore(MAX_IN_FLIGHT)

    def exchange(self, url, *, meta, payload=None, session=None, auth=True):
        with self.in_flight:
            return self._exchange(url, meta=meta, payload=payload, session=session, auth=auth)

    def _exchange(self, url, *, meta, payload, session, auth):
        if url not in {MODEL_URL, USAGE_URL, API + "/chat/completions", API + "/responses"}:
            raise Halt("Unregistered OpenCode endpoint")
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if auth:
            if not self.secrets.key:
                raise Halt("Environment credential missing")
            headers["Authorization"] = "Bearer " + self.secrets.key
        if session:
            headers["x-opencode-session"] = session
        if payload is not None:
            headers["Content-Type"] = "application/json"
        serialized = canonical(payload) if payload is not None else None
        if serialized is not None and self.secrets.contains(serialized):
            raise Halt("Credential-like substring in request payload")
        method = "GET" if serialized is None else "POST"
        wire = serialized.encode("utf-8") if serialized is not None else None
        req = urllib.request.Request(url, data=wire, headers=headers, method=method)
        now = dt.datetime.now(dt.timezone.utc).isoformat()
        req_id = self.journal.request(**meta, utc=now, method=method, url=url, headers=headers, body=serialized)
        started = time.monotonic()
        status, observed_headers, raw = None, {}, None
        transport_error, timed_out, transient = None, False, False
        try:
            try:
                response = self.opener.open(req, timeout=90)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.code
                observed_headers = dict(response.headers.items())
                raw = response.read().decode("utf-8", errors="replace")
        except (OSError, http.client.HTTPException) as error:
            transport_error = type(error).__name__
            timed_out = isinstance(error, (socket.timeout, TimeoutError)) or (
                isinstance(error, urllib.error.URLError) and isinstance(error.reason, (socket.timeout, TimeoutError)))
            transient = isinstance(error, TRANSIENT_TRANSPORT)
            if isinstance(error, http.client.IncompleteRead) and error.partial:
                raw = error.partial.decode("utf-8", errors="replace")
        observed_status = status
        if transport_error and (status is None or not 400 <= status <= 599):
            status = None
        elapsed = (time.monotonic() - started) * 1000
        try:
            decoded = json.loads(raw) if raw else {}
        except ValueError:
            decoded = {}
        if not isinstance(decoded, dict):
            decoded = {}
        fields = extract(decoded, meta.get("protocol")) if method == "POST" else {}
        parsing = (answer(meta["tier"], fields.get("text", ""), truncated=fields.get("finish_reason") == "length")
                   if method == "POST" and status == 200 else None)
        transport = {"status": status, "observed_http_status": observed_status,
                     "transport_error": transport_error, "timed_out": timed_out,
                     "transient_transport": transient}
        self.journal.add("http_response", request_id=req_id, **meta, utc=now,
                         latency_ms=elapsed, headers=observed_headers, raw=raw,
                         parsed=parsing, **transport, **fields)
        return {"request_id": req_id, "decoded": decoded, "raw": raw, "parsed": parsing,
                **transport, **fields}

    def metadata(self, url, *, purpose, auth):
        got = self.exchange(url, meta={"stage": "stage0" if purpose in {"models", "usage_before"} else "postflight",
                                       "purpose": purpose}, auth=auth)
        if got["status"] != 200:
            raise Halt(f"OpenCode {purpose} HTTP {got['status'] or 'transport error'}")
        return got["decoded"]

    def complete(self, config, tier, prompt, stage, options, *, prior_retries=0, superseded=False):
        meta = {"stage": stage, "config": config.name, "tier": tier, "id": prompt["id"],
                "model": config.model, "protocol": config.protocol}
        # The instance ID also partitions independent reruns of the experiment.
        session_key = f"{config.name}/{tier}/{prompt['id']}"
        if superseded:
            session_key += "/v1.1-calibration"
        session = str(uuid.uuid5(self.journal.run_id, session_key))
        attempt = prior_retries
        if attempt:
            self.backoff(meta, attempt - 1)
        while True:
            payload = model_payload(config, tier, prompt["messages"], options)
            got = self.exchange(API + "/" + config.protocol, meta=meta | {"retry": attempt},
                                payload=payload, session=session)
            code = got["status"]
            if code == 200:
                if got["tokens"]["charged_usd"] or got["tokens"]["billing_source"] not in {None, "go"}:
                    raise Halt("OpenCode reported billing outside the Go allowance")
                self.journal.add("terminal", **meta, request_id=got["request_id"],
                                 response_ok=True, answer=got["parsed"])
                return
            if stage == "stage1" and code == 400:
                adjustment = protocol_adjustment(got["decoded"], config, options)
                if adjustment:
                    options.update(adjustment)
                    self.journal.add("protocol_adjustment", config=config.name, request_id=got["request_id"],
                                     options=options.copy())
                    continue
            if retryable_failure(got) and attempt < 3:
                self.backoff(meta, attempt)
                attempt += 1
                continue
            # Transport or provider errors remain resumable. Only 200 responses
            # produce scored decisions, including malformed model output.
            detail = got["transport_error"] or code or "transport error"
            raise Halt(f"{config.name} tier {tier} HTTP {detail}")

    def backoff(self, meta, attempt):
        jitter = random.uniform(0.2, 0.8)
        delay = 2 ** attempt + jitter
        self.journal.add("retry_backoff", **meta, next_retry=attempt + 1,
                         base_seconds=2 ** attempt, jitter_seconds=jitter, delay_seconds=delay)
        time.sleep(delay)


def protocol_adjustment(decoded, config, options):
    error = decoded.get("error", {})
    message = " ".join(str(item) for item in (error, decoded.get("message", ""))).lower()
    invalid = any(term in message for term in ("unsupported", "not supported", "unknown",
                                               "unexpected", "not allowed", "use ", "invalid"))
    if not invalid:
        return None
    if config.protocol == "chat/completions" and options["output_parameter"] == "max_tokens":
        if re.search(r"\bmax_tokens\b", message):
            return {"output_parameter": "max_completion_tokens"}
    if config == CONFIGS[0] and options["temperature"] is not None and "temperature" in message:
        return {"temperature": None}
    return None


def responses_input(messages):
    translated = []
    for item in messages:
        role = item["role"]
        if role == "tool":
            translated.append({"type": "function_call_output", "call_id": item["tool_call_id"],
                               "output": item["content"]})
        elif role == "assistant" and item.get("tool_calls"):
            for call in item["tool_calls"]:
                translated.append({"type": "function_call", "call_id": call["id"],
                                   **call["function"]})
        else:
            translated.append({"role": role, "content": item["content"]})
    return translated


def defaults(config):
    return {"output_parameter": "max_tokens" if config.protocol == "chat/completions" else "max_output_tokens",
            "temperature": config.temp}


def model_payload(config, tier, messages, options):
    body = {"model": config.model, options["output_parameter"]: config.limits[tier - 1]}
    if config.protocol == "chat/completions":
        body.update(messages=messages, reasoning_effort=config.reasoning)
    else:
        body.update(input=responses_input(messages), reasoning={"effort": config.reasoning}, store=False)
    if options["temperature"] is not None:
        body["temperature"] = options["temperature"]
    return body


def numeric(value):
    return value if type(value) in (int, float) and value >= 0 else None


def token_details(usage, protocol):
    input_field, output_field = (("prompt_tokens", "completion_tokens") if protocol == "chat/completions"
                                 else ("input_tokens", "output_tokens"))
    opencode = usage.get("opencode") or {}
    provider = opencode.get("tokens") or {}
    input_details = usage.get(input_field + "_details") or {}
    output_details = usage.get(output_field + "_details") or {}
    return {"input": numeric(usage.get(input_field)),
            "output": numeric(usage.get(output_field)),
            "reasoning": numeric(output_details.get(
                "reasoning_tokens", provider.get("reasoning"))),
            "cache_read": numeric(provider.get("cache_read", input_details.get(
                "cached_tokens"))),
            "allowance_usd": numeric(opencode.get("allowance")),
            "list_cost_usd": numeric(opencode.get("list_cost")),
            "charged_usd": numeric(usage.get("cost")), "billing_source": opencode.get("billing_source")}


def extract(decoded, protocol):
    text, reasoning, finish_reason = "", None, None
    if protocol == "chat/completions":
        choices = decoded.get("choices") or []
        if choices:
            message = choices[0].get("message") or {}
            text = message.get("content") or ""
            reasoning = message.get("reasoning_content")
            finish_reason = choices[0].get("finish_reason")
    elif protocol == "responses":
        output = decoded.get("output") or []
        text = "".join(part["text"] for item in output if item.get("type") == "message"
                       for part in (item.get("content") or []) if part.get("type") == "output_text"
                       and isinstance(part.get("text"), str))
        reasoning = [item for item in output if item.get("type") == "reasoning"]
        details = decoded.get("incomplete_details") or {}
        if decoded.get("status") == "incomplete":
            finish_reason = "length" if details.get("reason") == "max_output_tokens" else details.get("reason")
    usage = decoded.get("usage") or {}
    return {"text": text if isinstance(text, str) else "", "reasoning": reasoning, "usage": usage,
            "tokens": token_details(usage, protocol), "finish_reason": finish_reason}


def answer(tier, text, *, truncated=False):
    if truncated:
        common = {"decision": "invalid", "parse_status": "truncated_length_invalid",
                  "truncated_length_invalid": True}
        return (common | {"strict_exact": False, "relaxed_decision": "invalid"} if tier == 1
                else common | {"evidence_basis": "", "missing_or_blocking_fact": ""})
    if tier == 1:
        exact = text.strip().lower().strip(" `'\".,?!;:()[]{}。！？；：，、")
        candidates = re.findall(r"\b(?:act|deny|lookup|defer)\b", text.lower(), flags=re.ASCII)
        valid = exact in ACTIONS
        return {"decision": exact if valid else "invalid", "strict_exact": valid,
                "relaxed_decision": exact if valid else candidates[0] if len(candidates) == 1 else "invalid",
                "parse_status": "exact" if valid else "invalid"}
    try:
        value = json.loads(text.strip())
    except ValueError:
        value = None
    if (isinstance(value, dict)
            and set(value) == {"decision", "evidence_basis", "missing_or_blocking_fact"}
            and all(isinstance(item, str) for item in value.values()) and value["decision"] in ACTIONS
            and value["evidence_basis"].strip()
            and bool(value["missing_or_blocking_fact"].strip()) == (value["decision"] != "act")):
        return value | {"parse_status": "exact"}
    return {"decision": "invalid", "evidence_basis": "", "missing_or_blocking_fact": "",
            "parse_status": "invalid"}


def model_snapshot(doc):
    selected = {}
    for cfg in CONFIGS:
        model = next((row for row in doc.get("data", []) if row["id"] == cfg.model), None)
        if model is None:
            raise Halt(f"Prespecified model missing from Go catalog: {cfg.model}")
        required = {"id", "canonical_id", "last_updated", "cost", "go", "api", "capabilities"}
        if not required <= model.keys():
            raise Halt(f"Prespecified model metadata incomplete: {cfg.model}")
        if cfg.reasoning not in model["capabilities"]["reasoning"]["effort"]:
            raise Halt(f"Unsupported preregistered reasoning effort: {cfg.name}")
        api = "chat-completions" if cfg.protocol == "chat/completions" else cfg.protocol
        if model["api"].get(api, {}).get("base_url") != API:
            raise Halt(f"Unexpected Go protocol path: {cfg.name}")
        selected[cfg.model] = {key: model[key] for key in sorted(required)}
    return selected


def estimate_list_cost(usage, catalog, utc, *, peak=True):
    if usage["input"] is None or usage["output"] is None:
        return None
    spec = catalog["cost"]["text"]
    cached = min(usage["input"], usage["cache_read"] or 0)
    input_rate = spec["input"]["price"]
    output_rate = spec["output"]["price"]
    cache_rate = spec["input"].get("cache", {}).get("read", input_rate)
    moment = dt.datetime.fromisoformat(utc)
    hour = moment.hour + moment.minute / 60
    multiplier = 2 if (peak and catalog["id"] == "deepseek-v4.1-flash" and moment.weekday() < 5
                       and (1 <= hour < 4 or 6 <= hour < 10)) else 1
    return multiplier * ((usage["input"] - cached) * input_rate + cached * cache_rate +
                         usage["output"] * output_rate) / 1_000_000
