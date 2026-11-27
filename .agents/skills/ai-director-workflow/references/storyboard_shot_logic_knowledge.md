# 分镜法与镜头逻辑知识库（Storyboard-First）

版本：2026-08-27-v2.3
用途：默认所有非用户明确指定的片段，均采用“前缀 + 镜头1/2/3…”的分镜法生成 Seedance 直接执行提示词。逐镜秒数只留后台；每个A/B/C的总抽卡时长在核对区公开显示，不进入直接执行文本。

---

## 1. 知识来源与优先级

本库优先学习真实电影/电视制作中的分镜、机位、调度、镜头覆盖与连续剪辑，而不是泛化的“AI视频提示词技巧”。

### A级：行业机构 / 专业摄影体系
- American Society of Cinematographers（ASC），Shot Craft: Analyzing a Script
  - https://theasc.com/articles/shot-craft-analyzing-a-script
- ASC，Shot Craft: Where Do You Put the Camera?
  - https://theasc.com/articles/shot-craft-where-do-you-put-the-camera
- ASC，Shot Craft: Tools for Camera Movement
  - https://theasc.com/articles/shot-craft-camera-movement
- ASC，Shot Craft: Fresh Perspectives
  - https://theasc.com/articles/shot-craft-fresh-perspectives
- ASC，CinemaScope Photographic Techniques
  - https://theasc.com/articles/cinemascope-photographic-techniques
- ASC，Jackie Brown 摄影案例
  - https://theasc.com/articles/jackie-brown
- ASC，Sunrise: A Song of Two Humans 摄影构图案例（前景物/人物 + 后景动作形成三维纵深）
  - https://theasc.com/articles/sunrise-almendros
- ASC，Realism for Citizen Kane（前景人物与后景关键动作同时组织的深度构图）
  - https://theasc.com/articles/realism-for-citizen-kane

### B级：高可信影视教育 / 制作资料
- Adobe：camera shots / shot-reverse-shot / 180-degree rule / OTS / continuity editing / sequence shot
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles.html
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/reverse-shot.html
  - https://www.adobe.com/creativecloud/video/discover/what-is-the-180-degree-rule.html
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/over-the-shoulder-shot.html
  - https://www.adobe.com/creativecloud/video/hub/ideas/what-is-continuity-editing-in-film.html
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/sequence-shot.html
  - https://www.adobe.com/creativecloud/photography/hub/guides/foreground-middleground-background.html
  - https://www.adobe.com/qa_en/creativecloud/video/production/cinematography/camera-shots-and-angles/wide-shot.html
- BFI / Sight and Sound：经典连续性与镜头设计案例
  - https://www.bfi.org.uk/sight-and-sound/ozu-yasujiro-master-time
  - https://www.bfi.org.uk/lists/single-take-films
  - https://www.bfi.org.uk/sight-and-sound/interviews/martin-scorsese-king-comedy

### C级：实用分镜 / shot-list 工具知识
- StudioBinder：shot list、storyboard composition、camera movement、fight storyboard、continuity editing
  - https://www.studiobinder.com/blog/how-to-make-a-shot-list/
  - https://www.studiobinder.com/blog/storyboard-composition-techniques/
  - https://www.studiobinder.com/blog/storyboard-camera-movement/
  - https://www.studiobinder.com/blog/how-to-storyboard-a-fight-scene/
  - https://www.studiobinder.com/blog/what-is-continuity-editing-in-film/
  - https://www.studiobinder.com/camera-shots/composition/foreground-in-film/
  - https://www.studiobinder.com/blog/foreground-elements-in-photography/

### 模型官方能力参考
- Seedance 2.0 官方：支持15秒高质量多镜头输出，可理解文字分镜、景别、运镜、画面与文案。
  - https://seed.bytedance.com/zh/blog/official-launch-of-seedance-2-0
- Seedance 2.5 官方：支持分段镜头计划与更长多镜头叙事。
  - https://seed.bytedance.com/en/blog/one-take-creation-flexible-referencing-introducing-seedance-2-5

---

## 2. 第一原则：先找“戏剧Beat”，再决定镜头

ASC 的 script lining 逻辑说明：镜头不是按句号、台词行数或固定模板分，而是根据剧情段落、beat变化、信息重点、情绪变化来决定 coverage。

每个片段在给镜头之前，后台先标：
1. 当前Beat的目标：这段戏观众必须理解什么？
2. 当前情绪中心：观众此刻应该跟谁站在一起？
3. 权力关系：谁主动、谁被动、谁在试探、谁发生转折？
4. 空间关系：是否第一次进入场景？人物相对位置是否已建立？
5. 信息揭露：是否有新的关键人物、道具、表情、结果必须看清？
6. 切镜触发：信息转移、情绪转折、动作变化、权力变化、视线对象变化，还是空间需要？

