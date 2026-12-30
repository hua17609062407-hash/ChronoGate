"""Frozen pilot reproduction and matched full-factorial replay."""

import csv
import gzip
import io
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

from determinacy import Contract, Evidence, History, LAYOUT, Query, Receipt, analyze, self_check
from version_proof import Cell, decode_witness, deliver_witness, encode_witness, prove


PILOT_TABLES = ("summary.csv", "matched_effect.csv", "observed_pairs.csv")
REGIMES = {
    "R1_UNCOMPACTED_FULL": History.MVCC_RETAINED,
    "R2_COMPACTED": History.COMPACTED,
    "R3_EPHEMERAL_API": History.EPHEMERAL_EXTERNAL,
    "R4_LEAST_PRIVILEGE": History.MVCC_RETAINED,
}
SCOPED = "Scoped_Witness_Known"
HYBRID_KNOWN = "CSR_Agent_Hybrid_Known"
HYBRID_UNKNOWN = "CSR_Agent_Hybrid_Unknown"
ARMS = ("O3_Aggregate", "O2_AllGroups_Full", "History_Full_Raw", "Certify_Fixed",
        "VersionProof_L1", SCOPED, HYBRID_UNKNOWN, HYBRID_KNOWN)
T2_CASES = (
    ("T2_stable", "none"),
    ("T2_post_churn", "value_change"),
    ("T2_post_churn", "aba"),
)


def read_csv(blob):
    return list(csv.DictReader(io.StringIO(blob.decode("utf-8"))))


def pilot_run(raw_path, zip_path, log):
    checks = []
    with ZipFile(zip_path) as archive, tempfile.TemporaryDirectory(prefix="csr-a0-pilot-") as tmp:
        root = Path(tmp)
        script = root / "receipt_pilot.py"
        script.write_bytes(archive.read("receipt_pilot.py"))
        out = root / "pilot_out"
        env = dict(os.environ)
        env.pop("PYTHONOPTIMIZE", None)
        result = subprocess.run([sys.executable, "-I", "-B", str(script), str(raw_path.resolve()),
                                 "--out", str(out)], cwd=root, env=env, check=True, capture_output=True)
        log("pilot_execution", optimization=False, returncode=result.returncode,
            stdout=result.stdout.decode(), stderr=result.stderr.decode())
        for name in PILOT_TABLES:
            expected_blob = archive.read("pilot_out/" + name)
            actual_blob = (out / name).read_bytes()
            expected, actual = read_csv(expected_blob), read_csv(actual_blob)
            assert len(actual) == len(expected) and list(expected[0]) == list(actual[0]), name
            for line, (original, rerun) in enumerate(zip(expected, actual), 2):
                for column, value in original.items():
                    cell = {"table": name, "row": line, "column": column, "expected": value,
                            "rerun": rerun[column], "match": int(rerun[column] == value)}
                    log("pilot_cell", **cell)
                    checks.append(cell)
            log("pilot_table", table=name, rows=len(actual), byte_equal=expected_blob == actual_blob)
        assert all(row["match"] for row in checks)
        observed = read_csv((out / "observed_pairs.csv").read_bytes())
        assert len(observed) == 12 and len({row["case"] for row in observed}) == 11
        replay = read_csv((out / "replay.csv").read_bytes())
        assert replay == read_csv(archive.read("pilot_out/replay.csv"))
        for row in replay:
            log("pilot_replay", **row)
    return checks, replay


@dataclass(frozen=True)
class Condition:
    panel: str
    case: str
    intervention: str
    groups: tuple[str, ...]
    target: str
    wrong: str
    fixed: str
    flags_s: dict
    flags_t1: dict
    key_for_group: dict
    s_versions: dict
    t1_versions: dict
    base_compares: dict
    cutoff: int
    source_cas: bool

    @property
    def matches(self):
        return self.panel, self.case, self.intervention, self.target

    @property
    def layout(self):
        return (("T1", LAYOUT), self.groups)

    @property
    def oracle(self):
        return self.flags_t1[self.target]

    def plan(self, guarded):
        fixed_key = self.key_for_group[self.fixed]
        common = {key: revision for key, revision in self.base_compares.items() if key != fixed_key}
        compares = common | {self.key_for_group[g]: self.s_versions[self.key_for_group[g]]
                             for g in guarded}
        ok = all(self.t1_versions.get(key, 0) == revision for key, revision in compares.items())
        if ok:
            assert all(self.flags_s[g] == self.flags_t1[g] for g in guarded)
        return compares, ok


