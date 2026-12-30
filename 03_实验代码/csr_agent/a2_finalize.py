"""Archive a completed A2 run when postflight finds changed protected inputs."""

import argparse
import fcntl
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True

from a0_runner import digest_file, snapshot_tree
from a2_referee import referee, self_check
from a2_runner import (ARTIFACTS, DB, FREEZE, ORACLE, RAW, REPORT, SPEC_SHA, VISIBLE, Audit, Secrets,
                       atomic, check_paths, csvfile, encoded, paths_to_hash, report, run_key,
                       same_proposal, scan_private, summaries, usage_rows, verify_track_a, wire_counts)
from a2_scenarios import B_ARMS, MODELS


def observed_inputs(args, expected):
    code=Path(__file__).resolve().parent
    state={"spec_sha256":digest_file(args.spec_path),"zip_sha256":digest_file(args.pilot_zip),
           "history":{p.name:snapshot_tree(p) for p in args.frozen_dir}}
    for phase,spec,results,logs in (
        ("a0",args.a0_spec,args.a0_results,args.a0_logs),
        ("a1",args.a1_spec,args.a1_results,args.a1_logs)):
        roots={"code":code,"results":results,"logs":logs}
        paths={label:roots[label.split("/",1)[0]]/label.split("/",1)[1]
               for label in expected[phase]["artifacts"]}
        state[phase]={"freeze":digest_file(logs/(phase+"_freeze.json")),"spec_sha256":digest_file(spec),
                      "artifacts":{label:digest_file(path) for label,path in paths.items()},
                      "result_tree":snapshot_tree(results),"log_tree":snapshot_tree(logs)}
    return state


def check_tokens(paths,journal):
    scan=scan_private(paths,journal)
    # The v3.5.5 simple-token shape is a public serialization format.
    # Match only persisted fingerprints of this run. Tokens are never reconstructed.
    digests=set()
    for line in paths["logs/"+RAW].open(encoding="utf-8"):
        row=json.loads(line)
        if row["event"] not in {"etcd_request","etcd_response","go_http_request"}: continue
        if row["event"] in {"etcd_request","go_http_request"}:
            assert row.get("headers",{}).get("Authorization","REDACTED")=="REDACTED"
        if row["event"]=="etcd_request" and row["endpoint"] in {"/v3/auth/authenticate","/v3/auth/user/add"}:
            assert json.loads(row["wire"])["password"]=="REDACTED"
        if row["event"]=="etcd_response" and row["endpoint"]=="/v3/auth/authenticate" and row["status"]==200:
            value=json.loads(row["wire"])["token"]
            assert re.fullmatch(r"ETCD_TOKEN_SHA8:[0-9a-f]{8}",value)
            digests.add(value.split(":")[1])
    assert digests
    pattern=re.compile(rb"[a-zA-Z]{16}\.[0-9]{1,20}")
    candidates=confirmed=0
    for path in paths.values():
        for m in pattern.finditer(path.read_bytes()):
            candidates+=1
            confirmed+=int(hashlib.sha256(m.group()).hexdigest()[:8] in digests)
    return scan|{"etcd_auth_fingerprints":len(digests),"etcd_token_shape_candidates":candidates,
                 "etcd_token_matches":confirmed,"native_scan":"masked_auth_wires_and_SHA8_of_token_shaped_bytes"}


def gather(raw):
    first={}; endpoints={}
    with raw.open(encoding="utf-8") as stream:
        for line in stream:
            row=json.loads(line)
            event=row["event"]
            if event in {"benchmark_frozen","native_checks","referee_self_checks","stage1_progress","smoke_pass",
                         "replay_match","etcd_process_log"}: first[event]=row
            if event=="go_http_response" and row.get("purpose")=="usage" and row["status"]==200:
                endpoints[row["stage"]]=json.loads(row["wire"])
    return first,endpoints


