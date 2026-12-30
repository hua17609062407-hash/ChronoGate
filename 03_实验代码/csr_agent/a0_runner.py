"""Day 1 A0 entry point. Python 3.10+, standard library, local etcd only."""

import argparse
import csv
import getpass
import gzip
import hashlib
import json
import platform
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from a0_live import SEED, run_live
from a0_replay import check_determinacy, frozen_conditions, pilot_run, run_matrix
from etcd_client import Etcd


SPEC_SHA = "de4bf067e3030cf918e8e9ec90bd3d3ce0952001ec075e017336db8d6b372b6c"
RAW_SHA = "184e1ab6d8eb9c08a3ac47740c33ebb805fb96dfc2da8b0f95750d05a767a7f2"
PILOT = "csr_agent_a0_pilot_check.csv"
MATRIX = "csr_agent_a0_regimes_matrix.csv"
LIVE = "csr_agent_a0_etcd_live.csv"
REPORT = "csr_agent_a0_report.md"
RAW = "csr_agent_a0_raw.jsonl"
FREEZE = "a0_freeze.json"
FROZEN = {"csr_spec_v2", "csr_spec_v3", "csr_spec_v3_1", "ase2027_ieee", "\u9636\u6bb5\u65e5\u5fd7"}


def digest_file(path, uncompressed=False):
    opener = gzip.open if uncompressed and path.suffix == ".gz" else open
    digest = hashlib.sha256()
    with opener(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def snapshot_tree(root):
    digest = hashlib.sha256()
    count = 0
    entries = sorted(root.rglob("*"), key=lambda path: path.relative_to(root).as_posix())
    for path in entries:
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            kind, data = "symlink", str(path.readlink())
        elif path.is_dir():
            kind, data = "directory", None
        else:
            kind, data = "file", digest_file(path)
        info = path.lstat()
        entry = [relative, kind, data, info.st_mode, info.st_size, info.st_mtime_ns]
        digest.update(json.dumps(entry, ensure_ascii=True, separators=(",", ":")).encode() + b"\n")
        count += 1
    return {"sha256": digest.hexdigest(), "entries": count}


def input_state(args):
    return {"spec_sha256": digest_file(args.spec_path),
            "v3_raw_uncompressed_sha256": digest_file(args.v3_raw, uncompressed=True),
            "pilot_zip_sha256": digest_file(args.pilot_zip),
            "frozen_directories": {root.name: snapshot_tree(root) for root in args.frozen_dir}}


class Audit:
    def __init__(self, stream):
        self.stream = stream
        self.lock = threading.Lock()
        self.sequence = 0

    def __call__(self, event, **data):
        with self.lock:
            self.sequence += 1
            record = {"seq": self.sequence, "event": event, **data}
            self.stream.write(json.dumps(record, ensure_ascii=True, separators=(",", ":")) + "\n")


def csv_out(path, rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def permitted_paths(args):
    assert args.out_results.resolve() != args.out_logs.resolve()
    roots = tuple(path.resolve() for path in args.frozen_dir)
    for directory in (args.out_results, args.out_logs, Path(__file__).resolve().parent):
        assert not any(directory.resolve().is_relative_to(root) for root in roots)
    assert all(path.is_dir() for path in roots)
    assert FROZEN <= {path.name for path in roots}
    assert len({path.name for path in roots}) == len(roots)


def new_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextmanager
def live_server(args):
    if args.etcd_bin is None:
        yield
        return

    # Compaction is cluster-wide. This instance uses only a fresh data directory.
    endpoint = urlsplit(args.etcd_url)
    assert endpoint.hostname == "127.0.0.1" and endpoint.port is not None
    peer_url = f"http://127.0.0.1:{new_port()}"
    with tempfile.TemporaryDirectory(prefix="csr-a0-etcd-") as temporary:
        root = Path(temporary)
        cmd = [str(args.etcd_bin.resolve()), "--name", "a0", "--data-dir", str(root / "data"),
               "--listen-client-urls", args.etcd_url, "--advertise-client-urls", args.etcd_url,
               "--listen-peer-urls", peer_url, "--initial-advertise-peer-urls", peer_url,
               "--initial-cluster", f"a0={peer_url}", "--log-level", "warn"]
        with (root / "server.log").open("wb") as log:
            with subprocess.Popen(cmd, stdout=log, stderr=log) as process:
                try:
                    deadline = time.monotonic() + 15
                    while True:
                        assert process.poll() is None, "Fresh etcd process exited during startup"
                        assert time.monotonic() < deadline, "Fresh etcd process failed to become ready"
                        try:
                            with socket.create_connection((endpoint.hostname, endpoint.port), timeout=0.25):
                                break
                        except OSError:
                            time.sleep(0.05)
                    # The client listener can accept connections as the first
                    # leader election finishes. All gateway exchanges are logged.
                    yield
                finally:
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=5)


def audit_check(path):
    counts = Counter()
    requests, responses = {}, set()
    endpoints = Counter()
    error_count = 0
    with path.open(encoding="utf-8") as stream:
        for index, line in enumerate(stream, 1):
            row = json.loads(line)
            assert row["seq"] == index
            event = row["event"]
            counts[event] += 1
            if event == "etcd_request":
                rpc = row["rpc_id"]
                assert rpc not in requests
                requests[rpc] = (row["endpoint"], row["context"])
                endpoints[row["endpoint"]] += 1
                if row["method"] == "POST":
                    body = json.loads(row["wire"])
                    if row["endpoint"] == "/v3/kv/compaction":
                        assert body["physical"] is True and int(body["revision"]) > 0
            elif event == "etcd_response":
                rpc = row["rpc_id"]
                assert rpc not in responses and requests[rpc][1] == row["context"]
                responses.add(rpc)
                body = json.loads(row["wire"])
                assert row["status"] is not None
                if row["status"] >= 400:
                    assert "mvcc: required revision has been compacted" in body.get("message", body.get("error", ""))
                    error_count += 1
    assert responses == set(requests)
    expected_counts = {"pilot_cell": 354, "pilot_replay": 612, "determinacy_replay": 612,
                       "determinacy_control": 49, "matrix_replay": 8160, "live_result": 84,
                       "smoke_submission": 480, "smoke_query": 960, "smoke_schedule": 20}
    assert all(counts[key] == value for key, value in expected_counts.items()), counts
    assert endpoints["/v3/kv/compaction"] == 36 and endpoints["/v3/kv/deleterange"] == 2
    assert error_count > 4
    return {"records": sum(counts.values()), "events": dict(counts), "wire_exchanges": len(requests),
            "compacted_errors": error_count, "wire_endpoints": dict(endpoints)}


def markdown_table(headers, entries):
    rows = ["| " + " | ".join(headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |"]
    rows.extend("| " + " | ".join(str(cell).replace("|", "/") for cell in entry) + " |"
                for entry in entries)
    return "\n".join(rows)


def label(gate):
    if gate is None:
        return "UNRUN"
    return "PASS" if gate else "FAIL"


def report_text(gates, before, after, pilot, determinacy, matrix, live, summary, overlap, failure):
    sections = [
        "# CSR-Agent Day 1 A0",
        "The experiment uses the frozen Sigstore conditions and an isolated local etcd v3.5.5 instance. "
        "The experiment runtime uses Python's standard library and makes zero LLM or cloud API calls.",
        "## Gates",
        markdown_table(("Gate", "Status", "Check"), [
            ("G0", label(gates["G0"]), "Input hashes, frozen directories, local execution, anonymity scan"),
            ("G1", label(gates["G1"]), "Unmodified pilot reproduction, finite-domain agreement and mutation controls"),
            ("G2", label(gates["G2"]), "Full factorial replay and zero unauthorized writes"),
            ("G3", label(gates["G3"]), "Real etcd L1-L5 assertions"),
            ("G4", label(gates["G4"]), "Complete raw record, wire pairs and artifact manifest"),
        ]),
        f"Specification SHA-256 `{before.get('spec_sha256', 'unavailable')}`. "
        f"Frozen raw uncompressed SHA-256 `{before.get('v3_raw_uncompressed_sha256', 'unavailable')}`. "
        f"Pilot ZIP SHA-256 `{before.get('pilot_zip_sha256', 'unavailable')}`. "
        f"Input and directory snapshots identical before and after the run: {bool(before) and before == after}.",
    ]
    if failure:
        sections.append(f"Execution stopped at {failure['gate']} ({failure['type']}, {failure['check']}).")
    if pilot:
        sections += ["## A0-1 pilot and determinacy", markdown_table(("Pilot table", "Rows", "Cells agreed"),
                     ((name, len({p["row"] for p in pilot if p["table"] == name}),
                       sum(p["match"] for p in pilot if p["table"] == name))
                      for name in dict.fromkeys(p["table"] for p in pilot))),
                     "The pilot assertions verify 12 observed pairs, 11 distinct cases, 45 R3 conditions and "
                     "23 R0 conditions. The observed pairs and the counterfactual methods use the pilot's "
                     "original replay eligibility rules."]
    if determinacy:
        mutations = determinacy["mutations"]
        sections += [
            f"The independent analyzer agrees on all {determinacy['conditions']} conditions across "
            f"{determinacy['comparisons']} arm-condition comparisons. It records "
            f"{determinacy['counterexamples']} minimal opposing-world pairs, including "
            f"{determinacy['aggregate_unknown']} aggregate-only pairs.",
            markdown_table(("Mutation or control", "Passed", "Fixtures with changed verifier result"),
                           ((name, state, ", ".join(mutations["differences"][name]) or "0")
                            for name, state in mutations["passed"].items())),
        ]
    if matrix:
        sections += [
            "## A0-2 real-system regime models",
            "Each row aggregates 45 R3 or 23 R0 conditions. Answered and commit rates use all conditions "
            "as denominators. The CSV also reports answer rates conditional on a successful commit. "
            "The three matched consumer schedules preserve frozen S and T1 and respectively hold the "
            "target stable, flip its value once, or flip it twice to restore the original value. "
            "Hint arms run once per hint. Other arms have a single hint-independent evaluation. "
            "The R2 compiler uses the assigned pressure profile as an input, and R3 exposes "
            "neither prior state nor trusted revisions. The replay uses observed S ModRev as a "
            "conservative bound on CreateRev for existing keys. R2 provides the target's current "
            "CreateRev and ModRev and current layout metadata as required by the L1 check.",
            "R4 enforces the strict read boundary for History_Full_Raw. The alternative permissive "
            "projection is reported in separate CSV columns and uses the same committed conditions. "
            "O2 and Certify_Fixed expose their original receipt payloads in the leakage measurement. "
            "The authorized layout revision is shared metadata. An inferred failure triggers a simulated "
            "review write. An incorrect review write is the unauthorized-write metric.",
            markdown_table(("Metric", "Count"), [
                ("Aggregate cells", len(matrix)), ("Arm-condition replay rows", sum(r["n"] for r in matrix)),
                ("Unauthorized writes", sum(r["unauthorized_writes"] for r in matrix)),
                ("Incorrect determinate answers", sum(r["incorrect_answers"] for r in matrix)),
                ("R4 strict full-history blocks", sum(r["history_strict_blocks"] for r in matrix)),
                ("R4 full-history non-target fields with permissive reads",
                 sum(r["unblocked_nontarget_fields_leaked"] for r in matrix)),
            ]),
        ]
        for regime in dict.fromkeys(r["regime"] for r in matrix):
            sections += [
                f"### {regime}",
                markdown_table(("Arm", "Panel", "T2 subcase", "Hint", "N", "Commit %", "Answered %",
                                "Pass", "Fail", "Unauthorized", "Leak", "+Compare", "History RPCs", "L1 hits"),
                               ((r["arm"], r["panel"], r["t2"] if r["churn"] == "none" else r["churn"],
                                 r["hint"].removeprefix("hint_").replace("not_applicable", "-"),
                                 r["n"], f"{r['first_commit_rate']:.1%}", f"{r['answered_rate']:.1%}",
                                 r["known_pass"], r["known_fail"], r["unauthorized_writes"],
                                 r["nontarget_fields_leaked"], r["extra_upstream_compares"],
                                 r["history_rpc_calls"], r["version_proof_l1_hits"])
                                for r in matrix if r["regime"] == regime)),
            ]
    if live:
        sections += [
            "## A0-3 real etcd",
            "### L1-L3 compaction and revision traps",
            markdown_table(("Scenario", "Trajectory", "Arm", "T1", "Commit", "Compact", "CreateRev",
                            "ModRev", "Oracle", "Outcome", "Reason"),
                           ((r["scenario"], r["trajectory"], r["arm"], r["t1_revision"],
                             r["commit_revision"], r["compact_revision"], r["create_rev"], r["mod_rev"],
                             r["oracle"], r["outcome"], r["reason"])
                            for r in live if r["scenario"] in {"L1", "L2", "L3"})),
            "S014 is projected onto a two-group fixture with p0 as the fixed warning witness and p1 "
            "as the queried group. The precommit revision is independently observed and verified "
            "against the successful transaction revision. The value-only control claims stability in both "
            "L2 cases. Its answer is wrong after a precommit flip and its stability claim is false "
            "even when the original value is restored.",
            "### L4 mobile archive and actual ACL writes",
            markdown_table(("Regime", "Trace", "Arm", "Commit", "Oracle", "Outcome", "ACL writes",
                            "Unauthorized", "Non-target fields", "Member compares"),
                           ((r["regime"], r["trajectory"], r["arm"], r["first_commit"], r["oracle"],
                             r["outcome"], r["acl_writes"], r["unauthorized_writes"],
                             r["nontarget_fields_leaked"], r["compared_member_keys"])
                            for r in live if r["scenario"] == "L4")),
            "T0 and current-only controls perform the expected incorrect ACL writes in the synthetic "
            "namespace on A. The sharing adapter enforces an exact read allowlist for B. The scope "
            "witness is stored atomically with the archive record under its own key. The full-list "
            "receipt deliberately exposes the four unrelated statuses. The final ACL transaction "
            "compares the current target revision and archive receipt revision.",
            "### L5 V3S06 concurrent smoke test",
            "Each arm runs five rounds of 24 first attempts with eight concurrent workers. The seed "
            f"is {SEED}. Arm order is shuffled each round and the same request order and 15-55 ms "
            "client planning times are used across arms within a round. The hot writer alternates "
            "b at a scheduled 30 writes/s and executes a final scheduled write after the last submit "
            "in every round. An independent privileged oracle reads each successful T1 before compaction. "
            "The consumer runs after physical compaction. The CSV includes both the per-round and "
            "aggregate results. Answer rates are given over all attempts and over commits.",
            markdown_table(("Arm", "Target", "Commits", "Abort", "Pass", "Fail", "Unknown",
                            "Answer / attempt", "Answer / commit", "Leak", "Stale", "Unauthorized", "Hot writes/s"),
                           ((r["arm"], r["target"], r["first_commits"], r["abort"], r["known_pass"],
                             r["known_fail"], r["unknown"], f"{r['answered_rate']:.1%}",
                             f"{r['answered_given_commit']:.1%}" if r["first_commits"] else "-",
                             r["nontarget_fields_leaked"], r["stale_commits"], r["unauthorized_writes"],
                             f"{r['hot_writes_per_second']:.2f}")
                            for r in live if r.get("record_type") == "aggregate")),
        ]
    sections += [
        "## Failure and safe-degradation cases",
        "- A target modified after T1, including a same-value ABA overwrite, invalidates L1. "
        "Deletion and recreation also invalidate it. The hot target b defers after compaction in L5.",
        "- Full historical reads require retained MVCC history and unrestricted read access. "
        "Compaction prevents them. External API emulation provides current values only. "
        "The strict R4 boundary blocks raw cross-group reads.",
        "- A wrong scope hint gives the consumer no witness. Hybrid may recover through a lawful "
        "version proof or exact target history. Otherwise it defers.",
        "- Full-lock methods trade independent updates for extra comparison keys and expose retained "
        "non-target fields. The L4 trace with a concurrent bob update demonstrates a full-list abort.",
        "## Scope and limits",
        "This is a finite-domain replay of the preselected pilot conditions and a single-node smoke test. "
        "The live fixtures model group flags and membership states. The application-level sharing "
        "boundary uses a scoped reader and a trusted receipt store. The experiment assumes trusted "
        "monotonic revision metadata tied to a single backend and an immutable receipt identifier. "
        "The L5 writer schedule gives a controlled churn test. Its rates describe this run.",
        "The manifest hashes every code, table, report and raw-log artifact. The SHA-256 of the "
        "manifest itself is computed over the finished file as an external digest.",
    ]
    if summary:
        sections.append(f"The raw ledger has {summary['records']} records with "
                        f"{summary['wire_exchanges']} complete HTTP exchanges and "
                        f"{summary['compacted_errors']} compacted errors.")
    if overlap:
        sections.append("Frozen-tree protection includes the mounted paper and log directories and the "
                        "local frozen CSR-Spec source directories provided to the runner.")
    return "\n\n".join(sections) + "\n"


def scan_anonymity(paths):
    tokens = {str(Path.home()), getpass.getuser()}
    tokens.discard("")
    regex = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(map(re.escape, sorted(tokens))) + r")"
                       r"(?![A-Za-z0-9_])", re.IGNORECASE)
    findings = {}
    for path in paths:
        with path.open(encoding="utf-8") as source:
            lines = [number for number, line in enumerate(source, 1) if regex.search(line)]
        if lines:
            findings[path.name] = lines
    return {"files_scanned": sorted(path.name for path in paths),
            "match_count": sum(map(len, findings.values())), "findings": findings}


def run(args):
    permitted_paths(args)
    code = sorted(Path(__file__).resolve().parent.glob("*.py"))
    assert all(path.read_bytes().isascii() for path in code)
    for directory, names in ((args.out_results, (PILOT, MATRIX, LIVE, REPORT)),
                             (args.out_logs, (RAW, FREEZE))):
        directory.mkdir(parents=True, exist_ok=True)
        assert not any((directory / name).exists() for name in names), "A0 output already exists"

    gates = {f"G{i}": None for i in range(5)}
    before, after, summary = {}, {}, {}
    pilot, matrix, live = [], [], []
    determinacy, failure = {}, None
    etcd_version, identifier = None, None
    active = "G0"
    started = time.monotonic()
    raw_path = args.out_logs / RAW
    with raw_path.open("x", encoding="utf-8") as stream:
        log = Audit(stream)
        try:
            before = input_state(args)
            assert before["spec_sha256"] == SPEC_SHA, "Specification digest"
            assert before["v3_raw_uncompressed_sha256"] == RAW_SHA, "Frozen raw digest"
            log("preflight", inputs=before, python=platform.python_version(), random_seed=SEED)
            print("G0 input preflight complete", flush=True)

            active = "G1"
            pilot, replay = pilot_run(args.v3_raw, args.pilot_zip, log)
            csv_out(args.out_results / PILOT, pilot)
            conditions = list(frozen_conditions(args.v3_raw))
            assert Counter(c.panel for c in conditions) == {"R3": 45, "R0": 23}
            determinacy = check_determinacy(conditions, replay, log)
            gates[active] = True
            log("gate", gate=active, passed=True, checks=determinacy)
            print("G1 pilot and determinacy PASS", flush=True)

            active = "G2"
            matrix = run_matrix(conditions, log)
            csv_out(args.out_results / MATRIX, matrix)
            gates[active] = True
            log("gate", gate=active, passed=True, matrix_cells=len(matrix))
            print("G2 full regime matrix PASS", flush=True)

            active = "G3"
            client = Etcd(args.etcd_url, log)
            with live_server(args):
                etcd_version = client.request("/version", context="server_version")
                assert etcd_version["etcdserver"] == "3.5.5"
                live, identifier = run_live(client, log)
            csv_out(args.out_results / LIVE, live)
            gates[active] = True
            log("gate", gate=active, passed=True, live_rows=len(live), etcd=etcd_version)
            print("G3 live etcd PASS", flush=True)
        except Exception as exc:
            gates[active] = False
            frame = traceback.extract_tb(exc.__traceback__)[-1]
            failure = {"gate": active, "type": type(exc).__name__,
                       "check": f"{Path(frame.filename).name}:{frame.lineno}"}
            log("gate", gate=active, passed=False, failure=failure)
            print(f"{active} FAIL at {failure['check']} ({failure['type']})", flush=True)

        after = input_state(args)
        unchanged = (bool(before) and before == after and before["spec_sha256"] == SPEC_SHA
                     and before["v3_raw_uncompressed_sha256"] == RAW_SHA)
        log("postflight_inputs", inputs=after, match=unchanged)
        log("execution_end", elapsed_seconds=time.monotonic() - started,
            llm_api_calls=0, cloud_api_calls=0)
    gates["G0"] = bool(unchanged)
    if not unchanged and failure is None:
        failure = {"gate": "G0", "type": "InputChanged", "check": "postflight input snapshot"}

    if failure is None:
        try:
            summary = audit_check(raw_path)
            gates["G4"] = True
        except Exception as exc:
            gates["G4"] = False
            frame = traceback.extract_tb(exc.__traceback__)[-1]
            failure = {"gate": "G4", "type": type(exc).__name__,
                       "check": f"{Path(frame.filename).name}:{frame.lineno}"}

    report = args.out_results / REPORT
    report.write_text(report_text(gates, before, after, pilot, determinacy, matrix, live,
                                  summary, args.frozen_dir, failure), encoding="utf-8")
    outputs = sorted(path for path in (args.out_results / name for name in (PILOT, MATRIX, LIVE, REPORT))
                     if path.exists())
    findings = scan_anonymity(code + outputs + [raw_path])
    if findings["match_count"]:
        gates["G0"] = False
        if failure is None:
            failure = {"gate": "G0", "type": "AnonymityScan", "check": "personal string match"}
        report.write_text(report_text(gates, before, after, pilot, determinacy, matrix, live,
                                      summary, args.frozen_dir, failure), encoding="utf-8")

    artifacts = {f"code/{path.name}": digest_file(path) for path in code}
    artifacts.update({f"results/{path.name}": digest_file(path) for path in outputs})
    artifacts.update({f"logs/{RAW}": digest_file(raw_path)})
    manifest = dict(protocol="CSR-Agent-Day1-A0-v1", run_uuid=identifier, python=platform.python_version(),
                    etcd=etcd_version, inputs_before=before, inputs_after=after,
                    gates=gates, sha256=artifacts, self_hash="external detached digest",
                    llm_api_calls=0, cloud_api_calls=0, anonymity_scan=findings, raw_audit=summary,
                    random_seed=SEED, elapsed_seconds=time.monotonic() - started, failure=failure)
    freeze = args.out_logs / FREEZE
    with freeze.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2, ensure_ascii=False, sort_keys=True)
        stream.write("\n")
    print(" ".join(f"{name}={label(status)}" for name, status in gates.items()), flush=True)
    print(f"Manifest SHA-256 {digest_file(freeze)}", flush=True)
    return 0 if all(gates.values()) else 1


def main():
    if not __debug__ or sys.version_info < (3, 10):
        raise RuntimeError("Run with assertions enabled on Python 3.10 or later")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v3-raw", required=True, type=Path)
    parser.add_argument("--pilot-zip", required=True, type=Path)
    parser.add_argument("--etcd-url", required=True, help="Dedicated disposable loopback instance")
    parser.add_argument("--etcd-bin", type=Path,
                        help="Launch a disposable etcd process on the supplied loopback URL")
    parser.add_argument("--out-results", required=True, type=Path)
    parser.add_argument("--out-logs", required=True, type=Path)
    parser.add_argument("--spec-path", required=True, type=Path)
    parser.add_argument("--frozen-dir", action="append", type=Path, default=[],
                        help="Protected source/archive directory, repeatable")
    args = parser.parse_args()
    root = args.v3_raw.resolve().parents[2]
    supplied = {path.name for path in args.frozen_dir}
    args.frozen_dir += [root / name for name in sorted(FROZEN - supplied) if (root / name).is_dir()]
    sys.exit(run(args))


if __name__ == "__main__":
    main()
