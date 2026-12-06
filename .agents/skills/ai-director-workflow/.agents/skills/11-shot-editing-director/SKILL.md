---
name: shot-editing-director
description: Storyboard-First分镜与剪辑核心。冻结world-space后，按信息与戏剧Beat设计说话人优先、4:1单人近景/关系位、必要反应、大景Gate、镜头运动及跨卡接口；V2.21.1锁镜后回写Natural Runtime正式分卡合同。
metadata:
  version: 2.21.1
  status: production
---

V2.28接入：按`references/stage_index_v2_28.md`读取本阶段条目及[Humanoid 仿真人分镜](../../../references/humanoid_live_action.md)。首次涉及的 pacing 规则常驻。


时长/分片/镜长唯一依据：`references/pacing_v21.md`（V2.27.0全文有效，见stage_index“通用契约”）。本行不再复述。

V2.31.0（Humanoid V1.7.0）现行口径：分镜组织沿用《五岁兽语奶包》节奏修订基准，按完整表达、动作任务、信息到达及反应选择镜头与切点；同一人自然连说的短句可同镜，不按标点或固定秒数机械拆镜；每镜明确拍谁/拍什么、景别与必要动作；原声连续、台词逐字保留、原场次边界保留。中文对白按 6.0 字/秒估时（计划区间 5.2–6.4），成镜实测单镜不超过 7.0 字/秒、≥18 字对白镜均速不低于 4.6 字/秒；>10 秒镜头 0 容忍、>7 秒镜头 ≤15%、均镜 ≤5.0 秒；≥36 字的长对话在同一片段内拆成 2–3 个 3–6 秒镜头，续说镜重申说话人，不在片段之间切断句子。每片 4–30 秒（Seedance 2.5）或 4–15 秒（2.0）整数秒；约 500 字原文对应约 60 秒为软预算。详见技能包根 `references/pacing_v21.md`（V2.31.0）与 `references/humanoid_live_action.md`。


# Skill 11：分镜与剪辑

选定景别与动作主体时，在原有镜头计划中同步分配[实际出镜卡](../../../references/cast-coverage.md)。另一个人在反打、回忆照片、插镜或下一片仍能辨认时，把准确身份和当时状态传给 14。镜头内只收实际可见人物。

先读取项目根 references/current_rules_v2_21_0.md 与 references/cinematic_decision_layer_v2_21_1.md，并按需读取 storyboard_shot_logic_knowledge.md、eye_trace_coverage_economy_knowledge.md、current_exchange_pair_coverage_knowledge_v2_20_8.md、dialogue_action_reaction_coverage_knowledge_v2_20_9.md、vehicle_arrival_departure_highlight_coverage_knowledge_v2_20_7.md。

2026-11-05分段更新：原剧本场次边界默认保留，即使相邻两场合计不到30秒也不一律合并。同场内合并无独立落点的人为碎片；真实信息、情绪、行动任务落点可保留片界并写具体理由。换图、普通走位或机位变化本身不强拆。详见`references/pacing_v21.md`。

## 边界

按观众该认出线索的时点排镜。竖屏内手在前景、听者在后景时，可以保持机位移焦；必须换到另一侧才能读清小字，就在同一片内另立镜号。按第一字响起的位置确定现场或画外声，让同一句原话越过反打继续。保留确有辨认、阅读、等声或改主意的时长，动作完成后从新状态起下一镜。[同机位的可拍性](../../../references/humanoid_craft_and_roles.md)

输入是冻结的剧本原子、Natural Runtime/卡边界、人物表演、Canonical Blocking、连续状态和动作/VFX预演。Skill11决定visual owner、景别、机位、关系构图、摄影机运动、切点和跨卡接口；不得换座、改道具、改动作结果、改对白或增时长。摄影物理细化交Skill12。

## 先Beat，后镜头

每个Beat先确定：

- primary information owner与观众必须读懂的信息
- audio owner / visual owner / addressed listener
- physical presence与current exchange pair / exchange revision
- coverage purpose
- 情绪/动作/VFX触发与terminal state