### 禁止
- 每句台词切一镜。
- 固定“远景→中景→近景”机械套模板。
- 为了镜头多样化强行切镜。
- 因为一个片段是15秒就强制三镜/四镜。

---

## 3. 镜头选择决策树

### Step 1：是否需要建立空间？
仅在以下情况优先给广角/关系镜：
- 新场景第一次出现；
- 人物新进入导致空间关系改变；
- 观众需要理解人物与出口/桌子/祭台/车辆等关键空间关系；
- 前一段发生明显位移，当前关系需要重新建立。

如果同场景上一片段已经清楚建立空间，下一片段**不要自动重新给大全景**。

### Step 2：当前更重要的是“关系”还是“个人”？
- 关系更重要：双人镜、三人镜、侧面双人、OTS/dirty single。
- 个人判断/情绪更重要：clean single，MCU/CU。
- 动作与空间同时重要：MWS/FS/MS，保证身体与环境可读。
- 关键道具/微小信息：insert / detail，但必须是剧情真的需要看清。

### Step 3：谁拥有当前镜头？
镜头拥有者不是固定等于说话者。
优先级：
1. 关键反应者；
2. 当前掌握新信息的人；
3. 当前权力发生变化的人；
4. 台词说话者；
5. 必须交代的空间/道具。

因此允许“甲说话，镜头留在乙脸上看反应”，但说话人归属必须明确。

### Step 4：景别是否匹配信息密度？
- EWS/WS：世界、场所、群体、孤立、规模、走位。
- FS/MWS：全身动作、进退、人物与空间关系、多人物站位。
- MS：对白、手势、身体语言与环境同时存在，是商业叙事的常用中性景别。
- MCU：对白表演、克制情绪、关系压迫；保留一定身体语言。
- CU：关键反应、决策、威胁、认知变化、情绪转折；不能长期滥用。
- ECU/特写：眼睛、手、刀尖、文件、伤口等必须读取的关键细节；只在信息价值足够高时使用。

### Step 5：是否需要摄影机运动？
默认：**静态/固定机位也是完整导演选择，不把“电影感”等于不停移动。**

只有出现明确动机才运动：
- 人物移动，镜头需要保持关系 → 跟/移/摇。
- 权力、情绪、认知逐渐收紧 → 克制推进。
- 情绪退出、孤立、空间后果显现 → 拉远/后移。
- 新信息从画外进入 → 摇摄/平移揭示。
- 一镜内需要把注意力从A转到B → 小幅摇移/移焦。
- 场面调度本身比切镜更完整 → 稳定器/轨道长镜头。

禁止：
- 无理由每镜都推。
- 角色没动、信息没变化还环绕。
- 普通对白使用炫技360°。
- 用复杂运动掩盖镜头目的不清。

---


## 3A. 全景/大全景默认“前景层”规则（Foreground-Depth Wide）

### 核心原则
**全景不是“摄影机后退，把整个场景平铺拍进去”。** 默认的大全景/远景/全景必须先寻找一个合理的前景锚点，让画面形成清楚的 **前景—中景主体—后景空间** 三层纵深，再决定最终机位。

真实摄影里，前景可以让二维画面产生更强的空间体积、框景关系和观众代入。ASC 对《日出》的摄影分析特别提到：画面边缘被切掉一部分的前景物/人物，与后方动作共同构成更明显的三维感；这类前景不是装饰，而是深度设计的一部分。Adobe与StudioBinder也把前景—中景—后景组织作为制造空间层次的重要构图方法。

### 默认硬规则
当 `shot_size` 属于 `EWS / WS / LS / 大全景 / 大远景 / 远景 / 全景` 时：
1. **优先设计明确前景层，不允许默认输出“裸全景/平铺式全景”。**
2. 前景必须来自当前已确认空间，或属于不改变剧情事实的非关键布景；不得为了做前景凭空添加关键门、楼梯、武器、人物或剧情道具。
3. 前景通常放在画面边缘、近镜头区域，可轻微虚化/半虚化/被画框截切；它负责建立纵深，不负责抢主戏。
4. 中景承担人物、主要动作或关键关系；后景承担环境、出口、建筑、群体或空间延伸。
5. 前景不能挡住人物脸、嘴、关键动作、关键道具、文字资产或剧情结果。
6. 如果同场前一个镜头已经有相同前景，不机械复制同一个前景物；可在既定空间内换合理的边缘框景，以维持连续性又避免模板感。
7. 系统不得以“画面更干净”“极简更高级”为由自行取消全景前景层。只有用户/剧本明确要求无遮挡、纯几何展示、监控式俯视、极端孤立的空旷构图等特殊目的时，才允许记录 `foreground_exception_reason` 后例外。

