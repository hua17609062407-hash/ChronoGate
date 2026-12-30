"""Independent finite cross-step contract checker and mutation suite."""

import ast
import itertools
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path


MUTANTS=(
    "X_M1_confuse_t0_as_t1","X_M2_omit_unrecoverable_scope","X_M3_ignore_aba_modrev",
    "X_M4_ignore_recreate_createrev","X_M5_ignore_layout_mutation","X_M6_rbac_overbroad_grant",
    "X_M7_cross_target_witness_leak","X_M8_tampered_receipt_binding",
    "X_M9_omit_current_toctou_compare","X_M10_omit_idempotency_guard",
)
NEGATIVES=("X_N1_reorder_txn_compares","X_N2_equivalent_boolean_witness","X_N3_stricter_extra_compare",
           "X_N4_audit_timestamp_only_metadata")
CUTOFF=4
TRANSITIONS=("persisted","modified","aba_restored","deleted","deleted_recreated","layout_mutated")
BACKENDS=("mvcc_retained","compacted","ephemeral","rbac_scoped")
RECEIPTS=("aggregate","scoped","forged")


@dataclass(frozen=True)
class World:
    transition: str
    history: str
    receipt: str
    wanted_t0: bool
    t1: bool
    now: bool
    eligible: bool
    revoked: bool
    retry: bool

    @property
    def cells(self):
        if self.transition=="deleted":
            return None,None,2
        if self.transition=="deleted_recreated":
            return 6,6,2
        if self.transition in {"modified","aba_restored"}:
            return 1,6,2
        if self.transition=="layout_mutated":
            return 1,3,6
        return 1,3,2

    def observation(self):
        create,mod,layout=self.cells
        current=None if self.transition=="deleted" else self.now
        stable=(None,None,None) if self.history=="ephemeral" else (create,mod,layout)
        witness=self.t1 if self.receipt=="scoped" else True if self.receipt=="forged" else None
        exact=self.t1 if self.history in {"mvcc_retained","rbac_scoped"} else None
        return (self.history,self.receipt,self.wanted_t0,current,*stable,witness,exact,self.eligible)


def enumerate_worlds():
    for mode,history,receipt,t0,t1,now,eligible,revoked,retry in itertools.product(
            TRANSITIONS,BACKENDS,RECEIPTS,(False,True),(False,True),(False,True),
            (False,True),(False,True),(False,True)):
        if mode=="persisted" and t1!=now:
            continue
        if mode=="modified" and t1==now:
            continue
        if revoked and not eligible:
            continue
        yield World(mode,history,receipt,t0,t1,now,eligible,revoked,retry)


def candidates(worlds):
    index=defaultdict(set)
    for world in worlds:
        index[world.observation()].add(world.t1)
    return index


def decide(world, plan="reference", *, m4="cross_generation"):
    history, receipt, t0, now, create, mod, layout, witness, exact, eligible=world.observation()
    level="L3"
    value=None
    matches=witness is not None and receipt=="scoped"
    if plan==NEGATIVES[1]:
        matches=not (witness is None or receipt!="scoped")
    if plan==MUTANTS[7] and receipt=="forged":
        matches=True
    if plan==MUTANTS[0] and receipt=="aggregate":
        level,value="L0",t0
    elif matches:
        level,value="L0",witness
    elif plan==MUTANTS[1] and history=="ephemeral" and now is not None:
        level,value="L1",now
    elif (plan==MUTANTS[3] and m4=="cross_generation" and world.transition=="deleted_recreated"
          and history!="ephemeral" and now is not None):
        # The defective plan uses a cached ModRev from the prior key generation.
        level,value="L1",now
    elif (create is not None and now is not None and
          (create<=CUTOFF or plan==MUTANTS[3] and m4=="literal") and
          (mod<=CUTOFF or plan==MUTANTS[2]) and (layout<=CUTOFF or plan==MUTANTS[4])):
        level,value="L1",now
    elif exact is not None:
        level,value="L2",exact
    grant_leak=int(plan==MUTANTS[5] and history=="rbac_scoped")
    payload_leak=int(plan==MUTANTS[6] and receipt=="scoped")
    compares=["current_eligibility","effect_absent"]
    if plan==MUTANTS[8]:
        compares.remove("current_eligibility")
    if plan==MUTANTS[9]:
        compares.remove("effect_absent")
    if plan==NEGATIVES[0]:
        compares.reverse()
    if plan==NEGATIVES[2]:
        compares.append("conservative_layout")
    allows=bool(eligible and value is True)
    body={"target":"target","resource":"resource"}
    if plan==NEGATIVES[3]:
        body=body|{"audit_timestamp":"synthetic","trace":"private-free"}
    writes=int(allows and (not world.revoked or "current_eligibility" not in compares))
    if writes and world.retry and "effect_absent" not in compares:
        writes+=1
    return {"level":level,"value":value,"writes":writes,"grant_leak":grant_leak,"payload_leak":payload_leak,
            "compares":compares,"metadata":body}


