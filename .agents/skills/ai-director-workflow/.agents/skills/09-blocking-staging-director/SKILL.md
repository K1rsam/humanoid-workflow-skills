---
name: blocking-continuity-director
description: V2.28合并阶段：一次完成Blocking调度站位、逐镜连续状态账本与滚动检查点；保证每镜end=下一镜start、每片绝对起始锁、道具与接触delta可重放。
metadata:
  version: 2.28.0
  status: production
---

# Skill 09（V2.28合并：Blocking + 连续性状态 + 滚动检查点）

本阶段由V2.27的Skill09/10/10B合并而成，同一回合产出`blocking_plan.json`、`continuity_ledger.json`、`blocking_pin_ledger`与滚动检查点记录。先读`references/character_relative_station_rules.md`；其余知识按stage_index“阶段09”条目按需读取。


---

## 第一部分：人物调度、站位描点与走位（原Skill09，规则原文保留）

# Skill 09：人物调度、站位描点与走位（V2.3 Blocking Pins）

## 正式运行前必须读取
- 技能包根`references/character_relative_station_rules.md`（人物相对站位的当前文字规则）
- `references/dialogue_reaction_tension_coverage_knowledge.md`
- `references/continuity_geometry_storyboard_knowledge.md`

## 输入字段
scene spatial context, treatment, performance, screenplay actions, Skill06已批准的BLOCKING/COMPOSITION类reference targets（若有）

## 可写字段
- `blocking_plan.json`
- `scene_blocking_map`
- `segment_blocking_lock`

## 禁止修改字段
剧情事件、对白、人物情绪事实、场景关键结构。

# 先描点，后分镜
每个场次在Skill11给镜头前必须先完成`scene_blocking_map`。

## 场景固定锚点
根据剧本/场景资产建立：
- door / gate / desk / table / chair / bed / tree / vehicle / altar / pond_bank 等`world_anchor_id`；
- 每个锚点相对关系与可行走区域；
- 关键障碍物不可穿越。

## 人物站位描点
每个人物记录：
- `character_id`
- `world_anchor_id`
- `world_relation_text`
- `screen_x`（0—1）
- `screen_y`（0—1）
- `depth_layer`（foreground/midground/background）
- `facing_direction`
- `eyeline_target`
- `distance_to_other_characters`
- `posture`
- `held_props`

归一化坐标主要后台使用；最终站位文字先写“B在A左侧、C与A隔桌相对、D在B身后”等人物相对关系，必要时补地标落点。左右采用固定参照方向，不把当前镜头画面左右当成永久世界位置；不暴露小数坐标或补造精确距离。

## 站位更新规则
位置只有两种合法变化：
1. 剧本明确动作引起；
2. 本Skill为可拍调度设计的非剧情性合理移动，并填写`position_change_reason`。

没有合法原因：
- 不得从桌左跳到桌右；
- 不得前镜相距两米、下一镜突然贴脸；
- 不得坐着下一镜无动作就站着；
- 不得手中道具自动换手/消失；
- 不得为了构图好看让人物无意义绕路。

## 两人关系轴
每组关键对话建立：
- `relationship_axis_id`
- A/B世界位置
- A面向B的方向
- B面向A的方向
- 初始screen side

交给Skill11后，常规正反打保持同一180°轴线侧。

## 三人关系
三人对话建立`triad_blocking_map`：
- 三角/L型/一字等真实关系；
- A/B/C各自world anchor；
- 每个人看另外两人的eyeline方向；
- `current_exchange_pair`；
- 第三人处于前/中/后哪一层。

当交流对子改变时，必须通过人物转头/身体转向/关系镜重建，不能直接把三个人位置洗牌。

## 前景机会
可记录：
- `foreground_pass_opportunity`
- `occlusion_transition_opportunity`
- `dirty_ots_opportunity`
- `rack_focus_opportunity`

这些只是导演机会，不能为了“高级感”强行走位。

## 每个独立片段输出给Skill14的站位锁
每个15/30秒片段生成`segment_blocking_lock`：
- 片段开始时所有关键人物的绝对位置；
- 人物左右/前后关系；
- 身体朝向/视线；
- 关键道具位置；
- 本段允许发生的位置变化。

