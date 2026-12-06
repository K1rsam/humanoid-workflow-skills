# V2.28.0 阶段索引：文件与小节（唯一读取路由）

本表是V2.28.0的执行路由真源。**规则内容本身不变**，全部条款仍在references/原文件中；本表只规定“哪个阶段读哪个文件的哪一段”，以此消灭全库整读和跨阶段重复读取。

## 常驻集合（启动时读一次，全程不重读）

| 文件 | 行数 | 作用 |
|---|---:|---|
| `SKILL.md`（根） | ~120 | 编排、顺序、握手、后编译链 |
| `references/current_rules_v2_21_0.md` | 157 | 规则矩阵总表 |
| `references/output_format_v2_21_0.md` | 112 | 正式卡与SoulInk v28输出契约 |
| `references/pacing_v21.md` | 86 | 时长/分片/镜长唯一依据 |
| `references/md_first_layout_v2_26.md` | 105 | MD先行与按需站位图合同 |
| `references/wusui_storyboard_baseline_v2_27.md` | 52 | 分镜基准 |

常驻集合合计约630行。它们在第一个涉及的阶段读取一次后常驻，**任何阶段不得以“重新确认规则”为由重读**。

## 阶段路由表

每个阶段只读“必读文件”列出的文件/行段；其余文件按触发条件读取。行段格式为`文件#起-止`。

| 阶段 | 必读文件（除常驻外） | 条件读取 | 本阶段产物 |
|---|---|---|---|
| 01 剧本原子化 | `.agents/skills/01-screenplay-atomizer/SKILL.md`；[场头证据](text_batch_evidence.md)和[关键源动作](source-actions.md) | — | `script_manifest.json`、`script_atoms.json`、canonical实体 |
| 02 剧作分析+Bible（合并） | `.agents/skills/02-dramaturgy-analysis/SKILL.md`（151行，含两部分）；`references/character_voice_microperformance_knowledge_v2_20_0.md` | `references/character_state_emotion_execution_v2_23_0.md`（只首次，常驻） | `dramaturgy.json`、`01_剧本分析报告.md`、`character_performance_bible_v2_20_0.json`、`character_state_manifest.json` |
| 03 视觉圣经+场景资产（合并） | `.agents/skills/03-visual-bible-cinematic-look/SKILL.md`（81行）；`references/lighting_material_v21.md`（84行，读一次后常驻） | `references/scene_fixed_anchor_frame_knowledge.md` | `visual_bible.json`、`02_全剧视觉圣经.md`、`asset_context.json`、每集`00_本集资产清单.md` |
| 05 自然时长分段 | `.agents/skills/05-natural-runtime-segmentation-director/SKILL.md`（25行）；`references/natural_runtime_duration_budget_knowledge.md#1-65` | `references/natural_runtime_duration_budget_knowledge.md#66-105`（审计/报错时） | `segment_map.json`、`state/temporal_beat_graph.json` |
| 06 参考拆解【条件】 | `.agents/skills/06-reference-previs-target-director/SKILL.md`（196行） | 仅用户提供参考图/视频/模板/成片时启用；否则写`SKIPPED(NO_REFERENCE_PROVIDED)` | `reference_target_plan.json` |
| 07 Treatment | `.agents/skills/07-director-treatment-writer/SKILL.md`、[原场到镜头](humanoid_craft_and_roles.md)、[取本批资料](text_batch_evidence.md) | — | `treatment_plan.json` |
| 08 表演+生理（合并） | `.agents/skills/08-performance-dialogue-director/SKILL.md`（197行）；`references/character_state_emotion_execution_v2_23_0.md`（若未常驻） | `.agents/skills/08x-performance-physiology-body-mechanics-director/SKILL.md`（206行，仅高动态/表演同质化风险片段） | `performance_plan.json`、`performance_plan.shots[]` |
| 09 Blocking+连续（合并） | `.agents/skills/09-blocking-staging-director/SKILL.md`（463行，含三部分）；`references/character_relative_station_rules.md`（32行，读一次后常驻）；`references/continuity_geometry_storyboard_knowledge.md` | `references/physical_capability_action_handoff_background_motion_knowledge.md`（动作片段）；`references/rolling_continuity_checkpoint_knowledge.md`（检查点报错时） | `blocking_plan.json`、`continuity_ledger.json`、`blocking_pin_ledger`、`04_人物连续性表.md` |
| 13A 动作预演【条件】 | `.agents/skills/13-action-vfx-director/SKILL.md` | 仅含动作片段的集；整集无动作写`SKIPPED(NO_ACTION_SEGMENTS)` | `action_vfx_plan.json`（预演部分） |
| 13X-A【条件】 | `.agents/skills/13x-xianxia-vfx-action-director/SKILL.md`（609行） | 仅修仙语义+特效事件双Gate ACTIVE | VFX prepass |
| 10A 空间锚点【条件】 | `.agents/skills/10a-spatial-coordinate-state-anchor-director/SKILL.md`（550行） | 多人物正式卡或复杂走位必需；简单单人/双人场登记`SIMPLE_PRESENCE`并跳过 | canonical锚点、`seat_zone_topology` |
| 10C【条件】 | `.agents/skills/10c-scene-blocking-reference-asset-director/SKILL.md` | Humanoid 当次启用站位图且场景复杂 | 站位需求与图卡计划 |
| 11 分镜+11X+12（合并） | `.agents/skills/11-shot-editing-director/SKILL.md`；`references/wusui_storyboard_baseline_v2_27.md`；`references/cinematic_decision_layer_v2_21_1.md`；`.agents/skills/12-cinematography-execution-director/SKILL.md`；`references/cinematography_execution_lens_light_physics_knowledge.md` | `references/shot_information_attention_routing_knowledge.md`、`references/eye_trace_coverage_economy_knowledge.md`（11X争议时）；`references/storyboard_shot_logic_knowledge.md#1-60`（切镜拿不准时） | `shot_plan.json`、`state/cinematic_decision_state.json`、`cinematography_plan.json`；通过镜头决策检查，回写`temporal_beat_graph.json` |
| 13B/13X-B/13Y【条件】 | `.agents/skills/13-action-vfx-director/SKILL.md`、`.agents/skills/13y-physical-response-chain-director/SKILL.md` | 仅动作/VFX片段 | 动作绑定与受力反应 |
| 14 raw编译→门禁 | `.agents/skills/14-seedance-prompt-compiler/SKILL.md`（137行） | `references/prompt_control_budget_knowledge.md`（预算超限时） | `_tmp/raw_cards/*.raw.md`、正式卡、`state/gates_v2_28_report.json` |
| 15/16/17 门禁与交付 | `references/hard_fail_registry_v2_21_0.md`（71行）；`.agents/skills/17-final-calibration-gate/SKILL.md` ；按[三岗交接与观众所见](humanoid_craft_and_roles.md)、逐项复核[关键源动作](source-actions.md)，使用[首尾接戏](text_batch_evidence.md)复验本批变动的边界 | `references/scoring_rubric.md#1-90`（评分阈值与单项最低分）；`#147-218`（争议时） | `state/gates_v2_28_report.json`读取结果、`score_state.json`、`calibration_state.json` |
| 18 只读导出 | `.agents/skills/18-soulink-v28-export/SKILL.md`（76行）；`.agents/skills/18-soulink-v28-export/references/output-format.md` | `references/md_first_layout_v2_26.md#52-96`（站位引用复核时） | 三份交付MD、同版文字交接、锁定接缝台账；图片制作后接实图验收 |

