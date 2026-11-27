# V2.21.1 HARD FAIL分类表

> 文件名为兼容旧调用链保留；正文规则已升级到 V2.21.1。

本表按路由归并当前不可评分平均的问题；详细证据由对应QA报告给出。

自然时长校准补丁：`TEMPORAL_GRAPH_MISSING`、`TEMPORAL_GRAPH_COVERAGE_MISMATCH`、`TEMPORAL_GRAPH_STALE_OR_UNBOUND`、`INVALID_TEMPORAL_GRAPH`、`EVENT_PHASE_COUNTED_TWICE`、`SHOT_BELOW_RUNTIME_FLOOR`、`CARD_BELOW_RUNTIME_FLOOR`、`LOCKED_CARD_IDS_MISSING`、`LOCKED_CARD_BOUNDARY_CHANGED`、`MINIMUM_NECESSARY_CARD_COUNT_MISSING/MISMATCH`、`CARD_BOUNDARY_REASONS_MISSING`、`CARD_BOUNDARY_REASON_INVALID/COVERAGE_MISMATCH`、`FORMAL_RUNTIME_HASH_BINDING_MISSING/COVERAGE_MISMATCH`、`RUNTIME_FEASIBILITY_REPORT_MISSING/INVALID/NOT_PASS/STALE`为HARD FAIL。`CARD_PREFERRED_RUNTIME_SHORTFALL`、`SHOT_PREFERRED_RUNTIME_SHORTFALL`、`FEEDBACK_CAPACITY_SHORTFALL`为不可交付的NEEDS_REVIEW。均回05，按根因联动08/11/13，再14→15→16→17。

| 类别 | 代表性失败 | 回炉 |
|---|---|---|
| 真源/对白 | 原文缺失、对白漏写/改写、locator泄漏、直接区引用“按原文” | 01/11/14 |
| 时长/容器 | 容器当目标、时长膨胀/压缩、超过模型上限、单画面对白>10秒 | 05/11 |
| 格式 | 星号分隔残留、镜号不连续、逐镜时长缺失/非法/总和不守恒、核对区污染 | 14；时长根因回05/11 |
| 资产/画幅 | inventory缺失、binding<1.0、核对区/台词污染、画幅串项目 | 04X/14 |
| 人物表演 | 主要人物Bible缺失、通用反应模板、刺激评估/升级触发缺失 | 02A/08/08X |
| 对子/反应 | 当前对子缺失/陈旧、第三人关系污染、受作用者/动作目标反应缺失 | 08/11/11X |
| 单人/关系位 | 净单人非近景、净单人带关系前景、关系轴/唯一肩主人错误、4:1失配 | 11/11X/14 |
| 空间/连续 | 站位锁/开镜锚点缺失、坐标泄漏、换机位换座、跨卡重置/重演 | 09/10/10A/10B/14 |
| 母锚 | REQUIRED场景母锚或景别组未CONFIRMED、视觉Anchor违背Canonical | 10C |
| 镜头/剪辑 | 无信息增量、Eye Trace断裂、无意跳切、跨卡接口未设计、大景滥用 | 11/11X |
| 摄影/光影 | 无来源主光/轮廓光、反打光向跳、不可行运镜、关键内容被裁切/虚化 | 12 |
| 动作/VFX | 动作倒带、接触不可读、受击先于命中、力量/风格漂移、VFX假触发/状态重置 | 13/13X |
| 车辆/升格 | 无叙事价值、车门/座位/方向/车队重置、无收益升格或高光 | 10/11/12 |
| 交付 | raw进入ZIP、未运行finalizer/QA、未授权DOCX/PPT、主ZIP缺失、Skill17非最后 | 14/15/17 |

V2.21格式新增不可平均码：`LEGACY_STAR_SEPARATOR_PRESENT`、`SHOT_DURATION_MISSING`、`SHOT_DURATION_INVALID`、`SHOT_DURATION_SUM_MISMATCH`、`SHOT_DURATION_EMBEDDED_IN_BODY`、`SHOT_TIMECODE_PRESENT`、`SHOT_BLOCK_FORMAT_AUDIT_CONTAMINATION`。

V2.21.1 连续性与提示词控制新增不可平均码：

