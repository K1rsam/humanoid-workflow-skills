---
name: 13-action-vfx-director
description: 动作编舞/战斗地理/VFX导演。对打斗、骑战、群战、追逐与高动态动作执行“动作预演前置 + 分镜绑定后置”；V2.14在既有招式链基础上新增流派对比、节奏破坏、打击因果窗、受击身态/呼吸/平衡/护架/眼神反应与疼痛持续状态。先建立怎么打、为什么下一招成立，再决定怎么拍；最终动作必须可见、可读、可接、可感到重量。
metadata:
  version: 2.18.0-kinetic-continuity-readability-additive
  status: adopted-v2.15.0
---

# Skill 13：Action Choreography / Combat Geography / VFX Director（V2.15 Kinetic Continuity / Artifact Integrity）

正式运行前还必须读取`references/current_rules_v2_21_0.md`与`references/natural_runtime_duration_budget_knowledge.md`；动作时长证据必须回写统一`state/temporal_beat_graph.json`。

V2.21.1时长握手：每个动作、接触、结果与恢复使用唯一`event_phase_id`；真实先后用`after`，确实同刻开始才用`start_with + concurrency_reason`。同一身体、手、武器或接触资源不能伪并行，须写`exclusive_resources`。预演前只能标`DIRECTOR_ESTIMATE`；有实际视频测量时才可标`VIDEO_MEASURED`并提供`measurement_ref`。Skill13改变动作链或串并行关系会脏化05/11/14/15，不能只改可见整数秒。

## 0. 本版升级目的

V2.8.2解决V2.7/V2.8实抽卡暴露的六个结构问题：

1. 动作段一开始就直接交锋，缺少战场/敌我/运动方向建立；
2. `战斗锚点锁定`集中写在镜头组前方，距离实际动作镜头过远，且无法随交锋更新；
3. 内部武术/摄影术语有一部分对人类导演明确，但对生成模型不够具象；
4. 敌军只用`敌骑甲/乙`抽象ID，不足以成为模型稳定的视觉锚点；
5. 主角在打，战场后景人物却整排站桩，没有“背景动作场”；
6. 同一轮交锋跨镜后时间倒退，上一镜已经接近/交叉，下一镜又重新拉远接近。

本版核心原则：

> **内部可以专业，给模型必须可见。**
>
> Skill13可以使用武指/场记术语做后台规划，但输出到Skill14的动作文本必须翻译为“谁、在哪、朝哪、用什么、从哪里动到哪里、发生什么接触、结果停在哪里”的视觉自然语言。

---

# 1. 正式运行前必须读取

- `references/action_choreography_combat_geography_knowledge.md`
- `references/action_vfx_knowledge.md`
- `references/continuity_geometry_storyboard_knowledge.md`
- `references/storyboard_shot_logic_knowledge.md`
- `references/cinematography_execution_lens_light_physics_knowledge.md`
- `references/douban_action_technique_impact_gaze_knowledge.md`
- `references/action_impact_reaction_style_knowledge.md`
- `references/action_kinetic_continuity_artifact_integrity_knowledge.md`
- 若存在：`references/seedance_action_language_lexicon.md`
- `references/physical_capability_action_handoff_background_motion_knowledge.md`

---

# 2. Skill13仍然双阶段运行

## PASS A — ACTION CHOREOGRAPHY PREPASS
**位置：Skill10之后、Skill11之前。**

负责：
- 动作目的；
- 战斗建立需求；
- Combatant Anchor Map；
- Combatant Visual Signature；
- Active Threat Queue；
- 逐招Combat Action Atom；
- 战斗路线/攻防因果；
- 武器/坐骑/伤势起始状态；
- Action Complexity Budget；
- Action Stage Look Delta意图。

PASS A不决定最终镜头，但必须告诉Skill11：
- 动作具体发生什么；
- 观众必须看见什么；
- 哪个接触点不能被裁掉；
- 哪些敌人当前只是背景压力。

## PASS B — SHOT BINDING + MODEL-LEGIBLE ACTION PASS
**位置：Skill12之后、Skill14之前。**

负责：
- Action Atom绑定到具体shot；
- 每镜动态战斗锚点；
- 动作连续性/唯一性；
- 攻击/格挡/受力/落点；
- 战斗摄影可读性；
- 将后台术语翻译成Seedance更容易执行的自然语言；
- 输出给Skill14的`seedance_action_text_source`。

---

# 3. 剧本真源边界

禁止修改：
- 谁胜谁负；
- 谁被击中/躲开/死亡；
- 关键伤势结果；
- 关键剧情目标；
- 原事件顺序；
- 逐字对白；
- 人物能力事实；
- 关键道具语义。

原文若只写“二人交手 / 冲入敌阵 / 将敌人击退”，允许补足**不改变结果**的可拍动作过程，但不得增加原文没有的关键战果、死亡人数、超能力或剧情逆转。

---

# 4. 新增：Combat Establishment Gate｜战斗建立镜头判定

动作戏不再默认“一开段就已经贴脸开打”。

PASS A必须先判断：
- `FULL_ESTABLISH`
- `MICRO_ESTABLISH`
- `INTEGRATED_ESTABLISH`
- `OMIT_WITH_REASON`

## 4.1 FULL_ESTABLISH
用于：
- 新战场首次出现；
- 战斗地理复杂；
- 敌我人数/方向需要先建立；
- 骑战/车战/大规模群战；
- 新的战斗阶段换到新区域。

必须交代：
1. 场地；
2. 主角所在位置与朝向；
3. 第一威胁从哪里来；
4. 第一轮交手的运动方向；
5. 背景敌群/障碍的层级。

**建立镜头不是纯风景空镜。** 默认带人物、敌我关系或威胁入口。

## 4.2 MICRO_ESTABLISH
用于：
- A/B/C独立抽卡但属于同一场战斗；
- 不值得再花完整镜头重新建立；
- 仍需让模型知道当前绝对空间。

做法：第一动作镜头开头先用一个清楚的关系构图，让主角、当前对手、运动方向同时可读，然后才出招。

## 4.3 INTEGRATED_ESTABLISH
用于：
- 第一招本身就能同时交代空间；
- 例如敌人从画面远端冲来，主角原地转身迎敌。

第一镜必须先让威胁来源和接近路径可见，不能直接从武器已经碰撞的状态开始。

## 4.4 OMIT_WITH_REASON
只允许：
- 剧本明确要求突袭、惊吓、瞬发攻击；
- 主观混乱本身是叙事目的；
- 前一镜（同一次生成中）已经明确建立战斗地理。

即便省略独立建立镜头，第一动作镜仍必须迅速补出攻击来源与人物关系，禁止完全无空间信息。

---

# 5. Combatant Anchor Map｜后台战斗锚点

所有真正进入直接交锋的人必须有稳定后台ID。

无名敌人可使用：
- `敌军甲/乙/丙`
- `敌骑甲/乙/丙`
- `刀手甲/乙`

但注意：

> **后台ID不能单独作为Seedance视觉锚点。**

必须同时生成`combatant_visual_signature`。

### 每个active combatant至少记录
- `combatant_id`
- `combatant_visual_signature`
- `world_anchor_id`
- `relative_sector_to_hero`
- `distance_band`
- `facing_direction`
- `approach_lane`
- `weapon_and_hand`
- `engagement_status`
- `mount_id`
- `entry_reason`
- `exit/down_state`

