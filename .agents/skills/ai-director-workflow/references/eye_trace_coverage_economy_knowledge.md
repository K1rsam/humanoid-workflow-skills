# Eye Trace / Visual Attention Continuity / Coverage Economy 知识库（V2.4）

用途：在V2.3已经稳定的轴线、站位、OTS、景别衔接基础上，进一步解决两类“能剪但不够顺/能拍但镜头过多”的问题：
1. **Eye Trace / 视觉注意力连续性**：上一镜观众正在看哪里，下一镜最重要的信息应该怎样承接。
2. **Coverage Economy / 镜头经济性**：每一个镜头必须证明自己有不可替代的叙事价值，避免为了“导演感”过度coverage。

> 这两套规则都不是机械硬模板。Emotion / Story / Rhythm优先于Eye Trace；叙事完整性优先于“少镜头”。如果打破规则能明显提升剧情、情绪或节奏，可以打破，但必须有明确理由。

---

## 一、主要专业来源与学习结论

### 1. Walter Murch — Rule of Six / Eye Trace
- 核心结论：剪辑优先级首先是情绪、故事、节奏，其后才是eye trace、二维画面关系和三维空间。
- Eye Trace关注的是观众视线在连续镜头之间的位置与移动，不应让观众每次切镜都重新“找重点”。
- 因此本工作流不能把eye trace变成凌驾剧情的硬规则，而应作为“让切镜更顺、更快读懂”的重要辅助维度。

### 2. Adobe — Editing / Eye Trace
- 观众上一镜聚焦的位置，与下一镜第一视觉重点之间不宜无理由跨越过大。
- Eye trace可以通过blocking、camera、color、lighting、cut共同完成。
- 连续剪辑要问：上一镜观众看哪里？下一镜最先应该看到哪里？当前cut会不会打断这条注意力路径？

### 3. Adobe — Continuity Editing
- Eye trace不仅是“眼睛位置相近”，而是视觉重点连续。
- 可以利用人物视线、运动方向、颜色、亮度、构图把观众视线引到下一镜需要阅读的位置。
- Eye trace也可故意被打断，用于惊吓、信息隐藏、失衡感等明确叙事目的。

### 4. ASC — Where Do You Put the Camera?
- Wide/dirty OTS/人物blocking的价值之一，是让观众清楚人物地理关系和情绪关系。
- reaction shot不仅是补coverage，它承担观众情绪解释。
- 因此eye trace要与reaction owner、blocking和关系镜统一设计，而不是后期单独修补。

### 5. ASC — Analyzing a Script / Script Lining
- Shot coverage应围绕beat与故事需要建立，而不是“所有景别都拍一遍”。
- 某个beat需要wide就拍wide，需要medium就拍medium；beat升级才进入更近或更主观的coverage。
- 这直接支持“Coverage Economy”：镜头数量由故事需要决定，不由模板决定。

### 6. Adobe — Shot List / Master Shot
- Shot list的目的是拿到“讲清故事所需的coverage”，不是越多越好。
- 过度detail和过度coverage都会降低效率；complex master / thoughtful blocking有时能减少额外机位。
- Master shot的价值是空间、动作和连续性安全网，但并不意味着每场都必须先拍一个平铺wide再拍所有single。

### 7. StudioBinder / Filmmakers Academy — Coverage Planning
- 常见错误之一是overshooting unnecessary coverage。
- 更有计划的master、two-shot、OTS或移动master可以覆盖多个beat，减少重复setup。
- “有coverage”不等于“每个人每句台词都必须有一个镜头”。

---

# 二、Eye Trace：把连续镜头设计成一条“视觉注意力路径”

## 2.1 每一镜新增两个核心问题
在决定cut之前必须回答：
1. **观众在上一镜结束时最可能看哪里？**
2. **下一镜最重要的信息，观众应该第一时间看到哪里？**

后台记录：
- `outgoing_eye_anchor`：上一镜最后视觉焦点（人物眼睛、手、道具、画面区域等）
- `incoming_eye_anchor`：下一镜第一视觉焦点
- `outgoing_screen_x/y`
- `incoming_screen_x/y`
- `eye_trace_driver`：gaze / action / motion / brightness / color / focus / composition / cut
- `eye_trace_distance`：near / medium / far（后台可用归一化坐标估算）
- `eye_trace_exception_reason`

## 2.2 默认顺眼原则
如果剧情没有要求观众“重新搜寻画面”，下一镜核心信息优先落在上一镜视觉焦点附近，或通过明确的视觉引导把眼睛带过去。

合法承接方式：
- **视线承接**：A看向画右 → 下一镜重要对象出现在观众自然预期的画面区域。
- **动作承接**：手向某物伸去 → 下一镜insert让物体出现在动作终点附近。
- **运动承接**：主体向画右运动 → 下一镜继续用相近运动矢量或合理落点。
- **亮度/色彩承接**：上一镜高亮/高饱和重点 → 下一镜对应区域出现新的高优先级信息。
- **焦点承接**：同一构图可rack focus，不必为了小反应硬切。
- **构图承接**：人物眼睛/关键道具在连续镜头中保持相近视觉高度或合理偏移。

## 2.3 Eye Trace不是“强制把重点永远放同一位置”
禁止把eye trace机械化为：
- 每镜主角都在同一个三分点；
- 所有正反打眼睛高度完全一样；
- 不允许画面重点从左跳右。

可以故意进行`far eye shift`，但需明确叙事目的：
- sudden reveal / surprise
- comedy misdirection
- danger reveal
- subjective confusion
- power shift
- deliberate visual reset

如果故意让观众找信息，必须记录`eye_trace_exception_reason`，并保证这是叙事设计，而不是随机构图。

