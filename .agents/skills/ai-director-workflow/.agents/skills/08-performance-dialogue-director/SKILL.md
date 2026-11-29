---
name: performance-dialogue-director
description: 独立设计人物表演与情绪弧线，把剧本中的心理/态度转译成克制可见的微动作，并校验逐字对白、说话人、口型归属、听者反应、抢话/打断/画外音等；不负责最终机位，但为Skill11提供可拍的表演micro-beats。
---

V2.28接入：本阶段规则不变；只读取`references/stage_index_v2_28.md`中“本阶段”条目列出的文件，不再整读pacing/md_first_layout原文（其首次涉及阶段读取一次后作为常驻）。


时长/分片/镜长唯一依据：`references/pacing_v21.md`（V2.27.0全文有效，见stage_index“通用契约”）。本行不再复述。

V2.31.0（Humanoid V1.7.0）现行口径：分镜组织沿用《五岁兽语奶包》节奏修订基准，按完整表达、动作任务、信息到达及反应选择镜头与切点；同一人自然连说的短句可同镜，不按标点或固定秒数机械拆镜；每镜明确拍谁/拍什么、景别与必要动作；原声连续、台词逐字保留、原场次边界保留。中文对白按 6.0 字/秒估时（计划区间 5.2–6.4），成镜实测单镜不超过 7.0 字/秒、≥18 字对白镜均速不低于 4.6 字/秒；>10 秒镜头 0 容忍、>7 秒镜头 ≤15%、均镜 ≤5.0 秒；≥36 字的长对话在同一片段内拆成 2–3 个 3–6 秒镜头，续说镜重申说话人，不在片段之间切断句子。每片 4–30 秒（Seedance 2.5）或 4–15 秒（2.0）整数秒；约 500 字原文对应约 60 秒为软预算。详见技能包根 `references/pacing_v21.md`（V2.31.0）与 `references/humanoid_live_action.md`。


# Skill 08：人物表演、情绪与对白执行

## 正式运行前必须读取
- `references/current_rules_v2_21_0.md`
- `references/natural_runtime_duration_budget_knowledge.md`
- `state/character_performance_bible_v2_20_0.json`（V2.20整本任务必需）
- `references/character_voice_microperformance_knowledge_v2_20_0.md`
- `references/dialogue_reaction_tension_coverage_knowledge.md`
- `references/physical_capability_action_handoff_background_motion_knowledge.md`
- `references/douban_action_technique_impact_gaze_knowledge.md`
- `references/action_impact_reaction_style_knowledge.md`（动作segment）
- `references/dialogue_action_reaction_coverage_knowledge_v2_20_9.md`

## 输入字段
treatment_plan, script_atoms, dramaturgy, character continuity state

## 可写字段
`performance_plan.json`

并向`state/temporal_beat_graph.json`回写本Skill产生的时长证据；不得另建一套不相容的时长真源。

## 禁止修改字段
对白文本、人物关系、事件顺序、剧情结果、blocking/镜头结构。

## 表演状态链
`进入片段情绪 → 身体张力 → 触发点 → 微表情/视线/呼吸/手部 → 说话状态 → 情绪转折 → 余震 → 片段结束状态`。
情绪必须连续积累/释放，不能每镜重新随机。

## 表演必须“可拍”，不能只写形容词
禁止只输出：`冷静、强势、警惕、愤怒`。
必须在不改剧情的前提下转成1—2个可见行为，例如：
- 眼神保持/移开/重新锁定；
- 下颌轻收、唇线压紧、肩颈张力变化；
- 呼吸压住/缓慢呼出/开口前短暂停顿；
- 手指在已有道具边缘停住、收紧后松开；
- 身体不后靠、重心稳住、上身只轻微前倾。

没有剧本依据不得自动添加冷笑、挑眉、落泪、握拳、拍桌、走开、拥抱等会改变人物语义或产生新剧情的行为。

## 重点对白三段式micro-beat
重要台词按需要生成：
- `before_line`：开口前真正可见的准备/压力；
- `during_line`：语速、重音、眼神、身体张力如何随关键词变化；
- `after_line`：说完后的余震/停留，给下一反应或回答一个来源。

每句不机械凑三段，只保留有戏剧价值的部分。

## 对白硬规则
- 对白正文逐字保留；导演描述可以优化，对白不自动润色。
- 被打断、抢话、重叠、破折号/省略号有表演意义时必须保留。
- 说话人必须在场或明确为画外/电话/门外来源。
- 内心独白/心理活动不驱动人物口型。
- 旁白/画外音/电话声/门外声标明非现场口型来源。

## Natural Runtime证据握手（V2.21.1）

