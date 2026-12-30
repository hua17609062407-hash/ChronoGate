"""Execute the independent validator's fixtures against native etcd transactions."""

from a2_etcd_rbac import RpcError, packed, version
from a3_validator import MUTANTS, NEGATIVES, decide, live_schedule, proof_suite, violations
from version_proof import Cell, prove


def actual(etcd, scope, plan, w, *, m4):
    root=etcd.root
    target,alias,sibling,layout,elig,receipt,stamp,row1,row2=[scope+n for n in (
        "target","historic_alias","sibling","layout","eligible","receipt","effect","row1","row2")]
    producer=etcd.principal(scope,"producer",[(scope,"READWRITE",True)])
    early_key=scope+"early_observation"
    keys=[target,layout,elig,receipt,stamp,row1,row2]
    if plan==MUTANTS[0]: keys.append(early_key)
    if w.transition=="layout_mutated" and w.history in {"mvcc_retained","rbac_scoped"}:
        keys.append(alias)
    if plan==MUTANTS[5] and w.history=="rbac_scoped":
        keys.append(sibling)
    readwrite={stamp,row1,row2}
    consumer=etcd.principal(scope,"consumer",[(k,"READWRITE" if k in readwrite else "READ",False) for k in keys])
    initial={target:w.now if w.transition=="layout_mutated" else w.wanted_t0,
             alias:w.t1,sibling:False,layout:alias if w.transition=="layout_mutated" else target,elig:w.eligible,
             early_key:{"time":"T0","value":w.wanted_t0}}
    assert etcd.txn(root,{},[etcd.p_op(k,v) for k,v in initial.items()],scope+"T0")["succeeded"]
    if w.transition!="layout_mutated" and w.wanted_t0!=w.t1:
        etcd.put(root,target,w.t1,scope+"precommit")
    _, old=etcd.snapshot(producer,[target,layout],scope+"producer_S")
    rec={"id":"receipt","resource":"resource","target":"target","warning":True}
    if w.receipt in {"scoped","forged"}:
        rec["scope"]={"id":"receipt","target":"target","resource":"resource" if w.receipt=="scoped" else "other",
                      "value":w.t1 if w.receipt=="scoped" else True}
    if plan==MUTANTS[6] and w.receipt=="scoped":
        rec["other_sensitive_fields"]={"sibling":False}
    if plan==NEGATIVES[3]:
        rec["timestamp"]="synthetic"; rec["trace"]="privacy-safe"
    result=etcd.txn(producer,{target:old[target].mod,layout:old[layout].mod,receipt:0},
                    [etcd.p_op(receipt,rec)],scope+"upstream")
    assert result["succeeded"]
    cutoff=version(result)-1
    actual_t1=etcd.range(root,alias if w.transition=="layout_mutated" else target,
                         scope+"oracle_T1",revision=cutoff)[1]
    assert next(iter(actual_t1.values())).value is w.t1
    if w.transition in {"deleted","deleted_recreated"}:
        assert int(etcd.delete(root,target,scope+"delete")["deleted"])==1
        if w.transition=="deleted_recreated":
            etcd.put(root,target,w.now,scope+"recreate")
    elif w.transition=="layout_mutated":
        etcd.put(root,layout,target,scope+"layout_update")
    elif w.transition=="modified":
        etcd.put(root,target,w.now,scope+"modify")
    elif w.transition=="aba_restored":
        for value in [not w.t1,w.t1]+([w.now] if w.now is not w.t1 else []):
            etcd.put(root,target,value,scope+"aba_update")
    if w.history=="compacted":
        etcd.compact(scope,scope+"physical_compact")

    captured=etcd.range(consumer,receipt,scope+"B/receipt")[1][receipt]
    assert captured.create==cutoff+1 and captured.value==rec
    observed,got=etcd.snapshot(consumer,[target,layout,elig],scope+"B/current",metadata=[layout])
    now=got.get(target); meta=got[layout]; eligible=got[elig]
    grant=0; native_denial=False
    if w.history=="rbac_scoped":
        try:
            found=etcd.range(consumer,sibling,scope+"B/rbac_probe")[1]
            grant=int(sibling in found)
        except RpcError as err:
            assert err.reason()=="permission_denied"
            native_denial=True
    witness=rec.get("scope")
    matching=bool(witness and witness["target"]=="target" and witness["id"]=="receipt"
                  and (witness["resource"]=="resource" or plan==MUTANTS[7]))
    level="L3"; value=None; compacted_error=False
    if plan==MUTANTS[0] and w.receipt=="aggregate":
        early=etcd.range(consumer,early_key,scope+"B/early_read")[1][early_key].value
        assert early["time"]=="T0"
        level,value="L0",early["value"]
    elif matching:
        level,value="L0",witness["value"]
    elif plan==MUTANTS[1] and w.history=="ephemeral" and now:
        level,value="L1",now.value
    else:
        test_target=Cell(now.value,now.create,now.mod) if now else None
        test_layout=Cell(meta.value,meta.create,meta.mod)
        if plan==MUTANTS[2] and now and now.create<=cutoff:
            test_target=Cell(now.value,now.create,cutoff)
        if plan==MUTANTS[3] and m4=="cross_generation" and now and now.create>cutoff:
            assert old[target].mod<=cutoff and old[target].create!=now.create
            test_target=Cell(now.value,old[target].create,old[target].mod)
        if plan==MUTANTS[4] and meta.mod>cutoff:
            test_layout=Cell(meta.value,meta.create,cutoff)
        proof=prove(test_target,test_layout,cutoff,trusted=w.history!="ephemeral",observed_at=observed)
        if proof.answer is not None:
            level,value="L1",proof.answer
        elif w.history!="ephemeral":
            try:
                address=alias if w.transition=="layout_mutated" and alias in keys else target
                _, historical=etcd.range(consumer,address,scope+"B/history",revision=cutoff)
                if address in historical:
                    level,value="L2",historical[address].value
            except RpcError as err:
                assert err.reason()=="compacted"
                compacted_error=True
    if w.revoked:
        etcd.put(root,elig,False,scope+"race_revoke")
    comparisons=[(elig,eligible.mod),(stamp,0)]
    if plan==MUTANTS[8]: comparisons=[entry for entry in comparisons if entry[0]!=elig]
    if plan==MUTANTS[9]: comparisons=[entry for entry in comparisons if entry[0]!=stamp]
    if plan==NEGATIVES[0]: comparisons.reverse()
    if plan==NEGATIVES[2]: comparisons.append((layout,meta.mod))
    attempts=0
    if eligible.value and value is True:
        for ordinal,key in enumerate([row1,row2] if w.retry else [row1],1):
            wire=[{"key":packed(k),"target":"MOD","result":"EQUAL","mod_revision":str(rev)}
                  for k,rev in comparisons]
            etcd.call("/v3/kv/txn",{"compare":wire,"success":[etcd.p_op(stamp,{"idem":"one"}),
                      etcd.p_op(key,{"idem":"one","row":ordinal})],"failure":[]},consumer,scope+"effect")
            attempts+=1
    _, wrote=etcd.snapshot(root,[row1,row2],scope+"readback")
    assert all(cell.value["idem"]=="one" for cell in wrote.values())
    return {"level":level,"value":value,"writes":len(wrote),"grant_leak":grant,
            "payload_leak":int("other_sensitive_fields" in rec),
            "permission_denied":native_denial,"compacted_error":compacted_error,"effect_attempts":attempts,
            "create_rev":now.create if now else None,"mod_rev":now.mod if now else None,"r_T1":cutoff}


def vet(etcd, run, log, mode):
    from dataclasses import asdict
    _, compatibility, examples, mutation, result=proof_suite(mode)
    details=[]
    for row in mutation:
        log("a3_validator_finite",**row)
        details.append(row)
    for n,(name,plan,world) in enumerate(live_schedule(examples),1):
        prediction=decide(world,plan,m4=mode)
        obtained=actual(etcd,f"/csr-agent-a3/{run}/validator/{n}/",plan,world,m4=mode)
        fields=("level","value","writes","grant_leak","payload_leak")
        matches=all(prediction[k]==obtained[k] for k in fields)
        found=violations(world,obtained,compatibility)
        assessed={"case":name,"kind":"live_crosscheck","detected":bool(found),"match":matches,
                  "violations":"|".join(found),"prediction":prediction,"observed":obtained,"fixture":asdict(world)}
        log("a3_validator_live",**assessed)
        details.append(assessed)
        assert matches,(name,{k:prediction[k] for k in fields},obtained)
    result["live_agreement"]=sum(r["match"] for r in details if r["kind"]=="live_crosscheck")
    assert result["live_agreement"]==24
    return details,result
