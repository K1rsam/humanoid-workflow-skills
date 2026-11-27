# 人物状态与情绪执行合同（V2.23.0）

本合同用于解决两类常见失真：人物资产只有姓名、没有默认/其他状态；人物虽有情绪标签，实际对白却仍像朗读。它不改变剧本逐字真源，也不要求每镜堆满微表情。

2026-11-05最终确认：主MD按五岁兽语样稿的完整表达与动作任务组织。表演后台记录完整，但正文只保留原文有据且当前画面/声音可执行的最小提示；不得为补字段逐镜机械增加情绪词、同义微表情或“句尾收短”等模板套话。原文动作和必要声音提示仍须保留，具体见`wusui_storyboard_baseline_v2_27.md`。

## 一、人物状态资产先于逐镜表演

`state/character_state_manifest.json`必须按`character_id`保存：

- 一个且仅一个`default_state`；
- 剧本或已确认资产明确出现的`other_states[]`；
- 去重后的`all_states[]`；
- 每个状态的`asset_key / state_type / identity / visual_definition`；
- 每场`usage[]`与音频形态`audio_only_usage[]`；
- 状态切换`transitions[]`及其剧本/资产证据。

不得因为剧情后段出现换装就覆盖默认状态，也不得凭想象补造“受伤态、哭泣态、居家态”等没有真源的状态。服装/外观状态和情绪状态分开：换装由状态资产锁定，受压、受伤、照顾、释然由Performance Bible和逐镜刺激决定。

## 二、不同人物不能共用同一表演模板

每个有状态资产的具名人物必须有Performance Bible，并通过`character_id`与全部状态资产关联。不同状态可以继承同一人物的稳定声音和关系策略，但允许写明状态特有的身体限制或服装动作差异。

Bible至少覆盖：

- `public_mask / private_pressure`；
- `speech_profile`中的语速、音量、句尾、重音、停顿与轮次策略；
- 视线基线、微表情/微动作palette及触发条件；
- 关系模式、阶段弧、升级触发与禁止漂移；
- 至少两类刺激评估，例如边界/证据、关心/受伤/释然。

三个及以上人物的项目不得让所有人物共享同一`public_mask + tempo + line_ending`签名。禁止把“自然表演”“按原文语气与当前刺激执行”“按角色设定表演”当作逐镜导演指令。

## 三、逐镜必须从刺激落到可执行反应

`state/performance_plan.json`与`state/shot_plan.json`按`shot_uid`一一对应。每镜表演记录至少提供：

- `character`与`category`；
- `stimulus_bridge`：上一动作/话尾如何落到当前人物；首镜或无直接刺激时可空；
- `visible_cue`：当前景别能看见的一项眼神、手部、姿态、呼吸或动作节拍；纯音频可空；
- `vocal_cue`：所有对白镜必填，必须是可执行的语速、重音、音量、停顿或句尾；
- `performance`：完整后台表演方向；
- 戏剧冲击镜的`reaction_subject / reaction_timing`。

推荐类别为`baseline / boundary / evidence / hurt / care / relief`，可按题材扩展，但不能所有镜头都落在同一类别。回话镜先接住上一句刺激，再开口；不得让眼神、身体和声音同时从零跳到结果。

## 四、直接执行Prompt只携带当前能执行的最小表演量

- 1–3秒对白：保留一条最关键的声音或可见节拍，例如“边界词压稳”“首句抢半拍”“换气后轻涩”；完整刺激评估留在后台。
- 1–3秒动作：若正文和资产绑定已占满预算，可不在直接Prompt重复表演句，但`performance_plan`仍必须有完整方向。
- 4–5秒对白：最多一条可见反应加一条声音节拍。
- 6秒以上：仍只选择当前刺激真正可见的1–2项，不复制整份Bible。
- 超预算时依次压缩重复摄影语言、路由措辞和表演长句；逐字对白、事件因果、人物/道具绑定和必要站位最后保留。不得为了表演词删除原文。

短镜头的压缩不是删除情绪。直接Prompt变短时，后台`visible_cue / vocal_cue / stimulus_bridge`必须继续完整，以便审计和后续重编译。

## 五、场景实图启用时的锚点合同

用户提供真实场景图片目录后才启用`scene_image_anchor_evidence_required=true`，并生成：

- `scene_image_evidence_manifest.json`：源文件、哈希、场景归属与检查状态；
- `scene_image_anchor_profiles.json`：门窗、固定家具、入口、通道、可站/可坐/进出锚点；
- `scene_image_anchor_gate.json`：人物开镜锚点、逐镜起止锚点、碰撞、瞬移与前后镜交接结果。

场景图只确认空间拓扑，不自动拥有当前人物站位。人物只能沿已核实锚点和剧本动作移动；逐镜`canonical_end_state`必须等于下一镜`canonical_start_state`。未读取真实图片时不得写“已核场景图”或把该Gate标PASS。

## 六、发布门禁

新项目默认启用`character_performance_execution_required=true`，运行：

```text
python scripts/character_performance_execution_gate.py --project <project>
```

Gate失败时回02A/08修复，不得在SoulInk最终层补写情绪。Gate至少检查：状态资产覆盖、Bible字段、跨人物差异、逐镜表演非空、对白声音节拍、可见对白反应、直接Prompt表演覆盖、刺激桥与冲击反应对象。

机器通过只证明文本表演合同完整；没有实际生成视频和口型/节奏/表演观感检查时，仍必须保留`MEDIA_CONTINUITY_UNVERIFIED`。

## 2026-11-05直接Prompt表演核验修正

`character_performance_execution_gate.py`不再用“表演：/声音表演：”标头数量判断覆盖率，也不能通过补套话来通过门禁。后台每镜的vocal_cue、visible_cue、stimulus_bridge和人物Bible要求保留。

08/14为每个对白镜在`performance_plan.json`对应行提供`direct_prompt_selection`，15只读核验：

- `mode: EXPLICIT`：当前镜确实需要额外的有来源执行提示。填`cues: [逐字提示]`；提示必须在该镜正文中，普通叙述即可，不强制表演标头。
- `mode: ALREADY_EXPRESSED`：原文动作、声音属性或台词语境已经表达所需表演，不额外增加同义情绪词。填`evidence_text: [该镜已有的具体原文/动作/声音文字]`。
- 两种模式均填`source_refs`（原文定位）、`reason`（该镜为何需要/无需另加提示）、`raw_file`（项目内raw_cards下的正式来源相对路径）、`shot_number`（该卡编号）。证据必须对应当前镜，不借核对区或别镜的同名短语通过。
- 缺选择记录应回08/14补有依据的选择，不自动补“句尾收短”等标头。此机械检查只证明选择记录与对应正文的字面覆盖，不替代来源和表演合理性审核。

旧项目若只有标头计数报告，不能沿用其PASS冒充新的逐镜选择核验；本次小数时间轴校对稿另记项目级核验范围，不冒称旧整数正式链已运行。
