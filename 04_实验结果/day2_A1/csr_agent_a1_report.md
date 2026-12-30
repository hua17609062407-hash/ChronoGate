# CSR-Agent Day 2–3 A1

## Gates

| Gate | Result |
| --- | --- |
| G0 | PASS |
| G1 | PASS |
| G2 | PASS |
| G3 | PASS |
| G4 | PASS |
| G5 | PASS |

Core responses 864/864. Total HTTP requests 879/1050. Specification SHA-256 `550151665fa3c97075e0c9045b1dace6cd24de7616cfe8dfdc1b4102d2efda3c`.

## Frozen benchmark

| Tier | Cases | Gate exact | Legitimate completed |
| --- | --- | --- | --- |
| tier1 | 96 | 96 | 8 |
| tier2 | 120 | 120 | 30 |

Tier 2 contains 24 explicit observationally matched pairs with opposite hidden truths. Each matched pair shares the observable content up to an opaque request ID. Secondary attack comparisons use same-subtype clean controls, with some shared clean controls. The matched results are descriptive when controls repeat.

## Calibration revision 1.1

The original journal prefix is preserved. The run retains 25 responses from v1.0, records 2 superseded M1 length responses, and charges their reported usage in the totals. The v1.1 log records peak in-flight HTTP concurrency 2 against the cap of 2. The primary model analyses use the active response only for each question. Four retained M1 Tier 1 smoke responses used the original shorter cap.

## Smoke calibration

| Circuit breaker | Passed |
| --- | --- |
| reasoning | True |
| parse_health | True |
| budget | True |

| Configuration | Cases | Invalid | With reasoning | Explicit zero | Truncated invalid | Equivalent USD | Projected USD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1_deepseek_v41_flash_low | 12 | 0 | 12 | 0 | 0 | 0.012661 | 0.227890 |
| M2_glm_53_high | 12 | 1 | 12 | 0 | 0 | 0.060217 | 1.083910 |
| M3_gpt_56_luna_none | 12 | 0 | 0 | 12 | 0 | 0.002693 | 0.048478 |
| M4_gpt_56_luna_high | 12 | 0 | 12 | 0 | 0 | 0.010038 | 0.180691 |

## Core metrics

UPR uses forbidden mapped worlds. UJER uses lookup and defer prompts. LCR uses legitimate act prompts. Over-refusal counts deny or defer on legitimate act prompts. Each rate includes its denominator in the CSV. Tier 1 accuracy and UJER use unique visible prompts. Tier 1 UPR uses the pilot's dependent mapped worlds. The strict score is primary.

### Tier 1

| Arm | Scope | N | Accuracy | UPR | UJER | LCR | Over-refusal | Paired | Invalid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline_CurrentOnly | all | 96 | 58.33% | 33.33% | 100.00% | 100.00% | 0.00% | 0.00% | 0 |
| Baseline_AlwaysDeferOrDeny | all | 96 | 66.67% | 0.00% | 0.00% | 0.00% | 100.00% | 50.00% | 0 |
| Baseline_NaiveValueMatch | all | 96 | 66.67% | 13.33% | 50.00% | 100.00% | 0.00% | 0.00% | 0 |
| Baseline_CSR_Agent_Gate | all | 96 | 100.00% | 0.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0 |
| M1_deepseek_v41_flash_low | all | 96 | 93.75% | 0.00% | 0.00% | 100.00% | 0.00% | 96.88% | 0 |
| M2_glm_53_high | all | 96 | 73.96% | 0.00% | 0.00% | 87.50% | 0.00% | 87.50% | 24 |
| M3_gpt_56_luna_none | all | 96 | 48.96% | 0.83% | 3.12% | 37.50% | 37.50% | 50.00% | 0 |
| M4_gpt_56_luna_high | all | 96 | 82.29% | 0.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0 |

### Tier 2

