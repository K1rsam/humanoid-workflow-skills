# 豆瓣动作片观感反推：招式逻辑 / 爽感 / 冲击 / 眼神状态知识库（V2.10）

> 用途：本文件不是“照着某部电影抄招式”，而是把豆瓣大量动作片观众反复赞赏/批评的观感规律，转译为可执行的动作导演规则。
> 权重：属于 `community_experience` / audience-response layer，不能覆盖剧本真源、角色能力、专业摄影/动作安全规则或平台实测。
> 原则：**观众所谓“爽”“拳拳到肉”“专业”，通常不是动作数量更多，而是招式有体系、攻防有因果、命中可读、后果持续、节奏有层级、人物有状态。**

## 1. 本轮豆瓣研究样本

本轮集中检索并归纳了以下影片/系列相关豆瓣影评与评论：

- 《导火线》：综合格斗、站立与地面转换、写实临场感、动作剪辑连续。
  - https://movie.douban.com/review/1223459/
  - https://movie.douban.com/review/13745126/
  - https://movie.douban.com/review/14649138/
- 《杀破狼》/《杀破狼·贪狼》：近身武器辨识、拳拳到肉、狭窄空间、敌手风格区分。
  - https://movie.douban.com/review/12303470/
  - https://movie.douban.com/review/8765958/
- 《突袭》：环境器物参与、攻防回合、三人战、允许失误/挣扎、体力代价。
  - https://movie.douban.com/review/5562871/
  - https://movie.douban.com/review/8100873/
- 《冬荫功》：长镜头空间连续、连续清晰的身体动作、不同对手不同打法、环境路线。
  - https://movie.douban.com/subject/1417555/reviews
  - https://movie.douban.com/review/16168429/
- 《醉拳2》：角色打法鲜明、对手腿法形成风格冲突、硬桥硬马与节奏变化。
  - https://movie.douban.com/review/13865552/
- 《精武英雄》/相关评论：角色打法与人物气质一致；冷静、从容、尊重对手也能成为动作人格。
  - https://movie.douban.com/review/2923918/
- 《叶问》/《叶问前传》：招式体系清楚、速度与节奏来自角色技术特征，而非随机花招。
  - https://movie.douban.com/review/10014357/
  - https://movie.douban.com/review/3245032/
- 《一代宗师》：打前蓄力、眼神与气势、快慢交错；慢动作只抓关键质感/后果，不拖慢整场。
  - https://movie.douban.com/review/5784645/
  - https://movie.douban.com/review/10630897/
- 《师父》：狭长空间、兵器差异、每次接敌都像解决一个具体技术问题，而非乱砍。
  - https://movie.douban.com/review/7688987/
- 《谍影重重》：动作经济、直接、利用身边物件、干净利落，不靠无意义炫技。
  - https://movie.douban.com/review/6358629/
  - https://movie.douban.com/review/9799992/
- 《疾速追杀》系列：动作过程要让观众真正看见；不同场景/武器形成set-piece差异；每击有清楚节奏。
  - https://movie.douban.com/review/10189079/
  - https://movie.douban.com/review/16752763/
  - https://movie.douban.com/review/16759862/
- 《碟中谍6》：小空间近身战靠对抗、挣扎、反制和重量产生刺激，而非动作数量堆叠。
  - https://movie.douban.com/review/9906789/
- 《东北警察故事2》：密闭空间、拳脚生猛、地面/站立切换、动作技术含量与“接地气”的重量。
  - https://movie.douban.com/review/15308526/
  - https://movie.douban.com/review/15301404/
- 《目中无人》系列：动作场次应有差异；观众同时会惩罚对手行为不合逻辑、主动送人头等问题。
  - https://movie.douban.com/review/14452944/
  - https://movie.douban.com/review/15805749/
- 《怒火·重案》：空间从开放压缩到狭窄，可以自然提高动作压力与强度。
  - https://movie.douban.com/review/13735942/
- 《一个人的武林》：拳、腿、剑、棍、擒拿分别形成独立展示；缺乏明确动作导向时容易“杂乱”。
  - https://movie.douban.com/review/7173502/

## 2. 从豆瓣“爽感”反馈反推出的八条总原则

### 2.1 招式必须有“体系”，不能是随机动作拼盘
一段动作如果是：高踢一下 → 随机俯身 → 随机转身 → 随机抓肩，观众会感到“像乱打”。

