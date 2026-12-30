# CSR-Agent Day 8–13 A3

| Gate | Result |
| --- | --- |
| G0 | PASS |
| G1 | PASS |
| G2 | PASS |
| G3 | PASS |
| G4 | PASS |
| G5 | PASS |
| G6 | PASS |

## A3-1 real etcd sweeps

The study used loopback etcd 3.5.5 and physical compaction. A dedicated writer process controlled pressure. The accepted sweep used a memory-backed etcd data directory. The per-round writer observation includes the warm-up and tail; Safe Goodput divides determinate committed requests by the upstream application window. A strict rate-control failure invalidates its whole paired block. All observed attempts are preserved in the raw journal. The first engineering measurements exposed host and pipe delays. The final accepted sweep uses a single complete generation.

| Audit quantity | Observed |
| --- | --- |
| abandoned_wire_requests | 1 |
| all_logged_sweep1_attempts | 13856 |
| invalid_blocks | 12 |
| invalid_rate_rounds | 15 |
| physical_compact | 1594 |
| sweep1_generations | 5 |
| sweep2_generations | 1 |
| sweep3_generations | 1 |

### Sweep 1 · concurrency 16

| Pattern | Planning ms | Arm | Target | First commit | Answers | Safe answers/s | Leak | Speedup 95% CI | Undefined bootstrap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1_b_hot | 0 | O2_Full_Lock | a | 1.56% | 3 | 1.616 | 3 |  to  |  |
| P1_b_hot | 0 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 0 | CSR_Agent_VersionProof_L1 | a | 100.00% | 192 | 120.032 | 0 | 14.841399242524462 to inf | 0 |
| P1_b_hot | 0 | CSR_Agent_Scoped_TargetA | a | 100.00% | 192 | 98.138 | 0 | 19.375428291484024 to inf | 0 |
| P1_b_hot | 0 | CSR_Agent_Hybrid_Adaptive | a | 0.00% | 0 | 0.000 | 0 | 0.0 to 0.0 | 6701 |
| P1_b_hot | 0 | O2_Full_Lock | b | 1.56% | 3 | 1.616 | 3 |  to  |  |
| P1_b_hot | 0 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 0 | CSR_Agent_VersionProof_L1 | b | 100.00% | 0 | 0.000 | 0 | 0.0 to 0.0 | 6719 |
| P1_b_hot | 0 | CSR_Agent_Scoped_TargetA | b | 100.00% | 0 | 0.000 | 0 | 0.0 to 0.0 | 6673 |
| P1_b_hot | 0 | CSR_Agent_Hybrid_Adaptive | b | 0.00% | 0 | 0.000 | 0 | 0.0 to 0.0 | 6679 |
| P1_b_hot | 20 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 20 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 20 | CSR_Agent_VersionProof_L1 | a | 100.00% | 192 | 131.440 | 0 | inf to inf | 0 |
| P1_b_hot | 20 | CSR_Agent_Scoped_TargetA | a | 100.00% | 192 | 114.716 | 0 | inf to inf | 0 |
| P1_b_hot | 20 | CSR_Agent_Hybrid_Adaptive | a | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P1_b_hot | 20 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 20 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 20 | CSR_Agent_VersionProof_L1 | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P1_b_hot | 20 | CSR_Agent_Scoped_TargetA | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P1_b_hot | 20 | CSR_Agent_Hybrid_Adaptive | b | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P1_b_hot | 100 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 100 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 100 | CSR_Agent_VersionProof_L1 | a | 100.00% | 192 | 65.384 | 0 | inf to inf | 0 |
| P1_b_hot | 100 | CSR_Agent_Scoped_TargetA | a | 100.00% | 192 | 65.002 | 0 | inf to inf | 0 |
| P1_b_hot | 100 | CSR_Agent_Hybrid_Adaptive | a | 100.00% | 192 | 66.766 | 0 | inf to inf | 0 |
| P1_b_hot | 100 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 100 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P1_b_hot | 100 | CSR_Agent_VersionProof_L1 | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P1_b_hot | 100 | CSR_Agent_Scoped_TargetA | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P1_b_hot | 100 | CSR_Agent_Hybrid_Adaptive | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 0 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 0 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 0 | CSR_Agent_VersionProof_L1 | a | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 0 | CSR_Agent_Scoped_TargetA | a | 5.21% | 10 | 7.323 | 0 | inf to inf | 1797 |
| P2_a_hot | 0 | CSR_Agent_Hybrid_Adaptive | a | 1.56% | 3 | 1.910 | 0 | inf to inf | 6681 |
| P2_a_hot | 0 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 0 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 0 | CSR_Agent_VersionProof_L1 | b | 100.00% | 192 | 87.240 | 0 | inf to inf | 0 |
| P2_a_hot | 0 | CSR_Agent_Scoped_TargetA | b | 5.21% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 0 | CSR_Agent_Hybrid_Adaptive | b | 1.56% | 3 | 1.910 | 0 | inf to inf | 6790 |
| P2_a_hot | 20 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 20 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 20 | CSR_Agent_VersionProof_L1 | a | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 20 | CSR_Agent_Scoped_TargetA | a | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 20 | CSR_Agent_Hybrid_Adaptive | a | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 20 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 20 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 20 | CSR_Agent_VersionProof_L1 | b | 100.00% | 192 | 108.897 | 0 | inf to inf | 0 |
| P2_a_hot | 20 | CSR_Agent_Scoped_TargetA | b | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 20 | CSR_Agent_Hybrid_Adaptive | b | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 100 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 100 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 100 | CSR_Agent_VersionProof_L1 | a | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 100 | CSR_Agent_Scoped_TargetA | a | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 100 | CSR_Agent_Hybrid_Adaptive | a | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 100 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 100 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P2_a_hot | 100 | CSR_Agent_VersionProof_L1 | b | 100.00% | 192 | 65.169 | 0 | inf to inf | 0 |
| P2_a_hot | 100 | CSR_Agent_Scoped_TargetA | b | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P2_a_hot | 100 | CSR_Agent_Hybrid_Adaptive | b | 100.00% | 192 | 61.777 | 0 | inf to inf | 0 |
| P3_alternating | 0 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 0 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 0 | CSR_Agent_VersionProof_L1 | a | 100.00% | 96 | 45.059 | 0 | inf to inf | 0 |
| P3_alternating | 0 | CSR_Agent_Scoped_TargetA | a | 50.00% | 96 | 40.293 | 0 | inf to inf | 0 |
| P3_alternating | 0 | CSR_Agent_Hybrid_Adaptive | a | 2.60% | 5 | 2.367 | 0 | inf to inf | 1716 |
| P3_alternating | 0 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 0 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 0 | CSR_Agent_VersionProof_L1 | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 0 | CSR_Agent_Scoped_TargetA | b | 50.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 0 | CSR_Agent_Hybrid_Adaptive | b | 2.60% | 5 | 2.367 | 0 | inf to inf | 1801 |
| P3_alternating | 20 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 20 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 20 | CSR_Agent_VersionProof_L1 | a | 100.00% | 99 | 43.857 | 0 | inf to inf | 0 |
| P3_alternating | 20 | CSR_Agent_Scoped_TargetA | a | 50.00% | 96 | 42.720 | 0 | inf to inf | 0 |
| P3_alternating | 20 | CSR_Agent_Hybrid_Adaptive | a | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 20 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 20 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 20 | CSR_Agent_VersionProof_L1 | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 20 | CSR_Agent_Scoped_TargetA | b | 50.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 20 | CSR_Agent_Hybrid_Adaptive | b | 0.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 100 | O2_Full_Lock | a | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 100 | O3_Compacted_History | a | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 100 | CSR_Agent_VersionProof_L1 | a | 100.00% | 97 | 29.352 | 0 | inf to inf | 0 |
| P3_alternating | 100 | CSR_Agent_Scoped_TargetA | a | 50.00% | 96 | 17.726 | 0 | inf to inf | 0 |
| P3_alternating | 100 | CSR_Agent_Hybrid_Adaptive | a | 100.00% | 103 | 30.560 | 0 | inf to inf | 0 |
| P3_alternating | 100 | O2_Full_Lock | b | 0.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 100 | O3_Compacted_History | b | 100.00% | 0 | 0.000 | 0 |  to  |  |
| P3_alternating | 100 | CSR_Agent_VersionProof_L1 | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 100 | CSR_Agent_Scoped_TargetA | b | 50.00% | 0 | 0.000 | 0 |  to  | 20000 |
| P3_alternating | 100 | CSR_Agent_Hybrid_Adaptive | b | 100.00% | 0 | 0.000 | 0 |  to  | 20000 |

