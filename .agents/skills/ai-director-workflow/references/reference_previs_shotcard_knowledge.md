# 外部导演模板 / Lookbook / Previs / Shot Card 参考拆解知识库（V2.6）

用途：当用户提供另一位导演的模板、分镜截图、参考图/视频、成片样例或失败样例时，系统不“整包复制”，而是判断哪些属于可迁移的导演方法，哪些属于具体项目内容，最终把有价值部分翻译成当前项目可执行的摄影/调度/剪辑约束。

---

## 一、专业资料与结论

### 1. ASC — Shot Craft: Analyzing a Script
https://theasc.com/articles/shot-craft-analyzing-a-script

学习结论：
- lookbook是摄影/导演准备中的核心沟通工具，可用于传达构图、色彩、光质、情绪等。
- 场景应先按戏剧beat拆解，再决定镜头覆盖。
- rough storyboard用于沟通最终构图；overhead/director's plan用于记录演员位置、摄影机位置、轨道、灯光等。
- 参考不是目的，最终要形成一套能跨整片/整剧执行的视觉原则。

### 2. ASC — Shot Craft: Where Do You Put the Camera?
https://theasc.com/articles/shot-craft-where-do-you-put-the-camera

学习结论：
- 摄影机位置首先由人物心理、视线和blocking决定。
- 参考图中的“漂亮角度”只有在当前戏剧关系也成立时才可迁移。
- 预设方案必须能在真实人物调度下成立，不能让演员为了复制参考而无意义走位。

### 3. StudioBinder — Storyboard Blocking
https://www.studiobinder.com/storyboard-blocking/

学习结论：
- storyboards、shot list、actor/camera blocking、shot specs可以结合成一个可审阅的previs单元。
- 每个分镜应能关联剧本行、演员/摄影机移动和构图。
- 图像标注、箭头和camera setup本质上是在做“视觉目标卡”，而不是只写抽象文字。

### 4. StudioBinder — Shot List Template
https://www.studiobinder.com/blog/shot-list-template-free-download/

学习结论：
- shot list核心字段包括scene/shot number、shot description、shot size/type、camera movement。
- lens、frame rate、special equipment、sound等可以记录，但不是每个项目都必须进入最终执行文本。
- 复杂camera move代价更高，应克制使用。

### 5. StudioBinder — Include Images in Shot List
https://www.studiobinder.com/blog/how-to-make-a-shot-list/

学习结论：
- 参考图可以帮助团队快速理解shot的视觉目标。
- 参考图与文字规格应互相验证，不能只看一张图就认为“镜头已经设计完”。

### 6. Adobe — How to Make a Shot List
https://www.adobe.com/creativecloud/video/discover/shot-list.html

学习结论：
- blocking、camera angle、设备和coverage应在拍摄前共同规划。
- shot list过度细化会失去可读性；核心是给出足以执行的清晰蓝图。
- 对AI视频同样适用：后台可以很详细，但直接Prompt不能被元数据淹没。

### 7. ASC — Lawrence Sher / Lookbook & ShotDeck
https://theasc.com/article/shot-craft-staying-creative-in-quarantine-with-lawrence-sher-asc/

学习结论：
- 参考画面可以按构图、色彩、主体等维度搜索/组织。
- 最有价值的不是“像这张图”，而是知道究竟借它的哪一项：光、颜色、构图、纹理、人数关系或镜头距离。

---

# 二、V2.5对用户提供外部导演模板截图的可验证观察

说明：用户提供的长截图本身宽度很窄，细小正文无法可靠逐字辨识。系统只采纳**能从画面结构可靠确认**的内容，不编造看不清的文字字段。

从截图可可靠观察到：

1. **卡片化单元**
   - 整个模板由多个纵向排列的独立卡片组成。
   - 每张卡片看起来对应一个独立生成/镜头/段落单元。
   - 卡片之间边界明确，利于逐单元返修。

2. **顶部有多个媒体/资产标签**
   - 多数卡片顶部有若干带缩略图的chip/tag。
   - 说明该方法强调“本单元会用到哪些视觉输入/资源”。

3. **正文采用结构化长描述，而不是只有一句Prompt**
   - 正文被分成多个短段/字段。
   - 存在高亮token/字段化内容。
   - 说明其优势是把导演信息拆开，不完全依赖模型从自然段里猜。

4. **右侧附有参考/生成媒体**
   - 多张卡片右侧存在1—4个图片/视频缩略图。
   - 可用于参考画面、结果比较、版本检查或shot target展示。
   - 这是该模板最值得吸收的结构之一。

5. **底部存在统一的生成控制区**
   - 每张卡片底部都有重复的下拉/按钮式控制。
   - 说明它把“导演描述”和“实际生成配置/迭代”放在同一生产单元中。

6. **不同卡片绑定不同数量的参考媒体**
   - 有的只有单个结果，有的有多个。
   - 说明模板允许根据镜头复杂度使用不同参考数量，而不是“一镜固定一张”。

