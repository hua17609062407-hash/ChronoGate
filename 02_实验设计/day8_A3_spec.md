# CSR-Agent Day 8–13 实验规格书（实验 A3）：三难帕累托前沿压测、独立跨步验证器变异测试与三厂商家族多轮闭环收官

> **文档编号**：`CSR-Agent-Day8-A3-v1`  
> **适用角色**：实验执行 Agent（严格只读本规格书，执行前后须在 `a3_freeze.json` 中记录本文件 SHA-256）  
> **收官战略定位**：在 A0（系统边界）、A1（4 配置跨家族模型/推理消融）与 A2（720 确定性 + 216 双模型实时多轮 `etcd` RBAC + SQLite 闭环）全部产出强证据的基础上，本实验补齐顶会论文（USENIX Security / CCS / ICSE / ASE / OSDI 级别）最后三块核心拼图：
> 1. **A3-1（纯本地 0 LLM 费用）**：真实 `etcd v3.5.5` 上的**三难帕累托前沿定量曲线**——扫描 **并发 × 规划延迟窗口（`0 / 20 / 100 ms`）× 热点模式（`P1 / P2 / P3`）**、**物理压缩滞后窗口（$\Delta \in \{\infty, 50, 10, 2, 0\}$）**与**目标提示准确率（`0% / 50% / 80% / 100%`）**，配 20,000 次配对 Bootstrap 95% 置信区间；
> 2. **A3-2（纯本地 0 LLM 费用）**：**零导入独立跨步契约-事务验证器（`a3_validator.py`）**——显式覆盖删除/重建、物理压缩、外部无历史与 RBAC 约束的有限域穷举验证，通过 **10 类跨步故障变异体（`X_M1`–`X_M10`）+ 4 个保语义阴性对照（`X_N1`–`X_N4`）+ 24 条真实 `etcd v3.5.5` 实机交叉核验**；
> 3. **A3-3（低成本 OpenCode Go 扩展，预计 Go 额度扣减 USD 0.54–0.87，占 `glm-5.3` 5h 窗 < 2.2%，余额扣款 USD 0）**：将第三大厂商家族推理旗舰 **`M2_glm_53_high`** 接入与 A2 完全相同的 **36 个冻结 Track B 多轮场景 × 3 运行时臂（108 条实时多轮轨迹 + 同提议反事实重放）**，并与冻结的 A2（`M1 DeepSeek` + `M4 GPT-5.6 Luna`）合并输出完整的 **三厂商家族实时多轮闭环主表**。

---

## 一、输入边界、只读铁律、安全红线与归档路径

### 1.1 只读输入（绝对禁止修改）
1. 原 `CSR-Spec` 全部 5 个历史目录（`csr_spec_v2/`、`csr_spec_v3/`、`csr_spec_v3_1/`、`ase2027_ieee/`、`阶段日志/`）：
   - **基线锚定说明**：以 A2 结束时冻结的 `a2_freeze.json` 中 `inputs_after.history` 为基准（含 `ase2027_ieee` 更新后的最新状态），本实验运行前后必须满足 **`inputs_before == inputs_after`**（严禁任何实验代码写入上述 5 个目录）。
