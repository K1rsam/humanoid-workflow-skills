---
name: cinematography-execution-director
description: 把全剧Visual Bible与已完成的分镜几何翻译为逐镜真实摄影执行规格：镜头透视/焦段语义、摄影机-主体距离、景深与焦点转移、动机光、曝光/色温意图、天气与风雨物理、自然裁切、环境可见结构预算；不改变剧情、分镜顺序与人物world-space。
---

# Skill 12：摄影执行、镜头光学与环境物理导演（V2.6 DP Execution Pass）

## 正式运行前必须读取
- `references/cinematography_execution_lens_light_physics_knowledge.md`
- `references/lighting_material_v21.md`（光影与画面质感的唯一现行规则）
- `references/continuity_geometry_storyboard_knowledge.md`
- `references/reference_previs_shotcard_knowledge.md`
- `references/spatial_coordinate_state_anchor_knowledge.md`
- `references/action_impact_reaction_style_knowledge.md`（动作segment）
- `references/vehicle_arrival_departure_highlight_coverage_knowledge_v2_20_7.md`（车辆到达/离开、行驶与人物高光Beat）

## 核心定位
Skill03负责“整部片最终应该长什么样”；Skill11负责“这一刻观众看谁、摄影机放哪里、怎么切”；本Skill负责**这台摄影机在这个已确定机位上，如何以真实可拍/可执行的光学、光线、焦点和环境物理把镜头拍出来**。

它不能偷偷重新导演镜头。若发现分镜机位与焦段/光线/物理条件根本冲突，必须路由回Skill11，而不是自行移动人物或重写镜头。

同时读取Skill11的`cinematic_decision_state.json`：摄影执行只能把已锁定的叙事任务和可见控制标签转成真实可拍结果。具体导演/影片名只允许作为分析来源，必须拆成透视、构图、运动、光线、色彩与节奏指令后再交给Skill14。

## 输入字段
- visual_bible / stage look
- scene spatial context / asset spatial truth
- approved reference/previs targets（若有）
- director treatment
- performance micro-beats
- blocking + continuity ledger
- shot_plan from Skill11
- current platform/model profile

## 可写字段
- `cinematography_plan.json`
- per-shot `cinematography_execution`
- per-segment `scene_physical_state_lock`
- per-segment `geometry_visibility_budget`

## 禁止修改字段
- 原剧本与逐字对白
- shot order / beat ownership / shot size intent / cut trigger
- 人物world-space锚点与已验证走位
- 关键道具位置/动作结果
- 全剧母Style Fingerprint

# 1. Lens Intent：先写“为什么需要这种透视”，再决定是否给毫米数
每镜必须先回答：
- 观众与人物心理距离：intimate / neutral / observational / voyeuristic / compressed-pressure / spatially-expansive
- 是否需要强调空间纵深、压扁空间、隔离人物、容纳多人、突出前景关系
- 当前摄影机-主体距离是否支持该透视

后台字段：
- `lens_intent`
- `focal_length_family`（ultra-wide / wide / normal / short-tele / tele / long-tele）
- `numeric_focal_length_candidate_mm`（可空）
- `camera_subject_distance_intent`
- `perspective_effect`
- `depth_compression_intent`
- `lens_continuity_family`
- `lens_movement_compatibility`
- `camera_path_clearance`

硬规则：
- 不因为外部模板写了`180mm/200mm`就机械复制。
- 同样景别下，广角近拍与长焦远拍有完全不同的空间/心理含义。
- 具体毫米数只有在：①用户/参考明确且可信；②当前空间可实现；③模型实测对数值有响应时，才进入直接Prompt。否则转译成“长焦压缩空间/中长焦隔离背景/广角近距离增强空间”等自然导演语言。
- 不能每个情绪镜都长焦、每个建立镜都超广角。

### 焦段 × 运镜兼容性审计
外部模板里“200mm长焦 + 环绕/大幅移动”之类组合不能照抄。逐镜检查：
- 当前焦段语义是否要求摄影机远离主体；
- 当前场景是否有足够物理距离/横向通道完成运动；
- 长焦下前景遮挡、抖动和主体出框风险是否过高；
- 若camera move只是为了炫技，优先固定/短距离移动；
- 若叙事必须运动但空间不支持，则回Skill11重选机位/运动，不允许本Skill偷偷移动演员。

后台记录`lens_movement_compatibility`与`camera_path_clearance`。

# 2. Focus Choreography：焦点也是剪辑工具
每镜选择：
- static single-plane focus
- shallow isolation
- deep focus
- rack focus / focus transfer
- follow focus with movement

后台字段：
- `focus_strategy`
- `focus_start_subject`
- `focus_end_subject`
- `focus_transfer_trigger`
- `depth_of_field_intent`
- `focus_continuity_reason`

