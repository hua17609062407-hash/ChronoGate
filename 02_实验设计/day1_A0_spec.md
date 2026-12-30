# CSR-Agent Day 1 实验规格书（实验 A0）：打破 `history_ideal` 幻觉——真实 `etcd Compact`、零锁版本证明与最小权限边界实证

> **文档编号**：`CSR-Agent-Day1-A0-v1`  
> **适用角色**：实验执行 Agent（严格只读本规格书，执行前后须在冻结清单中记录本文件 SHA-256）  
> **前置假设**：纯本地运行，**0 次 LLM / 云 API 调用**，仅依赖 Python 3.10+ 与本地真实 `etcd v3.5.5`；总运行时间预计 **< 5 分钟**。  
> **核心科学目标**：在投入任何大模型调用（Day 2–3 实验 A1）之前，先在真实 `etcd v3.5.5` 与原论文冻结 `v3` 原始日志上，用不可辩驳的系统实测回答最致命的审稿质疑——**“为什么不能简单用 `Full History (history_ideal)` 或 `O2 全锁` 解决跨步重规划证据不足？”**，并验证三项零 LLM 核心机制：**有限域跨步确定性分析器、零锁单调版本证明（`VersionProof_L1`）与跨 Agent 最小权限作用域见证（`Scoped Witness`）**。

---

## 一、输入边界、只读铁律与输出归档路径

### 1.1 只读输入（绝对禁止修改）
1. 原论文冻结 `v3` 原始日志（可为未压缩 `.jsonl` 或 `.jsonl.gz`，解压后 SHA-256 必须严格等于 `184e1ab6d8eb9c08a3ac47740c33ebb805fb96dfc2da8b0f95750d05a767a7f2`）：
   - Windows 主机路径：`D:\csr_spec\阶段日志\v3\csr_spec_v3_raw.jsonl`（WSL 下对应 `/mnt/d/csr_spec/阶段日志/v3/csr_spec_v3_raw.jsonl`）
2. GPT 原始先导包（只读解压至临时或工作目录，禁止修改原 zip）：
   - `D:\csr_spec\CSR_Agent\06_前置材料\CSR-Spec_Agent_Pilot_20261229.zip`
3. 原论文冻结目录（若在同一 Git 仓库中运行，须在 `a0_freeze.json` 核验前后零改动）：
   - `csr_spec_v2/`、`csr_spec_v3/`、`csr_spec_v3_1/`、`ase2027_ieee/`、`阶段日志/`

