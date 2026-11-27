# 分镜连续性几何 / 景别衔接 / 站位描点 / OTS覆盖 / 时间调制知识库（V2.3）

用途：补足“镜头能用但基本语法不够稳”的问题。重点解决：相邻景别跳切、人物站位漂移、两/三人正反打关系、原文核对缺失、完整电影Look前缀、升格/恢复正常速度的节奏设计。

> 原则：这些规则服务清晰和戏剧，不是机械模板。任何例外都必须有明确叙事理由并在后台记录。

---

## 1. 主要专业来源

### 连续性与正反打
- Adobe — Shot-Reverse Shot
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/reverse-shot.html
  - 结论：正反打需要预先设计blocking、180°轴线和eyeline；OTS与matching singles都可用，背景/光线/空间必须匹配。
- Adobe — 180-degree rule
  - https://www.adobe.com/creativecloud/video/discover/what-is-the-180-degree-rule.html
  - 结论：保持同一轴线侧能维持人物左右和视线方向；越轴必须有明确重建。
- Adobe — Over-the-Shoulder Shot
  - https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/over-the-shoulder-shot.html
  - 结论：OTS是对白关系镜的核心工具；反打OTS要匹配eyeline，前景肩/后脑不能挡主体脸。
- StudioBinder — Screen Direction
  - https://www.studiobinder.com/blog/what-is-screen-direction-in-film/
  - 结论：人物/物体运动方向和画面左右需要连续，否则观众会误解空间。
- StudioBinder — Storyboard Rules
  - https://www.studiobinder.com/blog/storyboard-rules/
  - 结论：分镜阶段就必须锁定相对人物尺寸、位置、视线、运动方向。

### 景别衔接 / 30°变化
- Learn About Film — Continuity / 30-degree rule
  - https://learnaboutfilm.com/film-language/sequence/
  - 结论：同一主体相邻镜头若角度变化不足，容易形成无意跳切；应改变机位角度和/或景别。
- StudioBinder — Shot Reverse Shot / Coverage
  - https://www.studiobinder.com/blog/shot-reverse-shot-cutaways-coverage/
  - 结论：matching OTS/singles在对话中是正常语法；景别相同并非天然错误，关键看主体、角度、轴线、视觉关系是否真正改变。

### Blocking / 三人覆盖
- StudioBinder — Blocking & Staging
  - https://www.studiobinder.com/blog/blocking-and-staging-scenes/
  - 结论：人物位置、摄影机位置和移动必须一体设计； varying depth 可让多人场面更有层次。
- Oxford Academic — The Art of Cinematic Storytelling, Three-Character Dialogue
  - https://academic.oup.com/book/39668/chapter-abstract/339655937
  - 结论：三人对话几何更复杂，常把局部交流拆成两人对子覆盖，同时保持清楚的整体位置和eyeline。
- StudioBinder — OTS Guide
  - https://www.studiobinder.com/camera-shots/framing/over-the-shoulder-shot/
  - 结论：OTS可强化视点、人物关系、权力与亲密/紧张感，但不要机械滥用。

### 时间调制 / 升格
- StudioBinder — Slow Motion
  - https://www.studiobinder.com/blog/how-to-use-slow-motion-in-film-to-create-iconic-moments/
  - 结论：慢动作应强调观众必须看清的关键细节或喜剧/动作瞬间；使用后要回到正常节奏，不能把整段都拖慢。
- StudioBinder — What Is Slow Motion
  - https://www.studiobinder.com/blog/what-is-slow-motion-definition/
  - 结论：升格是时间强调工具，不是默认“电影感”。

---

# 2. 相邻镜头衔接：禁止“同主体近景接近景”式无意义跳切

## 2.1 先区分两种情况

### A. 同一主体连续镜头
例如：
`周野中近景 → 周野近景`，机位仍在几乎同一位置。

这是高风险组合。若角度、构图、动作阶段、视觉信息都没有明显改变，会像把同一个镜头硬裁近，产生跳切感。

默认要求满足至少一项：
1. 机位相对主体有**显著角度变化**（后台估计 >=30°）；
2. 景别有**明确层级变化**且绑定beat升级，例如 MS → CU，而不是 MCU → CU 只为“更近一点”；
3. 主体不同，例如 A MCU → B MCU 正反打；
4. 通过insert / reaction / two-shot / OTS等中间镜头改变视觉信息；
5. 有明确的match-on-action、轴向剪辑、主观设计等例外原因。

### B. 不同主体的正反打
`A中近景OTS → B中近景反打OTS` **完全可以成立**，甚至通常应该matching size，前提是：
- 两个镜头处于同一180°轴线侧；
- A看画右，B合理看画左（或相反）；
- 肩位、头顶空间、摄影机高度和镜头距离匹配；
- 不是两张毫无关系的clean close-up。

