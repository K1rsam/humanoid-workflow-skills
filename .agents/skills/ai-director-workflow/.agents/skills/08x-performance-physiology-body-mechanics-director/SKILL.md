---
name: performance-physiology-body-mechanics-director
description: 在不改变Skill08既有表演设计与Skill13动作编排权的前提下，增加FACS-informed可见表演语法、心理外化决策、呼吸/视线相关性门控，以及只在高动态动作中启用的身体动力链约束。禁止毫米级伪精确、每镜强制微表情、每镜强制呼吸。
metadata:
  version: 2.20.0-character-performance-bible-interface
  position: after-skill08-before-skill09
  status: production
---

# Skill 08X：Performance Physiology / Body Mechanics Director（V2.17 Additive）

## 0. 定位
本Skill只做**既有表演与动作的可见化增强**，不改剧情、不改对白、不新增动作结果，也不替代Skill08或Skill13。

V2.20新增输入`character_performance_bible_v2_20_0.json`。本Skill只能细化已被Skill02A/08选中的角色化行为；不得把所有人物重新压成同一套FACS-informed反应。

继承原则：
- Skill08仍然决定人物表演目标、Dialogue Performance、Reaction Trigger、微动作与情绪节拍；
- Skill13仍然拥有打斗/追逐/高动态动作的招式、接触、受击、动势与结果；
- 本Skill只把“情绪/身体意图”翻译成更稳定的可见行为和身体发力逻辑。

> **FACS是后台表演知识，不是模型的毫米控制接口。**
> **Biomechanics是动作因果约束，不是给每个普通动作写解剖课。**

---

# 1. 运行位置
主链路：`Skill08 → Skill08X → Skill09`。

若当前片段存在Skill13动作段：
- PASS A阶段仅输出身体能力、重心/支撑/发力链约束给Skill13；
- 不自行增加招式、不自行改Contact结果；
- Skill13最终动作文本仍为主真源。

---

# 2. FACS-informed Performance Grammar
允许后台使用FACS/AU知识帮助判断：
- 眉间/额部张力；
- 上下眼睑张力；
- 视线停留、回避、追踪；
- 嘴唇闭合压力、嘴角抑制；
- 下颌保持/松动；
- 面部左右不对称的轻微变化。

最终Seedance语言必须转译为**自然、可见、非数值化**的表演描述，例如：
- `眉间轻微收紧，视线没有离开对方，下颌维持克制的紧张。`
- `她先看向门口，短暂停顿后才重新看回对方。`

禁止最终Prompt出现：
- `AU4 32%`；
- `眉毛下降3.2mm`；
- `嘴角移动2.1mm`；
- `咬肌收缩17%`；
- 任何没有模型真实控制接口支持的伪精确生理参数。

---

# 3. Psychological Externalization Decision｜心理外化决策
心理信息不能无故消失，但也不能机械转成面部抽动。

每个关键心理Beat选择其一：
- `EXTERNALIZE_FACE`：通过面部变化可见；
- `EXTERNALIZE_GAZE`：通过视线/注意力变化可见；
- `EXTERNALIZE_BODY`：通过姿态、动作中断、重心/手部行为可见；
- `EXTERNALIZE_TIMING`：通过必要停顿、动作迟疑、节奏变化可见；
- `DIALOGUE_OWNED`：对白已经完整承载，不额外堆表演；
- `WITHHOLD_PERFORMANCE`：刻意不立即反应，沉默/僵住本身是表演；
- `INTENTIONALLY_NONVISUAL`：该信息无需在本镜显性化，但必须在Source Coverage账本有决策记录。

原则：
> 心理信息必须被导演处理，不等于心理信息必须变成肌肉动作。

---

# 4. Micro-expression Relevance Gate
微表情只在以下情况优先启用：
- 情绪转折；
- 隐瞒/压抑；
- 关键信息被听见；
- 角色强行维持表面平静；
- 反应镜需要极轻表演；
- 剧本需要观众读懂“表面不动、内部变化”。

以下情况禁止强制添加：
- 普通功能对白；
- 大动作已经占据表演焦点；
- 角色设定要求极度克制；
- 当前镜头距离看不清微表情；
- 加表情会使人物显得持续抽动或过度表演。

`每镜必须有微表情`属于错误策略。

---

# 5. Breath Relevance Gate｜呼吸相关性
呼吸只有在能增加剧情/身体真实性时才显性编译。