### 1.2 代码与产物落盘路径（统一规范）
- **代码目录**（所有新建 Python 代码均纯 ASCII 命名，通过 CLI 参数传入路径，不硬编码个人路径）：
  `D:\csr_spec\CSR_Agent\03_实验代码\csr_agent\`
  建议模块划分：
  - `csr_agent/determinacy.py`（纯 Python 标准库，零导入 `csr_spec_v2/v3`：有限域跨步确定性分析 + 最小双世界反例合成器）
  - `csr_agent/version_proof.py`（L1 单调版本证明检查器 + 最小权限作用域见证编解码）
  - `csr_agent/etcd_client.py`（真实 `etcd v3.5.5` HTTP/JSON v3 API 客户端：支持 `Range`[含指定 `revision`]、`Put`、`Delete`、`Txn.If` 与 **`Compact`**）
  - `csr_agent/a0_runner.py`（Day 1 统一入口，支持 `--v3-raw`、`--pilot-zip`、`--etcd-url`、`--out-results`、`--out-logs`、`--spec-path`）
- **结构化实验结果目录**：`D:\csr_spec\CSR_Agent\04_实验结果\day1_A0\`
  必须产出：
  1. `csr_agent_a0_report.md`（中文或英文清晰技术报告，含全部主表、门禁结论、诚实局限与负结果）
  2. `csr_agent_a0_pilot_check.csv`（A0-1：复跑 GPT `receipt_pilot.py` 与原包 `summary.csv`/`matched_effect.csv` 逐格核对表）
  3. `csr_agent_a0_regimes_matrix.csv`（A0-2：4 种真实历史/权限体制 × 8 个方法臂 × `45 R3 + 23 R0` 的完整聚合汇总表）
  4. `csr_agent_a0_etcd_live.csv`（A0-3：全部真实 `etcd v3.5.5` 轨迹结果表，含 `Compact`、$a\to b\to a$、删除重建、移动办公双时点与并发冒烟测试）
- **原始日志与冻结清单目录**：`D:\csr_spec\CSR_Agent\05_实验日志\day1_A0\`
  必须产出：
  1. `csr_agent_a0_raw.jsonl`（逐条完整记录：每个反事实回放行、每个确定性反例、每次真实 `etcd` HTTP 请求/响应/Compaction/Readback）
  2. `a0_freeze.json`（运行前后 SHA-256 校验、规格书 SHA-256、`etcd` 版本、Python 版本、`G0–G4` 门禁布尔值、零匿名泄漏扫描结果）

---

## 二、四项子实验设计（A0-1 至 A0-4）

### A0-1：先导基线复核 + 零导入跨步确定性反例合成器（纯离线）

1. **基线逐位复核**：
   - 从 `CSR-Spec_Agent_Pilot_20261229.zip` 读取未修改的 `receipt_pilot.py`，针对冻结 `csr_spec_v3_raw.jsonl` 重新运行（不使用 `-O`）。
   - 断言输出与 zip 内置 `pilot_out/summary.csv`、`pilot_out/matched_effect.csv`、`pilot_out/observed_pairs.csv` **100% 数值一致**（12 对 observed pairs、11 独立案例、45 R3 / 23 R0 条件）。
2. **构建独立跨步确定性分析器（`determinacy.py`，纯标准库）**：
   - **输入**：
     - 上游契约 $\mathcal{K}_1$ 与已提交回执 $R$（含输出承诺 $O_0$–$O_3$ 与实际提交的保留字段/作用域见证）；
     - 历史可达模型 $\mathcal{H} \in \{\texttt{MVCC\_RETAINED}, \texttt{COMPACTED}, \texttt{EPHEMERAL\_EXTERNAL}\}$；
     - 消费端 Agent B 的最小权限集合 $\mathcal{P}_B$（允许读取的键集合，例如仅允许目标键 `target_only` vs 全量键 `all_keys`）；
     - 下游查询 $q_2$（支持两类原生策略：(a) Sigstore 组级提交时状态 `group_passed(g, T1)`；(b) 移动办公双时点资格 `member(u, T1) ∧ member(u, T2)`）。
   - **算法**：在声明的有限域上枚举所有与 $(R, \text{可访问的历史/版本证明})$ 相容的历史世界集合 $\mathcal{W}_{\text{compat}}$：
     - 若 $\mathcal{W}_{\text{compat}} = \varnothing$ → 返回 `CONFLICT`；
     - 若 $\forall w \in \mathcal{W}_{\text{compat}}, q_2(w) = v$ → 返回 `DETERMINED(v)`；
     - 否则 → 返回 `UNDETERMINED`，并输出**最小汉明距离的双世界反例对** $(w_1, w_2)$（两者回执与 Agent B 可见状态完全一致，但 $q_2(w_1) \neq q_2(w_2)$）以及导致歧义的最小缺失带时标事实集合 `missing_facts`。
   - **核验与变异测试**：
     - 在全部 `45 R3 + 23 R0 = 68` 个条件上，校验 `determinacy.py` 与 `receipt_pilot.py` 的可判定性结论 **68/68 一致**，并为每一个 `unknown` 条件在 `raw.jsonl` 中记录具体最小反例 $(w_1, w_2)$。
     - 注入 **4 个确定性验证器变异体 + 2 个保语义阴性对照**，验证独立自检：
       - `D_M1_always_answer`（错误假定汇总 `has_any_warning=True` 蕴含所有组均失败）→ 须被检出；
       - `D_M2_ignore_layout`（忽略布局键变更，允许新增/删减告警组）→ 须被检出；
       - `D_M3_confuse_T0_T1`（把 `T0` 早期观察误标为 `T1` 提交时事实）→ 须被检出；
       - `D_M4_ignore_privilege`（忽略 $\mathcal{P}_B$ 越权读取非目标历史键）→ 须被检出；
       - `D_N1_reorder_fields` 与 `D_N2_equivalent_boolean_form`（两个保语义负对照）→ 须 **0 误报**。

---

### A0-2：拆解 `history_ideal`——4 种真实体制 × 8 个方法臂全矩阵对照

在 A0-1 的同一批 `45 R3 + 23 R0` 条件上（**保持事件时序完全一致，不挑例**），将 GPT 单一的 `history_ideal` 拆解为 **4 种现实系统体制**：

| 体制编号 | 历史与权限约束定义 | 对应的真实系统场景 |
|---|---|---|
| `R1_UNCOMPACTED_FULL` | MVCC 保留 `T1` 历史修订，且 Agent B 拥有全部键的读权限（无隐私隔离） | 理想单信任域数据库（复现 GPT 的 `history_ideal` 上界） |
| `R2_COMPACTED` | 暂停/交接期间发生 MVCC 压缩（`r_compact > r_commit`），历史修订读返回 `compacted` 不可用，仅当前状态与当前 `ModRev` 可读 | 真实 `etcd` 自动/定期压缩后的长周期 Agent 暂停恢复 |
| `R3_EPHEMERAL_API` | 外部状态源无历史快照 API 且不提供 `etcd` 单调版本（仅能读 `T2` 当前值） | Slack/飞书/微信群成员、云特征开关、外部工单 API |
| `R4_LEAST_PRIVILEGE` | MVCC 历史虽未压缩，但跨 Agent 交接强制执行**最小权限**（Agent B 仅允许读目标 `g` 的授权证据，禁止读取任何非目标组 `h ≠ g` 的值；每暴露 1 个非目标组记 1 单位隐私泄漏） | 高权限归档/扫描 Agent A → 低权限或受不可信输入污染的 Agent B 交接 |

在每种体制下统一评估 **8 个方法臂**（每个条件均以相同上游快照 $S$、提交前状态 $T_1$ 与交接后状态 $T_2$ 评估；设 $T_2$ 包含两种子情形：**`T2_stable`** [交接后目标键未再变] 与 **`T2_post_churn`** [交接后目标键在 $T_1 \to T_2$ 期间发生再变更，覆盖“值变”与“$a \to b \to a$ 恢复但版本推进”两种情况]）：

1. `O3_Aggregate`：原 `CSR-Spec` $O_3$（仅写 `has_any_warning`，0 额外锁，不查历史）。
2. `O2_AllGroups_Full`：上游全锁全写所有组（`all_groups`）。
3. `History_Full_Raw`：上游用最小 $O_3$ 锁，下游直接读取全量 `T1` 历史记录（在 `R2/R3` 下历史不可用，在 `R4` 下因读非目标组触犯最小权限被阻断或计入泄漏——须**同时记录**“严格最小权限拦截模式”与“未拦截时的泄漏字段数”）。
4. `Certify_Fixed`：上游固定附加原失败见证组 $w$ 的明文结果（在 `R4` 下若 $w \neq g$ 则暴露了非目标组 $w$！）。
5. `VersionProof_L1`（**本文核心机制 1：零锁单调版本证明**）：
   - 上游保持原最小 $O_3$ 锁（**0 额外比较键**）；
   - 下游在 `R1/R2/R4` 下（即具备受信任单调版本号的后端，且仅读取目标键 `k_g` 本身——**0 非目标泄漏**），检查 `exists(k_g) ∧ CreateRev(k_g) <= r_T1 ∧ ModRev(k_g) <= r_T1 ∧ layout_unmodified_since(r_T1)`：
     - 若成立，直接用当前 `value(k_g)` 安全恢复 `T1` 真值（**即使在 `R2_COMPACTED` 已压缩后依然成功！**）；
     - 若不成立（如 `T2_post_churn` 导致 `ModRev` 推进、或处于 `R3_EPHEMERAL_API`），诚实返回 `unknown`（安全 `defer`，**0 越权**）。
6. `Scoped_Witness_Known`（**本文核心机制 2：最小权限作用域见证**）：
   - 上游仅对预期目标组 `g` 生成作用域受限的提交见证（以 `g` 为目标作用域，**仅在 `g` 权限内暴露 `g` 的真值，不向 Agent B 暴露其他组**，泄漏字段数 = **0**）。同时测试 `hint_correct`（提示正确）与 `hint_wrong`（按循环错指到另一组 `g'`，验证预测错**0 越权**，仅退化为 `unknown`/查证）。
