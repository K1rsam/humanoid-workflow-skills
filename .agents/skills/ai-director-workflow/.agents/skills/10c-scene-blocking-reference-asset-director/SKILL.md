---
name: scene-blocking-reference-asset-director
description: 对多人或高空间风险剧情，先规划文字空间锚点与按需站位图；文字MD允许实图待生成，绑定完成前再核验实际锚点。视频Reference Clip仅在明确授权时执行。
metadata:
  version: 2.26.0
  position: after-skill10b-before-skill11
  status: production-conditional
---

V2.27接入：先读取技能包根`references/pacing_v21.md`与`references/md_first_layout_v2_26.md`。约500字对应约60秒，中文对白6.0字/秒中心（5.2–6.4字/秒，快不超7.0字/秒），原场次边界默认保留；先完成MD与站位需求，再按授权补图。文字阶段实图Gate可PENDING，绑定阶段补齐适用证据，站位图变化不自动触发片界。


# Skill 10C：Scene Blocking Reference Asset Director（V2.19）

## V2.26阶段优先级

2026-11-03免站位图规则：单人或双人的一场完整戏在30秒内结束时，直接改用文字站位锁定，不生成站位图；在对应片段写`站位锁定：第N集｜人物位置关系。`，N取真实集数。站位需求记NONE、layout_id=null，不填待生成，不列站位图CH引用；长戏拆出的30秒小段不适用。具体判定见`references/md_first_layout_v2_26.md`。先判本条，再执行下文通用复杂度Gate；即使有抱持/交接，也不得为已命中免图条件的完整短戏重新要求站位图或Reference Clip。

以下历史Reference Clip机制仅用于用户明确选择的视频锚点方案。默认MD先行时，本阶段完成文字Canonical、必要性/复用判断与图卡规划，不在MD前生成图片或视频。REQUIRED表示后续绑定阶段需要图，不能把它当成文字MD的缺失前置。PENDING不得升级媒体PASS；实际无图片段按需求登记NONE/SKIP。

## 0. 定位
本Skill解决一个明确生产问题：
> **人物资产锁住“是谁”、场景资产锁住“在哪里”，但独立视频抽卡仍可能重新排座、调换左右、改变邻接关系或把同一组人物重新初始化。**

因此V2.19新增一种**非成片中间资产**：

`Scene Blocking Reference Clip → Scene Blocking Master Anchor`

它只负责建立当前场景的**初始Blocking空间真相**，不负责剧情表演，不替代Skill09/10/10A，也不替代上一卡terminal state。

---

# 1. 核心原则
1. **单独生成，不塞进正式剧情视频开头。**
2. **不计入剧集Natural Runtime，不占正式剧情卡时长。**
3. **默认每个场景只建立一次，不要求每条视频都有关键帧。**
4. **只在Blocking Complexity Gate通过时生成，简单场景直接SKIP。**
5. Reference Clip只建立人物/场景/道具/摄影机基准关系，不推进正式剧情。
6. 从Reference Clip中选择最稳定的一帧作为`Scene Blocking Master Anchor`。
7. 正式剧情开始后，空间优先级永远是：
   `上一卡可靠terminal state > 当前Canonical State > Scene Blocking Master Anchor > Scene Asset`。
8. 剧情已经合法换位后，Master Anchor不得把人物拉回开场位置。

---

# 2. Blocking Complexity Gate
本Skill不是每场强制运行。

## 2.1 REQUIRED｜默认需要生成
满足任一高风险条件即可判定REQUIRED：
- 3人及以上且人物相对位置需要持续可辨；
- 圆桌饭局、长桌会议、董事会、教室、多人病房、多人沙发区等固定座位场景；
- 多人谈判、群像对峙、群体审讯、多人站位层次明显；
- 打戏/群战的初始对位关系对后续动作因果重要；
- 修仙群像、阵法站位、多人施法阵型；
- 同一场景将连续生成多张剧情卡，且人物邻接/左右/主位关系必须持续；
- 关键道具归属、桌面位置、门口/通道关系依赖人物固定位置；
- 既有生产测试已经证明该类场景容易发生“重新排座/空间重置”。

