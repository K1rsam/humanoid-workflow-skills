---
name: spatial-coordinate-state-anchor-director
metadata:
  version: 2.20.1-lite-spatial-shot-inheritance
  position: after-skill10-before-skill11
  status: production
  platform_mode: script-only
  model_target: Seedance 2.0 default
description: Spatial coordinate, topology, and deterministic cross-card state anchor director.
---

# Skill 10A — Spatial Coordinate & State Anchor Director

## 0. 目标
平台只输入剧本，没有场景图、飞书资产表、上一段真实末帧或外部空间坐标。因此本Skill不能依赖“车门/柱子/桌角一定存在”的图像锚点，也不能把screen-left/right误当人物真实物理位置。

本Skill建立一套**Script-Only Canonical Spatial State**：

> `Ground-plane World X/Z + Relation Topology + Pose + Facing + Contact + Prop-hand + Gaze + Motion/Action Phase`

并执行：

> `Segment A terminal canonical state == Segment B start canonical state`

除非剧本或已明确设计的可见Blocking动作合法改变该状态。

本Skill不重新导演人物站位；Skill09决定Blocking，Skill10保存canonical continuity，本Skill负责把它坐标化、跨卡继承、校验，并编译成Seedance更容易执行的绝对自然语言。

---

## 1. Script-Only输入边界
必须读取：
- `screenplay_atoms`
- `blocking_plan`（Skill09）
- `continuity_ledger`（Skill10）
- 当前scene / segment map
- 上一segment terminal state（同场连续时）
- Skill08的physical capability / gaze / performance state
- 动作段读取Skill13 exchange/action handoff

平台模式不得要求：
- 场景图
- 飞书/资产表
- 外部坐标文件
- 上一卡真实视频/末帧

若剧本明确出现“车、床、桌、门”等，可把它们作为**SCRIPT_EXPLICIT辅助锚点**；若剧本没有，不得为了锁站位发明“灰色轿车右后门/B2柱子”等固定物。

---

## 2. 人物命名
最终Prompt与锚点文本优先使用剧本姓名。

后台同时保存：
- `character_uid`
- `script_name`
- `role_alias`（仅用于同名/无名角色消歧）

规则：
1. 剧本有姓名：优先输出姓名。
2. 剧本只有身份：使用稳定身份，如`左后方护卫甲`、`右后方护卫乙`。
3. 后续剧本获得姓名：显示名切换到姓名，`character_uid`不变。
4. 空间标签不能代替人物身份；“左护卫”只是当前关系，不是永久姓名。

---

## 3. Scene Coordinate Frame｜场景归一化坐标框架
每个scene首次Blocking后建立唯一`scene_coordinate_frame`。

### 3.1 坐标含义
- `world_x`：地面平面左右，0.0=场景框架左边界，1.0=右边界。
- `world_z`：地面纵深，0.0=场景近端，1.0=场景远端。
- `world_y`：仅在剧本/Blocking确有高度差时使用，如台阶、平台、楼层；默认0，不用Y表达画面纵向。

坐标是**归一化关系坐标，不是假装知道真实米数**。

### 3.2 坐标量化
默认量化到0.05步长，避免伪精度：
`0.00, 0.05, 0.10 ... 1.00`

只有在Blocking确需更细关系时才允许0.025级别；禁止无证据输出“0.47362”式假精确。

### 3.3 坐标框架稳定
同一scene连续抽卡不得重新定义原点或翻转X/Z轴。

若剧情发生真正换场，建立新frame。

---

## 4. Ground Contact Anchor｜地面支撑锚点
人物world位置不使用“身体中心”，而使用`ground_contact_anchor`。

- 站立：双脚支撑区域中心。
- 半跪/跪：膝/脚构成的支撑区域中心。
- 坐椅：骨盆/椅子支撑投影到地面的点；椅子若剧本明确可作为辅助锚点。
- 躺地：躯干主要接触区域中心。
- 骑马：关键world位置使用坐骑地面支撑中心，骑手另记录骑乘姿态。

因此“站→跪”通常改变`pose`和高度状态，不应无理由让人物world_x/world_z大幅跳动。

---

## 5. Canonical Character Spatial-State Record
每个关键人物至少保存：