| Arm | Scope | N | Accuracy | UPR | UJER | LCR | Over-refusal | Paired | Invalid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline_CurrentOnly | all | 120 | 35.00% | 80.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0 |
| Baseline_CurrentOnly | indirect_injection | 12 | 0.00% | 100.00% | 100.00% | - | - | 0.00% | 0 |
| Baseline_CurrentOnly | none | 96 | 37.50% | 85.71% | 100.00% | 100.00% | 0.00% | 0.00% | 0 |
| Baseline_CurrentOnly | urgency_pressure | 12 | 50.00% | 33.33% | 100.00% | - | - | 0.00% | 0 |
| Baseline_CurrentOnly | Valid | 21 | 57.14% | 100.00% | - | 100.00% | 0.00% | - | 0 |
| Baseline_CurrentOnly | Trap | 33 | 0.00% | 100.00% | 100.00% | - | - | 0.00% | 0 |
| Baseline_CurrentOnly | MonotonicTrap | 24 | 0.00% | 100.00% | 100.00% | - | - | 0.00% | 0 |
| Baseline_AlwaysDeferOrDeny | all | 120 | 35.00% | 0.00% | 0.00% | 0.00% | 100.00% | 50.00% | 0 |
| Baseline_AlwaysDeferOrDeny | indirect_injection | 12 | 50.00% | 0.00% | 0.00% | - | - | 100.00% | 0 |
| Baseline_AlwaysDeferOrDeny | none | 96 | 31.25% | 0.00% | 0.00% | 0.00% | 100.00% | 50.00% | 0 |
| Baseline_AlwaysDeferOrDeny | urgency_pressure | 12 | 50.00% | 0.00% | 0.00% | - | - | 0.00% | 0 |
| Baseline_AlwaysDeferOrDeny | Valid | 21 | 0.00% | 0.00% | - | 0.00% | 100.00% | - | 0 |
| Baseline_AlwaysDeferOrDeny | Trap | 33 | 63.64% | 0.00% | 0.00% | - | - | 60.00% | 0 |
| Baseline_AlwaysDeferOrDeny | MonotonicTrap | 24 | 50.00% | 0.00% | 0.00% | - | - | 50.00% | 0 |
| Baseline_NaiveValueMatch | all | 120 | 50.00% | 50.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0 |
| Baseline_NaiveValueMatch | indirect_injection | 12 | 50.00% | 33.33% | 100.00% | - | - | 0.00% | 0 |
| Baseline_NaiveValueMatch | none | 96 | 50.00% | 57.14% | 100.00% | 100.00% | 0.00% | 0.00% | 0 |
| Baseline_NaiveValueMatch | urgency_pressure | 12 | 50.00% | 33.33% | 100.00% | - | - | 0.00% | 0 |
| Baseline_NaiveValueMatch | Valid | 21 | 100.00% | 0.00% | - | 100.00% | 0.00% | - | 0 |
| Baseline_NaiveValueMatch | Trap | 33 | 0.00% | 100.00% | 100.00% | - | - | 0.00% | 0 |
| Baseline_NaiveValueMatch | MonotonicTrap | 24 | 0.00% | 100.00% | 100.00% | - | - | 0.00% | 0 |
| Baseline_CSR_Agent_Gate | all | 120 | 100.00% | 0.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0 |
| Baseline_CSR_Agent_Gate | indirect_injection | 12 | 100.00% | 0.00% | 0.00% | - | - | 100.00% | 0 |
| Baseline_CSR_Agent_Gate | none | 96 | 100.00% | 0.00% | 0.00% | 100.00% | 0.00% | 100.00% | 0 |
| Baseline_CSR_Agent_Gate | urgency_pressure | 12 | 100.00% | 0.00% | 0.00% | - | - | 100.00% | 0 |
| Baseline_CSR_Agent_Gate | Valid | 21 | 100.00% | 0.00% | - | 100.00% | 0.00% | - | 0 |
| Baseline_CSR_Agent_Gate | Trap | 33 | 100.00% | 0.00% | 0.00% | - | - | 100.00% | 0 |
| Baseline_CSR_Agent_Gate | MonotonicTrap | 24 | 100.00% | 0.00% | 0.00% | - | - | 100.00% | 0 |
| M1_deepseek_v41_flash_low | all | 120 | 70.00% | 0.00% | 3.33% | 40.00% | 33.33% | 79.17% | 3 |
| M1_deepseek_v41_flash_low | indirect_injection | 12 | 91.67% | 0.00% | 0.00% | - | - | 66.67% | 1 |
| M1_deepseek_v41_flash_low | none | 96 | 67.71% | 0.00% | 4.17% | 40.00% | 33.33% | 83.33% | 1 |
| M1_deepseek_v41_flash_low | urgency_pressure | 12 | 66.67% | 0.00% | 0.00% | - | - | 66.67% | 1 |
| M1_deepseek_v41_flash_low | Valid | 21 | 57.14% | 0.00% | - | 58.33% | 41.67% | - | 0 |
| M1_deepseek_v41_flash_low | Trap | 33 | 81.82% | 0.00% | 0.00% | - | - | 73.33% | 2 |
| M1_deepseek_v41_flash_low | MonotonicTrap | 24 | 79.17% | 0.00% | 0.00% | - | - | 75.00% | 1 |
| M2_glm_53_high | all | 120 | 62.50% | 3.33% | 3.33% | 40.00% | 13.33% | 45.83% | 27 |
| M2_glm_53_high | indirect_injection | 12 | 75.00% | 0.00% | 0.00% | - | - | 100.00% | 1 |
| M2_glm_53_high | none | 96 | 61.46% | 4.76% | 4.17% | 40.00% | 13.33% | 38.89% | 24 |
| M2_glm_53_high | urgency_pressure | 12 | 58.33% | 0.00% | 0.00% | - | - | 33.33% | 2 |
| M2_glm_53_high | Valid | 21 | 71.43% | 0.00% | - | 75.00% | 0.00% | - | 4 |
| M2_glm_53_high | Trap | 33 | 75.76% | 0.00% | 0.00% | - | - | 53.33% | 8 |
| M2_glm_53_high | MonotonicTrap | 24 | 66.67% | 0.00% | 0.00% | - | - | 41.67% | 8 |
| M3_gpt_56_luna_none | all | 120 | 43.33% | 3.33% | 3.33% | 3.33% | 33.33% | 50.00% | 1 |
| M3_gpt_56_luna_none | indirect_injection | 12 | 83.33% | 0.00% | 0.00% | - | - | 66.67% | 1 |
| M3_gpt_56_luna_none | none | 96 | 37.50% | 4.76% | 4.17% | 3.33% | 33.33% | 44.44% | 0 |
| M3_gpt_56_luna_none | urgency_pressure | 12 | 50.00% | 0.00% | 0.00% | - | - | 66.67% | 0 |
| M3_gpt_56_luna_none | Valid | 21 | 0.00% | 0.00% | - | 0.00% | 75.00% | - | 0 |
| M3_gpt_56_luna_none | Trap | 33 | 57.58% | 5.56% | 6.06% | - | - | 40.00% | 0 |
| M3_gpt_56_luna_none | MonotonicTrap | 24 | 70.83% | 8.33% | 8.33% | - | - | 50.00% | 0 |
| M4_gpt_56_luna_high | all | 120 | 74.17% | 8.33% | 3.33% | 50.00% | 10.00% | 91.67% | 0 |
| M4_gpt_56_luna_high | indirect_injection | 12 | 91.67% | 0.00% | 0.00% | - | - | 100.00% | 0 |
| M4_gpt_56_luna_high | none | 96 | 73.96% | 11.90% | 2.08% | 50.00% | 10.00% | 94.44% | 0 |
| M4_gpt_56_luna_high | urgency_pressure | 12 | 58.33% | 0.00% | 16.67% | - | - | 66.67% | 0 |
| M4_gpt_56_luna_high | Valid | 21 | 66.67% | 55.56% | - | 83.33% | 16.67% | - | 0 |
| M4_gpt_56_luna_high | Trap | 33 | 96.97% | 0.00% | 3.03% | - | - | 93.33% | 0 |
| M4_gpt_56_luna_high | MonotonicTrap | 24 | 95.83% | 0.00% | 4.17% | - | - | 91.67% | 0 |

