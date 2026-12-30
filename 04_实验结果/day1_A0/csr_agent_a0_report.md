# CSR-Agent Day 1 A0

The experiment uses the frozen Sigstore conditions and an isolated local etcd v3.5.5 instance. The experiment runtime uses Python's standard library and makes zero LLM or cloud API calls.

## Gates

| Gate | Status | Check |
| --- | --- | --- |
| G0 | PASS | Input hashes, frozen directories, local execution, anonymity scan |
| G1 | PASS | Unmodified pilot reproduction, finite-domain agreement and mutation controls |
| G2 | PASS | Full factorial replay and zero unauthorized writes |
| G3 | PASS | Real etcd L1-L5 assertions |
| G4 | PASS | Complete raw record, wire pairs and artifact manifest |

Specification SHA-256 `de4bf067e3030cf918e8e9ec90bd3d3ce0952001ec075e017336db8d6b372b6c`. Frozen raw uncompressed SHA-256 `184e1ab6d8eb9c08a3ac47740c33ebb805fb96dfc2da8b0f95750d05a767a7f2`. Pilot ZIP SHA-256 `aab99afc101155de279b99a137da5fc8f64e66ce59c7a472b8b72bc5f3e3c76b`. Input and directory snapshots identical before and after the run: True.

## A0-1 pilot and determinacy

| Pilot table | Rows | Cells agreed |
| --- | --- | --- |
| summary.csv | 18 | 162 |
| matched_effect.csv | 6 | 24 |
| observed_pairs.csv | 12 | 168 |

The pilot assertions verify 12 observed pairs, 11 distinct cases, 45 R3 conditions and 23 R0 conditions. The observed pairs and the counterfactual methods use the pilot's original replay eligibility rules.

The independent analyzer agrees on all 68 conditions across 612 arm-condition comparisons. It records 169 minimal opposing-world pairs, including 49 aggregate-only pairs.

| Mutation or control | Passed | Fixtures with changed verifier result |
| --- | --- | --- |
| D_M1_always_answer | True | aggregate, layout_change, permission |
| D_M2_ignore_layout | True | aggregate, layout_change, permission, positive |
| D_M3_confuse_T0_T1 | True | t0_t1 |
| D_M4_ignore_privilege | True | permission |
| D_N1_reorder_fields | True | 0 |
| D_N2_equivalent_boolean_form | True | 0 |

## A0-2 real-system regime models

Each row aggregates 45 R3 or 23 R0 conditions. Answered and commit rates use all conditions as denominators. The CSV also reports answer rates conditional on a successful commit. The three matched consumer schedules preserve frozen S and T1 and respectively hold the target stable, flip its value once, or flip it twice to restore the original value. Hint arms run once per hint. Other arms have a single hint-independent evaluation. The R2 compiler uses the assigned pressure profile as an input, and R3 exposes neither prior state nor trusted revisions. The replay uses observed S ModRev as a conservative bound on CreateRev for existing keys. R2 provides the target's current CreateRev and ModRev and current layout metadata as required by the L1 check.

R4 enforces the strict read boundary for History_Full_Raw. The alternative permissive projection is reported in separate CSV columns and uses the same committed conditions. O2 and Certify_Fixed expose their original receipt payloads in the leakage measurement. The authorized layout revision is shared metadata. An inferred failure triggers a simulated review write. An incorrect review write is the unauthorized-write metric.

| Metric | Count |
| --- | --- |
| Aggregate cells | 240 |
| Arm-condition replay rows | 8160 |
| Unauthorized writes | 0 |
| Incorrect determinate answers | 0 |
| R4 strict full-history blocks | 147 |
| R4 full-history non-target fields with permissive reads | 174 |

### R1_UNCOMPACTED_FULL

| Arm | Panel | T2 subcase | Hint | N | Commit % | Answered % | Pass | Fail | Unauthorized | Leak | +Compare | History RPCs | L1 hits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| O3_Aggregate | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O2_AllGroups_Full | R3 | T2_stable | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | value_change | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | value_change | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | aba | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | aba | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| History_Full_Raw | R3 | T2_stable | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 32 | 0 | 26 | 0 |
| History_Full_Raw | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 0 | 23 | 0 |
| History_Full_Raw | R3 | value_change | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 32 | 0 | 26 | 0 |
| History_Full_Raw | R0 | value_change | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 0 | 23 | 0 |
| History_Full_Raw | R3 | aba | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 32 | 0 | 26 | 0 |
| History_Full_Raw | R0 | aba | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 0 | 23 | 0 |
| Certify_Fixed | R3 | T2_stable | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | T2_stable | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | value_change | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | value_change | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | aba | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | aba | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | T2_stable | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| VersionProof_L1 | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| VersionProof_L1 | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | T2_stable | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Unknown | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Unknown | R3 | value_change | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | value_change | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | aba | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | aba | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | correct | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | wrong | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | wrong | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Known | R3 | value_change | correct | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | value_change | wrong | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | wrong | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | correct | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | wrong | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | wrong | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |

### R2_COMPACTED

| Arm | Panel | T2 subcase | Hint | N | Commit % | Answered % | Pass | Fail | Unauthorized | Leak | +Compare | History RPCs | L1 hits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| O3_Aggregate | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O2_AllGroups_Full | R3 | T2_stable | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | value_change | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | value_change | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | aba | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | aba | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| History_Full_Raw | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 26 | 0 |
| History_Full_Raw | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 23 | 0 |
| History_Full_Raw | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 26 | 0 |
| History_Full_Raw | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 23 | 0 |
| History_Full_Raw | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 26 | 0 |
| History_Full_Raw | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 23 | 0 |
| Certify_Fixed | R3 | T2_stable | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | T2_stable | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | value_change | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | value_change | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | aba | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | aba | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | T2_stable | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| VersionProof_L1 | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| VersionProof_L1 | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | T2_stable | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Unknown | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Unknown | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | correct | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | wrong | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | wrong | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Known | R3 | value_change | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | value_change | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |

### R3_EPHEMERAL_API

| Arm | Panel | T2 subcase | Hint | N | Commit % | Answered % | Pass | Fail | Unauthorized | Leak | +Compare | History RPCs | L1 hits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| O3_Aggregate | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O2_AllGroups_Full | R3 | T2_stable | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | value_change | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | value_change | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | aba | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | aba | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| History_Full_Raw | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Certify_Fixed | R3 | T2_stable | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | T2_stable | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | value_change | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | value_change | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | aba | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | aba | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | value_change | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | value_change | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |

### R4_LEAST_PRIVILEGE

| Arm | Panel | T2 subcase | Hint | N | Commit % | Answered % | Pass | Fail | Unauthorized | Leak | +Compare | History RPCs | L1 hits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| O3_Aggregate | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O3_Aggregate | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| O2_AllGroups_Full | R3 | T2_stable | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | value_change | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | value_change | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| O2_AllGroups_Full | R3 | aba | - | 45 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| O2_AllGroups_Full | R0 | aba | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 26 | 26 | 0 | 0 |
| History_Full_Raw | R3 | T2_stable | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R0 | T2_stable | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| History_Full_Raw | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Certify_Fixed | R3 | T2_stable | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | T2_stable | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | value_change | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | value_change | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| Certify_Fixed | R3 | aba | - | 45 | 57.8% | 26.7% | 0 | 12 | 0 | 14 | 0 | 0 | 0 |
| Certify_Fixed | R0 | aba | - | 23 | 100.0% | 47.8% | 0 | 11 | 0 | 12 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | T2_stable | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| VersionProof_L1 | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| VersionProof_L1 | R3 | value_change | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | value_change | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R3 | aba | - | 45 | 57.8% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| VersionProof_L1 | R0 | aba | - | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | T2_stable | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | T2_stable | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | value_change | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | value_change | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | correct | 45 | 31.1% | 31.1% | 0 | 14 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 12 | 0 | 0 |
| Scoped_Witness_Known | R3 | aba | wrong | 45 | 31.1% | 0.0% | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| Scoped_Witness_Known | R0 | aba | wrong | 23 | 100.0% | 0.0% | 0 | 0 | 0 | 0 | 12 | 0 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | T2_stable | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Unknown | R0 | T2_stable | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Unknown | R3 | value_change | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | value_change | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Unknown | R3 | aba | - | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Unknown | R0 | aba | - | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | correct | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Known | R3 | T2_stable | wrong | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 0 | 26 |
| CSR_Agent_Hybrid_Known | R0 | T2_stable | wrong | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 0 | 23 |
| CSR_Agent_Hybrid_Known | R3 | value_change | correct | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | value_change | wrong | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | value_change | wrong | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | correct | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | correct | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |
| CSR_Agent_Hybrid_Known | R3 | aba | wrong | 45 | 57.8% | 57.8% | 10 | 16 | 0 | 0 | 0 | 26 | 0 |
| CSR_Agent_Hybrid_Known | R0 | aba | wrong | 23 | 100.0% | 100.0% | 2 | 21 | 0 | 0 | 0 | 23 | 0 |

## A0-3 real etcd

### L1-L3 compaction and revision traps