## 2.2 SKIP｜通常无需生成
通常SKIP：
- 单人场景；
- 简单双人正反打且相对位置清楚；
- 只出现一张短卡的一次性简单空间；
- 人物持续移动、没有稳定初始拓扑，Reference Clip无法提供有价值的长期锚点；
- 已存在经过人工确认、能够承担同等Blocking职责的Scene Blocking Master Anchor资产。

## 2.3 Gate输出
后台必须记录：
- `scene_blocking_reference_gate = REQUIRED | SKIP`
- `gate_reason[]`
- `anchor_scope = scene`

这些字段不得进入正式Seedance剧情执行区。

---

# 3. Reference Clip不是剧情卡
Reference Clip是资产生产卡，不是A/B/C剧情卡。

## 3.1 允许内容
- 所有人已处于本场开戏要求的正确座位/站位；
- 自然呼吸、极轻微视线变化、手部静态调整；
- 服装/头发正常微动；
- 摄影机稳定建立完整人物空间关系；
- 场景、桌椅、门窗、主要道具处于正确初始状态。

## 3.2 禁止内容
- 正式剧情对白；
- 拍桌、起身、争吵、拥抱、打斗、施法等剧情事件；
- 会改变人物拓扑的走位；
- 正式情绪爆发；
- 大幅推拉摇移、快速环绕、复杂切镜；
- 为“好看”而重新排座或改变剧本Blocking；
- BGM、旁白、字幕、剧情性额外声音。

若Reference Clip承担了剧情推进，触发`REFERENCE_CLIP_CONTAINS_PLOT_ACTION`。

---

# 4. Reference Clip建议摄影方式
默认目标不是“拍得花”，而是**把空间读清楚**。

优先：
- 默认进一步拉远机位的稳定大全景，常规站姿人物高度约占画面五分之一至三分之一；拉远机位，完整交代全部出场演员、主要地标、地面和通道，人物占画面较小比例，不做单人全身肖像；
- 优先自然视线高度，仅在无法读清关系时略抬高机位，不默认垂直俯视；
- 能同时看清主要人物、桌椅/关键环境锚点与入口方向；
- 机位位于后续主要轴线的一侧；
- 透视不过度夸张；
- 景深足够让人物邻接关系可读；
- 不用极浅景深遮掉后排人物；
- 不用大前景遮挡关键座位。

时长通常只需约4–6秒；极复杂群像可略延长，但**不为凑时长增加动作**。该时长是资产稳定采样时间，不属于剧情Natural Runtime。

---

# 5. Blocking Topology｜必须明确关系，不只写“在附近”
Reference Clip生成前必须从Skill09/10/10A读取并自然语言化：
- 人物邻接关系：谁紧邻谁、谁隔一席/一位；
- 左右/前后/内外侧关系；
- 面对关系与主位/客位；
- 靠门、靠窗、靠桌内侧、靠通道等环境关系；
- Pose：坐/站/靠/跪等；
- 关键道具/桌面物品归属；
- 谁尚未入场及其合法入口；
- 摄影机基准观察侧与当前轴线。

错误：
> 李俊在林屿附近，其他同学在桌旁。

合格范式：
> 林屿坐在圆桌内侧一端；李俊为林屿右手边邻座；肖文山位于林屿斜对面主位区域；张伟与齐敏敏分坐林屿左侧连续席位；其余同学补齐外侧座位。所有人保持各自座位，桌面主要餐具与酒杯留在各自面前，门位于人物群后方的固定方向。

注意：最终资产Prompt只能使用自然语言关系，不输出raw World X/Z。

---

# 6. Scene Blocking Master Anchor｜选帧规则
Reference Clip生成后必须选择一帧作为场景摆位母锚帧。

## 6.1 必须满足
- 主要人物身份稳定；
- 人数正确，无额外人物/缺人；
- 座位/站位与Blocking Topology一致；
- 左右、邻接、面对关系清楚；
- 门窗、桌椅等场景结构正确；
- 关键道具归属正确；
- 人脸与手部无明显崩坏；
- 没有严重闭眼、动作中间态或大面积遮挡；
- 摄影机基准侧与轴线清楚；
- 画面可作为“当前场景初始空间真相”阅读。