不可可靠确认：
- 具体字段名称；
- 是否真的包含焦段、光圈、镜头秒数、帧率等；
- 是否有world-space continuity；
- 是否有剧本原文映射；
- 是否有audio_owner/visual_owner；
- 是否有Eye Trace、Coverage Economy、站位锁等。
这些不能因为截图“看起来像”就假装存在。

---

# 三、这个外部模板真正值得采纳的部分

## 1. Reference-at-Unit-Level
不只建立全剧Lookbook，而是允许在**scene / segment / shot**不同层级挂不同参考。

价值：
- 某张图只适合某个构图，不需要污染整剧Look；
- 某段视频只用于学习camera move；
- 某个表演参考只影响reaction timing；
- 某个VFX参考只影响能量路径与接触结果。

## 2. 参考与当前镜头放在同一审阅上下文
一张卡同时看到：
- 这段剧本/shot intent
- 参考媒体
- 当前镜头设计
- 生成结果

非常利于人工判断“Prompt有没有真正学到参考中想要的部分”。

## 3. 参考不是一个URL，而是一组“角色”
多个参考可以并存，但必须按role拆：
- A图只借构图
- B视频只借运动
- C图只借光
- D成片只借表演强度

这样比把4张图全部扔给模型说“参考这些”稳定得多。

## 4. Shot Card思维
把镜头当成可审阅的数据单元，而不是长文中一行字：
- 来源
- 戏剧任务
- 站位
- visual owner
- camera
- performance
- transition
- reference target
- continuity
- execution notes

它非常适合未来做精准返修和Golden Case积累。

---

# 四、不直接采纳的部分

## 1. 不直接采纳UI特定的chip/@/资源绑定语法
当前真实抽卡生产仍由人工做人物/场景/道具资产绑定。
导演参考与生产资产必须分开。

## 2. 不把所有卡片字段直接塞进Seedance Prompt
专业shot card可以很详细，但最终Prompt仍受模型信息预算约束。
后台详细、前台只写当前镜头必须知道的约束。

## 3. 不自动继承参考里的角色外貌/服装/场景结构
这些属于资产/剧本真相，不属于导演方法。

## 4. 不把参考的色彩自动当成母Look
一张镜头参考可能只用于构图。
如无用户明确指令，不允许它把已LOCKED视觉圣经带偏。

## 5. 不因为参考视频有复杂运镜就照搬
camera movement仍需通过：
`戏剧动机 → blocking可行 → continuity → Seedance可执行`
四层检查。

## 6. 不采用“参考越多越好”
多参考会形成互相竞争的视觉约束。
每个参考必须有scope、role和priority。

---

# 五、Reference Decomposition Matrix

每个参考按以下维度判断：

| 维度 | 问题 | 可迁移形式 |
|---|---|---|
| Composition | 主体在哪里，前中后景如何组织 | thirds/center/short-side/negative-space/foreground |
| Camera Position | 摄影机相对人物/空间在哪里 | left/right/front/behind/height/axis |
| Perspective | 空间压缩或夸张程度 | wide/normal/long-lens semantics |
| Framing | clean/dirty/OTS/two-shot/profile | explicit relationship framing |
| Movement | 起点、路径、速度、终点 | truck/dolly/pan/tilt/reveal/follow |
| Blocking | 人物站位和移动 | world anchors + movement path |
| Focus | 谁先清楚，焦点如何转移 | static/rack/deep |
| Lighting | 光从哪里来，脸怎么塑形 | motivated key/fill/backlight/contrast |
| DI/Color | 高光、中间调、黑位、综合色彩 | style delta under mother look |
| Performance | 眼神/呼吸/姿态/反应时机 | micro-beats |
| Timing | 正常/升格/停顿/恢复 | time-motion profile |
| Transition | 怎么进/怎么出 | occlusion/reveal/match/hold |
| VFX/Action | 触发、路径、接触、后果 | action/VFX chain |

---

# 六、参考冲突矩阵

### 参考 vs 剧本
剧本赢。不能为了复刻画面改变事件。

### 参考 vs 场景资产
资产空间真相赢。只借镜头方法。

### 参考 vs 人物资产
人物资产赢。不从参考图换脸/换衣服。

### 参考 vs Visual Bible
母Look默认赢。
只有用户明确说“以这个参考重做全剧Look”时才路由Skill03。

### 参考 vs Blocking
已发生剧情状态赢。
不能因为参考里人物站得更好看就瞬移。

### 参考 vs Seedance能力
模型可执行性赢。
复杂参考动作要拆成模型能执行的shot grammar。

---

# 七、低清/不完整参考的可信度规则

HIGH：
- 可以清楚辨认构图、人物关系、镜头路径或光线；
- 有足够分辨率/连续视频。

MEDIUM：
- 可以辨认主体/空间层次，但细节参数不确定。

LOW：
- 只能看到UI结构或模糊缩略图；
- 小字不可读；
- 只允许学习“工作流结构/大体视觉关系”。

LOW参考不得推断：
- 精确焦段；
- 精确曝光/光圈；
- 精确帧率；
- 不可读文字字段；
- 模糊人物的微表演细节。

---