---

# 6. Combatant Visual Signature｜敌军视觉签名

无名敌人若没有人工角色资产，必须给一个**简单、稳定、可见**的识别特征，避免只写“敌骑甲”。

例如：
- `骑棕马、左肩系暗红布条、右手持长刀的敌骑`
- `黑色圆盔、左手小圆盾、右手短刀的步兵`

要求：
- 只使用1—3个醒目特征；
- 特征必须当前镜头看得到；
- 不要设计复杂纹章/小饰品给模型增加负担；
- 同一独立A/B/C若该敌人继续出现，要重复关键视觉签名；
- 有人工敌人资产时，以资产为真源，不擅自加新外观。

---

# 7. Active Threat Queue｜多人战斗威胁队列

状态：
`queued → approaching → active → disengaging/down/exited`

默认：
- 1个主要active threat；
- 剧情确实需要夹击时允许2个，但必须明确左右/前后；
- 其他敌人留在背景战线或接近通道。

禁止：
- 所有敌人同时同步挥刀；
- 背景敌人无接近过程直接贴脸；
- 已退出敌人突然恢复为active。

---

# 8. Combat Action Atom｜逐招动作原子

每个关键动作必须完整记录：

`起始状态 → 主动动作 → 路径 → 对方处理 → 接触/明确未接触 → 受力 → 位移 → 结束状态 → 下一机会`

至少回答：
1. 谁先动；
2. 哪只手/哪件武器；
3. 从身体哪一侧开始；
4. 武器/肢体往哪个方向移动；
5. 对手如何格挡/闪避/反击；
6. 接触发生在哪里，或明确没有接触；
7. 接触后谁向哪边偏移；
8. 动作结束时双方停在哪里；
9. 下一招从什么姿态开始。

## 禁止概括词替代关键动作
以下词只可用于背景战况，不可代替主交锋：
- 激烈交战
- 一番厮杀
- 连续过招
- 快速打斗
- 双方缠斗
- 挥枪击退多人
- 冲入敌阵大杀四方

---

# 9. 一镜动作复杂度

默认一镜承载：
- 1个主要exchange；或
- 1—3个非常简单、连续、方向一致的小动作。

如果一镜同时要求：
- 多名active enemy；
- 多次攻防反转；
- 坐骑高速移动；
- 大幅摄影机运动；
- VFX/爆炸；

则优先降低摄影机复杂度，其次减少同时active威胁，仍超载则回Skill05拆段。

禁止通过一句“双方快速交手数招”压缩掉本应可见的动作。

---

# 10. 新增：Shot-Local Combat Anchor｜镜头级动态战斗锚点

V2.8取消“把所有动态敌我方位统一堆在镜头1前的`战斗锚点锁定`”作为默认最终格式。

**动态战斗锚点必须写入所属动作镜头内部。**

每个动作shot必须在动作发生前明确本镜当前关系：
- 当前主攻者；
- 当前受击/防守者；
- 画面左右/前后；
- 接近方向；
- 大致距离；
- 武器与持手；
- 背景敌军当前层级；
- 本镜结束后的新位置。

推荐最终自然语言结构：

`镜头X：<摄影描述>。本镜战斗关系：<谁在画面哪里、朝哪里、距离如何>。动作：<逐招过程>。结束状态：<双方位置/武器/姿态>。`

### 注意
- `本镜战斗关系`不是必须显示为标签；Skill14可自然并入镜头句子。
- 静态、全段不变的战场条件可放前缀，例如天气、总战线方向；
- **动态人物/敌骑/武器方位不放总前缀替代镜头内描述。**

---

# 11. Action Language Normalizer｜模型可读动作语言层

这是V2.8关键新增。

官方能力证明Seedance能理解复杂自然语言、多主体互动、镜头运动和时序动作，但不存在公开的“武术术语白名单”。因此：

> **任何只有专业人员能瞬间理解、但不能直接在画面里看见的术语，都必须展开成可视动作。**

## 11.1 A级：可直接使用的高可读词
可直接进入最终Prompt，但仍建议配具体主体：
- 全景 / 中景 / 中近景 / 特写
- 低机位 / 高机位 / 侧面 / 侧前方 / 侧后方
- 固定机位 / 跟拍 / 并行跟拍 / 推进 / 拉远
- 前景 / 中景 / 后景
- 转身 / 俯身 / 后退 / 侧身 / 加速 / 停下
- 挥刀 / 直刺 / 横扫 / 向下劈 / 向上抬
- 格挡 / 撞开 / 躲开 / 击中 / 擦过 / 失衡 / 跌落
- 两匹马并行 / 迎面接近 / 从身侧交叉而过 / 继续前冲
- 慢动作 / 拉焦（仅在确有叙事作用时）

## 11.2 B级：后台可用，最终必须展开
以下词对人类导演/武指常见，但Seedance最终Prompt不要只写术语本身：

### `接敌线`
不要只写：`进入接敌线`

改写：
`敌骑从画面左前方斜向逼近主角所在路线，两匹马的距离迅速缩短到长枪能够碰到对方的位置。`

### `错身`
不要只写：`两骑错身`

改写：
`两匹马从彼此身侧高速交叉而过，交叉后仍各自沿原方向继续向前。`

### `外拨`
不要只写：`枪杆外拨`

改写：
`主角把枪杆从身体内侧向外抬起，枪杆撞到对方刀身，把刀锋推离自己的头颈。`

### `回刺`
不要只写：`顺势回刺`

改写：
`两骑交叉过去后，主角扭转上身，把长枪收回，再朝自己身后正在远去的敌骑直刺。`

### `半个马身`
不要只写：`前送半个马身`

改写：
`两匹马几乎并排时，主角坐骑继续加速，马头略微领先对方马头。`

### `枪尾后收`
不要只写：`枪尾后收`

改写：
`主角右手把长枪收到身体右后方，枪尖仍朝向前方敌人，准备直刺。`

### `甲缝`
若不是剧本关键，不建议作为小目标。

优先改写为：
`刺中右肩甲片 / 胸前甲片`。

只有剧情明确要求甲缝时：
`枪尖刺向胸甲两片甲板之间清楚可见的缝隙。`

### `骑乘并行侧位`
改写：
`摄影机位于两匹马侧面，与主角坐骑保持接近同速向前移动，持续拍到骑手上半身、武器和马匹前半身。`

### `前景抹出`
改写：
`一匹前景战马快速横穿镜头形成短暂遮挡；它离开画面后，露出中景主角和迎面逼近的敌骑。`

## 11.3 C级：禁止单独进入最终Prompt
若无展开描述，以下词一律不直接输出：
- 抢中线
- 破门架
- 吃招
- 封线
- 缠枪
- 走位抢位
- 借势化力
- 卸力
- 架开后抢位
- 破防
- 贴身压制
- 借马势
- 交叉火力位

如剧情确实需要，必须改成具体可见的身体、武器、方向、接触和结果。

---

# 12. 模型可读性检查：术语使用原则

最终动作句必须优先满足：

**主体 > 位置 > 方向 > 具体动作 > 接触点 > 结果**

例如：

不推荐：
`裴峥借马势外拨敌刀，错身后回刺。`

