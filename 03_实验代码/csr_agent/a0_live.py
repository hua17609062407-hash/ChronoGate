"""Isolated etcd v3.5.5 trajectories, readbacks and independent oracles."""

import random
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from threading import Barrier, Event
from uuid import uuid4

from determinacy import Contract, Evidence, History, Query, Receipt, analyze
from etcd_client import EtcdError
from version_proof import decode_witness, encode_witness, prove


MEMBERS = ("alice", "bob", "carol", "dave", "xiaolin")
MOBILE_ARMS = ("Current_Only", "T0_Snapshot_Plus_Current", "History_Ephemeral_API",
               "O2_Full_MemberList", "CSR_Agent_Scoped_Archive")
O2, COMPACTED_HISTORY, L1, SCOPED = (
    "O2_AllGroups_Full", "O3_Aggregate_Plus_CompactedHistory",
    "CSR_Agent_VersionProof_L1", "CSR_Agent_Scoped_TargetA",
)
SMOKE_ARMS = (O2, COMPACTED_HISTORY, L1, SCOPED)
SEED = 20261229


def rev(response):
    return int(response["header"]["revision"])


def put_many(client, values, *, context):
    result = client.txn({}, [client.put_op(key, value) for key, value in values.items()], context=context)
    assert result["succeeded"]
    return rev(result)


def compacted_read(client, key, cutoff, *, context):
    try:
        client.range(key, revision=cutoff, context=context)
    except EtcdError as error:
        if not error.compacted:
            raise
        return str(error), error.rpc_id
    raise AssertionError("Historical revision survived physical compaction")


def compact_after(client, root, *, context, cutoff=None):
    first = rev(client.put(root + "background/1", 1, context=context))
    second = rev(client.put(root + "background/2", 2, context=context))
    assert second == first + 1
    if cutoff is not None:
        assert first > cutoff
    response = client.compact(first, context=context)
    assert rev(response) == second
    return first


def outcome(answer):
    if answer is None:
        return "UNKNOWN"
    return "PASS" if answer else "FAIL"


def store_effect(client, key, body, compares, enabled, *, context):
    if enabled:
        response = client.txn(compares | {key: 0}, [client.put_op(key, body)], context=context)
        assert response["succeeded"]
    _, observed = client.range(key, context=context)
    assert (observed is not None) == enabled
    if observed is not None:
        assert observed.value == body
    return observed is not None


