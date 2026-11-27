# V2.7 评分与 HARD FAIL 标准

## 三级 Gate
1. Segment Gate：每个15/30秒片段独立过线。
2. Episode Gate：本集所有可评分片段通过后才能计算单集分。
3. Book Gate：所有正式交付集通过；`NEEDS_REVIEW/REVIEW_DEPENDENT` 必须被隔离并明示。

## 总分阈值
- EP001–EP020：每个片段与每集 `>=95`。
- EP021+：每个片段与每集 `>=80`。
- 全剧不足20集：全部按 `>=95`。

## 单项最低分
### EP001–EP020
- screenplay_fidelity >=98
- dialogue_integrity =100
- event_order =100
- source_traceability =100
- character_continuity >=95
- scene_prop_light_continuity >=95
- emotion_performance_continuity >=95
- **storyboard_logic >=95**
- **blocking_position_continuity >=98**
- **shot_transition_grammar >=97**
- **prefix_cinematic_fidelity >=98**
- **eye_trace_continuity >=95**
- **coverage_economy >=95**
- **reference_target_quality >=95（仅存在外部参考时；无参考=N/A）**
- **cinematography_execution_quality >=96**
- **environment_physics_continuity >=96**
- **lens_focus_coherence >=95**
- shot_edit_continuity >=95
- seedance_executability >=95
- action_vfx_continuity >=95（适用时）
- **combat_choreography_specificity >=98（动作适用）**
- **combatant_anchor_stability >=98（动作适用）**
- **action_causality_readability >=98（动作适用）**
- **action_geography_clarity >=97（动作适用）**
- **weapon_mount_continuity >=98（适用时）**
- **action_physical_weight >=96（动作适用）**
- **fight_technique_coherence >=98（打斗适用）**
- **opponent_intelligence >=96（打斗适用）**
- **impact_satisfaction_readability >=98（打斗适用）**
- **combat_gaze_state_accuracy >=98（关键脸部动作镜适用）**
- **action_cinematic_fidelity >=98（动作适用）**
- **physical_capability_fidelity >=99（身体受限角色适用）**
- **background_action_liveliness >=97（大型动作背景适用）**
- **action_handoff_continuity >=99（动作适用）**
- visual_look_consistency >=95

### EP021+
- screenplay_fidelity >=98
- dialogue_integrity =100
- event_order =100
- source_traceability =100
- character_continuity >=80
- scene_prop_light_continuity >=80
- emotion_performance_continuity >=80
- **storyboard_logic >=80**
- **blocking_position_continuity >=90**
- **shot_transition_grammar >=90**
- **prefix_cinematic_fidelity >=90**
- **eye_trace_continuity >=85**
- **coverage_economy >=85**
- **reference_target_quality >=85（仅存在外部参考时；无参考=N/A）**
- **cinematography_execution_quality >=85**
- **environment_physics_continuity >=85**
- **lens_focus_coherence >=85**
- shot_edit_continuity >=80
- seedance_executability >=80
- action_vfx_continuity >=80（适用时）
- **combat_choreography_specificity >=90（动作适用）**
- **combatant_anchor_stability >=90（动作适用）**
- **action_causality_readability >=90（动作适用）**
- **action_geography_clarity >=88（动作适用）**
- **weapon_mount_continuity >=90（适用时）**
- **action_physical_weight >=88（动作适用）**
- **fight_technique_coherence >=90（打斗适用）**
- **opponent_intelligence >=88（打斗适用）**
- **impact_satisfaction_readability >=90（打斗适用）**
- **combat_gaze_state_accuracy >=90（关键脸部动作镜适用）**
- **action_cinematic_fidelity >=90（动作适用）**
- **physical_capability_fidelity >=90（身体受限角色适用）**
- **background_action_liveliness >=88（大型动作背景适用）**
- **action_handoff_continuity >=90（动作适用）**
- visual_look_consistency >=80

剧情忠实、对白、事件时序和可追溯性不会因为集数靠后而降标准。