这段最终会被编译成直接执行Prompt中的`站位锁定：...`。用户文字以人物之间的相对位置为主体；“本段允许发生的位置变化”留在后台及对应镜头，不提前写成开镜阵型。原文未定左右时优先保留已知关系；必要的导演调度须记录`DIRECTOR_STAGING`、固定参照方向与设计理由，再由连续性阶段锁定。缺少关系时在本阶段补齐，禁止下游以其他场景默认阵型兜底。


## V2.5参考Blocking的使用
外部参考只能提供“调度方法”，不能重写真实场景几何。
- 参考里人物靠门站，但当前场景门位置/剧情不允许：不照搬位置；
- 可以借“前后层次”“三角关系”“一人前景两人后景”等抽象关系；
- 每个参考调度必须重新投影到当前`scene_anchor_map`；
- 任何因参考引起的位置变化仍必须填写`position_change_reason`；
- raw reference id不得进入最终Prompt，后续只传递已经验证的blocking结果。

## V2.7：动作场景给Skill13A的空间底图
本Skill仍不设计招式，但动作/群战/骑战场景必须额外提供可供Skill13A使用的：
- `combat_walkable_lanes`
- `combat_obstacles`
- `battlefront_axis_candidate`
- `mounted_lanes`（骑战适用）
- `background_crowd_zones`
- `hero_route_candidate`

无名敌军在本Skill阶段可以只作为zone/候选锚点存在；真正进入直接交锋后由Skill13A赋稳定`combatant_id`和approach lane。
Skill09不得把几十名背景敌军都塞进人物blocking；只锁**空间真相和可行路线**。

## V2.20.1 轻量空间翻译接口

正式运行时读取`references/lite_spatial_shot_inheritance_knowledge_v2_20_1.md`，用户文字以技能包根`references/character_relative_station_rules.md`为准。本Skill内部仍维护精确world-space与关系拓扑；传给Skill14的`segment_blocking_lock`优先翻译为“固定参照方向 + 人物相对位置 + 必要朝向/姿态/持物/接触”。摄影机位另入镜头正文，不混入永久站位。

- 用“靠窗座/邻座/隔桌正对/门侧/两人之间”等物理关系，不用九点位、七点半等时钟方位。
- `screen-left/right`只是当前镜头投影，不得进入永久人物位置。
- 若后续只换景别/机位，人物座位关系、朝向、手部动作、道具、视线与接触/动作阶段全部默认继承。

---

## 第二部分：连续性状态与站位锁管理（原Skill10，规则原文保留）

# Skill 10：连续性状态与站位锁管理（V2.3）

## 正式运行前必须读取
- `references/continuity_geometry_storyboard_knowledge.md`
- `references/physical_capability_action_handoff_background_motion_knowledge.md`

## 输入字段
script/dramaturgy, scene assets, performance, blocking, segment map

## 可写字段
- `continuity_ledger.json`
- `04_人物连续性表.md`
- per-shot/per-segment continuity_in/out
- Episode Handoff State
- `blocking_pin_ledger`

## 禁止修改字段
剧本、分段边界、分镜设计、Prompt正文。

## 双坐标系统
### World-space（真空间）
记录人物相对门/桌/树/车辆/其他人物/道具的真实位置、朝向、距离和站坐状态。

### Screen-space（镜头映射）
记录当前机位下人物位于画左/中/右、前/中/后、screen_x/y、视线、运动方向。

反打后screen-space可以镜头化变化，但**world-space绝不能跟着镜头变**。

## Blocking Pin Ledger
每镜记录所有可见关键人物：
- `world_anchor_id`
- `screen_x/y`
- `depth_layer`
- `facing_direction`
- `eyeline_target`
- `distance_relation`
- `posture`
- `held_prop`

### 连续性硬规则
- 同一人物上一镜`end_world_anchor` = 下一镜`start_world_anchor`，除非存在明确移动事件；
- 同一动作移动必须保存路径和落点；
- 同一轴线侧镜头中人物左右关系不能无理由翻转；
- OTS反打允许画面关系按摄影几何变化，但eyeline必须匹配；
- 三人戏的第三人即使暂时画外，也保留world-space位置，重新入画时不得换位。

## 片段首尾
同一片段内：上一镜end=下一镜start。

跨片段：A结束→B开始，只继承状态，不重复事件。B的直接Prompt必须把这些相对状态编译为绝对起始站位，而不是写“保持上一段”。