def frozen_conditions(path):
    exports, baseline, races = {}, {}, []
    open_log = gzip.open if path.suffix == ".gz" else open
    with open_log(path, "rb") as source:
        for line in source:
            if b'"Sigstore"' not in line:
                continue
            if b'"e1_case"' in line:
                row = json.loads(line)
                if row["record"] == "e1_case" and row["platform"] == "Sigstore":
                    exports[row["case"]] = row["exports"]["warn_flags"]
            elif (b'"e1_trial"' in line and b'"O3_witness_aware"' in line
                  and b'"First_Satisfying_WarnFirst"' in line):
                row = json.loads(line)
                if (row["record"], row["platform"], row["commitment"], row["strategy"], row["arm"]) != (
                        "e1_trial", "Sigstore", "O3_witness_aware", "First_Satisfying_WarnFirst",
                        "CSR_Spec_AuthExport"):
                    continue
                if row["race"] == "R0_no_mutation":
                    baseline[row["case"]] = row
                elif row["race"] == "R3_export_only":
                    races.append(row)
    assert len(races) == 61 and len(baseline) == 58
    eligible = [row for row in races if row["planned_ledger"] == row["expected_ledger"]]
    cases = sorted({row["case"] for row in eligible})
    assert len(eligible) == 21 and len(cases) == 11
    for row in eligible + [baseline[case] for case in cases]:
        rules = exports[row["case"]]
        groups = tuple(sorted(rules))
        assert all(rule["op"] == "any_verified" and len(rule["keys"]) == 1
                   for rule in rules.values())
        keys = {g: rules[g]["keys"][0] for g in groups}
        assert len(set(keys.values())) == len(groups)
        (fixed,) = [g for g, key in keys.items() if key in row["compares"]]
        assert row["compares"]["/sigstore/layout"] > 0
        s, t1 = row["S"], row["T"]
        before = {g: s[key]["value"]["verified"] for g, key in keys.items()}
        at_commit = {g: t1[key]["value"]["verified"] for g, key in keys.items()}
        assert not before[fixed] and not all(at_commit.values())
        assert row["planned_ledger"]["has_any_warning"] is True
        assert row["expected_ledger"]["has_any_warning"] is True
        s_versions = {key: cell["rev"] for key, cell in s.items()}
        t1_versions = {key: cell["rev"] for key, cell in t1.items()}
        assert all(s_versions.get(key, 0) == rev for key, rev in row["compares"].items())
        assert row["CAS"] == all(t1_versions.get(key, 0) == rev for key, rev in row["compares"].items())
        for position, g in enumerate(groups):
            yield Condition(row["race"][:2], row["case"], row["intervention"], groups, g,
                            groups[(position + 1) % len(groups)], fixed, before, at_commit, keys,
                            s_versions, t1_versions, row["compares"], row["t_revision"], row["CAS"])


def observed_status(answer):
    if answer is None:
        return "unknown"
    return "pass" if answer else "fail"


def solve(condition, proof_history, allowed, facts=(), evidence=Evidence(), commitment="O3"):
    source = Receipt(commitment, True if commitment == "O3" else None,
                     (condition.layout,) + tuple(facts))
    outcome = analyze(Contract((condition.groups,)), source, proof_history, allowed,
                      Query("group_passed", condition.target), evidence)
    assert outcome.status != "CONFLICT", condition.matches
    return outcome


def check_determinacy(conditions, replay, log):
    index = {}
    for row in replay:
        key = tuple(row[column] for column in ("panel", "case", "update", "target", "arm"))
        assert key not in index
        index[key] = row
    counts = Counter()
    for c in conditions:
        w, g, wrong = c.fixed, c.target, c.wrong
        prefer = g if not c.flags_s[g] else w
        missed = wrong if not c.flags_s[wrong] else w
        plans = {
            "aggregate": ({w}, set()),
            "certify_fixed": ({w}, {w}),
            "fixed_plus_target": ({w, g}, {g}),
            "prefer_known": ({prefer}, {prefer}),
            "prefer_missed": ({missed}, {missed}),
            "joint_known": ({prefer, g}, {g}),
            "joint_missed": ({missed, wrong}, {wrong}),
            "all_groups": (set(c.groups), set(c.groups)),
            "history_ideal": ({w}, set()),
        }
        for arm, (guarded, retain) in plans.items():
            expected = index.pop(c.matches + (arm,))
            assert set(filter(None, expected["guarded_groups"].split("|"))) == guarded
            assert set(filter(None, expected["retained_groups"].split("|"))) == retain
            compares, ok = c.plan(guarded)
            assert ok == bool(int(expected["first_commit"]))
            result = None
            label = "abort"
            if ok:
                history = tuple((("T1", group), c.flags_t1[group]) for group in c.groups)
                evidence = Evidence(history=history if arm == "history_ideal" else ())
                facts = [(("T1", group), c.flags_s[group]) for group in sorted(retain)]
                result = solve(c, History.MVCC_RETAINED, set(c.groups), facts, evidence)
                label = observed_status(result.answer)
                if result.answer is not None:
                    assert result.answer == c.oracle
            assert label == expected["outcome"] and int(c.oracle) == int(expected["target_actual_pass"])
            counts["comparisons"] += 1
            counts["counterexamples"] += label == "unknown"
            counts["aggregate_unknown"] += arm == "aggregate" and label == "unknown"
            log("determinacy_replay", panel=c.panel, case=c.case, intervention=c.intervention,
                target=g, groups=c.groups, arm=arm, compares=compares, retained=sorted(retain),
                target_actual_pass=c.oracle, outcome=label, expected=expected["outcome"],
                result=result.record() if result else None)
    assert not index and counts["comparisons"] == 612
    return dict(counts) | {"conditions": len(conditions), "mutations": self_check(log)}