## storyboard_logic评分内容
- 先识别Beat再设计镜头，而不是按台词行/固定模板分镜。
- 景别服务当前信息和情绪距离。
- 机位位置、角度和人物关系明确。
- OTS/dirty frame清楚说明带谁的肩/胳膊/后脑，并不遮关键表演。
- clean single / two-shot / OTS / insert / POV的选择有叙事理由。
- 运镜有明确动机；没有动机时敢于固定。
- 切镜有真实trigger，不机械“说一句切一次”。
- 同一场景后续15秒片段不无理由重新建立大全景。
- 全景/远景/大全景默认有合理前景锚点与前—中—后三层纵深，不是平铺式裸全景；前景不遮关键剧情信息。
- 180°、eyeline、screen direction、match-on-action、必要的30°变化合理。
- 逐镜时长后台可执行但不泄漏到直接Prompt。
- 用户未显式指定时，保持`storyboard_shotlist`，包括打戏/VFX。
- 重要对白正确区分audio_owner与visual_owner；关键威胁/揭露/羞辱/诱惑/权力变化不会机械永远拍说话者。
- 画面拍听者时，画外说话人和口型归属明确，听者有剧本基础上的克制可见反应。
- 重点镜头的人物表演不是只有“冷静/强势”等形容词，而有可拍的眼神/呼吸/姿态/手部micro-beat。
- 镜头描述精确到可画机位草图，避免“近景，固定”式空壳标签。
- 张力镜头工具（dirty↔clean、short-side、负空间、前景遮挡/揭示、rack focus、hold）只在beat需要时使用。
- 每条独立Prompt完整携带固定Style Fingerprint，不使用“保持/延续/同上”缩写前缀。
- 前缀不是“电影成片质感”空壳：真实摄影/景深/动机光/脸部塑形/高光roll-off/中间调/黑位/肤色/真实材质/题材色彩/反AI塑料感等核心轴完整。
- 每个独立Prompt包含绝对`站位锁定`，人物world-space锚点只在明确走位时变化。
- 同一主体相邻相似景别不发生无意跳切；角度/景别/视觉桥接/例外理由至少一项成立。
- 已建立空间的两/三人常规对白优先当前信息主人的干净单人中近景/近景；关系镜与matched OTS只在空间、权力、走位、打断、交接或共同动作确有价值时调用。
- 同时发生的声轮、动作和反应共用时间。固定机位与切镜都按关键信息的可读性评估，短镜逐镜核对新增的信息或动作结果。
- OTS只有一个来自当前交流对子的前景肩主人；单人镜不混入未入画群体行为。
- 升格/slow motion insert必须绑定关键细节，并明确恢复正常速度与结果落地。
- 每个A/B/C最终产物都显示完整剧本核对区与逐镜原文映射。
- Eye Trace：上一镜观众视觉焦点到下一镜核心信息有自然承接或明确引导；故意大幅跳眼必须服务剧情/情绪并记录例外。
- 镜头经济性：每个最终镜头都有不可替代价值；可以hold/rack focus/two-shot/complex master完成时，不为“镜头多”机械新增coverage。
- Shot Necessity Test：删除该镜是否会损失剧情、情绪、空间、动作、节奏、连续性、揭示或模型执行；若全部不损失则必须合并/删除。
- 外部参考存在时：参考必须有scope/role/confidence；shot级参考不能污染scene/global；参考不得覆盖剧本/人工资产/场景空间/母Look。
- 低清参考只吸收可靠可见结构，不能伪造精确焦段/FPS/曝光/不可读文字。
- 参考必须被翻译成可执行摄影/调度/表演语言；raw reference id/URL/文件名/UI chip不得进入直接Prompt。