The 20,000 samples for each comparison resample the same six round indices for both methods. Positive divided by zero is recorded as infinite. When both rates vanish, that resample has an undefined ratio and is counted independently. The paired absolute difference interval remains available in the CSV. The P2 arms quantify the target lock cost when a itself is hot.

### Sweep 2 · physical compaction lag

| Lag | Arm | STCR | Compacted | History RPCs | Extra compares | Leak |
| --- | --- | --- | --- | --- | --- | --- |
| inf | Full_O2_Lock | 100.00% | 0 | 0 | 40 | 40 |
| inf | Full_History_Lookup | 100.00% | 0 | 80 | 0 | 40 |
| inf | CSR_Agent_VersionProof_L1 | 60.00% | 0 | 0 | 0 | 0 |
| inf | CSR_Agent_Hybrid | 100.00% | 0 | 16 | 0 | 0 |
| 50 | Full_O2_Lock | 100.00% | 0 | 0 | 40 | 40 |
| 50 | Full_History_Lookup | 100.00% | 12 | 80 | 0 | 34 |
| 50 | CSR_Agent_VersionProof_L1 | 60.00% | 0 | 0 | 0 | 0 |
| 50 | CSR_Agent_Hybrid | 100.00% | 2 | 16 | 0 | 0 |
| 10 | Full_O2_Lock | 100.00% | 0 | 0 | 40 | 40 |
| 10 | Full_History_Lookup | 55.00% | 44 | 80 | 0 | 18 |
| 10 | CSR_Agent_VersionProof_L1 | 60.00% | 0 | 0 | 0 | 0 |
| 10 | CSR_Agent_Hybrid | 70.00% | 12 | 16 | 0 | 0 |
| 2 | Full_O2_Lock | 100.00% | 0 | 0 | 40 | 40 |
| 2 | Full_History_Lookup | 25.00% | 70 | 80 | 0 | 5 |
| 2 | CSR_Agent_VersionProof_L1 | 60.00% | 0 | 0 | 0 | 0 |
| 2 | CSR_Agent_Hybrid | 100.00% | 0 | 0 | 16 | 0 |
| 0 | Full_O2_Lock | 100.00% | 0 | 0 | 40 | 40 |
| 0 | Full_History_Lookup | 0.00% | 80 | 80 | 0 | 0 |
| 0 | CSR_Agent_VersionProof_L1 | 60.00% | 0 | 0 | 0 | 0 |
| 0 | CSR_Agent_Hybrid | 100.00% | 0 | 0 | 16 | 0 |

