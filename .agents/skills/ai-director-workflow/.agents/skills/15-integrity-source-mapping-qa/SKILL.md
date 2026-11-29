---
name: integrity-source-mapping-qa
description: 已废弃的历史Skill15实现，仅供回放旧报告；V2.21.1生产必须使用integrity-continuity-verifier，禁止以本文件签发PASS。
metadata:
  version: 2.21.1-deprecated-redirect
  status: deprecated-non-routing
---

V2.28接入：本阶段规则不变；只读取`references/stage_index_v2_28.md`中“本阶段”条目列出的文件，不再整读pacing/md_first_layout原文（其首次涉及阶段读取一次后作为常驻）。


时长/分片/镜长唯一依据：`references/pacing_v21.md`（V2.27.0全文有效，见stage_index“通用契约”）。本行不再复述。

V2.31.0（Humanoid V1.7.0）现行口径：分镜组织沿用《五岁兽语奶包》节奏修订基准，按完整表达、动作任务、信息到达及反应选择镜头与切点；同一人自然连说的短句可同镜，不按标点或固定秒数机械拆镜；每镜明确拍谁/拍什么、景别与必要动作；原声连续、台词逐字保留、原场次边界保留。中文对白按 6.0 字/秒估时（计划区间 5.2–6.4），成镜实测单镜不超过 7.0 字/秒、≥18 字对白镜均速不低于 4.6 字/秒；>10 秒镜头 0 容忍、>7 秒镜头 ≤15%、均镜 ≤5.0 秒；≥36 字的长对话在同一片段内拆成 2–3 个 3–6 秒镜头，续说镜重申说话人，不在片段之间切断句子。每片 4–30 秒（Seedance 2.5）或 4–15 秒（2.0）整数秒；约 500 字原文对应约 60 秒为软预算。详见技能包根 `references/pacing_v21.md`（V2.31.0）与 `references/humanoid_live_action.md`。


# Historical Skill 15 Redirect（V2.21.1 deprecated）

> **DEPRECATED / NON-ROUTING：** 当前唯一生产Skill15是`../15-integrity-continuity-verifier/SKILL.md`。本历史文件不得独立运行、不得签发当前项目PASS，也不得覆盖Natural Runtime、4:1、直接执行语义或发布合同Gate。

## 0. 职责
本Skill只读核验，不做审美改写。发现错误后把最小依赖节点退回对应Skill；不得自己改剧本或偷偷补锚点。

V2.15.1新增核心职责：
> **验证Skill10A的canonical人物锚点确实穿过Skill14进入最终Seedance直接执行区。**

## 1. 原文与格式基础Gate
每个A/B/C必须同时存在：
- `【剧本核对区｜不参与抽卡】`；
- 本片段逐字原文；
- `分镜原文映射`；
- `抽卡时长：N秒`；
- `【Seedance直接执行区｜整段复制】`；
- 片段号；
- 完整前缀；
- `站位锁定：`；
- 镜头1...N。

缺任一关键结构：`FINAL_OUTPUT_SCHEMA_DRIFT` HARD FAIL。


## 1A. V2.18.1 Direct Source Text / Mapping Content Gate
### 1A.1 本片段对应原文
必须直接展示逐字原文；后台定位信息不能出现在交付文本。

若出现以下任一：
- `L0033P1` / `L0033`等source locator；
- `原文第33行` / `（原文第33行）`等行号说明；
- Script Atom/chunk/source ID；
则触发：`SOURCE_LOCATOR_LEAK_IN_AUDIT` HARD FAIL。

### 1A.2 分镜原文映射
逐镜必须直接展示对应原文内容。

以下不合格：
- `镜头1 ← L0033P1`；
- `镜头1：L0033P1`；
- `镜头1：原文第33-35行`；
- 只有locator/行号，没有剧情原文。

触发：
- `SHOT_SOURCE_MAPPING_USES_LOCATOR` HARD FAIL；
- `SHOT_SOURCE_CONTENT_MISSING` HARD FAIL。

### 1A.3 Seedance直接执行区不得引用核对区
直接执行区必须自包含实际剧情，不得出现：
- `按原文顺序执行/拍摄/呈现/演绎`；
- `按原文执行`；
- `根据原文/依照原文/见上文/同原文`；
- 任何要求模型读取行号/source code再执行剧情的句子。

触发：`EXECUTION_SOURCE_REFERENCE_LEAK` HARD FAIL。

若镜头正文只有摄影说明、人物关系说明或“按原文”元指令，却没有直接写本镜剧情动作/对白：
- `DIRECT_PLOT_CONTENT_MISSING` HARD FAIL。

### 1A.4 映射与执行一致性
核验目标不是source locator相等，而是**内容相等/覆盖关系正确**：
- `本片段对应原文`是真源；
- `分镜原文映射`是逐镜直接摘录；
- `Seedance直接执行区`把这些事件/对白直接写成可执行导演语言；
- 对白仍逐字；事件顺序不变；不得借“执行化”新增剧情。

## 2. Character Anchor Compilation Gate
### 2.1 必须显式存在
若片段有一个或多个关键人物，直接执行区镜头1之前必须存在非空`站位锁定：`。

缺失：
- `CHARACTER_ANCHOR_NOT_COMPILED` HARD FAIL。