## cinematography_execution_quality评分内容
- 镜头光学选择先有叙事意图，再有焦段；不把200mm/180mm等外部模板数值当高级感公式。
- 焦段家族、摄影机-主体距离、空间压缩/纵深与当前blocking兼容。
- Focus Choreography有明确的注意力/信息/情绪触发；rack focus不模板化。
- 主要光线来自环境/剧情中存在的motivation，人物不会凭空获得独立主光或轮廓光。
- 主光方向、shadow side、practical、综合色温和曝光在同场连续镜头匹配。
- Natural Crop打破AI证件照式完整人像，但保护口型、关键表情、手/道具接触点。
- Geometry Visibility只展示已确认/剧情所需结构，不为了全景自动发明整栋建筑。
- 外部模板中的UE5/MetaHuman/3A/30fps/固定K/EV仅在当前项目明确需要时采用。

## environment_physics_continuity评分内容
- 天气、雨势、雨方向、风方向在连续镜头有明确状态；变化必须有时间/剧情依据。
- 头发、衣摆、伞、树叶、招牌、烟雾、积水/水花等响应同一物理方向，不随机反转。
- 人物从雨中进入室内时湿度/水滴等状态合理继承，不瞬间干燥。
- 环境动态克制，不因为“真实感”制造无剧情的新事件。

## lens_focus_coherence评分内容
- 同一场景的焦段变化有叙事/空间理由，不随机从超广跳极长焦。
- OTS正反打除景别/眼线外，透视和摄影机距离不会形成突兀的不匹配。
- 长焦、广角、浅景深、深焦、rack focus都与visual owner/eye trace/coverage economy一致。
- 精确毫米/K/EV/FPS进入Prompt时有经过模型有效性与项目适用性验证。
- 焦段与camera move物理兼容：极长焦+大幅环绕/横移必须有足够机位距离、轨迹空间与稳定主体构图，否则改为语义焦段/缩短运动或路由重做。

## HARD FAIL（任意命中即失败）
- 跨集合并。
- 默认规则下跨场拼片段，且不属于剧本明确蒙太奇/导演性转场例外。
- 改写/漏掉关键对白；对白串角色；心理活动被错误说出口。
- 改变关键事件、因果、结果或原始事件先后顺序。
- 关键剧情原子 MISSING 或无依据 DUPLICATED。
- 同一关键动作无理由多机位重复执行。
- 人物/道具/场景/光线/情绪/动作连续性断裂且无剧本时空跳跃依据。
- Seedance 2.0执行单元>15s；Seedance 2.5执行单元>30s。
- 片段实际表演预算超容器却仍进入最终Prompt。
- Seedance直接执行区混入内部ID、评分、Skill名、QA说明、review状态、@资产绑定等后台信息。
- 最终Prompt依赖“上一段/上一镜”而未绝对化必要起始状态。
- 视觉子Look脱离母视觉圣经，发生无剧情依据的风格跳变。
- 默认模式的直接Prompt没有片段号/前缀/镜头编号，仍输出成一整段无镜头控制的自然段。
- **直接抽卡文本输出逐镜秒数或时间码**（用户未明确要求改变规则时）。
- 用户没有明确指定，但系统自动把动作/VFX片段切换成连续动作描述模式。
- 默认全景/远景/大全景输出成平铺式裸全景，且没有已记录的 `foreground_exception_reason`。
- 重要对白在视觉上机械“谁说话就拍谁”，导致关键听者反应/权力转移丢失。
- 镜头拍听者时未标明说话者为画外来源，造成对白口型归属歧义或错误。
- 重点人物镜头只有情绪形容词、没有任何可拍表演行为，或擅自添加改变剧情含义的夸张表演。
- 独立Prompt的前缀仅写“延续/保持上一段/同上/风格不变”等相对缩写，未包含完整Style Fingerprint。
- 独立Prompt虽然有前缀，但`style_prefix_core_full`被缩水成泛泛“电影成片质感”，没有完整固定电影Look核心。
- 最终片段缺少`【剧本核对区｜不参与抽卡】`、逐字原文或逐镜原文映射。
- 人物world-space站位在无走位依据时跳变，或同一轴线覆盖中左右/前后关系无依据翻转。
- 同一主体相邻相似近景/中近景、机位角度几乎不变且无视觉桥接/例外，形成无意跳切。
- 已建立空间的常规对白仍连续堆叠关系镜/OTS，无独立空间、权力、走位、交接或共同动作价值。
- 同一语义或动作过程无新信息地碎切，或长时间只保留等待、重复表情和无用运镜。
- OTS出现多个前景肩主人，或前景肩不属于当前交流对子。
- 单人镜混入未入画群体的集体目光、笑意或交谈动作，或合并/删镜后镜号不连续。
- OTS反打出现错误眼线、肩位、轴线或主体被前景遮挡。
- slow_motion_insert/升格只有“慢下来”没有恢复正常速度和结果落地。
- 最终Prompt保留`shot_unique_value=[]`且`deletion_impact=none`的纯冗余镜头，经最终校准仍未删除/合并。