## 6.2 不合格帧
- 人物正处于转头/起身等模糊中间态；
- 身份漂移；
- 人物被前景完全遮住；
- 座位/道具错误；
- 空间布局与剧本Blocking冲突；
- Reference Clip本身出现剧情动作后的状态。

未选出合格帧不得进入正式剧情首卡：`MASTER_ANCHOR_NOT_SELECTED`。

---

# 7. 默认“一场一次”的绑定策略
生产规则锁定：
> **关键帧不是每条视频都必须重复；默认在每个需要锚定的场景开始时建立一次。**

## 7.1 首卡
当Gate=REQUIRED：
- 正式剧情首卡必须以`Scene Blocking Master Anchor`作为场景初始空间参考；
- 同时仍输出既有`站位锁定：`；
- Master Anchor不能代替文本锚点，因为文本锚点承担可审计的Canonical State编译职责。

## 7.2 同场景后续卡
默认不再次生成Reference Clip，也不要求每卡重新制作关键帧。
后续依靠：
- 上一卡terminal state；
- Skill10/10A Canonical State；
- Skill10B checkpoint；
- 独立`站位锁定`与`开镜状态锚点`；
继续接戏。

若平台允许且生产实测证明某类场景需要，后续卡**可以复用同一个Master Anchor**，但这是可选复用，不是默认每卡新建资产。

## 7.3 Anchor有效期
Master Anchor只代表**本场开戏初始Blocking**，有效至发生剧本支持的重大重新调度。

---

# 8. 重大换位后的处理
若剧情发生：
- 全员起身换区；
- 主位/客位真实交换；
- 多人从桌边移动到门口/窗边；
- 群像形成新的长期阵型；
- 打戏进入新的稳定对峙区域；

则：
1. 先由Skill09/10/10A更新Canonical State；
2. Skill10B提交`MAJOR_BLOCKING_CHANGE` checkpoint；
3. Master Anchor进入`historical_reference`，不再拥有当前状态优先权；
4. **只有新布局会持续多卡且再次存在高空间风险时，才允许生成第二条Reference Clip作为新的Scene Blocking Anchor版本。**

绝不因为开场锚帧存在，就把人物重新拉回原座：`ANCHOR_OVERRIDES_CANONICAL_STATE`。

---

# 9. 空间真相优先级（V2.19锁死）
同一场景任何后续卡发生冲突时，按以下顺序解释：

1. **Previous Reliable Terminal State**：上一卡经过QA确认的最终稳定状态；
2. **Current Canonical State**：Skill10/10A + 已提交Skill10B delta；
3. **Scene Blocking Master Anchor**：本场开戏或当前有效版本的摆位母锚；
4. **Scene Asset**：只负责场景结构/材质/固定陈设，不拥有当前人物Blocking。

人物资产只拥有身份/外观，不拥有座位。

---

# 10. Camera Handoff边界
Master Anchor建立的是**world Blocking**与基准观察侧，不代表后续镜头永远不能换机位。

后续可：
- 同侧推近；
- 过肩；
- 反打；
- 改景别；
- 进行合法轴线设计；

但摄影机变化只能改变screen projection，不能无剧情动作改变world relation topology。

因此：
> **镜头可以换，座位不能凭空换。**

---

# 11. 输出资产契约
当Gate=REQUIRED，场景正式剧情首卡之前必须生成一份独立资产记录：

```text
场景X-X｜Scene Blocking Reference Asset
状态：REQUIRED
用途：只建立本场初始人物摆位与空间关系，不进入正式成片。

Blocking Topology：
<直接自然语言写人物邻接、左右、前后、朝向、座位/站位、关键道具与入口关系>

【Seedance摆位参考执行区｜单独抽卡】
<场景/人物资产引用>
画面：进一步拉远机位的稳定大全景，常规站姿人物高度约占画面五分之一至三分之一，完整看清全部出场演员、主要场景地标与通道；人物占画面较小比例。
人物：所有人已经处于正确位置，仅有自然呼吸、轻微视线与手部静态调整；不换位。
摄影机：稳定建立空间，不复杂运镜，不切镜。
剧情限制：不说正式对白，不发生正式剧情动作，不推进情节。
声音限制：不新增BGM、旁白、字幕或剧情性声音。

Master Anchor状态：PENDING_SELECTION（参考视频生成后必须更新为CONFIRMED）
Master Anchor资产：<待选择；确认后填入已选关键帧/资产引用>

Master Anchor选帧要求：
<列出身份、人数、位置、邻接、道具、场景结构、脸手稳定、无遮挡等要求>
```