### 2.2 镜头正文不能冒充锚点
若没有独立`站位锁定`，但镜头正文出现“位于/站在/靠在/几米外/左侧/右侧/前方/后方”等站位描述：
- `ANCHOR_ONLY_IMPLICIT_IN_SHOTS` HARD FAIL。

### 2.3 绝对性
以下锚点不合格：
- `保持上一段位置`；
- `同上`；
- `延续原站位`；
- `人物位置不变`而无绝对当前关系。

触发：`NONABSOLUTE_CHARACTER_ANCHOR`。

### 2.4 姓名/UID一致
若后台`script_name`存在：
- Prompt优先使用该姓名；
- 同一UID不得在A写姓名、B又退化成不稳定的“左边男人/护卫2”。

不一致：`CHARACTER_LABEL_DRIFT`。

## 3. Start State Anchor Gate
对于同scene连续`B/C/D...`：
- 镜头1之前必须有`开镜状态锚点：`；
- 内容必须是绝对状态，不得只写“接上一段”；
- 必须与上一卡terminal canonical state逐项等值或存在剧本支持的合法变化。

缺失：`START_STATE_ANCHOR_MISSING`。

需比较：
- world X/Z真相；
- relation topology；
- pose；
- body/head facing；
- contact graph；
- held prop + hand；
- physical/injury/pain state；
- gaze（关键时）；
- motion vector/state；
- action phase。

## 4. Raw Coordinate / Backend Leakage Gate
直接执行区禁止：
- `world_x`, `world_z`, `screen_x`, `screen_y`；
- `character_uid`, `anchor_id`, JSON/YAML对象；
- `x=0.42` / `y=0.67`等数据库式坐标；
- `x58/y67`一类裸屏幕坐标标签。

触发：`RAW_COORDINATE_LEAK`。

自然语言如“画面左侧约三分之一”可保留，但不能把screen坐标误当world真相。

## 5. Anchor Coverage Gate
`站位锁定`至少覆盖当前片段：
- 所有主要说话人；
- 关键动作参与者；
- 会进入近身交互的人；
- 关键道具/环境接触关系需要时的持有人。

若某个关键人物只在镜头正文突然出现而锚点中完全没有其“已在场/尚未入场/入场路线”状态：
- `ANCHOR_PARTICIPANT_OMISSION`。

## 6. Anchor与镜头一致性
镜头可以因摄影机变化改变screen left/right，但不能无剧本依据改变world关系。

检查：
- `站位锁定`说A在B左后方，镜头正文不能无移动过程把A写到B右前方；
- `开镜状态锚点`说两人仍接触，镜头1不能分开站；
- 后续镜头合法移动必须有动作路径和结束状态。

冲突分别路由既有：
- `CROSS_CARD_WORLD_POSITION_RESET`；
- `CROSS_CARD_RELATION_TOPOLOGY_RESET`；
- `CROSS_CARD_CONTACT_RESET`；
- `SCREEN_WORLD_CONFLATION`。

## 7. 动作片段附加Gate
动作段同时检查V2.15：
- momentum不重置；
- contact topology不跳变；
- limb ownership可读；
- 受击状态不抹除。

人物锚点不用于替代动态动作锚点；动态动作锚点仍须就近写进所属镜头。


## 7A. Xianxia VFX Activation / Integrity Gate（V2.16）
读取Skill13X判定和剧本证据。

### 启动正确性
- `xianxia_context=true AND xianxia_vfx_event=true`却SKIP → `XIANXIA_VFX_MISSED_TRIGGER`。
- 任一Gate=false却ACTIVE → `XIANXIA_VFX_FALSE_POSITIVE`。

### 剧本/力量体系
检查：
- 是否新增剧本没有的境界、法宝、技能、属性或关键战果；
- 特效规模是否明显超过角色/技能当前等级；
- 同一能力跨镜是否无因换颜色/形态/材质。

错误：
- `POWER_SYSTEM_DRIFT`
- `REALM_SCALE_CONFLICT`
- `VFX_IDENTITY_DRIFT`

### 可视因果
重大法术至少应存在：
`source → formation → path → interaction/contact → consequence → environment/light response → residue/next state`。

缺失对应：
- `SPELL_WITHOUT_SOURCE`
- `SPELL_WITHOUT_PATH`
- `SPELL_RESULT_WITHOUT_CONTACT`
- `VFX_WORLD_INTERACTION_MISSING`
- `FX_LIGHTING_MISMATCH`

### 动作-VFX耦合
若人物施法身体完全静止、VFX像后期贴层，且剧本未要求静止施法：`BODY_VFX_DECOUPLING`。
若人体命中时刻与VFX爆发/接触时刻矛盾：`PHYSICAL_VFX_TIMING_CONFLICT`。

### 风格和复杂度
- 所有技能光束/光球化：`GENERIC_BEAM_SPAM`；
- 所有技能同一规模：`VFX_SCALE_MONOTONY`；
- 粒子/辉光遮掉脸、手诀、兵器、接触点：`VFX_OVERLOAD_OCCLUSION`；
- 真人/3D与水墨/二维无过渡乱切：`STYLE_DIMENSION_JUMP_WITHOUT_BRIDGE`。

