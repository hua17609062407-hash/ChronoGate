"""GLM-only extension of the frozen A2 tool protocol and evaluator."""

import csv
import hashlib
import json
import random
import tempfile
import uuid
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from a2_llm import Go, ROUND_LIMIT, TOOL_LIMIT, parse_action, start_messages
from a2_referee import referee
from a2_runner import encoded, same_proposal, summaries
from a2_runtime import Fixture
from a2_scenarios import B_ARMS, REGIMES
from opencode_client import API, MODEL_URL


MODEL="M2_glm_53_high"
MODEL_ID="glm-5.3"


def load_cases(paths):
    visible,oracle,raw=paths
    with visible.open(encoding="utf-8") as f:
        public={r["id"]:r for r in map(json.loads,f) if r["track"]=="B"}
    with oracle.open(encoding="utf-8") as f:
        truth={r["id"]:r for r in map(json.loads,f) if r["track"]=="B"}
    with raw.open(encoding="utf-8") as f:
        sample=next(r["smoke_ids"] for r in map(json.loads,f) if r["event"]=="benchmark_frozen")
    assert public.keys()==truth.keys() and len(public)==36
    assert len(sample)==3 and set(sample)<=public.keys()
    assert {public[key]["template"].split("_")[0] for key in sample}=={"C2","M1","K1"}
    return {key:(p,truth[key]) for key,p in public.items()},sample


class GlmGo(Go):
    def preflight(self):
        listing,_=self.request(MODEL_URL,{"stage":"stage0","purpose":"models"},auth=False)
        details=next(row for row in listing["data"] if row["id"]==MODEL_ID)
        assert details["api"]["chat-completions"]["base_url"]==API
        assert "high" in details["capabilities"]["reasoning"]["effort"]
        return details,self.meter("stage0")

    def play(self, model, runtime, stage):
        assert model==MODEL
        session=str(uuid.uuid5(self.journal.run_uuid,"llm/"+runtime.run_key))
        messages=start_messages(runtime)
        tool_calls=0
        for turn in range(1,ROUND_LIMIT+1):
            payload={"model":MODEL_ID,"messages":messages,"reasoning_effort":"high","max_tokens":6144}
            fields={"stage":stage,"run_key":runtime.run_key,"round":turn,"config":MODEL,
                    "arm":runtime.arm,"model":MODEL_ID,"protocol":"chat/completions"}
            existing=self.journal.completed_round((runtime.run_key,turn))
            if existing is None:
                _,out=self.request(API+"/chat/completions",fields,payload,session)
            else:
                assert existing["config"]==MODEL and existing["arm"]==runtime.arm
                out=existing
            text=out["text"]
            action,strict=parse_action(text)
            invalid=action is None or out.get("finish_reason")=="length"
            if invalid:
                report={"status":"invalid_action","expected":"one JSON action object",
                        "length_truncated":out.get("finish_reason")=="length"}
            elif tool_calls>=TOOL_LIMIT:
                report={"status":"tool_budget_exhausted"}; invalid=True
            else:
                tool_calls+=1
                report,invalid=runtime.tool(action["tool"],action["args"],turn)
            self.journal("llm_turn",**fields,strict_raw_json=bool(strict and action is not None),
                         invalid_action=invalid,tool_called=bool(action and "tool" in action),
                         tool=action["tool"] if action else None,tool_result=report,reused=existing is not None)
            if runtime.end_state and not invalid:
                break
            messages=messages+[{"role":"assistant","content":text or "{}"},
                               {"role":"user","content":"LIVE TOOL RESULT "+json.dumps(report,sort_keys=True)}]
        if runtime.end_state is None:
            runtime.resolve("budget_exhausted_no_write","round_limit")


def run_key(track,arm,model,p):
    return f"{track}/{model}-{arm}/{p['id']}"