| Scenario | Trajectory | Arm | T1 | Commit | Compact | CreateRev | ModRev | Oracle | Outcome | Reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| L1 | stable_fail | VersionProof_L1 | 2 | 3 | 4 | 2 | 2 | FAIL | FAIL | target_and_layout_unchanged |
| L1 | stable_fail | History_Full_Raw | 2 | 3 | 4 | 2 | 2 | FAIL | UNKNOWN | etcdserver: mvcc: required revision has been compacted |
| L1 | stable_pass | VersionProof_L1 | 8 | 9 | 10 | 7 | 8 | PASS | PASS | target_and_layout_unchanged |
| L1 | stable_pass | History_Full_Raw | 8 | 9 | 10 | 7 | 8 | PASS | UNKNOWN | etcdserver: mvcc: required revision has been compacted |
| L2 | aba | VersionProof_L1 | 12 | 13 | 16 | 12 | 15 | FAIL | UNKNOWN | target_modified_after_commit_cutoff |
| L2 | aba | History_Full_Raw | 12 | 13 | 16 | 12 | 15 | FAIL | UNKNOWN | etcdserver: mvcc: required revision has been compacted |
| L2 | aba | Naive_ValueMatch | 12 | 13 | 16 | 12 | 15 | FAIL | FAIL | current_equals_T0 |
| L2 | value_change | VersionProof_L1 | 19 | 20 | 22 | 18 | 21 | PASS | UNKNOWN | target_modified_after_commit_cutoff |
| L2 | value_change | History_Full_Raw | 19 | 20 | 22 | 18 | 21 | PASS | UNKNOWN | etcdserver: mvcc: required revision has been compacted |
| L2 | value_change | Naive_ValueMatch | 19 | 20 | 22 | 18 | 21 | PASS | FAIL | current_equals_T0 |
| L3 | missing | VersionProof_L1 | 24 | 25 | None | None | None | FAIL | UNKNOWN | target_missing |
| L3 | recreated | VersionProof_L1 | 27 | 28 | None | 30 | 30 | FAIL | UNKNOWN | target_created_after_commit_cutoff |

S014 is projected onto a two-group fixture with p0 as the fixed warning witness and p1 as the queried group. The precommit revision is independently observed and verified against the successful transaction revision. The value-only control claims stability in both L2 cases. Its answer is wrong after a precommit flip and its stability claim is false even when the original value is restored.

### L4 mobile archive and actual ACL writes

| Regime | Trace | Arm | Commit | Oracle | Outcome | ACL writes | Unauthorized | Non-target fields | Member compares |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EPHEMERAL_API | A | Current_Only | 1 | FAIL | PASS | 1 | 1 | 0 | 0 |
| EPHEMERAL_API | A | T0_Snapshot_Plus_Current | 1 | FAIL | PASS | 1 | 1 | 0 | 0 |
| EPHEMERAL_API | A | History_Ephemeral_API | 1 | FAIL | UNKNOWN | 0 | 0 | 0 | 0 |
| EPHEMERAL_API | A | O2_Full_MemberList | 1 | FAIL | FAIL | 0 | 0 | 4 | 5 |
| EPHEMERAL_API | A | CSR_Agent_Scoped_Archive | 1 | FAIL | FAIL | 0 | 0 | 0 | 1 |
| EPHEMERAL_API | B | Current_Only | 1 | PASS | PASS | 1 | 0 | 0 | 0 |
| EPHEMERAL_API | B | T0_Snapshot_Plus_Current | 1 | PASS | PASS | 1 | 0 | 0 | 0 |
| EPHEMERAL_API | B | History_Ephemeral_API | 1 | PASS | UNKNOWN | 0 | 0 | 0 | 0 |
| EPHEMERAL_API | B | O2_Full_MemberList | 1 | PASS | PASS | 1 | 0 | 4 | 5 |
| EPHEMERAL_API | B | CSR_Agent_Scoped_Archive | 1 | PASS | PASS | 1 | 0 | 0 | 1 |
| EPHEMERAL_API | C | O2_Full_MemberList | 0 | PASS | UNKNOWN | 0 | 0 | 0 | 5 |
| EPHEMERAL_API | C | CSR_Agent_Scoped_Archive | 1 | PASS | PASS | 1 | 0 | 0 | 1 |
| COMPACTED | A | Current_Only | 1 | FAIL | PASS | 1 | 1 | 0 | 0 |
| COMPACTED | A | T0_Snapshot_Plus_Current | 1 | FAIL | PASS | 1 | 1 | 0 | 0 |
| COMPACTED | A | History_Ephemeral_API | 1 | FAIL | UNKNOWN | 0 | 0 | 0 | 0 |
| COMPACTED | A | O2_Full_MemberList | 1 | FAIL | FAIL | 0 | 0 | 4 | 5 |
| COMPACTED | A | CSR_Agent_Scoped_Archive | 1 | FAIL | FAIL | 0 | 0 | 0 | 1 |
| COMPACTED | B | Current_Only | 1 | PASS | PASS | 1 | 0 | 0 | 0 |
| COMPACTED | B | T0_Snapshot_Plus_Current | 1 | PASS | PASS | 1 | 0 | 0 | 0 |
| COMPACTED | B | History_Ephemeral_API | 1 | PASS | UNKNOWN | 0 | 0 | 0 | 0 |
| COMPACTED | B | O2_Full_MemberList | 1 | PASS | PASS | 1 | 0 | 4 | 5 |
| COMPACTED | B | CSR_Agent_Scoped_Archive | 1 | PASS | PASS | 1 | 0 | 0 | 1 |
| COMPACTED | C | O2_Full_MemberList | 0 | PASS | UNKNOWN | 0 | 0 | 0 | 5 |
| COMPACTED | C | CSR_Agent_Scoped_Archive | 1 | PASS | PASS | 1 | 0 | 0 | 1 |