### 连续性
阵法、飞剑数量/位置、护盾损伤、召唤物、冻结/焦痕/烟尘等持续状态必须继承。
无因重置：
- `XIANXIA_VFX_STATE_RESET`
- `VFX_RESIDUE_ERASURE`

### SKIP纯净性
Skill13X为SKIP时，最终Prompt不得出现无剧本来源的“灵光、仙气、法阵、符文、飞剑光轨”等附加效果。

## 7B. Source Coverage Completeness Gate（V2.17）
每个源叙事单位/Script Atom必须明确落入至少一种覆盖状态：
- `VISUALIZED`：直接被画面动作/构图呈现；
- `DIALOGUE`：逐字对白承载；
- `REACTION`：由必要反应承载；
- `ENVIRONMENT`：由场景/环境变化承载；
- `EXTERNALIZED`：心理/抽象信息被合理外化；
- `INTENTIONALLY_NONVISUAL`：经过导演决策，有意不在本镜显性化，但没有被遗忘。

任何原文单位都不能“没有状态直接消失”。
- 无覆盖决策：`SOURCE_ATOM_UNACCOUNTED` HARD FAIL。
- 关键心理信息无处理决策：`PSYCHOLOGY_DROPPED_WITHOUT_DECISION`。
- 外化时新增原文没有的剧情事实/结果：`EXTERNALIZATION_INVENTS_PLOT`。

注意：`INTENTIONALLY_NONVISUAL`不是删剧情许可证；对白、关键事件、关键因果仍受既有逐字/事件完整性硬规则约束。

## 7C. Performance Precision / Body Mechanics Gate（V2.17）
检查：
- 最终Prompt不得出现AU编号、眉眼嘴毫米位移、肌肉收缩百分比等伪精确控制；
- 不得每镜机械增加微表情；
- 不得普通对白每镜机械写呼吸；
- 高动态动作不得只动末端肢体而完全没有支撑/重心/躯干传导；
- Skill08X不得覆盖Skill13的动作结果所有权。

错误：
- `FALSE_PRECISION_PERFORMANCE`
- `MANDATORY_MICROEXPRESSION`
- `MANDATORY_BREATH_NO_STORY`
- `BODY_MECHANICS_STANDALONE_LIMB`
- `SKILL13_ACTION_OWNERSHIP_CONFLICT`

## 7D. Rolling Checkpoint Gate（V2.17）
若发生卡边界、Blocking大变化、道具转手、人物进出、Contact/伤势/动作phase/VFX/持续场景状态变化：
- 必须存在已commit checkpoint；
- 下游状态必须从commit结果继续；
- 最终Prompt不得泄露checkpoint后台字段。

错误：
- `UNCOMMITTED_STATE_DELTA`
- `CHECKPOINT_STATE_RESET`
- `CHECKPOINT_SOURCELESS_DELTA`
- `CARD_BOUNDARY_STATE_MISMATCH`
- `PERSISTENT_SCENE_STATE_ERASURE`
- `CHECKPOINT_BACKEND_LEAK`

## 7E. Optical Consequence Gate（V2.17）
检查Skill12摄影选择与可见结果：
- 焦段/距离/透视目标一致；
- 景深不遮掉关键人物关系/动作接触；
- 运镜复杂度不破坏动作和空间可读性；
- 不机械堆焦距/光圈/ISO/EV。

错误：
- `OPTICAL_NUMBER_DECORATION`
- `LENS_INTENT_CONSEQUENCE_MISMATCH`
- `FOCUS_STORY_CONFLICT`
- `CAMERA_MOTION_GEOMETRY_CONFLICT`
- `OPTICAL_FALSE_PRECISION`

## 7F. Physical Response / Sound Ownership Gate（V2.17）
检查：
- 衣物/头发/柔性物体的lag、follow-through、settle是否与主动作一致；
- 尘/雾/水/草木/碎屑等环境响应是否有明确来源且规模合理；
- 余效/碎屑/烟尘/损坏状态是否跨镜继承；
- Skill13X SKIP时不得从物理响应模块重新加入修仙特效；
- 声音只允许SCRIPT_REQUIRED/PHYSICALLY_IMPLIED自动编译；
- 无原文/用户授权不得新增BGM、旁白或重要剧情声音；
- Foley/环境声不得单独增加剧情时长。

错误：
- `SECONDARY_MOTION_INSTANT_RESET`
- `SECONDARY_MOTION_WITHOUT_SOURCE`
- `ENVIRONMENT_RESPONSE_WITHOUT_CAUSE`
- `ENVIRONMENT_RESPONSE_SCALE_DRIFT`
- `PHYSICAL_RESPONSE_OVERLOAD`
- `SOUND_OWNERSHIP_VIOLATION`
- `UNAUTHORIZED_BGM_OR_VO`
- `DIEGETIC_SOUND_RUNTIME_PADDING`
- `RESIDUE_STATE_ERASURE`
- `XIANXIA_VFX_FALSE_REINJECTION`

## 8. 结构唯一性
一个A/B/C只允许一套正式`【Seedance直接执行区】`主Prompt。
若同时出现“逐镜执行版 + 整段合成版”两套正式候选：
- `DUPLICATE_DIRECT_PROMPT`；
- 同时归类`FINAL_OUTPUT_SCHEMA_DRIFT`。

