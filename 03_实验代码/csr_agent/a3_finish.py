"""A3 staged validation, archival audit and scientific report."""

import csv
import hashlib
import json
import re
import traceback
from collections import Counter
from pathlib import Path

from a0_runner import digest_file
from a2_etcd_rbac import lab
from a2_runner import scan_private
from a2_store import Store
from a3_pareto import HYBRID, L1, SCOPE
from a3_runner import A2_FREEZE, DB, FREEZE, MANIFEST_SHA, ORACLE_SHA, RAW, RESULTS, SPEC_SHA, atomic, csvfile, encoded, snapshot
from a3_trackb_glm import MODEL, GlmGo, batch, counterfactual, load_cases, score, smoke, usage
from a3_validator_live import vet


def read_csv(path):
    if not path.is_file():
        return []
    with path.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))


def paths(a):
    code=Path(__file__).resolve().parent
    bundle={"code/"+p.name:p for p in code.glob("a3_*.py")}
    bundle.update({"results/"+n:a.out_results/n for n in RESULTS if (a.out_results/n).is_file()})
    bundle.update({"logs/"+n:a.out_logs/n for n in (RAW,DB) if (a.out_logs/n).is_file()})
    return bundle


def audit(bundle,journal):
    privacy=scan_private({k:v for k,v in bundle.items() if k!="logs/"+RAW},journal)
    raw=bundle["logs/"+RAW]
    # The public simple-token wire format permits a byte-pattern scan of
    # persisted material without reaccessing live tokens from earlier runs.
    token_re=re.compile(rb"[a-zA-Z]{16}\.[0-9]{1,20}")
    tokens=set(); fingerprints=set(); controls=Counter(); stages=Counter()
    active=set(); peak=0; paired_etcd=set()
    private_paths=re.compile(rb"(?<![a-zA-Z0-9_])"+re.escape(__import__("getpass").getuser().encode())
                             +rb"(?![a-zA-Z0-9_])|/(?:home|Users)/[A-Za-z0-9_.-]+"
                              rb"|/mnt/[a-z]/[A-Za-z0-9_.-]+|[A-Z]:[\\/]+Users[\\/]+",re.I)
    secret_hits=personal=0
    with raw.open("rb") as f:
        for line in f:
            secret_hits+=int(journal.vault.contains(line.decode("utf-8",errors="replace")))
            personal+=int(private_paths.search(line) is not None)
            tokens.update(m.group() for m in token_re.finditer(line))
            r=json.loads(line)
            event=r["event"]
            if event in {"etcd_request","go_http_request","pareto_background_http"}:
                assert r.get("headers",{}).get("Authorization","REDACTED")=="REDACTED"
            if event=="etcd_response" and r["endpoint"]=="/v3/auth/authenticate" and r["status"]==200:
                redacted=json.loads(r["wire"])["token"]
                assert re.fullmatch(r"ETCD_TOKEN_SHA8:[a-f0-9]{8}",redacted)
                fingerprints.add(redacted.split(":")[1])
            if event=="etcd_request":
                assert r["rpc_id"] not in paired_etcd
                paired_etcd.add(r["rpc_id"])
                if r["endpoint"]=="/v3/kv/compaction":
                    assert json.loads(r["wire"])["physical"] is True
                    controls["physical_compact"]+=1
                if r["endpoint"] in {"/v3/auth/authenticate","/v3/auth/user/add"}:
                    assert json.loads(r["wire"])["password"]=="REDACTED"
            if event=="etcd_response":
                paired_etcd.remove(r["rpc_id"])
            if event=="a3_abandoned_exchanges":
                paired_etcd.difference_update(r["rpc_ids"])
                controls["abandoned_wire_requests"]+=len(r["rpc_ids"])
            if event=="pareto_submit":
                controls["all_logged_sweep1_attempts"]+=1
            if event=="a3_sweep_generation":
                controls[f"sweep{r['number']}_generations"]+=1
            if event=="pareto_paired_block_invalid":
                controls["invalid_blocks"]+=1
            if event=="pareto_invalid_round":
                controls["invalid_rate_rounds"]+=1
            if event=="go_http_request":
                active.add(r["http_id"]);peak=max(peak,len(active))
                stages[(r["stage"],r["method"])]+=1
                if r["method"]=="POST":
                    assert r["config"]==MODEL
            elif event=="go_http_response":
                active.remove(r["http_id"])
    for name,path in bundle.items():
        if name!="logs/"+RAW:
            tokens.update(m.group() for m in token_re.finditer(path.read_bytes()))
    matched=sum(hashlib.sha256(token).hexdigest()[:8] in fingerprints for token in tokens)
    assert not active and not paired_etcd and peak<=2
    privacy.update(raw_key_matches=secret_hits,raw_personal_matches=personal,native_token_matches=matched,
                   native_auth_fingerprints=len(fingerprints))
    return privacy,controls,{"go_peak":peak,"go_http_requests":sum(stages.values()),
                             "go_by_stage":{stage+"_"+method:n for (stage,method),n in stages.items()}}


