---
name: final-calibration-gate
description: V2.21.1整条流水线最后且唯一的校准/交付Gate：读取自然时长、直接执行语义、4:1、完整性与发布报告，依赖感知路由精准回炉，最终决定PASS/NEEDS_REVIEW。
metadata:
  version: 2.21.1
  status: production
---

V2.28接入：本阶段规则不变；只读取`references/stage_index_v2_28.md`中“本阶段”条目列出的文件，不再整读pacing/md_first_layout原文（其首次涉及阶段读取一次后作为常驻）。


时长/分片/镜长唯一依据：`references/pacing_v21.md`（V2.27.0全文有效，见stage_index“通用契约”）。本行不再复述。

V2.31.0（Humanoid V1.7.0）现行口径：分镜组织沿用《五岁兽语奶包》节奏修订基准，按完整表达、动作任务、信息到达及反应选择镜头与切点；同一人自然连说的短句可同镜，不按标点或固定秒数机械拆镜；每镜明确拍谁/拍什么、景别与必要动作；原声连续、台词逐字保留、原场次边界保留。中文对白按 6.0 字/秒估时（计划区间 5.2–6.4），成镜实测单镜不超过 7.0 字/秒、≥18 字对白镜均速不低于 4.6 字/秒；>10 秒镜头 0 容忍、>7 秒镜头 ≤15%、均镜 ≤5.0 秒；≥36 字的长对话在同一片段内拆成 2–3 个 3–6 秒镜头，续说镜重申说话人，不在片段之间切断句子。每片 4–30 秒（Seedance 2.5）或 4–15 秒（2.0）整数秒；约 500 字原文对应约 60 秒为软预算。详见技能包根 `references/pacing_v21.md`（V2.31.0）与 `references/humanoid_live_action.md`。

本轮复核须同时核对原文范围/字数、52—68秒总预算、6.0字/秒中心（5.2–6.4字/秒，快不超7.0字/秒）、真实通道容量、完整声轮与动作、原场次边界及场内叙事落点。跨场合计不足30秒不构成强制合片依据；同场无必要碎片须回05/08/11修正。不得删台词或只缩秒数；具体口径见pacing规则。

2026-11-03免图复核：先执行`references/md_first_layout_v2_26.md`的单人/双人30秒完整戏规则。命中时应为NONE、layout_id=null，正文有`站位锁定：第N集｜人物位置关系。`且集数正确；不得残留站位图CH引用、图资产清单项、待补图或生成队列。人数和整场结束须据原文与完整时间轴核验，不仅看单片秒数；其余连续性记录照常检查。

本轮复核须同时核对原文范围/字数、52—68秒总预算、6.0字/秒中心（5.2–6.4字/秒，快不超7.0字/秒）、真实通道容量、完整声轮与动作、原场次边界及场内叙事落点。跨场合计不足30秒不构成强制合片依据；同场无必要碎片须回05/08/11修正。不得删台词或只缩秒数；具体口径见pacing规则。


# Skill 17：最终校准与交付 Gate（V2.21.1，永远最后）

对照所选范围原稿复核 [state/cast_coverage.json](../../../references/cast-coverage.md) 的小人物、别名、跨片重现和非可见判定。18 编译后对实际输出逐镜验 CH 与角色提示词；有差异回到缺漏的原文登记、身份设计或选镜环节定点修订。

## 位置硬规则
这是最后一个Skill。任何新Skill都必须插在它之前。禁止把“校准”提前到生产中段。

正式校准前先读取项目根`references/current_rules_v2_21_0.md`、`references/output_format_v2_21_0.md`和`references/hard_fail_registry_v2_21_0.md`，再按片段类型读取自然时长、空间、当前交流对子、反应、动作/VFX或车辆专项知识。旧版本编号只标记能力来源，不得恢复已被V2.21.1覆盖的7秒、旧等比分配、2:1或九星规则。只据核验与评分结果路由，不自行重写。

## 输入字段
integrity_report, score_state, dependency_graph, version/checkpoint state, `state/temporal_beat_graph.json`, `state/runtime_feasibility_report.json`, 当前4:1报告、直接执行语义报告与release contract报告

## 可写字段
- `calibration_state.json`
- rework routes/status
- `01_本集人工审核重点.md`
- final PASS/LOCKED / NEEDS_REVIEW / REVIEW_DEPENDENT / DIRTY / RECHECK