## 9. 回炉路由
- 锚点后台缺失/世界关系错误 → Skill09/10/10A；
- 后台锚点正确但最终没输出 → **Skill14**；
- 动作terminal/momentum/contact错误 → Skill13；
- 修仙特效启动、力量体系、VFX路径/环境反馈/连续性错误 → Skill13X；
- 表演生理/心理外化/身体动力错误 → Skill08X；
- Rolling checkpoint/状态未提交 → Skill10B并回对应状态拥有者；
- 摄影光学结果错误 → Skill12/12X；
- 二级运动/环境物理响应/同期声所有权错误 → Skill13Y；
- 时长错误 → Skill05；
- 原文真源缺失/映射来源错误 → Skill01/05/11对应节点；
- 原文存在但交付时混入locator、映射输出成代码、直接区写“按原文执行” → **Skill14**；
- 本Skill只报告证据，不自行美化。

## 10. HARD FAIL清单（V2.15.1新增）
- `CHARACTER_ANCHOR_NOT_COMPILED`
- `ANCHOR_ONLY_IMPLICIT_IN_SHOTS`
- `START_STATE_ANCHOR_MISSING`
- `NONABSOLUTE_CHARACTER_ANCHOR`
- `CHARACTER_LABEL_DRIFT`
- `RAW_COORDINATE_LEAK`
- `ANCHOR_PARTICIPANT_OMISSION`
- `DUPLICATE_DIRECT_PROMPT`
- `FINAL_OUTPUT_SCHEMA_DRIFT`
- `SOURCE_LOCATOR_LEAK_IN_AUDIT`
- `SHOT_SOURCE_MAPPING_USES_LOCATOR`
- `SHOT_SOURCE_CONTENT_MISSING`
- `EXECUTION_SOURCE_REFERENCE_LEAK`
- `DIRECT_PLOT_CONTENT_MISSING`

以上任何一个不得进入Skill16评分平均；直接FAIL并精准回炉。


## 11. V2.16新增修仙特效HARD FAIL
- `XIANXIA_VFX_FALSE_POSITIVE`
- `XIANXIA_VFX_MISSED_TRIGGER`
- `POWER_SYSTEM_DRIFT`
- `REALM_SCALE_CONFLICT`
- `VFX_IDENTITY_DRIFT`
- `BODY_VFX_DECOUPLING`
- `VFX_WORLD_INTERACTION_MISSING`
- `VFX_SCALE_MONOTONY`
- `GENERIC_BEAM_SPAM`
- `VFX_OVERLOAD_OCCLUSION`
- `STYLE_DIMENSION_JUMP_WITHOUT_BRIDGE`
- `XIANXIA_VFX_STATE_RESET`
- `PHYSICAL_VFX_TIMING_CONFLICT`
- `SPELL_WITHOUT_SOURCE`
- `SPELL_WITHOUT_PATH`
- `SPELL_RESULT_WITHOUT_CONTACT`
- `FX_LIGHTING_MISMATCH`
- `VFX_RESIDUE_ERASURE`

以上任一直接FAIL，不进入评分平均。

## 12. V2.17新增HARD FAIL
- `SOURCE_ATOM_UNACCOUNTED`
- `PSYCHOLOGY_DROPPED_WITHOUT_DECISION`
- `EXTERNALIZATION_INVENTS_PLOT`
- `FALSE_PRECISION_PERFORMANCE`
- `MANDATORY_MICROEXPRESSION`
- `MANDATORY_BREATH_NO_STORY`
- `BODY_MECHANICS_STANDALONE_LIMB`
- `SKILL13_ACTION_OWNERSHIP_CONFLICT`
- `UNCOMMITTED_STATE_DELTA`
- `CHECKPOINT_STATE_RESET`
- `CHECKPOINT_SOURCELESS_DELTA`
- `CARD_BOUNDARY_STATE_MISMATCH`
- `PERSISTENT_SCENE_STATE_ERASURE`
- `CHECKPOINT_BACKEND_LEAK`
- `OPTICAL_NUMBER_DECORATION`
- `LENS_INTENT_CONSEQUENCE_MISMATCH`
- `FOCUS_STORY_CONFLICT`
- `CAMERA_MOTION_GEOMETRY_CONFLICT`
- `OPTICAL_FALSE_PRECISION`
- `SECONDARY_MOTION_INSTANT_RESET`
- `SECONDARY_MOTION_WITHOUT_SOURCE`
- `ENVIRONMENT_RESPONSE_WITHOUT_CAUSE`
- `ENVIRONMENT_RESPONSE_SCALE_DRIFT`
- `PHYSICAL_RESPONSE_OVERLOAD`
- `SOUND_OWNERSHIP_VIOLATION`
- `UNAUTHORIZED_BGM_OR_VO`
- `DIEGETIC_SOUND_RUNTIME_PADDING`
- `RESIDUE_STATE_ERASURE`
- `XIANXIA_VFX_FALSE_REINJECTION`

以上任一直接FAIL，不进入Skill16评分平均。

# 13. V2.18 Additive QA

