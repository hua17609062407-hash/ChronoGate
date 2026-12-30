"""Staged A3 entry point and frozen-input checks."""

import argparse
import csv
import fcntl
import json
import sys
import uuid
from pathlib import Path

sys.dont_write_bytecode = True

from a0_runner import digest_file, snapshot_tree
from a2_etcd_rbac import lab
from a2_finalize import observed_inputs
from a2_runner import Audit, Secrets, atomic, csvfile, encoded
from a3_pareto import sweep1, sweep2, sweep3


SPEC_SHA="fb44dd285459a164b0b49ad44ca905b0e38db15ee97098dcbc43ac19ba114813"
A2_FREEZE="e1a6268cf202fd65c0f018082152c5bc3b8d6c9d4df31c4a1d46508e3dd67ca7"
MANIFEST_SHA="9866a7aba500a04cf224c92d021fb98dfd030c3204f9af1b93f3936103d2c488"
ORACLE_SHA="e9d13b02e982ed02d1d970cd778e97bf911be3a064feb003833c4e02c942d419"
RAW="csr_agent_a3_raw.jsonl"
DB="a3_trackB_glm_effects.sqlite"
FREEZE="a3_freeze.json"
RESULTS=("csr_agent_a3_concurrency_sweep.csv","csr_agent_a3_compaction_curve.csv","csr_agent_a3_hint_accuracy.csv",
         "csr_agent_a3_validator_mutations.csv","csr_agent_a3_trackB_3family.csv","csr_agent_a3_report.md")
HISTORY={"csr_spec_v2","csr_spec_v3","csr_spec_v3_1","ase2027_ieee","阶段日志"}


class Journal(Audit):
    def __init__(self, stream, vault):
        stream.seek(0,2)
        if not stream.tell():
            stream.write(encoded({"seq":1,"event":"run","run_id":str(uuid.uuid4()),"spec_sha256":SPEC_SHA,
                                  "seed":20261230})+"\n")
            stream.flush()
        super().__init__(stream,vault)
        stream.seek(0)
        self.progress={}
        open_etcd=set()
        for line in stream:
            record=json.loads(line)
            if record["event"]=="etcd_request": open_etcd.add(record["rpc_id"])
            if record["event"]=="etcd_response": open_etcd.discard(record["rpc_id"])
            if record["event"]=="a3_abandoned_exchanges": open_etcd.difference_update(record["rpc_ids"])
            if record["event"] in ("a3_stage0","a3_sweep_complete","a3_validator_complete","a3_smoke","a3_meter_after"):
                key=record.get("number",record["event"])
                self.progress[key]=record
        stream.seek(0,2)
        if open_etcd:
            self("a3_abandoned_exchanges",rpc_ids=sorted(open_etcd),
                 reason="previous_isolated_sweep_ended_before_the_wire_response")

    def http_request(self, **fields):
        with self.lock:
            if self.http_count>=650:
                raise RuntimeError("A3 reached the 650-request limit")
            return super().http_request(**fields)


def check_paths(a):
    dirs=(Path(__file__).resolve().parent,a.out_results.resolve(),a.out_logs.resolve())
    protected=tuple(p.resolve() for p in (*a.frozen_dir,a.a0_logs,a.a0_results,a.a1_logs,a.a1_results,a.a2_logs,a.a2_results))
    assert {p.name for p in a.frozen_dir}==HISTORY and len(a.frozen_dir)==5
    assert len(set(dirs))==3
    assert not any(d.is_relative_to(p) for d in dirs for p in protected)
    for d in dirs[1:]:
        assert not any(p.is_relative_to(d) for p in protected)
        d.mkdir(parents=True,exist_ok=True)


def snapshot(a, *, verify=True):
    a2file=a.a2_logs/"a2_freeze.json"
    a2=json.loads(a2file.read_bytes())
    if verify:
        assert digest_file(a.spec_path)==SPEC_SHA
        assert digest_file(a2file)==A2_FREEZE and a2["spec_sha256"]==digest_file(a.a2_spec)
        assert digest_file(a.a2_logs/"a2_scenarios_manifest.jsonl")==MANIFEST_SHA
        assert digest_file(a.a2_logs/"a2_scenarios_oracle.jsonl")==ORACLE_SHA
        assert all(a2["gates"][f"G{i}"] for i in range(1,7))
    prior=a2["inputs_after"]
    historical=observed_inputs(a,prior)
    expected=prior|{"spec_sha256":SPEC_SHA}
    # A2's archived postflight is the historical baseline for A3.
    if verify:
        assert historical==expected
    base={"code":Path(__file__).resolve().parent,"results":a.a2_results,"logs":a.a2_logs}
    actual={}
    for file,sha in a2["sha256"].items():
        kind,name=file.split("/",1)
        actual[file]=digest_file(base[kind]/name)
        if verify:
            assert sha==actual[file]
    return historical|{"a2":{"freeze":digest_file(a2file),"spec_sha256":digest_file(a.a2_spec),"artifacts":actual,
                           "result_tree":snapshot_tree(a.a2_results),"log_tree":snapshot_tree(a.a2_logs)}}


def save_preflight(a,journal,before):
    prev=journal.progress.get("a3_stage0")
    if prev:
        assert before==prev["inputs_before"]
    else:
        journal("a3_stage0",inputs_before=before,scenario_hashes={"visible":MANIFEST_SHA,"oracle":ORACLE_SHA})
    if not (a.out_logs/FREEZE).exists():
        payload={"protocol":"CSR-Agent-Day8-A3-v1","state":"stage0_frozen","run_id":str(journal.run_uuid),
                 "spec_sha256":SPEC_SHA,"inputs_before":before}
        atomic(a.out_logs/FREEZE,encoded(payload)+"\n")


def sweeps(a,journal):
    for i, work in enumerate((sweep1,sweep2,sweep3),1):
        dest=a.out_results/RESULTS[i-1]
        if i in journal.progress:
            assert digest_file(dest)==journal.progress[i]["sha256"]
            continue
        generation=str(uuid.uuid4())
        journal("a3_sweep_generation",number=i,generation=generation,
                storage="memory_filesystem" if a.etcd_sweep_tmp else "default_temp")
        with lab(a.etcd_bin,journal,parent=a.etcd_sweep_tmp) as backend:
            backend.boot()
            results=work(backend,generation,journal)
        csvfile(dest,results)
        journal("a3_sweep_complete",number=i,rows=len(results),sha256=digest_file(dest))
        print(f"Sweep {i} PASS. {len(results)} CSV rows",flush=True)


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("spec-path","pilot-zip","a0-spec","a0-results","a0-logs","a1-spec","a1-results","a1-logs",
                 "a2-spec","a2-results","a2-logs","etcd-bin","out-results","out-logs"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--frozen-dir",required=True,action="append",type=Path)
    p.add_argument("--etcd-sweep-tmp",type=Path)
    p.add_argument("--phase",choices=("sweeps","all"),default="all")
    p.add_argument("--x-m4",choices=("literal","cross_generation"),default="literal")
    return p


def run(a):
    check_paths(a)
    with (a.out_logs/RAW).open("a+",encoding="utf-8") as stream:
        fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        journal=Journal(stream,Secrets())
        before=snapshot(a)
        save_preflight(a,journal,before)
        print("Stage 0 PASS. Frozen A0-A2 artifacts, benchmark, spec and historical tree verified.",flush=True)
        if a.phase=="sweeps":
            sweeps(a,journal)
            return 0
        from a3_finish import remaining
        return remaining(a,journal,before,sweeps)


if __name__=="__main__":
    assert __debug__
    sys.exit(run(parser().parse_args()))