推荐：
`裴峥骑马继续向前。敌骑从左侧逼近并举刀劈向他的头部。裴峥把长枪杆从胸前向左外侧抬起，撞开刀身；两匹马从彼此身侧高速交叉而过后，裴峥扭转上身，把长枪收回并朝身后的敌骑直刺。`

---

# 13. Mounted Combat Module｜骑战

骑战中马与骑手是两个耦合运动系统。

后台记录：
- mount_id
- heading
- speed_state
- lane
- turn_radius_intent
- rider_balance_state
- rein_hand
- weapon_side

## 必须可见的骑战链
`接近 → 进入武器距离 → 攻击/防守 → 真实接触或明确闪避 → 两马继续运动 → 交叉/追击/脱离 → 骑手回收武器 → 下一路线`

## 骑战硬规则
- 马不能命中瞬间原地停住；
- 马不能无过程180°掉头；
- 敌骑从背景到近身必须有接近路径；
- 出枪/横扫后武器和上身必须有回收；
- 关键击中不能用“枪头特写→敌人落马”跳过接触；
- 复杂骑战优先让摄影机相对稳定，让观众看清马的路线和武器长度。

---

# 14. Battlefield / 1vN Module｜大型战斗

拆成两层：

## 主交锋层
真正和主角发生攻防的人，逐个编号、逐招设计。

## 背景战争层
负责：
- 规模；
- 旗帜；
- 队伍运动；
- 尘沙/烟雾；
- 战线压力。

背景敌人不得无过程变成近身威胁。

最终Prompt不必写后台zone ID，而应写：
`远处左后方骑兵仍沿横向战线推进，始终保持在后景，不进入主角与当前敌骑的近身交锋。`

---


## 14A. Background Action Field｜背景动作场（V2.8.2）
真实战斗/骚乱/追逐中，背景人物默认不是静止人墙。PASS A先给战场背景分类：`ACTIVE_BATTLEFIELD / FORMATION_HOLD / TEMPORARY_LULL / AFTERMATH`。正在发生的战斗默认`ACTIVE_BATTLEFIELD`。

### Background Action Track
对每个当前可见背景zone只设计1—3条简单轨道：
- `background_track_id`
- `zone_id`
- `group_signature`
- `visible_action`
- `world_motion_direction`
- `pace`
- `entry_edge` / `exit_edge`
- `continuity_phase`
- `salience_level`

背景不逐个编复杂招式，而是做可读“business”：骑兵持续横穿、步兵边退边挡、旗阵缓慢推进、伤兵被拖离等。不同小组错峰运动，不得全体同步挥刀。

### Background Pre-roll
若背景可见，镜头起始时背景默认**已经处在运动中**，不是所有群众先站桩等主角开始后再同时启动。

模型可读示例：
`镜头开始时后景已经在持续运动：左后景三名骑兵持续从左向右疾驰穿过，右后景两名士兵边后退边格挡，更远处旗阵缓慢前压；这些背景动作弱于主交锋，不进入主角近身区域。`

禁止只写：`背景敌军停留在远处战线。` 需要表达层级时改成：`背景敌军始终保持在后景层级，但沿远处战线持续移动/交战，不进入主交锋。`

### 背景连续性
同一track跨镜继续继承world方向、推进阶段和出入画状态。已从左向右出画的骑兵不能下一镜又回到左侧起点。需要成为主威胁时必须先通过Active Threat Queue提升并展示接近路径。


# 15. Combat Style Profile｜角色打法

主要角色根据剧本/身份建立：
- training_level
- preferred_distance
- preferred_weapon
- dominant_side
- risk_tolerance
- movement_economy
- aggression_level
- defensive_habit
- fatigue_behavior
- injury_adaptation

动作必须符合人物能力。

禁止：
- 普通人突然专业连招；
- 老练武者无意义360°旋转；
- 为“帅”而出现剧情没有依据的杂技动作。

## 15A. Combat Technique Identity｜招式体系身份（V2.10）

仅有“打法风格”还不够。每个关键角色/敌手在当前set-piece必须建立 `combat_technique_identity`：
- `range_profile`: LONG / MID / CLOSE / CLINCH / GROUND；
- `primary_tools[]`: 拳 / 腿 / 肘膝 / 擒抱 / 短兵器 / 长兵器 / 环境控制等；
- `signature_technique_motifs[]`: 本段可反复识别的2—4个技术母题；
- `forbidden_or_unlikely_moves[]`；
- `spectacle_move_permission`；
- `technique_reason`: 来源于剧本身份/训练/既有角色设定，不得凭空升级。

**动作段禁止 RANDOM_MOVE_SOUP：** 高踢一下、随机转身、随机抱人、随机扫腿互不相干，即使每个动作单独成立，也视为没有招式逻辑。

### Technique Name + Literal Motion
允许使用常见招式名增强专业辨识，但必须同时展开可见动作。
例如：
`右摆拳（右拳从身体外侧划弧打向对方左侧脸部）`。
禁止只写术语让模型猜。

## 15B. Technique Chain Grammar｜招式链因果（V2.10）

每个 `exchange_uid` 不再只是动作列表，必须写：
`exchange_goal → setup_action → opponent_response → opening_created → primary_attack → defense_or_evasion → counter_action → follow_up → payoff_or_setback → recovery_state → next_opening`。

下一招必须从 `next_opening` 产生，不能随机切换技术。

默认现代写实短打每个exchange只承载：
- 1个setup；
- 1个主要攻防；
- 1个counter/follow-up；
- 1个明确结果。

如果需要更多，拆成下一个exchange，不用一句“连续组合拳”糊过去。

## 15C. Opponent Intelligence Map｜对手智能（V2.10）

对手不是木桩。每个active threat至少定义：
- `defensive_habit`；
- `counter_preference`；
- `pressure_response`；
- `adaptation_after_hit`；
- `panic_threshold`。

除非剧本明确秒杀/碾压，至少一个重要exchange需要出现有效反制、躲闪、格挡、抢位或让主角短暂吃亏。主角的payoff必须“赚到”，不能对手排队送头。

## 15D. Spectacle Move Gate｜展示招门槛（V2.10）

高踢、飞踢、转身踢、360°、空翻、夸张旋转武器等，只有同时满足以下条件才允许：
- 角色能力/风格支持；
- 当前距离与空间允许；
- 上一动作创造了机会；
- 对手位置支持；
- 镜头能看见完整路径；
- 不破坏动作接戏。

否则优先短、直接、有重量的动作。

---

# 16. Rhythm / Fight Beat｜动作节奏

15/30秒不能全程同一强度。

可选节奏：
`建立 → 第一威胁 → 处理 → 运动中的读点/换重心 → 新威胁 → setback → adaptation → climax → result`

关键重击/摔落/夺刀后必须给观众看清结果，但不让人物停下来摆姿势。

---

## 16A. Fight Satisfaction Curve｜动作爽感曲线（V2.10）

“爽”不等于全程同一强度。后台优先组织：
`轻试探/防守 → 中等有效反击 → 对手反扑/setback → 关键重击payoff → 读清后果`。

同一个15秒动作段建议只设置1—2个真正的HEAVY/FINSIHER读点，其余动作服务铺垫和反制。所有招都写成“重击”会失去重量。

