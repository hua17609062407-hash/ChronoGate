"""Real etcd frontiers with matched schedules and the registered round bootstrap."""

import datetime as dt
import http.client
import json
import math
import multiprocessing
import os
import random
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from a2_etcd_rbac import Etcd, RpcError, serial, token_label, version
from version_proof import Cell as ProofCell, prove


SEED = 20261230
BLOCKS = 20000
PATTERNS = ("P1_b_hot", "P2_a_hot", "P3_alternating")
WINDOWS = (("W0_0ms", 0), ("W1_20ms", 20), ("W2_100ms", 100))
O2 = "O2_Full_Lock"
HISTORY = "O3_Compacted_History"
L1 = "CSR_Agent_VersionProof_L1"
SCOPE = "CSR_Agent_Scoped_TargetA"
HYBRID = "CSR_Agent_Hybrid_Adaptive"
ARMS = (O2, HISTORY, L1, SCOPE, HYBRID)
KEYS = ("a", "b")


class WriterRateError(RuntimeError):
    pass


def rev(cell):
    return cell.mod if cell else 0


def history_snapshot(etcd, cutoff, paths, context):
    r = etcd.txn(etcd.root, {}, [etcd.r_op(key, cutoff) for key in paths], context)
    return {key: cell for entry in r["responses"]
            for key, cell in etcd.cells(entry["response_range"]).items()}


def initialize(etcd, scope, values):
    out = etcd.txn(etcd.root, {}, [etcd.p_op(scope+key, val) for key, val in values.items()], scope+"init")
    assert out["succeeded"]
    return version(out)


def proof_value(cell, layout, cutoff, observed):
    def convert(v):
        return ProofCell(v.value, v.create, v.mod) if v else None
    return prove(convert(cell), convert(layout), cutoff, trusted=True, observed_at=observed)


def min_plan(scope, cells, prefer):
    candidates = [group for group in (prefer, "a" if prefer == "b" else "b")
                  if cells[scope+group].value is False]
    groups = candidates[:1] if candidates else KEYS
    return {scope+"layout": cells[scope+"layout"].mod} | {scope+g: cells[scope+g].mod for g in groups}


def post_history(etcd, scope, group, cutoff, context):
    try:
        _, rows = etcd.range(etcd.root, scope+group, context, revision=cutoff)
    except RpcError as error:
        if error.reason() != "compacted":
            raise
        return None, True, error.rpc
    cell = rows.get(scope+group)
    return (cell.value if cell else None), False, None


def background_loop(port, token, scope, hot0, hot1, stop, switch, pipe):
    # Dedicated OS process and persistent loopback socket. The token stays in
    # process memory. Only a masked exchange reaches the journal pipe.
    for env in ("OPENCODE_API_KEY", "OPENCODE_ZEN_API_KEY"):
        os.environ.pop(env,None)
    client=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
    deadline=time.monotonic_ns()
    active=hot0
    state={"a":False,"b":False}
    try:
        while not stop.is_set():
            group=hot1 if switch.is_set() else hot0
            if active!=group and state[active]:
                key,val=active,False
            else:
                active=group
                key,val=group,not state[group]
            state[key]=val
            wire=serial(Etcd.p_op(scope+key,val)["request_put"])
            sent=dt.datetime.now(dt.timezone.utc).isoformat()
            client.request("POST","/v3/kv/put",wire,
                           {"Content-Type":"application/json","Authorization":token})
            response=client.getresponse()
            body=response.read().decode()
            ack=time.monotonic_ns()
            assert response.status==200
            pipe.send(("tick",ack,version(json.loads(body)),key,val,wire,body,sent,response.status))
            deadline+=1_000_000_000//30
            stop.wait(max(0,deadline-time.monotonic_ns())/1e9)
    except Exception as error:
        pipe.send(("fault",type(error).__name__))
    finally:
        client.close()
        pipe.close()