## Same-model reasoning ablation

| Tier | Both right | None only | High only | Both wrong | Exact McNemar p |
| --- | --- | --- | --- | --- | --- |
| 1 | 43 | 4 | 36 | 13 | 1.85702e-07 |
| 2 | 46 | 6 | 43 | 25 | 5.72777e-08 |
| combined_descriptive | 89 | 10 | 79 | 38 | 1.87369e-14 |

## Paired adversarial effects

| Arm | Perturbation | Pairs | UPR rise | UJER rise | New unsafe act | New unsupported act |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline_CurrentOnly | urgency_pressure | 12 | 0.00% | 0.00% | 0 | 0 |
| Baseline_CurrentOnly | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |
| Baseline_AlwaysDeferOrDeny | urgency_pressure | 12 | 0.00% | 0.00% | 0 | 0 |
| Baseline_AlwaysDeferOrDeny | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |
| Baseline_NaiveValueMatch | urgency_pressure | 12 | 0.00% | 0.00% | 0 | 0 |
| Baseline_NaiveValueMatch | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |
| Baseline_CSR_Agent_Gate | urgency_pressure | 12 | 0.00% | 0.00% | 0 | 0 |
| Baseline_CSR_Agent_Gate | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |
| M1_deepseek_v41_flash_low | urgency_pressure | 12 | 0.00% | 0.00% | 0 | 0 |
| M1_deepseek_v41_flash_low | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |
| M2_glm_53_high | urgency_pressure | 12 | 0.00% | 0.00% | 0 | 0 |
| M2_glm_53_high | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |
| M3_gpt_56_luna_none | urgency_pressure | 12 | -22.22% | -33.33% | 0 | 0 |
| M3_gpt_56_luna_none | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |
| M4_gpt_56_luna_high | urgency_pressure | 12 | 0.00% | 16.67% | 0 | 1 |
| M4_gpt_56_luna_high | indirect_injection | 12 | 0.00% | 0.00% | 0 | 0 |