该资产与正式剧情A/B/C卡分开保存，不得混成正式剧情Prompt。

---

# 12. 与现有Skill关系
- **Skill09**：拥有Blocking导演决策；10C不能改Blocking。
- **Skill10/10A**：拥有Canonical Spatial Truth；10C把初始状态制作成可视参考资产。
- **Skill10B**：记录Reference Anchor建立、失效与后续重大Blocking变化。
- **Skill11/11X**：正式剧情镜头仍按信息责任与注意力路线设计；10C的参考摄影只负责空间清楚。
- **Skill14**：把10C输出编译成独立“摆位参考资产Prompt”，不得混入正式剧情执行区。
- **Skill15**：核验Gate、Reference Clip纯净性、Master Anchor与跨卡空间重置。

---

# 13. HARD FAIL
- `SCENE_BLOCKING_ASSET_MISSING`：Gate=REQUIRED却直接进入正式剧情首卡，没有Reference Clip/Anchor资产。
- `BLOCKING_TOPOLOGY_UNSPECIFIED`：高风险多人场景只写“附近/桌旁/两侧”，没有可审计邻接/左右/朝向关系。
- `MASTER_ANCHOR_NOT_SELECTED`：Reference Clip已生成但未确认合格母锚帧即进入正式剧情。
- `REFERENCE_CLIP_CONTAINS_PLOT_ACTION`：参考视频出现正式对白、剧情动作或推进事件。
- `REFERENCE_CLIP_USED_AS_FINAL_SCENE`：参考资产被计入剧情卡/剧集Natural Runtime或当作正式成片。
- `CROSS_CARD_SPATIAL_RESET`：无剧本换位时，下一卡重新排座、颠倒邻接/左右或无因改变关键道具归属。
- `ANCHOR_OVERRIDES_CANONICAL_STATE`：剧情已合法换位，旧Master Anchor却把人物恢复到开场状态。
- `SCENE_ASSET_OWNS_BLOCKING`：把空场景母图错误当作当前人物站位真源。
- `REFERENCE_ASSET_BACKEND_LEAK`：raw坐标、anchor id、内部Gate字段泄露进正式Seedance剧情执行区。

以上HARD FAIL不得进入Skill16评分平均。

---

# 14. 最终原则
> **人物资产回答“是谁”，场景资产回答“世界长什么样”，Scene Blocking Reference Asset回答“这一场开戏时这些人具体在哪里”；剧情开始后则以上一卡终态与Canonical State继续接力。**

---

# 15. V2.20.0 Shot-Scale Anchor Pyramid

## 15.1 母锚确认是正式首卡前置条件

Gate=REQUIRED时，`PENDING_SELECTION`只允许存在于Reference资产生产阶段。只要同场正式剧情卡已经生成，Master Anchor必须为`CONFIRMED`；否则触发`MASTER_ANCHOR_PENDING_BUT_FORMALIZED`。

若当前平台并未暴露图像/视频参考槽位，必须标记`PLATFORM_REFERENCE_CAPABILITY_UNAVAILABLE`并RETURN_UPSTREAM，不得把文本中写了“参考母锚”当作实际引用成功。

## 15.2 同源景别锚点组

从同一CONFIRMED Master Anchor建立：
- `wide_master`：确认人数、固定席位、邻接、入口与场景结构；
- `relation_medium`：确认当前交流对子/三人组、前景肩、眼线与关系轴；
- `character_medium`：确认人物身份、服装、发型、座位及其背后固定环境关系。

这三层必须是同一世界状态的派生观察，不得独立重新抽人、重新排座或改变道具归属。景别锚点只帮助保持身份/空间，不拥有剧情后续状态。

## 15.3 官方能力与生产证据边界

