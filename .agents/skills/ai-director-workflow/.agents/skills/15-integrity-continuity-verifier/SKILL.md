---
name: integrity-continuity-verifier
description: 只读核验V2.21.1正式产物的原文、自然时长合同、格式、直接执行语义、人物表演、4:1、空间/跨卡连续、资产绑定与发布完整性；只报告并路由，不改Prompt。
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


# Skill 15：完整性与连续性只读核验

先读取项目根 references/current_rules_v2_21_0.md、references/output_format_v2_21_0.md 和 references/hard_fail_registry_v2_21_0.md。按片段类型再读取对应自然时长、空间、动作/VFX、摄影或车辆知识文件。

## 性质

只读。可写coverage/integrity报告和failure路由，禁止修改剧本、状态、镜头或Prompt正文。任何HARD FAIL在进入Skill16前必须回炉。

## 真源与结构

逐卡检查：

- 双区结构唯一且顺序正确。
- 本片段对应原文为直接逐字原文，无locator/行号/资产tag。
- 分镜原文映射逐镜直接展示逐字原文，镜头号连续。
- 直接执行区剧情自包含，不含“按原文/见上文”等引用。
- 固定场景锚点（需要时）、站位锁定、连续卡开镜状态锚点位于镜头1前。
- raw坐标、UID、JSON/YAML、QA/Skill字段、后台枚举不泄露。
- 直接执行区不得出现H/C slot、`MATCH_CONTINUE / EDITORIAL_CUT / SCENE_BREAK`、canonical hash、`阶段=`、`上卡已毕`；`@[...]`资产标签仍合法。连续卡开镜状态必须是自然完成态，不是后台阶段码。

建立全剧atom覆盖账本：COVERED / MISSING / DUPLICATED / INHERITED_STATE / INTENTIONALLY_NONVISUAL。状态继承不得误判为事件重演。

## 叙事驱动镜头决策合同

实际运行：

    python scripts/qa_cinematic_decision_contract_v2_21_1.py <project> --report <project>/state/cinematic_decision_qa_v2_21_1.json

核验每个Beat默认单镜，多镜仅2–3镜且各有独特价值和可见切点；镜头覆盖与`shot_plan.json`一致；Visual Bible为最终风格权威；命名创作者不进入执行层；参考图不伪造Blocking所有权。

## V2.21紧凑镜头格式

实际运行：

    python scripts/qa_compact_shot_format_v2_21_0.py <project> --report <project>/state/compact_shot_format_qa_v2_21_0.json

每镜由紧邻的“时长：N秒”与“镜头N：正文”组成。逐镜时长为正数，可用小数秒，精确合计等于卡级整数抽卡时长。起止时间码由派生视图累计，剧本核对区保持原文。

## V2.21.1 Natural Runtime正式合同

实际运行且必须写入canonical报告路径：

    python scripts/runtime_critical_path_gate.py --project <project> --report <project>/state/runtime_feasibility_report.json

`state/temporal_beat_graph.json`必须含与正式卡完全一致的`locked_card_ids`、`minimum_necessary_card_count`、每个必要相邻分卡边界的`card_boundary_reasons`和精确`formal_sha256`。报告必须绑定当前阶段图SHA、runtime Gate SHA及全部正式卡SHA；图、脚本或正式卡变化后旧PASS不得复用。`FAIL`或`NEEDS_REVIEW`均回05，并按根因联动08/11/13→14→15。

## 直接执行语义与当前4:1门禁

实际运行：

    python scripts/qa_direct_execution_semantics_v2_21_1.py <project> --report <project>/state/direct_execution_semantics_qa_v2_21_1.json
    python scripts/qa_single_relation_ratio_v2_20_11.py --project-root <project> --inventory <project>/state/asset_inventory.txt --ratio-ledger <project>/state/single_relation_ratio_ledger_v2_20_11.json --json <project>/state/single_relation_ratio_qa_v2_20_11.json

当前4:1脚本直接理解V2.21.1紧凑关系位句法；不得用旧等比分配适配器、只看账本或忽略脚本非零退出伪造PASS。净单人镜出现画内道具交接，或“单人近景”同时宣称中景/全景起幅却无明确推进到近景，均为HARD FAIL。

## 对白、人物与反应

- 逐字对白、说话人、打断/抢话/OV/VO/OS归属正确。
- 同一源对白拆镜/跨卡续说时，后续每段重申正确说话人；冒号后台词无资产标签且不重复。
- 主要人物Performance Bible存在且READY；反应读取当前关系模式、刺激评估和升级触发，禁止跨人物通用模板。
- 连续主镜持续提供有效动作、表演或信息。转移到实际听者时保持原说话人的声源连续，未接话前听者口型正确。集中复核成串短镜及无效等待。
- 戏剧冲击和直接动作目标按reaction ledger核真实刺激和反应。当前镜头可见者和所用资产就地对应。
- 台词前动作完成再开口；同主体同角度无信息增量的动作/对白不拆成跳切。

