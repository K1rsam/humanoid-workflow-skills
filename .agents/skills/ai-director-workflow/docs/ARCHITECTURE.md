# V2.9 Platform Invocation
当前默认运行模式为`platform_embedded_noninteractive`：平台注入时长/画幅，模型缺省为Seedance 2.0；全流程不发起参数追问或澄清对话。

# V2.14 Architecture

## V2.12 evolution strategy
V2.6.1已经具备：剧本真源、视觉圣经、参考拆解、Beat驱动分镜、Blocking、连续性、OTS、Eye Trace、Coverage Economy、摄影执行、原文追溯、抽卡时长和最终回炉。

真实动作抽卡暴露出的结构性问题不是“缺少更多动作形容词”，而是旧链路把动作设计放在分镜与摄影之后：**Skill11先锁机位，Skill12再锁摄影，Skill13最后才补一句动作。** 结果只能把“挥枪冲锋/激烈交战”拍得更漂亮，无法真正做到逐招因果、敌军锚点和战斗地理。

动作体系继续沿用Skill13双阶段导演；V2.13把Skill10A升级为Script-Only Spatial Coordinate & State Anchor，V2.14强化打击因果、受击身态与疼痛恢复。编号仍止于17，Skill17保持永远最后；总控加上插入式10A后共18个Skill模块。

Skill13双阶段为：
- `Skill13A` 在Skill10之后、Skill11之前完成战斗编舞预演；
- `Skill13B` 在Skill12之后完成逐招镜头绑定与连续性核验。

核心原则：**动作先存在，镜头再为动作服务；一招是一招，敌人有锚点，结果有因果，摄影不能替动作“制造兴奋”。**

## Ordered layers

### Layer A — source truth
Skills 01–02：剧本原子化与剧作理解。禁止提前写摄影Prompt。

### Layer B — project visual and scene context
Skills 03–04：母视觉圣经/Stage Look + 场景空间资产上下文。

### Layer C — timing, reference/previs and treatment
Skills 05–07：
- Skill05：先建立Temporal Beat Graph，计算整块floor/preferred/ceiling自然时长，再以最少必要卡数切分；平台15/30秒只作容器上限。
- Skill06：拆解外部导演模板/参考图/参考视频，生成role-bound visual targets和Shot Card蓝图。
- Skill07：在剧本真源上写导演Treatment。

### Layer D — actor direction and staging
Skills 08–10：
- Skill08：人物表演/对白micro-beat。
- Skill09：Blocking、world anchors、三人几何。
- Skill10：全剧/逐镜连续性与站位锁。

### Layer E0 — action choreography prepass（动作片段条件分支）
**Skill13A**：在Skill10冻结world-space之后，先完成combatant anchors、逐招动作原子、threat queue、路线、兵器/坐骑与伤势起始状态。动作先存在，镜头随后为动作服务。

### Layer E0.5 — Script-Only spatial coordinate/state anchor
**Skill10A**：非动作片段在Skill10后执行；动作片段读取Skill13A的位移/handoff后执行。它建立Ground-plane World X/Z、relation topology与ground-contact状态，把上一卡terminal canonical state确定性复制为下一卡start，并将后台坐标翻译成绝对自然语言。

### Layer E — camera grammar
Skill11：Storyboard-First导演分镜。
`Beat → visual owner → relationship/OTS → shot size → camera position → Eye Trace → Coverage Economy → cut`。

### Layer F — cinematography execution
**Skill12：DP Execution Pass。**
在Skill11已经确定“拍谁、从哪拍、怎么切”后，补足：
- lens intent / focal family / camera-subject distance；
- perspective / depth compression；
- focus choreography / rack focus；
- motivated light source map；
- CCT/exposure intent；
- scene physical state（雨/风/积水/头发衣物）；
- natural crop / edge framing；
- geometry visibility budget；
- screenplay-derived population policy；
- 可选source-supported sound bridge。

Skill12**不能改镜头顺序、人物world-space、对白、剧情和动作结果**。如果摄影执行物理上不成立，只能路由回Skill11。

### Layer G — action/VFX postpass
**Skill13B**：把PREPASS的逐招动作绑定到Skill11/12镜头，检查一招不重演、攻击/防守/接触/受力完整、兵器/伤势/坐骑/敌军状态连续，并输出Prompt动作编译包。

### Layer H — model execution
Skill14：把validated director + cinematography + action计划编译成Seedance独立执行Prompt。raw reference IDs、UI字段、后台数据不得进入直接Prompt。

### Layer I — read-only verification and scoring
Skills 15–16：完整性/连续性/摄影物理核验 → 三级评分。

### Layer J — final gate
**Skill17：唯一最终校准与交付Gate，永远最后。**
PASS+LOCKED内容不得被“为了更漂亮”自由重写；失败项精准回炉到责任Skill。

## Infrastructure, not Skills
- knowledge versioning
- stable IDs
- windowed episode execution
- checkpointing
- screenplay diff
- dependency-aware rework
- review-state propagation
- deterministic QA
- Golden Tests
- Director Shot Card view / result-to-target review overlay

## Core conflict priority
1. screenplay facts / event order
2. verbatim dialogue / key actions / outcomes
3. character/space/prop/action/emotion continuity
4. real duration / Seedance executability
5. performance / blocking / dramatic coverage
6. storyboard/editing grammar
7. cinematography execution / light / lens / focus / scene physics
8. DI/style/decorative atmosphere

摄影参数永远不能反过来破坏剧情和站位。


## V2.8.2 cross-skill state guards
- Skill08 creates Physical Capability Envelope and Joint Action Ownership.
- Skill10 persists physical capability, background motion tracks and action handoff state.
- Skill11 chooses cuts without rewinding action time.
- Skill13 runs choreography with Background Action Field and Exchange Progress Clock.
- Skill14 compiles physical limits, shot-local combat anchors, living background and absolute action-handoff text.
- Skill15 validates PHYSICAL_STATE_ACTION_CONFLICT / BACKGROUND_ACTION_FREEZE / BACKGROUND_MOTION_RESET / ACTION_TEMPORAL_REWIND / ACTION_DISTANCE_RESET.
- Skill17 stays immutable-last.

## V2.12 duration and cross-card guards
- Skill05 owns natural runtime, minimum necessary card count, split reasons, occupancy and whole-block inflation audit.
- Skills11/14不得因镜头数或Prompt长度膨胀剧情时长；15/30秒只作ceiling。
- Skill10A compiles absolute start/end anchor snapshots; Skill14 outputs `开镜状态锚点` and merges terminal state into the last shot.
- Skill15 hard-fails container-as-target, duration inflation/padding/over-segmentation and cross-card anchor resets.
- Skill16/17 may not average away duration or Handoff Equality hard failures.

## V2.14 impact/reaction guards
- Skill13 maintains Style Contrast Matrix, Exchange Causality 2.0, Impact Causality Window, Reaction Anatomy, Power Hierarchy and Pain/Recovery State.
- Skills08/11/12 preserve post-hit performance and keep attacker path, contact and first reaction readable without pre-contact anticipation or impact cutaways.
- Skill14 literalizes visible cause and consequence; Skill15/17 hard-fail pre-contact reaction, flat/generic response, erased hit state, random combo, style drift, power monotony and dominance without resistance.