## 条件回合判定表（V2.28新增，可机器判定）

| 条件 | 判定输入 | 不命中时的结构化记录 |
|---|---|---|
| 06 | 用户消息/项目配置中的参考图、参考视频、导演模板、优秀成片、失败样例 | `{"stage":"06","status":"SKIPPED","code":"NO_REFERENCE_PROVIDED"}` |
| 13A / 13B | `script_atoms.json`中`ACTION/VFX`原子数 | `{"stage":"13A","status":"SKIPPED","code":"NO_ACTION_SEGMENTS"}` |
| 13X-A / 13X-B | 修仙语义Gate与特效事件Gate均ACTIVE | `{"stage":"13XA","status":"SKIPPED","code":"XIANXIA_GATE_INACTIVE"}` |
| 10A | 每张卡具名人物数≥3，或存在跨区走位/复杂调度 | `{"stage":"10A","status":"SKIPPED","code":"SIMPLE_PRESENCE"}` |
| 10C | 站位图已启用，且场景复杂度标记为COMPLEX（多区/多人/结构遮挡） | Humanoid 默认文字锚点，执行 09 与适用的 10A。启用站位图后的简单场景记 `SCENE_SIMPLE` |

跳过只改变“要不要执行”，不改变任何Gate语义：15/17按“未启用”核对，不把合法跳过记成缺失。

## 规则去重声明（V2.28）

V2.27中重复出现在多个SKILL.md头部的以下段落已收敛为本索引条目，正文只在references/原文保留一处：时长/分段/镜长段（原重复10处）、“V2.27接入”段（原重复10处）、光影替换段（多处在04/09/14/18，归口`lighting_material_v21.md`）。各子skill保留自己的规则正文，删除的仅是跨文件复述。