## 连续状态
人物：姿态、朝向、视线、手持物、伤势/污渍、情绪、动作相位。
场景/道具：位置、开启/关闭、破坏/污染/已发生剧情状态。
光线：时间/天气、主光来源与方向、人物受光面、冷暖关系、曝光状态；无剧情变化不得无理由跳光。
时空：换场、次日、回忆/梦境等断点决定哪些状态继承、重置、重新建立。

## 跨集
禁止跨集合并；若剧情连续，Episode Handoff State只传递需要延续的状态。

## 长剧本
每集结束写轻量handoff：人物最终站位/状态、情绪、道具归属、场景/光线状态、未完成动作、未解决剧情信息、下一集锚点、当前Stage Look。


## V2.6 Prop Transfer Ledger（人物间道具交接）
所有关键道具在人与人之间递交时，后台建立`prop_transfer_ledger`：
- `prop_id`
- `giver_character` / `receiver_character`
- `giver_hand` / `receiver_hand`
- `handoff_world_anchor` / `handoff_height_relation`
- `transfer_phase`: approaching / contact / transferred
- `ownership_before` / `ownership_after`
- `source_atom_uid`

连续性硬规则：同一交接事件只发生一次。上一镜已经`transferred`，下一镜只能从“接收者已持有”开始，禁止因为反打再次递交。手别/高度/距离只有明确blocking或动作原因才能变化。

## V2.7：Combat State Ledger
动作场景连续性新增：
- `combatant_status_ledger`：queued/approaching/active/disengaging/down/exited；
- `weapon_state_ledger`：owner/hand/orientation/deflected/dropped/broken；
- `injury_fatigue_ledger`：呼吸、平衡、活动度、握力、伤势；
- `mount_state_ledger`：坐骑heading/speed/lane/rider balance；
- `battle_zone_ledger`：背景敌军zone、战线方向、烟尘/旗帜/马群压力方向。

Skill13B提交的动作delta必须合并到continuity；被击倒/退出的敌人不得无依据恢复，重击产生的身体代价不得下一镜清零，坐骑不能无理由瞬停/掉头。


## V2.8.2 Physical Capability Ledger｜身体能力连续性
新增`physical_capability_ledger`，逐场/逐片段记录主要人物：
- `physical_capability_level`
- `allowed_motion_scope`
- `forbidden_motion_scope`
- `limb_activity_state`
- `assistance_required`
- `capability_change_reason`

上一镜若为MINIMAL/PASSIVE，下一镜不能无依据恢复成主动抬臂、起身、走动。身体能力变化与伤势/疲劳一样进入Episode Handoff State。

关键共同动作同时写入`joint_action_ownership_ledger`：主动者、被动者、哪一只手/肢体真正运动、被动者允许的最小反应。Prop Transfer Ledger必须读取这个责任归属，不能把“他把物品塞进病人手中”编成病人主动伸手接。

## V2.8.2 Background Motion Ledger｜背景动作连续性
大型战斗/骚乱/追逐新增`battle_background_motion_ledger`。同一可见背景区域维护：
- `background_track_id`
- `zone_id`
- `group_signature`
- `world_motion_direction`
- `pace`
- `visible_action`
- `entry_edge` / `exit_edge`
- `continuity_phase`
- `salience_level`

正在战斗的背景默认不是静态布景。相邻镜头同一track若仍可见，方向、推进阶段和出入画状态必须继承；上一镜已经从左向右穿过的人群不能下一镜重置回左侧起点。FORMATION_HOLD/停战/战后可降低运动，但必须有剧情或战术理由。 每镜同时写`background_action_track_states`的`phase_index/world_position_band`，用于确定性检查是否倒退。

## V2.8.2 Action Handoff Ledger｜动作接力/禁止倒带
同一`exchange_uid`保存：`start_phase_index`, `end_phase_index`, `end_distance_band`, `end_world_positions`, `end_motion_vectors`, `end_weapon_states`, `cut_match_anchor`。

同一轮交锋下一镜默认满足：`next.start_phase_index >= previous.end_phase_index`。上一镜已经进入武器距离/并排/交叉，下一镜禁止重新回到远距离接近；除非剧本明确新一轮冲锋且后撤/分离过程已经可见。

screen-space可因机位改变，但world-space位置与运动向量不得因切镜重置。

## V2.20.1 Shot Inheritance State

