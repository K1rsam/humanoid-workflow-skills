# 摄影执行 / 焦段 / 焦点 / 动机光 / 环境物理知识库（V2.6）

光影与画面质感章节已被[新版v21合同](lighting_material_v21.md)替换；本文件仅保留镜头光学、空间、运动与环境物理等适用方法，旧配光示例不参与现行设计。

用途：把“分镜正确”继续推进到“真实摄影执行也正确”。本知识库不负责改剧情和切镜顺序，而负责镜头在已确定机位上如何被真正拍出来。

> 核心：焦段、焦点、灯光、曝光、天气物理都必须服务故事与人物，而不是堆专业参数。

---

## 1. 主要专业来源

### Camera placement / blocking / lens as story language
- American Society of Cinematographers — **Shot Craft: Where Do You Put the Camera?**
  - https://theasc.com/articles/shot-craft-where-do-you-put-the-camera
  - 要点：机位、景别、POV、eyeline、blocking、reaction与焦段都应从人物情绪与故事核心出发；“漂亮机位”本身不是理由。文章明确指出20mm近景与200mm近景的叙事感受不同。
- ASC — **Shot Craft: Analyzing a Script**
  - https://theasc.com/articles/shot-craft-analyzing-a-script
  - 要点：Beat变化可以触发镜头、焦段、运动、灯光变化；script lining是镜头选择而非镜头模板。
- ASC — **Fresh Perspectives**
  - https://theasc.com/articles/shot-craft-fresh-perspectives
  - 要点：广角近距离可增强在场与亲密；长焦远距离可形成观察/窥视与浅景深隔离。镜头和灯光要有意识地选，不应只图方便。

### Focal length / perspective
- B&H eXplora — **Filmmaking Test: How Format Size Affects Your Focal Length**
  - https://www.bhphotovideo.com/explora/video/tips-and-solutions/filmmaking-test-how-format-size-affects-your-focal-length
  - 要点：透视变化与摄影机到主体距离密切相关；不能把“200mm=压缩”当作脱离机位距离的绝对公式。
- B&H eXplora — **Understanding Focal Length**
  - https://www.bhphotovideo.com/explora/photography/tips-and-solutions/understanding-focal-length
  - 要点：焦段决定视角；近距离广角更强调空间，远距离长焦更趋扁平/压缩。

### Focus / rack focus
- StudioBinder — **Rack Focus Shot**
  - https://www.studiobinder.com/camera-shots/focus/rack-focus-shot/
  - 要点：拉焦可以在不切镜的情况下把注意力从A转移到B、揭示信息、表现人物关系或情绪。
- StudioBinder — **The Rack Focus Shot**
  - https://www.studiobinder.com/blog/rack-focus-shot-camera-movement-angles/
  - 要点：rack focus必须有动机；它可以把多个beat承载在一个镜头中，但滥用会显得刻意。

### Motivated lighting / color-temperature relationship
- ASC — **Fresh Perspectives**
  - 要点：时段、窗光、practical、光的方向/质量/颜色/强度都能改变同一场景的情绪，但仍需由场景与人物状态驱动。
- ASC — **Lighting The Day of the Jackal**
  - https://theasc.com/articles/lighting-the-day-of-the-jackal
  - 要点：实际成片会用不同色温practical和外部冷色环境形成层次；“暗”也需要背景与人物分离，而不是把黑位压死。

### OTS / eyeline / continuity
- Adobe — **Over the Shoulder Shot**
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/over-the-shoulder-shot.html
  - 要点：OTS提供空间和情绪关系；反打需要eyeline、180°、lighting和blocking匹配。
- Adobe — **Shot-Reverse Shot**
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/reverse-shot.html
  - 要点：背景、光线和三维空间关系必须与master建立的几何一致。

### Sound bridges（仅可选）
- Adobe — **J/L Cuts**
  - https://helpx.adobe.com/ie/premiere/desktop/edit-projects/trim-clips/perform-j-cuts-and-l-cuts.html
  - 要点：J-cut让下一个镜头/场景的声音先进入；L-cut让上一个镜头的声音延续，可帮助视觉切换更流畅。
- StudioBinder — **Sound Bridge**
  - https://www.studiobinder.com/blog/what-is-a-sound-bridge-definition/
  - 要点：声音桥用于连接时空、制造预期或降低切换突兀感。

---

# 2. 从外部导演模板中提炼出的可用方法

本轮模板截图可可靠读到以下高价值方法：