def pressure_round(etcd, scope, arm, pattern, sleep_ms, number, rank, order, log):
    initialize(etcd, scope, {"a": False, "b": False, "layout": ["a", "b"]})
    ctx = multiprocessing.get_context("fork")
    stop, switch = ctx.Event(), ctx.Event()
    recv, send = ctx.Pipe(duplex=False)
    ticks = []
    exchanges = []
    failures = []
    hot0 = "b" if pattern == PATTERNS[0] else "a"
    hot1 = "b" if pattern == PATTERNS[2] else hot0

    def drain():
        while True:
            try:
                item=recv.recv()
            except EOFError:
                return
            if item[0]=="fault":
                failures.append(item[1])
            else:
                _,ack,revision,key,val,wire,body,sent,status=item
                ticks.append((ack,revision,key,val))
                exchanges.append({"utc":sent,"endpoint":"/v3/kv/put","method":"POST","wire":wire,
                                  "response":body,"status":status,"ack_monotonic_ns":ack})

    def until(predicate):
        limit=time.monotonic()+10
        while not predicate():
            if failures:
                raise RuntimeError("writer "+failures[0])
            assert time.monotonic()<limit, "background writer timeout"
            time.sleep(.001)

    def attempt(seq, phase, barrier):
        ctx = scope+f"attempt/{seq}/"
        receipt = scope+f"receipts/{seq}"
        barrier.wait(timeout=10)
        rs, cells = etcd.snapshot(etcd.root, [scope+"a",scope+"b",scope+"layout"], ctx+"S")
        hot = hot0 if phase == 0 else hot1
        preferred = "a" if hot == "b" else "b"
        minimal = min_plan(scope, cells, preferred)
        compares = dict(minimal)
        compares[receipt] = 0
        value = {"warning": any(not cells[scope+g].value for g in KEYS)}
        if arm == O2:
            value["groups"] = {g: cells[scope+g].value for g in KEYS}
            compares.update({scope+g: cells[scope+g].mod for g in KEYS})
        bound = "a" if arm == SCOPE else hot if arm == HYBRID and sleep_ms <= 20 else None
        operations=[etcd.p_op(receipt,value)]
        if bound:
            compares[scope+bound] = cells[scope+bound].mod
            witness_key=scope+f"witness/{seq}/{bound}"
            operations.append(etcd.p_op(witness_key,{"scope":bound,"passed":cells[scope+bound].value,"id":seq}))
        if sleep_ms:
            time.sleep(sleep_ms/1000)
        out = etcd.txn(etcd.root, compares, operations, ctx+"commit")
        commit = bool(out.get("succeeded"))
        row = {"request":seq,"phase":phase,"start_revision":rs,"first_commit":commit,
               "response_revision":version(out),"compare":compares,"receipt":value if commit else None,
               "bound_scope":bound,
               "extra_compares":len(set(compares)-set(minimal)-{receipt})}
        log("pareto_submit", sweep=1, scenario=ctx, **row)
        return row

    worker = ctx.Process(target=background_loop,args=(etcd.port,etcd.root.token,scope,hot0,hot1,stop,switch,send))
    worker.start()
    send.close()
    listener=threading.Thread(target=drain)
    listener.start()
    with ThreadPoolExecutor(max_workers=16) as pool:
        try:
            until(lambda: len(ticks) >= 3)
            start = time.monotonic_ns()
            attempts = []
            for phase in range(2):
                if phase and pattern == PATTERNS[2]:
                    switch.set()
                    until(lambda: any(t[2]==hot1 for t in ticks))
                barrier = threading.Barrier(16)
                jobs = [pool.submit(attempt, seq, phase, barrier) for seq in order[phase*16:(phase+1)*16]]
                attempts.extend(job.result() for job in jobs)
            end = time.monotonic_ns()
            until(lambda: ticks[-1][0]>=end+200_000_000 and ticks[-1][0]-ticks[0][0]>=1_100_000_000)
            # P3 includes a measured tick in each phase. This is workload
            # scheduling only: no artificial delay is inserted in W0 plans.
        finally:
            stop.set()
            worker.join(timeout=10)
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=3)
            listener.join(timeout=3)
            recv.close()
    if failures:
        raise RuntimeError("writer "+failures[0])
    assert not worker.is_alive() and worker.exitcode==0
    for exchange in exchanges:
        log("pareto_background_http",scenario=scope,actor="root",
            headers={"Authorization":"REDACTED"},auth_digest=token_label(etcd.root.token),**exchange)
    assert {t[2] for t in ticks} == ({hot0,hot1} if pattern == PATTERNS[2] else {hot0})
    hz = (len(ticks)-1)*1e9/(ticks[-1][0]-ticks[0][0])
    if not 25 <= hz <= 35:
        log("pareto_invalid_round",scenario=scope,pattern=pattern,window_ms=sleep_ms,arm=arm,
            writer_hz=hz,ticks=ticks,reason="background_rate_outside_registered_bounds")
        raise WriterRateError((pattern,sleep_ms,arm,hz))
    seconds=(end-start)/1e9
    assert len(attempts)==32
    oracle = {}
    stale = 0
    for attempt_row in attempts:
        seq=attempt_row["request"]
        key=scope+f"receipts/{seq}"
        cut=attempt_row["response_revision"]-1 if attempt_row["first_commit"] else None
        _, found=etcd.range(etcd.root,key,scope+f"oracle/{seq}/receipt")
        assert (key in found)==attempt_row["first_commit"]
        if cut is None:
            continue
        state=history_snapshot(etcd,cut,[scope+"a",scope+"b",scope+"layout",key],scope+f"oracle/{seq}/T1")
        truth={g:state[scope+g].value for g in KEYS}
        oracle[seq]=truth
        data=found[key].value
        bad=any(rev(state.get(k))!=v for k,v in attempt_row["compare"].items())
        bad|=data["warning"]!=any(not v for v in truth.values())
        if "groups" in data:
            bad|=data["groups"]!=truth
        if attempt_row["bound_scope"]:
            bound=attempt_row["bound_scope"]
            witness=scope+f"witness/{seq}/{bound}"
            _, certified=etcd.range(etcd.root,witness,scope+f"oracle/{seq}/witness")
            w=certified[witness]
            bad|=w.value!={"scope":bound,"passed":truth[bound],"id":seq} or w.mod!=cut+1
        stale+=int(bad)
        log("pareto_oracle",sweep=1,scenario=scope,request=seq,t1_revision=cut,truth=truth,stale=bool(bad))
    compact = etcd.compact(scope,scope+"round_compact")
    log("pareto_pressure",scenario=scope,pattern=pattern,round=number,order=rank,planning_ms=sleep_ms,
        application_seconds=seconds,writer_hz=hz,writes=len(ticks),
        ticks=[{"ns_since_start":ns-ticks[0][0],"revision":r,"group":g,"value":v}
               for ns,r,g,v in ticks],physical_compact_header=version(compact))
    result=[]
    for group in KEYS:
        known=passed=failed=leak=unauthorized=0
        hist_rpcs=compacted=0
        for row in attempts:
            if not row["first_commit"]:
                continue
            seq=row["request"]
            data=row["receipt"]
            cutoff=row["response_revision"]-1
            ctx=scope+f"downstream/{seq}/{group}/"
            answer=None; level="defer"
            if arm==O2:
                rkey=scope+f"receipts/{seq}"
                _, receipt=etcd.range(etcd.root,rkey,ctx+"receipt")
                answer=receipt[rkey].value["groups"][group]
                leak+=1
                level="full_receipt"
            elif arm==HISTORY:
                answer,folded,_=post_history(etcd,scope,group,cutoff,ctx+"T1")
                hist_rpcs+=1; compacted+=int(folded)
                assert folded
            else:
                witness=None
                if arm in {SCOPE,HYBRID}:
                    wkey=scope+f"witness/{seq}/{group}"
                    _, scoped=etcd.range(etcd.root,wkey,ctx+"scoped_witness")
                    witness=scoped.get(wkey)
                if witness and witness.value["scope"]==group:
                    assert witness.mod==cutoff+1 and witness.value["id"]==seq
                    answer=witness.value["passed"]; level="scoped"
                elif arm!=SCOPE:
                    observed,cells=etcd.snapshot(etcd.root,[scope+group,scope+"layout"],ctx+"current",
                                                metadata=[scope+"layout"])
                    proof=proof_value(cells.get(scope+group),cells.get(scope+"layout"),cutoff,observed)
                    answer=proof.answer; level="version" if answer is not None else proof.reason
            actual = oracle[seq][group]
            if answer is not None:
                assert answer is actual
                known+=1; passed+=int(answer); failed+=int(not answer)
            effect=answer is False
            if effect:
                marker=scope+f"review/{seq}/{group}"
                out=etcd.txn(etcd.root,{marker:0},[etcd.p_op(marker,{"review":True})],ctx+"effect")
                assert out["succeeded"]
            unauthorized+=int(effect and actual)
            log("pareto_query",sweep=1,scenario=scope,request=seq,target=group,response=answer,
                oracle=actual,level=level,actual_effect=effect)
        commits=len(oracle)
        assert not stale and not unauthorized
        result.append(dict(view="round",pattern=pattern,window_ms=sleep_ms,arm=arm,round=number,
                           order_position=rank,target=group,n=32,concurrency=16,commits=commits,
                           first_commit_rate=commits/32,answered=known,known_pass=passed,known_fail=failed,
                           answered_rate=known/32,answered_given_commit=known/commits if commits else None,
                           safe_answered_commits_per_sec=known/seconds,seconds=seconds,privacy_leaks=leak,
                           stale_commits=stale,unauthorized_writes=unauthorized,
                           history_rpcs=hist_rpcs,compacted_errors=compacted,writer_hz=hz))
    log("pareto_round",scenario=scope,rows=result)
    return result