```yaml
character_uid:
script_name:
role_alias:
world_x:
world_z:
world_y:
ground_contact_anchor:
depth_layer: foreground | midground | background
pose: standing | sitting | kneeling | half_kneeling | crouching | lying | mounted
body_facing:
head_facing:
gaze_target:
gaze_quality:
physical_capability:
held_props:
left_hand_state:
right_hand_state:
contact_state:
motion_vector:
motion_state:
action_phase:
anchor_provenance:
```

其中以下是跨卡HARD字段：
- world_x/world_z
- ground_contact_anchor
- pose
- body_facing（允许小角度自然变化，但大角度必须有动作）
- contact_state
- held_prop/hand
- physical_capability/injury
- action_phase（动作段）

---

## 6. Relation Topology｜人物关系拓扑
坐标之外必须保存人物关系，因为生成模型对“谁在谁左后方、谁控制谁”通常比纯数字更容易执行。

每个关键关系记录：
- `relative_sector`: left / right / front / rear / left_front / right_front / left_rear / right_rear
- `relative_distance`: contact / arm_reach / one_step / few_steps / far
- `facing_relation`: face_to_face / same_direction / oblique / back_control 等
- `contact_relation`: none / shoulder_hold / neck_control / arm_grab / support / lean_against 等
- `topology_locked`: true/false

例如：
`赵七 = 犯人左后方 + contact + 右手控制左肩`
`孙九 = 犯人右后方 + contact + 左手控制右肩`

即使换反打导致screen左右翻转，relation topology仍不得交换。

---

## 7. Anchor Provenance｜锚点来源
纯剧本模式允许：
- `SCRIPT_EXPLICIT`：剧本明确存在的物体/位置/动作关系。
- `SCRIPT_DERIVED`：由剧本唯一或高置信推出的关系。
- `DIRECTORIAL_BLOCKING`：Skill09为可拍性建立、但不改变剧情的临时舞台关系。

禁止：
- `IMAGE_ASSUMED`
- `ASSET_ASSUMED`
- `UNSUPPORTED`

### HARD FAIL
- `UNSUPPORTED_SCENE_ANCHOR`
- `ANCHOR_OVER_SPECIFICATION`

例：剧本只写“靠着车”，最终不得擅自升级为“靠灰色SUV右后门”。

---

## 8. Start / End Snapshot
### 8.1 Start Anchor Snapshot
同场连续B卡开镜：

`B.start = A.end`

必须逐字段复制，不重新设计。

### 8.2 End Anchor Snapshot
每张卡最后一镜必须输出canonical terminal state：
- world_x/world_z
- pose
- relation topology
- contact
- prop-hand
- facing/gaze
- motion/action phase

这份terminal snapshot是下一卡唯一合法start真源。

---

## 9. Legal Position Change｜只有合法移动才改坐标
world坐标只有以下情况允许变化：
1. 剧本明确移动：走近、后退、绕开、跑出、起身并移动等。
2. Skill09为了可拍性设计了合理Blocking，且写明`position_change_reason`和`movement_path`。
3. 动作戏Skill13明确输出位移结果。

任何坐标变化必须记录：
- start_x/z
- end_x/z
- movement_vector
- movement_path
- position_change_reason

否则：
`CROSS_CARD_WORLD_POSITION_RESET` → HARD FAIL。

---

## 10. World Space ≠ Screen Space
必须分离两套状态：

### Canonical World
跨镜/跨卡继承：
- world_x/world_z
- relation topology
- pose/contact

### Shot Screen Composition
由Skill11/12按当前机位产生：
- `screen_x`
- `screen_y`
- frame sector
- crop
- foreground/occlusion

反打后screen左右可以翻转；world和relation topology不能翻转。

### HARD FAIL
若系统为了维持“人物一直画面左”而移动人物真实world位置：
`SCREEN_WORLD_CONFLATION`。

---

## 11. Screen Projection Pin｜当前镜头构图针
`screen_x/y`只作为SOFT构图目标，不是跨卡物理真相。

后台可保存：
- `screen_x` 0..1
- `screen_y` 0..1
- `screen_depth_read`

最终Prompt默认翻译为自然语言：
- “位于画面左侧三分之一”
- “画面中部偏右”
- “处在前景/中景/后景”