### 可选前景来源库（先从场景资产/剧本空间里找）
- **建筑框景**：门框、门扇边缘、墙体边缘、柱子、窗框、栏杆、拱门、楼梯扶手。
- **室内陈设**：桌角、椅背、沙发边缘、灯具、窗帘边缘、花艺、屏风、文件堆等非关键陈设。
- **人物关系前景**：旁观者肩背、人物后脑、上臂、半身轮廓；适合群体关系或从某人视点观察空间。
- **车辆/工业空间**：车身边缘、后视镜、车门框、水泥柱、护栏、设备边缘。
- **室外环境**：树枝/叶片、围栏、雨棚边缘、墙角、垃圾桶边缘、路边车辆、岩石等已存在环境元素。
- **剧情相关但非信息主体的前景**：例如灵堂可用白菊/花圈边缘、会议室可用桌角/椅背、办公室可用门框或桌面边缘，但不得让前景取代真正剧情焦点。

### 前景的四种主要用法
**A. 边缘框景**：前景只占画面左/右或上下边缘的一部分，主体保持清楚。最稳妥，适合大多数建立镜。

**B. 关系前景**：从某个人物身后/侧后看整个空间，带少量肩背或身体边缘，让“谁在看/谁在承受这个空间”进入画面。

**C. 遮挡揭示**：摄影机轻移越过柱子、门框、花艺、车体等前景，逐步揭示空间或人物。只有揭示本身有叙事价值时才运动。

**D. 深度对照**：前景放一个非抢戏的近物，中景人物完成动作，后景保留关键空间方向，形成真实摄影层次。

### 禁止的“伪前景”
- 为了有前景随便塞一盆不存在的植物。
- 前景巨大到遮住半个主体脸。
- 每个全景都固定“虚化花瓶/虚化肩膀”，形成新模板。
- 前景与当前机位逻辑矛盾，例如摄影机明明在房间中央却写“门框前景”。
- 使用前景后破坏已经建立的180°轴线、视线关系或人物位置。

### 后台必填
对所有广角/全景镜头增加：
- `foreground_depth_strategy`：建筑框景 / 人物关系前景 / 陈设前景 / 环境前景 / 遮挡揭示 / 深度对照。
- `foreground_anchor`：具体是什么前景。
- `foreground_source`：scene_asset / screenplay_space / confirmed_set_dressing。
- `foreground_focus_behavior`：sharp / semi_soft / soft。
- `foreground_obstruction_check`：不得遮挡关键剧情信息。
- `foreground_exception_reason`：仅特殊例外填写。

### 输出语言要求
不要只写：
> 镜头1：全景，固定机位，拍整个灵堂。

应该写成：
> 镜头1：全景，固定机位，摄影机位于灵堂主通道靠后位置，画面左前景带少量虚化白菊与花圈边缘作为框景，中景是祭台侧方的沈清梧和吊唁宾客，后景完整保留祭台与霍振廷遗像，形成前中后三层空间纵深；……

或者：
> 镜头1：全景，摄影机从停车区一根水泥柱侧后方观察，右侧近前景保留柱体暗部边缘，中景沈清梧沿车道行走，后景高级轿车和远处出口灯形成纵深；……

**结论：全景先设计前景，再决定“全景拍什么”。**

---

## 4. 景别的戏剧语义

### 大全景 / 远景
用途：空间建立、人物被环境吞没、群体结构、重要进出场。
注意：如果核心是脸部细微反应，不可长期停留在远景。

### 中远景 / 全景
用途：人物走位、身体动作、多人权力结构、空间阻挡。
适合：进入、离开、逼近、绕桌、推搡前的空间准备。

### 中景
用途：商业短剧对白的核心景别之一；手势、文件、桌面、上半身动作仍可读。
原则：如果一句台词同时依赖身体姿态和脸部表情，中景通常优先于直接特写。

### 中近景
用途：半亲密谈话、试探、压迫、判断、克制反应。
适合：豪门谈判、审讯、关系角力。

### 近景
用途：重要情绪转折、决策、威胁、被戳中、隐藏反应暴露。
规则：每一个CU必须有“为什么现在比上一镜更近”的理由。

### 特写 / 插入
用途：必须被观众读取的关键细节，如刀尖、合同、手指变化、伤口、钥匙、手机画面。
规则：不是“看起来高级”就插入；必须承担信息或情绪功能。