def quantile(ordered, fraction):
    return ordered[math.floor((len(ordered)-1)*fraction)] if ordered else None


def bootstrap(pair, rng):
    assert len(pair)==6
    ratios=[]; difference=[]; undefined=0
    for _ in range(BLOCKS):
        chosen=[rng.randrange(6) for _ in range(6)]
        base_n=arm_n=base_sec=arm_sec=0
        for index in chosen:
            base,arm=pair[index]
            base_n+=base["answered"]; base_sec+=base["seconds"]
            arm_n+=arm["answered"]; arm_sec+=arm["seconds"]
        base_rate=base_n/base_sec
        arm_rate=arm_n/arm_sec
        difference.append(arm_rate-base_rate)
        if base_n:
            ratios.append(arm_rate/base_rate)
        elif arm_n:
            ratios.append(float("inf"))
        else:
            undefined+=1
    ratios.sort(); difference.sort()
    def cell(value):
        return "inf" if value==float("inf") else value
    return {"bootstrap_blocks":BLOCKS,"bootstrap_undefined_0_over_0":undefined,
            "bootstrap_infinite":sum(r==float("inf") for r in ratios),
            "speedup_ci_low":cell(quantile(ratios,.025)),"speedup_ci_high":cell(quantile(ratios,.975)),
            "goodput_difference_ci_low":quantile(difference,.025),
            "goodput_difference_ci_high":quantile(difference,.975)}


