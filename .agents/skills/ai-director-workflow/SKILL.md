---
name: ai-director-workflow
description: 当用户输入“调用导演”时必须使用此整本工作流。按指定阶段处理完整中文或双语短剧剧本，保留逐字真源、Natural Runtime、表演、文字站位锚点、空间道具连续、镜头决策、动作/VFX、跨卡接口和全部QA，以只读SoulInk v28层交付分镜、资产提示词库和集数索引。Humanoid 默认使用文字锚点，站位图按用户当次启用。
metadata:
  version: 2.33.0
  humanoid_release: "2.0.2"
  status: production
---

# AI Director Orchestrator V2.33.0

## Humanoid 项目交付

独立调用导演时，如同级安装了有更新检查的 [一键工作流](../humanoid-one-click/SKILL.md#开工前检查-github-版本)，在读稿前执行该检查，并按返回的 `skills_root` 读取当次导演入口、参考和脚本。一键流程内沿用其已选版本。

导演负责完整文字段。新项目先完成 01/02 读稿预审，再集中展示本剧的待定项、推荐理由和可选方案，等用户作出选择后续跑。默认独立调用交付分镜 MD、三库生图提示词 MD、资产集数索引 MD，以及同版可移交的制图接续清单。用户指定只做某一导演阶段时按该范围执行。一键全流程从同一套文字定稿接入生图。已有锁定交接的生图续做直接消费交接。

场次清单使用类别前缀，镜头正文紧贴对象写一次 `@[完整状态名CH]`、`@[完整状态名SC]` 或 `@[完整状态名PR]`；采用原包 SoulInk v28 展示格式。先绑定逻辑资产，已有实审图可登记事实；缺图的身份、操作结构、图间继承关系写入设计与制图约束。完成 03–18、逐句核源、声画时序、相邻接戏和三库键闭环后，按[文字交接协议](../humanoid-one-click/references/text-handoff.md)从经审核的同一批次冻结文字。可选站位需求随清单交接，文字期保留独立可用的文字锚点。原稿明示的动作、归属、次数与前后物态记入[源动作核对](references/source-actions.md)。旧图有冲突时退回或补图，沿用原动作。图片通过实审后才按[最终交付规则](../humanoid-one-click/references/final-delivery.md)绑定实物，更新受影响的镜头。

默认执行 09 的文字站位、起终态接戏及适用的 10A 空间锚点，工作区记 `TEXT_ANCHOR`。10C 站位图路径仅在用户当次启用后按条件进入，明确记录 `MD_FIRST_DEMAND_BASED`。单独调用导演时也执行此默认。

一键传入的媒介、审美方向及参考用途由 03 写入视觉圣经，供三库提示词、摄影构图和 14 的视觉前缀共用。画幅、模型及有效上限读同一导演项目配置。单独调用导演沿用本剧已选媒介及视觉参考，媒介与光影分支执行 [原包光影与画面质感](references/lighting_material_v21.md)。

一键和单独调用导演共用 [片长与分段规则](references/pacing_v21.md#场次优先的分段)。Seedance 2.0 的生成片段为 4–15 秒，Seedance 2.5 为 4–30 秒，且服从已锁的更低上限。短于 4 秒的片段返回 05 调整。逐对审查同场片界并合并能连续承载的碎片。片内单镜按声画节奏定时。

05–18 共用[节奏与声窗](references/pacing_v21.md)、[仿真人镜头规则](references/humanoid_live_action.md)和[表演、摄影与岗位交接](references/humanoid_craft_and_roles.md)。按同一源稿先排声音与动作，再决定切点和片界。每个片段的前缀以“全程无BGM，无字幕。”开头。长剧正常分批精编，作者手写逐镜声画，机械处理格式、时间与核验。每批及全集运行 `scripts/humanoid_prompt_quality.py <分镜MD> --cap <已锁上限>`；新剧本从 01 起按[场头与接缝证据](references/text_batch_evidence.md)运行 `source`，核对源材料与所选范围；整编及独审用 `seams` 查看实际首末镜，`approve` 登记已读边界，文字定稿前以 `seams --require-reviewed` 复验。阶段状态只保存当前证据路径与哈希。

### 阶段 03 三库拆解颗粒度硬规范（防止场景与道具欠拆与捆绑）

- **场景按“独立空间 + 昼夜/天气/重大变貌”分建（多时辰强制 `i2i` 锁拓扑）**：同一高频地点同时出现日戏、夜戏、傍晚或雪天/翻新等不同视觉状态，或包含多个各自有多场戏的独立子空间（如院门外、堂屋、灶间、卧室），必须分建独立场景资产（多时辰状态优先以已过审日景走 `i2i` 锁家具门窗拓扑出夜景/傍晚景），**严禁夜戏借日间 SC 或日戏借夜间 SC**，也禁止用“X与Y”把两个独立空间硬拼进一张图。
- **独立手持物、分属不同人物或带文字的道具严禁捆绑（一物一图）**：凡剧本有明确特写读字（支票、合同、协议、报纸、工作证、通知书、报价牌、房契、账本、挂历）或独立递交/抢夺/开关/穿戴/分属不同角色的物件（例如“粘知了树杈”与“锄头”、“碎花裙”与“橘子汽水”、“杆秤”与“算盘”、“离婚协议书”与“两百万现金支票”），**必须一物一图**，禁止用“A与B”打包塞进同一张图；允许合图的只有：天然配对或成套整体（如“茶壶与茶杯”“碗筷”“木秤与秤砣”）、容器与其内容（如“麻袋装水蜜桃”）、物件与自身配件（如“望远镜与帆布套”）、标题含“与/和”的单一文件（如联名家书、素描本）。确属始终同框、从不分开交接的物件组，在三库批次该行写 `bundle_ok` 与理由。
- **状态变体按接戏刚需独立建项**：关键物件或人物在剧情中发生影响连续性的外观翻转（如报价牌数字切换、拆封/破损、湿衣、明显伤势、跨时代/季节换装），独立建状态资产并绑定对应集场。
- **说话角色不借合板（V2.31.0）**：跨 2 个及以上片段说话、或有独立动作戏的具名角色（含兄弟、父子、夫妻），各自单独建人物五视图；群演合板只给无台词背景人群和一次性路人，一次性路人上合板时，正文写明是合板中的哪一位。
- **关键物件建 PR（V2.31.0）**：同一场里被递交、推回、打开或反复操作 ≥2 次的物件（信封、钥匙、钱款、票据等），建独立道具资产，该场“道具：”不得写“无”。
- **主要角色换装矩阵（V2.32.0）**：读源建库时按角色出场跨度和生活场景主动规划成套换装，主角和重要女性角色尤其如此：日常母版、居家/睡衣（凡有卧室夜戏、晨起洗漱、居家夜谈）、正式社交/约会（宴会、婚礼、谈判、约会）、季节外出与特殊状态（大衣雨衣、围裙、病号服、受伤湿身），每套配相应发型和配饰变化；不要让主角一套衣服从白天穿到被窝再穿到宴会。换装状态继承母版同一张脸。
- **人物卡两段写法（V2.32.0）**：三库人物提示词分“必须保留”（身份、年龄骨相与体态、继承母版的脸与发型基准、剧本明示的颜色徽记伤痕，以及分镜动作要用到的可操作结构，如可一把抓住的宽袖口、能掏证件的左内袋）和“造型可创作”（时代与场合、廓形与叠穿、面料、主辅配色、一两处点睛配饰或发型变化，并与同场角色拉开色块与气质）。
- **视觉风格锚点（V2.32.0）**：项目统一前缀只写画幅、媒介、年代质感、镜头与色彩科学、主辅光关系和材质反应，**不写任何人物专属的五官、发色或服装**，以免每段都把某个角色的特征带给全体。
- **规模健康自检（防欠拆审计）**：150 集整剧通常落在角色约 75–100、场景约 70–140、道具约 60–120（合计约 220–350 张；非硬配额，随题材跨度浮动）。若 150 集整剧出现场景 `<60` 张或道具 `<50` 张，必须在阶段 03 完成前执行一次**强制漏拆审计**，逐场核查是否存在多空间硬合并、夜戏硬套日景、或带字/独立手持道具被忽略或捆绑。

本地使用 V2.28.0 的执行链与读取方式。根 references/ 提供现行生产合同，同一内容优先执行 Humanoid 约定及 V2.31.0 自然时长与语速规则。旧版固定第 5 秒切画面和固定样本打包校验只供历史回查；镜长上限与长对话处理以 `pacing_v21.md` V2.31.0 为准（`>10 秒` 0 容忍，长对话片内拆镜）。

### 一键开工与接续

一键调用从本技能的 [启动](#启动读取一次不再逐阶段重复) 进入，在同一个导演项目内依 [阶段索引](references/stage_index_v2_28.md) 执行。正本和工作目录可用后，于本剧工作区运行 `scripts/init_project.py <正本路径> --project-title <项目名> --prepare-source`，以返回的 `project_dir` 作为导演目录。该模式为阶段 01 提供正本路径和项目名，制作参数在用户确认后锁定。续做已有同源导演项目时直接接已有产物。

1. 先实际执行 **01 剧本原子化 → 02 剧作分析与人物表演 Bible**。在导演目录落盘原有的 `script_manifest.json`、`script_atoms.json`、`dramaturgy.json`、主要人物表演 Bible 等阶段产物，并登记阶段状态。按 02 的规则记录尚不能确定且会改变剧情的 `SCRIPT_AMBIGUITY`，附原文出处。
2. 进入 03 前，用剧本生图的 [项目接入](../gpt-image25-asset-workflow/modules/01_project_intake.md) 和 [参考路由](../gpt-image25-asset-workflow/modules/15_reference_router.md) 核对 01/02 产物与已有资产。以导演现有的真源记录和剧作分析为输入，按出处查具体问题。检查权威清单归属、参考对象和用途，以及人物身份或年龄、时代造型、关键道具、空间拓扑、主位和出入口的冲突。能从原文、同剧已确认资产或明确授权解决的直接记录。审美未定时用 [视觉方向规则](../gpt-image25-asset-workflow/modules/03_visual_style_recommender.md) 从现有导演产物拟备选。
3. 导演将仍需裁决的剧本和关键资产冲突、参考疑问、媒介审美及采用权限交给 [一键开工选项](../humanoid-one-click/SKILL.md#开工选项) 集中确认。具体问题附原文集场、对应参考或已采用资产及待裁决点。按本剧依据给出推荐值，调用层在同一次确认展示备选并收取答复。需要等回复时，在工作流记录保存已完成阶段、产物位置和恢复点 03。
4. 收到确认后，在同一工作区用相同正本与导演项目名锁定制作参数。已有匹配的正式配置时直接使用。复用已完成的 01 和 02 文件，有实质影响的答案只更新对应待定项及其依赖，按原顺序接 **03 视觉圣经与场景资产语境**。阶段 01/02 的复用以正本哈希、覆盖范围和阶段规则为依据，媒介、成片画幅或出图选项的锁定不触发全书重读。

## 启动（读取一次，不再逐阶段重复）

用户在对话中输入“调用导演”，即视为明确调用本整本工作流。除非用户当次明确指定其他工作流或输出模板，完成Skill17后必须继续执行Skill18 SoulInk v28只读导出。

启动时只读取以下固定集合，之后各阶段通过`references/stage_index_v2_28.md`按需定位，禁止重复整读：

1. 本文件（SKILL.md）。
2. `references/execution_protocol_v2_28.md`（执行协议：上下文预算、并行规则、失败码处理、计时）。
3. `references/stage_index_v2_28.md`（阶段→文件→小节索引）。
4. `references/current_rules_v2_21_0.md`（规则矩阵，只读一次并常驻）。
5. `references/output_format_v2_21_0.md`（输出契约，只读一次并常驻）。

`references/pacing_v21.md`、`references/md_first_layout_v2_26.md`、`references/wusui_storyboard_baseline_v2_27.md`、`references/character_state_emotion_execution_v2_23_0.md`在各自**首次被涉及的阶段**读取一次，之后视为常驻，不再重读。主SKILL.md顶部不再复述这些文件的条款；任何条款冲突时以 references/ 原文为准。

平台模式直接消费剧本路径、aspect_ratio、model和requested_container_seconds，不发起聊天式确认。缺必需参数或模型/容器冲突时返回结构化错误。画幅只来自当前用户/平台/项目锁；模型未传时为Seedance 2.0；当前平台明确Seedance 2.5时单卡导演容器上限30秒。

## V2.28 执行链（16个必选回合 + 5个条件回合）

以下为V2.28.0唯一生产顺序。箭头内合并的旧阶段必须在同一回合内一次性产出，禁止再把它们当独立回合拆开：

```text
01 剧本原子化与逐字真源
  ↓
02 剧作分析 + 02A 主要人物表演Bible（合并；一次产出 dramaturgy.json 与 Performance Bible）
  ↓
03 视觉圣经 + 04 场景资产语境（合并；一次产出 visual_bible.json 与 asset_context.json）
  ↓
05 自然时长与分段（pacing 唯一依据；temporal_beat_graph.json）
  ↓
[条件] 06 参考拆解（仅用户提供参考时；否则跳过并登记 NONE）
  ↓
07 导演Treatment
  ↓
08 对白表演 + 08X 生理身体力学（合并）
  ↓
09 Blocking + 10 连续状态 + 10B 滚动检查点（合并；一次产出 blocking/continuity/checkpoint）
  ↓
[条件] 13A 动作预演 → 13X-A（仅修仙双Gate ACTIVE时）
  ↓
[条件] 10A 空间坐标锚点（多人物/复杂走位时必需；否则登记 SIMPLE_PRESENCE）
  ↓
[条件] 10C 场景站位参考资产（当次启用站位图且场景复杂时）
  ↓
11 分镜剪辑 + 11X 信息责任 + 12 摄影执行（合并；锁镜后回写 beat graph，只读下游不得改）
  ↓
[条件] 13B 动作绑定 → 13X-B / 13Y（仅动作/VFX片段）
  ↓
14 raw编译（按卡分批并行）→ 机械enforcers → finalizer
  ↓
15/16/17 不再逐阶段整读全文：运行 scripts/run_all_gates_v2_28.py 一次取得结构化失败码清单；
        有失败按执行协议精确回炉；全PASS后 17 签发 PASS+LOCKED（评分报告按16规则从Gate报告机械汇总）
  ↓
18 SoulInk v28 只读导出（build_natural_timeline.py → validate.py → apply_layout_bindings_v2_26.py）
```

条件回合的启用判定、合并回合的内部交接字段，见`references/stage_index_v2_28.md`；任何条件回合被跳过时必须写结构化`SKIPPED(reason)`记录，后续Gate按“未启用”处理，不得误报缺失。

## 核心握手（不变）

- 02→08：先建立人物声音、语气、停顿、微表情、微动作、关系模式和升级触发，再做逐镜表演。
- 03→08：每个具名人物先登记唯一默认状态；只把剧本或已确认资产明确出现的换装/外观变体登记为其他状态。状态资产与情绪分开管理，全部状态以`character_id`关联同一人物Bible。
- 08→14：逐镜表演必须同时保留后台完整方向与直接执行最小提示。对白镜必有`vocal_cue`，可见对白必有`visible_cue`；回话镜把上一句刺激落到眼神、手部、姿态、呼吸或声音节拍后再开口。禁止“按原文语气与当前刺激执行”等空指令。
- 05→08/11/13：`state/temporal_beat_graph.json`必须交付`locked_card_ids`、`minimum_necessary_card_count`、逐个相邻边界的`card_boundary_reasons`和最终卡的`formal_sha256`；08试读/表演证据、13动作预演证据与11锁镜结果必须回写同一图，不在整数秒机械切卡。
- 09→10A：冻结World/Seat/Zone、姿态、朝向、视线、手部、道具、接触与动作phase。
- Scene Asset只确认结构/材质/光线；没有人物站位的空场景图不得写`blocking_confirmation=true`。固定场景锚点出现人物动作、入场或持物即RETURN_UPSTREAM。
- 每个可见走位、姿态变化、道具交接、人物进出与接触变化必须产生事件级delta；群体主语和代词先归约到具体人物/道具。卡尾terminal必须由逐镜delta重放计算，禁止复制预填状态冒充连续。
- 多人物正式卡可启用`first_appearance_landmarks_required=true`机器合同：上游独立生成`first_appearance_expected`，并与`first_appearance_landmarks`按角色/镜号/地标/mode精确相等。
- 08/09/10→11：逐Beat确认audio owner、visual owner、addressed listener和current exchange pair。
- 11→11X→12：镜头先服务信息，再决定焦段、景深、光影和运动；摄影不得改world-space。每个Beat先锁叙事任务、信息主人、镜头唯一价值与保持/切换理由，再选景别、构图、运动和光线。镜长和镜数由完整对白、表演与真实观看切点决定。写入`state/cinematic_decision_state.json`并通过专项合同Gate。
- 05→11还必须为每个同场跨卡边界选择`MATCH_CONTINUE / EDITORIAL_CUT / SCENE_BREAK`；边界保存首尾主体、景别、机位侧、运动phase与canonical hash。存在合法LOW/MEDIUM接口时不得选择HIGH静态硬接。
- 13A→11→13B：动作先有招式/因果/接触/结果，再决定怎么拍；切镜不倒带。
- 14→15：只交raw给机械链；finalized卡才进入只读QA。

## 分镜策略（摘要；唯一依据仍是 references/）

先读`references/wusui_storyboard_baseline_v2_27.md`：场次优先、完整交流/动作单元、净单人对白与动作中景搭配、同侧关系位和有因切镜。样稿分布不是镜长、镜数或片长配额。对白按完整句或自然语意安排；普通对白优先说话人；净单人近景 : 当前对子关系位 = 4 : 1；净单人不得有关系前景；大景只在空间、走位/群体地理、规模揭示或动作/VFX路径需要时使用；每镜包含有来源的摄影机运动或明确固定理由；Prompt执行控制采用`MUST_CONTROL / STRONGLY_CONTROL / INFERABLE / DROP`预算，1–3秒对白只保留一条最关键的声音或可见节拍。

## V2.28 强制后编译链

1. Skill14生成 *.raw.md（按卡分批，见执行协议“并行编译”）。
2. 建立 asset_inventory、current_exchange_pair_ledger、reaction_impact_ledger。
3. 运行已由作者选定的片内对白归属、说话人/大景、4:1、净单人、当前对子与反应覆盖enforcers。
4. 运行 scripts/enforce_compact_shot_format_v2_21_0.py --apply。
5. 运行 scripts/finalize_seedance_prompt.py；多卡优先 scripts/finalize_seedance_prompts_batch_v2_21_0.py。
6. 运行 scripts/run_all_gates_v2_28.py --project <project>：一次完成Prompt预算、静态锚点纯净、动作delta/道具守恒、terminal reducer、跨卡edit-interface、直接执行区语义、人物表演Gate、runtime关键路径、4:1专项、qa_validate与发布契约的全部校验，输出`state/gates_v2_28_report.json`。
7. 读取失败码清单：任何FAIL/RETURN_UPSTREAM按执行协议只回炉最小依赖链并重跑`run_all_gates_v2_28.py`；禁用“凭感觉重写全文”。
8. 正式卡最终化后写入`formal_sha256`；时间戳版（若需要）只由`render_timestamp_shot_prompts_v2_21_1.py`机械编译。
9. 全PASS后，Skill16评分按`references/scoring_rubric.md`从Gate报告与分域证据机械汇总（不再整读全部卡）；Skill17只读评分与失败码签发PASS+LOCKED/NEEDS_REVIEW。
10. Skill17通过后，运行`.agents/skills/18-soulink-v28-export/scripts/build_natural_timeline.py`编译锁定基础MD，运行同目录`validate.py`验收。冻结阶段使用含文字锚点的基础 MD、当次导演和资产设计共同确认的 `base_image_prompt_batch.json` 和已审记录执行交接协议的 freeze/verify。仅在后续制图已授权、站位图已采用时生成 final 绑定视图。

任何raw、缓存、失败报告或未finalize文本不得进入正式ZIP。

## V2.21.1内部正式卡（不变）

完整双区卡保持不变。直接执行区镜头格式只为：

    时长：N秒
    镜头N：正文

禁止任何星号分镜行。每镜使用已核准的正时长，可保留小数秒，精确合计等于片段级整数抽卡时长。直接执行区使用逐镜时长。时间戳视图及主 MD 由正式镜长机械累计生成，不得回写正式卡。

资产只在直接执行区后置绑定。一般对白和Rendered Text零标签；同片内跨镜续说段重申说话人归属，冒号后台词仍逐字零标签。

`站位锁定`以当前相关人物之间的左右、对面、前后等相对位置为主体，只补充定位所需地标；首卡不得机械复制一份同义`开镜状态锚点`。连续卡的开镜锚点必须从上一卡真实terminal唯一序列化成自然完成态。后台保留完整terminal与边界接口，直接执行区禁止H/C slot、`MATCH_CONTINUE / EDITORIAL_CUT / SCENE_BREAK`、canonical hash、`阶段=`、`上卡已毕`等内部术语。资产标签`@[...]`仍合法。

文本门禁通过时只可声明`TEXT_STRUCTURAL_PASS`；没有实际生成视频与首尾帧接缝检查时必须同时声明`MEDIA_CONTINUITY_UNVERIFIED`。

## SoulInk v28最终交付层（不变）

用户主分镜为一份完整UTF-8 Markdown，严格按`.agents/skills/18-soulink-v28-export/references/output-format.md`的单区标准化剧本模板输出。首行为`**【标准化剧本】**`，其后按`第N集`、`N-N`、`场景：`、`人物：`、`道具：`排列；场次级三类权威清单继续保留完整状态资产名。每个视频片段依次写`片段N`、`时长：N秒`、日夜内外和`片段正文：`。正文首部若采用站位图先写`站位参考图是@[完整图名CH]。`；其后按实际使用顺序写`人物自然显示名是@[人物完整状态名CH]。`，再写`场景自然显示名是@[场景完整状态名SC]。`；站位锁定和镜头正文同样使用自然显示名，`@[...]`内部始终保留完整状态资产名。有站位图引用的视图按V2.26.5合同隐藏对应文字站位行，无引用片段保留简洁位置关系；图片是否已生成另记报告。用户可见正文不显示`本卡表演状态链`或`固定场景锚点：`。每镜采用独占一行的`0-7秒：`，下一行写`镜头N：完整提示词`；时间段从0秒连续累计，末段终点必须等于片段总时长。主分镜不嵌入角色、场景、道具基础设定库。生成主分镜后仍从同一份权威资产记录机械派生两份独立Markdown：人物/场景/道具资产生成提示词库，以及人物/场景/道具对应出现集数索引。只有用户明确要求时才另行交付内部卡ZIP、DOCX、PPTX或时间戳派生视图。

## 生成后视频验收回路（不变）

Skill17仍是提示词工作流最后Gate。只有视频实际生成后，才调用`media-review-remediation-loop`，按 SINGLE / VARIANTS / SEQUENCE 检查叙事、表演、身份与连续性、摄影风格、声音与技术质量；无足够视频证据时只能签发`INSUFFICIENT_EVIDENCE + MEDIA_CONTINUITY_UNVERIFIED`。

## 增量执行与计时

使用 scripts/incremental_stage_runner_v2_21_0.py 内容哈希。只有输入、规则或依赖变化的阶段标DIRTY；格式-only变更默认从14重跑。多卡finalizer可并行并缓存，但任何输出缺失、报告非PASS或binding coverage异常时强制重跑。

每个回合结束必须向`state/stage_timings.jsonl`追加一行：`{"stage":"NN","started_at":"...","ended_at":"...","turn_tokens_estimate":N,"status":"PASS|FAIL|SKIPPED","notes":"..."}`。交付说明中附一张阶段耗时表；这是V2.28性能验收的唯一数据来源。

## 默认交付（不变）

按阶段标明待图或绑定完成，用户仅指定阶段时不扩展范围。完整导演阶段默认交付同一文字包里的 `分镜.md`、`三库生图提示词.md`、`资产集数索引.md`。第二份必须依次设置“人物 / 场景 / 道具”三个分区，每个去重资产名称下紧跟一条可直接生图的`提示词：`。第三份按人物/场景/道具反查去重集号并写明“共出现N集”。机器QA、runtime报告、状态账本和内部正式卡保存在项目目录供追溯。用户明确要求整包时，再使用`scripts/package_workflow_v2_21_0.py`打包；未明确要求时不生成DOCX/PPTX。