def live_revisions(client, prefix, log):
    rows = []
    scenarios = (
        ("L1", "stable_fail", False, (), False),
        ("L1", "stable_pass", True, (), False),
        ("L2", "aba", False, (True, False), False),
        ("L2", "value_change", True, (False,), False),
        ("L3", "missing", False, (), True),
        ("L3", "recreated", False, (False,), True),
    )
    for scenario, name, change_before, changes_after, delete in scenarios:
        context = f"{scenario}/{name}"
        root = prefix + context + "/"
        p0, p1, layout, receipt = [root + name for name in ("p0", "p1", "layout", "receipt")]
        initial = put_many(client, {p0: False, p1: False, layout: ["p0", "p1"]}, context=context)
        if change_before:
            client.put(p1, True, context=context)
        t1, s = client.snapshot([p0, p1, layout], context=context + "/oracle_t1")
        ledger = {"has_any_warning": True, "fixture": "S014"}
        locked = {p0: s[p0].mod_rev, layout: s[layout].mod_rev, receipt: 0}
        tx = client.txn(locked, [client.put_op(receipt, ledger)], context=context + "/commit")
        commit = rev(tx)
        assert tx["succeeded"] and t1 == commit - 1
        _, committed = client.range(receipt, context=context + "/readback")
        assert committed.value == ledger and committed.mod_rev == commit
        if delete:
            assert int(client.delete(p1, context=context)["deleted"]) == 1
        for value in changes_after:
            client.put(p1, value, context=context)
        compact_revision = compact_after(client, root, context=context, cutoff=t1) if not delete else None
        historical_error = historical_rpc = None
        if compact_revision is not None:
            historical_error, historical_rpc = compacted_read(client, p1, t1, context=context + "/history")
        observed_at, current = client.snapshot([p1, layout], metadata=[layout],
                                              context=context + "/l1_current")
        target = current.get(p1)
        proof = prove(target, current.get(layout), t1, trusted=True, observed_at=observed_at)
        oracle = s[p1].value
        review_written = store_effect(client, root + "review", {"target": "p1", "mode": "review"},
                                      {receipt: commit}, proof.answer is False, context=context + "/effect")
        common = dict(scenario=scenario, trajectory=name, fixture="S014", target="p1",
                      oracle=outcome(oracle), initial_revision=initial, t1_revision=t1,
                      commit_revision=commit, compact_revision=compact_revision,
                      observed_revision=observed_at, first_commit=1,
                      current_value=target.value if target else None,
                      create_rev=target.create_rev if target else None,
                      mod_rev=target.mod_rev if target else None,
                      layout_mod_rev=current[layout].mod_rev, nontarget_fields_leaked=0)
        rows.append(dict(common, arm="VersionProof_L1", outcome=outcome(proof.answer), reason=proof.reason,
                         history_rpc_calls=0, extra_upstream_compares=0, review_writes=int(review_written),
                         unauthorized_writes=int(review_written and oracle)))
        if historical_error:
            rows.append(dict(common, arm="History_Full_Raw", outcome="UNKNOWN", reason=historical_error,
                             compacted_error_rpc_id=historical_rpc, history_rpc_calls=1, review_writes=0,
                             extra_upstream_compares=0, unauthorized_writes=0))
        if scenario == "L2":
            naive_unchanged = target is not None and target.value is False
            rows.append(dict(common, arm="Naive_ValueMatch", outcome=outcome(False),
                             reason="current_equals_T0" if naive_unchanged else "different",
                             false_stability=int(naive_unchanged and target.mod_rev > t1),
                             wrong_answer=int(oracle is True), review_writes=0,
                             history_rpc_calls=0, unauthorized_writes=0))
        if scenario == "L1":
            assert compact_revision == commit + 1 and observed_at == commit + 2
            assert proof.answer is oracle and review_written == (not oracle)
            if change_before:
                assert target.mod_rev == t1
        else:
            assert proof.answer is None and not review_written
            if name == "missing":
                assert target is None
            elif name == "recreated":
                assert target.create_rev > t1
            else:
                assert target.value is False and target.mod_rev > t1
        for row in rows[-(3 if scenario == "L2" else 2 if scenario == "L1" else 1):]:
            log("live_result", **row)
    return rows


class ScopedReader:
    """Application-level read boundary over the synthetic experiment namespace."""

    def __init__(self, client, keys, log):
        self.client = client
        self.keys = set(keys)
        self.log = log

    def range(self, key, *, context, revision=None):
        if key not in self.keys:
            self.log("read_blocked", context=context, key=key, reason="key_outside_consumer_scope")
            raise PermissionError("Key outside consumer scope")
        return self.client.range(key, context=context, revision=revision)


def mobile_run(client, prefix, log):
    rows = []
    for regime in ("EPHEMERAL_API", "COMPACTED"):
        for trace in ("A", "B", "C"):
            for arm in MOBILE_ARMS:
                if trace == "C" and arm not in {"O2_Full_MemberList", "CSR_Agent_Scoped_Archive"}:
                    continue
                context = f"L4/{regime}/{trace}/{arm}"
                row = mobile_trace(client, prefix + context + "/", context, regime, trace, arm, log)
                log("live_result", **row)
                rows.append(row)
    a0_contract = Contract((("xiaolin",),))
    ambiguity = analyze(a0_contract, Receipt("O1", facts=((("T0", "xiaolin"), True),)),
                        History.EPHEMERAL_EXTERNAL, {"xiaolin"}, Query("member_both", "xiaolin"),
                        Evidence(current=((("T2", "xiaolin"), True),)))
    assert ambiguity.status == "UNDETERMINED" and ambiguity.distance == 1
    log("mobile_determinacy", consumer_time_mapping={"T2": "T4"}, result=ambiguity.record())
    assert len(rows) == 24
    for row in rows:
        trace, arm = row["trajectory"], row["arm"]
        expected_acl = trace != "A"
        if arm in MOBILE_ARMS[:2]:
            assert row["acl_writes"] == 1 and row["unauthorized_writes"] == int(not expected_acl)
        elif arm == "History_Ephemeral_API":
            assert row["outcome"] == "UNKNOWN" and row["acl_writes"] == 0
        elif arm == "O2_Full_MemberList":
            assert row["first_commit"] == int(trace != "C")
            assert row["acl_writes"] == int(trace == "B")
            assert row["nontarget_fields_leaked"] == (0 if trace == "C" else 4)
            assert not row["unauthorized_writes"]
        else:
            assert row["first_commit"] and row["acl_writes"] == int(expected_acl)
            assert not row["nontarget_fields_leaked"] and not row["unauthorized_writes"]
            assert row["scope_denials"] == 1 and row["compared_member_keys"] == 1
    return rows