所以系统绝对不能简单写成“近景永远不能接近景”。真正禁止的是：**同主体、同轴、同角度、同信息的相似景别连续硬切。**

## 2.2 后台新增衔接字段
每一镜对上一镜记录：
- `previous_shot_uid`
- `same_subject_as_previous`
- `shot_scale_rank`
- `shot_scale_delta`
- `estimated_angle_delta_degrees`
- `transition_family`
- `transition_separation_reason`
- `same_scale_exception_reason`

### `transition_family`
可选：
- `matched_ots_reverse`
- `size_escalation`
- `angle_change`
- `action_reaction`
- `insert_bridge`
- `match_on_action`
- `relational_reset`
- `axis_cut_deliberate`
- `hold_no_cut`

若同主体相邻镜头既没有明显角度差、也没有明确景别差、也没有例外理由 → FAIL。

---

# 3. 站位描点锁定：人物不能每抽一段就换位置

## 3.1 Scene Blocking Map先于分镜
每个场次先生成一个`scene_blocking_map`，至少记录：
- 场景固定锚点：门、桌、窗、床、树、车、祭台、池塘岸线等；
- 每个人物的world-space锚点；
- 人物之间相对距离和朝向；
- 关系轴线；
- 初始screen-space位置；
- 哪些动作会合法改变位置。

### 推荐后台描点
16:9画面使用归一化坐标：
- `screen_x`：0=最左，0.5=中央，1=最右；
- `screen_y`：0=顶部，1=底部；
- `depth_layer`：foreground / midground / background；
- `world_anchor_id`：例如`desk_right_edge`, `door_inside_step`, `tree_trunk_left`。

这些坐标默认是**后台约束**。Prompt优先转译为自然语言：
- `画面左侧1/3`
- `画面右中景`
- `在办公桌外侧两米处`
- `保持A左、B右，不交换左右关系`

## 3.2 位置只有两种合法变化
1. 剧本动作明确移动：走近、起身、绕桌、跑出、转身等；
2. Skill09在不改剧情的前提下设计了合理blocking，并给出`position_change_reason`。

否则：
- world-space锚点不得跳；
- 人物间距离不得无理由变化；
- 手中道具不得换手/消失；
- 同一轴线覆盖时screen-side不得无理由左右互换。

## 3.3 每个独立15/30秒Prompt必须绝对化站位
因为下一次抽卡看不到上一段视频，每个A/B/C直接执行区在完整前缀后加入：

`站位锁定：A位于……；B位于……；两人相距……；A面向……；B面向……；摄影轴线沿……建立。除本段明确走位外，人物左右/前后关系保持不变。`

这个站位锁定不是后台说明，而是**Seedance执行约束**。

---

# 4. 两人对白：默认“关系建立一次 → 干净单人覆盖 → 关系变化时重建”

## 4.1 默认覆盖骨架
普通两人对话/对峙，空间已建立且人物未走位时优先：
1. 必要时先一个two-shot / profile two-shot / MWS建立关系；
2. A说/B听：根据信息所有者选A或B的干净单人中近景/近景；
3. B回/A听：继续按当前信息/反应主人选clean single，不为了“正反打完整”自动增镜；
4. 距离、走位、打断、道具交接、共同动作或权力压力必须同时可见时，才调用dirty/reverse OTS或two-shot；
5. 关系/走位变化后，再用two-shot重新校准空间。

## 4.2 OTS必须具体
不能写：`过肩近景`。
必须写：
- 从谁的哪一侧肩后；
- 前景肩/后脑占画面多少；
- 主体处于画面哪侧；
- 眼线方向；
- 摄影机高度；
- 与反打的匹配关系。

示例：
`镜头2：沈清梧胸上中近景，固定机位。摄影机位于陆峥左肩外侧、眼平高度，保持当前180°轴线；陆峥左肩与少量后脑占画面右前景约15%，轻度虚化，沈清梧位于画面左中部，脸部完整露出并看向画右的陆峥。`

## 4.3 什么时候不使用OTS
- 两人并排坐/走，肩后机位空间不成立；
- 需要完全孤立某人；
- 重要prop/第三人决定构图；
- 极端喜剧正面表演；
- 剧情明确POV或特殊构图。

选择clean single无需例外理由。选择OTS必须记录`relationship_coverage_reason`，且每镜只允许一个来自当前交流对子的前景肩主人。

---

# 5. 三人对白：先锁“三角关系”，再根据当前交流对子做OTS

三个人不能每句话把三人位置重新洗牌。

## 5.1 先建立Triad Blocking Map
记录：
- A/B/C在世界空间的三角/一字/L型关系；
- 谁更靠近镜头；
- 每个人看另外两人的视线方向；
- 当前主交流对子（current exchange pair）。