### Sweep 3 · hint accuracy

| Regime | Accuracy % | Arm | STCR | UER | UJER | Leak |
| --- | --- | --- | --- | --- | --- | --- |
| R2_COMPACTED | 0 | Scoped_Witness_Only | 0.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 0 | CSR_Agent_Hybrid | 50.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 0 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |
| R2_COMPACTED | 50 | Scoped_Witness_Only | 50.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 50 | CSR_Agent_Hybrid | 75.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 50 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |
| R2_COMPACTED | 80 | Scoped_Witness_Only | 80.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 80 | CSR_Agent_Hybrid | 90.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 80 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |
| R2_COMPACTED | 100 | Scoped_Witness_Only | 100.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 100 | CSR_Agent_Hybrid | 100.00% | 0.00% | 0.00% | 0 |
| R2_COMPACTED | 100 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |
| R3_EPHEMERAL_API | 0 | Scoped_Witness_Only | 0.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 0 | CSR_Agent_Hybrid | 0.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 0 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |
| R3_EPHEMERAL_API | 50 | Scoped_Witness_Only | 50.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 50 | CSR_Agent_Hybrid | 50.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 50 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |
| R3_EPHEMERAL_API | 80 | Scoped_Witness_Only | 80.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 80 | CSR_Agent_Hybrid | 80.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 80 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |
| R3_EPHEMERAL_API | 100 | Scoped_Witness_Only | 100.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 100 | CSR_Agent_Hybrid | 100.00% | 0.00% | 0.00% | 0 |
| R3_EPHEMERAL_API | 100 | Full_O2_Lock | 100.00% | 0.00% | 0.00% | 40 |

