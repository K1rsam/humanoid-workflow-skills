---
name: reference-previs-target-director
description: 解析用户提供的导演模板、参考图/视频/分镜图、优秀成片或失败样例，把“参考”拆成构图、机位、镜头透视、运动、调度、光线、色彩、表演、VFX、转场、节奏等独立视觉目标；只输出可执行视觉语法，不让参考覆盖剧本、资产真相或人物身份。
---

# Skill 06：导演参考拆解、Previs视觉目标与Shot Card

## 最高原则
参考不是“照抄对象”，而是**可拆解的导演证据**。

必须先读取：
- `references/reference_previs_shotcard_knowledge.md`
- `references/storyboard_shot_logic_knowledge.md`
- `references/cinematic_di_grade_knowledge.md`
- `references/continuity_geometry_storyboard_knowledge.md`

本Skill存在的目的，是把用户给出的外部模板/参考图/参考视频中的**方法与视觉目标**翻译为后续Skill可以安全使用的结构化约束。

## 输入字段
- visual_bible
- scene asset context
- segment_map
- 用户显式提供的导演模板/截图/参考图/参考视频/成片样例/失败样例（可选）
- 用户对参考的用途说明（若有）
- platform/model profile

## 可写字段
- `reference_target_plan.json`
- `reference_sources`
- `reference_role_map`
- `scene_visual_targets`
- `segment_visual_targets`
- `shot_reference_targets`
- `reference_conflicts`
- `reference_confidence`
- `director_shot_card_blueprint`

## 禁止修改字段
- 剧本事实、对白、事件顺序、人物关系、关键动作结果
- 场景资产已确认的空间结构
- 人物/道具人工绑定
- visual bible已经LOCKED的母风格核心（除非用户明确要求重做视觉圣经）
- 分段边界
- 后续最终Prompt正文

## 参考类型先分类
每个外部参考必须先判断`reference_kind`：
1. `METHOD_TEMPLATE`：导演/工作流模板截图，只学习方法和字段组织，不把里面具体剧情内容带入项目。
2. `COMPOSITION_REFERENCE`：构图/人物层次/前景/负空间。
3. `CAMERA_REFERENCE`：机位、高度、轴线、镜头透视、焦段语义。
4. `MOVEMENT_REFERENCE`：摄影机起点、路径、速度、终点、揭示方式。
5. `BLOCKING_REFERENCE`：人物站位/走位/三角关系/距离变化。
6. `LIGHTING_REFERENCE`：光源方向、软硬、脸部塑形、环境层次。
7. `COLOR_DI_REFERENCE`：综合色彩、高光/中间调/黑位、肤色、密度。
8. `PERFORMANCE_REFERENCE`：人物动作神态、反应时机、表演强度。
9. `VFX_ACTION_REFERENCE`：动作相位、特效路径、接触/结果、时间调制。
10. `TRANSITION_EDIT_REFERENCE`：遮挡切换、match cut、eye trace、节奏。
11. `OUTPUT_EXAMPLE_GOOD/BAD`：成功/失败生成结果，仅用于反推可执行性。

一个参考可以有多个role，但每个role必须单独记录，禁止把“参考某张图”当成模糊总指令。

## Reference Role Decomposition
对每个参考，后台至少记录：
- `reference_id`
- `scope`: project / stage / scene / segment / shot
- `reference_kind`
- `role_tags[]`
- `what_to_keep[]`
- `what_to_ignore[]`
- `translation_constraints[]`
- `confidence`: HIGH / MEDIUM / LOW
- `source_resolution_quality`
- `conflicts_with`
- `priority`
- `user_explicit`

### 低清参考
如果截图/缩略图分辨率不足，只允许吸收**可可靠观察到的结构**。
禁止因为想“分析完整”而编造看不清的文字、焦段、镜头参数或人物细节。
低清模板可以学习卡片结构、参考媒体组织、流程字段，但不可假装读取不可辨识小字。

## 参考作用域
### Global
只影响全剧视觉方法/摄影原则，必须通过Skill03视觉圣经吸收后才能成为母规则。

### Scene
可以影响一个场景的摄影/光线/构图基线，但不得改变场景资产空间真相。

### Segment
可以给某个15/30秒单元设定视觉策略，例如“主要使用静态关系镜+一次前景揭示”。

### Shot
只影响具体镜头某一维度，例如“该镜使用门框前景遮挡”“该镜起始在肩后、横移抹出主体”。

## 参考必须拆维度，禁止整图照搬
一个参考图/视频要翻译成明确可执行项目：
- 主体与视觉拥有者
- 前/中/后景层次
- 主体画面位置
- 镜头高度/角度
- 关系前景
- 镜头透视/焦段语义
- 景深/焦点行为
- 摄影机运动路径
- blocking
- eye trace
- 光线方向/质地
- 色彩/DI
- 表演micro-beat
- VFX/动作阶段
- 时间调制
- 入镜/出镜/切镜方式