再运行Shot Necessity Test：镜头是否有独特信息、情绪、空间、动作或剪辑价值；删掉是否损失理解。无独特价值的镜头合并或删除，不能为节奏、配额、整数时长或形式完整增镜。

每个Beat先在`state/cinematic_decision_state.json`登记SINGLE_SHOT或MULTI_SHOT。Beat可按完整声轮覆盖多个真实镜头，MULTI_SHOT不再限最多3镜；镜长由完整对白与自然表演决定，允许一镜完成完整任务；若切镜，后续每镜必须有不同`unique_value`与可见`cut_trigger`。每镜记录唯一`narrative_job`、信息主人、保持/切换理由、2–5个可见控制标签和参考图锁定范围。命名导演/影片只留分析层，执行权威始终为Visual Bible。

## 当前对白覆盖

- 空间已建立的普通对白默认视觉主人为说话人，保护口型、语气、微表情与同步动作。
- 一句完整台词只写一次。说话人能持续给出有效画面时，连贯主镜可容纳整句及并行小动作。信息抵达、视线或动作关系确有变化才另切，声音连贯，原说话人与可见主体分别点名。
- 不沿用3秒或10秒的固定切镜门槛；按真实画面与完整语意设计切点，不按字数自动拆词，也不每次强制切听者。切到听者时原说话人同轮原声继续，听者口型和反应按真实声音职责保持。
- 听者在相关信息抵达后即可同期反应，具体覆盖由信息、动作与冲击需要决定，不因快节奏逐句机械切反应。
- 同一冲击簇可用一个角色化反应镜承接多句；反应不能归零，也不能逐句机械切。
- 台词前动作与随后开口若同主体同机位同景别，按“完成动作→处理道具→姿态/视线→开口”合并成同一视觉句。

同一句不再分配到多个编号分镜；同条内部画面变换保持audio owner，按visual_phases记录实际画面主体，完整原话只写一次。

## 4:1单人镜

统计池只含一个Primary Owner的CLEAN_SINGLE与RELATIONSHIP_SINGLE；双人/三人/群像、空间宽景、走位、动作全身和道具插入不计入。

- 全剧目标：净单人近景 : 当前交流对子关系位 = 4 : 1；以最近五分之一关系位总量和逐集最大余数分配，不按五镜机械轮换。
- CLEAN_SINGLE只能是单人近景/单人反应近景，只呈现当前视觉主人，禁止任何人物关系前景、虚焦肩或未入画群体行为。
- RELATIONSHIP_SINGLE可用中近景，只允许current exchange pair中另一人的一位虚焦肩背。明确“当前交流轴为A—B视线连线；摄影机固定在轴线同一侧，从前景关系人的虚焦肩背外沿拍向主体”。
- 当前对子缺失或关系位无合法对象时保持净单人，把配额转移到同集其他合法Beat；不得猜第三人。
- 比例调整只改变摄影分类，不改visual owner、audio owner、反应人物、站位、台词、事件或时长。

## current exchange pair与反应

人物进入、离开、下台、跟上、接话、打断、被点名或私聊分离后，下一镜前更新exchange revision。physical presence只证明人在场，不证明关系镜资格。

关系位主体、唯一前景肩和命名轴线必须恰好来自当前对子。对子外人物只有被reaction impact ledger证明为dramatic target、action target、counterparty或有证据次级反应者时，才可获得净单人、合法群像层或焦点转移；不得伪造关系轴。

羞辱、威胁、维护、揭露、权力变化、边界侵犯、抢夺/推搡/夺物等必须检查受作用者状态。反应行为读取人物Bible的当前关系模式、刺激评估和升级触发，只选当前景别可见的1–2项，不使用跨人物通用模板。

## 景别与大景

远景、大全景、全景和中远景先过LARGE_SCALE_NECESSITY_GATE，只用于：

- 首次或重大空间建立/重建
- 走位、群体地理、阵型与共同动作
- 规模/身份/世界揭示
- 动作或VFX完整路径与结果

空间已建立的普通对白和静态情绪不用重复大景。群体共同反应可以群像中景承载，关键情绪另用单人近景；不逐个给无价值群演特写。

## 构图、轴线与Eye Trace