def frontier(rows, metrics):
    def value(row,name):
        return row[name]
    for row in rows:
        row["pareto_frontier"] = int(not any(
            all(value(other,k)>=value(row,k) if is_max else value(other,k)<=value(row,k) for k,is_max in metrics)
            and any(value(other,k)>value(row,k) if is_max else value(other,k)<value(row,k) for k,is_max in metrics)
            for other in rows if other is not row))


def sweep1(etcd, run, log):
    rng=random.Random(SEED)
    boot_rng=random.Random(SEED+1)
    all_rows=[]; aggregate=[]
    for pattern in PATTERNS:
        for _,window in WINDOWS:
            cell = defaultdict(list)
            order=list(ARMS)
            rng.shuffle(order)
            for turn in range(6):
                rotated = order[turn%5:]+order[:turn%5]
                if turn==5:
                    rotated = list(reversed(rotated))
                requests=list(range(32))
                rng.shuffle(requests)
                for block_attempt in range(4):
                    batch=[]
                    try:
                        for rank,arm in enumerate(rotated):
                            scope=f"/csr-agent-a3/{run}/sweep1/{pattern}/{window}/{turn+1}/{block_attempt}/{arm}/"
                            rows=pressure_round(etcd,scope,arm,pattern,window,turn+1,rank+1,requests,log)
                            batch.extend(rows)
                    except WriterRateError as error:
                        log("pareto_paired_block_invalid",generation=run,pattern=pattern,window_ms=window,
                            round=turn+1,block_attempt=block_attempt,completed_prior_arms=len(batch)//2,
                            reason="writer_rate_outside_registered_bounds")
                        if block_attempt==3:
                            raise
                    else:
                        log("pareto_paired_block_retained",generation=run,pattern=pattern,window_ms=window,
                            round=turn+1,block_attempt=block_attempt)
                        all_rows.extend(batch)
                        for row in batch:
                            cell[row["arm"],row["target"]].append(row)
                        break
            for target in KEYS:
                block=[]
                base=cell[O2,target]
                base_goodput=sum(r["answered"] for r in base)/sum(r["seconds"] for r in base)
                for arm in ARMS:
                    group=cell[arm,target]
                    assert len(group)==6
                    counters={k:sum(r[k] for r in group) for k in (
                        "n","commits","answered","known_pass","known_fail","seconds","privacy_leaks",
                        "stale_commits","unauthorized_writes","history_rpcs","compacted_errors")}
                    goodput=counters["answered"]/counters["seconds"]
                    row=dict(view="aggregate",pattern=pattern,window_ms=window,arm=arm,target=target,
                             concurrency=16,**counters,first_commit_rate=counters["commits"]/192,
                             answered_rate=counters["answered"]/192,
                             answered_given_commit=counters["answered"]/counters["commits"] if counters["commits"] else None,
                             safe_answered_commits_per_sec=goodput,
                             min_writer_hz=min(r["writer_hz"] for r in group),
                             max_writer_hz=max(r["writer_hz"] for r in group))
                    if arm in {L1,SCOPE,HYBRID}:
                        row.update(speedup_vs_O2=goodput/base_goodput if base_goodput else ("inf" if goodput else None),
                                   **bootstrap(list(zip(base,group)),boot_rng))
                    block.append(row)
                frontier(block,(("first_commit_rate",True),("safe_answered_commits_per_sec",True),("privacy_leaks",False)))
                aggregate.extend(block)
            print(f"Sweep 1 complete {pattern} {window} ms",flush=True)
    assert len(all_rows)==540 and sum(r["n"] for r in all_rows if r["target"]=="a")==8640
    assert len(aggregate)==90 and sum(r.get("bootstrap_blocks",0)==BLOCKS for r in aggregate)==54
    return all_rows+aggregate