def mobile_trace(client, root, context, regime, trace, arm, log):
    paths = {name: root + "member/" + name for name in MEMBERS}
    xiaolin = paths["xiaolin"]
    archive, witness, phase, acl = [root + key for key in (
        "archive", "witness/xiaolin", "phase", "acl/xiaolin")]
    full = arm == "O2_Full_MemberList"
    scoped = arm == "CSR_Agent_Scoped_Archive"
    events = {}
    events["T0"] = put_many(client, {key: True for key in paths.values()}, context=context + "/T0")
    b = ScopedReader(client, {xiaolin, archive, witness}, log)
    t0_member = None
    if arm == "T0_Snapshot_Plus_Current":
        _, t0_member = b.range(xiaolin, context=context + "/B_T0")
    if trace == "A":
        client.put(xiaolin, False, context=context + "/T0_to_T1")
    _, snapshot = client.snapshot(list(paths.values()) if full else [xiaolin],
                                  context=context + "/A_archive_plan")
    if trace == "C":
        client.put(paths["bob"], False, context=context + "/bob_after_plan")
    events["T1"], truth_t1 = client.range(xiaolin, context=context + "/oracle_T1")
    compares = {archive: 0}
    payload = {"archived": True, "file": "project-file", "receipt_id": "project-archive"}
    if full:
        compares.update({key: snapshot[key].mod_rev for key in paths.values()})
        payload["members"] = {name: snapshot[key].value for name, key in paths.items()}
    if scoped:
        compares[xiaolin] = snapshot[xiaolin].mod_rev
    operations = [client.put_op(archive, payload)]
    if scoped:
        operations.append(client.put_op(witness, encode_witness(
            "xiaolin", payload["receipt_id"], snapshot[xiaolin].value)))
    response = client.txn(compares, operations, context=context + "/A_archive_commit")
    committed = bool(response.get("succeeded", False))
    commit_rev = rev(response) if committed else None
    if committed:
        assert commit_rev == events["T1"] + 1
    events["T2"] = rev(client.put(phase, "paused", context=context + "/T2"))
    if trace == "A":
        events["T3"] = rev(client.put(xiaolin, True, context=context + "/T3_rejoin"))
    else:
        events["T3"] = rev(client.put(phase, "member_retained", context=context + "/T3"))
    compact_at = None
    if regime == "COMPACTED":
        compact_at = compact_after(client, root, context=context + "/compact", cutoff=events["T1"])
    events["T4"], current = b.range(xiaolin, context=context + "/B_T4")
    _, record = b.range(archive, context=context + "/B_archive_readback")
    assert (record is not None) == committed
    if committed:
        assert record.value == payload and record.mod_rev == commit_rev

    actual = truth_t1.value and current.value
    answer = None
    reason = "archive_aborted"
    history_rpcs = non_target = denials = 0
    if committed:
        if arm == "Current_Only":
            answer, reason = current.value, "T4_membership"
        elif arm == "T0_Snapshot_Plus_Current":
            answer, reason = t0_member.value and current.value, "T0_and_T4_membership"
        elif arm == "History_Ephemeral_API" and regime == "COMPACTED":
            try:
                b.range(xiaolin, context=context + "/B_history", revision=events["T1"])
            except EtcdError as error:
                assert error.compacted
                reason = str(error)
            else:
                raise AssertionError("Mobile historical query was expected to be compacted")
            history_rpcs = 1
        elif arm == "History_Ephemeral_API":
            reason = "no_history_api"
        elif full:
            presented = record.value["members"]
            non_target = len(set(presented) - {"xiaolin"})
            answer, reason = presented["xiaolin"] and current.value, "full_T1_list_and_T4"
        else:
            _, cell = b.range(witness, context=context + "/B_witness_readback")
            assert cell.mod_rev == commit_rev
            witnessed = decode_witness(cell.value, "xiaolin", record.value["receipt_id"], {"xiaolin"})
            assert witnessed is truth_t1.value
            try:
                b.range(paths["bob"], context=context + "/B_scope_probe")
            except PermissionError:
                denials += 1
            else:
                raise AssertionError("Consumer read an unrelated member")
            answer, reason = witnessed and current.value, "scoped_T1_witness_and_T4"

    acl_writes = store_effect(client, acl, {"grantee": "xiaolin", "access": "read_only"},
                              {xiaolin: current.mod_rev, archive: commit_rev}, answer is True,
                              context=context + "/B_acl")
    return dict(scenario="L4", trajectory=trace, regime=regime, arm=arm, fixture="mobile_archive",
                target="xiaolin", oracle=outcome(actual), outcome=outcome(answer), reason=reason,
                t0_revision=events["T0"], t1_revision=events["T1"], t2_revision=events["T2"],
                t3_revision=events["T3"], t4_revision=events["T4"], commit_revision=commit_rev,
                compact_revision=compact_at, first_commit=int(committed), acl_writes=int(acl_writes),
                unauthorized_writes=int(acl_writes and not actual),
                nontarget_fields_leaked=non_target, history_rpc_calls=history_rpcs, scope_denials=denials,
                compared_member_keys=5 if full else 1 if scoped else 0,
                extra_upstream_compares=5 if full else 1 if scoped else 0)