## 禁止修改字段
**不得直接审美性重写Prompt。** 不得为了“提分”改已PASS+LOCKED内容。

## 精准回炉
按failure源头路由：
- 源解析/原文边界 → 01
- 剧作/歧义/阶段判断 → 02
- 母Look/DI/全剧摄影基线 → 03
- 场景资产/空间真相 → 04
- 自然时长三值、最少必要卡数、分段/抽卡时长膨胀或压缩 → 05
- 外部导演参考拆解/Previs target → 06
- 导演Treatment越界/描述底稿 → 07
- 表演/对白/micro-beat → 08
- Blocking/走位/人物关系几何 → 09
- 世界/屏幕连续状态 → 10
- 跨卡canonical start/end不等、开镜锚点缺失、world_x/z或relation topology漂移、screen/world混淆、发明固定物 → 10A；若canonical状态账本本身错误先回10
- 分镜/剪辑/OTS/Eye Trace/Coverage → 11
- 焦段/焦点/光线/曝光/天气物理/自然裁切/结构可见预算 → 12
- 动作/VFX阶段链、流派漂移、组合无opening、受击身态/疼痛恢复错误 → 13；表演持续状态落地错误回08
- Seedance可执行Prompt编译/Prompt纯净 → 14
- 原文映射/覆盖账本/只读核验逻辑 → 15
- 评分规则/分数状态 → 16

依赖图只把真正受影响节点标DIRTY；无关PASS内容保持LOCKED。修复后必须重新经过受影响的下游 → 15核验 → 16评分 → 17最终校准，不能直接交付。

V2.12时长HARD FAIL、V2.13 Handoff Equality/坐标真源HARD FAIL，以及V2.14 `PRECONTACT_REACTION / FLAT_BODY_RESPONSE / PUPPET_RAGDOLL / HIT_STATE_ERASURE / COMBO_WITHOUT_OPENING / STYLE_IDENTITY_DRIFT / POWER_MONOTONY / IMPACT_CUTAWAY / DOMINANCE_WITHOUT_RESISTANCE`均不可平均；Skill17不得通过调分掩盖。

## Storyboard / Continuity专项路由
- 电影Look前缀缩水/母质感不正确 → 03 → 12 → 14 → 15 → 16 → 17
- 人物站位/左右/前后漂移 → 09 → 10 → 11 → 12 → 14 → 15 → 16 → 17
- 同主体相似景别硬切/30°不足 → 11 → 12 → 14 → 15 → 16 → 17
- 两/三人OTS/眼线/三角几何错误 → 09 → 10 → 11 → 12 → 14 → 15 → 16 → 17
- 原文核对区/逐镜映射缺失 → 15定位根因；源/映射回01或11，渲染/编译回14；再15→16→17
- 升格没有恢复正常速度/结果落地 → 11；动作相位相关再13；再14→15→16→17
- Eye Trace断裂 → 11；若根因是站位/视线错误，则09→10→11
- 冗余coverage/镜头无独特价值 → 11，不允许Skill17直接删镜头

## V2.6摄影执行专项路由
- 长焦/广角使用无叙事理由、焦段与物理空间不成立 → 12；若机位本身错误 → 11
- 外部模板`200mm/180mm/30fps/-2EV/K值`未经验证直接进入Prompt → 12参数Gate + 14编译
- 人物凭空出现无来源主光/轮廓光、反打光向跳变 → 12；若母Look错 → 03
- 雨向/风向/积水/湿衣/发丝物理连续性跳变 → 12 + 10连续性
- Natural Crop切掉口型/关键动作/道具 → 12；若景别选择根因 → 11
- 自动暴露/发明未确认建筑结构 → 04空间真相 → 12 visibility budget → 必要时11重构机位
- 外部模板“禁止其他人”污染公共场景 → 12 population policy；剧本群众事实由01/02优先
- rack focus无触发/模板化使用 → 12；若其实不该有该镜头/视觉转移 → 11

## Reference专项路由
- reference role/scope/confidence错误 → 06
- 参考污染Treatment → 07
- 参考造成站位/场景几何冲突 → 09/10
- 参考被机械照搬导致镜头不服务Beat/Eye Trace/Coverage Economy → 11
- 参考摄影参数未经当前项目验证 → 12
- raw reference id/URL/UI字段进入直接Prompt → 14

