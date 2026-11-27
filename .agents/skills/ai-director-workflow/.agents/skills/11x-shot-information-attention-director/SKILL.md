---
name: shot-information-attention-director
description: 把每个shot从“用了什么景别/构图”提升为“这个镜头必须让观众读懂什么”；管理Information Owner、Attention Path、Depth Responsibility、Occlusion Policy和Shot Scale Responsibility，并校验V2.20.11说话人优先、4:1单人镜与大景必要性。
metadata:
  version: 2.20.11
  position: after-skill11-before-skill12
  status: production
---

# Skill 11X：Shot Information Responsibility & Attention Routing（V2.18）

## 0. 定位
Skill11拥有“需要哪些镜头、镜头如何覆盖剧情”；Skill12拥有“摄影机怎样执行”。

本Skill夹在两者之间，只回答：
> **每个镜头究竟承担什么叙事信息，观众应该先看到什么、再看到什么，哪些信息绝不能被焦外/遮挡/构图竞争吞掉。**

它不为了漂亮增加镜头，不改变Natural Runtime，不重新做Blocking。

---

# 1. 输入
必须读取：
- 当前Script Atom / Beat；
- Source Mapping；
- Skill09/10人物空间关系；
- Skill11 shot plan；
- Skill13动作prepass（若ACTIVE）；
- Skill13X VFX prepass（若ACTIVE）；
- Skill08/08X表演重点；
- 当前Stage/Scene视觉约束。

---

# 2. Information Owner｜信息所有者
每镜默认指定1个`PRIMARY_INFORMATION_OWNER`。
必要时允许一个不可分割的`SECONDARY_INFORMATION_OWNER`。

可成为信息所有者的对象包括：
- 一句对白的说话者/被作用者；
- 一次决定性反应；
- 关键道具；
- 动作接触点；
- 后景正在发生的剧情动作；
- 修仙法术的来源/路径/作用结果；
- 空间规模或威胁来源。

禁止一镜同时安排多个“都必须第一时间看见”的主信息，导致视觉竞争。

---

# 3. Shot Scale Responsibility｜景别必须有信息责任

## 远景/大远景
主要负责：
- 空间地理；
- 人物与环境比例；
- 群体规模/危险范围；
- 大型VFX范围与方向。

## 全景/中远景
主要负责：
- Blocking；
- 身体完整动作；
- 人物关系；
- 攻防距离；
- 人物与环境反馈。

## 中景/中近景
主要负责：
- 对话关系；
- 动作意图；
- 手部/道具互动；
- 可读的表情与身体状态。

## 近景/特写
主要负责：
- 决策性表情；
- 关键证据；
- 接触细节；
- 重要材质/损伤/道具状态。

不是“特写更有电影感”，而是该信息确实需要被放大。

---

# 4. Attention Entry & Attention Path｜注意力路径
每镜后台规划：
- `attention_entry`：观众第一眼应落在哪里；
- `attention_path`：随后视线如何移动；
- `attention_exit`：镜头结束前应留下什么信息供下一镜承接。

可用手段包括：
- 主体尺寸；
- 明暗/色彩对比；
- 焦点；
- 构图线；
- 运动方向；
- 前景遮挡；
- 负空间；
- 入画/出画；
- 角色视线。

构图术语本身不是目的。三分法、对角线、S形、框中框等只能作为Attention Routing工具。

---

# 5. Information Depth Layer｜前中后景信息责任
每镜划分：
- `PRIMARY_INFORMATION_LAYER`
- `SECONDARY_INFORMATION_LAYER`
- `CONTEXT_LAYER`

若后景存在必须被观众读懂的剧情动作，它就不能因为“电影感”被默认极浅景深完全抹掉。

例如：
前景两人对话、后景第三人偷偷拿枪——后景动作至少必须保持“行为可辨认”，即使不是主焦点。

---

# 6. Focus Owner｜焦点属于信息，不属于光圈
Skill11X向Skill12/12X声明：
- 当前Focus Owner；
- 是否需要前后景同时可读；
- 是否允许短暂Rack Focus；
- 哪些对象可以只保留轮廓/存在感；
- 哪些对象绝不能彻底焦外不可辨。