## 2.4 Eye Trace与正反打
OTS正反打除了轴线/eyeline正确，还要检查：
- A镜头结束观众聚焦A眼睛/表情；
- 切B时B的脸不要无理由落在画面完全相反、距离很远的区域；
- matching OTS可以保持相似头部高度、眼睛高度和视觉重心，让观众瞬间读到B的反应；
- 如果要制造权力变化，可以有意打破对称，但要有beat依据。

## 2.5 Eye Trace与Insert
Insert不是“为了有细节就切”。
最顺的insert通常来自明确视觉触发：
`人物看/碰/递/发现 → cut → 物体`。
后台要求insert记录：
- `insert_trigger`
- `source_gaze_or_action`
- `incoming_eye_anchor`

如果没有人物视线、动作或信息需要，单独插入一个漂亮道具特写通常属于低价值coverage。

---

# 三、Coverage Economy：镜头不是越多越像导演

## 3.1 镜头存在价值测试（Shot Necessity Test）
每一个镜头生成后必须回答：

**删掉这一镜，以下哪一项会明显损失？**
- `story_information`：剧情/关键事实会丢失
- `emotional_information`：关键反应/表演会丢失
- `spatial_clarity`：人物/动作空间会变不清楚
- `action_clarity`：动作阶段/因果会断
- `rhythm_function`：节奏、喜剧包袱、停顿会明显变差
- `continuity_bridge`：剪辑接点会断裂或跳切
- `visual_reveal`：信息揭示方式会失效
- `model_executability`：一个镜头承担太多信息，拆开后模型才可执行

如果全部为False，该镜头为`redundant_coverage_candidate`。

后台字段：
- `coverage_role`
- `shot_unique_value[]`
- `deletion_impact`
- `redundancy_with_shot_uid`
- `merge_candidate_with_shot_uid`
- `keep_reason`
- `coverage_economy_score`

## 3.2 优先“最少充分覆盖”，不是“最少镜头”
目标：**Minimum Sufficient Coverage**。

不是：
`能1镜拍完就绝不切。`

而是：
`在剧情、情绪、空间、动作和Seedance执行都清楚的前提下，不增加没有新价值的镜头。`

如果一镜可以自然承载两个beat，优先考虑：
- complex master
- two-shot hold
- dirty OTS hold
- rack focus transfer
- motivated camera move
- blocking-driven reframing

而不是自动拆成：
`关系镜 → A近景 → B近景 → 手部特写 → 反应近景`。

## 3.3 镜头合并规则
两个相邻镜头可合并，当：
- 同一beat；
- 同一主体/关系；
- 第二镜没有新增关键视觉信息；
- 固定hold或轻微reframe就能完成；
- 合并不会超过Seedance复杂度/时长预算。

典型：
- A说一句后又给A几乎相同近景 → 合并hold。
- B的微反应很小且两人在同一纵深 → 优先rack focus而非另切机位。
- 递合同动作+合同insert，如果合同文字不是当前关键 → 可能留在关系镜内，不单独切insert。

## 3.4 镜头不能因为“安全coverage”进入最终Prompt
传统片场可以多拍安全coverage，但这里输出的是**最终AI生成镜头计划**，每一镜都消耗15/30秒的模型执行预算。

因此：
- 后台可以保留`coverage_option`概念；
- 进入最终Prompt的必须是`selected_final_coverage`；
- 纯“保险镜头”如果最终剪辑不需要，不应让Seedance生成。

## 3.5 什么时候宁可多一镜
Coverage Economy不能牺牲：
- key reaction
- clear action phase
- important prop reveal
- spatial reset after blocking change
- punchline timing
- scene/relationship reorientation
- model executability

如果删镜后导致观众理解更慢、情绪反应被吞、动作不清、或单镜超载，就应该保留/新增镜头。

---

# 四、Eye Trace × Coverage Economy 联合决策

每次准备新增cut，按顺序问：

1. **Emotion**：这个cut是否让情绪更准确？
2. **Story**：是否推进/揭示故事？
3. **Rhythm**：此刻切是否比hold更合适？
4. **Visual Owner**：现在最值得看谁/什么？
5. **Eye Trace**：观众能否快速找到下一镜重点？
6. **Spatial/Axis**：轴线、站位、方向是否清楚？
7. **Economy**：这个镜头删掉后是否真的有损失？
8. **Executability**：Seedance在当前时长内是否能稳定完成？

如果第7项答案是“删掉完全没损失”，优先删除/合并。
如果第5项需要大幅跳眼，但1—3项有强理由，则允许并记录例外。

---

# 五、最终评分与回炉规则

## Eye Trace Continuity
评分：
- 观众注意力是否自然承接；
- 关键道具/人物是否在cut后第一时间可读；
- 视线、动作、运动矢量、焦点是否能引导下一镜；
- intentional disruption是否有叙事理由。

## Coverage Economy
评分：
- 是否存在没有独特价值的镜头；
- 是否机械重复关系镜/OTS/CU/insert；
- 是否能用hold/rack focus/复杂关系镜解决却硬拆多个镜头；
- 是否为模型执行而合理拆镜，而不是为“镜头多”拆镜。

## HARD FAIL边界
Eye Trace一般不做绝对HARD FAIL，因为情绪/故事可优先于视觉连续；但如果**关键剧情信息因极端眼跳导致不可读**且无叙事理由，可升级为FAIL。

Coverage Economy一般通过评分与Final Calibration回炉；但若某镜`shot_unique_value=[]`且`deletion_impact=none`，同时仍占用直接Prompt执行预算，最终校准不得放行，应回Skill11删除/合并。