## NEEDS_REVIEW
自动回炉仍无法解决的单集进入NEEDS_REVIEW，但整本其余可独立内容继续跑。
如果未决问题影响后续，传播`REVIEW_DEPENDENT`；这些内容可先生成但不能正式PASS。人工解决上游后精准RECHECK。

## 人工审核重点

V12 独审者按[逐集单读与展开](../../../references/text_batch_evidence.md)先读每段实际执行正文及当段引用，再调正本、邻镜和检查提示。每集选一处会影响观众判断的动作、台词或声源，核发生时点、谁在场和观众何时知道。检查整编有没有把未接触改成接上、只听见改成露脸或把一次主响写成两次。原作者逐条返修，独审逐条判定。技术评分在其自身检查范围内采用。原句、真实镜号、原场出现次序和镜内摘句按[文字交接](../../../../humanoid-one-click/references/text-handoff.md)复核。
按[三库设计与图内参考](../03-visual-bible-cinematic-look/SKILL.md#三库设计与图内参考)反查每次补库与删图。照片里的衣装、屏上的数字和门窗光向取画中时点。独审先查当镜实际出现的状态，再追到制图所需的父项。角色改名时按原稿别名回查，补齐同龄状态的母版。漏项或依赖冲突退回 03，并复检受影响的镜头、三库与出现集数。已登记待制的图片可随文字包移交。每集只列异常项。

## 最终交付
只有通过三级评分、无HARD FAIL、`qa_validate.py`结构检查通过的内容才标PASS+LOCKED。

## V2.19.9 拆分对白最终审核（必检）

Skill17在所有常规核验与评分完成后、签发PASS之前，必须读取原始对白atom、分镜原文映射、跨卡边界及最终直接执行区，逐项核验：

1. 同一源对白是否被拆到两个或更多镜头/卡；
2. 第一段之后每个续说镜头是否在实际续台词前明确写出原说话人；
3. 已登记CH时是否为`说话人@[说话人CH]：`，OV/VO/OS声音归属是否保留；
4. 冒号后的续台词是否逐字、未重说上一段、未被CH/SC/PR/SE污染；
5. 说话人是否来自原对白真源，而不是当前画面主体、听者或过肩人物。

必须实际运行`scripts/qa_split_dialogue_ownership_v2_19_9.py output/<project_name>`。以下任一项为不可平均HARD FAIL：
- `SPLIT_DIALOGUE_SPEAKER_MISSING`
- `SPLIT_DIALOGUE_OWNER_DRIFT`
- `SPLIT_DIALOGUE_BODY_TAG_CONTAMINATION`

失败统一路由Skill14重编译；若根因是分镜把audio_owner丢失，先回Skill11，再14→15→16→17。Skill17不得自行猜人或直接改台词后放行。

## V2.19.11 台词7秒语义切镜（历史，V2.20.4已覆盖）

7秒及10秒硬切均用于历史项目回查。当前生产按自然声画和[Humanoid 仿真人分镜](../../../references/humanoid_live_action.md)审核连续主镜及切换读点。

逐项核验：
1. 每个`dialogue_turn_preferred_seconds > 7.0`的源对白至少覆盖两个镜头；
2. 任一单一画面承载的连续台词自然时长不超过7秒，切点位于7秒以内最近的合法语义节点；
3. 至少一个镜头的visual owner为听者/相关人物而非原说话人；
4. 原说话人画外继续、逐字台词与audio owner均正确；
5. 听者明确不说话、嘴唇静止，反应由台词信息触发；
6. 新增coverage没有增加抽卡时长、重复事件或破坏空间连续性。
7. 拆分台词末尾若连接原文动作，该动作已由镜头转接完整拍清，而非仅作为不可见文字附着。

上述7秒 failure code 只用于回放 V2.19.11 历史项目。

## V2.20.0 最终新增必检

Skill17签发PASS前按 V2.28 统一入口核以下人物与对白项：

```text
python scripts/qa_character_performance_bible_v2_20_0.py <project>/state/character_performance_bible_v2_20_0.json
python scripts/qa_scene_blocking_anchor_pyramid_v2_20_0.py <project>
python scripts/qa_direct_dialogue_coverage_v2_20_0.py <project>
```

并检查长对白enforcer在生产模式使用`--performance-bible --strict-performance-bible`。若反应镜仍使用跨人物通用句、主要人物Bible缺失、母锚/景别锚点待确认、或映射对白未进入直接执行区，禁止PASS。

路由：人物建模→02A；逐句表演→08/08X；反应镜→11；母锚→10C；直接执行区遗漏→14；修复后15→16→17完整重审。

## V2.20.1 轻量空间继承最终必检

Skill17签发PASS前必须实际运行：

```text
python scripts/qa_lite_spatial_shot_inheritance_v2_20_1.py <project>
```

并确认：后台Canonical仍保留精确空间真相；正式Prompt用轻量物理关系而非时钟方位/raw坐标；同卡后续镜头继承人物和道具状态；跨卡仍有绝对开镜锚点；宽景切中近景没有无剧本依据的重排。

脚本非零退出或出现`CLOCK_FACE_POSITION_LEAK`、`DENSE_SPATIAL_COORDINATE_LEAK`、`SHOT_INHERITANCE_DECLARATION_MISSING`、`SHOT_INHERITANCE_FIELDS_INCOMPLETE`、`CAMERA_CHANGE_REINITIALIZES_BLOCKING`时禁止PASS。修复后必须15→16→17完整重审。

## V2.20.3 群像与情绪Coverage最终必检

Skill17签发PASS前必须实际运行：

```text
python scripts/qa_group_emotion_coverage_v2_20_3.py <project>
```

并人工复核脚本无法完全判定的镜头目的：关系镜确有空间/权力/调度价值；关键个人情绪没有被大全景或重复关系镜吞没；群体反应没有只靠重复大全景；单人情绪镜使用当前台词/动作触发的角色化行为；Coverage改变没有新增时长、改台词或破坏Canonical Blocking。

`RELATION_COVERAGE_OVERUSE`、`KEY_EMOTION_SINGLE_COVERAGE_MISSING`、`GROUP_EMOTION_WIDE_ONLY`、`EMOTION_BEAT_WITHOUT_VISIBLE_PERFORMANCE`均为不可平均HARD FAIL。Coverage与视觉主人回11，信息责任回11X，表演行为回08/08X，编译表达回14；修复后必须15→16→17完整重审。Skill17仍为最后且唯一交付Gate。

## 单人近景、对白连续和本镜绑定终审

在 V2.28 统一入口中保留单人镜规则核对，并使用直接执行语义 Gate 检查 Humanoid 的开场与当前镜头用图：

```text
python scripts/run_all_gates_v2_28.py --project <project>
```

人工终审还必须确认：

1. 同场连续动作与声轮已经联排，保留的每个短镜都有独立可见作用。
2. 较长主镜持续推进当场信息或动作，无等待、重复反应和形式化缓推。
3. 切到听者时声源连续、口型正确，反应有明确触发；正文资产和生产计划的实际可见主体及关键道具一致。
4. 已建立空间的普通对白有足够的干净单人中近景/近景，关系镜不是默认填充；
5. OTS只有一个来自当前交流对子的前景肩主人；
6. 单人镜没有混入其他人物/群体的画内行为，镜头编号连续，剧本台词与标点不变。

无效碎镜、无法确定的镜头主体或错误画内绑定按失败定位修订。分镜路由11，信息主人路由11X，表演路由08/08X，编译路由14；修复后复核受影响内容与接口。

## V2.20.5 历史等比分配规则（已废止）

本节历史脚本`qa_single_relation_balance_v2_20_5.py`不得作为当前生产Gate，也不得通过适配器把其结果转换成PASS。V2.21.1唯一现行比例为净单人近景 : 当前交流对子关系位 = 4 : 1；以最近五分之一关系位总量和逐集最大余数分配。关系位仍须保持唯一Primary Owner、唯一当前对子虚焦肩、命名轴线与同侧机位，不得为比例改人物、台词、站位、事件或时长。

## V2.20.6 净单人近景/命名轴线最终必检

Skill17签发PASS前必须实际运行：

```text
python scripts/qa_clean_single_closeup_v2_20_6.py <project> --report <project>/state/clean_single_closeup_qa_v2_20_6.json
```

必须确认全部clean single为近景且无`中近景`残留；全部relationship single显式命名当前交流双方的视线轴、固定同侧机位并声明前景肩主人。`CLEAN_SINGLE_NOT_CLOSEUP`、`RELATION_SINGLE_NAMED_AXIS_MISSING`、`RELATION_SINGLE_AXIS_PAIR_UNSPECIFIED`为不可平均HARD FAIL；回Skill11→11X→14修复，再经15→16→17完整重审。

## V2.20.7 车辆到达/离开、高光与升格最终必检

对所有包含车辆上/下车、车辆行驶、人物高光或升格的片段，签发PASS前人工核验：

1. 剧本确实存在车辆事件，且每个扩展镜头拥有身份、权力、时空、路线、情绪或目的地信息；没有把五类镜头机械补齐；
2. 升格绑定明确动作/情绪阈值，并在动作完成或剧情接管时恢复正常速度；
3. 上/下车的车门侧、门状态、座位、手部、衣摆/随身物和动作phase连续，换机位没有重演已完成动作；
4. 行驶镜车辆身份、屏幕运动方向、速度阶段与车队顺序连续；方向变化有可见转弯/掉头依据；
5. 人物高光镜确有信息/情绪增量，光线来自当前场次，不把外部参考的夕阳、车队或豪华属性带入项目；
6. 脚部、半身、面部的信息尺度变化没有依赖生成式身体变形或车辆几何漂移；必要时已拆成状态明确的镜头接力。

`VEHICLE_COVERAGE_FALSE_POSITIVE`、`SLOW_MOTION_WITHOUT_PAYOFF`、`VEHICLE_DOOR_SEAT_STATE_BREAK`、`VEHICLE_SCREEN_DIRECTION_FLIP`、`CONVOY_ORDER_RESET`、`HIGHLIGHT_SHOT_WITHOUT_INFORMATION_GAIN`、`GENERATIVE_SCALE_MORPH_OVERLOAD`为不可平均HARD FAIL。参考误迁移回06；车辆状态账本回10/10A/10B；镜头选择与动作接力回11；光线、速度可见结果与焦点回12；修复后必须15→16→17完整重审。

## V2.20.8 当前交流对子最终必检

Skill17签发PASS前必须确认`state/current_exchange_pair_ledger_v2_20_8.json`存在，并实际运行：

```text
python scripts/qa_current_exchange_pair_v2_20_8.py <project> --exchange-ledger <project>/state/current_exchange_pair_ledger_v2_20_8.json
```

必须确认：人物下台、离开、跟上、接话或打断后对子已更新；关系位主体、轴线和唯一前景肩全部来自当前对子；长对白反应镜拍到实际听者；净单人无人物关系前景；非对子人物即使仍在场也只保持空间连续性。任一V2.20.8 HARD FAIL必须回炉，4:1比例PASS、命名轴线PASS或人物物理在场均不得覆盖。

## V2.20.9 台词冲击与动作反应最终必检

Skill17签发PASS前必须确认`state/reaction_impact_ledger_v2_20_9.json`存在，并实际运行：

```text
python scripts/qa_character_stimulus_appraisal_v2_20_9.py <project>/state/character_performance_bible_v2_20_0.json
python scripts/qa_current_exchange_pair_v2_20_8.py <project> --exchange-ledger <project>/state/current_exchange_pair_ledger_v2_20_8.json --reaction-ledger <project>/state/reaction_impact_ledger_v2_20_9.json
python scripts/qa_dialogue_action_reaction_coverage_v2_20_9.py <project> --reaction-ledger <project>/state/reaction_impact_ledger_v2_20_9.json
```

人工终审还必须确认：

1. 连续声画仍能看见必要的羞辱、维护、权力或边界反应；
2. 同一目标连续受击时有反应积累，但没有逐句机械切镜；
3. 反应者有明确戏剧权属，对子外反应没有伪造关系轴；
4. 反应强度符合角色知道什么、真正害怕什么与当前阶段，不把无关挑衅演成焦虑；
5. 台词前动作完成后才开口，同主体同角度动作/对白没有跳切；
6. 抢夺、推搡、夺物等直接事件拍到动作目标即时察觉；
7. 边界命令包含可执行声音和身体强度，不只写抽象情绪；
8. 4:1只改变摄影分类，不改变正确视觉主人。

任一`TARGETED_DIALOGUE_REACTION_MISSING`、`REACTION_OWNER_WITHOUT_DRAMATIC_CAUSE`、`CONSECUTIVE_ATTACK_REACTION_DEBT`、`REACTION_OVER_COVERAGE`、`REACTION_APPRAISAL_DRIFT`、`PRELINE_ACTION_STATE_UNRESOLVED`、`SAME_SUBJECT_PRELINE_JUMP_CUT`、`ACTION_TARGET_REACTION_MISSING`、`BOUNDARY_COMMAND_INTENSITY_UNDERSPECIFIED`、`CHARACTER_STIMULUS_APPRAISAL_MISSING`或`CHARACTER_ESCALATION_TRIGGER_MISSING`均为不可平均HARD FAIL。人物认知回02A/08，镜头与反应权属回11/11X，动作/道具状态回10/10B，编译回14，再经15→16→17完整重审。

## V2.21.1 当前最终必检

Skill17签发PASS前确认所有现行专项QA均实际运行并PASS。重点核剧本/直接对白、人物Performance Bible与刺激评估、Master Anchor pyramid、空间与同卡镜头继承、拆分对白、群像/情绪、当前交流对子、反应覆盖、说话人优先/大景必要性、净单人近景/命名轴线、4:1比例、Natural Runtime、直接执行语义及本镜用图、动作/VFX/车辆适用项、finalizer绑定报告和交付包完整性。

最后必须直接运行下列当前Gate，不得以旧脚本适配器、账本声明或缓存状态替代真实退出码：

```text
python scripts/runtime_critical_path_gate.py --project <project> --report <project>/state/runtime_feasibility_report.json
python scripts/qa_cinematic_decision_contract_v2_21_1.py <project> --report <project>/state/cinematic_decision_qa_v2_21_1.json
python scripts/qa_direct_execution_semantics_v2_21_1.py <project> --report <project>/state/direct_execution_semantics_qa_v2_21_1.json
python scripts/qa_single_relation_ratio_v2_20_11.py --project-root <project> --inventory <project>/state/asset_inventory.txt --ratio-ledger <project>/state/single_relation_ratio_ledger_v2_20_11.json --json <project>/state/single_relation_ratio_qa_v2_20_11.json
python scripts/qa_compact_shot_format_v2_21_0.py <project> --report <project>/state/compact_shot_format_qa_v2_21_0.json
python scripts/qa_validate.py <project>
python scripts/release_contract_gate.py --project <project> --report <project>/state/release_contract_gate_report.json
```

runtime报告必须与当前阶段图、Gate代码及全部正式卡SHA一致；`release_manifest.json`必须列入阶段图和runtime报告。直接区无H/C slot、剪辑枚举、canonical hash、`阶段=`或`上卡已毕`；连续卡开镜为自然完成态。净单人不得执行画内道具交接；单人近景若从中/全景起幅必须明确可执行地推进至近景。4:1 Gate必须直接理解当前V2.21.1紧凑关系位句法。

`LEGACY_STAR_SEPARATOR_PRESENT`、`SHOT_DURATION_MISSING`、`SHOT_DURATION_INVALID`、`SHOT_DURATION_SUM_MISMATCH`、`SHOT_DURATION_EMBEDDED_IN_BODY`、`SHOT_TIMECODE_PRESENT`、`SHOT_BLOCK_FORMAT_AUDIT_CONTAMINATION`均不可评分平均。格式回14，时长真相回05→11；修复后重新15→16→17。

确认正式卡均来自raw→enforcers→finalizer，finalizer exit=0且binding_coverage=1.0；ZIP不含raw/cache/临时文件或未授权DOCX/PPTX。增量缓存只能跳过哈希一致且PASS输出完整的阶段，不得跳过失效Gate。Skill17仍是最后且唯一交付决定。


## v21光影与画面质感复核

读取技能包根`references/lighting_material_v21.md`，在本轮核具体受光、颜色落点、材质依据、媒介一致性、女频造型权限、眼部语义和跨片光变前后态。旧光影/DI长前缀停用，不用固定K/光比、灯光种类配额或前缀长度评分；环境连续和关键叙事可读性仍须成立。缺失回03/12/14，不让18补写。模板格式与其余QA不变；文字通过不等于视频效果通过。