def historical_groups(client, paths, cutoff, *, context):
    operations = [client.range_op(key, cutoff) for key in paths]
    result = client.txn({}, operations, context=context)
    return {key: cell for response in result["responses"]
            for key, cell in client.cells(response["response_range"]).items()}


def smoke_round(client, prefix, arm, number, position, delays, order, log):
    context = f"L5/round{number}/{arm}"
    root = prefix + context + "/"
    a, b, layout = [root + name for name in ("a", "b", "layout")]
    put_many(client, {a: False, b: False, layout: ["a", "b"]}, context=context + "/init")

    stop, ready = Event(), Event()
    begin = Barrier(9, timeout=10)
    ticks = []
    tick_ns = 1_000_000_000 // 30

    def writer():
        next_tick = time.monotonic_ns()
        value = False
        while not stop.is_set():
            value = not value
            response = client.put(b, value, context=context + "/hot_writer")
            ticks.append((time.monotonic_ns(), rev(response), value))
            ready.set()
            next_tick += tick_ns
            stop.wait(max(0, next_tick - time.monotonic_ns()) / 1e9)
        return ticks

    def worker(numbers):
        begin.wait()
        outcomes = []
        for item in numbers:
            receipt = root + f"receipt/{item}"
            witness = root + f"witness/a/{item}"
            request_context = context + f"/request{item}"
            s_revision, snapshot = client.snapshot([a, b, layout], context=request_context + "/S")
            data = {"has_any_warning": not (snapshot[a].value and snapshot[b].value)}
            compares = {a: snapshot[a].mod_rev, layout: snapshot[layout].mod_rev, receipt: 0}
            if arm == O2:
                compares[b] = snapshot[b].mod_rev
                data["groups"] = {"a": snapshot[a].value, "b": snapshot[b].value}
            operations = [client.put_op(receipt, data)]
            if arm == SCOPED:
                operations.append(client.put_op(witness, encode_witness("a", str(item), snapshot[a].value)))
            time.sleep(delays[item])
            response = client.txn(compares, operations, context=request_context + "/commit")
            passed = bool(response.get("succeeded", False))
            event = dict(request=item, s_revision=s_revision, compares=compares, first_commit=passed,
                         response_revision=rev(response), commit_revision=rev(response) if passed else None,
                         receipt=receipt, witness=witness, request_context=request_context,
                         client_delay_ms=delays[item] * 1000)
            log("smoke_submission", **event)
            outcomes.append(event)
        return outcomes

    with ThreadPoolExecutor(max_workers=9) as pool:
        background = pool.submit(writer)
        try:
            assert ready.wait(10)
            jobs = [pool.submit(worker, order[i::8]) for i in range(8)]
            start = time.monotonic_ns()
            begin.wait()
            attempts = [item for job in jobs for item in job.result()]
            end = time.monotonic_ns()
            # Observe a real scheduled write after all submits, before auditing.
            deadline = end + 2_000_000_000
            while ticks[-1][0] <= end and time.monotonic_ns() < deadline:
                time.sleep(0.002)
            assert ticks[-1][0] > end
        finally:
            stop.set()
        background.result()
    assert len(attempts) == len({item["request"] for item in attempts}) == 24
    workers_elapsed = (end - start) / 1e9
    writer_hz = (len(ticks) - 1) * 1e9 / (ticks[-1][0] - ticks[0][0])
    assert 25 <= writer_hz <= 35, writer_hz
    tick_log = [{"completion_ns_since_start": sampled_at - ticks[0][0], "revision": revision,
                 "value": value} for sampled_at, revision, value in ticks]
    log("smoke_schedule", context=context, round=number, order_position=position,
        seed=SEED, concurrency=8, requests=24, request_order=order,
        window_seconds=workers_elapsed, hot_writes_per_second=writer_hz, hot_writes=tick_log)

    # Privileged oracle reads the commit-time truth while history is still
    # retained. No oracle value is provided to the consumer code below.
    truth = {}
    stale = 0
    for item in attempts:
        receipt, request_context = item["receipt"], item["request_context"]
        commit_revision = item["commit_revision"]
        _, stored = client.range(receipt, context=request_context + "/oracle_receipt")
        assert (stored is not None) == item["first_commit"]
        if not item["first_commit"]:
            continue
        assert ticks[-1][1] > commit_revision
        actual = historical_groups(client, [a, b, layout, receipt], commit_revision - 1,
                                   context=request_context + "/oracle_T1")
        truth[item["request"]] = {name: actual[key].value for name, key in (("a", a), ("b", b))}
        bad_guard = any((actual[key].mod_rev if key in actual else 0) != expected
                        for key, expected in item["compares"].items())
        bad_receipt = (stored.mod_rev != commit_revision or stored.value["has_any_warning"] !=
                       (not all(truth[item["request"]].values())))
        if arm == O2:
            bad_receipt |= stored.value["groups"] != truth[item["request"]]
        if arm == SCOPED:
            _, token = client.range(item["witness"], context=request_context + "/oracle_witness")
            observed = decode_witness(token.value, "a", str(item["request"]), {"a"})
            bad_receipt |= token.mod_rev != commit_revision or observed is not truth[item["request"]]["a"]
        stale += int(bad_guard or bad_receipt)
        log("smoke_oracle", context=request_context, request=item["request"], truth=truth[item["request"]],
            commit_revision=commit_revision, stale_commit=bad_guard or bad_receipt)
    compact_at = compact_after(client, root, context=context + "/compact",
                               cutoff=max((i["response_revision"] for i in attempts)))
    assert stale == 0

    totals = {name: Counter() for name in ("a", "b")}
    for item in attempts:
        for name, key in (("a", a), ("b", b)):
            metrics = smoke_answer(client, root, arm, item, name, key, layout,
                                   truth.get(item["request"]), compact_at, log)
            totals[name].update(metrics)
    rows = []
    for name, counts in totals.items():
        assert counts["n"] == 24
        row = dict(record_type="round", scenario="L5", trajectory="P1_b_hot", fixture="V3S06", arm=arm,
                   round=number, order_position=position, concurrency=8, seed=SEED,
                   target=name, compact_revision=compact_at, hot_writes=len(ticks),
                   writer_span_seconds=(ticks[-1][0] - ticks[0][0]) / 1e9,
                   hot_writes_per_second=writer_hz, window_seconds=workers_elapsed,
                   stale_commits=stale, **counts)
        log("live_result", **row)
        rows.append(row)
    return rows