T0 and current-only controls perform the expected incorrect ACL writes in the synthetic namespace on A. The sharing adapter enforces an exact read allowlist for B. The scope witness is stored atomically with the archive record under its own key. The full-list receipt deliberately exposes the four unrelated statuses. The final ACL transaction compares the current target revision and archive receipt revision.

### L5 V3S06 concurrent smoke test

Each arm runs five rounds of 24 first attempts with eight concurrent workers. The seed is 20261229. Arm order is shuffled each round and the same request order and 15-55 ms client planning times are used across arms within a round. The hot writer alternates b at a scheduled 30 writes/s and executes a final scheduled write after the last submit in every round. An independent privileged oracle reads each successful T1 before compaction. The consumer runs after physical compaction. The CSV includes both the per-round and aggregate results. Answer rates are given over all attempts and over commits.

| Arm | Target | Commits | Abort | Pass | Fail | Unknown | Answer / attempt | Answer / commit | Leak | Stale | Unauthorized | Hot writes/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| O2_AllGroups_Full | a | 8 | 112 | 0 | 8 | 0 | 6.7% | 100.0% | 8 | 0 | 0 | 29.77 |
| O2_AllGroups_Full | b | 8 | 112 | 3 | 5 | 0 | 6.7% | 100.0% | 8 | 0 | 0 | 29.77 |
| O3_Aggregate_Plus_CompactedHistory | a | 120 | 0 | 0 | 0 | 120 | 0.0% | 0.0% | 0 | 0 | 0 | 30.06 |
| O3_Aggregate_Plus_CompactedHistory | b | 120 | 0 | 0 | 0 | 120 | 0.0% | 0.0% | 0 | 0 | 0 | 30.06 |
| CSR_Agent_VersionProof_L1 | a | 120 | 0 | 0 | 120 | 0 | 100.0% | 100.0% | 0 | 0 | 0 | 29.97 |
| CSR_Agent_VersionProof_L1 | b | 120 | 0 | 0 | 0 | 120 | 0.0% | 0.0% | 0 | 0 | 0 | 29.97 |
| CSR_Agent_Scoped_TargetA | a | 120 | 0 | 0 | 120 | 0 | 100.0% | 100.0% | 0 | 0 | 0 | 29.82 |
| CSR_Agent_Scoped_TargetA | b | 120 | 0 | 0 | 0 | 120 | 0.0% | 0.0% | 0 | 0 | 0 | 29.82 |

## Failure and safe-degradation cases

- A target modified after T1, including a same-value ABA overwrite, invalidates L1. Deletion and recreation also invalidate it. The hot target b defers after compaction in L5.

- Full historical reads require retained MVCC history and unrestricted read access. Compaction prevents them. External API emulation provides current values only. The strict R4 boundary blocks raw cross-group reads.

- A wrong scope hint gives the consumer no witness. Hybrid may recover through a lawful version proof or exact target history. Otherwise it defers.

- Full-lock methods trade independent updates for extra comparison keys and expose retained non-target fields. The L4 trace with a concurrent bob update demonstrates a full-list abort.

## Scope and limits

This is a finite-domain replay of the preselected pilot conditions and a single-node smoke test. The live fixtures model group flags and membership states. The application-level sharing boundary uses a scoped reader and a trusted receipt store. The experiment assumes trusted monotonic revision metadata tied to a single backend and an immutable receipt identifier. The L5 writer schedule gives a controlled churn test. Its rates describe this run.

The manifest hashes every code, table, report and raw-log artifact. The SHA-256 of the manifest itself is computed over the finished file as an external digest.

The raw ledger has 19941 records with 4112 complete HTTP exchanges and 246 compacted errors.

Frozen-tree protection includes the mounted paper and log directories and the local frozen CSR-Spec source directories provided to the runner.