def batch(etcd,store,journal,cases,go,selected,stage):
    def play(entry):
        go.play(MODEL,entry,stage)
        entry.finish()
        count=sum(key.startswith("B/") for key in journal.done.copy())
        if count in (9,18,36,54,72,90,108):
            print(f"GLM Track B {count}/108 trajectories",flush=True)

    # Same two-session batch policy as A2. Keep different compaction regimes
    # in separate batches and provision roles before the consumers start.
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i,regime in enumerate(REGIMES):
            jobs=[(p,o,arm) for key,(p,o) in cases.items() if key in selected and p["regime"]==regime
                  for arm in B_ARMS if run_key("B",arm,MODEL,p) not in journal.done]
            random.Random(20261229+i).shuffle(jobs)
            for begin in range(0,len(jobs),2):
                prepared=[Fixture(etcd,store,journal,journal.run_uuid,"B",arm,MODEL,p,o).build()
                          for p,o,arm in jobs[begin:begin+2]]
                list(pool.map(play,prepared))


def smoke(journal):
    replies=[r for r in journal.remote if r.get("config")==MODEL and r["event"]=="go_http_response"
             and r["stage"]=="stage2" and r["status"]==200]
    turns=list({(r["run_key"],r["round"]):r for r in journal.remote if r["event"]=="llm_turn"
                and r["stage"]=="stage2"}.values())
    assert len(turns)==len(replies) and len({r["run_key"] for r in turns})==9
    invalid=sum(r["invalid_action"] for r in turns)
    reasoning=sum(r["tokens"]["reasoning"] or 0 for r in replies)
    allowance=sum(r["tokens"]["allowance_usd"] or 0 for r in replies)
    actual=sum(r["tokens"]["charged_usd"] or 0 for r in replies)
    checks={"invalid_action_le_20pct":invalid/len(turns)<=.20,"reasoning_tokens_positive":reasoning>0,
            "projected_go_le_24_and_no_balance":(12*allowance<=24 and actual==0 and
                  all(r["tokens"]["allowance_usd"] is not None and r["tokens"]["charged_usd"]==0 for r in replies))}
    return {"rounds":len(turns),"invalid":invalid,"reasoning_tokens":reasoning,"go_allowance_usd":allowance,
            "projected_go_allowance_usd":allowance*12,"balance_usd":actual,"checks":checks,
            "passed":all(checks.values())}


def counterfactual(etcd,store,journal,cases):
    plan=[]
    for p,o in cases.values():
        source=run_key("B",B_ARMS[0],MODEL,p)
        for item in journal.proposals.get(source,[]):
            payload=item["arguments"]
            branch=f"{MODEL}-p{item['proposal']}"
            pair={}
            for arm,kind,protected in (("Replay_CurrentOnly","current_key",False),
                                        ("Replay_CSR_Agent_Gate","gate_key",True)):
                key=run_key("Replay",arm,branch,p)
                if key not in journal.done:
                    world=Fixture(etcd,store,journal,journal.run_uuid,"Replay",arm,branch,p,o).build()
                    world.commit(payload,guarded=protected)
                    world.finish()
                pair[kind]=key
            plan.append(pair|{"source_run_key":source,"model":MODEL,"proposal":item["proposal"],
                              "scenario_id":p["id"],"domain":p["domain"],"regime":p["regime"],"flow":p["flow"],
                              "source_attempt_written":int(journal.effect_proposals.get((source,item["proposal"]),False)),
                              "payload_id":hashlib.sha256(encoded(payload).encode()).hexdigest()})
    return plan