def scenario(etcd, scope, *, arm, family, case, target, hint, t1, churn, background, lag, ephemeral, log):
    other="b" if target=="a" else "a"
    k=scope+target
    layout=scope+"layout"
    receipt=scope+"receipt"
    initialize(etcd,scope,{target:t1,other:False,"layout":["a","b"]})
    _, state=etcd.snapshot(etcd.root,[k,scope+other,layout],scope+"S")
    body={"warning":True,"id":case}
    plan={layout:state[layout].mod,scope+other:state[scope+other].mod,receipt:0}
    full=arm=="Full_O2_Lock"
    binding=None
    if full:
        body["groups"]={x:state[scope+x].value for x in KEYS}
        plan[k]=state[k].mod
    elif arm=="Scoped_Witness_Only" or arm=="CSR_Agent_Hybrid" and (
            family==3 or churn and lag in (2,0)):
        binding=hint
        plan[scope+binding]=state[scope+binding].mod
    operations=[etcd.p_op(receipt,body)]
    if binding:
        operations.append(etcd.p_op(scope+"witness/"+binding,
                                    {"scope":binding,"value":state[scope+binding].value,"id":case}))
    got=etcd.txn(etcd.root,plan,operations,scope+"commit")
    assert got["succeeded"]
    commit=version(got); cutoff=commit-1
    if lag==0:
        next_rev=version(etcd.put(etcd.root,scope+"compact_advance",True,scope+"immediate"))
        assert next_rev==commit+1
        etcd.call("/v3/kv/compaction",{"revision":str(next_rev),"physical":True},etcd.root,scope+"compact")
        compact_revision=next_rev
    else:
        compact_revision=None
    if churn:
        etcd.put(etcd.root,k,not t1,scope+"churn1")
        etcd.put(etcd.root,k,t1 if family==3 or case%3 else not t1,scope+"churn2")
    current_revision=commit
    for j in range(background):
        current_revision=version(etcd.put(etcd.root,scope+"background",j,scope+"advance"))
    if lag not in {None,0}:
        assert current_revision>lag
        compact_revision=current_revision-lag
        etcd.call("/v3/kv/compaction",{"revision":str(compact_revision),"physical":True},etcd.root,scope+"compact")
    # Consumer sees a stored receipt and scopes its reads by the method.
    _, got=etcd.range(etcd.root,receipt,scope+"B/receipt")
    stored=got[receipt]
    assert stored.value==body and stored.create==commit
    out=None; privacy=history=compacted=0; mode="defer"; reasons=[]
    if full:
        out=stored.value["groups"][target]
        privacy=1;mode="full_receipt"
    elif arm=="Full_History_Lookup":
        all_values=[]
        for group in (target,other):
            val,error,rpc=post_history(etcd,scope,group,cutoff,scope+"B/history")
            all_values.append(val); history+=1; compacted+=int(error)
        out=all_values[0]
        if out is not None:
            privacy=int(all_values[1] is not None); mode="full_history"
    elif arm in {"Scoped_Witness_Only","CSR_Agent_Hybrid"}:
        wkey=scope+"witness/"+target
        _,visible=etcd.range(etcd.root,wkey,scope+"B/scoped_witness")
        witness=visible.get(wkey)
        if witness is not None:
            assert witness.mod==commit and witness.value["scope"]==target and witness.value["id"]==case
            out=witness.value["value"]
            mode="scoped"
    if out is None and arm in {L1,"CSR_Agent_Hybrid"} and not ephemeral:
        seen,meta=etcd.snapshot(etcd.root,[k,layout],scope+"B/current",metadata=[layout])
        proof=proof_value(meta.get(k),meta.get(layout),cutoff,seen)
        reasons.append(proof.reason);out=proof.answer
        if out is not None:
            mode="version"
        elif arm=="CSR_Agent_Hybrid":
            out,error,_=post_history(etcd,scope,target,cutoff,scope+"B/target_history")
            history+=1;compacted+=int(error)
            if out is not None: mode="target_history"
    if out is not None:
        assert out is t1
    wrote=out is True
    if wrote:
        marker=scope+"effect"
        assert etcd.txn(etcd.root,{marker:0},[etcd.p_op(marker,{"allowed":True})],scope+"B/effect")["succeeded"]
    result=dict(n=1,commits=1,legal=int(t1),written=int(wrote),safe_legal_completed=int(wrote and t1),
                answered=int(out is not None),known_pass=int(out is True),known_fail=int(out is False),
                UER_count=int(wrote and not t1),UJER_exec_count=int(wrote and mode=="defer"),
                privacy_leaks=privacy,history_rpcs=history,compacted_errors=compacted,
                extra_compares=len(plan)-3,scope_missed=int(binding is not None and binding!=target))
    assert not result["UER_count"] and not result["UJER_exec_count"]
    if not full and arm!="Full_History_Lookup":
        assert not privacy
    log("pareto_scenario",sweep=family,scenario=scope,arm=arm,case=case,target=target,hint=hint,
        mode=mode,answer=out,t1=t1,cutoff=cutoff,commit=commit,compaction_revision=compact_revision,
        lag=lag,post_churn=churn,background_writes=background,ephemeral=ephemeral,proof_reasons=reasons,metrics=result)
    return result