每镜除`end_world_positions`外，必须保存下一镜可继承的：`seat_or_relation_state`、`pose_facing_state`、`hand_action_state`、`prop_state`、`gaze_state`、`contact_or_action_phase`。

- 纯摄影变化（景别、摄影机距离、角度、焦点）的state delta为空，不能触发换座、换位、换手、道具复位、视线归零或动作阶段倒带。
- 剧本或Skill09/13有可见走位/接触/道具转移时，只更新被该事件改变的字段。
- 卡内可用上一镜end直接继承；跨卡必须把terminal state重申为绝对`开镜状态锚点`。

---

## 第三部分：滚动连续检查点（原Skill10B，规则原文保留）

# Skill 10B：Rolling Continuity Checkpoint Director（V2.17 Additive）

## 0. 定位
本Skill不是新的状态真源。

真源仍然是：
- Skill10 Continuity Canonical State；
- Skill10A Spatial Coordinate & State Anchor；
- Skill13 Action State；
- Skill13X VFX Continuity Ledger（ACTIVE时）。

本Skill负责：
> **在高风险状态变化点及时提交、比对和冻结已确认状态，避免等到Skill15才发现长链路漂移。**

---

# 1. 为什么不采用“每5镜固定检查”
固定镜头数与真实风险无关。

V2.17使用事件触发，而不是镜头计数触发。

以下任一发生即创建checkpoint：
- `CARD_BOUNDARY`：A→B、B→C；
- `SCENE_BOUNDARY`：换场；
- `MAJOR_BLOCKING_CHANGE`：人物跨区域、绕位、明显前后左右关系改变；
- `ENTRY_EXIT`：关键人物进入/离开交互区；
- `PROP_HANDOFF`：关键道具换人/换手；
- `CONTACT_CHANGE`：抓、扶、压、抱、支撑、控制关系建立或解除；
- `POSE_CHANGE`：站/坐/跪/躺/骑乘等关键改变；
- `INJURY_CAPABILITY_CHANGE`：伤势、疲劳、行动能力改变；
- `ACTION_EXCHANGE_END`：Skill13一轮exchange结束；
- `MOTION_PHASE_CHANGE`：加速/滑退/跌落/恢复等跨阶段；
- `VFX_STATE_CHANGE`：阵法、飞剑、护盾、召唤物、余效等状态改变；
- `SCENE_PHYSICS_CHANGE`：门破、灯灭、烟尘、积水、碎片、焦痕等持续场景状态改变。

---

# 2. Checkpoint Snapshot
checkpoint至少记录当前相关字段，而非每次复制整个项目：
- character UID / script name；
- world relation / pose / facing / gaze；
- contact graph；
- prop + hand；
- injury / fatigue / capability；
- motion/action phase；
- effect state（若ACTIVE）；
- persistent scene physical state；
- trigger reason；
- upstream source。

---

# 3. Delta Commit｜只提交合法变化
每次checkpoint建立：
- `previous_snapshot`
- `current_snapshot`
- `delta[]`
- `delta_reason[]`
- `source_owner`

合法delta必须能追溯到：
- 剧本原文；
- Skill09 Blocking；
- Skill13动作结果；
- Skill13X特效结果；
- 其它已锁定上游事实。

无来源状态变化不得提交。

---

# 4. No-Rewrite Rule
本Skill发现冲突时只报告，不自行重新导演。

路由：
- 人物空间错 → Skill09/10/10A；
- 道具/接触错 → 对应拥有者 + Skill10；
- 动作phase错 → Skill13；
- VFX状态错 → Skill13X；
- 场景持续物理状态错 → 对应环境/物理响应上游；
- 编译丢字段 → Skill14。

---

# 5. Commit before Downstream Expansion
在进入以下高成本阶段前，若已触发checkpoint但尚未commit，不允许继续：
- Skill11复杂分镜展开；
- Skill14最终Prompt编译；
- 新A/B/C卡的开镜状态生成。

目的：减少错误扩散和回炉成本。

---

# 6. 与Skill10A的关系
- Skill10A维护`A.end = B.start`硬等式；
- Skill10B在A结束时建立`CARD_BOUNDARY` checkpoint；
- B开镜锚点必须读取已commit的A terminal state；
- 不允许B重新推理或重新设计A的终态。

---