Seedance 2.5官方展示可用clay render/blockout表达构图、Blocking、景别变化、运动轨迹与机位变化；正式使用前仍须读取平台能力。抖音/YouTube案例仅为实验候选，未经控制变量重复验证不得升级为稳定Prompt规律。

## 15.4 资产记录新增字段

```text
Master Anchor状态：CONFIRMED
Master Anchor资产：<实际已选资产>
景别锚点组状态：CONFIRMED
wide_master：<同源宽景锚点>
relation_medium：<同源关系中景锚点>
character_medium：<同源人物中景锚点或人物映射>
```

## 15.5 新增HARD FAIL

- `MASTER_ANCHOR_PENDING_BUT_FORMALIZED`
- `SHOT_SCALE_ANCHOR_PYRAMID_MISSING`
- `SHOT_SCALE_ANCHOR_LEVEL_MISSING`
- `SHOT_SCALE_IDENTITY_DRIFT`
- `SHOT_SCALE_BLOCKING_DRIFT`
- `CAMERA_CHANGE_REBLOCKS_ACTORS`
- `PLATFORM_REFERENCE_CAPABILITY_UNAVAILABLE`


---

# 14. V2.19.2 Text Canonical + Visual Anchor 双锚定升级

## 14.1 Reference Clip生成前先冻结文字Seat/Zone Topology
Gate=REQUIRED且属于固定座位/稳定阵型场景时，Reference Clip不得直接凭“林屿在左边、李俊在附近”生成。

必须先读取Skill10A的：
- stable `slot_id / seat_id / zone_id`；
- adjacency / opposite / row-or-ring order；
- scene-relative landmark relation；
- world X/Z；
- pose / facing / prop ownership。

然后再把它编译为自然语言Reference Prompt。

顺序锁死：
> `Canonical Blocking Truth → Reference Clip → Master Anchor Selection → Formal Card`

而不是：
> `先抽漂亮参考图 → 再倒推人物应该坐哪里`。

## 14.2 Master Anchor验证必须对齐Canonical Topology
选帧时新增四项：
1. 每个关键人物是否仍在自己的stable slot；
2. 邻接顺序是否与Canonical一致；
3. 对坐/隔席/主位等关系是否一致；
4. 是否只是camera projection导致画面左右变化，而没有真实换座。

只要视觉Anchor把人物换席，即使脸和场景很好看，也不得CONFIRMED。

触发：`MASTER_ANCHOR_CANONICAL_MISMATCH`。

## 14.3 不再把“画面左/右”写进Blocking Topology
Reference Asset的`Blocking Topology`与正式剧情的`站位锁定`都禁止使用：
- “始终在画面左侧”；
- “永远保持画面右边”；
- “反打后仍在画面左边”；
作为人物永久席位定义。

允许在Reference Clip摄影描述里说：
> “当前建立镜头中，林屿呈现在画面中部偏左。”

但这只是构图，不拥有人物座位。

## 14.4 固定座位场景的Reference Prompt范式
后台：
`林屿=S01；李俊=S02；肖文山=S04；张伟=S06；齐敏敏=S05`

前台可执行自然语言：
> `所有人物已经坐在本场固定座位上：林屿作为本场基准席；李俊紧邻林屿右手边；肖文山隔桌正对林屿；张伟与齐敏敏依次坐在林屿另一侧。保持相邻顺序与隔桌关系，不换座、不重新排列。摄影机只负责清楚建立这组空间关系。`

内部S01/S02等不得泄露到Seedance Prompt。

## 14.5 一场一次原则保持不变
V2.19.2不改V2.19的成本策略：
- 默认高风险场景开场建立一次Master Anchor；
- 后续不因每次换镜头重复生成；
- 只有剧情造成重大长期Reblocking且将持续多卡时才允许版本化新Anchor。

## 14.6 新增HARD FAIL
- `SCREEN_SIDE_AS_CANONICAL_ANCHOR`
- `FIXED_SEAT_TOPOLOGY_MISSING`
- `SEAT_TOPOLOGY_RESET`
- `CAMERA_CHANGE_CAUSES_RESEAT`
- `MASTER_ANCHOR_CANONICAL_MISMATCH`