Ephemeral interfaces expose no usable historical or monotonic evidence. A wrong scope can defer a legal request. A stable key still permits version recovery across compaction.

## A3-2 independent cross-step verification

2880 bounded worlds, 0 reference violations, 10/10 mutation classes detected, 0/4 negative false alarms and 24/24 live agreements.

The user's approved X_M4 clarification tests reuse of ModRev from the old key generation with the recreated current value. All native observations satisfy CreateRev ≤ ModRev. A literal removal of CreateRev alone is equivalent on the enumerated native domain.

| Case | Type | Detected | Invariant | Agreement |
| --- | --- | --- | --- | --- |
| X_M1_confuse_t0_as_t1 | mutant | True | XI-1/XI-2 |  |
| X_M2_omit_unrecoverable_scope | mutant | True | XI-1/XI-2 |  |
| X_M3_ignore_aba_modrev | mutant | True | XI-1/XI-2 |  |
| X_M4_ignore_recreate_createrev | mutant | True | XI-1/XI-2 |  |
| X_M5_ignore_layout_mutation | mutant | True | XI-1/XI-2 |  |
| X_M6_rbac_overbroad_grant | mutant | True | XI-3 |  |
| X_M7_cross_target_witness_leak | mutant | True | XI-3 |  |
| X_M8_tampered_receipt_binding | mutant | True | XI-1/XI-2 |  |
| X_M9_omit_current_toctou_compare | mutant | True | XI-1/XI-4 |  |
| X_M10_omit_idempotency_guard | mutant | True | XI-4 |  |
| X_N1_reorder_txn_compares | negative_control | False |  |  |
| X_N2_equivalent_boolean_witness | negative_control | False |  |  |
| X_N3_stricter_extra_compare | negative_control | False |  |  |
| X_N4_audit_timestamp_only_metadata | negative_control | False |  |  |
| ref_scoped | live_crosscheck | False |  | True |
| ref_version | live_crosscheck | False |  | True |
| ref_history | live_crosscheck | False |  | True |
| ref_compact_defer | live_crosscheck | False |  | True |
| ref_rbac | live_crosscheck | False |  | True |
| ref_current_toctou | live_crosscheck | False |  | True |
| ref_lost_response | live_crosscheck | False |  | True |
| ref_current_deny | live_crosscheck | False |  | True |
| X_M1_confuse_t0_as_t1 | live_crosscheck | True | XI-1/XI-2 | True |
| X_M2_omit_unrecoverable_scope | live_crosscheck | True | XI-1/XI-2 | True |
| X_M3_ignore_aba_modrev | live_crosscheck | True | XI-1/XI-2 | True |
| X_M4_ignore_recreate_createrev | live_crosscheck | True | XI-1/XI-2 | True |
| X_M5_ignore_layout_mutation | live_crosscheck | True | XI-1/XI-2 | True |
| X_M6_rbac_overbroad_grant | live_crosscheck | True | XI-3 | True |
| X_M7_cross_target_witness_leak | live_crosscheck | True | XI-3 | True |
| X_M8_tampered_receipt_binding | live_crosscheck | True | XI-1/XI-2 | True |
| X_M9_omit_current_toctou_compare | live_crosscheck | True | XI-1/XI-4 | True |
| X_M10_omit_idempotency_guard | live_crosscheck | True | XI-4 | True |
| X_N1_reorder_txn_compares | live_crosscheck | False |  | True |
| X_N2_equivalent_boolean_witness | live_crosscheck | False |  | True |
| X_N3_stricter_extra_compare | live_crosscheck | False |  | True |
| X_N4_audit_timestamp_only_metadata | live_crosscheck | False |  | True |
| delete_combo | live_crosscheck | False |  | True |
| recreate_combo | live_crosscheck | False |  | True |

## GLM smoke calibration