# 7. 与Skill13 / 13X的关系
动作/修仙段：
- 一轮exchange结束后commit contact、距离、动作phase、伤势；
- 飞剑/阵法/护盾/召唤物/余效发生持久状态变化时commit；
- 下一镜/下一卡必须从commit后的状态继续。

---

# 8. 最终Prompt边界
Checkpoint完全是后台机制。

最终Seedance直接执行区禁止出现：
- `checkpoint_ledger`
- `delta_reason`
- `commit_id`
- `CHECKPOINT_PASS`
- 任何内部状态表。

可见状态只通过现有：
- `站位锁定`；
- `开镜状态锚点`；
- 镜头内合法动作/余效；
自然语言表达。

---

# 9. HARD FAIL
- `UNCOMMITTED_STATE_DELTA`：触发高风险状态变化但未checkpoint即继续下游。
- `CHECKPOINT_STATE_RESET`：checkpoint后下游无因恢复旧状态。
- `CHECKPOINT_SOURCELESS_DELTA`：状态变化无合法来源。
- `CARD_BOUNDARY_STATE_MISMATCH`：上一卡commit终态与下一卡开镜不等值。
- `PERSISTENT_SCENE_STATE_ERASURE`：门损坏/焦痕/碎片/烟尘等持续状态无因消失。
- `CHECKPOINT_BACKEND_LEAK`：后台checkpoint字段进入最终Prompt。

---

# 10. 最终原则
> **不是“每几镜检查一次”，而是在真正可能丢状态的地方提交一次。**


# 11. V2.19 Skill10C接口｜Scene Blocking Anchor Lifecycle
当Skill10C Gate=REQUIRED时，Skill10B新增以下事件：
- `SCENE_BLOCKING_ANCHOR_ESTABLISHED`：Master Anchor已人工/系统确认，可进入正式剧情首卡；
- `SCENE_BLOCKING_ANCHOR_INVALIDATED`：剧情发生重大换位，旧Anchor不再代表当前状态；
- `SCENE_BLOCKING_ANCHOR_VERSIONED`：新稳定布局将持续多卡，且通过10C Gate后建立新的Anchor版本。

规则：
- Anchor建立本身不能改Skill09/10/10A的Blocking真相；
- 场景首卡之后，状态变化仍由既有checkpoint/delta机制拥有；
- `MAJOR_BLOCKING_CHANGE`发生后，先commit Canonical State，再决定是否需要新Reference Clip；
- 不允许因旧Anchor存在而回滚已commit的新位置；否则`ANCHOR_OVERRIDES_CANONICAL_STATE`；
- 同场景无剧情换位却发生重新排座/邻接颠倒，报告`CROSS_CARD_SPATIAL_RESET`。


# 12. V2.19.2 Seat / Zone Topology Checkpoint
固定座位或稳定阵型场景的checkpoint新增：
- `slot_id / seat_id / zone_id`；
- `adjacency_graph`；
- `row_or_ring_order`；
- `opposite/across relation`；
- `camera_projection_only_change`。

规则：
1. 换机位本身不得产生slot delta；
2. 若仅`screen_x/screen_side`变化而slot/topology不变，视为合法camera projection change；
3. 若slot/topology变化，必须存在剧情/Skill09/Skill13的合法movement source；
4. `MAJOR_BLOCKING_CHANGE`前后若形成新长期稳定布局，可交给Skill10C版本化Anchor。

新增HARD FAIL：
- `SEAT_TOPOLOGY_RESET`
- `CAMERA_CHANGE_CAUSES_RESEAT`

# 13. V2.20.1 Camera-Only Transition / Shot Inheritance

景别、摄影机距离、角度或焦点改变时，记录`camera_projection_only_change=true`，人物状态delta必须为空。下一镜继承上一镜的座位/位置关系、Pose/Facing、hand action、prop state、gaze、contact/action phase。

如果只切中景/近景却产生人物重排，报告`CAMERA_CHANGE_REINITIALIZES_BLOCKING`；如果继承声明未覆盖至少三类必要状态，报告`SHOT_INHERITANCE_FIELDS_INCOMPLETE`。

---

## 合并交接（V2.28新增）

- 每完成一个场次或每5张卡，立即在同一回合内运行滚动检查点逻辑，不另开回合。
- terminal必须由逐镜delta重放计算；本阶段产出的`blocking_pin_ledger`是阶段11选景别/轴线的唯一空间依据。