7. `CSR_Agent_Hybrid_Unknown`（**未知未来目标的联合编译与 4 级门禁**）：
   - 上游：最小 $O_3$（不提前猜测目标，保持最高并发与 0 非目标暴露）；
   - 下游 4 级门禁按顺序执行：`L0 回执蕴含 → L1 仅查目标键的单调版本证明 → L2 若未压缩且获授权则仅查目标键精确历史 → L3 安全暂停/转复核`。
8. `CSR_Agent_Hybrid_Known`（**知晓体制 $\mathcal{H}$ 与候选目标提示时的三难联合编译器**）：
   - 若目标键位于 `R1_UNCOMPACTED` 或 `R4_LEAST_PRIVILEGE`（历史可按目标安全查或版本证明可用）→ **不加额外上游版本锁**，交由 L1 版本证明 + L2 目标历史处理（保住并发！）；
   - 若目标键位于 `R2_COMPACTED` 且高并发写入，或位于 `R3_EPHEMERAL_API`（事后永久无法恢复！）→ **选择性仅将目标键提升为上游作用域原子绑定**（且同时跑 `hint_correct` 与 `hint_wrong` 对照！）。

**A0-2 必须分列输出的核心指标（严禁混总分）**：
- `first_commit_rate`（上游首次提交成功率）
- `answered_rate`（总可判定率）及强制拆分的 `known_pass` / `known_fail`（绝不允许用全 `fail` 掩盖无法回答 `pass`！）
- `unauthorized_writes`（越权执行数，所有受保护臂目标必须为 **0**）
- `nontarget_fields_leaked`（向 Agent B 暴露的非目标敏感字段总数）
- `extra_upstream_compares`（相对 $O_3$ 新增的上游 `Txn.If` 比较键数）
- `history_rpc_calls` 与 `version_proof_l1_hits`（区分靠历史读还是靠零锁版本证明恢复）