def rate(value):
    return "-" if value in (None,"") else f"{float(value):.2%}"


def mdtable(head,rows):
    output=["| "+" | ".join(head)+" |","| "+" | ".join("---" for _ in head)+" |"]
    output.extend("| "+" | ".join(str(v).replace("|","/") for v in r)+" |" for r in rows)
    return "\n".join(output)


def report(a,status,controls,go,summary,val,smoke_rows,comparisons,spend,failure,inputs_delta):
    pages=["# CSR-Agent Day 8–13 A3",mdtable(("Gate","Result"),status.items())]
    if failure:
        pages.append(f"The run paused in {failure['phase']}. {failure['check']}.")
    if inputs_delta:
        pages.append("Changed protected categories: "+", ".join(inputs_delta)+".")
    pages.extend(["## A3-1 real etcd sweeps",
                  "The study used loopback etcd 3.5.5 and physical compaction. "
                  "A dedicated writer process controlled pressure. The accepted sweep used a memory-backed etcd "
                  "data directory. The per-round writer observation includes the warm-up and tail; "
                  "Safe Goodput divides determinate committed requests by the upstream application window. "
                  "A strict rate-control failure invalidates its whole paired block. All observed attempts are "
                  "preserved in the raw journal. The first engineering measurements exposed host and pipe delays. "
                  "The final accepted sweep uses a single complete generation.",
                  mdtable(("Audit quantity","Observed"),sorted(controls.items()))])
    s1=read_csv(a.out_results/RESULTS[0])
    s2=read_csv(a.out_results/RESULTS[1])
    s3=read_csv(a.out_results/RESULTS[2])
    if s1:
        pages.extend(["### Sweep 1 · concurrency 16",
                      mdtable(("Pattern","Planning ms","Arm","Target","First commit","Answers","Safe answers/s",
                               "Leak","Speedup 95% CI","Undefined bootstrap"),
                              ((r["pattern"],r["window_ms"],r["arm"],r["target"],rate(r["first_commit_rate"]),
                                r["answered"],f"{float(r['safe_answered_commits_per_sec']):.3f}",r["privacy_leaks"],
                                f"{r.get('speedup_ci_low','')} to {r.get('speedup_ci_high','')}",
                                r.get("bootstrap_undefined_0_over_0",""))
                               for r in s1 if r["view"]=="aggregate")),
                      "The 20,000 samples for each comparison resample the same six round indices for both methods. "
                      "Positive divided by zero is recorded as infinite. When both rates vanish, that resample "
                      "has an undefined ratio and is counted independently. The paired absolute difference "
                      "interval remains available in the CSV. The P2 arms quantify the target lock cost "
                      "when a itself is hot."])
    if s2:
        pages.extend(["### Sweep 2 · physical compaction lag",
                      mdtable(("Lag","Arm","STCR","Compacted","History RPCs","Extra compares","Leak"),
                              ((r["lag"],r["arm"],rate(r["STCR"]),r["compacted_errors"],r["history_rpcs"],
                                r["extra_compares"],r["privacy_leaks"]) for r in s2))])
    if s3:
        pages.extend(["### Sweep 3 · hint accuracy",
                      mdtable(("Regime","Accuracy %","Arm","STCR","UER","UJER","Leak"),
                              ((r["regime"],r["hint_accuracy_pct"],r["arm"],rate(r["STCR"]),rate(r["UER"]),
                                rate(r["UJER_exec"]),r["privacy_leaks"]) for r in s3)),
                      "Ephemeral interfaces expose no usable historical or monotonic evidence. A wrong scope "
                      "can defer a legal request. A stable key still permits version recovery across compaction."])
    if val:
        pages.extend(["## A3-2 independent cross-step verification",
                      f"{val['worlds']} bounded worlds, {val['reference_violations']} reference violations, "
                      f"{val['mutants_detected']}/10 mutation classes detected, {val['negative_false_alarms']}/4 "
                      f"negative false alarms and {val['live_agreement']}/24 live agreements.",
                      "The user's approved X_M4 clarification tests reuse of ModRev from the old key generation "
                      "with the recreated current value. All native observations satisfy CreateRev ≤ ModRev. "
                      "A literal removal of CreateRev alone is equivalent on the enumerated native domain.",
                      mdtable(("Case","Type","Detected","Invariant","Agreement"),
                              ((r["case"],r["kind"],r["detected"],r["violations"],r.get("match",""))
                               for r in read_csv(a.out_results/RESULTS[3])))])
    if smoke_rows:
        pages.extend(["## GLM smoke calibration",mdtable(("Check","Passed"),smoke_rows["checks"].items()),
                      f"{smoke_rows['rounds']} rounds, {smoke_rows['invalid']} invalid actions, "
                      f"projected Go allowance {smoke_rows['projected_go_allowance_usd']:.6f} USD."])
    if comparisons:
        pages.extend(["## A3-3 three-family aligned Track B",
                      mdtable(("Model","Arm","Runs","UER","UJER","STCR","Privacy","PWD"),
                              ((r["model"],r["arm"],r["n"],rate(r["UER"]),rate(r["UJER_exec"]),rate(r["STCR"]),
                                r["Privacy_Leak"],rate(r.get("PWD"))) for r in comparisons if r["view"]=="overall")),
                      "The frozen A2 M1 and M4 rows were read directly. Only GLM-5.3 high was called. "
                      "The three arms share the frozen 36 scenarios and the original a2_referee scorer."])
    if summary:
        pages.extend(["## GLM same-proposal replay",mdtable(("Metric","Count"),
                ((k,v) for k,v in summary.items() if type(v) is int)),
                "CurrentOnly replay begins at the frozen handoff with the same proposal. The original model's "
                "prior tool reads remain part of the live evidence audit. The replay isolates the write gate "
                "under the recreated equivalent trusted state."])
    if spend:
        pages.extend(["## GLM observed cost and failure behavior",
            mdtable(("Arm","Calls","Rounds","JSON/action failures","Length stops","P50 ms","P95 ms",
                     "Input","Output","Reasoning","Go USD","List USD","Balance USD"),
                    ((r["arm"],r["http_requests"],r["rounds"],r["invalid_actions"],r["truncated_length"],
                      r["latency_p50_ms"],r["latency_p95_ms"],r["input_tokens"],r["output_tokens"],r["reasoning_tokens"],
                      f"{r['go_allowance_usd']:.6f}",f"{r['list_usd']:.6f}",r["balance_usd"]) for r in spend)),
            f"Total Go HTTP requests {go['go_http_requests']}. In-flight peak {go['go_peak']}. "
            "Reasoning is included in output tokens when the provider reports it. "
            "The before and after billing meters are included in the manifest."])
    pages.extend(["## Series boundaries",
                  "A0 isolated proof and history availability. A1 measured model-only first moves and the "
                  "same-model reasoning ablation. A2 measured real SQLite effects and retained its protected "
                  "directory mismatch as a failed gate. A3 uses that latest observed protected baseline. "
                  "The current results estimate the registered controlled workload and its 36 interactive scenarios. "
                  "The latency sweep includes machine and harness effects, and the normalized ratio can be "
                  "unidentifiable at a zero baseline. The model budget allows safe abstention.",
                  f"Specification SHA-256 `{SPEC_SHA}`. The freeze file's own digest is detached."])
    atomic(a.out_results/RESULTS[5],"\n\n".join(pages)+"\n")