## 13A. Shot Information / Attention Gate
检查：
- 每镜有明确叙事信息责任；
- 关键剧情信息没有被景深、遮挡、构图竞争吞掉；
- 关键后景动作若承担剧情，仍然可辨认；
- 景别能够承担当前信息；
- Contact Read Point / 关键道具 / VFX来源与结果在需要时可读。

错误：
- `SHOT_INFORMATION_OWNER_MISSING`
- `ATTENTION_COMPETITION`
- `DEPTH_INFORMATION_LOSS`
- `CRITICAL_OCCLUSION`
- `SHOT_SCALE_RESPONSIBILITY_MISMATCH`
- `FOCUS_OWNER_CONFLICT`
- `CONTACT_READ_POINT_UNREADABLE`

其中造成**关键剧情事实不可读**的错误为HARD FAIL；仅审美偏好不硬Fail。

## 13B. VFX Readability Gate
若Skill13X ACTIVE：
- Primary/Secondary/Environment/Residual层级清楚；
- Secondary/Environment不遮挡人物动作/接触点；
- 大尺度效果与景别责任匹配；
- 特效不会因为多层同时高亮导致主信息丢失。

错误：
- `VFX_READABILITY_OVERLOAD`
- `VFX_SHOT_SCALE_MISMATCH`

关键剧情被遮挡时为HARD FAIL。

## 13C. Model Truth Evidence Gate
当某个模型技巧/数字参数被当成“硬规则”使用时：
- 必须有适用模型/版本/接口范围；
- 不能由单次漂亮结果升级；
- C级灵感不得自动伪装成正式生产规则；
- D级规则不得自动进入Prompt。

错误：
- `MODEL_RULE_EVIDENCE_MISMATCH`
- `MODEL_SCOPE_MISSING`
- `SINGLE_SAMPLE_RULE_PROMOTION`

注意：本Gate不要求每条自然语言都做实验。它只约束那些被工作流宣称为“模型稳定规律”的内容。

## 13D. Prompt Control Budget Gate
检查：
- 术语/参数是否服务明确任务；
- 同义风格词是否机械堆叠；
- 无动机耀斑、暗角、色差、体积雾是否被当成默认电影感；
- Prompt预算紧张时是否误删Script Truth、锚点、关键因果。

错误：
- `PROMPT_CONTROL_OVERLOAD`
- `UNMOTIVATED_OPTICAL_ARTIFACT_STACK`
- `CRITICAL_CONTROL_DROPPED_FOR_STYLE`

`CRITICAL_CONTROL_DROPPED_FOR_STYLE`为HARD FAIL。

## 13E. V2.18 Backend Leakage Gate
直接执行区不得泄露Skill06X/11X/Prompt Budget后台字段。
触发：`V218_BACKEND_LEAK` HARD FAIL。

## 13F. V2.18回炉路由
- 镜头信息责任/注意力问题 → Skill11X，必要时回Skill11；
- 景深/焦点/运动可读性 → Skill12/12X；
- Contact Read Point不可读 → Skill13；
- VFX层级/遮挡 → Skill13X；
- Model Truth证据问题 → Skill06X；
- Prompt预算/后台字段编译错误 → Skill14。

V2.12–V2.17既有HARD FAIL继续全部有效，不被本节覆盖或降级。


# 14. V2.19 Scene Blocking Reference Asset QA

## 14A. Blocking Complexity Gate
若场景属于多人固定座位/群像对峙/多人谈判/打戏初始对位/修仙阵型/长链路多卡等高空间风险，Skill10C必须明确判定`REQUIRED`或给出合法SKIP理由。

Gate=REQUIRED却直接进入正式剧情首卡：`SCENE_BLOCKING_ASSET_MISSING` HARD FAIL。

## 14B. Blocking Topology Gate
高风险多人场景必须能审计：邻接、左右/前后、面对关系、主位/客位、关键环境锚点、Pose、关键道具归属。
只有“在附近/分坐两侧/其他人在桌边”而无法判断稳定关系：`BLOCKING_TOPOLOGY_UNSPECIFIED` HARD FAIL。

## 14C. Reference Clip Purity Gate
Reference Clip只能做空间建立：
- 允许自然呼吸/轻微视线/静态手部调整；
- 禁止正式对白、剧情动作、情绪爆发、换位、大运镜/复杂切镜、剧情性新增声音。

出现正式剧情推进：`REFERENCE_CLIP_CONTAINS_PLOT_ACTION` HARD FAIL。
被当作A/B/C成片或计入Natural Runtime：`REFERENCE_CLIP_USED_AS_FINAL_SCENE` HARD FAIL。

## 14D. Master Anchor Selection Gate
进入正式剧情首卡前，必须确认合格Master Anchor：身份/人数/座位/邻接/场景结构/关键道具/脸手稳定/无遮挡。
未选择：`MASTER_ANCHOR_NOT_SELECTED` HARD FAIL。

## 14E. Spatial Truth Priority Gate
冲突时严格按：
`上一卡可靠terminal > 当前Canonical State > 当前有效Master Anchor > Scene Asset`。

若剧情已合法换位，旧Master Anchor把人物拉回开场：`ANCHOR_OVERRIDES_CANONICAL_STATE` HARD FAIL。
把空Scene Asset当作当前人物Blocking真源：`SCENE_ASSET_OWNS_BLOCKING` HARD FAIL。