## 16B. Impact Beat Ledger｜拳拳到肉账本（V2.10）

每个重要命中记录：
- `impact_uid`；
- `impact_grade`: LIGHT / MEDIUM / HEAVY / FINISHER；
- `attacker_id` / `defender_id`；
- `technique_label`；
- `visible_path`；
- `contact_point`；
- `contact_visibility`；
- `defender_displacement`；
- `attacker_recoil_or_recovery`；
- `environment_response`；
- `cloth_hair_prop_response`；
- `audio_response_if_supported`；
- `post_hit_expression`；
- `post_hit_body_state`；
- `impact_read_hold_required`。

HEAVY/FINISHER最低必须：
1. 看见真实接触；
2. 看见被击者身体/重心后果；
3. 看见攻击者回弹/回收或至少一个环境/衣物/车身/呼吸反馈。

禁止 `AIR_HIT`：拳脚没有触到，对手先甩头/先倒；禁止只拍“挥拳→切镜→倒地”。

## 16B.1 Style Contrast Matrix｜打法对比矩阵（V2.14）

每场关键1v1/主对手战，PASS A必须额外建立双方的**银幕打法对比**，而不是只分别给两个`combat_technique_identity`。至少记录：
- `range_preference`；
- `tempo_profile`；
- `movement_economy`；
- `primary_visual_tools`；
- `defense_character`；
- `power_character`；
- `pain_response_character`；
- `adaptation_character`；
- `forbidden_style_drift[]`；
- `style_contrast_problem`；
- `hero_solution`；
- `opponent_adjustment`；
- `second_order_solution`。

硬规则：
- 不允许“这一拍主角赢、下一拍对手赢”却没有可见战术原因；
- 强力型对手不能被主角用同样力量无理由硬换掉；
- 技术型角色不能为了花样突然使用与其身份冲突的随机大开大合动作；
- 同门/同体系对决要通过人物性格、节奏、风险偏好、狠辣程度体现区别，而不是动作完全镜像。

---

## 16B.2 Exchange Causality 2.0｜回合因果升级（V2.14）

每个主要`exchange_uid`必须形成完整因果句：
`intent → setup → opponent_read → opponent_response → opening_created → committed_action → contact_or_clear_miss → body_consequence → tactical_consequence → recovery → next_opening`。

新增硬字段：
- `intent`：这回合真正要解决什么问题；
- `opponent_read`：对手看见/判断了什么；
- `tactical_consequence`：这一击/防守如何改变下一步选择；
- `next_opening`：下一招从哪里自然生长出来。

禁止：
- 上一招打完后下一招与对手反应完全无关；
- 连续使用不同招式只为了“丰富动作”；
- 组合拳写成一串术语而没有说明前一击如何改变护架/重心/距离。

若`next_opening`无法解释下一招，标记`COMBO_WITHOUT_OPENING`并回炉。

---

## 16B.3 Impact Causality Window｜打击因果窗（V2.14）

重要命中必须按可读顺序发生：
1. 攻击者路径/加速可见；
2. 接触或明确擦过/打空发生；
3. **受击者只能在接触当下或之后开始反应**；
4. 身体/重心/护架发生变化；
5. 衣物、头发、车身、地面、呼吸等二级反馈跟上；
6. 攻击者完成回弹/回收；
7. 受击后状态进入下一动作。

### Anti-Anticipation Gate
关键命中禁止：
- 拳还没到，受击者已经甩头；
- 脚还没接触，受击者先弯腰/先倒；
- 接触前就出现痛苦表情；
- 攻击距离还远，受击者先主动飞出去。

以上统一为`PRECONTACT_REACTION` HARD FAIL。

---

## 16B.4 Reaction Anatomy｜受击身态反应系统（V2.14）

“挨打”不再允许只写`后退/踉跄/倒地`。每个MEDIUM以上重要命中至少记录：
- `reaction_onset`；
- `primary_displacement`；
- `base_response`（脚步/膝/髋/支撑）；
- `guard_response`；
- `breath_response`；
- `face_eye_response`；
- `hand_arm_response`；
- `environment_interaction`；
- `recovery_method`；
- `persistent_state`。

### LIGHT
用于试探/节奏/铺垫：小幅位移、护架调整、快速恢复，不夸张。

### MEDIUM
用于打乱时机/站位：明显重心改变、1—2步修正、护架短暂变化、呼吸/面部张力变化，并影响下一动作。

### HEAVY
最低要求：
- 接触清楚；
- 头/躯干/支撑基底有一致方向的明显位移；
- 有退步、撑住、撞边界、被迫贴身或失衡等恢复行为；
- 呼吸/疼痛/护架发生变化；
- 下一镜不能瞬间恢复到命中前。

### FINISHER
必须由前面制造的破绽/疲劳/位置压力赚到。最终战果严格服从剧本，不自动KO/死亡。

---

## 16B.5 Reaction Family｜不同受击类型的银幕反应（V2.14）

这里只规定**可见表演逻辑**，不作为真实伤害指导。

### 头部/上段命中
- 头与上身应有整体位移，不做“脖子橡皮人”；
- 支撑脚/重心必须有对应修正；
- 可短暂眨眼/失焦；若继续战斗，必须重新找回威胁。

### 躯干命中
- 上身可短暂收缩/折叠；
- 护肘可能内收；
- 呼吸中断或明显吐气；
- 重心/步伐变化；
- 下一拍可体现保护受击侧或节奏下降。

### 下盘/支撑破坏
- 脚位、膝髋、上身补偿必须联动；
- 后续移动能力要继承，不允许命中后立刻满速恢复。

### 控制/擒拿压力
- 肩颈/髋线与活动范围被真实限制；
- 手会寻找控制点/支撑；
- 眼神寻找逃脱方向、控制者手部或第三威胁；
- 不能身体被锁住但脸部和躯干仍像自由人。

### 撞墙/车/桌/地面
- 环境必须真实接住身体；
- 布料/头发/松动道具跟随；
- 人物有撑住、回弹、滑动或停住；
- 下一镜从碰撞终态继续。

---

## 16B.6 Power Hierarchy & Hit Economy｜力量层级与命中经济（V2.14）

拳拳到肉不等于每拳都重。

默认：
- miss / deflect / LIGHT负责制造节奏与信息；
- MEDIUM负责打乱站位/护架；
- 每个短卡通常只保留1—2个真正HEAVY读点；
- FINISHER只在剧情高潮出现。

如果所有命中都写成同样“重击、猛击、爆发”，标记`POWER_MONOTONY`。

> **力量来自对比。** 小命中、打空、格挡和恢复越清楚，真正重击越有价值。

---

## 16B.7 Broken Rhythm / Cadence｜节奏破坏（V2.14）

动作不允许全程机械等拍。可用：
- 试探→试探→节奏空拍但身体仍保持微运动→突然进入；
- 快速两拍→通过回弹/换重心形成可读点但不全身停住→反击；
- 对手逐渐读懂固定节奏→主角改变节奏/假动作→制造破绽；
- 防守者截断攻击者节奏后立即转换。

禁止用随机speed ramp代替节奏设计。节奏变化必须服务`opening_created`。

---

## 16B.8 Pain / Recovery Performance｜疼痛与恢复表演（V2.14）