# 八、V2.6 Director Shot Card Blueprint

后台每镜可以渲染成以下card view：

```yaml
shot_uid:
source_atoms:
beat:
shot_intent:
visual_owner:
audio_owner:
blocking_snapshot:
continuity_in:
reference_targets:
  - reference_id:
    roles:
    keep:
    ignore:
camera_target:
framing_target:
movement_target:
performance_target:
lighting_target:
style_target:
transition_in:
transition_out:
continuity_out:
seedance_execution_notes:
```

这个card不是新的真源数据库，而是把已有真源字段组织成便于人工审阅的view。

---

# 九、参考驱动分镜的最终原则

参考永远只回答：
**“这个镜头可以怎样更好地拍？”**

参考不能回答：
**“剧情接下来应该发生什么？”**

因此最终优先级仍是：
`剧本 → 连续性/资产空间 → 视觉圣经 → 角色表演/调度 → 参考方法 → 分镜执行 → 装饰`

当一个参考让镜头变漂亮，却让剧情、站位、人物身份或风格母线变乱，必须丢掉参考。

## 十、Role-Bound Reference（角色限定参考）

每个参考只能影响明确批准的role。若某参考只用于camera movement，则只能迁移运动起点、路径、速度与终点；不得顺带继承人物身份、服装、场景结构、综合色彩或剧情内容。多参考并用时分别绑定role、scope与priority，避免约束互相污染。

## 十一、Reference + Prompt + Result 闭环：只做可审阅反馈，不自动自我训练

外部模板右侧可见多张媒体结果的布局，最值得借鉴的是让“目标参考—导演镜头设计—实际生成结果”处于同一审阅上下文。

V2.5采用：
- `approved_reference_roles`：这镜到底借了参考的什么；
- `generation_results`：用户回传的实际抽卡结果；
- `target_match_assessment`：分别比较构图、站位、摄影机、运动、表演、光线、综合色彩、连续性、模型执行；
- `human_acceptance`：人工确认是否可作为好/坏案例；
- `golden_case_candidate`：只有人工确认并通过最终核验后才进入候选。

禁止：
- 单次结果“看起来不错”就自动改母Visual Bible；
- 从失败视频反推出未经验证的模型规律并直接全局生效；
- 把生成结果里的偶然人物/服装/场景错误当成新资产真相。


# 十二、本轮高清模板：字段归一化（D级全维度分析）
本轮清晰截图可确认对方卡片常见层级：
`媒体/资产chips → 风格锁定 → 全局硬约束 → 光影/天气状态 → 人物站位与动作 → VO/对白/音频源 → 镜头编号+可见时间段 → 景别/机位/焦段 → 画面内容 → 运镜 → 光影质感 → 声音 → 转场设计 → 生成结果/补抽`。

V2.6归一化时：
- UI chips → reference/asset metadata，不进直接Prompt；
- 风格锁定 → Skill03完整Style Fingerprint；
- 天气/光影/风 → Skill12 `scene_physical_state_lock + lighting_source_map`；
- 人物站位 → Skill09/10绝对blocking pins；
- 可见时间码 → 只进入后台duration budget，用户最终Prompt仍不显示逐镜秒数；
- 景别/机位/运镜/转场 → Skill11；
- 焦段/焦点/光线/自然裁切 → Skill12；
- 表情/姿态 → Skill08；
- 声音 → 只保留剧本已有对白/VO/SFX和有叙事理由的J/L/sound bridge；
- 结果媒体 → Result-to-Target Overlay，不成为剧情真源。

## 对方模板值得学但不能原样复制的六条
1. **环境驱动受光**：采纳为“所有可见人物光必须看起来有环境动机”，但不误解为真实片场禁止bounce/negative fill/受控补光。
2. **自然裁切**：采纳，防止AI证件照式全身/完整脸强迫症；同时保护口型、关键表情和手部道具。
3. **局部空间揭示**：采纳为Geometry Visibility Budget，避免AI凭空补完整建筑。
4. **长焦语义**：采纳“隔离/压缩/观察”的意图，不采纳每镜直接200/180mm；距离与空间先通过物理检查。
5. **焦点滑动**：采纳为Focus Choreography，必须有start/end/trigger，不把拉焦当高级感装饰。
6. **OTS道具交接**：采纳，但由prop_transfer_ledger锁定手别、接触点、阶段和ownership，反打不得重演。

## 对方模板不宜复制的可见问题
- `30fps = 电影级运动模糊`过于简化；运动模糊并非只由fps决定。
- `UE5/MetaHuman/3A/魔兽美学`属于特定项目媒介，不适用于我们的真人实拍母Look。
- `200mm长焦 + 环绕移动`若没有空间/距离检查，很容易成为参数堆叠和不可执行摄影。
- “不要出现其他人物”只能是当前场景population policy，不可全局化。
- 每镜固定写特殊转场会导致过度导演；无叙事动机时默认直接切/hold。
- 明确时间码对它的工作流有用，但当前用户已锁定“逐镜秒数后台校验、最终产物不显示”，因此只学习其时间预算逻辑。