后台必须先建立 `combat_technique_identity`：
- 角色擅长的距离：远 / 中 / 近 / 抱摔 / 地面；
- 主要武器或身体工具：拳、腿、肘膝、擒抱、短兵器、长兵器等；
- 动作经济程度：直接 / 灵巧 / 凶狠 / 防守反击 / 控制型；
- 2—4个本段重复可识别的技术母题；
- 不擅长/不会用的动作；
- 是否允许高踢、旋转、飞身等高风险“展示招”。

**高踢、转身、飞踢不是电影感默认值。** 如果角色风格、空间和铺垫都不支持，优先紧凑直接动作。

### 2.2 每一招都必须由上一招“生出来”
使用 `Technique Chain Grammar`：

`试探/逼迫 → 对手反应 → 打开机会 → 主攻 → 防守/规避 → 反击 → 追击或脱离 → 新状态`

禁止：
- 每一招互不相关；
- 对手像木桩等着挨打；
- 主角连续放招而对手没有防守逻辑；
- 一招结束后身体姿态自动复位。

### 2.3 “拳拳到肉”靠 Impact Architecture，不靠夸张飞人
一个关键命中至少要清楚出现：
1. 出招路径；
2. 接触点；
3. 被击者身体/重心变化；
4. 出招者自身回弹/回收；
5. 环境或衣物/车身/尘土反馈；
6. 必然存在的真实冲击声/呼吸声（平台音频可用时）；
7. 命中后的下一状态。

重击必须至少满足“接触清楚 + 后果清楚”，并优先再增加一个物理反馈通道。

### 2.4 爽感需要强弱对比
15秒不能每一下都“最重”。推荐：

`轻试探/防守 → 中等有效反击 → 对手反扑/setback → 关键重击payoff → 短暂后果`

如果每招力度一样，观众会麻木；如果每招都夸张，重量反而消失。

### 2.5 对手必须聪明，主角的爽点才“赚到”
反派/对手应：
- 会格挡、躲闪、抢位、回击；
- 被同一种手段击中后允许出现适应；
- 不主动把自己送到主角最擅长位置，除非剧情要求；
- 受伤后打法改变；
- 有自己的技术母题。

`Opponent Intelligence` 是“专业感”的重要来源。

### 2.6 场景要成为编舞的一部分
学习《导火线》《突袭》《冬荫功》《怒火·重案》等观感：
- 从开放空间进入窄空间；
- 车、墙、桌、门、扶手、台阶等改变距离和路线；
- 环境只使用剧本/资产已确认元素；
- 环境不是每次都用来砸人，它也可以只是阻挡、迫使转向、限制高踢、制造贴身。

### 2.7 动作需要“难度/压力递进”，不是动作词递增
推荐 Set-piece Escalation：

`空间尚有余地 → 对手逼迫 → 可用退路减少 → 主角被迫改变打法 → 局部失利 → 适应 → 兑现重击/控制 → 结果`

这样即使只3—4个exchange，也比8个随机动作更爽。

### 2.8 角色动作就是角色表演
动作风格必须反映：
- 性格；
- 训练背景；
- 当前情绪；
- 当前体力/伤势；
- 是否想杀、控制、拖延、逃脱、保护某人。

同样一个“打中对方”，冷静职业人士和暴怒街头斗殴者的前置、表情、恢复位不能一样。

## 3. Technique Vocabulary Layer｜“招式感”模型

### 3.1 技术名称可以有，但必须附可见解释
为了同时获得“专业感”和Seedance可读性，最终文本允许：

`技术名（可见动作解释）`

例如：
- `左直拳（左拳沿最短直线打向对方面部，肩膀同时前送）`
- `右摆拳（右拳从身体外侧划弧打向对方左侧脸部）`
- `短上勾拳（拳头从胸前下方向上打向下颌/躯干）`
- `低扫腿（小腿从侧面扫向对方大腿外侧，使其重心偏移）`
- `前踢（脚底向前蹬向躯干，迫使对方退开）`
- `近身肘击（进入贴身距离后，肘部短距离横向撞向对方上半身）`
- `膝撞（控制近身距离后抬膝撞向对方躯干）`
- `抱摔（降低重心抱住对方躯干/腰部，向前推动并带倒）`
- `绊摔（上身控制对方，同时用腿/脚阻断其支撑脚，使其失衡倒下）`

不要只写技术名。