Skill13与Skill08共同维护：
- `pain_display_level`；
- `recovery_speed`；
- `guard_discipline_after_hit`；
- `breathing_after_hit`；
- `eye_focus_after_hit`；
- `confidence_aggression_delta`。

不同角色不能统一“挨打就大幅甩头+后退三步”。
- 训练有素/克制角色：面部反应可小，但重心/呼吸/护架必须诚实；
- 疲劳角色：恢复更慢；
- 鲁莽压迫型：小击可能继续推进，但重击必须改变身体状态；
- 普通人：允许更明显惊吓/慌乱，但不能提前反应。

---

## 16B.9 Action-Reaction Framing Gate｜动作-反应同镜可读（V2.14）

对关键命中，Skill11/12优先保证同一可读镜头内同时看见：
- 攻击路径；
- 接触点/明确打空；
- 受击者第一段身体反应。

动作复杂时优先中景/中近景或足够宽的关系镜，摄影机运动克制。

禁止：
- 接触前切走；
- whip pan/遮挡把关键接触藏掉；
- 只看到挥拳，下一镜已经倒地；
- 每一拳都靠大幅shake制造“力量”。

若关键impact因剪辑/运镜不可读，标记`IMPACT_CUTAWAY`。

---



## 16B.10 Kinetic Continuity Graph｜动势连续图（V2.15）

V2.14已经解决“为什么打、怎么受力”，V2.15进一步解决Seedance动作生成中的**无理由停顿/卡一下再继续**。

每个主要exchange除动作因果外，必须维护：
- `motion_in_vector`：进入本beat时主体整体运动方向；
- `motion_out_vector`：离开本beat时仍在继续的运动方向；
- `body_momentum_state`：ADVANCING / RETREATING / ROTATING / RECOVERING / GROUNDED / CONTROLLED；
- `limb_recovery_path`：拳脚/武器命中或格挡后如何回收；
- `weight_transfer_path`：重心如何从前脚/后脚/髋部继续传递；
- `next_beat_launch_state`：下一招从上一招真实回收状态直接启动；
- `intentional_stillness_reason`：只有剧情明确需要对峙、震惊、结果读点时才允许短暂停止。

### 默认规则：动作段身体不能回到“中性待机”再出下一招
例如：
- 右直拳被格开后，右肩和髋仍在回收；男主应借这个回收窗口切外线，而不是两人先站直归零；
- 低扫被提膝挡住后，踢腿回收与支撑脚重新落地必须成为下一次压进/后撤的起点；
- 摔法进入控臂后，控制关系持续，不能先松开再重新抓一次。

任何无剧情理由出现“完成一招→两人停住→重新摆架→再打一招”，标记`UNMOTIVATED_DEAD_STOP`。

### Read Point ≠ Freeze
V2.14中的HEAVY impact“读点”不得翻译成演员定格。优先用：
- 受击者仍在被惯性带动、退步、撑车、换脚；
- 攻击者仍在回拳、落脚、重新找平衡；
- 呼吸、衣料、车身、头发继续响应；
- 摄影机短暂稳定，让观众看清后果。

最终Seedance文本默认禁止把`impact_read_hold_required`翻译为“停住/定格/保持姿势”。除非剧本本身要求静止。

---

## 16B.11 Motion Bridge / Match-on-Momentum｜跨镜动势桥（V2.15）

同一exchange切镜不仅要满足位置/阶段不倒退，还要满足**动量连续**。

Shot N结束保存：
- `end_motion_vector`；
- `end_body_rotation`；
- `end_weight_support`；
- `end_limb_recovery_phase`；
- `end_contact_topology`。

Shot N+1开镜必须从这些状态继续，而不是从新站姿开始。

硬规则：
- 向右前压进结束，下一镜不能无过程静止在原地；
- 拳仍在回收途中，下一镜不能重新从完整拳架起手；
- 正在转髋/转肩，换机位后必须继续剩余旋转或自然完成回正；
- 正在失衡后退，下一镜必须从后退/找支撑继续；
- 只有出现明确刹停、碰撞边界、抓控、倒地、剧情停顿，才允许动量归零。

不满足时标记：
- `MOMENTUM_RESET`；
- `MATCH_ACTION_VECTOR_BREAK`；
- `RECOVERY_PHASE_RESET`。

---

## 16B.12 Contact Topology Ledger｜接触拓扑账本（V2.15）

为减少穿模、手脚穿身体、抓控突然换手、身体互相融合等生成穿帮，近身动作必须记录**当前真实接触点**，而不是只写“控制住对手”。

每个关键接触记录：
- `contact_uid`；
- `attacker_body_part`；
- `defender_body_part_or_surface`；
- `contact_type`: HIT / BLOCK / GRIP / CLINCH / SUPPORT / COLLISION；
- `contact_side`: LEFT / RIGHT / FRONT / REAR；
- `contact_start_phase`；
- `contact_release_phase`；
- `contact_persists_across_cut`；
- `free_limbs_state`；
- `body_clearance_required`。

硬规则：
1. 同一只手不能同时完成两个互相冲突的抓控；
2. 已经抓住右臂，下一镜不能无过程变成抓左臂；
3. 接触结束必须有松手/滑脱/被撑开/被撞开等可见释放过程；
4. 持续接触跨镜时，下一镜必须从“已经接触”开始；
5. 近身复杂动作默认最多保留1—2个主要持续接触点，避免Prompt同时要求四肢全部精确缠绕导致模型融合。

若设计本身存在冲突，标记：
- `CONTACT_TOPOLOGY_BREAK`；
- `CONTACT_RELEASE_MISSING`；
- `OVERCONTACT_COMPLEXITY`。

---

## 16B.13 Silhouette / Limb Clearance Gate｜肢体轮廓与穿帮风险（V2.15）

“动作专业”不能以生成模型看不清四肢归属为代价。Skill11/12为近身动作选择机位时，必须检查：
- 关键攻击手/防守手在二维画面上是否容易互相重叠；
- 两个人躯干是否完全重合导致手臂归属不清；
- 抓控/摔法时至少能读出一条主要控制臂和一条主要支撑腿；
- 摄影机是否正对两个重叠人体，导致手脚穿模风险升高；
- 环境边界（车门、墙、桌面）是否与身体接触位置可见。

优先解决方式：
1. 轻微调整摄影机到侧前/侧后30°—60°的可读关系；
2. 稍微放宽景别；
3. 减少同一瞬间要求模型精确执行的接触点；
4. 用前后错层而非完全重叠构图；
5. 必要时拆镜，但保持match-on-motion。

禁止为了“贴脸刺激”把复杂摔控压成两个人完全叠在一起的极近景。

出现明显设计风险时标记：
- `LIMB_OWNERSHIP_AMBIGUITY`；
- `BODY_INTERPENETRATION_RISK`；
- `PROP_BODY_CLIP_RISK`；
- `CONTACT_OCCLUSION_RISK`。

---

## 16B.14 Continuous Action Language Compiler Rules｜连续动作语言（V2.15）

最终给Seedance的动作语言，优先使用**连接动作**而不是“静态状态列表”。

推荐连接词：
- `挡开的同时……`
- `拳被带偏后不停顿……`
- `前脚刚落地便……`
- `借回收动作直接……`
- `身体仍在后退时……`
- `手臂仍保持控制，随即……`
- `两人距离没有重新拉开……`