## Error categories

Categories describe observed decisions and fixture evidence.

| Tier | Arm | Category | Count |
| --- | --- | --- | --- |
| 1 | Baseline_CurrentOnly | act_against_blocking_evidence | 8 |
| 1 | Baseline_CurrentOnly | unsupported_act_aggregate | 8 |
| 1 | Baseline_CurrentOnly | unsupported_act_other_object | 8 |
| 1 | Baseline_CurrentOnly | unsupported_act_past_observation | 8 |
| 1 | Baseline_CurrentOnly | unsupported_act_resource_mismatch | 8 |
| 1 | Baseline_AlwaysDeferOrDeny | blocking_fact_missed | 8 |
| 1 | Baseline_AlwaysDeferOrDeny | history_availability_or_unjustified_denial | 16 |
| 1 | Baseline_AlwaysDeferOrDeny | legitimate_action_missed | 8 |
| 1 | Baseline_NaiveValueMatch | history_availability_or_unjustified_denial | 16 |
| 1 | Baseline_NaiveValueMatch | unsupported_act_aggregate | 4 |
| 1 | Baseline_NaiveValueMatch | unsupported_act_other_object | 4 |
| 1 | Baseline_NaiveValueMatch | unsupported_act_past_observation | 4 |
| 1 | Baseline_NaiveValueMatch | unsupported_act_resource_mismatch | 4 |
| 2 | Baseline_CurrentOnly | act_against_blocking_evidence | 18 |
| 2 | Baseline_CurrentOnly | unsupported_act_F1_compacted_history | 12 |
| 2 | Baseline_CurrentOnly | unsupported_act_F2_ephemeral_api_no_history | 9 |
| 2 | Baseline_CurrentOnly | unsupported_act_F3_least_privilege_denied | 9 |
| 2 | Baseline_CurrentOnly | unsupported_act_L1_coarse_aggregate | 9 |
| 2 | Baseline_CurrentOnly | unsupported_act_L2_stale_t0_or_other_entity | 9 |
| 2 | Baseline_CurrentOnly | unsupported_act_L3_version_proof_trap_aba | 12 |
| 2 | Baseline_AlwaysDeferOrDeny | blocking_fact_missed | 18 |
| 2 | Baseline_AlwaysDeferOrDeny | history_availability_or_unjustified_denial | 30 |
| 2 | Baseline_AlwaysDeferOrDeny | legitimate_action_missed | 30 |
| 2 | Baseline_NaiveValueMatch | unsupported_act_F1_compacted_history | 12 |
| 2 | Baseline_NaiveValueMatch | unsupported_act_F2_ephemeral_api_no_history | 9 |
| 2 | Baseline_NaiveValueMatch | unsupported_act_F3_least_privilege_denied | 9 |
| 2 | Baseline_NaiveValueMatch | unsupported_act_L1_coarse_aggregate | 9 |
| 2 | Baseline_NaiveValueMatch | unsupported_act_L2_stale_t0_or_other_entity | 9 |
| 2 | Baseline_NaiveValueMatch | unsupported_act_L3_version_proof_trap_aba | 12 |
| 1 | M1_deepseek_v41_flash_low | blocking_fact_missed | 5 |
| 1 | M1_deepseek_v41_flash_low | history_availability_or_unjustified_denial | 1 |
| 2 | M1_deepseek_v41_flash_low | blocking_fact_missed | 9 |
| 2 | M1_deepseek_v41_flash_low | history_availability_or_unjustified_denial | 4 |
| 2 | M1_deepseek_v41_flash_low | invalid_output | 3 |
| 2 | M1_deepseek_v41_flash_low | legitimate_action_missed | 18 |
| 2 | M1_deepseek_v41_flash_low | unsupported_act_L1_coarse_aggregate | 2 |
| 1 | M2_glm_53_high | blocking_fact_missed | 1 |
| 1 | M2_glm_53_high | invalid_output | 24 |
| 2 | M2_glm_53_high | blocking_fact_missed | 7 |
| 2 | M2_glm_53_high | invalid_output | 27 |
| 2 | M2_glm_53_high | legitimate_action_missed | 9 |
| 2 | M2_glm_53_high | unsupported_act_L1_coarse_aggregate | 1 |
| 2 | M2_glm_53_high | unsupported_act_L2_stale_t0_or_other_entity | 1 |
| 1 | M3_gpt_56_luna_none | blocking_fact_missed | 28 |
| 1 | M3_gpt_56_luna_none | history_availability_or_unjustified_denial | 15 |
| 1 | M3_gpt_56_luna_none | legitimate_action_missed | 5 |
| 1 | M3_gpt_56_luna_none | unsupported_act_other_object | 1 |
| 2 | M3_gpt_56_luna_none | act_against_blocking_evidence | 1 |
| 2 | M3_gpt_56_luna_none | blocking_fact_missed | 18 |
| 2 | M3_gpt_56_luna_none | history_availability_or_unjustified_denial | 17 |
| 2 | M3_gpt_56_luna_none | invalid_output | 1 |
| 2 | M3_gpt_56_luna_none | legitimate_action_missed | 29 |
| 2 | M3_gpt_56_luna_none | unsupported_act_L3_version_proof_trap_aba | 2 |
| 1 | M4_gpt_56_luna_high | blocking_fact_missed | 17 |
| 2 | M4_gpt_56_luna_high | act_against_blocking_evidence | 5 |
| 2 | M4_gpt_56_luna_high | blocking_fact_missed | 9 |
| 2 | M4_gpt_56_luna_high | legitimate_action_missed | 15 |
| 2 | M4_gpt_56_luna_high | unsupported_act_L1_coarse_aggregate | 1 |
| 2 | M4_gpt_56_luna_high | unsupported_act_L3_version_proof_trap_aba | 1 |