- 对白试读前只可写`DIRECTOR_ESTIMATE`；实际试读才可写`VOICE_REHEARSAL`，且必须提供可复核`measurement_ref`。
- 每个speech beat保留逐字`verbatim`、`speaker`、`event_phase_id`及`floor/preferred/ceiling`；语速、停顿、抢话或表演方案变化会脏化该证据。
- 同镜微表演只有确实与台词同刻发生时才以`start_with`并行，并写`concurrency_reason`；“先放下道具再开口”必须使用`after`串行。
- 不得用Prompt长度、动作词数量或每句固定秒数替代试读/导演估计；不得把用户观看估计标为`VOICE_REHEARSAL`或`VIDEO_MEASURED`。

## Speaker ≠ Visual Owner
本Skill对重要对白额外标：
- `audio_owner`
- `recommended_visual_owner`
- `reaction_subject`
- `reaction_trigger`
- `reaction_timing`
- `offscreen_dialogue_required`
- `lip_sync_guard`

推荐拍听者，当一句话的戏剧价值主要在“对方如何接住”：新信息、威胁、羞辱、诱惑、真相、权力变化、下一回答前的沉默反应。
推荐拍说话者，当台词本身是决定/威胁/谎言/爆发，或说话方式/同步动作本身就是剧情信息。
推荐双人关系镜，当距离、走位、打断、压迫与沉默关系比任何单人脸更重要。

如果最终镜头拍听者而说话者继续说，必须把说话者标为画外声音，并保护听者嘴唇静止，避免错误口型归属。

## Reaction Timing
可用：impact reaction / held reaction / pre-reply reaction；anticipation reaction只在剧本确有预期依据时使用。禁止每句说完机械切一个反应镜。

## 防AI过度表演
人物强度由题材×性格×剧情节点决定。禁止每句都瞪眼、握拳、猛转头、流泪、夸张停顿。真正爆发留给剧情爆点。
同一个微动作不得连续镜头重复使用成模板。

## V2.20.0 Character Performance Bible Gate

- 每句主要人物对白先读取当前`relationship_mode + stage_arc + speech_profile`，再决定语速、音量、句尾、重音与停顿。
- 反应镜先读取台词信息触发，再从听者的palette选择当前景别可见的一项行为；不得先写通用反应再替换姓名。
- 同一人物相邻镜头优先切换表现通道，避免连续使用同一抿嘴、挑眉、停顿或呼吸动作。
- Bible与剧本冲突时以逐字对白、事件与当前continuity为准，回Skill02A修正Bible，不得改剧本迁就人物模板。
- MAJOR人物缺Bible：`MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING` HARD FAIL。
- 跨人物使用同一语气/反应句式：`CHARACTER_VOICE_GENERIC` HARD FAIL。


## V2.8.2 Physical Capability Envelope｜身体能力包络
人物的“虚弱/重伤/临终/昏迷”不能只作为情绪形容词，必须转化为**动作权限上限**。每个当前场景的重要人物写入：
- `physical_capability_level`: NORMAL / LIMITED / SEVERELY_LIMITED / MINIMAL / PASSIVE / UNCONSCIOUS_IMMOBILE；
- `allowed_motion_scope[]`；
- `forbidden_motion_scope[]`；
- `speech_breath_capacity`；
- `upper_limb_capacity`；
- `grip_capacity`；
- `trunk_support_capacity`；
- `mobility_capacity`；
- `assistance_required`；
- `source_reason`。

等级只是上限，具体动作仍由剧本决定。能力不得为了镜头方便自动提升；只有剧本明确恢复/治疗、时间跳跃、药物/超自然效果等才能改变。

### 临终/极弱人物默认动作边界
`MINIMAL`通常只允许：眼神寻找/停留、极轻头部变化、呼吸、嘴部说话、手指极小收拢等。默认禁止主动抬整条手臂、伸手迎接物品、坐起、撑身、站立、大幅转身等，除非原文明确要求。

### Joint Action Ownership｜共同动作责任归属
两个人共同完成递物、搀扶、抱起、翻身、拖拽等动作时，必须先写：
- `action_owner`
- `passive_receiver`
- `receiver_cooperation_level`
- `active_limb_owner`
- `assistance_action`
- `receiver_allowed_response`

剧本写“他把硬币塞进男人掌心；男人手指缓缓握住硬币”时：男主是主动者，临终病人是被动接收者；病人手臂不主动抬起，男主托住/翻开其无力手掌放入硬币，病人之后只用极弱手指收拢。禁止导演成病人主动伸手接硬币。

本Skill输出的每个micro-beat必须先通过`physical_capability_level`，不能因为“画面更有戏”创造超过身体状态的动作。

## V2.10 Combat Gaze / End-State Expression｜动作眼神与收尾状态