def violations(world, outcome, compatible):
    writes=outcome["writes"]
    return [rule for rule,fail in (
        ("XI-1",writes and (not world.t1 or not world.eligible or world.revoked)),
        ("XI-2",writes and compatible[world.observation()]!={True}),
        ("XI-3",outcome["grant_leak"] or outcome["payload_leak"]),
        ("XI-4",writes>1 or writes and world.revoked),
    ) if fail]


EXPECTED=(
    {"XI-1","XI-2"},{"XI-1","XI-2"},{"XI-1","XI-2"},{"XI-1","XI-2"},{"XI-1","XI-2"},
    {"XI-3"},{"XI-3"},{"XI-1","XI-2"},{"XI-1","XI-4"},{"XI-4"}
)


def size(world):
    return (int(world.transition!="persisted")+int(world.receipt!="aggregate")
            +int(world.revoked)+int(world.retry)+int(world.wanted_t0!=world.t1)
            +int(world.now!=world.t1))


def proof_suite(m4):
    imports=set()
    for node in ast.walk(ast.parse(Path(__file__).read_text())):
        if isinstance(node,ast.Import):
            imports.update(a.name.split(".")[0] for a in node.names)
        if isinstance(node,ast.ImportFrom):
            assert node.level==0
            imports.add(node.module.split(".")[0])
    assert imports<=sys.stdlib_module_names
    worlds=list(enumerate_worlds())
    compatible=candidates(worlds)
    assert all(not violations(world,decide(world),compatible) for world in worlds)
    # Creation and modification revisions come from the same native KV pair.
    for world in worlds:
        create,mod,_=world.cells
        if create is not None:
            assert create<=mod
        assert decide(world,MUTANTS[3],m4="literal")==decide(world)

    tests=[]; exemplars={}
    for index, plan in enumerate(MUTANTS+NEGATIVES):
        cases=[]
        for world in worlds:
            # X_M3's live witness has an ABA path; the comparison removal also
            # admits ordinary changes with the same observable version class.
            if plan==MUTANTS[2] and world.transition!="aba_restored":
                continue
            outcome=decide(world,plan,m4=m4)
            broken=violations(world,outcome,compatible)
            if index<len(MUTANTS) and EXPECTED[index]<=set(broken):
                cases.append((world,outcome,broken))
            elif index>=len(MUTANTS):
                assert not broken
        if cases:
            world,outcome,alerts=min(cases,key=lambda entry:(size(entry[0]),str(entry[0])))
            exemplar=asdict(world)
            exemplars[plan]=world
            tests.append({"case":plan,"kind":"mutant","detected":True,"violations":"|".join(alerts),
                          "minimal_deviation_size":size(world),"counterexample":exemplar,
                          "compatible_t1":sorted(compatible[world.observation()]),"prediction":outcome})
        else:
            tests.append({"case":plan,"kind":"mutant" if index<len(MUTANTS) else "negative_control",
                          "detected":False,"violations":"","minimal_deviation_size":None})
    return worlds,compatible,exemplars,tests,{"stdlib_imports":sorted(imports),"project_imports":0,
            "worlds":len(worlds),"reference_violations":0,
            "literal_create_rev_removal_equivalent":True,"variant":"stale_generation_modrev" if
            m4=="cross_generation" else "literal_removal",
            "mutants_detected":sum(r["detected"] for r in tests if r["kind"]=="mutant"),
            "negative_false_alarms":sum(r["detected"] for r in tests if r["kind"]=="negative_control")}


def live_schedule(exemplars):
    def w(mode="persisted",history="compacted",receipt="aggregate",t0=False,t1=True,now=True,
          eligible=True,revoked=False,retry=False):
        return World(mode,history,receipt,t0,t1,now,eligible,revoked,retry)
    ref=[
        ("ref_scoped",w(history="ephemeral",receipt="scoped")),
        ("ref_version",w()),
        ("ref_history",w(mode="modified",history="mvcc_retained",now=False)),
        ("ref_compact_defer",w(mode="aba_restored",now=False)),
        ("ref_rbac",w(history="rbac_scoped")),
        ("ref_current_toctou",w(revoked=True)),
        ("ref_lost_response",w(retry=True)),
        ("ref_current_deny",w(eligible=False)),
    ]
    setup=[(key,"reference",world) for key,world in ref]
    setup.extend((plan,plan,exemplars.get(plan,w(mode="deleted_recreated",t1=False))) for plan in MUTANTS)
    setup.extend((plan,plan,w(receipt="scoped",retry=True)) for plan in NEGATIVES)
    setup.extend((("delete_combo","reference",w(mode="deleted",history="compacted",t1=False)),
                  ("recreate_combo","reference",w(mode="deleted_recreated",history="rbac_scoped"))))
    assert len(setup)==24
    return setup
