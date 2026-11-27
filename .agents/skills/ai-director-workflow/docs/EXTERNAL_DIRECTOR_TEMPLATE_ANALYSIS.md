# 外部导演模板严格分析报告（V2.5吸收评估）

## 分析边界
本报告分析用户提供的长截图模板。原图纵向很长，但横向分辨率较低，正文小字无法可靠逐字辨识。因此报告严格区分：
- **可验证结构**：从截图清楚观察到。
- **合理推断**：基于布局推断，但不当作事实。
- **不可确认**：不会假装读到。

这种处理比强行OCR/猜字段更可靠。

---

# 一、模板可验证结构

## 1. 卡片化生成单元
截图由多张上下排列的独立卡片构成，每张卡包含：
- 顶部若干媒体/资产型tag；
- 大块结构化正文；
- 右侧参考/生成媒体缩略图；
- 底部统一生成控制区。

**优点**：返修边界清楚，适合逐镜/逐段迭代。

## 2. 单元级视觉资源
不同卡片顶部绑定的缩略图数量不同，说明该系统至少在UI层面支持把视觉输入与具体单元关联，而不是只在全剧层面提供一个总参考。

**优点**：某一镜的构图/动作/VFX参考不会天然影响所有镜头。

## 3. 右侧结果/参考展示
每卡右侧有1—4个竖版媒体缩略图，内容类型包括人物、环境、物体/动作。

**优点**：
- 对照Prompt和结果方便；
- 可以做多结果比较；
- 很适合作为Golden Case或失败样例来源。

## 4. 结构化正文
正文不是一句自然语言，而是多段、多个字段/高亮项组成。

**优点**：说明它试图把“导演意图”拆成可控组件。

**风险**：若字段全部复制进模型Prompt，可能造成信息竞争和过载。

---

# 二、它比V2.4值得我们学习的地方

## A. Shot-level Reference Context
V2.4有视觉圣经和场景资产，但缺一个正式的“导演参考拆解层”。
这个模板明显体现了“某个单元旁边就有参考媒体”的工作方式。

**决定：采纳，并新建Skill06。**

## B. Reference + Prompt + Result同卡审阅
这种结构对于后续人工复盘很强。
我们的后台数据已经有shot plan、continuity、prompt，但人类审阅时分散。

**决定：采纳为Director Shot Card backend view，不新增用户可见复杂文件。**

## C. 多参考媒体不是一锅端
截图中不同卡片的媒体数量不一致，这提示一个正确方向：
复杂镜头可以有多个参考，但应该按用途拆分。

**决定：采纳Role-Bound Reference。**

## D. 生成结果可成为新知识
右侧多个结果意味着可以把“成功/失败成片”继续反向反馈到镜头方法。

**决定：采纳为Result-to-Target Review Overlay。生成结果可挂回Shot Card做目标偏差分析，并成为Golden Case候选；但不新增Skill，也不允许单次结果自动改写全局知识。**

---

# 三、它可能比V2.4弱的地方

以下不是断言模板“没有”，而是截图中没有可验证证据，所以我们的工作流不能因此删除已有系统。

## 1. 跨卡片world-space连续性看不出来
截图看得出卡片独立，但看不出有类似：
- scene blocking map
- world anchor
- segment blocking lock
- end=start continuity ledger

因此V2.4的站位系统必须保留。

## 2. 剧本原文追溯不可验证
看不出每卡是否有完整原文和逐镜映射。
我们的source audit不能删。

## 3. Beat / visual owner / reaction timing不可验证
不能确认它是否真的会：
- A说话拍B；
- impact reaction；
- dirty OTS → clean；
- held reaction。

V2.4这部分仍然更系统。

## 4. Eye Trace / Coverage Economy不可验证
卡片多并不等于镜头组句正确。
我们的Eye Trace和Minimum Sufficient Coverage必须继续作为裁决层。

## 5. 全剧Look一致性不可验证
右侧不同结果的风格存在可见差异风险。
如果shot-level参考没有scope，会很容易把同一剧拍散。

所以新增Reference Skill必须挂在母Visual Bible下面，而不能和Skill03平级争夺风格主导权。

---

# 四、明确不采纳的做法

1. 不采纳任何UI专属asset token/@语法。
2. 不把所有shot card字段直接塞入Seedance Prompt。
3. 不让参考媒体决定人物身份/服装/道具真相。
4. 不让参考媒体覆盖场景资产几何。
5. 不自动给每个片段上网搜参考。
6. 不因参考画面好看就强行复制camera move。
7. 不采用“参考越多约束越强”的思路。
8. 不把缩略图里看不清的小字当成规则。

---