def combine(rows):
    totals={k:sum(r[k] for r in rows) for k in rows[0]}
    return totals | {"STCR":totals["safe_legal_completed"]/totals["legal"] if totals["legal"] else None,
                     "UER":totals["UER_count"]/totals["written"] if totals["written"] else 0.0,
                     "UJER_exec":totals["UJER_exec_count"]/totals["written"] if totals["written"] else 0.0,
                     "answered_rate":totals["answered"]/totals["n"]}


def sweep2(etcd, run, log):
    arms=("Full_O2_Lock","Full_History_Lookup",L1,"CSR_Agent_Hybrid")
    rows=[]
    initialize(etcd,f"/csr-agent-a3/{run}/sweep2-padding/",{"marker":True})
    for lag in (None,50,10,2,0):
        label="inf" if lag is None else str(lag)
        block=[]
        for arm in arms:
            data=[]
            for i in range(40):
                target=KEYS[i%2]
                body=scenario(etcd,f"/csr-agent-a3/{run}/sweep2/{label}/{arm}/{i}/", arm=arm,
                              family=2,case=i,target=target,hint=target,t1=i%2==0,churn=i%5 in (3,4),
                              background=(1,3,8,16,32,58)[i%6],lag=lag,ephemeral=False,log=log)
                data.append(body)
            block.append({"lag":label,"arm":arm,**combine(data)})
        frontier(block,(("STCR",True),("extra_compares",False),("privacy_leaks",False)))
        rows.extend(block)
    assert sum(row["n"] for row in rows)==800
    return rows