---

## 5. 机位与人物关系语法

最终Prompt必须明确“机位与关系”，不能只写景别。

### 5.1 Clean Single（干净单人镜）
画面只以当前人物为视觉主体，不带对手肩/头前景。
适用：
- 人物被孤立；
- 决断/认知变化；
- 当前时刻不希望观众持续感受对手身体压迫；
- 需要清晰读取微表情。

### 5.2 Dirty Single / OTS（带关系单人镜/过肩）
前景带对手的肩、后脑、上臂或身体边缘，主体人物在中后景。
适用：
- 强调“这句话是在对谁说”；
- 对峙、谈判、亲密距离；
- 维持空间方向；
- 同时保留关系压力。

必须明确：
- 带谁的哪一侧肩/胳膊/后脑；
- 前景只占合理比例；
- 不遮主体眼睛、嘴部和关键表演。

### 5.3 Two Shot / Group Shot
同框两人或多人。
适用：
- 关系变化本身比单人表情重要；
- 一人逼近/一人不退；
- 两人同时反应；
- 需要对比体态/距离/权力关系。

### 5.4 Profile / Side Two Shot
侧面双人关系。
适用：
- 面对面对峙；
- 距离变化本身是戏；
- 需要让观众感知空间压缩。

### 5.5 Frontal / 3/4 / Profile
- 正面：直接、明确、稳定，可强化正面对抗/陈述。
- 三分之四：最常用的自然戏剧机位之一，既看脸也保留空间关系。
- 侧面：关系与距离优先，情绪更克制/观察性。

---

## 6. 轴线、视线与正反打

### 180°规则
连续性叙事默认保持动作轴/人物视线轴一侧，使人物屏幕左右关系稳定。

### 正反打
不是“甲说一句拍甲、乙说一句拍乙”。
镜头可以：
- 说话人 clean single；
- 听者 reaction；
- OTS保持关系；
- 两人同框完成权力变化。

### 视线匹配
- A看画右 → B反打应合理看画左；
- 人物看向桌面/遗像/门口/刀具，下一镜物体位置应与视线方向对应。

### 30°原则
连续切同一人物时，若没有明显景别/角度变化，很容易像跳切。
默认应让角度或景别发生足够明显的变化；故意跳切只有明确风格原因才用。

---

## 7. 镜头运动决策库

### 固定机位 / Static
优先场景：
- 对白本身有力量；
- 人物不移动；
- 需要压迫、僵持、观察；
- 镜头移动没有新增信息。

“固定”不是偷懒。Scorsese在讨论某些静态人物场景时明确指出，没有理由移动就不移动。

### 推进 / Dolly In / Push In
适用：
- 情绪或认知逐渐收紧；
- 关键决定/威胁真正发生；
- 一个Beat从公开谈话变成私人压力。

规则：一次推进最好对应一个明确戏剧变化，禁止所有关键台词都推。

### 后拉 / Pull Back
适用：
- 人物被孤立；
- 冲突结束后的后果；
- 从个人回到空间/群体；
- 揭示人物之前没看见的关系。

### 横移 / Tracking / Truck
适用：
- 人物横向移动；
- 关系从A位转到B位；
- 一镜中需要维持人物与空间的相对关系。

### 跟拍 / Follow
适用：
- 进入/离开；
- 主观伴随人物探索；
- 走动本身承载叙事信息。

### 摇摄 / Pan / Tilt
适用：
- 视线/信息从一个主体转到另一个主体；
- 人物进出画；
- 揭示画外信息。

### 手持
适用：
- 危机、失控、紧张、纪录式贴身感；
- 必须服从全剧摄影风格圣经。

### 稳定器/轨道长镜头
适用：
- 人物调度自然完成多个Beat；
- 空间关系变化本身是叙事；
- 切镜反而会破坏表演完整性。

禁止炫技。

---

## 8. 镜头为何切：Cut Trigger

每次切镜后台必须标一个真实原因，优先使用：
1. 新信息出现；
2. 情绪Beat改变；
3. 权力关系改变；
4. 重要反应发生；
5. 人物完成位移/动作阶段；
6. 视线对象改变；
7. 需要重新交代空间；
8. 对话从“关系”切到“个人判断”；
9. 节奏确实需要加速/停顿。

无理由不得切。

---

## 9. 对白戏镜头逻辑