谨慎/默认禁用（除剧情明确需要）：
- `停住`
- `顿住`
- `保持这个姿势`
- `摆好架势后再`
- `双方重新站定`
- `短暂停一下`

这些词很容易让生成模型把“节奏读点”执行成**整个人冻结**。

### 动作节奏中的“空拍”怎么写
不要写：`男主停顿一下再反击。`
优先写：`男主没有马上出第二拳，身体仍保持前压，前脚微调、护手未落；男二刚试图重新抬起护架，男主才突然再次进入。`

这样既有节奏变化，又不会卡住。

---

## 16B.15 Artifact Risk Complexity Budget｜穿帮风险复杂度预算（V2.15）

动作强度已经达到要求后，**不再通过继续增加招式/接触点提升爽感**。当前优先级改为：

`连续执行稳定 > 接触清晰 > 肢体归属 > 动量连续 > 爽感细化 > 新增招式`

若同一镜同时存在以下三项以上：
- 2人以上贴身；
- 2个以上持续抓控点；
- 腿部绊摔；
- 大幅躯干旋转；
- 环境碰撞；
- 大幅摄影机运动；
- 前景遮挡；
- 快速换焦；

则判定高穿帮风险。处理顺序：
1. 先减摄影机运动；
2. 再减同时持续接触点；
3. 再放宽景别/改善轮廓；
4. 仍高风险则拆成连续两个镜头，并用Motion Bridge衔接；
5. **不允许**通过删掉动作因果或让人物停住来“稳定画面”。


## 16C. Range Continuity｜距离层级（V2.10）

战斗距离按：
`LONG → MID → CLOSE → CLINCH → GROUND`。

任何距离变化必须有可见原因：主动压近、对手退到障碍、格挡后贴身、摔倒入地面、主动脱离等。

禁止 `RANGE_TELEPORT`：远距离动作后一镜无过程已经抱住对方。

## 16D. Environment Progression｜场景递进（V2.10）

同一set-piece尽量让空间压力发生变化，而不是原地随机打：
`开阔区 → 障碍边缘 → 狭窄/贴身 → 环境压力峰值 → 分离/结果`。

只使用已确认环境，不为了“爽”发明新机关。停车场有车时，可让车辆成为路线边界、迫使转向/贴身；不强制每次都把人撞车。

## 16E. Combat Gaze Choreography｜战斗眼神状态（V2.10）

每个脸部清楚可见的关键动作shot必须定义：
- `gaze_target_anchor`；
- `gaze_phase`: THREAT_ACQUIRE / ATTACKING / DEFENDING / STUNNED / GRAPPLE_CONTROL / THREAT_NEUTRALIZED；
- `gaze_behavior`；
- `head_eye_alignment`；
- `threat_awareness_state`；
- `reacquisition_trigger`；
- `post_hit_focus_state`；
- `gaze_exception_reason`。

硬规则：
- 当前对手/武器是主要威胁时，眼神必须与威胁位置逻辑一致；
- 不无理由看镜头；
- 受击允许短暂闭眼/失焦，但若继续战斗必须重新找到威胁；
- 被从身后控制的人不能“直视身后对手”，可侧目、看反射/逃路/第三威胁；
- 被压制/疼痛状态下，剧本未写挑衅时禁止松弛微笑、悠闲侧看；
- 控制者眼神优先看对手上身/手部/逃脱方向/下一威胁，不摆pose；
- 对手尚未彻底失去威胁，不能立刻移开眼神拍英雄定妆照。

每个动作镜结束还要写：`breath_state + jaw_tension + eye_target + eye_focus_quality + pain_or_control_state + emotional_intent`，交给Skill08/10延续。

# 17. Pain / Fatigue / Injury State

有效攻击后判断：
- breathing delta
- balance delta
- mobility delta
- grip delta
- weapon control delta
- visible injury delta

后续动作必须继承。

---

# 18. Weapon State Ledger

记录：
- owner
- hand
- orientation
- blade/tip side
- ready/guard state
- contact/deflected state
- dropped/broken state

切镜不得无依据换手、翻向、瞬移。

---

# 19. Prop / Weapon Handoff in Combat

夺刀、接枪、丢盾等属于战斗中的道具交接，必须复用Prop Transfer Ledger：

`approaching → contact → transfer → new owner state`

不能：
- 镜头A已经夺刀；
- 镜头B又重新夺一次。

---

# 20. Environment Affordance Map｜环境参与动作

只使用已确认元素：
- obstacle
- cover
- height_change
- narrow_passage
- route_constraint
- foreground_occlusion
- terrain_response

环境影响动作，但不得为炫技发明剧本/资产不存在的关键机关。

---

# 21. Action Stage Look Delta｜动作电影质感

不改变Skill03母Look，只强化动作段执行：
- 真人实拍重量；
- 人体/兵器/盔甲/马匹/衣摆真实惯性；
- 清晰但自然的运动模糊，不靠数字锐化；
- 环境动机侧逆光、太阳、火光、天空光帮助主体从尘雾中分离；
- 尘雾有前中后密度，不能遮住接触点；
- 金属、皮革、泥土、织物、马毛材质分开；
- 中间调厚实、高光柔和滚降、黑位有细节；
- 冲击反馈服务重量，不满屏粒子特效；
- 复杂动作时摄影机更克制，不让运镜抢走动作可读性。

---

# 22. PASS A → Skill11握手

Skill11必须读取：
- combat establishment requirement
- combatant anchors + visual signatures
- combat_technique_identity + technique motifs
- action goal/route
- action atoms
- exchange units + technique chain grammar
- opponent intelligence maps
- impact beat ledger / payoff hierarchy
- threat queue
- weapon/mount state
- combat gaze targets/states
- visibility requirements

Skill11的任务是：
> 为已经设计好的动作找到最清楚、最有戏的镜头。

禁止Skill11把逐招动作重新压缩成“二人交锋”。

---

# 23. PASS B：Shot Binding

每个action atom记录：
- primary_shot_uid
- start_phase_in_shot
- end_phase_in_shot
- visibility_required
- contact_visibility
- reaction_visibility
- cut_match_anchor
- screen_motion_vector
- shot_local_combat_anchor
- seedance_literal_action_text
- technique_chain_uid
- impact_uid
- impact_visibility_required
- combat_gaze_state
- end_expression_state

一个动作可以跨两镜，但第二镜必须从第一镜的结束状态接着演，不能重起。

---


## 23A. Exchange Progress Clock / No-Rewind Gate｜交锋进度时钟（V2.8.2）
同一`exchange_uid`必须使用单调向前的动作阶段：
1. `STAGING`
2. `APPROACH`
3. `WEAPON_RANGE`
4. `ATTACK_INITIATION`
5. `CONTACT_OR_EVASION`
6. `PASS_THROUGH_OR_DISPLACEMENT`
7. `RECOVERY_OR_SEPARATION`
8. `NEXT_EXCHANGE_SETUP`

每个shot binding记录：`start_phase_index`, `end_phase_index`, `start_distance_band`, `end_distance_band`, `start_world_positions`, `end_world_positions`, `start_motion_vectors`, `end_motion_vectors`, `cut_match_anchor`, `same_exchange_replay=false`。

### No-Rewind硬规则
同一exchange：`next.start_phase_index >= previous.end_phase_index`。