景深由叙事信息层决定，不由“f/1.4更电影”决定。

---

# 7. Occlusion Policy｜遮挡策略
遮挡可以创造空间层次，但必须分级：
- `OCCLUSION_ALLOWED`：可部分遮挡；
- `OCCLUSION_LIMITED`：可短暂遮挡但关键信息出现时必须露出；
- `OCCLUSION_FORBIDDEN`：关键脸、手、接触点、道具证据、法术来源/命中结果不可被遮掉。

动作/VFX片段优先保护：
- Contact Read Point；
- 持械手与武器方向；
- 发力/防守关系；
- 法术来源、路径与作用结果。

---

# 8. Attention Budget｜一镜只让观众完成有限任务
每镜默认：
- 1个Primary；
- 0–1个Secondary；
- 其余降为Context。

若同时要求观众读取太多独立事件：
1. 先判断能否通过Attention Path顺序组织；
2. 不能则回Skill11重新覆盖；
3. 若不是镜头问题而是整卡复杂度过高，再回Skill05按既有规则判断是否拆卡。

**不得为了信息过载自动延长时长或增加无意义镜头。**

---

# 9. 与动作/VFX接口
## Skill13 ACTIVE
必须标记：
- 关键攻击来源；
- Contact Read Point；
- 受击结果；
- 下一动作机会。

## Skill13X ACTIVE
特效层级必须服务剧情信息：
- Primary Effect：当前剧情核心；
- Secondary Effect：辅助理解；
- Environment Effect：世界响应；
- Residual Effect：余效连续。

任何Secondary/Environment层不得遮挡Primary人物动作/接触信息。

---

# 10. 输出给Skill12/12X
后台输出：
- `primary_information_owner`
- `secondary_information_owner`
- `shot_scale_responsibility`
- `attention_entry`
- `attention_path`
- `attention_exit`
- `information_depth_layers`
- `focus_owner`
- `occlusion_policy`
- `critical_read_points`

这些字段不进入最终Prompt，只把必要的可见结果翻译给Skill12/14。

---

# 11. 回炉条件
若发现现有shot无法同时满足剧本信息与可读性：
- 镜头设计问题 → Skill11；
- 摄影执行问题 → Skill12/12X；
- Blocking问题 → Skill09/10；
- 动作接触不可读 → Skill13；
- VFX遮挡/尺度问题 → Skill13X；
- 单卡总复杂度确实超载 → Skill05按既有Natural Runtime/Complexity规则判断。

本Skill不得自行改剧情、改胜负、改对白。

---

# 12. QA错误
- `SHOT_INFORMATION_OWNER_MISSING`：镜头没有明确叙事责任。
- `ATTENTION_COMPETITION`：多个Primary互相竞争，关键剧情无清楚阅读顺序。
- `DEPTH_INFORMATION_LOSS`：关键前/中/后景信息被景深处理抹掉。
- `CRITICAL_OCCLUSION`：关键脸/手/道具/接触点/VFX来源或结果被遮挡。
- `SHOT_SCALE_RESPONSIBILITY_MISMATCH`：景别无法承担当前关键信息。
- `FOCUS_OWNER_CONFLICT`：焦点选择与剧情信息优先级冲突。

其中导致关键剧情信息不可读的情况进入HARD FAIL；纯审美偏好不进入HARD FAIL。

---

# 13. 最终原则
> **先决定观众必须读懂什么，再决定用什么景别、构图、景深和镜头。**

---

# 14. V2.20.3 群像/情绪信息责任

读取`references/group_emotion_coverage_knowledge_v2_20_3.md`。本Skill不得把“人物关系存在”自动升级为每镜的Primary Information Owner。

- 空间首次建立时，Primary可为群体结构或人物关系；
- 群体共同反应时，Primary可为群像，但必须明确其中是否有一个改变剧情的个人反应；
- 嘲讽、隐忍、犹豫、反击前停顿或情绪转折时，Primary优先为关键人物的可见状态，关系几何降为Secondary/Context；
- 关系已建立且未走位时，同一座次/邻接不得在每镜重复争夺Attention Budget；
- 次要人物可以留在Context Layer，但剧情要求其反应/存在时不得被极浅景深或构图裁掉。