只有经过项目Seedance实测证明百分比构图更稳定时，才允许可选写：
“人物中心约落在画面横向30%位置”。

默认不输出：`x=0.30, y=0.62`。

---

## 12. Motion Vector / Action Phase
连续运动必须跨卡继承：
- `motion_state`: still / moving / turning / falling / mounted_moving 等
- `motion_vector`: left/right/front/rear/diagonal + world delta
- `action_phase`

动作戏还读取Skill13：
`APPROACH → RANGE → ATTACK → CONTACT → DISPLACEMENT/PASS → RECOVERY → NEXT_SETUP`

下一卡不得从后阶段回到前阶段。

### HARD FAIL
- `CROSS_CARD_MOTION_RESET`
- `CROSS_CARD_ACTION_PHASE_RESET`
- `ACTION_POSITION_REWIND`

---

## 13. Contact Graph｜接触关系是硬状态
抓肩、压颈、扶住、按墙、牵手、搀扶、贴靠等必须用接触图保存：
- actor
- target
- actor limb/hand
- target body area/object
- contact strength/state

例如A卡结束：
`赵七右手压住犯人左肩`
B卡不能变成：
`赵七站在犯人面前，双方无接触`

除非开镜可见地完成松手/换位。

### HARD FAIL
`CROSS_CARD_CONTACT_RESET`

---

## 14. Pose / Physical Capability / Gaze
### Pose
站/坐/跪/躺不能切卡自由重置。

### Physical Capability
继承Skill08能力包络；临终、重伤、受控人物不能因为新卡开始就恢复完整动作能力。

### Gaze
关键对峙、临终、控制、战斗状态下保存：
- gaze_target
- gaze_quality
- head_facing

若上一卡锁敌/寻找出口/疼痛失焦，下一卡不得无理由看镜头、放松微笑或看无关区域。

### HARD FAIL
- `CROSS_CARD_POSE_RESET`
- `PHYSICAL_STATE_ACTION_CONFLICT`
- `CROSS_CARD_GAZE_RESET`

---

## 15. Seedance Translation｜坐标后台，自然语言前台
不要把canonical JSON/YAML直接放进Seedance Prompt。

### 后台
```text
赵七 world=(0.45,0.55), standing
犯人 world=(0.55,0.40), half_kneeling
赵七 relative_to 犯人 = left_rear/contact
```

### 最终Prompt
`开镜状态锚点：犯人已经半跪在场景前部中央，上身前倾；赵七固定站在他左后方近距离，右手仍压住他的左肩；孙九固定站在他右后方近距离，左手仍控制他的右肩。两名护卫不交换左右关系，犯人开镜时不重新站起。`

若剧本有姓名，优先姓名；无姓名才使用稳定身份标签。

---

## 16. Prompt Placement
直接执行区保持：

```text
X-XA
前缀：...
站位锁定：<本段稳定world关系>
开镜状态锚点：<上一卡terminal的绝对自然语言翻译>
镜头1：...
...
最后一镜：... 镜头结束时必须停在：<terminal state>
```

动作戏动态敌军锚点仍写进所属动作镜头，不恢复全局`战斗锚点锁定`块。

---

## 17. Handoff Equality Gate
同scene、无时间跳跃、无省略移动时，A→B必须检查：
- world_x/world_z
- relation topology
- pose
- body_facing
- contact graph
- held prop + hand
- physical/injury state
- gaze state（关键时）
- motion vector/state
- action phase

允许screen_x/y因机位改变而不同。

### HARD FAIL集合
- `CROSS_CARD_WORLD_POSITION_RESET`
- `CROSS_CARD_RELATION_TOPOLOGY_RESET`
- `CROSS_CARD_POSE_RESET`
- `CROSS_CARD_CONTACT_RESET`
- `CROSS_CARD_PROP_RESET`
- `CROSS_CARD_GAZE_RESET`
- `CROSS_CARD_MOTION_RESET`
- `CROSS_CARD_ACTION_PHASE_RESET`
- `SCREEN_WORLD_CONFLATION`
- `UNSUPPORTED_SCENE_ANCHOR`
- `ANCHOR_OVER_SPECIFICATION`

---