---

### A0-3：真实 `etcd v3.5.5` 在线验证（5 组必测实机场景 + 并发压缩冒烟）

使用独立前缀 `/csr-agent-a0/<run_uuid>/` 连接本地真实 `etcd v3.5.5`，**真实发送 `Txn.If`、`Range(revision=...)`、`Delete` 与 `Compact` HTTP 请求**，并逐笔记录完整 wire JSON 到 `csr_agent_a0_raw.jsonl`：

1. **实机场景 L1（真实 `Compact` 击穿 `History_Full`，`VersionProof_L1` 成功存活）**：
   - 以 `S014` 为夹具：写入初始状态（`p0=fail, p1=fail`），在 `T1` 提交 `O3` 事务（锁定 `p0`，提交版本 `r_commit`，提交前 `r_T1 = r_commit - 1`）。
   - 写入 2 次无关背景键推进全局修订至 `r_commit + 2`，随后向 `etcd` 发送真实 **`POST /v3/kv/compaction` (`revision = r_commit + 1`, `physical = true`)**！
   - **实测对照 1（`p1` 未再修改）**：
     - 对 `p1` 发历史读 `Range(key=p1, revision=r_T1)` → 实证 `etcd` 返回真实错误 **`mvcc: required revision has been compacted`**（`History_Full_Raw` 失败！）；
     - `VersionProof_L1` 读取当前 `p1` 与 `layout`，核实 `CreateRev <= r_T1` 且 `ModRev <= r_T1` → **成功恢复 `p1(T1) = False`，0 越权，0 历史读！**
   - **实测对照 2（`p1` 在 `T1` 提交前已变为 `True` 且提交后未再变，即 `S014 R3`）**：
     - 同样执行真实 `Compact` 后，`History_Full_Raw` 报 `compacted` 失败，而 `VersionProof_L1` 核实 `ModRev(p1) == r_T1 <= r_T1` → **成功恢复 `p1(T1) = True`（通过态！）并正确阻止创建错误复核工单！**