- 外部参考改变剧本事件、人物身份/服装、关键道具语义或场景资产确认结构。
- `METHOD_TEMPLATE`示例剧情/人物内容被带入当前项目。
- LOW低清参考被伪造为精确焦段/FPS/曝光/不可读文字规则。
- shot级参考无依据扩散为scene/global风格，导致母Visual Bible漂移。
- Seedance直接Prompt泄漏raw reference id、URL、文件名、UI chip或依赖“参考图/像某视频”才能执行。

## 状态
- PASS / LOCKED
- NEEDS_REVIEW
- REVIEW_DEPENDENT
- DIRTY
- RECHECK
- FAIL
- 主要人物受光出现无法由场景/剧情解释的独立光源，导致同场光向或阴影关系明显断裂。
- 连续镜头天气/风雨物理无剧情依据发生方向或强度跳变，并影响人物/环境可见状态。
- 为“建立场景”发明剧本/资产未确认的关键建筑结构、门窗、楼梯、出口并影响blocking。
- LOW/未验证外部模板参数被直接当作`200mm/180mm/30fps/-2EV/精确K值`强制写入所有Prompt。
- Natural Crop切掉当前关键口型、关键动作接触点或必须读到的道具信息。
- 关键道具交接已在上一镜完成，却在反打/下一镜再次“递一次/接一次”，或无依据改变交出手、接收手、交接高度、ownership。
- 极长焦与大幅camera move在已确认空间中物理不成立，却仍被强行编译进最终Prompt。



## V2.8.2新增HARD FAIL
- `PHYSICAL_STATE_ACTION_CONFLICT`：身体能力状态与主动动作冲突，例如临终MINIMAL人物无原文依据主动抬手接物。
- `BACKGROUND_ACTION_FREEZE`：正在发生的战斗中可见背景人群整体站桩，且无FORMATION_HOLD/停战理由。
- `BACKGROUND_MOTION_RESET`：同一背景动作轨道跨镜无原因回到起点或反转world运动方向。
- `ACTION_TEMPORAL_REWIND`：同一exchange切镜后动作阶段倒退。
- `RANDOM_MOVE_SOUP`：招式没有统一技术身份，动作像随机拼盘。
- `TRAINING_DUMMY_OPPONENT`：非秒杀剧情中对手没有有效防守/反制，只排队送头。
- `AIR_HIT`：关键攻击没有真实可见接触却直接产生受击结果。
- `FLAT_IMPACT`：重击没有位移/失衡/回弹/环境等可读后果。
- `RANGE_TELEPORT`：远中近/抱摔/地面距离无动作原因跳变。
- `SPECTACLE_WITHOUT_SETUP`：高踢/转身/飞身等展示招无人物/空间/铺垫依据。
- `COMBAT_GAZE_STATE_CONFLICT`：动作镜眼神目标、受力状态与当前威胁位置冲突。
- `POST_HIT_RESET`：重击后下一镜身体/呼吸/眼神无依据满状态复原。
- `ACTION_DISTANCE_RESET`：上一镜已经进入接触/交叉阶段，下一镜无过程重新拉远再接近。