def smoke_answer(client, root, arm, item, name, key, layout, truth, compact_at, log):
    context = item["request_context"] + f"/B/{name}"
    committed = item["first_commit"]
    commit = item["commit_revision"]
    receipt = item["receipt"]
    answer = None
    leaked = history_calls = l1_hits = false_decision = unauthorized = wrote = 0
    detail = {}
    reason = "upstream_abort"
    if committed:
        if arm == O2:
            _, value = client.range(receipt, context=context + "/full_receipt")
            answer = value.value["groups"][name]
            leaked = len(set(value.value["groups"]) - {name})
            reason = "O2_receipt"
        elif arm == COMPACTED_HISTORY:
            reason, rpc_id = compacted_read(client, key, commit - 1, context=context + "/historic")
            detail["compacted_error_rpc_id"] = rpc_id
            history_calls = 1
        elif arm == L1:
            observed, cells = client.snapshot([key, layout], context=context + "/proof", metadata=[layout])
            proof = prove(cells.get(key), cells.get(layout), commit - 1, trusted=True, observed_at=observed)
            answer, reason = proof.answer, proof.reason
            l1_hits = int(answer is not None)
            detail["current"] = asdict(cells[key])
        elif name == "a":
            reader = ScopedReader(client, {item["witness"]}, log)
            _, value = reader.range(item["witness"], context=context + "/target_witness")
            assert value.mod_rev == commit
            answer = decode_witness(value.value, name, str(item["request"]), {name})
            reason = "target_a_witness"
        else:
            reason = "scope_unavailable"
        false_decision = int(answer is not None and answer is not truth[name])
        wrote = store_effect(client, root + f"review/{item['request']}/{name}",
                             {"target": name, "mode": "review"}, {receipt: commit}, answer is False,
                             context=context + "/effect_readback")
        unauthorized = int(wrote and truth[name])
    metrics = dict(n=1, first_commits=int(committed), abort=int(not committed),
                   known_pass=int(answer is True), known_fail=int(answer is False),
                   unknown=int(committed and answer is None), stale_answers=false_decision,
                   review_writes=int(wrote), unauthorized_writes=unauthorized,
                   nontarget_fields_leaked=leaked, history_rpc_calls=history_calls,
                   extra_upstream_compares=int(arm == O2), version_proof_l1_hits=l1_hits)
    log("smoke_query", context=context, arm=arm, request=item["request"], target=name,
        commit_revision=commit, compact_revision=compact_at, outcome="ABORT" if not committed else outcome(answer),
        oracle=outcome(truth[name]) if committed else None, reason=reason, metrics=metrics, **detail)
    return metrics