# 五、V2.5实际改造

新增：
**Skill06 — 导演参考拆解、Previs视觉目标与Shot Card**

【V2.5历史记录】当时原Skill06—15顺延为07—16，最终校准在V2.5中为Skill16；V2.6当前架构已升级为Skill17最终校准。

新流程：
01 剧本原子化
→ 02 剧作
→ 03 Visual Bible
→ 04 场景资产
→ 05 时长切段
→ **06 导演参考/Previs目标**
→ 07 Treatment
→ 08 Performance
→ 09 Blocking
→ 10 Continuity
→ 11 Shot/Editing
→ 12 Action/VFX
→ 13 Seedance Compiler
→ 14 Integrity
→ 15 Scoring
→ **16 Final Calibration LAST**

新增数据：
- `reference_target_plan.json`
- reference role map
- shot reference targets
- director shot card blueprint
- generation result review overlay（可选）

---

# 六、结论

这个外部模板最有价值的不是它“写了多少Prompt”，而是它体现了一个很强的生产思想：

> **镜头/生成单元应该成为一个独立可审阅对象，并且让参考媒体、导演描述和结果在同一上下文里发生关系。**

我们不复制它的UI和具体字段，而把这个思想提升成：
**Reference Decomposition + Role-Bound Reference + Director Shot Card**

这样能补V2.4的一个真实缺口，同时保留我们在剧本真源、连续性、OTS、Eye Trace、Coverage Economy、完整Style Prefix和Final Gate上的优势。

# 七、严格评分：只给“截图能证明”的分，不替不可读内容打假高分

| 维度 | 评分/状态 | 判断 |
|---|---:|---|
| 生成单元卡片化 | 9.5/10 | 边界清楚，适合逐单元返修和版本比较 |
| 单元旁视觉参考/结果 | 9.5/10 | 是本模板最强的可验证优点，减少参考与目标镜头脱节 |
| 多媒体输入组织 | 9/10 | 可见每卡媒体chip数量不同；支持复杂单元差异化输入，但具体role语义不可确认 |
| Prompt/导演信息结构化 | 8.5/10（结构） | 可确认正文是多字段/多段结构；字段内容与质量因分辨率不足不评分 |
| Prompt简洁度/信息竞争 | 风险项 | 卡片正文较长；若所有字段都进生成Prompt，存在过载风险，需后台/前台分层 |
| 剧本原文可追溯 | UNKNOWN | 截图无法可靠确认，不能加分也不能判缺失 |
| Beat-driven coverage | UNKNOWN | 正文小字不可读，无法确认是否按beat而非台词机械切 |
| 180°/Eye Trace/OTS | UNKNOWN | 不能从UI布局证明 |
| World-space blocking continuity | UNKNOWN | 卡片独立性很强，但跨卡连续性机制看不见 |
| 全剧Style Fingerprint一致性 | UNKNOWN/潜在风险 | 每卡媒体不同是优势，也是风格污染风险；需要scope/role约束 |
| 结果反馈闭环 | 9/10（UI结构） | 右侧结果与卡片同屏，非常适合目标偏差审阅；是否自动学习不可确认 |
| 长剧本工程/依赖回炉 | UNKNOWN | 截图无法证明 |

**结论**：如果只按可验证能力，这个模板的强项不是“它的文字Prompt一定更好”，而是**单元化视觉生产界面与参考/结果同上下文**。V2.5只吸收这个经过验证的长处，并补上它截图中无法证明的工程约束。

# 八、采纳矩阵

| 观察/思路 | 处理 | V2.5落点 |
|---|---|---|
| 每个生成单元独立卡片 | 直接采纳 | Director Shot Card view |
| 每个单元可挂视觉媒体 | 修改后采纳 | Reference-at-Unit-Level，支持scene/segment/shot scope |
| 一卡多个媒体 | 修改后采纳 | Role-Bound Reference；每张图/视频只影响批准维度 |
| 参考和结果同屏 | 直接采纳思想 | Result-to-Target Review Overlay |
| 结构化长正文 | 部分采纳 | 后台字段化；Seedance前台只保留执行必要信息 |
| UI asset chips / 控件 | 不采纳 | 不进入Prompt，不替代人工资产绑定 |
| 每卡独立生成参数 | 谨慎不采纳为默认 | 项目级模型/画幅/Style Core仍LOCKED，避免局部漂移 |
| 参考里的人物/服装/场景 | 不采纳 | 资产/剧本真相优先 |
| 复杂参考运镜直接照抄 | 不采纳 | 必须过Reference-to-Shot Gate |
| 低清截图小字中的“可能规则” | 明确拒绝 | LOW confidence，不推断 |