禁止：
- 上一镜已进入武器距离，下一镜又从远距离重新迎面接近；
- 上一镜两骑已经并排/交叉，下一镜又回到交叉前；
- 上一镜敌人已经失衡/倒地，下一镜恢复起手重新打一遍；
- 上一镜攻击已经命中，换角度后重新完整演一次攻击。

镜头切换只是视角改变，不允许自动“回到动作第一帧”。

### Prompt起始状态
每个后续动作镜头必须把前一镜结束状态翻成绝对视觉句子，例如：
`镜头3开镜时，两匹马已经完成近距离交叉，敌骑位于主角左后方并继续拉远；双方不重新拉开到迎面接近状态。`

跨A/B/C同样输出绝对起始状态，不只写“接上一段”。


# 24. Action Camera Readability Gate

PASS B检查：
- 人/马/武器关键路径是否都在画面里；
- 接触点是否可见；
- 1vN方向是否一眼看懂；
- 摄影机运动是否比动作本身更复杂；
- 景深是否导致高速动作持续失焦；
- 尘雾/逆光是否遮掉接触点；
- 需要完整身体和武器线路时是否使用足够宽的景别；
- 前因→接触→结果是否完整。

摄影执行问题路由Skill12；机位设计错误路由Skill11；动作本身不成立留在Skill13重写。

---

# 25. VFX链

`trigger/source → generation → path/range → interaction/hit → force/light response → particles/residue → next state`

要求：
- VFX不能遮掉动作因果；
- 新光源必须更新motivated lighting；
- 残留必须进入连续性状态；
- 不使用“能量爆发、特效炸裂”替代路径和接触。

---

# 26. 输出给Skill14的编译包

动作segment必须提供：
- `combat_establishment_requirement`
- `combatant_visual_signatures`
- `requires_technique_identity` / `requires_opponent_resistance` / `requires_impact_guard` / `requires_combat_gaze_guard`
- `combat_technique_identities`
- `technique_chain_grammars`
- `opponent_intelligence_maps`
- `impact_beat_ledger`
- `combat_gaze_states`
- `ordered_action_atoms`
- `shot_action_bindings`
- `shot_local_combat_anchors`
- `seedance_literal_action_text`
- `action_stage_look_delta`
- `weapon/mount/injury continuity`
- `background_battle_zone_text`
- `background_action_tracks` / `background_action_text_by_shot` / `background_action_track_states`
- `action_handoff_states` / `exchange_phase_index` / `no_rewind_guard`

## 最终Prompt格式规则
V2.8默认：
- 不再额外输出一整块全局`战斗锚点锁定：...`；
- 动态战斗锚点自然并入对应镜头；
- 总前缀只保留全段不变的环境、Look、战线级条件；
- 每镜动作必须写清本镜敌我关系和结束状态；
- 后台技术ID/JSON/武指术语不进入用户直接执行区。

---

# 27. 时长规则（继承V2.6.1，不得回退）

- 每镜`duration_seconds`继续只在后台保存；
- 用户核对区只显示当前A/B/C总`抽卡时长：N秒`；
- 【Seedance直接执行区】不显示逐镜秒数，也不显示`0-2s/2-5s`时间码；
- 动作复杂度超过当前抽卡上限时回Skill05拆段，不能靠加速或概括动作硬塞。

V2.21.0覆盖本节“逐镜秒数不显示”的历史渲染规则：动作镜同样必须使用独立`时长：N秒`并紧随`镜头N：正文`，禁止星号分隔及`0-2s/2-5s`起止时间码。可见时长只分配已批准的Natural Runtime，不改变招式链、动作phase、Contact Read Point或卡级总时长。

---

# 28. Seedance可读性词汇Gate

Skill13 PASS B输出前逐句检查：

### 必须回答
- 这句话能不能直接画成连续动作？
- 不懂武术的人是否也能想象身体和武器怎么移动？
- 是否写明左右/前后/方向？
- 是否写明接触或明确未接触？
- 是否写明结束状态？

### 出现以下情况必须重写
- 依赖专业术语才能理解；
- 只写结果没有过程；
- “顺势/借势/压制/破防”等抽象词没有视觉展开；
- 同一句包含太多并列动作导致主次不清；
- 只有敌军ID，没有视觉识别特征；
- 使用镜头术语但没有说明主体在画面中的实际关系。

---

# 29. HARD FAIL

- 新战斗地理无建立且没有合法省略理由；
- 第一镜已经处在武器碰撞中，但此前没有威胁来源/接近关系；
- 动态战斗锚点只写在镜头组前，不在所属镜头更新；
- 主要动作仍用“激烈交战/连续厮杀”代替逐招；
- 无名关键敌人只有`敌骑甲/乙`ID而无可见视觉签名；
- 敌人从背景瞬移至近身；
- 一招跨镜重复完整演；
- 攻击到结果之间缺防守/接触/受力链；
- 武器持手/方向/状态无依据跳变；
- 倒地/退出敌人无依据重新参战；
- 骑战马匹瞬停、瞬间掉头、穿模；
- 关键接触被裁掉；
- 动作复杂度明显超预算仍不拆；
- C级专业术语未经展开直接进入Seedance动作文本；
- 动作段丢失完整真人电影Look，出现游戏CG、漂浮、过锐、无重量感。
- `RANDOM_MOVE_SOUP`：关键动作互不产生机会/反应，像随机招式拼盘；
- `TRAINING_DUMMY_OPPONENT`：除剧本秒杀外，对手无有效防守/反制、持续排队送头；
- `AIR_HIT`：关键命中无可见接触却直接出现甩头/倒地后果；
- HEAVY/FINISHER无`impact_beat`或无接触+后果；
- `RANGE_TELEPORT`：距离层级无可见过渡跳变；
- 未通过Spectacle Move Gate却出现高踢/旋转/飞身展示招；
- 关键近景动作没有`combat_gaze_state`，或眼神目标与当前威胁/身体状态冲突；
- `EMOTIONALLY_WRONG_GAZE`：被压制/受伤人物无剧情依据松弛微笑、看镜头或看向不可能的威胁位置；
- `POST_HIT_RESET`：重击后下一镜呼吸/身体/眼神/体力无依据恢复。
- `PRECONTACT_REACTION`：受击者在拳脚/兵器真正接触前就先甩头、折身、倒退或出现疼痛表情；
- `FLAT_BODY_RESPONSE`：HEAVY/FINISHER虽有接触，但身体基底/护架/呼吸/恢复状态几乎不变；
- `PUPPET_RAGDOLL`：受击反应与力量方向/等级/人物状态无关，只做通用夸张飞扑；
- `HIT_STATE_ERASURE`：重要命中造成的姿态/呼吸/护架/疼痛在下一beat被抹掉；
- `COMBO_WITHOUT_OPENING`：下一招不是由上一招制造的反应/破绽/位置自然产生；
- `STYLE_IDENTITY_DRIFT`：角色无理由突然切换到与既定打法身份冲突的动作词汇；
- `POWER_MONOTONY`：所有命中都被设计成同一重度，缺少miss/block/light/medium与重击对比；
- `IMPACT_CUTAWAY`：关键命中被切镜/甩镜/遮挡藏掉，只剩结果；
- `DOMINANCE_WITHOUT_RESISTANCE`：非秒杀剧情里，对手长期没有可信读招/防守/反制/适应，沦为陪练；
- ACTIVE_BATTLEFIELD且背景人物清晰可见，但背景没有任何持续动作轨道/全部站桩，且无FORMATION_HOLD等合理理由；
- 同一exchange下一镜动作阶段倒退，或上一镜已接近/交叉而下一镜重新拉远接近；
- 同一背景track跨镜无原因重置起点/反转world运动方向。