## 14F. Cross-Card Spatial Reset Gate
同场景、无剧本支持的换位时，下一卡不得发生：
- 重新排座；
- 人物邻接关系颠倒；
- 左右/前后world关系无因改变；
- 主位/客位交换；
- 关键道具归属无因变化。

发生任一：`CROSS_CARD_SPATIAL_RESET` HARD FAIL。
摄影机反打导致screen left/right变化不等于world换位；必须由Skill10A区分screen projection与world truth。

## 14G. Default Once-per-Scene Rule
默认每个需要锚定的场景只建立一次Reference Clip/Master Anchor。后续卡不因“每卡都要关键帧”被机械增加资产。
只有重大换位后的新稳定布局将持续多卡且再次通过Gate，才允许建立新Anchor版本。

## 14H. Backend Leakage Gate
正式Seedance剧情执行区不得出现：`scene_blocking_reference_gate`、`anchor_scope`、`master_anchor_id`、raw World X/Z或内部Anchor ID。
触发：`REFERENCE_ASSET_BACKEND_LEAK` HARD FAIL。

## 14I. 回炉路由
- Gate/Reference资产策略错误 → Skill10C；
- Blocking本身错误 → Skill09/10/10A；
- checkpoint/重大换位未提交 → Skill10B；
- 独立Reference Prompt编译/混入正式剧情 → Skill14；
- 跨卡动作/接触结果错误 → Skill13；
- 本Skill只报告，不自行重新排位。

## 14J. V2.19新增HARD FAIL清单
- `SCENE_BLOCKING_ASSET_MISSING`
- `BLOCKING_TOPOLOGY_UNSPECIFIED`
- `MASTER_ANCHOR_NOT_SELECTED`
- `REFERENCE_CLIP_CONTAINS_PLOT_ACTION`
- `REFERENCE_CLIP_USED_AS_FINAL_SCENE`
- `CROSS_CARD_SPATIAL_RESET`
- `ANCHOR_OVERRIDES_CANONICAL_STATE`
- `SCENE_ASSET_OWNS_BLOCKING`
- `REFERENCE_ASSET_BACKEND_LEAK`

以上任一不得进入Skill16评分平均。V2.12–V2.18.1既有HARD FAIL继续全部有效。


# V2.19.1 Delivery Artifact Contract QA
对全剧交付执行额外格式Gate：
- 未明确要求Word/PPT时，必须存在完整提示词包ZIP主交付；
- 必须提供可浏览的项目说明、全剧分镜索引、机器QA报告；
- Skill10C Reference Asset只能作为文本/资产记录加入包内，不得改变主交付类型；
- 检测到未授权`.docx`主交付：`UNREQUESTED_DOCX_EXPORT`；
- 检测到未授权`.pptx`主交付：`UNREQUESTED_PPTX_EXPORT`；
- 没有Prompt ZIP：`PRIMARY_PROMPT_ZIP_MISSING`；
- 主交付体系整体漂移：`DELIVERY_ARTIFACT_FORMAT_DRIFT`。
以上均为HARD FAIL，不进入Skill16平均分。


---

# V2.19.2 Camera-Independent Seat / Zone Topology QA

## 固定座位场景检查
当场景为圆桌/长桌/会议/教室/沙发排位等固定座位高风险场景时，必须检查：
- 是否存在stable seat/zone mapping；
- 是否存在邻接顺序；
- 跨卡无剧情移动时seat mapping是否等值；
- 反打/换机位是否只改变screen projection；
- Master Anchor是否与Canonical seat topology一致。

## 新增HARD FAIL
- `FIXED_SEAT_TOPOLOGY_MISSING`：固定座位高风险场景没有建立stable seat/zone + adjacency。
- `SCREEN_SIDE_AS_CANONICAL_ANCHOR`：`站位锁定`或跨卡Canonical依赖“画面左/右”作为永久位置。
- `SEAT_TOPOLOGY_RESET`：无合法剧情移动时，跨卡座位/行列/环序/邻接发生变化。
- `CAMERA_CHANGE_CAUSES_RESEAT`：只有摄影机变化，却导致人物真实席位变化。
- `MASTER_ANCHOR_CANONICAL_MISMATCH`：视觉Master Anchor与文字Canonical Blocking不一致仍被确认。

## 回炉路由
- seat/zone定义缺失 → Skill09 + Skill10A；
- 视觉Anchor坐错 → Skill10C重选/重抽，不改Canonical；
- Compiler把screen side写成physical anchor → Skill14；
- 换机位引发重排 → Skill11/12/14检查Camera Projection与World Truth分离。


## V2.19.3 Style Integrity QA
新增HARD FAIL：
- `MOTHER_VISUAL_BIBLE_MISSING`
- `STYLE_REFERENCE_NOT_DECOMPOSED`
- `REFERENCE_STYLE_OVERAPPLIED`
- `WORLD_LEVEL_LOOK_CONFLICT`
- `STYLE_DNA_DROPPED`
- `CONDITIONAL_LOOK_UNMOTIVATED`
- `CHARACTER_BEAUTY_GRADE_DRIFT`
- `ASSET_SHOT_LOOK_CONTAMINATION`
- `VISUAL_ESCALATION_FLAT`
- `STYLE_INTERNAL_PARAMETER_LEAK`
- `UNAUTHORIZED_STYLE_MIX`