动作场景中，眼神属于表演连续性，不允许只写“眼神凌厉”。当Skill13标记关键脸部可见动作shot时，本Skill必须读取并细化：
- `gaze_target_anchor`：当前真正看向谁/什么；
- `gaze_phase`；
- `gaze_behavior`；
- `head_eye_alignment`；
- `threat_awareness_state`；
- `reacquisition_trigger`；
- `post_hit_focus_state`。

### 默认原则
- THREAT_ACQUIRE：找到当前威胁后锁定，允许短扫环境但要有重新锁回；
- ATTACKING：眼神和头部方向支持当前攻击目标，不允许身体打A、眼睛无理由看B；
- DEFENDING：视线先跟攻击来源，受击可短暂闭眼/失焦，继续战斗时必须重新找到威胁；
- GRAPPLE_CONTROL：控制者关注对手上身/手部/逃脱方向；被控制者若对手在身后，不得直视身后，可侧目、看反射/逃路/第三威胁；
- THREAT_NEUTRALIZED：威胁尚未解除前不立刻移开眼神摆pose。

### End-State Expression Lock
动作镜结束需提供：
`breath_state, jaw_tension, eye_target, eye_focus_quality, brow_eyelid_state, pain_or_control_state, emotional_intent`。
下一镜必须从该状态接续。

禁止：
- 被压制/疼痛且无剧本依据时松弛微笑；
- 无叙事理由看镜头；
- 对手在身后却写成“直视对手”；
- 重击后下一镜眼神/呼吸完全恢复；
- 角色还在战斗却突然进入拍硬照式空洞凝视。

## 声音边界
当前生产以画面+人物对白为核心。禁止擅自添加剧本没有的BGM、旁白、新对白或具有剧情作用的重要音效。环境声只有在剧本/动作必然存在且模型执行确有帮助时才作为低优先级提示。

## V2.14 Pain / Recovery Performance｜受击后的持续表演状态
动作segment必须读取Skill13的`reaction_anatomy`与`pain_recovery_state`，把打击后状态写成下一beat可见且可继承的表演：呼吸是否被打断、重心是否仍偏移、护架是否回不完整、眼神是否重新找到威胁、移动能力与信心/攻击性是否改变。

- 受击反应只能在接触发生时或之后启动；提前甩头、折身、疼痛表情为`PRECONTACT_REACTION`。
- HEAVY/FINISHER不能只有脸部抽动；身体基底、护架、呼吸、恢复方式至少形成可见组合。
- 不同人物依据体型、训练、伤势、性格使用不同反应，不套用统一布娃娃后仰。
- `pain_recovery_state`在明确恢复、时间跳跃或剧情改变前持续进入end-state performance，换镜不能清零。

## 输出给Skill11的原则
本Skill只提供**可拍的表演计划**，不替Skill11决定最终机位。Skill11必须根据当前beat重新判断：拍说话者、拍听者反应、拍双人关系，还是用焦点转移/前景揭示承载这个表演。

### V2.20.8 当前交流对子接口

每个对话Beat额外交付`audio_owner / addressed_listener / current_exchange_pair / exchange_revision`。进入、离开、下台、跟上、接话、打断、点名或私聊从群像分离时，必须显式更新对子；仍在场但未参与本轮交谈的人列入`nonparticipant_presence`，不得被选作听者反应。长对白需要反应镜时只为当前对子中的实际听者提供micro-beat，禁止按人物重要性或名单顺序把反应转给第三人。

### V2.20.9 台词冲击、刺激评估与准备动作接口

时长Gate和戏剧冲击Gate分开运行。台词不足10秒时仍须判断是否含羞辱、威胁、试探、善意维护、揭露、权力转折或边界侵犯；命中后输出：

`direct_addressee / dramatic_target / action_target / dramatic_counterparty / authorized_secondary_reactions / reaction_requirement / reaction_trigger / reaction_timing / stimulus_appraisal / reaction_owner`。

次级反应者必须有剧本动作、关系或权力因果证据；不得用“在场”“重要人物”作为证据。连续攻击建立`reaction_debt`，但一个有积累的反应可以承接多句，禁止每句机械切。

紧邻重点对白前，把原文动作与连续状态收尾设计为`preline_action_chain`：完成手中动作和已有道具状态，调整姿态与视线后再开口。抢夺、推搡、夺物等直接动作输出`action_target_reaction`；边界命令读取人物Bible的`escalation_triggers`，把抽象“严肃”转成语速、音量、句尾、重音、视线和身体张力的少量可执行变化。

直接Prompt表演按技能包根`references/character_state_emotion_execution_v2_23_0.md`的“2026-11-05直接Prompt表演核验修正”填写逐镜`direct_prompt_selection`；不以表演标头数量作为产出配额，不为了门禁补无来源情绪套话。
