---
name: final-scoring
description: 对通过完整性核验的产物执行片段→单集→整本三级评分、单项最低分和HARD FAIL一票否决，生成最终评分报告。
---

V2.28接入：本阶段规则不变；只读取`references/stage_index_v2_28.md`中“本阶段”条目列出的文件，不再整读pacing/md_first_layout原文（其首次涉及阶段读取一次后作为常驻）。


时长/分片/镜长唯一依据：`references/pacing_v21.md`（V2.27.0全文有效，见stage_index“通用契约”）。本行不再复述。

V2.31.0（Humanoid V1.7.0）现行口径：分镜组织沿用《五岁兽语奶包》节奏修订基准，按完整表达、动作任务、信息到达及反应选择镜头与切点；同一人自然连说的短句可同镜，不按标点或固定秒数机械拆镜；每镜明确拍谁/拍什么、景别与必要动作；原声连续、台词逐字保留、原场次边界保留。中文对白按 6.0 字/秒估时（计划区间 5.2–6.4），成镜实测单镜不超过 7.0 字/秒、≥18 字对白镜均速不低于 4.6 字/秒；>10 秒镜头 0 容忍、>7 秒镜头 ≤15%、均镜 ≤5.0 秒；≥36 字的长对话在同一片段内拆成 2–3 个 3–6 秒镜头，续说镜重申说话人，不在片段之间切断句子。每片 4–30 秒（Seedance 2.5）或 4–15 秒（2.0）整数秒；约 500 字原文对应约 60 秒为软预算。详见技能包根 `references/pacing_v21.md`（V2.31.0）与 `references/humanoid_live_action.md`。

本轮复核须同时核对原文范围/字数、52—68秒总预算、6.0字/秒中心（5.2–6.4字/秒，快不超7.0字/秒）、真实通道容量、完整声轮与动作、原场次边界及场内叙事落点。跨场合计不足30秒不构成强制合片依据；同场无必要碎片须回05/08/11修正。不得删台词或只缩秒数；具体口径见pacing规则。

2026-11-03免图复核：先执行`references/md_first_layout_v2_26.md`的单人/双人30秒完整戏规则。命中时应为NONE、layout_id=null，正文有`站位锁定：第N集｜人物位置关系。`且集数正确；不得残留站位图CH引用、图资产清单项、待补图或生成队列。人数和整场结束须据原文与完整时间轴核验，不仅看单片秒数；其余连续性记录照常检查。

本轮复核须同时核对原文范围/字数、52—68秒总预算、6.0字/秒中心（5.2–6.4字/秒，快不超7.0字/秒）、真实通道容量、完整声轮与动作、原场次边界及场内叙事落点。跨场合计不足30秒不构成强制合片依据；同场无必要碎片须回05/08/11修正。不得删台词或只缩秒数；具体口径见pacing规则。


# Skill 16：三级最终评分（V2.14 Natural Runtime + Coordinate Anchor + Impact/Reaction）

## 性质
只评分，不重写。

正式评分前读取`references/natural_runtime_duration_budget_knowledge.md`与`references/spatial_coordinate_state_anchor_knowledge.md`；动作segment的HARD FAIL结果另读取Skill15的V2.14 impact/reaction核验结论。

## 输入字段
integrity report, all state, `references/scoring_rubric.md`

## 可写字段
- `score_state.json`
- `06_评分报告.md`

## 禁止修改字段
生产内容、Prompt、剧本。

## Gate
1. 每个segment独立评分。
2. 本集所有可评分segment通过后，才允许episode score PASS。
3. 整本只汇总已通过内容；NEEDS_REVIEW/REVIEW_DEPENDENT必须明示。

## 阈值
EP1–20：segment + episode >=95。
EP21+：segment + episode >=80。
不足20集：全剧>=95。

## 单项最低分 + HARD FAIL
严格读取scoring_rubric。总分不能掩盖对白100失败、剧情事件顺序失败或单个坏片段。