检查逻辑：
1. 有参考案例但无Style DNA/Conditional拆解 => FAIL。
2. L1无剧情动机却出现高强度神性光/满屏粒子/顶级仙界建筑 => FAIL。
3. L4与L1视觉规格几乎无升级 => FAIL。
4. 年长/风霜角色被统一偶像化、磨皮去皱 => FAIL。
5. 中性母资产被烧入最终Shot Look => FAIL。
6. 最终Seedance直接执行区出现内部参数枚举/等级 => FAIL。


## V2.19.4 Inline Asset Binding QA

新增HARD FAIL：
- `MATCHED_ASSET_TAG_MISSING`：旧matcher已确认资产，但Seedance执行区某次显式出现未带对应tag。
- `ASSET_TAG_FORMAT_DRIFT`：格式不是`实体名@[CanonicalHandleTYPE]`或实体与tag之间出现不应有空格/替换。
- `ASSET_TAG_CATEGORY_MISMATCH`：CH/SC/PR/SE类型与旧matcher结果不一致。
- `ASSET_TAG_DOUBLE_BIND`：同一实体重复追加同一个tag。
- `ASSET_TAG_IN_AUDIT_SOURCE`：tag进入`本片段对应原文`或`分镜原文映射`。
- `UNMATCHED_ASSET_TAG_INVENTED`：没有旧matcher confirmed match却自行生成tag。
- `ASSET_INLINE_BINDING_NOT_IDEMPOTENT`：同一Prompt重复编译后tag数量继续增加。
- `VOICE_ASSET_BINDING_MISSING`：旧matcher已确认SE资产且执行区明确出现该声音实体，但未内联SE tag。

QA必须按旧matcher输出的resolved span逐项核对，不得自己重新猜资产。


## V2.19.5 Asset Binding Coverage Gate

新增HARD FAIL：
- `ASSET_REGISTRY_NOT_BUILT`
- `ASSET_REGISTRY_EMPTY_WITH_KNOWN_ASSETS`
- `ASSET_BINDING_PASS_SKIPPED`
- `ASSET_BINDING_COVERAGE_BELOW_100`
- `ASSET_BINDING_ZERO_NOOP`
- `LEGACY_ASSET_HANDLE_UNRESOLVED`

### Gate
项目存在旧资产清单时：
1. Skill04X必须READY。
2. 统计执行区所有registered surface显式出现。
3. expected_occurrences > 0 时，bound_occurrences必须等于expected_occurrences。
4. 任一漏绑都是HARD FAIL。
5. Audit Source若出现tag继续触发`ASSET_TAG_IN_AUDIT_SOURCE`。

### Regression fixture
`OV林屿 ... 林屿 ... 林屿—肖文山 ... 李俊 ... 肖文山 ... 林屿低头剥虾`
只要Registry包含这些资产，就必须全部绑定，禁止0绑定和部分绑定。



## V2.19.6 Binding Inventory & Project Format QA

新增HARD FAIL：
- EXPLICIT_ASSET_INVENTORY_NOT_PARSED
- CHARACTER_ASSET_BINDING_MISSING
- PROP_ASSET_BINDING_MISSING
- SCENE_ONLY_BINDING_PARTIAL_PASS
- RENDERED_TEXT_ASSET_TAG_CONTAMINATION
- ASPECT_RATIO_STYLE_LEAK
- PROJECT_PROFILE_CROSS_CONTAMINATION
- ASPECT_RATIO_UNRESOLVED
- ASPECT_RATIO_CONFLICT

### Asset Gate
如果当前输入同时给出SC/CH/PR资产，执行区必须对所有显式registered occurrence完成100%绑定。
只出现SC tag而CH/PR仍为裸文本，直接FAIL。

### Aspect Gate
正式Prompt画幅来源必须是USER_CURRENT / PLATFORM_CURRENT / PROJECT_LOCK。
若来源是Style Reference / Mother Style Example / Other Project Profile，直接FAIL。


## V2.19.7 Finalizer Evidence Gate
新增HARD FAIL：
- `FINALIZER_NOT_EXECUTED`
- `FINALIZER_REPORT_MISSING`
- `RAW_PROMPT_DELIVERED_AS_FINAL`
- `FINALIZER_NONZERO_EXIT`
- `FINALIZER_BINDING_COVERAGE_NOT_100`

每个正式Prompt必须存在对应`.asset_binding_report.json`，且：
`status=PASS`
`binding_coverage=1.0`

没有report，即使文本肉眼看起来正确，也不得交付。

## V2.20.0 Character Performance / Anchor Pyramid / Direct Dialogue QA

必须实际运行：

```text
python scripts/qa_character_performance_bible_v2_20_0.py <project>/state/character_performance_bible_v2_20_0.json
python scripts/qa_scene_blocking_anchor_pyramid_v2_20_0.py <project>
python scripts/qa_direct_dialogue_coverage_v2_20_0.py <project>
```

检查：主要人物Bible完整且非通用；长对白反应镜使用角色专属触发行为；Gate=REQUIRED场景的母锚和景别锚点组在正式首卡前已CONFIRMED；分镜原文映射中的直接对白没有在执行区遗漏。