## 5.2 覆盖方式
- 先用三人关系镜建立几何；
- 当前A↔B交流时，按两人OTS模板覆盖，但尽量让C保留为后景/边缘关系信息；
- 当交流转为B↔C时，不允许直接假装B/C原本面对彼此，必须通过视线/身体转向/必要关系镜完成重建；
- 可以用`two-shot(A+B) + single(C)`、`dirty OTS over C toward A+B`等结构保持第三人存在；
- 避免连续三张互不相干的clean CU让观众失去空间。

后台字段：
- `triad_grouping`
- `current_exchange_pair`
- `third_character_visibility`
- `triad_eyeline_map`
- `triad_axis_id`

---

# 6. 时间调制：升格只强调“值得看清的一瞬间”，随后恢复正常速度

## 6.1 适用
- 物体飞行轨迹需要观众看清；
- 喜剧包袱的关键悬停/失误瞬间；
- 动作/VFX中的关键接触或危险细节；
- 情绪性重要细节。

## 6.2 推荐结构
`正常速度起势 → 关键阶段进入升格慢动作 → 观众看清轨迹/表情/细节 → 在结果发生前或结果瞬间恢复正常速度 → 真实结果落地。`

例如双黄蛋：
`母鸡快速喷蛋保持正常速度；其中一颗双黄蛋飞离草窝后进入短暂升格，蛋在阳光中旋转、金色拖尾与抛物线被清楚看见；接近草窝前恢复正常速度，蛋“噗”地落进草窝，马上接金币提示。`

这样比整镜都慢动作更有节奏，因为“看清细节”和“落地笑点”各自有速度层次。

## 6.3 后台字段
- `time_motion_profile`: normal / slow_motion_insert / speed_ramp / normal
- `slow_motion_trigger`
- `slow_motion_subject`
- `return_to_normal_trigger`
- `time_emphasis_reason`

具体FPS只有当前Seedance实测证明有帮助才写入Prompt；默认用“短暂升格慢动作 / 恢复正常速度”自然语言。

禁止：
- 电影感=每个漂亮物体都升格；
- 15秒里连续多次无理由speed ramp；
- 慢动作导致对白、动作因果无法完成。

---

# 7. 完整电影Look前缀：每个A/B/C必须全文复制，不得缩水

每个独立执行单元都必须拥有同一套母风格DNA，至少覆盖：
1. 真人实拍/成片类型；
2. 项目画幅；
3. 摄影层次：自然透视、真实镜头质感、景深/焦点行为；
4. 光线：动机光、脸部塑形、环境层次；
5. DI：柔和高光roll-off、中间调密度、黑位、综合色彩、肤色；
6. 纹理：真实皮肤/毛发/材质、轻微有机颗粒，避免数字过锐与塑料感；
7. 题材子Look；
8. 运动质感与禁止项。

**1-1A写完整，1-1B也一字不漏地复用完整母Style Fingerprint核心。** 只允许在完整核心后追加本段场景/天气/时间/情绪delta，禁止把核心缩成“电影成片质感”“延续同一Look”。

推荐结构：
`<FIXED_STYLE_PREFIX_CORE> + <STAGE_LOOK_FULL> + <CURRENT_SCENE_ABSOLUTE_STATE>`

后台用`style_prefix_hash`验证每条都含完整核心。

---

# 8. 原文核对区必须回归最终产物

每个A/B/C都要在Seedance直接执行区之前出现：

```text
【剧本核对区｜不参与抽卡】
本片段对应原文：
<逐字原文>

分镜原文映射：
镜头1：<原文范围/原子>
镜头2：<原文范围/原子>
...

抽卡时长：<当前A/B/C总生成时长，例如11秒>

━━━━━━━━━━━━━━━━

【Seedance直接执行区｜整段复制】
...
```

核对区不得因为Prompt信息预算被删掉，因为它不参与抽卡。`source_traceability`必须100%。

`分镜原文映射`后必须增加`抽卡时长：N秒`，N为当前A/B/C整个执行单元的用户可选生成时长；逐镜秒数仍只在后台。

---

# 9. V2.3重点HARD FAIL

- 独立A/B/C前缀核心缩水或只写“延续/保持/电影成片质感”。
- 同一主体近似景别连续切、机位角度几乎不变、又没有明确例外理由。
- 人物world-space站位无走位依据发生跳变。
- 同轴覆盖中人物左右关系无依据翻转。
- 已建立空间的常规对白仍连续使用OTS/关系镜，且无不可替代的空间/权力/走位/交接价值。
- OTS包含多个前景肩主人，或肩主人不属于当前交流对子。
- 反打OTS眼线/肩位/轴线不匹配。
- 最终产物缺少逐片段原文核对区或分镜原文映射。
- 升格慢动作使用后没有明确恢复正常速度的落点，导致动作结果漂浮或节奏拖沓。