最终不写“像某张图/某导演”，而是写这些可执行约束。

## 参考冲突裁决
优先级：
`剧本事实 > 人工确认的场景/人物资产真相 > LOCKED母视觉圣经 > 连续性/站位状态 > 用户对当前参考的明确用途 > 外部参考本身`

例如：
- 参考图门在左边，但场景资产门在右边：**不能照参考图换门**；只可借它的前景构图/光线/镜头距离。
- 参考人物穿红衣，但人工人物资产是黑衣：不继承红衣。
- 参考是9:16，而项目16:9：只抽取构图意图，重新构图，不拉伸。
- 参考色调和母Look冲突：只在用户明确要求改变Look时路由回Skill03，否则忽略冲突色调。

## 参考角色限定（Role-Bound Reference）
默认每个参考只作用于被批准的维度。

例如：
`ref_A`用途=CAMERA_MOVEMENT，仅可借“从柱后横移抹出人物”的路径；不能顺便继承它的人物外观、服装、场景、色调。

这样避免多参考互相污染。

## Shot Card Blueprint
吸收外部模板“每个镜头/片段是一张可审阅卡片”的优点，但不把UI字段全塞进Prompt。

后台`director_shot_card_blueprint`可以包含：
- source atoms
- segment/shot UID
- beat / shot intent
- visual/audio owner
- blocking snapshot
- approved reference roles
- camera/framing target
- performance target
- transition in/out
- style target
- continuity in/out
- Seedance execution notes
- human review notes

它只是**数据视图**，不成为新的剧情真源。

## 参考图/视频与资产的区别
- **资产**：人物/场景/道具的生产绑定与空间真相，由人工管理，仍不自动@。
- **导演参考**：只告诉系统“如何拍/如何呈现”，不自动决定角色是谁、穿什么、场景有什么。

本Skill不得用外部参考绕过原有人工资产规则。

## 给后续Skill的输出
- Skill07（导演Treatment）：读取reference targets，只把允许的视觉方法写进导演底稿。
- Skill09（Blocking）：只读取BLOCKING/COMPOSITION类参考，不让参考改变已确认场景几何。
- Skill11（分镜）：读取shot/segment visual targets，结合Beat、连续性、Eye Trace、Coverage Economy重新决策，不机械复刻参考。
- Skill14（Prompt编译）：只能接收已经被Skill11消化后的视觉约束；原始reference_id、URL、文件名、缩略图说明不得进入Seedance直接Prompt。
- Skill12/14/15/16：验证参考没有覆盖剧本/空间/身份，也没有导致风格漂移或Prompt过载。

## 空参考模式
用户没有提供参考时：
- 写`reference_target_plan.status = NO_EXTERNAL_REFERENCE`
- 不阻塞流程
- 不允许系统为了“找灵感”每个剧本自动上网随机搜图
- 继续使用本地经过版本管理的专业知识库

## Result-to-Target Review Overlay（可选，不新增Skill）
当用户后续把实际Seedance生成结果/失败样例回传时，可把结果挂回对应Director Shot Card，但结果**不是新的剧情真源**。
后台可记录：
- `generation_results[]`
- `target_match_assessment`: composition / blocking / camera / movement / performance / lighting / style / continuity / model_execution
- `deviation_from_approved_reference_roles[]`
- `human_acceptance`: ACCEPT / REJECT / PARTIAL / UNREVIEWED
- `golden_case_candidate`: true/false
- `reusable_lesson_candidate[]`

只有人工确认ACCEPT/PARTIAL且经过Skill12、14–16复核的经验，才可进入Golden Case候选；禁止从单次“看起来不错”的结果自动改写全局知识库。

## V2.20.7 车辆到达/离开参考的Role-Bound拆解

用户提供上车、车辆行驶、下车升格或人物高光视频时，必须把连续片段拆成独立reference role：

- `TIME_MODULATION_REFERENCE`：升格触发、被强调的动作阶段、恢复正常速度的落点；
- `VEHICLE_ACTION_PHASE_REFERENCE`：接近车门、把手接触、开门、入座/出座、关门的状态链；
- `VEHICLE_MOTION_REFERENCE`：车辆/车队运动方向、速度相位、路线、视差和到达关系；
- `NARRATIVE_HIGHLIGHT_REFERENCE`：人物何时取得唯一注意力、镜头如何完成身份/权力/态度确认；
- `TRANSITION_EDIT_REFERENCE`：门框/车身遮挡、match-on-action、脚部到面部的信息尺度递进。

`what_to_ignore`至少包括参考中的具体人物、服装、车型、车队规模、豪华等级、建筑、时段、光色和剧情目的地，除非用户另行明确指定。参考通过Skill11的车辆剧情Gate后才可采用；参考中完整五镜套装不得直接升级为全局模板。