1. **先给场景级风格/光线/天气状态，再写镜头。**
2. **逐镜明确景别、镜头方向、运镜，有时直接写长焦毫米数。**
3. **将“画面内容 / 运镜 / 光影质感 / 声音 / 转场”拆开思考。**
4. **使用长焦压缩、焦点从前景动作转到面部、OTS、过肩关系、局部肢体特写。**
5. **明确“人物自然裁切，不要求脸/身体全部塞进画面”。**
6. **明确天气物理：持续大雨、风一直刮、头发/衣物自然响应。**
7. **控制场景结构曝光：不要每镜把建筑整体全结构展示出来。**
8. **场景若要求无人，明确禁止额外人物进入。**
9. **声音/转场不是装饰，而是镜头结束与下一镜开始之间的连接手段。**

这些方法总体值得吸收，但必须拆掉其项目专用内容。

---

# 3. 不直接复制的模板内容

模板中可见：
- `UE5引擎过场质感`
- `MetaHuman高品质数字人`
- `30fps电影级运动模糊`
- `实时渲染3A游戏过场质感`
- `长焦200mm / 180mm`
- `6000–7000K / 2700–3200K`
- `曝光补偿 -2EV左右`

它们不是通用“高级镜头公式”。

## 3.1 UE5 / MetaHuman / 3A
这是对方项目的渲染媒介与风格目标。如果当前项目目标是真人实拍电影完成度，直接复制会把画面推向CG/游戏过场语义。

**处理：拒绝全局继承，只提炼其“高质量实时摄影感/真实物理光影/材质连续”的方法。**

## 3.2 30fps
帧率是项目制作选择，不等于“电影感参数”。我们的workflow保持项目/模型能力优先，不能因为模板里写30fps就覆盖全剧运动系统。

## 3.3 200mm / 180mm
这类焦段可以形成远距离、窄视角、强空间压缩与背景隔离，但是否正确取决于：
- 机位到人物距离；
- 场景是否容得下；
- 需要的景别；
- 是否需要多人关系；
- 是否有环境信息要保留；
- 当前模型是否真的响应毫米数。

**处理：先吸收“长焦观察/压缩/隔离”的语义，不默认吸收数值。**

## 3.4 6000–7000K / 2700–3200K / -2EV
数值可以帮助真人摄影团队沟通，但AI视频模型未必精确按摄影表执行。

**处理：后台可保留参数候选；直接Prompt按v21写当前实际对象的受光与明暗，只有模型实测数值有效才传毫米/K/EV。**

---

# 4. Lens Semantics 决策表

## Wide / near camera
适合：
- 需要观众进入人物空间；
- blocking重要；
- 多人物动作需要同镜承载；
- 前中后景关系重要。

风险：
- 人脸近距离畸变；
- 场景未知结构暴露更多；
- AI容易让边缘人物/建筑变形。

## Normal / short tele
适合：
- 常规对白；
- 自然人物比例；
- OTS；
- 表演与空间兼顾。

## Tele / long tele
适合：
- 隔离人物；
- 远距离观察/窥视；
- 压缩前后人物距离；
- 让雨幕/人群/前景层叠更密；
- 情绪上制造被观察、受压、孤立。

风险：
- 空间关系被压平；
- 多人blocking更难读；
- 极长焦在小空间物理上不成立；
- 过度使用会让整部片像偷拍/广告。

---

# 5. Focus Choreography 决策表

## Static focus
当信息主体单一、表演比技术动作重要时优先。

## Shallow isolation
人物必须从复杂背景中抽离时使用；不能导致关键关系人物完全消失。

## Deep focus
前中后景同时都是剧情信息时使用，例如一人前景观察、另一人后景行动。

## Rack focus
只有以下Beat成立时用：
- 手部/道具动作先进入 → 焦点转脸部反应；
- speaker前景 → listener后景被一句话击中；
- 门外模糊人影 → 信息确认后焦点移过去；
- 同一镜中从“行动”切换到“心理反应”。

**禁止：每个近景都焦点滑动。**

---

# 6. Motivated Lighting

此旧光影章节停用；执行[光影与画面质感v21](lighting_material_v21.md)。

# 7. Environment Physics Continuity

模板里“全程大雨、风一直刮”“发丝自然被吹动”值得采纳，但必须升级成连续物理系统。

记录：
- 风从哪边来；
- 雨斜向哪边；
- 雨势是否持续或变化；
- 地面积水是否越来越多；
- 伞受力方向；
- 头发、衣摆、招牌、树叶响应是否一致；
- 人物进入室内后湿度/水滴状态是否继承。

这能减少AI常见的：上一镜大雨右斜、下一镜雨直落、第三镜人物衣服突然干了。

---

# 8. Natural Crop 与AI反“证件照构图”