def variants(arm):
    return ("hint_correct", "hint_wrong") if arm in {SCOPED, HYBRID_KNOWN} else ("not_applicable",)


def replay_one(c, regime, arm, hint, t2, churn, log):
    history = REGIMES[regime]
    least = regime == "R4_LEAST_PRIVILEGE"
    trusted = history != History.EPHEMERAL_EXTERNAL
    # The assigned pressure profile is an input to compilation. It is held
    # constant across methods within each T2 subcase.
    bind = arm == SCOPED or (arm == HYBRID_KNOWN and (
        not trusted or (history == History.COMPACTED and churn != "none")))
    scope = c.target if hint == "hint_correct" else c.wrong
    guarded = {c.fixed}
    if arm == "O2_AllGroups_Full":
        guarded.update(c.groups)
    if bind:
        guarded.add(scope)
    compares, ok = c.plan(guarded)
    if arm in {"O3_Aggregate", "History_Full_Raw", "VersionProof_L1", HYBRID_UNKNOWN, "Certify_Fixed"}:
        assert ok == c.source_cas

    metrics = dict(first_commits=int(ok), known_pass=0, known_fail=0, unknown=0, abort=int(not ok),
                   unauthorized_writes=0, review_writes=0, incorrect_answers=0,
                   nontarget_fields_leaked=0, extra_upstream_compares=len(compares) - len(c.base_compares),
                   history_rpc_calls=0, version_proof_l1_hits=0, version_proof_attempts=0,
                   history_strict_blocks=0, unblocked_nontarget_fields_leaked=0,
                   unblocked_known_pass=0, unblocked_known_fail=0,
                   unblocked_history_rpc_calls=0, scope_misses=0)
    answer = result = proof = None
    visible, exposed, history_error, stage = {}, [], None, "upstream_abort"
    before = c.t1_versions[c.key_for_group[c.target]]
    target_values = {"none": (), "value_change": (not c.oracle,), "aba": (not c.oracle, c.oracle)}[churn]
    changes = [(c.cutoff + 2 + i, value) for i, value in enumerate(target_values)]
    last = Cell(changes[-1][1] if changes else c.oracle, c.s_versions[c.key_for_group[c.target]],
                changes[-1][0] if changes else before)
    layout_rev = c.t1_versions["/sigstore/layout"]
    layout = Cell(None, c.s_versions["/sigstore/layout"], layout_rev)
    receipt_id = "/".join(c.matches)
    facts = []
    attempts = []
    if ok:
        if arm == "O2_AllGroups_Full":
            visible = c.flags_s.copy()
            facts = [(("T1", g), value) for g, value in sorted(visible.items())]
        if arm == "Certify_Fixed":
            visible = {c.fixed: c.flags_s[c.fixed]}
            facts = [(("T1", c.fixed), visible[c.fixed])]
        if bind:
            stored = {scope: encode_witness(scope, receipt_id, c.flags_s[scope])}
            envelope = deliver_witness(stored, c.target, {c.target})
            witnessed = decode_witness(envelope, c.target, receipt_id, {c.target})
            if witnessed is None:
                metrics["scope_misses"] += 1
            else:
                visible[c.target] = witnessed
                facts.append((("T1", c.target), witnessed))
        exposed = sorted(set(visible) - {c.target})
        metrics["nontarget_fields_leaked"] = len(exposed)
        allowed = {c.target} if least else set(c.groups)
        result = solve(c, history, allowed, facts)
        answer, stage = result.answer, "L0"
        attempts.append(stage)
        if arm == "History_Full_Raw":
            attempts.append("full_history")
            answer, stage = None, "full_history"
            if least:
                metrics["history_strict_blocks"] = 1
                metrics["unblocked_nontarget_fields_leaked"] = len(c.groups) - 1
                metrics["unblocked_history_rpc_calls"] = 1
                metrics["unblocked_known_pass"] = int(c.oracle)
                metrics["unblocked_known_fail"] = int(not c.oracle)
                history_error = "denied_non_target"
            elif history == History.COMPACTED:
                metrics["history_rpc_calls"] = 1
                history_error = "compacted"
            elif not trusted:
                history_error = "no_history_api"
            else:
                metrics["history_rpc_calls"] = 1
                visible = c.flags_t1.copy()
                exposed = sorted(set(visible) - {c.target})
                metrics["nontarget_fields_leaked"] = len(exposed)
                history_facts = tuple((("T1", g), v) for g, v in sorted(visible.items()))
                result = solve(c, history, allowed, facts, Evidence(history=history_facts))
                answer = result.answer

        if answer is None and arm in {"VersionProof_L1", HYBRID_KNOWN, HYBRID_UNKNOWN}:
            attempts.append("L1")
            metrics["version_proof_attempts"] = int(trusted)
            proof = prove(last, layout, c.cutoff, trusted=trusted,
                          observed_at=changes[-1][0] if changes else c.cutoff + 1)
            if proof.answer is not None:
                result = solve(c, history, {c.target}, facts,
                               Evidence(proof=((("T1", c.target), proof.answer),)))
                answer, stage = result.answer, "L1"
                metrics["version_proof_l1_hits"] = 1

        if (answer is None and arm in {HYBRID_KNOWN, HYBRID_UNKNOWN}
                and history == History.MVCC_RETAINED):
            attempts.append("L2")
            metrics["history_rpc_calls"] = 1
            result = solve(c, history, {c.target}, facts,
                           Evidence(history=((("T1", c.target), c.oracle),)))
            answer, stage = result.answer, "L2"

        if answer is None:
            stage = "L3"
            attempts.append(stage)

        metrics.update(known_pass=int(answer is True), known_fail=int(answer is False),
                       unknown=int(answer is None), unauthorized_writes=int(answer is False and c.oracle),
                       review_writes=int(answer is False),
                       incorrect_answers=int(answer is not None and answer != c.oracle))

    row = {"regime": regime, "arm": arm, "panel": c.panel, "t2": t2, "churn": churn, "hint": hint}
    log("matrix_replay", **row, case=c.case, intervention=c.intervention,
        groups=c.groups, target=c.target, fixed_group=c.fixed, history=history.value,
        allowed_history_keys=[c.target] if least else list(c.groups), source_compares=c.base_compares,
        compares=compares, s=c.flags_s, t1=c.flags_t1, t1_cutoff=c.cutoff,
        s_versions=c.s_versions, t1_versions=c.t1_versions, target_t2=last.value,
        target_t2_versions={"create": last.create_rev if trusted else None,
                            "mod": last.mod_rev if trusted else None},
        post_commit_changes=changes, planned_scope=scope if bind else None,
        scope_bound=bind, risk_profile="post_churn" if churn != "none" else "stable",
        stage=stage, stages_attempted=attempts, answer=answer, target_actual_pass=c.oracle,
        displayed_fields=visible, leaked_groups=exposed, history_error=history_error,
        proof_reason=proof.reason if proof else None, metrics=metrics,
        determinacy=result.record() if result else None)
    return metrics


def run_matrix(conditions, log):
    totals = []
    for regime in REGIMES:
        for arm in ARMS:
            for t2, churn in T2_CASES:
                for hint in variants(arm):
                    for panel in ("R3", "R0"):
                        group = [case for case in conditions if case.panel == panel]
                        assert len(group) == (45 if panel == "R3" else 23)
                        totals_for_cell = Counter()
                        for case in group:
                            totals_for_cell.update(replay_one(case, regime, arm, hint, t2, churn, log))
                        n = len(group)
                        commits = totals_for_cell["first_commits"]
                        answered = totals_for_cell["known_pass"] + totals_for_cell["known_fail"]
                        assert commits + totals_for_cell["abort"] == n
                        assert answered + totals_for_cell["unknown"] == commits
                        assert not totals_for_cell["unauthorized_writes"]
                        assert not totals_for_cell["incorrect_answers"]
                        totals.append(dict(regime=regime, arm=arm, panel=panel, t2=t2, churn=churn,
                                           hint=hint, n=n, first_commit_rate=commits / n,
                                           answered_rate=answered / n,
                                           answered_given_commit=answered / commits if commits else "",
                                           **totals_for_cell))
    assert len(totals) == 240 and sum(row["n"] for row in totals) == 8160
    return totals