- 建立人物关系轴、视线方向和屏幕运动方向；反打固定轴线同一侧，screen left/right只属于当前机位。
- OTS只有一个前景肩主人；前景不可遮口型、眼睛、手/道具接触、打击点或VFX来源/结果。
- 相邻镜头需有足够的角度、尺度、动作、视线或遮挡变化；同主体相似静止构图形成跳切时合并或重构。
- 前一镜视觉焦点到后一镜第一重点自然承接；插入镜、反应镜和拉焦都有可见触发。
- 大景使用前—中—后景责任；无合法前景时记录例外，不凭空发明物体。

## 镜头运动

每镜输出camera movement plan：起幅、单一路径、落幅与叙事目的。可为固定、缓推、后拉、横移、跟移、升降、摇移、弧线或动作匹配移动；不得机械每镜运镜、无动机360度环绕、随机手持或运动中改写world-space。固定镜也写明固定理由和最终注意点。

运动必须可在当前焦段/空间执行，复杂动作时camera energy低于fight energy；运动不能遮掉接触点或terminal state。专业光影来源与运动相容性由Skill12落实。

## 动作/VFX

Skill13A已设计的setup→response/opening→attack/contact→reaction/result→recovery不能被压成概括词。关键命中看见攻击路径、接触/明确未中和第一段受击反应；切换机位只能从当前phase继续。

普通攻防保留身体关系，HEAVY/FINISHER获得更强读点但仍看见基底、护架、呼吸或环境后果。背景行动若清晰可见则保持持续轨迹。VFX次级层不得遮脸、手诀、兵器、接触点或结果。

## 车辆、升格与高光

先运行CINEMATIC_VEHICLE_SEQUENCE_GATE。没有剧本车辆事件或身份/权力/时空/追逐/情绪门槛/路线价值时SKIP或MINIMAL。升格、上车、行驶、高光、下车为可选镜头族，不是固定套餐。

升格采用正常速度建立→关键阈值短暂升格→动作/剧情接管恢复正常。上/下车维护车辆、指定车门、门状态、座位、手部、衣摆/随身物和动作phase；行驶维护运动方向、速度阶段和车队顺序。高光必须新增身份、态度、权力、群体影响、目的地或决心。

## 跨卡A尾/B首

同时设计outgoing terminal shot与incoming entry shot。优先动作接点、落句转反应、门槛进出、真实遮挡、运动方向、视线/道具桥；不得为接缝新增无剧情镜头。

上一卡保存完整terminal canonical state，下一卡首镜从该状态继续，不重新进门、抓取、起势、倒地或摆相同静止近景。若同主体/相似景别/相似角度无法避免，必须有match-on-action、明显状态变化或叙事必须hold的例外。

## 输出给下游

每镜至少提供visual owner、coverage family/purpose、shot size、camera geometry、foreground owner、named axis（关系位）、eye trace、camera movement、performance beat、world state delta、shot unique value、shot duration request和terminal state。shot_duration_seconds由Skill05校正，采用正数秒，可保留小数，逐镜精确合计为卡级整数秒。

从可见主体、关键独立道具及当前状态派生每镜 `visible_asset_refs`，给 `state/production_plan.json` 与阶段 14 共用。同场连续小于 10 秒的镜头就在本阶段确认具体切换价值或联排，确定后再锁镜和回写时长。

镜头与跨卡接口锁定后，必须回写同一`state/temporal_beat_graph.json`：`cards[].shots`与正式镜头一一对应，`locked_card_ids`按最终卡序保存，`minimum_necessary_card_count`等于卡数；每个相邻卡边界在`card_boundary_reasons`中只有一项非空理由。任何增删镜、改边界或改变串并行都会脏化05→08/11/13→14→15，而不是只改可见整数秒。

不得把后台字段直接写进Prompt。失败路由：表演08/08X；空间09/10/10A；镜头11；时长05；摄影物理12；动作13。

锁镜后实际运行`scripts/qa_cinematic_decision_contract_v2_21_1.py <project> --report <project>/state/cinematic_decision_qa_v2_21_1.json`。失败不得进入12。