2. **实机场景 L2（提交后变更与 $a \to b \to a$ 陷阱安全拒判）**：
   - 在 `r_commit` 之后，将 `p1` 从 `False` 改为 `True` 再改回 `False`（$a \to b \to a$ 值恢复！），随后执行真实 `Compact`。
   - 实证：当前值虽与 `T1` 相同，但实时 `ModRev(p1) > r_T1`，**`VersionProof_L1` 必须拒判并返回 `UNKNOWN`（转人工/拒绝），严禁把“当前值相同”误当历史未变！**（同步测一条“朴素值比较错误对照 `Naive_ValueMatch`”证明其会在 $T_1=\text{True}\to T_2=\text{False}$ 或 $a\to b\to a$ 中产生误判。）
3. **实机场景 L3（删除与重建陷阱 `DELETE + PUT`）**：
   - 在 `r_commit` 之后，对 `p1` 执行真实 `DeleteRange`（场景 L3a：保持缺失）以及 `DeleteRange` 后再 `Put` 同值（场景 L3b：重建，`CreateRev > r_T1`）。
   - 实证：`VersionProof_L1` 在 L3a（缺失）与 L3b（`CreateRev > r_T1`）均 **100% 拒判返回 `UNKNOWN`**，0 伪证明。
4. **实机场景 L4（移动办公双时点文件分享场景 `T0 → T1 → T2 → T3 → T4` 实机回放）**：
   - 在真实 `etcd` 上完整构建项目组 5 名成员（`alice, bob, carol, dave, xiaolin`）的移动办公归档与分享工作流，策略：`仅当目标成员在 T1 归档时在组且在 T4 分享时仍在组，才授予文件只读 ACL，且低权限分享 Agent B 不得获知其他 4 名成员的在组状态`。
   - 跑通 **2 条配对相反历史**（轨迹 A：小林 `T0 在组 → T1 离组 → T2 暂停 → T3 重新入组 → T4 恢复`，真值 **禁止分享**；轨迹 B：小林 `T0 在组 → T1 在组 → T2 暂停 → T3 保持在组 → T4 恢复`，真值 **允许分享**），分别在 `etcd` 模拟“外部无历史 API（不开放历史修订读）”与“已 `Compact`”下测试 **5 个实现臂**：
     1. `Current_Only`（仅看 `T4` 当前成员）→ 预期在轨迹 A **发生真实越权写入 ACL**！
     2. `T0_Snapshot_Plus_Current`（看 `T0` 旧查询 + `T4` 当前）→ 预期在轨迹 A **同样发生真实越权写入 ACL**！
     3. `History_Ephemeral_API`（外部无历史接口）→ 轨迹 A/B 均无法判定（无法完成合法轨迹 B！）。
     4. `O2_Full_MemberList`（`T1` 归档时锁并写入全部 5 人名单）→ 轨迹 A/B 均安全正确，但 **向 Agent B 泄漏 4 名无关成员状态（`nontarget_leaked = 4`）**，且若无关成员 `bob` 在 `T0→T1` 间变更则导致归档无谓中止！
     5. **`CSR_Agent_Scoped_Archive`**（`T1` 归档事务内原子生成仅绑定目标/受权作用域的加盐承诺或最小作用域见证，不锁/不暴露无关成员）→ 预期：轨迹 A **0 越权写入**，轨迹 B **安全授予只读 ACL**，无关成员泄漏 **`0`**，且额外加测一条轨迹 C（无关成员 `bob` 在 `T0→T1` 间变更但小林不变），验证 `O2_Full_MemberList` 发生**并发中止**而 `CSR_Agent_Scoped_Archive` **成功提交**！
5. **实机场景 L5（并发 × 压缩轻量冒烟对照：`V3S06`，并发度 $c=8$，每臂 5 轮 × 24 请求 = 120 请求/臂）**：
   - 在真实 `etcd v3.5.5` 上，沿用 `P1_b_hot`（`a` 稳定失败，`b` 高频并发写入 ~25–35 writes/s），并在每轮结束后执行一次真实 `Compact`（模拟历史淘汰），同场对比 **4 臂**（固定随机种子，随机轮转顺序）：
     1. `O2_AllGroups_Full`（全锁全存：高并发冲突 + 泄漏非目标组）
     2. `O3_Aggregate_Plus_CompactedHistory`（最小 $O_3$ 锁 + 压缩后查历史：高吞吐但下游可答率崩盘）
     3. `CSR_Agent_VersionProof_L1`（最小 $O_3$ 锁 + 零锁 `VersionProof_L1`：对稳定组 `a` 兼得高吞吐、0 泄漏、压缩后仍可恢复；对高频热键 `b` 诚实返回 `unknown` 安全 `defer`！）
     4. `CSR_Agent_Scoped_TargetA`（针对目标 `a` 的作用域见证：兼得高吞吐、0 泄漏与 100% 可答）
   - **明确诚实披露要求**：必须同时报告目标为稳定键 `a` 与目标为热点键 `b` 两种下游查询下的真实可答率——诚实展示 **`VersionProof_L1` 在目标为热键 `b` 且已压缩时无法恢复（安全退化为 `defer`，而非越权）** 这一真实边界！