| 失败码 | 含义 | 回炉 |
|---|---|---|
| `STATIC_ANCHOR_DYNAMIC_CONTAMINATION` | 固定场景锚点写入人物、动作、临时道具状态或剧情进程 | 10C/14 |
| `SCENE_ASSET_FALSE_BLOCKING_CONFIRMATION` | 空景或结构参考图被标记为人物站位已确认 | 10C/14 |
| `ACTION_DELTA_MISSING` | 动作单元未产生可验证的位置、姿态、接触或道具状态变化 | 08/10A/11 |
| `PROP_CONSERVATION_BREAK` | 道具持有人、数量、开合或落点在相邻镜头间无因改变 | 10A/10B/11 |
| `PROP_TRANSFER_NO_CHANGE_CONTRADICTION` | 同镜道具转移与无对象的持有人不变声明冲突，或泛称/同一道具转移与“本人资料不换手”冲突 | 10A/11/14 |
| `TERMINAL_REDUCER_MISMATCH` | 由正式镜头回放得到的卡尾状态与声明终态不一致 | 10B/14 |
| `FORMAL_STATE_SERIALIZATION_GAP` | 内部状态字段存在但未序列化进正式可执行提示词 | 10A/11/14 |
| `FIRST_APPEARANCE_LANDMARK_MISSING` | 启用首次出镜地标合同时，独立expected缺失/与正式映射不等，元数据缺字段，或角色与地标未共同出现在站位锁定/指定首次镜头行 | 09/10A/11/14 |
| `PROMPT_CONTROL_BUDGET_EXCEEDED` | 单镜可执行文本、事件、运镜或表演提示超出所选预算档 | 11/14 |
| `PROMPT_FUTURE_BEHAVIOR_LEAK` | 当前镜头重复描述尚未发生的后续剧情或动作弧 | 11/14 |
| `CONFLICTING_CAMERA_COMMANDS` | 同一镜头包含互斥的景别、机位、轴线或运动命令 | 11/12/14 |
| `CAMERA_TARGET_ACTION_MISMATCH` | 摄影机关注点与本镜可见动作不符，例如脸部反应或进场镜误写“守手部落点” | 11/12/14 |
| `EDIT_INTERFACE_UNDESIGNED` | 跨卡边界缺少模式、视觉主人、镜头尺度、机位侧、运动状态或状态哈希 | 10B/11X/14 |
| `CROSS_CARD_HIGH_RISK_HARD_CUT` | 高风险边界仍以无掩护硬切连接，且无显式例外 | 11X/14 |
| `MEDIA_CONTINUITY_FALSE_CLAIM` | 仅完成文本检查却声称成片像素连续或媒体连续已验证 | 15/17 |
| `LIP_SYNC_SEMANTIC_CONFLICT` | VO/OS/系统声镜头同时出现静唇要求与开口、动嘴或说话指令 | 08/14 |
| `RELEASE_ABSOLUTE_WINDOWS_PATH_LEAK` | 正式发布面包含本机盘符、用户名或工作目录绝对路径 | 15/17 |
| `RELEASE_WORK_PATH_LEAK` | 正式发布面泄漏`_tmp`、cache、raw或内部命令路径 | 15/17 |
| `RELEASE_QA_FORMAL_SHA_MISSING` | 标为通过的正式QA报告未绑定最终提示词文件哈希 | 15/17 |
| `RELEASE_FORMAL_SHA_STALE` | QA报告绑定的正式文件哈希与发布文件实际内容不一致 | 15/17 |
| `UNSCOPED_MACHINE_STATUS` | 机器状态只写笼统`PASS/LOCKED`，未区分文本、媒体、发布与连续性域 | 15/16/17 |
| `ASSET_COVERAGE_DOMAIN_CONFLATION` | 将逻辑handle/标签语法覆盖率冒充实体资产解析覆盖率 | 04X/15 |
| `RESOLVED_ASSET_COVERAGE_FALSE_100` | 缺平台asset_id或真实文件证据却声明实体资产已100%解析 | 04X/15 |
| `ASSET_BINDING_DIALOGUE_SPAN_OVERREACH` | 对白保护范围跨越句号/分号吞掉后续站位或道具实体，导致裸名仍被误报为标签覆盖100% | 14/15 |
| `ASSET_BINDING_LEDGER_BARE_ENTITY` | 固定场景、站位、逐件道具或开镜状态账本仍含已登记资产裸名 | 14/15 |
| `GROUP_ALIAS_UNRESOLVED` | 群体主语或代词未展开到实际成员，导致动作、反应或持物归错人 | 01/08/10A |
| `VISUAL_OWNER_SUBJECT_MISMATCH` | 原文动作主体与镜头视觉负责人无因不一致 | 08/11/15 |
| `SEQUENTIAL_TRANSFER_COLLAPSED` | 多件道具依次交接被压成不可读的单一瞬时状态跳变 | 05/10A/11 |
| `CAMERA_AXIS_MACHINE_STATE_MISSING` | 只写“同轴侧”等散文，缺axis、halfspace、screen-side或视线目标机器状态 | 10A/11/15 |
| `RELEASE_PENDING_STATE_LEAK` | 最终包仍声明formal未创建、等待绑定或其他当前阶段PENDING状态 | 15/17 |
| `INTERNAL_POSITION_SLOT_LEAK` | 正式执行区泄漏H/C slot、首现码或定位码 | 09/10A/14 |
| `EDIT_INTERFACE_ENUM_LEAK` / `CANONICAL_HASH_LEAK` | 正式执行区泄漏后台剪辑枚举或canonical hash | 10B/11X/14 |
| `INTERNAL_ACTION_PHASE_LEAK` / `RELATIVE_TERMINAL_SHORTHAND_LEAK` | 正式执行区泄漏阶段码或“上卡已毕”，未写自然完成态 | 10A/10B/14 |
| `CLEAN_SINGLE_PROP_TRANSFER_CONFLICT` | 净单人镜同时要求画内人物间道具交接 | 10A/11/14 |
| `CLEAN_SINGLE_FOREGROUND_SHOULDER_CONFLICT` | 净单人镜同时要求另一人物的虚焦前景肩、关系单人或dirty OTS构图 | 11/14/17 |
| `CLEAN_SINGLE_OTHER_CHARACTER_APPEARANCE_CONFLICT` | 净单人镜同时声明另一人物在本镜首次可见入画 | 11/14/17 |
| `SINGLE_CLOSEUP_WIDE_START_CONFLICT` | 单人近景同时声明中/全景起幅但无明确到近景的连续路径 | 11/12/14 |
| `RUNTIME_RELEASE_ARTIFACT_NOT_LISTED/MISSING` | 发布清单缺阶段图或runtime报告，或列出但文件不存在 | 15/17 |
| `RAW_SOURCE_HASH_MISMATCH` | 随包原始字节哈希、规范化文本哈希和项目声明混用或不一致 | 01/15 |