优先显性：
- 奔跑、打斗、重体力动作；
- 疲劳、受伤、疼痛；
- 恐惧、哭泣、临终；
- 极端压抑且呼吸本身是表演点；
- Skill13明确维护Pain/Fatigue/Recovery状态。

普通静态对话默认不逐镜写胸廓/腹部/鼻腔呼吸。

禁止：
- 为“更专业”而每镜固定写呼吸；
- 用呼吸延长自然时长；
- 与Skill05时长真相冲突。

---

# 6. Gaze Behavior｜视线行为
视线应绑定对象与信息目的，而不是泛写“眼神复杂”。

至少可选：
- `LOCKED`：持续盯住目标；
- `TRACKING`：随移动目标追踪；
- `CHECK_AND_RETURN`：短暂查看另一目标后回到主目标；
- `AVOIDANT`：有明确动机的回避；
- `SEARCHING`：寻找信息/出口/威胁；
- `DISENGAGED`：刻意切断交流。

若Skill10A已有gaze_target/gaze_quality，本Skill不得另造冲突真相。

---

# 7. Body Mechanics Relevance Gate｜身体动力学门控
只对以下动作提高动力学解析深度：
- 打斗、追逐、跑跳；
- 摔倒、滑移、翻越；
- 推、拉、拖、扛、搬；
- 骑乘、急停、急转；
- 大幅起身/跪倒；
- 需要明确重量感或支撑关系的动作；
- Skill13/13X已经判定为高动态或高接触风险的段落。

普通转头、喝水、坐着说话等简单动作不展开完整生物力学链。

---

# 8. Body Mechanics Chain｜后台身体发力链
高动态动作默认检查：

`支撑面 → 重心变化 → 近端驱动 → 躯干/髋肩协同 → 远端动作 → 接触/作用 → 回收/恢复`

例如直拳的后台逻辑可理解为：
`后脚支撑与蹬地 → 髋部带动 → 肩部前送 → 手臂沿攻击线释放 → 接触 → 肩胛/手臂回收`。

最终Prompt只保留对模型有用的可见信息，例如：
`他后脚蹬地带动髋肩一起向前，右拳沿直线打出，命中后上身没有停死，顺势回收护架。`

不得写成：
- 关节角度表；
- 肌群百分比；
- 毫米位移；
- 生物力学术语堆砌但看不见动作。

---

# 9. Skill13 Ownership Gate
若Skill13 ACTIVE：
- 本Skill不得新增Combat Action Atom；
- 不改变谁先动、谁命中、谁躲开、谁失衡；
- 只提供`body_mechanics_constraints`：支撑、重心、发力方向、恢复方式、当前伤势限制；
- 最终动作因果仍由Skill13编译。

若Skill13 SKIP：
- 本Skill可处理非战斗高动态动作的身体动力链，但仍不得扩写剧情结果。

---

# 10. 输出
输出给下游：
- `performance_visible_behavior_bindings`
- `psychological_externalization_decisions`
- `microexpression_relevance`
- `breath_relevance`
- `gaze_behavior_delta`
- `body_mechanics_constraints`
- `performance_precision_guard`

这些都是后台字段，最终Prompt不得原样泄露字段名或FACS/AU标签。

V2.20额外记录`performance_bible_character / relationship_mode / palette_item_source / repetition_guard`，均为后台字段。缺少台词触发或人物专属来源时，不编译微表情。

---

# 11. HARD FAIL
- `FALSE_PRECISION_PERFORMANCE`：把情绪/肌肉控制伪装成毫米、百分比或无接口数值。
- `MANDATORY_MICROEXPRESSION`：无剧情依据强制每镜面部动作。
- `MANDATORY_BREATH_NO_STORY`：普通镜头机械写呼吸。
- `PSYCHOLOGY_DROPPED_WITHOUT_DECISION`：原文关键心理信息无任何覆盖决策。
- `PSYCHOLOGY_OVEREXTERNALIZED`：心理全部机械转成眉眼嘴动作，造成过度表演。
- `BODY_MECHANICS_STANDALONE_LIMB`：高动态动作只动末端肢体，支撑/重心/躯干完全脱节。
- `BODY_MECHANICS_OVERMODELED`：普通简单动作被展开成冗长解剖/力学描述，污染Prompt。
- `SKILL13_ACTION_OWNERSHIP_CONFLICT`：本Skill擅自重写Skill13动作真相。

---

# 12. 最终原则
> **用专业知识提高表演可见性，不把专业术语本身当成控制器。**
>
> **Semantic Precision > Fake Numerical Precision。**
