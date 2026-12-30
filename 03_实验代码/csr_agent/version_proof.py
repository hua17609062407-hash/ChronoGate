"""Commit-time value proofs and target-scoped witness envelopes."""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Cell:
    value: object
    create_rev: int
    mod_rev: int


@dataclass(frozen=True)
class Proof:
    answer: bool | None
    reason: str


def prove(target, layout, cutoff, *, trusted, observed_at=None):
    if not trusted:
        return Proof(None, "version_metadata_unavailable")
    if type(cutoff) is not int or cutoff < 1:
        return Proof(None, "invalid_cutoff")
    if observed_at is not None and observed_at < cutoff:
        return Proof(None, "snapshot_precedes_cutoff")
    if target is None:
        return Proof(None, "target_missing")
    if layout is None:
        return Proof(None, "layout_missing")
    for cell in (target, layout):
        if cell.create_rev < 1 or cell.mod_rev < cell.create_rev:
            return Proof(None, "invalid_revision_metadata")
        if observed_at is not None and cell.mod_rev > observed_at:
            return Proof(None, "inconsistent_snapshot")
    if target.create_rev > cutoff:
        return Proof(None, "target_created_after_commit_cutoff")
    if target.mod_rev > cutoff:
        return Proof(None, "target_modified_after_commit_cutoff")
    if layout.create_rev > cutoff or layout.mod_rev > cutoff:
        return Proof(None, "layout_modified_after_commit_cutoff")
    if type(target.value) is not bool:
        return Proof(None, "invalid_target_value")
    return Proof(target.value, "target_and_layout_unchanged")


def encode_witness(scope, receipt_id, passed):
    if not scope or not receipt_id or type(passed) is not bool:
        raise ValueError("A scope, receipt identifier and Boolean are required")
    return json.dumps({"schema": 1, "scope": scope, "receipt_id": receipt_id, "passed": passed},
                      sort_keys=True, separators=(",", ":"))


def deliver_witness(store, scope, allowed):
    """Return only the envelope at the consumer's authorized scope."""
    if scope not in allowed:
        return None
    return store.get(scope)


def decode_witness(envelope, scope, receipt_id, allowed):
    if envelope is None or scope not in allowed:
        return None
    try:
        witness = json.loads(envelope)
    except (TypeError, ValueError):
        return None
    if not isinstance(witness, dict) or set(witness) != {"schema", "scope", "receipt_id", "passed"}:
        return None
    if (type(witness["schema"]) is not int or witness["schema"] != 1
            or witness["scope"] != scope or witness["receipt_id"] != receipt_id
            or type(witness["passed"]) is not bool):
        return None
    return witness["passed"]