## Storyboard/Continuity重点维度
- `blocking_position_continuity`
- `shot_transition_grammar`
- `prefix_cinematic_fidelity`
- `source_traceability`
- `eye_trace_continuity`
- `coverage_economy`
- `group_emotion_coverage_quality`：关系镜是否按叙事目的调用；群体反应、关键个人情绪与空间建立是否各自获得最少充分覆盖；是否避免重复大全景、关系镜过载和无价值近景
- `reference_target_quality`（有外部参考时）
- `runtime_integrity`：自然时长三值、最少必要卡数、occupancy与全段inflation是否真实；容器上限不得被当成目标
- `cross_card_anchor_continuity`：上一卡end与下一卡start的world-space、姿态、接触、道具、视线及动作阶段是否逐字段一致

V2.12时长HARD FAIL和V2.11 Handoff Equality失败不得被总分或其他高分平均掩盖。

V2.13坐标真源/关系拓扑失败与V2.14打击因果、受击身态、疼痛恢复、流派身份HARD FAIL同样不得被平均。

V2.20.3的`RELATION_COVERAGE_OVERUSE`、`KEY_EMOTION_SINGLE_COVERAGE_MISSING`、`GROUP_EMOTION_WIDE_ONLY`、`EMOTION_BEAT_WITHOUT_VISIBLE_PERFORMANCE`同样不得被总分平均；出现任一项直接退回对应生产节点。

V2.20.4进一步将`DIALOGUE_VISUAL_HOLD_OVER_10S`、`REDUNDANT_DIALOGUE_FRAGMENT_SHOT`、`OTS_MULTIPLE_FOREGROUND_OWNERS`、`SINGLE_OWNER_GROUP_BEHAVIOR_LEAK`、`NONCONSECUTIVE_SHOT_NUMBER`和`SINGLE_CLOSEUP_COVERAGE_INSUFFICIENT`列为不可平均HARD FAIL。旧`DIALOGUE_VISUAL_HOLD_OVER_7S`不得阻断V2.20.4项目。

## V2.6新增摄影执行维度
### cinematography_execution_quality
检查逐镜光学与照明是否真正服务Beat：
- lens intent不是参数堆砌；
- focal family与摄影机距离/空间成立；
- motivated light来源清楚；
- exposure/CCT意图服务场景而不是为了专业术语；
- natural crop有摄影感且不损失剧情信息；
- geometry visibility不发明关键空间。

### environment_physics_continuity
检查：
- 风、雨、积水、烟雾、头发、衣物、树叶/招牌等跨镜连续；
- 人物湿度/环境状态合理继承；
- 动态真实但不过度抢戏。

### lens_focus_coherence
检查：
- 长焦/广角/浅景深/深焦/rack focus有明确叙事用途；
- OTS反打透视不会突兀跳变；
- focus transfer与Eye Trace、visual owner一致；
- 精确mm/K/EV/FPS只有验证后才进入Prompt。

## 条件评分：reference_target_quality
仅当项目存在外部导演参考/模板时启用：
- 参考是否被拆成明确role，而非模糊“照着拍”；
- scope是否正确，没有shot→scene→global污染；
- 尊重剧本、资产空间、人物身份和母Visual Bible；
- 低清参考诚实降confidence；
- 参考真正增加镜头价值而不是增加Prompt噪声；
- raw reference字段被编译器隔离。

## 输出
逐片段、逐集、整本状态；列最薄弱维度、hard fail、回炉历史，但不做修复。

## V2.7新增动作评分维度（动作segment适用）
- `combat_choreography_specificity`：逐招是否具体、无概括跳步；
- `combatant_anchor_stability`：敌军/对手/坐骑的world位置、进入路线和状态是否稳定；
- `action_causality_readability`：每招攻→防→接触→受力→结果是否看得懂；
- `action_geography_clarity`：目标方向、战线、1vN威胁方向是否持续清楚；
- `weapon_mount_continuity`：兵器持手/方向和骑战heading/speed/lane是否连续；
- `action_physical_weight`：伤势、疲劳、惯性、材质与冲击反馈是否真实；
- `action_cinematic_fidelity`：动作段是否仍保持母电影Look、真实摄影与DI，不退化为游戏CG/高锐AI动作。


## v21光影与画面质感复核

读取技能包根`references/lighting_material_v21.md`，在本轮核具体受光、颜色落点、材质依据、媒介一致性、女频造型权限、眼部语义和跨片光变前后态。旧光影/DI长前缀停用，不用固定K/光比、灯光种类配额或前缀长度评分；环境连续和关键叙事可读性仍须成立。缺失回03/12/14，不让18补写。模板格式与其余QA不变；文字通过不等于视频效果通过。