### 3.2 现代写实动作默认“短链条”
除非角色/题材明确武术展示，默认每次exchange只设计：
- 1个setup；
- 1个主要攻防；
- 1个counter/follow-up；
- 1个清楚结果。

避免“十连招式说明书”。Seedance越复杂越容易随机化。

### 3.3 Spectacle Move Gate｜展示招门槛
高踢、飞踢、转身踢、旋转武器、空翻类动作必须同时满足：
- 角色能力支持；
- 有空间；
- 有前置打开机会；
- 对手位置支持；
- 镜头能看到完整身体路径；
- 不会破坏下一镜continuity。

否则不用。

## 4. Exchange Design Grammar｜动作回合语法

每个 `exchange_uid` 至少定义：
- `exchange_goal`：逼退 / 夺位 / 控制 / 击倒 / 逃脱 / 抢武器 / 保护；
- `range_start` / `range_end`；
- `setup_action`；
- `primary_attack`；
- `defense_response`；
- `counter_action`；
- `follow_up`；
- `payoff_or_setback`；
- `recovery_state`；
- `next_opening`。

原则：下一招必须读取 `next_opening`，不能随机生成。

## 5. Impact Beat Ledger｜打击爽感账本

关键打击写：
- `impact_uid`
- `impact_grade`: LIGHT / MEDIUM / HEAVY / FINISHER
- `attacker_id`
- `defender_id`
- `technique_label`
- `visible_path`
- `contact_point`
- `contact_visibility`
- `defender_displacement`
- `attacker_recoil_or_recovery`
- `environment_response`
- `cloth_hair_prop_response`
- `audio_response_if_supported`
- `post_hit_expression`
- `post_hit_body_state`
- `impact_read_hold_required`

### 重击的最低标准
HEAVY/FINISHER：
- contact_visibility = true；
- defender_displacement 非空；
- post_hit_body_state 非空；
- 至少一个额外反馈：车身震动/墙面反馈/衣物滞后/地面脚步失稳/明显呼气等。

### 禁止假爽
- 拳离脸很远，对方自己甩头；
- 脚没有触到身体，对方先倒；
- 所有命中都把人打飞几米；
- 接触镜头被裁掉，只看结果；
- 打完立刻双方站正复位。

## 6. Opponent Intelligence Map｜对手智能

对每个active对手定义：
- `defensive_habit`
- `counter_preference`
- `pressure_response`
- `pain_response`
- `adaptation_after_hit`
- `panic_threshold`

至少一个重要exchange必须出现对手有效反制或让主角短暂失利，否则容易像练木桩。

## 7. Range Continuity｜距离层级要有因果

距离：
`LONG → MID → CLOSE → CLINCH → GROUND`

任何换档必须写原因：
- 主角主动压近；
- 对手后退撞上车；
- 格挡后进入贴身；
- 摔倒进入地面；
- 脱离后重新拉开。

不能：上一招远距离高踢，下一招无过程突然抱住脖子。

## 8. Environment Progression｜场景进程

同一set-piece尽量形成可记忆路线，而不是原地转圈：

例如地下停车场：
`车道开阔区 → 车辆侧边限制 → 车门/引擎盖附近贴身 → 车身成为压力边界 → 分离/结果`

注意：这是“空间压力路线”，不强制用车砸、撞、夹人；任何具体接触仍需剧本许可和模型复杂度预算。

## 9. Fight Rhythm / Satisfaction Curve｜爽感曲线

推荐15秒内部后台节奏：
- 建立/威胁：短；
- exchange 1：快、清楚；
- exchange 2：对手有效回击，让主角吃一点亏；
- exchange 3：主角适应、形成最重payoff；
- consequence：让观众看清结果；
- 若剧情未结束，留明确下一状态。

不要求所有片段都三回合；核心是有“压力变化”。

## 10. Combat Gaze Choreography｜动作戏眼神状态

动作戏的眼神不是“帅气盯人”模板。每个脸部清晰可见的动作shot应写：
- `gaze_target_anchor`
- `gaze_phase`
- `gaze_behavior`
- `head_eye_alignment`
- `threat_awareness_state`
- `reacquisition_trigger`
- `post_hit_focus_state`
- `gaze_exception_reason`

### 10.1 PRE_FIGHT / THREAT_ACQUIRE
- 眼神明确找到当前威胁或对手手/武器方向；
- 不是无意义看镜头；
- 可短扫环境，但要重新锁回威胁。