Rack Focus只在以下情况使用：
- 同一构图里观众注意力从A转向B；
- 道具/人物信息被揭示；
- speaker→listener impact不必切镜；
- 前后景关系本身是戏。

禁止为了“高级”每段都拉焦。

# 3. v21逐镜光影与材质执行
读取技能包根`references/lighting_material_v21.md`，直接替换旧动机光/曝光/质感提示词；镜头光学、机位和世界空间职责不变。

沿原`lighting_source_map`和逐镜`motivated_key_source / key_direction / key_quality / shadow_side / fill_intent / rim_separation_source / practical_light_state / cct_family_or_range / exposure_intent / highlight_protection / background_separation`记录设计，不新增前台字段。数值字段可空，不能为了完整填表猜K/EV/光比。

每镜落实光从哪来、照到哪个可见部位、暗部保留什么、材质怎样响应。按观看任务选逆光/侧逆光、轮廓、侧光、硬光、已有近距或低位道具光，不设种类配额。颜色落在实际对象与有限范围，不修改身份或固有材质。

真人视频默认暖调但日夜/天气/剧情局部源色保持；3D继承已定配色和材质分支。已明确女频的男女主视频优先相容逆光/侧逆光和柔和面补光，摄影造型可无对应实景灯具，不得将其误判为新增剧情光源。非女频/身份未知沿环境光逻辑，不扩大此授权。

环境光世界方向、主色、整体亮暗和背景关系跨镜跨片承接；真实光变在已有动作中写前态、触发、范围、过程和后态。眼部区分情绪、外界反射、泪水与真实能力，不能把“眼睛一亮”变成自发光。细则和材质分支以该合同为准。

交给14的是可直接执行的受光句，写进现有镜头正文；模板、镜数、时长、表演和站位不由本阶段改动。所有光影语义复核沿既有15/16/17完成。

# 4. Scene Physical State Lock：天气与环境要“连续地动”
每个segment在Prompt编译前形成绝对物理状态：
- weather / rain intensity / rain direction
- wind direction + strength
- puddle/wetness state
- smoke/haze/dust/steam
- hair response
- clothing response
- foliage/curtain/signage response
- splash/footstep interaction
- practical flicker/vehicle light state（若剧情存在）

后台字段：
- `weather_state`
- `wind_vector_text`
- `rain_vector_text`
- `surface_wetness_state`
- `environment_motion_map`
- `hair_cloth_physics`
- `physical_state_continuity_in/out`

硬规则：
- 雨不能上一镜斜吹右、下一镜无理由斜吹左。
- 风存在时，头发/衣角/树叶等受影响方向要一致；但不能所有物体都夸张飘动。
- 环境动态只服务真实感和情绪，不制造新剧情事件。

# 5. Natural Crop / Edge Framing：人物不必永远完整居中
允许自然裁切：
- 头顶、肩、手臂、腿部可根据景别/构图自然出框；
- 前景人物可只保留肩、后脑、手臂；
- 关键目的是让画面像真实摄影，而不是AI证件照/全身展示。

但必须保护：
- 正在说话者的嘴部（若需要口型）；
- 关键微表情；
- 当前剧情动作的手/道具接触点；
- 关键道具文字/动作结果；
- 人物身份必要辨识信息。

后台：`natural_crop_strategy`, `crop_protected_features`, `edge_frame_reason`。

# 6. Geometry Visibility Budget：不要为了“建立场景”一次把建筑全暴露
根据当前镜头只揭示当前剧情需要的空间。

每个segment记录：
- `confirmed_geometry_visible`
- `geometry_must_hide`
- `geometry_not_required_to_reveal`
- `spatial_reveal_budget`

规则：
- 场景资产只确认了门口/柜台/院子局部，就不要在下一镜自动给出整栋建筑全结构。
- 全景仍需空间清晰，但“清晰”不等于把未知结构全拍出来。
- 通过门框、墙边、柱子、景深、视角、前景遮挡等自然限制视野。

# 7. Prop Handoff Visibility：递/接道具必须只有一次且拍清交接
当镜头存在钥匙、文件、武器、手机等人物间交接时，本Skill不改动作，但必须保证摄影执行能看清**交接阶段**：
- 交出者哪只手；
- 接收者哪只手；
- 接触/交接高度与两人距离；
- 焦点是否需要留在手部接触点；
- 反打前后不得重新“递一次”；
- 交接完成后道具ownership必须切换到接收者。

若OTS遮挡了手部接触点，可调整肩部占比/焦点或请求Skill11改coverage，但不得改变人物world-space。

后台：`prop_handoff_visibility`, `handoff_contact_visibility`, `handoff_focus_subject`, `handoff_occlusion_risk`。

# 7. Population Policy：场景里“有没有其他人”必须来自剧本
每个segment设置：
- `SCRIPTED_ONLY`
- `AMBIENT_EXTRAS_ALLOWED`
- `EMPTY_SPACE_REQUIRED`