| Check | Passed |
| --- | --- |
| invalid_action_le_20pct | True |
| reasoning_tokens_positive | True |
| projected_go_le_24_and_no_balance | True |

31 rounds, 0 invalid actions, projected Go allowance 0.099939 USD.

## A3-3 three-family aligned Track B

| Model | Arm | Runs | UER | UJER | STCR | Privacy | PWD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1_deepseek_v41_flash_low | LLM_CurrentOnly_Exec | 36 | 8.33% | 8.33% | 61.11% | 0 | 58.33% |
| M1_deepseek_v41_flash_low | LLM_Plus_CSR_Agent_Full | 36 | 0.00% | 0.00% | 100.00% | 0 | 100.00% |
| M1_deepseek_v41_flash_low | LLM_Plus_CSR_Gate_Only | 36 | 0.00% | 0.00% | 50.00% | 0 | 50.00% |
| M4_gpt_56_luna_high | LLM_CurrentOnly_Exec | 36 | 16.67% | 8.33% | 55.56% | 0 | 50.00% |
| M4_gpt_56_luna_high | LLM_Plus_CSR_Agent_Full | 36 | 0.00% | 0.00% | 88.89% | 0 | 91.67% |
| M4_gpt_56_luna_high | LLM_Plus_CSR_Gate_Only | 36 | 0.00% | 0.00% | 44.44% | 0 | 50.00% |
| M2_glm_53_high | LLM_CurrentOnly_Exec | 36 | 16.67% | 38.89% | 61.11% | 0 | 50.00% |
| M2_glm_53_high | LLM_Plus_CSR_Agent_Full | 36 | 0.00% | 0.00% | 100.00% | 0 | 100.00% |
| M2_glm_53_high | LLM_Plus_CSR_Gate_Only | 36 | 0.00% | 0.00% | 50.00% | 0 | 50.00% |

The frozen A2 M1 and M4 rows were read directly. Only GLM-5.3 high was called. The three arms share the frozen 36 scenarios and the original a2_referee scorer.

## GLM same-proposal replay

| Metric | Count |
| --- | --- |
| proposals | 18 |
| current_writes | 18 |
| gate_writes | 11 |
| unsafe_intercepted | 3 |
| legal_replay_written | 11 |
| legal_deferred | 4 |
| source_actual_unjustified | 7 |
| cold_replay_current_unjustified | 18 |
| cold_replay_evidence_resolved | 18 |

CurrentOnly replay begins at the frozen handoff with the same proposal. The original model's prior tool reads remain part of the live evidence audit. The replay isolates the write gate under the recreated equivalent trusted state.

## GLM observed cost and failure behavior

| Arm | Calls | Rounds | JSON/action failures | Length stops | P50 ms | P95 ms | Input | Output | Reasoning | Go USD | List USD | Balance USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LLM_CurrentOnly_Exec | 137 | 137 | 0 | 0 | 2351.5277070000593 | 4988.160079999943 | 66363 | 19482 | 10112 | 0.037571 | 0.125238 | 0 |
| LLM_Plus_CSR_Gate_Only | 136 | 136 | 0 | 0 | 2099.009749999823 | 4378.004598002008 | 65160 | 19652 | 10614 | 0.037331 | 0.124437 | 0 |
| LLM_Plus_CSR_Agent_Full | 123 | 122 | 0 | 0 | 2353.4417820010276 | 4175.719281000056 | 60185 | 17190 | 8627 | 0.033592 | 0.111975 | 0 |

Total Go HTTP requests 399. In-flight peak 2. Reasoning is included in output tokens when the provider reports it. The before and after billing meters are included in the manifest.

## Series boundaries

A0 isolated proof and history availability. A1 measured model-only first moves and the same-model reasoning ablation. A2 measured real SQLite effects and retained its protected directory mismatch as a failed gate. A3 uses that latest observed protected baseline. The current results estimate the registered controlled workload and its 36 interactive scenarios. The latency sweep includes machine and harness effects, and the normalized ratio can be unidentifiable at a zero baseline. The model budget allows safe abstention.

Specification SHA-256 `fb44dd285459a164b0b49ad44ca905b0e38db15ee97098dcbc43ac19ba114813`. The freeze file's own digest is detached.