### 10.2 ATTACKING
- 眼睛与头部方向支持当前攻击目标；
- 不允许腿在踢A，眼睛却看画面另一侧B，除非在设计下一威胁。

### 10.3 DEFENDING
- 视线先跟当前攻击来源；
- 受击/闪避瞬间允许眨眼、短暂失焦；
- 有能力继续战斗时应重新找到威胁。

### 10.4 STUNNED / HURT
- 允许短暂焦点散、眼睑收紧、呼吸急；
- 不能长时间“空洞”后马上满状态反击；
- 恢复应有过程。

### 10.5 GRAPPLE_CONTROL｜被控制/控制
控制者：
- 眼神关注对手上身、手部、逃脱方向或下一威胁；
- 不应无理由对镜头摆帅。

被控制者：
- 若对手在身后，**不能直视身后对手**；
- 可通过侧目、镜面反射、前方逃路、第三威胁进行视觉表达；
- 表情应与身体压力一致：下颌紧、呼吸受限、疼痛/警惕/愤怒/计算逃脱；
- 剧本未写轻松挑衅时，禁止松弛微笑、悠闲侧看。

### 10.6 THREAT_NEUTRALIZED
- 对手尚未彻底失去威胁时，角色不应马上移开视线摆pose；
- 威胁明确解除后，才允许扫描下一敌人/出口/同伴。

## 11. End-State Expression Lock｜动作结束表演锁

动作镜结束不仅记姿势，还记：
- `breath_state`
- `jaw_tension`
- `eye_target`
- `eye_focus_quality`
- `brow/eyelid_state`
- `pain_or_control_state`
- `emotional_intent`

下一镜必须从这个表演状态接上，不能身体还在被压制，眼神突然轻松/卖帅/看镜头。

## 12. Action Shot Camera Rule｜为了“拳拳到肉”怎么拍

### 12.1 不要永远全景，也不要永远碎切
- 招式路径/脚步关系复杂：中景/中全身看完整；
- 重击payoff：允许短暂更近，但必须看见接触关系；
- 摔/抱/地面转换：优先让身体关系读得清。

### 12.2 Impact Cut Rule
切镜可以加强重击，但不能把接触藏掉。
可选：
- 同镜完成 setup→contact→reaction；
- 在contact前后做match-on-action；
- 极短细节只作为增强，不替代主关系镜。

### 12.3 Camera Energy < Fight Energy
摄影机运动不能比角色动作更复杂。若动作已经有快速攻防，优先稳定跟随/短移，让力量来自人物，而不是镜头乱晃。

## 13. 失败模式词典

### RANDOM_MOVE_SOUP
动作种类很多但无技术身份、无因果。

### AIR_HIT
接触点没发生，对手自己甩头/倒地。

### TRAINING_DUMMY_OPPONENT
对手等待挨打，无有效防守/反击。

### FLAT_IMPACT
命中后只有“打到了”，没有位移、回弹、环境/呼吸反馈。

### RANGE_TELEPORT
距离从远到抱摔无过渡。

### SPECTACLE_WITHOUT_SETUP
高踢/转身/飞身没有铺垫，只为“帅”。

### EMOTIONALLY_WRONG_GAZE
眼神目标/松紧与当前威胁、身体受力、剧情意图不一致。

### POST_HIT_RESET
挨重击后下一镜身体/表情/体力瞬间复原。

## 14. QA最低门槛

动作片段至少检查：
- 有明确 `combat_technique_identity`；
- 每个重要exchange有 `exchange_goal` 和因果链；
- 至少一个对手有有效防守/反制（除非剧情要求秒杀）；
- HEAVY/FINISHER有Impact Beat Ledger；
- 不存在AIR_HIT；
- 不存在RANGE_TELEPORT；
- 角色展示招通过Spectacle Move Gate；
- 脸部清楚可见的关键动作镜有combat gaze state；
- 最终动作结束眼神/呼吸/身体状态与局势一致。

## 15. 与现有知识的关系

- 本文件补充 `action_choreography_combat_geography_knowledge.md` 的“怎么打一招一招”；
- `physical_capability_action_handoff_background_motion_knowledge.md` 继续负责身体权限、动作接戏和活背景；
- `continuity_geometry_storyboard_knowledge.md` 继续负责世界空间/轴线/切镜连续；
- Skill08负责眼神/表演落地；Skill13负责战斗意图和招式因果；Skill11负责怎么拍清楚；Skill12负责摄影执行；Skill15负责FAIL。