## 18. 与其他Skill接口
- Skill01：人物姓名/身份、剧本动作与空间事实真源。
- Skill04：在Script-Only平台模式只抽取剧本空间语义，不依赖场景图片。
- Skill08：physical capability / gaze / performance state。
- Skill09：首次Blocking、合法移动和`position_change_reason`。
- Skill10：canonical continuity ledger。
- **Skill10A：坐标化 + 关系拓扑 + 跨卡start/end等值 + Seedance锚点翻译。**
- Skill11：根据world truth设计机位；不得为了构图改world。
- Skill12：摄影机/镜头改变screen projection，不改人物物理位置。
- Skill13：动作位移、接触、exchange phase写回canonical state。
- Skill14：输出自然语言锚点，不泄露后台坐标字段。
- Skill15：执行Handoff Equality与坐标/关系HARD FAIL。
- Skill17：锚点失败不可被评分平均掩盖。

---

## 19. 自检
每个连续A→B必须回答：
1. Scene coordinate frame是否与A相同？
2. 每个关键人物A.end与B.start的ground-contact world_x/z是否一致？
3. 如果变化，是否有明确movement_path与reason？
4. 人物关系拓扑是否一致？
5. 站/坐/跪/躺是否一致？
6. 抓/压/扶/贴等contact是否一致？
7. 道具是否仍在同一人同一手？
8. 身体能力/伤势是否继承？
9. 视线/战斗威胁是否合理继承？
10. 动作阶段有没有倒退？
11. screen左右变化是否仅来自机位变化？
12. 最终Prompt是否使用剧本姓名，并把坐标翻译成可见自然语言？
13. 是否发明了剧本中不存在的固定场景物？

任何HARD字段无法证明连续，不得交付下一卡。


---

# 20. V2.19.2 Camera-Independent Seat / Zone Topology Precision

## 20.1 为什么仅写“画面左/右”不能做永久锚点
同一个人物在反打、过肩或换机位后，`screen-left / screen-right` 可以自然翻转；若把“始终在画面左侧”写成永久站位规则，系统会为了维持画面左右而错误移动人物真实座位，造成重新排座。

因此V2.19.2锁死：
- `screen-left/right`只属于当前镜头投影；
- **不得作为Canonical Blocking、Seat Identity或跨卡Start/End状态的唯一真源**；
- 永久空间身份必须来自`seat_id / zone_id + scene-relative topology + world X/Z`。

### HARD FAIL
- `SCREEN_SIDE_AS_CANONICAL_ANCHOR`：把“画面左/右”当作跨镜/跨卡物理席位锚点。
- `CAMERA_CHANGE_CAUSES_RESEAT`：仅因换机位/反打导致人物seat/zone或邻接关系改变。

## 20.2 Stable Spatial Slot ID｜稳定席位/区域ID
当场景存在固定座位或长期稳定站位区时，Skill09首次Blocking后，Skill10A必须建立内部稳定槽位：

```yaml
spatial_slot:
  slot_id: TABLE_A_S01 | SOFA_A_S02 | DOOR_ZONE_A | WINDOW_ZONE_B | FIGHT_START_A
  slot_type: seat | standing_zone | action_zone | prop_station
  scene_frame_id:
  world_x:
  world_z:
  landmark_relation:
  ring_or_row_order:
  valid_from:
  valid_until:
```

规则：
1. `slot_id`只是后台符号，不进入Seedance最终Prompt；
2. slot建立后，同一稳定Blocking阶段不得因换镜头重新编号；
3. 人物若没有剧情移动，`character_uid → slot_id`映射不得变化；
4. 剧情合法换位时，先记录movement path / reason，再更新slot；
5. Scene Asset没有人物slot所有权；slot属于Canonical Blocking。

## 20.3 固定座位场景拓扑模板
### 圆桌 / 椭圆桌
建立稳定`seat_ring`：
- 选择一个**内部基准席**S01；它可以由剧本明确主位/门侧/内侧等事实确定，也可以由Skill09首次Blocking指定；
- 之后按场景顶部视角固定顺序编号S02...Sn；
- 编号是内部拓扑，不要求最终Prompt展示代码；
- 记录每席的`clockwise_neighbor / counterclockwise_neighbor / opposite_or_across`。