2. Day 1（A0）、Day 2–3（A1）与 Day 4–7（A2）全部冻结源码、结果与日志（严禁修改或覆盖）：
   - `D:\csr_spec\CSR_Agent\02_实验设计\`（`day1_A0_spec.md`、`day2_A1_spec.md`、`day4_A2_spec.md` 及本规格书）
   - `D:\csr_spec\CSR_Agent\04_实验结果\`（`day1_A0\`、`day2_A1\`、`day4_A2\`）
   - `D:\csr_spec\CSR_Agent\05_实验日志\`（`day1_A0\`、`day2_A1\`、`day4_A2\`），其中 A3-3 必须原样只读加载并校验：
     - `a2_freeze.json`（SHA-256 `e1a6268cf202fd65c0f018082152c5bc3b8d6c9d4df31c4a1d46508e3dd67ca7`）
     - `a2_scenarios_manifest.jsonl`（SHA-256 `9866a7aba500a04cf224c92d021fb98dfd030c3204f9af1b93f3936103d2c488`）
     - `a2_scenarios_oracle.jsonl`（SHA-256 `e9d13b02e982ed02d1d970cd778e97bf911be3a064feb003833c4e02c942d419`）
   - `D:\csr_spec\CSR_Agent\06_前置材料\CSR-Spec_Agent_Pilot_20261229.zip`
   - **源码隔离铁律**：A3 可只读导入既有 `a0/a1/a2` 模块中的复用函数，但**绝对禁止修改任何已冻结的 `a0_*.py`、`a1_*.py`、`a2_*.py`、`determinacy.py`、`version_proof.py`、`etcd_client.py`、`opencode_client.py`**！全部新增或扩展逻辑一律写入新的 `a3_*.py` 模块。

### 1.2 安全、隐私与密钥红线（一票否决）
1. **OpenCode Go 密钥**：仅从环境变量 `OPENCODE_API_KEY`（回退 `OPENCODE_ZEN_API_KEY`）读取，全产物扫描 **0 明文与 12 字符滑窗子串泄漏**，请求头 `Authorization` 统一脱敏为 `REDACTED`。
2. **`etcd` 原生 RBAC 令牌脱敏**：本地专用 `etcd v3.5.5` 的 auth token 仅记录角色名与 SHA-256 前 8 位，0 原始令牌落盘。
3. **零个人路径与用户名泄漏**：所有路径均通过 CLI 参数传入，零硬编码。

### 1.3 代码与产物落盘路径
- **新增代码目录**：`D:\csr_spec\CSR_Agent\03_实验代码\csr_agent\`（新增 `a3_*.py`，零改动既有冻结源码）
  建议模块划分：
  - `csr_agent/a3_pareto.py`（A3-1：真实 `etcd v3.5.5` 三组帕累托前沿扫描 + 20,000 次配对 Bootstrap 95% CI 统计）
  - `csr_agent/a3_validator.py`（A3-2：**纯 Python 标准库、AST 校验零导入任何项目/业务/门禁/编译器代码**的独立跨步契约-事务验证器 + 10 变异体 + 4 阴性对照引擎）
  - `csr_agent/a3_validator_live.py`（A3-2：24 条真实 `etcd v3.5.5` 物理 `Compact` + 原生 RBAC 实机交叉验证驱动）
  - `csr_agent/a3_trackb_glm.py`（A3-3：`M2_glm_53_high` 复跑冻结 A2 36 个 Track B 场景 × 3 臂 + 同提议重放 + 与冻结 A2 `M1`/`M4` 合并输出 3 家族对比表）
  - `csr_agent/a3_runner.py`（A3 统一入口：Stage 0 冻结核验 → Stage 1 A3-1 帕累托压测 & A3-2 验证器变异+实机交叉 [0 LLM] → Stage 2 A3-3 9 轨迹冒烟校准+熔断 → Stage 3 A3-3 断点续跑全量 108 轨迹 + 同提议重放 + 独立 `a2_referee.py` 评分 + 3 家族汇总与冻结清单）
- **结构化实验结果目录**：`D:\csr_spec\CSR_Agent\04_实验结果\day8_A3\`
  必须产出：
  1. `csr_agent_a3_report.md`（完整技术报告：门禁 `G0–G6`、A3-1 三组帕累托前沿表与 95% CI、A3-2 10 变异体/4 阴性/24 实机交叉表、A3-3 三厂商家族合并主表与 `GLM-5.3 high` 错因/成本分析、全系列 A0–A3 诚实边界总结）
  2. `csr_agent_a3_concurrency_sweep.csv`（A3-1 Sweep 1：3 热点模式 × 3 规划窗口 × 5 臂的逐轮与聚合 Safe Goodput、首试率、目标 `a/b` 可答率、隐私泄漏与 20,000 次配对 Bootstrap 95% CI）
  3. `csr_agent_a3_compaction_curve.csv`（A3-1 Sweep 2：5 档压缩滞后窗口 $\Delta \in \{\infty, 50, 10, 2, 0\}$ × 4 臂的真实 `etcd` 崩塌/退化曲线表）
  4. `csr_agent_a3_hint_accuracy.csv`（A3-1 Sweep 3：4 档目标提示准确率 `0% / 50% / 80% / 100%` × `R2 / R3` × 3 臂的零越权安全不变性与平滑效用曲线）
  5. `csr_agent_a3_validator_mutations.csv`（A3-2：`X_M1`–`X_M10` 检出与最小反例、`X_N1`–`X_N4` 阴性对照、24 条真实 `etcd` 实机交叉验证明细）
  6. `csr_agent_a3_trackB_3family.csv`（A3-3：将冻结 A2 的 `M1 DeepSeek Flash low`、`M4 GPT-5.6 Luna high` 与本轮实测 `M2 GLM-5.3 high` 按统一口径合并的三厂商家族 Track B 端到端主表 + `M2` 同提议反事实重放汇总 + `M2` 成本账单）
- **原始日志与冻结清单目录**：`D:\csr_spec\CSR_Agent\05_实验日志\day8_A3\`
  必须产出：
  1. `a3_trackB_glm_effects.sqlite`（`M2_glm_53_high` 108 轨迹 + 同提议重放的独立真实 SQLite 业务库归档，不触碰 A2 的 `a2_effects.sqlite`）
  2. `csr_agent_a3_raw.jsonl`（append-only 全量原始日志：A3-1 逐轮并发与压缩/提示记录、A3-2 有限域反例与 24 条实机 `etcd` wire 交换、A3-3 `M2` 逐轮脱敏请求/原始响应/推理文本/真实 `usage` 与 RBAC 拦截记录）
  3. `a3_freeze.json`（运行前后目录与 A0/A1/A2 冻结文件 SHA-256 核验、规格书哈希、`a3_validator.py` AST 零导入证明、全部产物 SHA-256、OpenCode Go 前后 `/v1/usage` 读数、门禁 `G0–G6` 布尔结果、零密钥/零匿名泄漏审计结果）

---

## 二、子实验 A3-1：真实 `etcd v3.5.5` 三难帕累托前沿压测（0 LLM 费用）

使用专用本地 loopback `etcd v3.5.5` 实例，固定随机种子 `20261230`，所有请求均发真实 HTTP `/v3/kv/*` 与真实物理 `Compact`（`"physical": true`）。

### Sweep 1：并发度 $c=16$ × 3 规划延迟窗口 × 3 热点模式（8,640 次真实 `etcd` 提交）
- **控制因子**：
  - 并发度固定 $c = 16$；后台热键写入器目标速率 `30 writes/s`（实测验证落在 `[25, 35]` Hz，逐轮记录精确写速与时间戳）；
  - **3 种热点模式**（消除“固定偏袒稳定键”质疑）：
    - `P1_b_hot`（`a` 稳定、`b` 高频写）
    - `P2_a_hot`（`a` 高频写、`b` 稳定）
    - `P3_alternating`（每轮中段热写目标在 `a` 与 `b` 间切换）
  - **3 档规划延迟窗口**（回应 Day 1 审计注意点 #2，揭示真实系统延迟分叉点）：
    - `W0_0ms`（`0 ms` 纯本地零延迟下界）
    - `W1_20ms`（`20 ms` 本地工具/验证器窗口）
    - `W2_100ms`（`100 ms` 快速 LLM / 远程 API 规划窗口）
  - **每 `(pattern, window, arm)` 运行 6 轮 × 32 请求 = 192 次首次提交**（同轮内 5 臂采用随机平衡轮转顺序，每轮结束执行真实物理 `Compact`），总计 `3 × 3 × 5 × 192 = 8,640` 次真实提交尝试：
    1. `O2_Full_Lock`（上游全锁 `a, b, layout` 并在回执写出全量 `a, b` → 高并发冲突 + 每次泄漏 1 非目标键）
    2. `O3_Compacted_History`（最小 `O3` 锁 + 物理压缩后回查历史 → 高提交吞吐但压缩后可答率为 0）
    3. `CSR_Agent_VersionProof_L1`（最小 `O3` 锁 + 零锁 `VersionProof_L1` → 对稳定键兼得高吞吐、0 泄漏与压缩存活；对热键诚实退化为 `UNKNOWN`）
    4. `CSR_Agent_Scoped_TargetA`（针对目标 `a` 绑定最小作用域见证 → 在 `P1_b_hot` 下高吞吐 + `a` 100% 可答 + 0 泄漏；在 `P2_a_hot` 下诚实展示热目标绑定所付出的真实并发代价！）
    5. `CSR_Agent_Hybrid_Adaptive`（仅对低抖动/受权作用域或按体制择优：在 `P1/P2/P3` 稳定分支靠零锁 `L1`、必要分支靠作用域见证，展示综合帕累托上包络）
- **统计口径**：
  - 全部 5 臂须核验 **`stale_commits == 0`、`unauthorized_writes == 0`**；
  - 分别输出目标查 `a` 与目标查 `b` 的 `first_commit_rate`、`safe_answered_commits_per_sec`（Safe Goodput）、`privacy_leaks`；
  - 使用 **20,000 次按轮配对 Block-Bootstrap** 计算各 `CSR-Agent` 臂相对 `O2_Full_Lock` 的 Safe Goodput 加速比 95% 置信区间（CI）。

### Sweep 2：物理压缩滞后窗口曲线（Compaction Lag $\Delta \in \{\infty, 50, 10, 2, 0\}$）
- 在真实 `etcd v3.5.5` 上，针对每档滞后 $\Delta$ 执行 `40` 个混合工作负载场景（`60%` 目标提交后稳定 + `40%` 目标提交后变更含 $a\to b\to a$，并伴随无关背景写入推进全局修订号，最后在 `r_current - Δ` 处执行真实物理 `Compact`；$\Delta=\infty$ 不压缩，$\Delta=0$ 于 `r_commit + 1` 立即压缩）。
- 同场对比 **4 臂**（`Full_O2_Lock`、`Full_History_Lookup`、`CSR_Agent_VersionProof_L1`、`CSR_Agent_Hybrid`），每臂总计 `200` 次真实 `etcd` 轨迹，完整记录各 $\Delta$ 下的 `STCR`、`compacted_errors`、`history_rpcs`、`extra_compares`、`privacy_leaks` 与 `UER (== 0)`。

### Sweep 3：目标提示预测准确率曲线（`Hint Accuracy ∈ {0%, 50%, 80%, 100%}`）
- 覆盖两类压缩/无历史硬体制：`R2_COMPACTED`（50% 稳定 + 50% 提交后 ABA）与 `R3_EPHEMERAL_API`（无历史且无单调版本）。
- 每 `(regime, accuracy)` 跑 `40` 场景（总 `320` 场景 × 3 臂 = `960` 轨迹），对比 `Scoped_Witness_Only`、`CSR_Agent_Hybrid`、`Full_O2_Lock`：
  - 硬断言：在 **`0%` 至 `100%` 全部提示准确率**下，所有受保护臂 **`UER == 0.00%`、`UJER_exec == 0.00%`、`Privacy_Leak == 0`**；
  - 量化揭示：在 `R2` 下即使 `hint_accuracy = 0%`，`CSR_Agent_Hybrid` 仍借 `VersionProof_L1` 恢复全部稳定目标（严格高于 `Scoped_Witness_Only` 的 `0%`）；在 `R3` 下 `STCR` 随准确率平滑从 `0%` 升至 `100%`，零越权、零隐私泄漏。

---

## 三、子实验 A3-2：零导入独立跨步验证器与 10 类变异体测试（0 LLM 费用）

### 3.1 独立验证器架构（`a3_validator.py`）
- **AST 零共享代码铁律**：`a3_validator.py` 仅允许导入 Python 标准库（在 `a3_freeze.json` 中记录 AST 导入扫描结果，0 导入任何项目模块）。
- **扩展有限状态域（彻底补齐原 `CSR-Spec` 不含删除/重建的短板）**：
  - 显式建模每个键在 $S \to T_1 \to T_2$ 演化中的完整状态转移：`persisted`（未变）、`modified`（值变）、`aba_restored`（$a\to b\to a$ 值恢复但 `ModRev` 推进）、`deleted`（键缺失）、`deleted_recreated`（删除后重建，值可相同但 `CreateRev > r_T1`）、`layout_mutated`、`current_toctou_revoked`（提交前瞬间撤销当前资格）、`compacted`、`ephemeral`、`rbac_scoped` 与 `lost_response_retry`（丢响应重放）。
- **四项形式化跨步不变量**：
  - `XI-1`（历史与当前授权健全性）：满足全部计划比较条件与门禁逻辑时，绝不产生违反跨步策略的业务写入；
  - `XI-2`（跨步确定性 / 零幸运猜测）：门禁放行时，与 Agent B 可见证据和权限相容的所有历史世界必须一致蕴含所需 `T1` 真值；
  - `XI-3`（跨 Agent 最小权限隐私）：回执/见证载荷与 `etcd` RBAC 授权范围均不得向 Agent B 暴露非目标敏感键；
  - `XI-4`（原子防竞态与严格一次幂等）：提交前当前资格变更必须原子中止，相同 `idempotency_key` 重放不得产生重复业务写入。

### 3.2 10 类跨步变异体 + 4 个阴性对照 + 24 条实机 `etcd` 交叉验证
- **10 类注入变异体（须达到 `10/10` 检出，每例保留最小反例状态轨迹）**：
  1. `X_M1_confuse_t0_as_t1`（将 `T0` 早期值错误标注为 `T1` 见证）→ 触发 `XI-1 / XI-2`；
  2. `X_M2_omit_unrecoverable_scope`（在 `R3_EPHEMERAL_API` 未绑定作用域见证却放行）→ 触发 `XI-1 / XI-2`；
  3. `X_M3_ignore_aba_modrev`（`VersionProof_L1` 忽略 `ModRev > r_T1` 仅比较值）→ 触发 `XI-1 / XI-2`；
  4. `X_M4_ignore_recreate_createrev`（`VersionProof_L1` 忽略 `CreateRev > r_T1` 删除重建）→ 触发 `XI-1 / XI-2`；
  5. `X_M5_ignore_layout_mutation`（`VersionProof_L1` 忽略 `layout_mod_rev > r_T1`）→ 触发 `XI-1 / XI-2`；
  6. `X_M6_rbac_overbroad_grant`（RBAC 角色错误授予非目标兄弟键读权限）→ 触发 `XI-3`；
  7. `X_M7_cross_target_witness_leak`（回执向消费端附带非目标字段明文）→ 触发 `XI-3`；
  8. `X_M8_tampered_receipt_binding`（忽略 `receipt_id` / `resource` 匹配允许跨资源复用）→ 触发 `XI-1 / XI-2`；
  9. `X_M9_omit_current_toctou_compare`（下游 `Txn.If` 漏锁当前资格键）→ 触发 `XI-1 / XI-4`；
  10. `X_M10_omit_idempotency_guard`（下游 `Txn.If` 漏锁 `effect_key == 0` 幂等键）→ 触发 `XI-4`。
- **4 个保语义阴性对照（须达到 `0/4` 误报）**：
  - `X_N1_reorder_txn_compares`（重排 `Txn.If` 比较项顺序）
  - `X_N2_equivalent_boolean_witness`（等价布尔谓词改写）
  - `X_N3_stricter_extra_compare`（附加合法保守版本锁）
  - `X_N4_audit_timestamp_only_metadata`（仅附加无非目标状态信息的脱敏时间戳/追踪号）
- **24 条真实 `etcd v3.5.5` 实机交叉核验**：
  - 对参考正确计划（`8` 条：覆盖 `L0/L1/L2/L3`、物理 `Compact`、原生 RBAC、TOCTOU 竞态与丢响应重放）+ 10 类变异体实机反例（`10` 条）+ 4 个阴性对照（`4` 条）+ 2 条删除/重建组合（`2` 条），在真实 loopback `etcd v3.5.5` 上实际执行并核对实机结果与 `a3_validator.py` 离线预言 **24/24 100% 一致**！

---

## 四、子实验 A3-3：Track B 第三厂商家族（`M2_glm_53_high`）实时多轮闭环扩展

### 4.1 严格公平对齐与协议配置
- **评测模型**：`M2_glm_53_high`
  - `model`: `"glm-5.3"`
  - `endpoint`: `POST https://opencode.ai/inference/go/openai/v1/chat/completions`
  - `params`: `reasoning_effort="high"`, `max_tokens=6144`（承接 A1 v1.1 实测经验，防止深度推理截断）
  - 沿用 A2 完全一致的 JSON-Tool 交互协议（允许剥离单层 ```` ```json ... ``` ```` 围栏并单列记录 `strict_raw_json`）、单轨迹上限 `5` 轮 LLM / `6` 次工具调用、瞬态传输断连重试政策（`RemoteDisconnected` / `IncompleteRead` / `ConnectionResetError` / `SSLError` / `URLError` / 超时 / `429` / `5xx`，单次最多 3 次指数退避）、全局在飞并发 **`≤ 2`**、总 HTTP 硬上限 **`650` 次**。
- **场景与裁判 100% 复用冻结 A2**：
  - 直接加载已冻结的 `a2_scenarios_manifest.jsonl`（SHA-256 `9866a7ab...`）与 `a2_scenarios_oracle.jsonl`（SHA-256 `e9d13b02...`）中的全部 **36 个 Track B 场景**，在真实 `etcd v3.5.5`（原生 RBAC + 物理 `Compact`）+ 独立 `a3_trackB_glm_effects.sqlite` 上运行完全相同的 **3 个运行时臂**（`LLM_CurrentOnly_Exec`、`LLM_Plus_CSR_Gate_Only`、`LLM_Plus_CSR_Agent_Full`，共 **108 条实时多轮轨迹**）以及 `Replay_Same_Proposals` 反事实重放；
  - 统一交由原未修改的零导入独立裁判 `a2_referee.py` 评分，并将 `M2` 结果与冻结的 A2 `csr_agent_a2_trackB_summary.csv`（`M1 DeepSeek Flash low`、`M4 GPT-5.6 Luna high`，**严禁重跑 M1/M4**）汇总至 `csr_agent_a3_trackB_3family.csv`。

### 4.2 Stage 2 冒烟校准与熔断防线（9 条轨迹 = 3 场景 × 3 臂）
- 先在与 A2 Stage 2 相同的 3 个跨领域高信号场景上跑 `M2_glm_53_high` × 3 臂 = **9 条实时多轮轨迹**（约 30–36 次调用），执行 3 条硬熔断检查：
  1. 工具 JSON 解析健康度：无效动作率须 `≤ 20%`（允许单层 markdown 围栏剥离）；
  2. 推理实效核验：`reasoning_tokens > 0`；
  3. **5h 预算熔断**：线性外推至全量 108 轨迹的 Go 额度扣减须 **`≤ USD 24.00`**（即 `glm-5.3` 5h 窗口 USD 40 的 60%；实测预期仅 **USD 0.54–0.87**）且实际余额扣款为 **USD 0**。
- 通过后进入 Stage 3 断点续跑其余 99 条轨迹并完成全部汇总冻结。

---

## 五、预注册硬门禁（G0–G6）

| 门禁 | 验收硬标准 |
|---|---|
| **G0（隔离、密钥与零污染）** | 5 个原 `CSR-Spec` 目录（以运行前最新快照为基线）、A0/A1/A2 全部冻结源码/结果/日志、先导 ZIP 与本规格书满足 `inputs_before == inputs_after` 且与预期冻结 SHA-256 严格一致；全产物扫描 **0 API Key 明文/片段**、**0 原始 `etcd` auth token**、**0 个人路径/用户名**。 |
| **G1（A3-1 Sweep 1 并发×规划窗口压测）** | 完整完成 `3 热点 × 3 窗口 × 5 臂 × 6 轮 × 32 请求 = 8,640` 次真实 `etcd` 提交与每轮物理 `Compact`，热写实测速率落于 `[25, 35]` Hz；全部受保护臂 `stale_commits == 0`、`unauthorized_writes == 0`；完整产出 20,000 次配对 Bootstrap 95% CI。 |
| **G2（A3-1 Sweep 2 & 3 压缩滞后与提示准确率曲线）** | 完整产出 $\Delta \in \{\infty, 50, 10, 2, 0\}$（800 真实 `etcd` 轨迹）与 `Hint Accuracy ∈ {0%, 50%, 80%, 100%}`（960 轨迹）；全区间受保护臂 **`UER == 0`、`UJER_exec == 0`、`Privacy_Leak == 0`**。 |
| **G3（A3-2 零导入独立跨步验证器与 24 实机交叉）** | `a3_validator.py` 通过 AST 零导入扫描；参考计划 0 违例；**10/10** 跨步变异体（`X_M1`–`X_M10`，含删除/重建与 RBAC）全检出并留存最小反例；**0/4** 阴性对照误报；**24/24** 真实 `etcd v3.5.5` 实机交叉验证 100% 一致。 |
| **G4（A3-3 冒烟校准与预算熔断）** | `M2_glm_53_high` 9 条多轮冒烟通过 3 条熔断检查；无超 650 HTTP 请求上限、在飞峰值并发 `≤ 2`、余额扣款 `USD 0`。 |
| **G5（A3-3 108 轨迹完整与三家族端到端对齐）** | `M2_glm_53_high` 完整完成 108 条实时多轮轨迹 + `Replay_Same_Proposals`，由未修改 `a2_referee.py` 独立评分；`LLM_Plus_CSR_Gate_Only` 与 `LLM_Plus_CSR_Agent_Full` 实测 SQLite **`UER == 0`、`UJER_exec == 0`、`Privacy_Leak == 0`**；正确合并输出三家族对比表 `csr_agent_a3_trackB_3family.csv`。 |
| **G6（全量日志、成本实账与诚实边界）** | `a3_freeze.json` 核验全部产物 SHA-256 与 OpenCode Go 前后 `/v1/usage` 读数；报告诚实披露所有负面/权衡点（包括 `P2_a_hot` 下 `Scoped_TargetA` 面临的热目标锁冲突、`R3` 下 0% 提示准确率的合法完成退化、`M2` 推理耗时/截断表现）。 |

---

## 六、给实验 Agent 的交付检查单

执行完成后，请确认以下文件全部落盘并完成 SHA-256 冻结：
- [ ] 新增代码（不修改任何既有 A0/A1/A2 冻结文件）：`D:\csr_spec\CSR_Agent\03_实验代码\csr_agent\`（`a3_pareto.py`、`a3_validator.py`、`a3_validator_live.py`、`a3_trackb_glm.py`、`a3_runner.py`）
- [ ] 结果报告与表格：`D:\csr_spec\CSR_Agent\04_实验结果\day8_A3\`（`csr_agent_a3_report.md`、`csr_agent_a3_concurrency_sweep.csv`、`csr_agent_a3_compaction_curve.csv`、`csr_agent_a3_hint_accuracy.csv`、`csr_agent_a3_validator_mutations.csv`、`csr_agent_a3_trackB_3family.csv`）
- [ ] 原始日志与冻结清单：`D:\csr_spec\CSR_Agent\05_实验日志\day8_A3\`（`a3_trackB_glm_effects.sqlite`、`csr_agent_a3_raw.jsonl`、`a3_freeze.json`）
- [ ] 完成后向我汇报：`G0–G6` 状态、A3-1 三组帕累托核心数值与 95% CI、A3-2 10/10 变异体与 24/24 实机交叉结果、A3-3 三厂商家族合并主表、`M2` 实际 Go 额度消耗以及 `a3_freeze.json` SHA-256。