---

# 30. V2.8骑战最终文字示例（模型可读版）

> 注意：这是动作语言示意，不输出逐镜时间码。

**镜头1：中远景，完整拍到主角骑手、坐骑和第一名敌骑。摄影机位于战场侧前方较低位置，镜头先短暂停住建立关系，随后轻微跟着主角的马向前移动。前景一匹战马快速横穿镜头形成短暂遮挡，遮挡离开后露出主角。主角骑黑马从画面右后方向左前方推进；画面左前方，一名骑棕马、左肩系暗红布条、右手持长刀的敌骑斜向逼近。两人之间仍有明显距离，背景左后方骑兵始终保持在后景层级，同时持续沿战线从左向右疾驰穿过；右后方步兵持续边退边格挡，远处旗阵缓慢前压，不进入主角近身交锋。主角左手控缰，右手把长枪收在身体右后方，枪尖朝向前方敌骑；敌骑俯身加速，举刀准备向主角头部劈下。镜头结束时，两匹马已经进入彼此武器能够触及的距离，但武器还没有碰撞。**

**镜头2：中景，摄影机位于两匹马侧面，与主角坐骑保持接近同速向前移动，持续拍到两名骑手上半身、武器和马匹前半身。敌骑从画面左侧挥刀向下劈向主角头颈；主角在画面右侧，把长枪杆从胸前向左外侧抬起，枪杆撞到刀身，把刀锋推离自己的头部。两匹马继续高速向前并从彼此身侧交叉而过。交叉瞬间，主角把枪尖向前送，枪尖碰到敌骑右肩甲片，使敌骑上身向后偏斜。镜头结束时，敌骑已经落在主角左后方，仍骑马向远处冲；主角的黑马不停，继续向前，长枪已经开始收回身体右侧。后景左侧同一组骑兵继续沿原方向从左向右穿过，右后方步兵仍边退边格挡，没有人停下围观主角。**

**镜头3：中景转中近景，摄影机保持主角侧后方稳定跟拍。开镜时两匹马已经完成上一阶段的近距离交叉，敌骑位于主角左后方并逐渐拉远，双方不重新回到远距离迎面接近状态。主角骑黑马继续向前，主角先把长枪完全收回，再扭转上身朝后看；敌骑正在失衡中重新抬刀。主角把枪尖朝身后直刺，枪尖击中敌骑胸前甲片，敌骑右手松开长刀，上身向马匹左侧滑落。主角不停车、不回头追击，收回长枪恢复到身体右侧防守位置，继续沿原方向前进。后景战线继续运动：先前横向穿过的骑兵已接近画面右侧退出，远处旗阵仍缓慢向前推进，不重置回原位置。**

---

# 30A. V2.14输出给Skill14的新增动作字段

关键动作segment除既有字段外，必须补：
- `style_contrast_matrix`；
- `exchange_causality_v2[]`；
- `impact_causality_windows[]`；
- `reaction_anatomy[]`；
- `power_hierarchy_plan`；
- `pain_recovery_state`；
- `combat_gaze_after_impact`；
- `model_facing_impact_text`；
- `kinetic_continuity_graph`；
- `motion_bridge_states`；
- `contact_topology_ledger`；
- `artifact_risk_budget`；
- `model_facing_continuous_action_text`。

Skill14必须把这些字段压缩成**可见动作**，不能输出数据库标签。Prompt预算紧张时优先删重复“电影感”形容词，不删接触→受力→恢复→下一机会。

---

# 31. 与Skill14的强制接口

Skill14必须遵守：
1. 优先使用`seedance_literal_action_text`；
2. 不把后台术语重新压缩成“更专业”的词；
3. 不删除每镜战斗关系和结束状态；
4. 不添加全局`战斗锚点锁定`替代镜头内锚点；
5. 若Prompt预算紧张，先压缩重复形容词，不压缩动作因果链；
6. 任何镜头若仍出现C级术语，退回Skill13 PASS B重写；
7. 可见战场背景必须保留对应`background_action_text_by_shot`，禁止编译成站桩人墙；
8. 同一exchange后续镜头必须保留绝对handoff起始状态，不得因为换角度重新接近/重新起手。
9. 动作段优先使用`model_facing_continuous_action_text`，禁止把read point编译成“停住/定格”；
10. 跨镜保留motion vector、回收阶段和接触拓扑；
11. 如果动作设计穿帮风险过高，先降低运镜/接触复杂度，不得靠让角色停住来稳定。

---

# 32. 自检结论

V2.8的动作输出目标不是“术语更多”，而是：

> **每一句都能被直接想象成画面；每一招都有前因、路径、接触和结果；每一个当前对手在所属镜头里都有可见位置和视觉身份；战斗先建立，再交手，再把结束状态交给下一镜。**

# 33. V2.17 Additive Interface｜Skill08X / Skill13Y
本节只增加握手，不改变V2.14/V2.15任何动作规则。

## Skill08X → Skill13
若Skill08X提供`body_mechanics_constraints`，Skill13只消费与当前动作相关的：
- 支撑面；
- 重心方向；
- 髋肩/躯干带动；
- 伤势造成的能力限制；
- 命中/落空后的回收方式。

Skill13仍然独占招式、接触、受击、胜负与Action Atom真相。

## Skill13 → Skill13Y
Skill13将下列“已发生事件源”交给Skill13Y产生二级物理后果：
- impact/contact位置与方向；
- 主体加速/急停/转向；
- 摔落/撞击/滑移；
- 环境接触；
- 动作结束时仍未消失的motion/residue。

Skill13Y不得反向修改动作结果，只能追加衣物/头发/环境/Foley等合理后果。

# V2.18 Additive：Contact Readability / Motion Clarity
本节不改变V2.14打击因果、V2.15动势/接触拓扑，只增加“观众是否真正看清关键动作”的约束。

## Contact Read Point
每个关键exchange至少标记一个`contact_read_point`：
- 命中/格挡/抓住/推开/武器相交的决定性瞬间；
- 该瞬间必须能读出谁主动、接触发生在哪里、受力往哪去；
- 不要求冻结，但不允许摄影/VFX/运动模糊把它变成不可辨糊块。

## Motion Readability Budget
动作的速度感不等于全程模糊：
- 接近/挥动阶段可以有方向性模糊；
- 接触与受击因果点优先形体清楚；
- 位移后必须恢复可读的terminal pose/state；
- 高速镜头若模型难以稳定，优先降低摄影机复杂度，而不是删除动作因果。

## 与Skill11X/12X接口
- Skill11X决定哪些动作信息必须被读懂；
- Skill12X保护对应焦点、景深、快门语义和遮挡；
- Skill13仍拥有招式、接触、结果和terminal state。

新增错误：
- `CONTACT_READ_POINT_UNREADABLE`
- `MOTION_READABILITY_CONFLICT`