为每个群像/情绪镜后台补充：`coverage_purpose`、`group_information_owner`、`key_emotion_owner`、`relationship_layer_priority`、`individual_reaction_read_point`。这些字段不进入最终Prompt。

若宽景或关系镜无法让关键情绪被读到，回Skill11换视觉主人；若景别正确但行为不可见，回Skill08/08X；不得自行增时长。

## 15. V2.20.4 单人信息主人校验

- 当Primary Information Owner只有一人、空间已建立且没有道具交接/走位/权力距离变化时，默认将关系层降为Context；净单人位只用近景承担Primary，不再使用中近景。
- dirty OTS不能仅因“另一人在场”获得Secondary Owner；肩位本身必须承担压力、阻隔、打断、交接或对峙信息。
- 单人镜的Primary必须是该角色当下可见表演；未入画群体的目光、笑意、交谈或反应不得写成同一画面内的Primary/Secondary。
- 同一语义目标拆成相邻镜头前，必须证明新镜头拥有新信息主人或新注意路径；否则回Skill11合并。

## 16. V2.20.5 净单人位/关系位单人镜校验

- `CLEAN_SINGLE`与`RELATIONSHIP_SINGLE`的Primary Information Owner都必须只有一人；关系位中的虚焦肩背只是Context Layer，不因入画自动升级为Secondary Owner。
- clean single优先保护细密微表演、独立决断和心理隔离；relationship single优先保留目光压力、反打、试探、等待回答与话语交锋的关系在场感。
- 关系前景只允许一位当前物理在场的交流对象，必须虚焦且不遮挡主体的Critical Read Points。
- 比例校验不得反向制造无意义的信息主人；没有同场对子时保留clean single，在同集其他合法镜头平衡。
- 真实two-shot/三人/群像关系镜不计入当前4:1单人镜池。
- V2.20.6附加校验：所有`CLEAN_SINGLE`必须是近景；所有`RELATIONSHIP_SINGLE`必须写明当前交流双方的命名轴线、同侧机位和前景肩主人。

## 17. V2.20.9 受作用者信息责任

对白的Primary Information Owner不再只在speaker/listener之间二选一。先读取V2.20.9账本中的`dramatic_target / action_target / dramatic_counterparty`：

- 台词本身的说法最重要时，Primary留给speaker；
- 台词造成的认知、羞辱、维护或权力变化更重要时，Primary转给有证据的受作用者；
- 抢夺、推搡、夺物等事件发生时，接触/控制改变是Primary，动作目标的即时察觉至少是不可丢失的Secondary或紧接下一镜Primary；
- 同谋或旁观者只有在其反应改变观众理解时才获得Secondary，物理在场本身没有信息所有权；
- 连续反应必须有不同刺激或新状态，纯重复面部反应不产生新Information Owner。

4:1摄影分类不得覆盖上述信息选择。反应镜若没有具体trigger、状态变化或下一句来源，回Skill11删除/合并；若重要受作用者长期缺席，回Skill11补足而不增加Natural Runtime。

## 18. V2.20.11 说话人信息优先与大景责任

- 普通对白优先把说话人设为Primary Information Owner，让口型、语气、微表情和同步动作清楚可读。
- 台词进行中，当听者反应、关系、关键物件或动作结果出现更重要的信息时转移Primary，原声连续，实际入镜主体及其用图就地写清。能同期看清的反应编入连续主镜。
- 必要反应不得被“说话人优先”清零；同一目标连续同类刺激可用一个累积反应镜承接，避免逐句抢走说话人画面。
- 大景Primary只能是空间地理、走位/群体阵型、规模/揭示或动作完整路径。已建立空间的普通对白与静态情绪不再以重复环境为Primary。
- 4:1只决定已合法单人镜的摄影家族，不改变视觉主人、反应对象或剧情信息优先级。
