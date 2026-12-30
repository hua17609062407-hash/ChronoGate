"""Finite-domain determinacy for time-indexed facts visible to a consumer."""

from dataclasses import dataclass
from enum import Enum
from itertools import combinations, product

Fact = tuple[str, str]
LAYOUT = "@layout"


class History(Enum):
    MVCC_RETAINED = "MVCC_RETAINED"
    COMPACTED = "COMPACTED"
    EPHEMERAL_EXTERNAL = "EPHEMERAL_EXTERNAL"


@dataclass(frozen=True)
class Contract:
    # Group names are the logical keys in the finite domain. The caller maps
    # them to the protected, single-authority storage keys of each fixture.
    layouts: tuple[tuple[str, ...], ...]

    @property
    def groups(self):
        return sorted({group for layout in self.layouts for group in layout})


@dataclass(frozen=True)
class Query:
    policy: str
    target: str

    def evaluate(self, world):
        if self.policy == "group_passed":
            return self.target in world["T1", LAYOUT] and world["T1", self.target]
        if self.policy == "member_both":
            return world["T1", self.target] and world["T2", self.target]
        raise ValueError(f"Unknown policy {self.policy}")


@dataclass(frozen=True)
class Receipt:
    commitment: str
    has_any_warning: bool | None = None
    facts: tuple[tuple[Fact, object], ...] = ()


@dataclass(frozen=True)
class Evidence:
    history: tuple[tuple[Fact, object], ...] = ()
    proof: tuple[tuple[Fact, object], ...] = ()
    current: tuple[tuple[Fact, object], ...] = ()


@dataclass(frozen=True)
class Result:
    status: str
    answer: bool | None
    compatible_worlds: int
    counterexample: tuple[dict, dict] | None = None
    distance: int | None = None
    missing_facts: tuple[Fact, ...] = ()
    accepted_facts: tuple[tuple[Fact, object], ...] = ()

    def record(self):
        return {
            "status": self.status,
            "answer": self.answer,
            "compatible_worlds": self.compatible_worlds,
            "distance": self.distance,
            "missing_facts": [fact_name(fact) for fact in self.missing_facts],
            "counterexample": (
                [{fact_name(fact): value for fact, value in world.items()}
                 for world in self.counterexample]
                if self.counterexample else None
            ),
            "accepted_facts": [[fact_name(fact), value] for fact, value in self.accepted_facts],
        }


def fact_name(fact):
    time, key = fact
    return f"{key}@{time}"


def analyze(contract, receipt, history, allowed, query, evidence=Evidence(), *, variant=None):
    """Enumerate compatible worlds and certify an answer or ambiguity."""
    supported = {"O0", "O1", "O2", "O3"}
    if receipt.commitment not in supported:
        raise ValueError("Unknown commitment")
    if receipt.commitment != "O3" and receipt.has_any_warning is not None:
        raise ValueError("Warning aggregate requires O3")

    sources = [receipt.facts, evidence.current]
    if history == History.MVCC_RETAINED:
        sources.append(evidence.history)
    if history != History.EPHEMERAL_EXTERNAL:
        sources.append(evidence.proof)

    observations = []
    for source in sources:
        for (when, key), value in source:
            if variant == "D_M2_ignore_layout" and key == LAYOUT:
                continue
            if key != LAYOUT and key not in allowed and variant != "D_M4_ignore_privilege":
                continue
            if variant == "D_M3_confuse_T0_T1" and when == "T0":
                when = "T1"
            observations.append(((when, key), value))
    if variant == "D_N1_reorder_fields":
        observations.reverse()

    domains = {("T1", LAYOUT): contract.layouts}
    if query.policy == "group_passed":
        domains.update({("T1", group): (False, True) for group in contract.groups})
    else:
        domains.update({(when, query.target): (False, True) for when in ("T1", "T2")})
    for fact, _ in observations:
        domains.setdefault(fact, (False, True))

    worlds = {False: [], True: []}
    warning = receipt.has_any_warning
    for values in product(*domains.values()):
        world = dict(zip(domains, values))
        if any(world[fact] != value for fact, value in observations):
            continue
        if warning is not None:
            layout = world["T1", LAYOUT]
            if variant == "D_M1_always_answer" and warning and any(world["T1", g] for g in layout):
                continue
            all_passed = all(world["T1", g] for g in layout)
            if variant == "D_N2_equivalent_boolean_form":
                have_warning = any(not world["T1", g] for g in layout)
            else:
                have_warning = not all_passed
            if have_warning != warning:
                continue
        worlds[query.evaluate(world)].append(world)

    count = len(worlds[False]) + len(worlds[True])
    accepted = tuple(sorted(observations))
    if not count:
        return Result("CONFLICT", None, count, accepted_facts=accepted)
    if not worlds[False] or not worlds[True]:
        return Result("DETERMINED", bool(worlds[True]), count, accepted_facts=accepted)

    best, distance = None, len(domains) + 1
    differences = set()
    for false_world, true_world in product(worlds[False], worlds[True]):
        different = frozenset(fact for fact in domains if false_world[fact] != true_world[fact])
        differences.add(different)
        if len(different) < distance:
            best, distance = (false_world, true_world), len(different)

    # A separating set must intersect the difference of every opposing pair.
    # Enumerating by cardinality also proves minimality over the declared atoms.
    candidates = sorted(set().union(*differences))
    for size in range(1, len(candidates) + 1):
        for chosen in combinations(candidates, size):
            if all(set(chosen) & difference for difference in differences):
                return Result("UNDETERMINED", None, count, best, distance, chosen, accepted)
    raise AssertionError("Opposite answers have no separating fact")