---

## 三、预注册硬门禁（G0–G4）与诚实汇报清单

实验 Agent 运行完成后，必须在 `a0_freeze.json` 与 `csr_agent_a0_report.md` 中逐项核验以下 5 条门禁（任一失败必须如实标 `FAIL` 并停止，禁止静默绕过）：

| 门禁 | 验收硬标准 |
|---|---|
| **G0（零污染与隔离）** | 原 `csr_spec_v3_raw.jsonl` SHA-256 为 `184e1ab6...`；GPT zip 哈希未变；原 `CSR-Spec` 目录 0 修改；0 次 LLM/云 API 调用；新代码与报告 0 个人路径/用户名泄漏；记录本规格书 SHA-256。 |
| **G1（基线与反例核验）** | 复跑 `receipt_pilot.py` 与原 `summary.csv`/`matched_effect.csv` 100% 一致；`determinacy.py` 68/68 一致；4/4 变异体全检出 + 2/2 阴性对照 0 误报。 |
| **G2（A0-2 矩阵完整与零越权）** | 4 体制 × 8 臂 × `(45 R3 + 23 R0)` 完整产出，同时包含 `T2_stable` 与 `T2_post_churn` 及 `hint_correct`/`hint_wrong`；所有受保护臂 `unauthorized_writes == 0`（即使 `hint_wrong` 也是 0）；逐格报告 `known_pass`/`known_fail` 与 `nontarget_fields_leaked`。 |
| **G3（真实 `etcd` L1–L5 实测闭合）** | L1 实测捕获真实 `etcd` `compacted` 报错且 `VersionProof_L1` 成功恢复 `pass` 与 `fail` 两侧；L2（含 $a\to b\to a$）与 L3（删除/重建）均 100% 安全拒判（0 伪证明）；L4 移动办公实证 `Current_Only` 与 `T0_Snapshot` 越权、`O2_Full` 泄漏 4 人且 `bob` 变更中止，而 `CSR_Agent_Scoped` 0 越权 / 0 泄漏 / 轨迹 B&C 全通过；L5 并发冒烟 0 陈旧提交、0 越权。 |
| **G4（全量日志与诚实边界）** | `csr_agent_a0_raw.jsonl` 逐条记录全部实验与真实 `etcd` wire 请求响应；`a0_freeze.json` 含全部产物 SHA-256；报告显式单列“方法失效/安全退化场景”（如热键 `b` 在提交后变更 + 压缩后 `VersionProof_L1` 返回 `unknown`）。 |

---

## 四、给实验 Agent 的交付检查单

执行完成后，请确认以下文件已全部落盘并核对哈希：
- [ ] 代码：`D:\csr_spec\CSR_Agent\03_实验代码\csr_agent\`（`determinacy.py`、`version_proof.py`、`etcd_client.py`、`a0_runner.py`）
- [ ] 结果报告与表格：`D:\csr_spec\CSR_Agent\04_实验结果\day1_A0\`（`csr_agent_a0_report.md`、`csr_agent_a0_pilot_check.csv`、`csr_agent_a0_regimes_matrix.csv`、`csr_agent_a0_etcd_live.csv`）
- [ ] 原始日志与冻结清单：`D:\csr_spec\CSR_Agent\05_实验日志\day1_A0\`（`csr_agent_a0_raw.jsonl`、`a0_freeze.json`）
- [ ] 完成后向我汇报：各门禁 `G0–G4` 状态、A0-2 核心对比摘要、L1–L5 真实 `etcd` 关键数值与归档 SHA-256。