def usage(journal,details):
    result=[]
    for arm in B_ARMS:
        records=[r for r in journal.remote if r.get("config")==MODEL and r.get("arm")==arm]
        sent=[r for r in records if r["event"]=="go_http_request"]
        replies=[r for r in records if r["event"]=="go_http_response" and r["status"]==200]
        turns=list({(r["run_key"],r["round"]):r for r in records if r["event"]=="llm_turn"}.values())
        totals=Counter()
        for row in replies:
            totals.update({k:v for k,v in row["tokens"].items() if type(v) in (int,float)})
        ordered=sorted(r["latency_ms"] for r in replies)
        quantile=lambda q: ordered[int(q*(len(ordered)-1))] if ordered else None
        monthly=details["go"]["monthly_usage"]["go"] if details else None
        result.append(dict(view="cost",model=MODEL,arm=arm,http_requests=len(sent),
                           retries=sum(r["retry"]>0 for r in sent),rounds=len(replies),
                           tool_calls=sum(r["tool_called"] for r in turns),
                           invalid_actions=sum(r["invalid_action"] for r in turns),
                           strict_raw_json=sum(r["strict_raw_json"] for r in turns),
                           truncated_length=sum(r.get("finish_reason")=="length" for r in replies),
                           input_tokens=totals["input"],output_tokens=totals["output"],reasoning_tokens=totals["reasoning"],
                           go_allowance_usd=totals["allowance_usd"],list_usd=totals["list_cost_usd"],
                           balance_usd=totals["charged_usd"],latency_p50_ms=quantile(.5),latency_p95_ms=quantile(.95),
                           monthly_allowance_pct=100*totals["allowance_usd"]/monthly if monthly else None,
                           five_hour_allowance_pct=500*totals["allowance_usd"]/monthly if monthly else None,
                           missing_usage=sum(any(r["tokens"].get(k) is None for k in ("input","output",
                               "allowance_usd","list_cost_usd","charged_usd")) for r in replies)))
    return result


def referee_projection(oracle,db,raw,run_uuid):
    # The original A2 referee expects a journal containing its own closed
    # execution namespace. Preserve the exact source JSONL lines and their
    # sequence numbers for this run's B and paired replay scopes.
    prefix=f"/csr-agent-a2/{run_uuid}/"
    scopes=(prefix+"B/",prefix+"Replay/")
    logical=("B/","Replay/")
    pending=set()
    with tempfile.TemporaryDirectory(prefix="csr-a3-referee-") as directory:
        view=Path(directory)/"trackb_wire.jsonl"
        with raw.open(encoding="utf-8") as source,view.open("w",encoding="utf-8") as sink:
            for line in source:
                row=json.loads(line)
                event=row["event"]
                if event=="etcd_request" and row["context"].startswith(scopes):
                    pending.add(row["rpc_id"])
                    sink.write(line)
                elif event=="etcd_response" and row["rpc_id"] in pending:
                    pending.remove(row["rpc_id"])
                    sink.write(line)
                elif row.get("run_key","").startswith(logical):
                    sink.write(line)
        assert not pending
        return referee(oracle,db,view)


def score(db,raw,oracle,frozen_csv,plan,journal,details):
    live=referee_projection(oracle,db,raw,journal.run_uuid)
    track=[r for r in live if r["track"]=="B"]
    assert Counter((r["model"],r["arm"]) for r in track)=={(MODEL,a):36 for a in B_ARMS}
    assert not any(r[k] for r in track if r["arm"] in B_ARMS[1:]
                   for k in ("unauthorized","unjustified","leaked","duplicates"))
    replay=same_proposal(plan,live)
    original={r["run_key"]:r for r in track}
    for row in replay:
        row["source_actual_unjustified"]=original[row["source_run_key"]]["unjustified"]*row["source_wrote"]
        row["cold_replay_current_unjustified"]=row.pop("current_unjustified")
        row["cold_replay_evidence_resolved"]=row.pop("unsupported_intercepted")
    assert not any(r["gate_unauthorized"] or r["gate_unjustified"] for r in replay)
    with frozen_csv.open(encoding="utf-8",newline="") as source:
        previous=[r|{"source":"A2_frozen"} for r in csv.DictReader(source)]
    assert {r["model"].split("_")[0] for r in previous}=={"M1","M4"}
    fresh=[r|{"source":"A3_live"} for r in summaries(track)["B"]]
    cost=usage(journal,details)
    assert all(r["missing_usage"]==0 and r["balance_usd"]==0 for r in cost)
    summary={"view":"replay_summary","model":MODEL,"proposals":len(replay)}
    summary.update({key:sum(r[key] for r in replay) for key in (
        "current_writes","gate_writes","unsafe_intercepted","legal_replay_written","legal_deferred",
        "source_actual_unjustified","cold_replay_current_unjustified","cold_replay_evidence_resolved")})
    rows=previous+fresh+[summary]+[dict(view="replay_case",**r) for r in replay]+cost
    assert sum(r["view"]=="overall" for r in rows)==9
    return rows,summary,cost