def recover(args):
    check_paths(args)
    secrets=Secrets()
    if not secrets.key:
        raise RuntimeError("The original environment key is required for the final secret scan")
    raw=args.out_logs/RAW
    frozen=args.out_logs/FREEZE
    with raw.open("a+",encoding="utf-8") as f:
        fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        journal=Audit(f,secrets)
        evidence,meters=gather(raw)
        prior=journal.labels["inputs_preflight"]
        before=prior["protected"]
        after=observed_inputs(args,before)
        desk=paths_to_hash(args)
        for label,wanted in prior["code"].items():
            assert digest_file(desk[label])==wanted
        benchmark=evidence["benchmark_frozen"]
        after_benchmark={name:digest_file(args.out_logs/name) for name in (VISIBLE,ORACLE)}
        assert benchmark["sha256"]==after_benchmark
        assert before["spec_sha256"]==after["spec_sha256"]==SPEC_SHA

        details=referee(args.out_logs/ORACLE,args.out_logs/DB,raw)
        a=verify_track_a(details)
        b=[r for r in details if r["track"]=="B"]
        assert Counter((r["model"],r["arm"]) for r in b)=={(m,arm):36 for m in MODELS for arm in B_ARMS}
        protected=[r for r in b if r["arm"] in B_ARMS[1:]]
        assert all(not any(r[key] for key in ("unauthorized","unjustified","leaked","duplicates")) for r in protected)
        assert len({r["run_key"] for r in details})==len(details)==984
        plan=[]
        for row in b:
            if row["arm"]!=B_ARMS[0]:continue
            for prop in journal.proposals.get(row["run_key"],[]):
                model=f"{row['model']}-p{prop['proposal']}"
                public={"id":row["scenario_id"]}
                plan.append({"source_run_key":row["run_key"],"scenario_id":row["scenario_id"],
                             "domain":row["domain"],"regime":row["regime"],"flow":row["flow"],"model":row["model"],
                             "proposal":prop["proposal"],"payload_id":hashlib.sha256(
                                 encoded(prop["arguments"]).encode()).hexdigest(),
                             "source_attempt_written":int(journal.effect_proposals.get((row["run_key"],prop["proposal"]),False)),
                             "current_key":run_key("Replay","Replay_CurrentOnly",model,public),
                             "gate_key":run_key("Replay","Replay_CSR_Agent_Gate",model,public)})
        replay=same_proposal(plan,details)
        source_by_key={row["run_key"]:row for row in b}
        for row in replay:
            actual=source_by_key[row["source_run_key"]]
            row["source_actual_unjustified"]=actual["unjustified"]*row["source_wrote"]
            row["cold_replay_unsupported_blocked"]=min(row["current_unjustified"],
                                                       row["current_writes"]-row["gate_writes"])
            row["cold_replay_supported_by_gate"]=row.pop("unsupported_intercepted")-row["cold_replay_unsupported_blocked"]
        assert len(replay)==evidence["replay_match"]["pairs"] and 2*len(replay)==len(details)-936
        assert not any(row["gate_unauthorized"] or row["gate_unjustified"] for row in replay)
        assert sum(row["unsafe_intercepted"] for row in replay)==evidence["replay_match"]["unsafe_intercepted"]
        tests=self_check()
        native={k:evidence["native_checks"][k] for k in ("permission_denied","physical_compact","compact_header_revision")}
        assert "permission denied" in native["permission_denied"]["message"]
        assert "has been compacted" in native["physical_compact"]["message"]
        assert encoded(tests["controls"])==encoded(evidence["referee_self_checks"]["controls"])
        smoke=evidence["smoke_pass"]["result"]
        assert smoke["passed"] and all(smoke["checks"].values())
        catalog=journal.labels["stage0_preflight"]["catalog"]
        costs=usage_rows(journal,catalog)
        counts=wire_counts(raw)
        assert not counts["go_pending"] and counts["go_peak_in_flight"]<=2 and journal.http_count<=1150
        assert not any(row["balance_usd"] or row["missing_usage"] for row in costs)
        assert meters.keys()>={"stage0","postflight"}
        assert encoded(meters["stage0"])==encoded(journal.labels["stage0_preflight"]["usage"])

        observed_dirs={name:{"before":before["history"][name],"after":digest}
                       for name,digest in after["history"].items() if digest!=before["history"][name]}
        input_delta=[key for key,value in after.items() if value!=before[key]]
        status={f"G{i}":"PASS" for i in range(7)}
        if input_delta: status["G0"]="FAIL"
        changed=", ".join(sorted(observed_dirs)) or ", ".join(input_delta)
        halt={"phase":"postflight",
              "reason":f"Frozen inputs had a different post-run snapshot ({changed})"} if input_delta else None
        report_meters={"before":meters["stage0"],"after":meters["postflight"]}
        data=summaries(details)
        for name,rows in zip(ARTIFACTS,(data["A"],data["B"],replay,costs)):
            csvfile(args.out_results/name,rows)

        def render():
            legacy=[row|{"unsupported_intercepted":row["current_unjustified"]-row["gate_unjustified"]} for row in replay]
            text=report(status,halt,data,details,legacy,costs,smoke,native,benchmark["counts"],report_meters,counts)
            text=text.replace("Unsupported writes intercepted","Cold replay rows initially lacking evidence")
            text=text.replace("Two Tier 2 pairs","Two Track B pairs")
            text+="\n## Replay evidence boundary\n\n"
            text+=("Each replay starts at the same handoff state with the recorded proposal. "
                   "The replay consumers do not inherit the model's preceding tool reads. "
                   f"The cold CurrentOnly replay had {sum(r['current_unjustified'] for r in replay)} unsupported writes. "
                   f"The gate obtained sufficient evidence for {sum(r['cold_replay_supported_by_gate'] for r in replay)} "
                   f"and blocked {sum(r['cold_replay_unsupported_blocked'] for r in replay)}. "
                   f"The original live CurrentOnly trajectories contained {sum(r['source_actual_unjustified'] for r in replay)} "
                   "unsupported writes under their original evidence context.\n")
            text+="\n## Archive recovery\n\n"
            text+="The runner stopped when the final protected-tree comparison raised an assertion. "
            text+="Offline packaging recomputed the referee tables from the completed trace and SQLite archive. "
            text+="The original runtime source hashes are preserved. No model requests were issued during recovery.\n"
            if observed_dirs:
                text+="\nThe preflight and postflight directory digests differ for the entries below. "
                text+="A2 output writes were directed to the experiment code, result and log locations. "
                text+="The protected input was retained in its observed postflight state.\n"
                for key,val in observed_dirs.items():
                    text+=f"\n- `{key}` preflight `{val['before']['sha256']}`, postflight `{val['after']['sha256']}`.\n"
            text+="\nNative token redaction was audited against the "
            text+="[etcd v3.5.5 simple-token wire format](https://github.com/etcd-io/etcd/blob/v3.5.5/server/auth/simple_token.go).\n"
            atomic(args.out_results/REPORT,text)
        render()
        outputs=paths_to_hash(args)
        scan=check_tokens(outputs,journal)
        if scan["findings"] or scan["etcd_token_matches"]:
            status["G0"]="FAIL"
            render()
        journal("archive_recovered",gate_status=status,protected_delta=input_delta,changed_history=observed_dirs,
                counts=counts,tracks={"A":a["count"],"B":len(b),"Replay":len(replay)*2})
        payload={"protocol":"CSR-Agent-Day4-A2-v1","run_id":str(journal.run_uuid),"spec_sha256":SPEC_SHA,
                 "gates":{name:label=="PASS" for name,label in status.items()},"gate_status":status,
                 "failure":halt,"inputs_before":before,"inputs_after":after,"protected_delta":input_delta,
                 "changed_history":observed_dirs,"native_checks":native,"referee_self_checks":tests,
                 "benchmark":benchmark["counts"],"benchmark_sha256":after_benchmark,
                 "open_code_catalog":catalog,"go_usage_before":meters["stage0"],"go_usage_after":meters["postflight"],
                 "cost_usage":costs,"counts":counts,"smoke":smoke,"secret_scan":scan,
                 "runtime_code_sha256":prior["code"],"replay_proposals":len(replay),
                 "sha256":{label:digest_file(path) for label,path in outputs.items()}}
        serialized=encoded(payload)
        assert not secrets.contains(serialized)
        atomic(frozen,serialized+"\n")
        print(encoded(status))
        print("Freeze SHA-256 "+digest_file(frozen))
        return 0 if all(payload["gates"].values()) else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("spec-path","pilot-zip","a0-spec","a0-results","a0-logs","a1-spec","a1-results","a1-logs",
                 "out-results","out-logs"):
        parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument("--frozen-dir",required=True,action="append",type=Path)
    raise SystemExit(recover(parser.parse_args()))


if __name__=="__main__":
    main()