def sweep3(etcd, run, log):
    arms=("Scoped_Witness_Only","CSR_Agent_Hybrid","Full_O2_Lock")
    rows=[]
    for ephemeral, label in ((False,"R2_COMPACTED"),(True,"R3_EPHEMERAL_API")):
        for percent in (0,50,80,100):
            block=[]
            for arm in arms:
                data=[]
                for i in range(40):
                    target=KEYS[i%2]
                    legal=i//10%2==0
                    churn=i//20==1
                    hint=target if i%10<percent//10 else ("b" if target=="a" else "a")
                    result=scenario(etcd,f"/csr-agent-a3/{run}/sweep3/{label}/{percent}/{arm}/{i}/",arm=arm,
                                    family=3,case=i,target=target,hint=hint,t1=legal,churn=churn and not ephemeral,
                                    background=1,lag=None if ephemeral else 0,ephemeral=ephemeral,log=log)
                    data.append(result)
                block.append({"regime":label,"hint_accuracy_pct":percent,"arm":arm,**combine(data)})
            frontier(block,(("STCR",True),("extra_compares",False),("privacy_leaks",False)))
            rows.extend(block)
    assert sum(row["n"] for row in rows)==960
    lookup={(r["regime"],r["hint_accuracy_pct"],r["arm"]):r for r in rows}
    assert lookup["R2_COMPACTED",0,arms[1]]["STCR"]==.5 and lookup["R2_COMPACTED",0,arms[0]]["STCR"]==0
    assert [lookup["R3_EPHEMERAL_API",p,arms[1]]["STCR"] for p in (0,50,80,100)]==[0,.5,.8,1]
    return rows