### 默认结构不是公式，而是可选组合
- 新场景：先建立人物关系/空间，未必必须大全景。
- 普通来回对话：MS/MCU + OTS/clean single 混合。
- 关键台词：是否更近由该句造成的Beat变化决定。
- 更重要的往往是“听者反应”，而不是永远拍说话者。
- 一段强势长台词可以让镜头停在对方身上，显示压力效果。
- 权力转换可从带关系OTS转成更干净的single，或从分离single回到two-shot。

### 关系前景选择
- 需要对方压力：带肩/胳膊/后脑前景。
- 需要人物孤立：不带对方关系，clean single。
- 需要双方势均力敌：two-shot或对称OTS。
- 需要一方压迫：压迫者可在前景更大但不得遮脸；被压迫者主体仍需清楚。

---

## 10. 动作戏 / VFX

### 默认仍使用分镜法
即便是打戏、追逐、VFX，除非用户**明确指定**切换为“连续动作描述法”，否则仍输出：
`前缀 + 镜头1 + 镜头2 + …`

### 动作镜头分配
- Wide/MWS：重新建立双方位置、方向、距离。
- MS/FS：看清完整动作链。
- CU/insert：只抓关键接触、武器、表情或受力结果。
- match-on-action：切换机位时同一关键动作只连续覆盖不同阶段，不允许同一击重复发生。

### 用户显式指定时
仅当用户说“这段打戏/特效用连续动作描述法”之类明确指令，该片段 `prompt_mode` 才可改为 `continuous_action_vfx`。
系统不得因为检测到打戏而自动切换。

---

## 11. Seedance 直接执行格式

默认每个15/30秒逻辑片段对应一个编号，例如：`1-1A`、`1-1B`。

直接执行区格式：

```text
1-1A
前缀：<完整固定Style Fingerprint + 本段场景/时段必要绝对状态>

镜头1：<景别>，<固定/运镜>，<机位位置与角度>，<是否带人物关系/带谁的肩、胳膊、后脑或不带>；<本镜剧情、表演、对白、动作内容>。
镜头2：<景别>，<固定/运镜>，<机位位置与角度>，<人物关系>；<内容>。
镜头3：……
```

### 直接执行区必须出现
- 片段号
- 前缀
- 明确镜头编号
- 每镜景别
- 固定/运镜
- 机位/角度
- 人物关系/前景关系（适用时）
- 本镜内容

### 直接执行区默认不出现
- 每镜秒数
- 后台shot_intent
- cut_reason
- score
- source atom
- UID
- QA信息
- “延续上一段”式相对状态

---

## 12. 后台镜头字段（用于自动查验）

每镜至少保存：
- `shot_uid`
- `beat_id`
- `pov_owner`
- `shot_intent`
- `information_goal`
- `shot_size`
- `shot_size_reason`
- `camera_angle`
- `camera_position`
- `framing_relationship`
- `foreground_relation`
- `axis_side`
- `eyeline_target`
- `camera_movement`
- `camera_movement_reason`
- `lens_semantics`（只在必要时）
- `blocking`
- `performance`
- `dialogue_verbatim`
- `cut_trigger`
- `duration_seconds`
- `start_state`
- `end_state`
- `source_atoms`

其中每镜`duration_seconds`只用于后台节奏与15/30秒容器校验；片段级`draw_duration_seconds`必须渲染为核对区的`抽卡时长：N秒`，供人工选择平台时长，但仍不进入Seedance直接执行区。

---

## 13. 自动评分重点

新增 `storyboard_logic` 维度：
- 镜头是否由Beat而不是模板产生；
- 景别是否服务当前信息；
- 机位与人物关系是否清楚；
- 运镜是否有动机；
- 视线/轴线/屏幕方向是否连续；
- 每次切镜是否有原因；
- 是否滥用CU/OTS/推镜；
- 是否在同场景每个15秒都重复建立大全景；
- shot duration后台是否真实可执行；
- 用户未指定时是否错误切换成连续描述法。

---

## 14. 自动镜头规划口诀（机器逻辑，不直接输出）

**先戏后镜，先关系后漂亮；先确定谁拥有这一Beat，再确定观众离他多近；人物能演完就别乱动摄影机，信息发生变化再切；关系要在画面里就带肩带胳膊，人物需要孤立就给干净单人；新空间要建立，老空间别重复；镜头越近，理由越强。**


## V2.2 深化知识库入口
对白镜头拥有者、听者反应、表演micro-beat、张力构图、前景抹出/遮挡揭示、rack focus与精确机位描述，必须继续读取：
`references/dialogue_reaction_tension_coverage_knowledge.md`。

主原则：镜头不是“景别标签列表”，而是一条视觉句子；每个镜头必须回答为什么看这个人、为什么这个距离、为什么这个机位、为什么现在切。
