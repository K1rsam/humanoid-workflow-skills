# V2.20.7 车辆到达/离开、人物高光与阈值升格知识

## 目标

在剧本明确存在车辆行动时，把上车、行驶、到达、下车与人物高光设计成可追踪的动作/空间/身份链。此知识不授权新增车辆、车队、豪华属性、人物身份、目的地、时段或剧情事件。

案例证据与逐段时间分析见`docs/reference_analyses/2026-09-02_车辆登场与升格镜头拆解.md`。案例只提供导演方法，不是镜头模板。

## Conditional Gate

每个候选Beat先记录：

- `vehicle_event_source`: SCRIPT_EXPLICIT / SCRIPT_DERIVED / NONE
- `vehicle_dramatic_function`: status_reveal / arrival / departure / travel_transition / pursuit_escape / emotional_threshold / destination_reveal / routine_transport
- `vehicle_emphasis_entitlement`: none / minimal / montage / hero_reveal
- `vehicle_sequence_unique_value[]`
- `vehicle_runtime_budget_fit`
- `vehicle_continuity_ready`

只有`vehicle_event_source != NONE`、至少一项独特叙事价值成立、时长允许且连续性可锁定时，才可调用车辆镜头族。普通通勤默认`SKIP`或`MINIMAL`。

## 五个可选镜头族

### A. Threshold Slow Motion

只强调值得看清的一瞬：身份亮相、脚掌落地、车门关闭后的决定、关键目光或剧情授权的动作阈值。

推荐：`正常速度起势 → 阈值阶段短暂升格 → 细节可读 → 动作完成/剧情接管时恢复正常速度`。

必须填：`slow_motion_trigger`、`slow_motion_subject`、`return_to_normal_trigger`、`time_emphasis_reason`。没有恢复落点不得使用。

### B. Boarding Action Chain

按状态继承：

`接近指定车门 → 手接触把手 → 门打开 → 人到门口 → 身体转入 → 落座 → 腿/衣摆/随身物收进 → 门关闭 → 乘客在车内`。

切镜只能继续下一阶段；不得重新开门、重新落座或换门侧。不是每个阶段都必须独立成镜，能在一个清楚镜头中完成的阶段应合并。

### C. Driving Spatial Chain

按当前信息选择最少必要覆盖：

- establishment：车/车队、起点与运动方向；
- speed：车轮、近车身、路面视差或环境掠动；
- route：道路、转弯、追赶/逃离关系；
- arrival：减速、入口、目的地关系。

单纯“驶离”通常一镜足够。只有规模、速度、路线和目的地都承担信息时才允许2–4镜蒙太奇。相邻镜头保持车辆身份、运动方向、速度相位和车队顺序。

### D. Narrative Highlight / Hero Reveal

高光镜头必须新增身份、权力、态度、群体影响、目的地或行动决心中的至少一项；删掉后无信息/情绪损失则不成立。

优先让背景关系退为Context Layer，人物成为唯一Primary Information Owner；运镜克制，微表演由Character Performance Bible触发。不得把“高光”误写成过曝、无来源轮廓光或广告摆拍。

### E. Exit Reveal Chain

`车辆停稳 → 指定车门开启 → 脚跨出 → 脚掌站稳 → 身体完全离开车厢 → 衣摆/发丝/车门余震完成 → 面部/目光确认 → 进入下一剧情动作`。

脚部、半身、面部是三个不同的信息尺度。默认使用状态明确的分镜接力；只有平台/模型重复验证稳定时才允许同一镜头受控上移完成，禁止生成式身体比例形变或车门位置漂移。

## Vehicle Continuity Ledger

至少维护：

- `vehicle_identity`
- `vehicle_exterior_state`
- `vehicle_interior_state`
- `vehicle_door_side`
- `vehicle_door_state`
- `passenger_seat_state`
- `hand_prop_clothing_state`
- `vehicle_motion_vector`
- `vehicle_speed_phase`
- `convoy_order`
- `arrival_terminal_state`

换机位只改变Camera Projection，不改变上述world state。上一镜end必须成为下一镜start。

## 摄影执行

- 行驶镜优先用车辆运动、车轮与环境视差表达速度，不用无控制价值的“极致速度感”。
- 车身反射服从真实环境；黑色车体仍保留轮廓与材质，不压成死黑。
- 高光保护车漆、玻璃、皮肤和天空层次；不得因车辆广告感牺牲人物信息。
- 现场时段决定逆光/侧光；参考片的夕阳不是全局Look。
- 升格只描述可见时间结果，具体fps仅在当前模型/接口经过重复验证后使用。
- 镜头运动必须有起点、平行/跟随路径和收点；不得无理由环绕行驶车辆。

## 与既有规则的关系

- 不改变Natural Runtime：车辆镜头不能为填满15/30秒容器而扩写。
- 不改变当前主拍单人镜4:1与净单人近景规则；车辆高光单人镜按现有单人池口径统计。
- 不改变剧本逐字对白、人物站位、资产绑定与finalizer流程。
- 若车辆动作跨卡，继续使用Edit Interface Ledger、开镜状态锚点和terminal/start equality。

## HARD FAIL

- `VEHICLE_COVERAGE_FALSE_POSITIVE`：剧本无车辆事件或无叙事价值却新增车辆高光套装。
- `SLOW_MOTION_WITHOUT_PAYOFF`：升格没有明确阈值意义或恢复正常速度的落点。
- `VEHICLE_DOOR_SEAT_STATE_BREAK`：门侧、门状态、座位、手部/衣物/道具阶段跳变或动作重演。
- `VEHICLE_SCREEN_DIRECTION_FLIP`：无可见转弯/掉头却跨镜反转主运动方向。
- `CONVOY_ORDER_RESET`：车队顺序或主车身份无因互换。
- `HIGHLIGHT_SHOT_WITHOUT_INFORMATION_GAIN`：高光镜删掉无任何故事/情绪/权力损失。
- `GENERATIVE_SCALE_MORPH_OVERLOAD`：单镜强行从脚部变形过渡到面部，造成身体比例、身份或车门空间漂移。