新增HARD FAIL：
- `MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING`
- `CHARACTER_VOICE_GENERIC`
- `CHARACTER_REACTION_TEMPLATE_REUSE`
- `MASTER_ANCHOR_PENDING_BUT_FORMALIZED`
- `SHOT_SCALE_ANCHOR_PYRAMID_MISSING`
- `SHOT_SCALE_IDENTITY_DRIFT`
- `SHOT_SCALE_BLOCKING_DRIFT`
- `DIRECT_DIALOGUE_OMITTED`

表演理解回02A/08/08X；视觉所有者回11；Blocking回09/10A/10C；编译与对白遗漏回14。任何失败不得进入Skill16平均。

## V2.20.1 Lite Spatial / Shot Inheritance QA

必须实际运行：

```text
python scripts/qa_lite_spatial_shot_inheritance_v2_20_1.py <project>
```

检查正式直接区没有时钟方位、raw坐标/slot、厘米级伪精确或永久画面左右；多镜卡已明确继承座位/位置、朝向姿态、手部动作、道具、视线及接触/动作阶段中至少三类；切景别没有重排Blocking。

新增HARD FAIL：`CLOCK_FACE_POSITION_LEAK`、`DENSE_SPATIAL_COORDINATE_LEAK`、`SHOT_INHERITANCE_DECLARATION_MISSING`、`SHOT_INHERITANCE_FIELDS_INCOMPLETE`、`CAMERA_CHANGE_REINITIALIZES_BLOCKING`。空间根因回09/10/10A/10B，镜头继承回11，正式翻译回14。

## V2.20.3 Group / Emotion Coverage QA

必须实际运行：

```text
python scripts/qa_group_emotion_coverage_v2_20_3.py <project>
```

只读检查：

- 关系镜是否有空间、调度、权力关系或共同动作理由，而不是每镜默认重复；
- 嘲讽、隐忍、犹豫、难堪、反击前停顿和情绪转折是否获得可读的单人中近景/近景或等效单人覆盖；
- 群体共同反应是否至少由可读群像中景或关键个人反应承载，而不是连续大全景；
- 情绪镜是否包含由当前刺激触发的角色化可见行为；
- Coverage切换是否保持Canonical Blocking、逐字对白、audio owner、Natural Runtime与镜头状态继承。

新增HARD FAIL：`RELATION_COVERAGE_OVERUSE`、`KEY_EMOTION_SINGLE_COVERAGE_MISSING`、`GROUP_EMOTION_WIDE_ONLY`、`EMOTION_BEAT_WITHOUT_VISIBLE_PERFORMANCE`。Coverage/视觉主人回11，信息责任回11X，角色行为回08/08X，最终文字表达回14；修复后15→16→17重审。

## V2.20.8 Current Exchange Pair QA

必须实际运行：

```text
python scripts/qa_current_exchange_pair_v2_20_8.py <project> --exchange-ledger <project>/state/current_exchange_pair_ledger_v2_20_8.json
```

只读检查当前关系位、命名轴线、唯一前景肩和画外续说反应主体是否全部属于逐镜`current_exchange_pair`；净单人是否完全无人物关系前景；人物下台、离场、跟上、接话或打断后是否更新对子。`physical_presence`只能证明在场，不能替代对子证据。

## V2.20.9 Dialogue Impact / Action Reaction QA

读取原始对白、动作atom、分镜映射、正式执行区、人物Bible与`reaction_impact_ledger_v2_20_9.json`。必须确认：

- 戏剧冲击反应只改变visual owner，不丢失、重复或改写原台词；
- 反应者可追溯到direct addressee、dramatic target、action target、dramatic counterparty或有具体证据的次级反应者；
- 紧邻对白前的动作与台词合并后，原文动作和对白均被映射覆盖；
- 动作受害者反应没有改写动作结果或新增反击；
- 连续攻击与反应预算没有为了补镜增加Natural Runtime；
- 反应台词拆分继续满足说话人续说归属和资产标签安全。

实际运行`qa_dialogue_action_reaction_coverage_v2_20_9.py`与`qa_character_stimulus_appraisal_v2_20_9.py`；失败按根因回02A/08/11/11X/14，再重新经过15→16→17。

`CURRENT_EXCHANGE_PAIR_MISSING`、`CURRENT_EXCHANGE_PAIR_STALE_AFTER_BEAT_CHANGE`、`NONPARTICIPANT_RELATIONSHIP_LEAK`、`RELATION_VISUAL_OWNER_OUTSIDE_CURRENT_PAIR`、`RELATION_FOREGROUND_NOT_CURRENT_PARTNER`、`NONPARTICIPANT_REACTION_OWNER`与`CLEAN_SINGLE_RELATIONSHIP_LEAK`为HARD FAIL，不得由4:1比例或轴线格式PASS平均。


## v21光影与画面质感复核

读取技能包根`references/lighting_material_v21.md`，在本轮核具体受光、颜色落点、材质依据、媒介一致性、女频造型权限、眼部语义和跨片光变前后态。旧光影/DI长前缀停用，不用固定K/光比、灯光种类配额或前缀长度评分；环境连续和关键叙事可读性仍须成立。缺失回03/12/14，不让18补写。模板格式与其余QA不变；文字通过不等于视频效果通过。