外部模板明确写“人物可以自然裁切，无需保持人物面部以及身体都在构图画面中”，这点非常有价值。

系统不应自动把每个人：
- 居中；
- 全脸完整；
- 全身完整；
- 两肩对称。

允许：
- OTS只带肩/后脑；
- 手部或钥匙成为前景，脸在后景；
- 半张脸进入边缘；
- 人物靠框边形成压力；
- 腰上/胸上裁切自然切掉肢体。

但不能切掉当前剧情必须看清的嘴、手、道具接触点和关键表情。

---

# 9. Geometry Visibility Budget

外部模板的“以下镜头不会出现大环境中建筑物的全部结构”不是一个奇怪限制，反而对AI资产连续性很有价值。

每镜只展示：
- 已确认的空间；
- 当前剧情必须读到的空间；
- 对blocking/axis必要的空间。

不要为了“建立场景”自动生成：
- 整栋建筑背面；
- 未确认走廊；
- 额外楼梯；
- 新窗口/门；
- 资产图从未出现的院落结构。

这与我们“脚本 > 已确认空间 > 合理外推 > 非关键视觉填充”的原则一致。

---

# 10. Sound / Transition：只吸收结构，不扩成声音设计系统

模板会在每镜写“声音”和“转场设计”。值得吸收的是：
- 切点可以由脚步声、雷声、钥匙落地、破门声等触发；
- VO可作为J-cut提前进入；
- 上一镜的环境声可L-cut延续到下一镜；
- foreground wipe / focus transfer / sound bridge可以代替多余硬切。

但工作流仍禁止自动增加BGM和剧情性新声音。

---

# 11. V2.6最终采用原则

1. **采用**：场景级环境/光线物理锁。
2. **采用**：逐镜lens intent与focus choreography。
3. **采用**：自然裁切和edge framing。
4. **采用**：geometry visibility budget。
5. **采用**：天气/风雨/头发衣物物理连续性。
6. **采用**：来源支持的J/L cut、SFX bridge作为可选切镜辅助。
7. **修改后采用**：色温、曝光、毫米数——默认后台语义化，验证后才进Prompt。
8. **不采用为全局**：UE5、MetaHuman、3A、30fps、固定200mm/180mm。
9. **不采用为全局**：“画面不出现其他人物”——改成script-derived population policy。
10. **不新增第二个声音Skill**：避免偏离当前主要目标；声音只作为镜头衔接辅助。

---

# 12. Lens × Movement Compatibility（V2.6高清模板二次校正）

高清模板中出现“长焦200mm + 镜头围绕/横移/追随”的组合。它不一定错误，但不能只因术语看起来高级就采用。

逐镜检查：
- 需要的最终景别与焦段家族是否一致；
- 为得到该景别，摄影机需要离人物多远；
- 场景是否允许摄影机在该距离上完成横移/绕行；
- 长焦下前景遮挡是否会放大；
- 主体在小幅人物动作下是否容易出框；
- 运动是否真的比固定镜头更能表达Beat。

若`tele/long-tele + large orbit`在已确认空间里不成立：
1. 先尝试缩短camera move；
2. 再尝试改成short-tele/tele语义；
3. 若叙事仍必须原运动，路由Skill11重新设计机位；
4. 禁止Skill12偷偷移动人物。

# 13. Prop Handoff / OTS摄影执行

高清模板“老板递钥匙→女主接钥匙”的OTS很有价值，因为道具交接本身就是关系和动作信息。

正确执行需要同时满足：
- giver/receiver保持world-space；
- 明确哪只手递、哪只手接；
- 接触点处于可见区域，不被OTS肩膀完全遮住；
- 如果需要切reverse OTS，交接动作应通过match-on-action延续，而不是重演；
- 一旦ownership完成切换，后续镜头只从接收者已持有开始；
- 对白可以继续画外，但不能因此丢掉关键手部动作。

因此道具交接不是“多拍一个手部特写”这么简单，而是`blocking + continuity + coverage + focus + ownership`共同约束。

# 14. 环境动机光

此旧光影章节停用；执行[光影与画面质感v21](lighting_material_v21.md)。

# 15. 可见时间码只学“预算”，不学“最终展示”

外部模板把`0–2秒/2–5秒/...`直接展示在镜头前，这对它的卡片工作流有控制价值。但当前用户已锁定：
- 逐镜秒数由后台真实表演时长估算；
- `duration_seconds`进入15/30秒容器校验；
- 最终Seedance直接执行区不显示逐镜秒数/时间码。

所以V2.6吸收它的**时长分配逻辑**，不复制其前台时间码格式。