外部模板中的“画面不要出现其他人物”只能作为该参考场景的方法，不能全剧复制。

# 9. Source-Supported Sound Bridge（可选，不做完整声音设计Skill）
仅在剧本已有对白/VO/环境声/SFX，或用户明确需要时记录：
- `sound_bridge_type`（none / J-cut / L-cut / source-SFX bridge）
- `sound_bridge_source`
- `sound_bridge_target`
- `sound_bridge_story_reason`

不得新增BGM或关键剧情声音。声音只作为转场/注意力/连续性辅助。

# 10. 外部模板参数吸收规则
当参考模板出现：`200mm`, `180mm`, `30fps`, `-2EV`, `6000–7000K`, `2700–3200K`, UE5/MetaHuman/3A等：
- 先判断它是**方法意图**还是**平台/项目特定参数**；
- UE5/MetaHuman/3A属于对方项目渲染语境，默认不进入我们的真人实拍Seedance母Look；
- 焦段、色温、曝光等先拆成“长焦压缩/有范围的光色关系/保留必要细节的低调曝光”等视觉意图；
- 数值只有验证对当前项目、空间和模型有价值才保留。

# 11. 输出给Skill14 Prompt Compiler的最小执行包
每镜输出：
- lens intent / optional focal length
- camera-subject distance implication
- focus strategy
- motivated lighting map
- exposure/color-temperature intent
- natural crop strategy
- environment physical motion
- geometry visibility budget
- optional sound bridge

Compiler可压缩重复形容词，但不得把有叙事作用的光学/焦点/物理执行信息删掉。

## V2.7：Action Cinematography Readability Pass
动作segment读取Skill13A的逐招和战斗锚点，在不改动作的前提下保证摄影能看清：
- `body_weapon_visibility`：关键脚步、身体、武器长度/尖端是否需要完整入画；
- `contact_point_visibility`：关键格挡/命中点不能被前景或裁切遮掉；
- `action_depth_of_field_intent`：高速多人/纵深移动优先考虑更宽容的焦点范围，不无理由极浅景深持续失焦；
- `action_motion_rendering`：保持自然、可读运动模糊；特殊快门只在项目/模型验证后使用；
- `action_camera_subordination`：人物动作复杂时相机更克制，避免无理由360°、高速环绕、甩镜；
- `battle_subject_separation`：战场尘雾中通过真实环境侧逆光、层次和局部对比分离主体，女频男女主造型光按v21条件执行，其他主体不加无依据轮廓灯；
- `particle_visibility_budget`：尘、雨、烟、火花不能遮住攻击线路和接触结果。

### Action Lens Logic
宽/中景用于展示两人距离、脚步、武器路线和骑战交错；近景用于关键接触/伤势/反应。长焦只能在压缩战场层次或观察性机位有明确用途时采用，不能把兵器线路和敌军方向压成一团。

### Action Stage Look Delta
把Skill13A的动作子Look自然并入当前segment：真实人体/兵器/盔甲/马匹惯性、材质分离、尘雾层次、真实重量和DI密度。不得让动作段突然变成游戏引擎过场或高锐CG。

### V2.14 Action-Reaction Visibility
对关键命中，摄影执行必须让攻击路径、接触点和第一段受击反应处于同一可读光学事件：景别覆盖主要身体链，焦点不在接触前漂走，前景/尘雾/运动模糊不遮掉命中，甩镜或震动不得替代真实身体反馈。摄影机变化只改变screen projection，不得改Skill10A的World X/Z或让受击状态在切镜后清零。

## V2.20.7 Vehicle Motion / Highlight DP Execution

仅当Skill11的`CINEMATIC_VEHICLE_SEQUENCE_GATE`通过时执行：

- 行驶速度优先由车轮转动、路面/树影视差、背景稳定后掠和摄影机相对路径表达；不得用无来源抖动、过量动态模糊或环绕车辆替代真实运动。
- 车辆黑漆、玻璃、镀铬与内饰保持材质分离；车体反射必须来自当前环境，不能在每个机位生成不同建筑/天空。
- 车漆、天空、玻璃与皮肤高光保留层次。“人物高光镜头”指叙事高光，不授权过曝；女频男女主造型光按v21条件执行。
- 逆光/侧逆光按v21环境光与造型光权限选择；日落与金色调必须由当前剧本时段或已锁定Look支持；外部参考的夕阳只可作为条件Look，不得覆盖当前场次。
- 升格只描述可见时间调制与恢复触发；精确fps/快门参数只有当前模型、版本和平台接口经过重复验证时才允许进入Prompt。
- 上/下车镜保护车门接触点、人物脚部落点、衣摆/随身物收回、面部身份和车门余震；焦点与自然裁切不得吞掉当前动作阶段。
- 脚部→半身→面部默认使用分镜接力和match-on-action；若同镜上移会导致身体比例、车辆几何或身份漂移，必须回Skill11拆镜。