通过 V2.28 统一入口核 Performance Bible、直接对白、拆分对白、当前对子、反应覆盖、刺激评估和直接执行语义，包括本镜用图。

## 单人镜、关系位与大景

- 主拍单人镜按净单人近景 : 当前对子关系位 = 4 : 1，并符合逐集账本。
- CLEAN_SINGLE只用单人近景/反应近景，无任何人物关系前景或未入画群体行为。
- RELATIONSHIP_SINGLE主体、唯一虚焦肩和命名轴线两人恰好属于current exchange pair；摄影机在轴线同一侧。
- physical presence不能替代current exchange pair资格；下台、离场、跟上、接话、打断后对子及时更新。
- 大景通过必要性Gate；普通对白和静态情绪不重复建场。
- 反应/关系位选择正确后才做比例平衡，不能为4:1换掉视觉主人。

必须运行4:1、说话人/大景、净单人近景/命名轴线和group emotion QA。

## 空间、状态与剪辑

- 后台Canonical保留Scene Frame、World X/Z、Seat/Zone拓扑、Pose、Facing、Contact、Prop-hand、Gaze、Motion/Action Phase。
- 摄影机/景别变化只改变screen projection；无可见走位不得换座、换邻接、改道具或重置动作。
- 同卡后续镜继承人物和道具全状态；连续卡上一卡end逐字段等于下一卡start，不重演动作。
- Master Anchor服从文字Canonical；REQUIRED场景Anchor和同源景别组均CONFIRMED。
- 关系轴、眼线、屏幕运动方向、Eye Trace、遮挡与前中后景信息可读。
- 相邻镜头无同主体相似静止跳切；A尾/B首接口成对设计，无机械时长切口、冻结重启或padding。

必须运行空间继承、Master Anchor pyramid、final schema与跨卡接口QA。

## 摄影、光影与镜头运动

- 每镜有叙事成立的固定或运动方案，运动包含起幅、单一路径和落幅；无无动机环绕/乱晃。
- 焦段、机位距离、景深、焦点转移与物理空间相容，关键嘴、眼、手、道具、接触点、VFX来源/结果不被裁切或虚化。
- 人物主光/逆光/侧逆轮廓光可追溯当前场景光源；反打光向、曝光、色温和practical连续。
- 风雨、积水、湿度、衣摆/发丝与环境响应连续；精确参数只有证据Gate允许时出现。

## 动作、VFX、车辆

- 动作片段有13A预演，保持setup→response/opening→attack/contact→reaction/result→recovery；关键接触、受击、动势、范围和疼痛状态可读且不倒带。
- 背景行动持续；武器持手、接触拓扑、坐骑/车辆方向和速度阶段连续。
- 修仙特效双Gate正确；重大法术保留来源、成形、路径、作用、环境/光照反馈和余效，未ACTIVE时不误注入。
- 车辆/升格/高光通过必要性Gate；门、座位、手部、衣摆/随身物、主运动方向、车队顺序和动作phase连续；升格恢复正常速度。

## 资产与交付

- 每张正式卡有finalizer PASS报告，binding_coverage=1.0；finalizer幂等。
- 只有直接区绑定已登记CH/SC/PR/SE；一般对白与Rendered Text无tag，核对区无污染。
- 当前画幅来自用户/平台/项目锁，不受参考或其他项目污染。
- `release_manifest.json`必须列入`state/temporal_beat_graph.json`和`state/runtime_feasibility_report.json`；发布契约Gate须验证二者存在且runtime报告仍新鲜。
- ZIP存在且不含raw、cache、临时文件、未授权DOCX/PPTX或旧版本说明。

在交给Skill16前还必须实际运行：

    python scripts/qa_validate.py <project>
    python scripts/release_contract_gate.py --project <project> --report <project>/state/release_contract_gate_report.json

## 输出与路由

每个失败记录failure_id、文件/镜头证据、影响范围和唯一上游路由：源事实01；人物02A/08/08X；场景04；时长05；参考06；Blocking/状态09/10/10A/10B/10C；分镜11/11X；摄影12；动作/VFX13/13X；编译/资产14。修复后只重跑脏化依赖链，但必须重新经过15→16→17。


## v21光影与画面质感复核

读取技能包根`references/lighting_material_v21.md`，在本轮核具体受光、颜色落点、材质依据、媒介一致性、女频造型权限、眼部语义和跨片光变前后态。旧光影/DI长前缀停用，不用固定K/光比、灯光种类配额或前缀长度评分；环境连续和关键叙事可读性仍须成立。缺失回03/12/14，不让18补写。模板格式与其余QA不变；文字通过不等于视频效果通过。