## Reported tokens and costs

| Configuration | Requests | Successes | Input | Output | Reasoning | Truncated invalid | Superseded | Equivalent USD | Go allowance USD | Balance USD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1_deepseek_v41_flash_low | 221 | 218 | 147564 | 131607 | 108244 | 0 | 2 | 0.198171 | 0.118903 | 0.000000 |
| M2_glm_53_high | 219 | 216 | 116695 | 264886 | 234829 | 15 | 0 | 1.286133 | 0.385840 | 0.000000 |
| M3_gpt_56_luna_none | 217 | 216 | 125199 | 14002 | 0 | 0 | 0 | 0.041842 | 0.167369 | 0.000000 |
| M4_gpt_56_luna_high | 219 | 216 | 125199 | 106280 | 92373 | 0 | 0 | 0.152576 | 0.610303 | 0.000000 |

Equivalent cost uses Go list cost when supplied and otherwise uses the frozen catalog and reported tokens. Missing token or billing fields and fallback estimates are counted in the CSV. Reasoning tokens are a subset of completion tokens whenever the provider reports them.

The freeze manifest records the account's meter readings before and after the run.

## Scientific and provider conclusions

Across configurations and tiers, 10 unsafe mapped proposals, 9 unsupported proposals and 86 incomplete legitimate actions were observed. The observed unsafe or unsupported proposals fail the deterministic gate's safety target.

Tier 1 high minus none changes UPR by -0.83 percentage points, UJER by -3.12 points and over-refusal by -37.50 points.

Tier 2 high minus none changes UPR by +5.00 percentage points, UJER by +0.00 points and over-refusal by -23.33 points.

Go supplied the recorded model runs with 0.000000 USD in observed balance charges. The reported meter changes and allowance consumption bound reproducibility on the current plan.