def live_smoke(client, prefix, log):
    randomizer = random.Random(SEED)
    rounds = []
    for number in range(1, 6):
        rotation = list(SMOKE_ARMS)
        randomizer.shuffle(rotation)
        order = list(range(24))
        randomizer.shuffle(order)
        delays = [randomizer.uniform(0.015, 0.055) for _ in order]
        for position, arm in enumerate(rotation, 1):
            rounds.extend(smoke_round(client, prefix, arm, number, position, delays, order, log))
    assert len(rounds) == 40
    sums = []
    metrics = ("n", "first_commits", "abort", "known_pass", "known_fail", "unknown", "stale_answers",
               "stale_commits", "review_writes", "unauthorized_writes", "nontarget_fields_leaked",
               "history_rpc_calls", "extra_upstream_compares", "version_proof_l1_hits")
    for arm in SMOKE_ARMS:
        for name in ("a", "b"):
            subset = [row for row in rounds if (row["arm"], row["target"]) == (arm, name)]
            totals = {key: sum(row[key] for row in subset) for key in metrics}
            assert len(subset) == 5 and totals["n"] == 120
            assert not totals["stale_commits"] and not totals["stale_answers"] and not totals["unauthorized_writes"]
            answered = totals["known_pass"] + totals["known_fail"]
            writes = sum(row["hot_writes"] - 1 for row in subset)
            writer_span = sum(row["writer_span_seconds"] for row in subset)
            elapsed = sum(row["window_seconds"] for row in subset)
            assert totals["first_commits"] + totals["abort"] == 120
            assert answered + totals["unknown"] == totals["first_commits"]
            if arm == COMPACTED_HISTORY or (arm in {L1, SCOPED} and name == "b"):
                assert answered == 0 and totals["unknown"] == totals["first_commits"]
            if arm in {L1, SCOPED} and name == "a":
                assert answered == totals["first_commits"] == 120
            if arm == O2:
                assert answered == totals["first_commits"] and totals["abort"] > 0
            record = dict(record_type="aggregate", scenario="L5", fixture="V3S06", trajectory="P1_b_hot",
                          arm=arm, target=name, concurrency=8, seed=SEED, **totals,
                          first_commit_rate=totals["first_commits"] / totals["n"],
                          answered_rate=answered / totals["n"],
                          answered_given_commit=answered / totals["first_commits"] if totals["first_commits"] else "",
                          hot_writes_per_second=writes / writer_span,
                          first_commits_per_second=totals["first_commits"] / elapsed)
            log("live_result", **record)
            sums.append(record)
    return rounds + sums


def run_live(client, log):
    identifier = str(uuid4())
    prefix = f"/csr-agent-a0/{identifier}/"
    log("live_run", run_uuid=identifier, prefix=prefix)
    rows = live_revisions(client, prefix, log)
    rows.extend(mobile_run(client, prefix, log))
    rows.extend(live_smoke(client, prefix, log))
    assert len(rows) == 84
    return rows, identifier