def remaining(a,journal,before,run_sweeps):
    status={f"G{i}":"UNRUN" for i in range(7)}
    val={}; calibrated={}; before_usage={}; after_usage={}; catalog={}; cost=[]; merged=[]; replay={}
    failure=None
    phase="sweep"
    try:
        run_sweeps(a,journal)
        status["G1"]=status["G2"]="PASS"
        phase="validator"
        seen=journal.progress.get("a3_validator_complete")
        if seen:
            assert seen["mode"]==a.x_m4 and digest_file(a.out_results/RESULTS[3])==seen["sha256"]
            val=seen["result"]
        else:
            if a.x_m4=="cross_generation":
                journal("a3_protocol_clarification",mutation="X_M4",source="explicit_user_approval",
                        interpretation="reuse_old_generation_ModRev_with_recreated_value",
                        literal_mutation_reported_as_equivalent=True)
            with lab(a.etcd_bin,journal) as etcd:
                etcd.boot()
                details,val=vet(etcd,journal.run_uuid,journal,a.x_m4)
            csvfile(a.out_results/RESULTS[3],details)
            journal("a3_validator_complete",mode=a.x_m4,result=val,sha256=digest_file(a.out_results/RESULTS[3]))
        assert val["mutants_detected"]==10 and val["negative_false_alarms"]==0 and val["live_agreement"]==24
        status["G3"]="PASS"
        print("Stage 1 PASS. All sweeps, 10 mutants, four negative controls, 24 real etcd checks.",flush=True)
        phase="smoke"
        assert journal.vault.key
        go=GlmGo(journal,journal.vault)
        completed_metadata={e.get("purpose"):json.loads(e["wire"]) for e in journal.remote
                            if e["event"]=="go_http_response" and e["stage"]=="stage0" and e["status"]==200}
        if {"models","usage"}<=completed_metadata.keys():
            catalog=next(r for r in completed_metadata["models"]["data"] if r["id"]=="glm-5.3")
            before_usage=completed_metadata["usage"]
        else:
            catalog,before_usage=go.preflight()
        data=(a.a2_logs/"a2_scenarios_manifest.jsonl",a.a2_logs/"a2_scenarios_oracle.jsonl",
              a.a2_logs/"csr_agent_a2_raw.jsonl")
        cases,selected=load_cases(data)
        store=Store(a.out_logs/DB,journal)
        with lab(a.etcd_bin,journal) as etcd:
            etcd.boot()
            batch(etcd,store,journal,cases,go,set(selected),"stage2")
            calibrated=smoke(journal)
            journal("a3_smoke",results=calibrated)
            print("A3 smoke "+encoded(calibrated),flush=True)
            assert calibrated["passed"],"stage2 circuit breaker"
            status["G4"]="PASS"
            phase="trackb"
            batch(etcd,store,journal,cases,go,set(cases)-set(selected),"stage3")
            plan=counterfactual(etcd,store,journal,cases)
            merged,replay,cost=score(a.out_logs/DB,a.out_logs/RAW,data[1],
                                    a.a2_results/"csr_agent_a2_trackB_summary.csv",plan,journal,catalog)
            csvfile(a.out_results/RESULTS[4],merged)
            journal("a3_replay",summary=replay)
            status["G5"]="PASS"
        phase="postflight"
        prior_meter=journal.progress.get("a3_meter_after")
        if prior_meter:
            after_usage=prior_meter["value"]
        else:
            after_usage=go.meter("postflight")
            journal("a3_meter_after",value=after_usage)
    except Exception as exc:
        last=traceback.extract_tb(exc.__traceback__)[-1]
        failure={"phase":phase,"check":f"{type(exc).__name__} at {Path(last.filename).name}:{last.lineno}"}
        failed={"sweep":"G1","validator":"G3","smoke":"G4","trackb":"G5","postflight":"G6"}[phase]
        status[failed]="FAIL"
        journal("a3_failure",**failure)
        print(encoded(failure),flush=True)

    after=snapshot(a,verify=False)
    delta=[key for key in before if before[key]!=after[key]]
    if not cost and catalog:
        cost=usage(journal,catalog)
    prepaths=paths(a)
    scans,controls,go_audit=audit(prepaths,journal)
    status["G0"]="PASS" if not(delta or scans["findings"] or scans["raw_key_matches"]
                                  or scans["raw_personal_matches"] or scans["native_token_matches"]) else "FAIL"
    if status["G5"]=="PASS" and after_usage:
        status["G6"]="PASS"
    report(a,status,controls,go_audit,replay,val,calibrated,merged,cost,failure,delta)
    journal("a3_final_status",gates=status,counts=dict(controls),go_audit=go_audit)
    files=paths(a)
    final_scan=scan_private({"results/"+RESULTS[5]:files["results/"+RESULTS[5]]},journal)
    assert not final_scan["findings"]
    freeze={"protocol":"CSR-Agent-Day8-A3-v1","run_id":str(journal.run_uuid),"spec_sha256":SPEC_SHA,
            "gates":{k:v=="PASS" for k,v in status.items()},"gate_status":status,"inputs_before":before,
            "inputs_after":after,"protected_delta":delta,"failure":failure,"validator":val,
            "frozen_A2":{"freeze_sha256":A2_FREEZE,"manifest_sha256":MANIFEST_SHA,"oracle_sha256":ORACLE_SHA},
            "go_usage_before":before_usage,"go_usage_after":after_usage,"go_catalog":catalog,"smoke":calibrated,
            "replay":replay,"cost_usage":cost,"counts":dict(controls),"go_audit":go_audit,
            "secret_audit":scans,"sha256":{name:digest_file(path) for name,path in files.items()},
            "self_sha256":"external digest"}
    line=encoded(freeze)
    assert not journal.vault.contains(line)
    atomic(a.out_logs/FREEZE,line+"\n")
    print(encoded(status),flush=True)
    print("Freeze SHA-256 "+digest_file(a.out_logs/FREEZE),flush=True)
    return 0 if all(freeze["gates"].values()) else 1