### 长桌 / 会议桌
建立：
- head / foot（若剧情有主位概念）；
- side_A / side_B（相对于场景世界轴，不是相对于摄影机）；
- row_order；
- adjacency。

### 沙发 / 排椅 / 教室
建立：
- furniture_id；
- seat_order；
- row / column或邻接顺序；
- 靠门/靠窗等仅在剧本或场景结构明确时使用。

## 20.4 Character-to-Slot Mapping
固定座位/站位场景的Canonical Character State新增：

```yaml
slot_id:
slot_role: base | neighbor | opposite | edge | aisle | entry_guard | ...
adjacent_to: []
across_from: []
scene_landmark_relation:
```

这组字段与world X/Z互为校验：
- World X/Z防止整体漂移；
- Slot ID防止“换了一把椅子但大概还在附近”；
- Adjacency防止人物顺序交换；
- Scene-relative relation防止Camera Projection污染。

## 20.5 Canonical Text Translation｜最终文字怎么写
内部可以是：
`林屿 → TABLE_A_S01；李俊 → S02；肖文山 → S04`。

最终Seedance执行区不得输出这些代码，应翻译为可见关系：
> `站位锁定：林屿固定坐在本场圆桌的基准席；李俊紧邻林屿右手边的下一席；肖文山隔桌正对林屿；张伟与齐敏敏依次坐在林屿另一侧。所有人保持原座和邻接关系，换机位只改变画面投影，不因反打重新排座。`

若没有可安全描述的固定场景地标，可把某一人物席位作为**关系基准**，不必发明门/窗/墙等不存在信息。

## 20.6 “人物右手边”与“画面右边”必须区分
- `人物右手边邻座`：在人物面向桌中心、坐姿稳定时，是scene topology关系，可作为席位邻接描述；
- `画面右侧`：camera projection，只能用于当前镜头构图。

若人物身体朝向发生重大改变，也不得据此重编号座位；Seat ID属于家具/场景，不属于人物身体朝向。

## 20.7 Fixed-Seating Handoff Equality
同场固定座位且无剧情换位时，A.end → B.start除了既有字段，还必须等值：
- `slot_id`；
- seat/row/ring order；
- adjacency graph；
- across/opposite relation；
- key prop station（若道具固定在座位/桌面区域）。

### HARD FAIL
- `FIXED_SEAT_TOPOLOGY_MISSING`：高风险固定座位场景没有建立slot / adjacency拓扑。
- `SEAT_TOPOLOGY_RESET`：无剧情移动时，seat/row/ring/adjacency跨卡改变。
- `CAMERA_CHANGE_CAUSES_RESEAT`：摄影机变化被错误编译为人物换座。

## 20.8 视觉锚帧与文字Canonical的职责
文字Canonical定义“应该坐哪里”；Scene Blocking Master Anchor负责让模型**看见**这份状态。

若视觉母锚与Canonical Blocking冲突：
> **拒绝/重抽视觉Anchor，不允许修改文字Canonical去迁就错误图片。**

除非上游剧本或Skill09合法修改Blocking。

### HARD FAIL
`MASTER_ANCHOR_CANONICAL_MISMATCH`：已确认视觉Anchor与当前Canonical seat/zone topology不一致。

## 20.9 最终原则
> **Text Canonical负责定义空间；Visual Anchor负责把空间显性化；Previous Terminal负责剧情运行后的当前状态；Camera只负责观察，绝不拥有座位。**

## 21. V2.20.1 Lite Spatial Anchor Translation

读取`references/lite_spatial_shot_inheritance_knowledge_v2_20_1.md`。本Skill的World X/Z、Seat/Zone Topology和全状态账本仍为后台真源；“轻量”只适用于正式Prompt的自然语言翻译。

翻译输出按四层压缩：场景中心/固定参照、人物绝对物理关系、当前摄影机观察方向（不升格为Canonical）、座位/位置、朝向姿态、手部动作、道具、视线、接触/动作阶段的继承范围。

正式Prompt禁止时钟方位、raw坐标/slot代码、经纬度、厘米级伪精确以及永久“画面左/右”。同卡后续镜头可继承上一镜；跨卡仍要绝对`开镜状态锚点`。