def self_check(log):
    c = Contract((("g", "h"),))
    layout = ((("T1", LAYOUT), c.layouts[0]),)
    warning = Receipt("O3", True, layout)
    policy = Query("group_passed", "g")
    retained = History.MVCC_RETAINED
    ephemeral = History.EPHEMERAL_EXTERNAL
    cases = [
        ("aggregate", c, warning, retained, {"g", "h"}, policy, Evidence(),
         ("UNDETERMINED", None)),
        ("layout_change", Contract((("g", "h"), ("g", "h", "new"))),
         Receipt("O3", True, layout + ((("T1", "h"), True),)), retained,
         {"g", "h", "new"}, policy, Evidence(), ("DETERMINED", False)),
        ("t0_t1", Contract((("g",),)), Receipt("O1", facts=((("T0", "g"), True),)),
         ephemeral, {"g"}, Query("member_both", "g"),
         Evidence(current=((("T2", "g"), True),)), ("UNDETERMINED", None)),
        ("permission", c, warning, retained, {"g"}, policy,
         Evidence(history=((("T1", "h"), True),)), ("UNDETERMINED", None)),
        ("conflict", c, Receipt("O2", facts=((("T1", "g"), True),)), retained,
         {"g"}, policy, Evidence(history=((("T1", "g"), False),)), ("CONFLICT", None)),
        ("positive", c, Receipt("O3", False, layout), retained, {"g"}, policy,
         Evidence(), ("DETERMINED", True)),
        ("temporal_negative", Contract((("g",),)), Receipt("O0"), ephemeral,
         {"g"}, Query("member_both", "g"), Evidence(current=((("T2", "g"), False),)),
         ("DETERMINED", False)),
    ]
    variants = {
        "D_M1_always_answer": "aggregate",
        "D_M2_ignore_layout": "layout_change",
        "D_M3_confuse_T0_T1": "t0_t1",
        "D_M4_ignore_privilege": "permission",
        "D_N1_reorder_fields": None,
        "D_N2_equivalent_boolean_form": None,
    }
    differences = {variant: [] for variant in variants}
    for name, *parts, expected in cases:
        reference = analyze(*parts)
        assert (reference.status, reference.answer) == expected, name
        log("determinacy_control", case=name, variant="reference", result=reference.record())
        for variant in variants:
            result = analyze(*parts, variant=variant)
            if result != reference:
                differences[variant].append(name)
            log("determinacy_control", case=name, variant=variant, result=result.record())
    detected = {variant: expected in differences[variant] if expected else not differences[variant]
                for variant, expected in variants.items()}
    assert all(detected.values()), differences
    return {"passed": detected, "differences": differences}
