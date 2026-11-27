---
name: ai-director-workflow
description: 当用户输入“调用导演”时必须使用此整本工作流。一键处理完整中文或双语短剧剧本，保留逐字真源、Natural Runtime、表演、站位、空间道具连续、镜头决策、动作/VFX、跨卡接口和全部QA，再以只读SoulInk v28层交付单区标准化剧本主分镜与两份独立资产Markdown。
metadata:
  version: 2.26.5
  status: production
---

2026-11-02站位图生产与图片命名更新：站位图以横屏为主，按30张生成并发组织队列，全部生成完成后全量复查；人物模型、服装、场景用错或人物穿模均须返修并复查。所有资产图片名称禁止英语后缀，标准文件扩展名保留；正文CH/SC/PR/SE类型标记仅用于引用映射，不进入图片名称。实际生产及工具并发限制见`references/md_first_layout_v2_26.md`，不自动启动生图。

V2.26.5展示规则见技能包根`references/md_first_layout_v2_26.md`的“清单名称与站位引用”：场次清单分别加`角色-`、`场景-`、`道具-`；`人物：`中所有名称禁止CH/SC/PR/SE类型后缀，保留`角色-`前缀及完整状态名；每张站位图只列一次`角色-图名`，正文只写`站位参考图是@[图名CH]。`。有站位引用的片段不输出`站位锁定`，无图只写人物位置关系；生产状态只进报告/交付说明，不在主MD插HTML注释。此条优先于下文基础MD模板。

V2.28接入：本阶段规则不变；只读取`references/stage_index_v2_28.md`中“本阶段”条目列出的文件，不再整读pacing/md_first_layout原文（其首次涉及阶段读取一次后作为常驻）。


时长/分片/镜长唯一依据：`references/pacing_v21.md`（V2.27.0全文有效，见stage_index“通用契约”）。本行不再复述。

2026-11-05最终确认：分镜组织与主MD格式回退到《五岁兽语奶包_第一季_最终提示词_节奏修订.md》基准。按完整表达、动作任务、信息到达及反应选择镜头与切点；同一人自然连说的短句可同镜，不按标点一律拆镜，不强制第5秒或其他固定秒数切画面。每镜明确拍谁/拍什么、景别与必要动作；原声连续、台词逐字保留。保留5.2—5.8字/秒、约500字/60秒目标、每片不超过30秒、原场次边界；片段总时长只允许整数秒，片内镜头切点可保留小数秒。详见技能包根`references/wusui_storyboard_baseline_v2_27.md`。

2026-11-03免站位图规则：单人或双人的一场完整戏在30秒内结束时，直接改用文字站位锁定，不生成站位图；在对应片段写`站位锁定：第N集｜人物位置关系。`，N取真实集数。站位需求记NONE、layout_id=null，不填待生成，不列站位图CH引用；长戏拆出的30秒小段不适用。具体判定见`references/md_first_layout_v2_26.md`。

2026-11-05分段更新：原剧本场次边界默认保留，即使相邻两场合计不到30秒也不一律合并。同场内合并无独立落点的人为碎片；真实信息、情绪、行动任务落点可保留片界并写具体理由。换图、普通走位或机位变化本身不强拆。详见`references/pacing_v21.md`。


# AI Director Orchestrator V2.26.5

## 光影与画面质感替换

光影与画面质感只执行技能包根`references/lighting_material_v21.md`：旧光影/DI/质感词串停用，新规则替换其内容，原模板字段与格式保持。03定质感，12定逐镜受光，14编入原前缀和镜头正文，18只读保留；不恢复二代完整流程或站位图制作。

## 启动

用户在对话中输入“调用导演”，即视为明确调用本整本工作流。除非用户当次明确指定其他工作流或输出模板，完成Skill17后必须继续执行Skill18 SoulInk v28只读导出，不回退到旧版卡片作为用户主交付。

先完整读取项目根 references/current_rules_v2_21_0.md 与 references/output_format_v2_21_0.md。平台模式直接消费剧本路径、aspect_ratio、model和requested_container_seconds，不发起聊天式确认。缺必需参数或模型/容器冲突时返回结构化错误。

人物站位同时必须读取技能包根`references/character_relative_station_rules.md`：优先写谁在谁左侧、右侧、对面、身前或身后，左右使用固定参照方向；开镜阵型与后续走位分开，移动后更新并继承实际终态。换机位不换实际位置，站位变化不自动拆段；必要的导演位置设计在09锁定，14/18不得临时补造。

画幅只来自当前用户/平台/项目锁。模型未传时为Seedance 2.0；当前平台明确Seedance 2.5时单卡导演容器上限30秒。容器是上限，不是填满目标。

## 输入与真源

- 剧本为最高真源：事件、逐字对白、说话人和顺序不得改变。
- 场景图只拥有结构/材质；人物图只拥有身份/外观；参考视频只迁移可验证的方法。
- 可选场景资产、参考图/视频、失败样例不得阻塞纯剧本模式。

## 强制顺序

01 screenplay atomizer
02 dramaturgy
02A major-character performance bible
03 visual bible
04 scene assets
05 natural runtime and segmentation
06 reference target
07 treatment
08/08X dialogue performance and visible physiology
09/10/10B blocking and rolling continuity
13A action previs（仅动作）；13X-A（仅修仙双Gate ACTIVE）
10A spatial canonical anchor；10C（仅复杂场景）
11 storyboard/editing；11X information responsibility
12 cinematography
13B action binding；13X-B（仅ACTIVE）
14 raw prompt compile and deterministic enforcers
mandatory finalizer
15 integrity QA
16 scoring
17 final calibration LAST
18 SoulInk v28 deterministic export（只读交付层）

不得跳过15/16让17凭感觉放行。Skill17仍是创作与质量裁决的最后Gate，只路由，不直接重写已通过内容。Skill18只能从已通过的正式卡、资产清单和状态账本编译最终视图，不得改台词、事件、顺序或镜头决策。

## 核心握手

- 02→02A→08：先建立人物声音、语气、停顿、微表情、微动作、关系模式和升级触发，再做逐镜表演。
- 05→08/11/13：`state/temporal_beat_graph.json`必须交付`locked_card_ids`、`minimum_necessary_card_count`、逐个相邻边界的`card_boundary_reasons`和最终卡的`formal_sha256`；08试读/表演证据、13动作预演证据与11锁镜结果必须回写同一图，不在整数秒机械切卡。
- 09/10→10A：冻结World/Seat/Zone、姿态、朝向、视线、手部、道具、接触与动作phase。
- 10A/10B→10C：复杂场景先文字Canonical和按需图卡，文字MD允许实图PENDING；绑定完成阶段再核CONFIRMED证据，按V2.26合同执行。
- Scene Asset只确认结构/材质/光线；没有人物站位的空场景图不得写`blocking_confirmation=true`。固定场景锚点出现人物动作、入场或持物即RETURN_UPSTREAM。
- 每个可见走位、姿态变化、道具交接、人物进出与接触变化必须产生事件级delta；群体主语和代词先归约到具体人物/道具。卡尾terminal必须由逐镜delta重放计算，禁止复制预填状态冒充连续。
- 多人物正式卡可启用`first_appearance_landmarks_required=true`机器合同：上游独立生成`first_appearance_expected`，并与`first_appearance_landmarks`按角色/镜号/地标/mode精确相等；每个首次出镜或同镜位置delta人物必须以`STATION / SHOT_LOCAL / ENTRY_PATH`之一锁定，防止少报人物自证通过。
- 08/09/10→11：逐Beat确认audio owner、visual owner、addressed listener和current exchange pair。
- 11→11X→12：镜头先服务信息，再决定焦段、景深、光影和运动；摄影不得改world-space。
- 11还必须读取`references/cinematic_decision_layer_v2_21_1.md`：每个Beat先锁叙事任务、信息主人、镜头唯一价值与保持/切换理由，再选景别、构图、运动和光线。镜长和镜数由完整对白、表演与真实观看切点决定，允许一镜完成完整任务，不按3秒或固定镜数拆镜。写入`state/cinematic_decision_state.json`并通过专项合同Gate。
- 05→11还必须为每个同场跨卡边界选择`MATCH_CONTINUE / EDITORIAL_CUT / SCENE_BREAK`；边界保存首尾主体、景别、机位侧、运动phase与canonical hash。存在合法LOW/MEDIUM接口时不得选择HIGH静态硬接。
- 13A→11→13B：动作先有招式/因果/接触/结果，再决定怎么拍；切镜不倒带。
- 14→15：只交raw给机械链；finalized卡才进入只读QA。

## 当前分镜策略

先读`references/wusui_storyboard_baseline_v2_27.md`：采用场次优先、完整交流/动作单元、净单人对白与动作中景搭配、同侧关系位和有因切镜。样稿分布不是镜长、镜数或片长配额；不得搬入样稿较慢语速和原集时长。

- 对白按完整句或自然语意安排，必要时单镜超过3秒；完整原声按真实画面切点在同一片内连续，切听者时原说话人继续，不能跨独立片段拆半句。
- 羞辱、威胁、维护、揭露、权力变化、边界侵犯或直接动作的反应仍由戏剧冲击决定，并可与相关原声同期。
- 普通对白优先说话人；净单人近景 : 当前对子关系位 = 4 : 1。
- 净单人不得有关系前景；关系位只有当前对子的一位虚焦肩背、两人命名视线轴和同侧机位。
- 大景只在空间、走位/群体地理、规模揭示或动作/VFX路径需要时使用。
- 每镜包含有来源的摄影机运动或明确固定理由；光影与质感按v21替换合同，区分环境光与条件成立的女频主角造型光。
- Prompt执行控制采用`MUST_CONTROL / STRONGLY_CONTROL / INFERABLE / DROP`预算；人物Bible只编译当前刺激可见的1–2项，不把未来剧情弧、重复摄影术语或完整禁词表逐镜复制。
- 真人对白紧凑档默认按镜头时长限制正文负载；超预算必须有结构化例外理由，不能由“更专业”或“信息完整”自动豁免。

## 强制后编译链

1. Skill14生成 *.raw.md。
2. 建立 asset_inventory、current_exchange_pair_ledger、reaction_impact_ledger。
3. 运行已由作者选定的片内对白归属、说话人/大景、4:1、净单人、当前对子与反应覆盖enforcers。
4. 运行 scripts/enforce_compact_shot_format_v2_21_0.py --apply。
5. 运行 scripts/finalize_seedance_prompt.py；多卡优先 scripts/finalize_seedance_prompts_batch_v2_21_0.py。
6. 运行Prompt预算、静态锚点纯净、动作delta/道具守恒、terminal reducer、跨卡edit-interface与直接执行区语义Gate。
7. 正式卡最终化后写入`formal_sha256`，运行`runtime_critical_path_gate.py --project <project> --report <project>/state/runtime_feasibility_report.json`；报告必须绑定图、Gate和全部正式卡哈希。
8. 若项目需要时间戳版，运行`render_timestamp_shot_prompts_v2_21_1.py`从正式卡机械编译独立视图；不得改正式卡时长或正文。
9. 运行镜头决策合同、当前4:1专项QA、`qa_validate.py`与发布契约Gate；`release_manifest.json`必须列入阶段图和runtime报告。
10. 每卡exit=0、`tag_syntax_coverage=1.0`；实体资产另以`resolved_asset_coverage`和平台asset_id/真实文件证据计量，再运行Skill15/16/17。
11. Skill17通过后，运行`.agents/skills/18-soulink-v28-export/scripts/build_natural_timeline.py`编译整本SoulInk v28 Markdown，再运行同目录`validate.py`；任一验收失败都不得交付。

任何raw、缓存、失败报告或未finalize文本不得进入正式ZIP。

## V2.21.1内部正式卡

完整双区卡保持不变。直接执行区镜头格式只为：

    时长：N秒
    镜头N：正文

禁止任何星号分镜行。逐镜正整数时长合计等于卡级抽卡时长；禁止时间码和正文重复标总时长。

若用户需要时间轴版本，时间码只进入`timestamp_views/`与`10_时间戳分镜提示词_整本.md`，由正式逐镜时长累加生成。它是派生展示层，不是新的时长真源，也不得回写正式 Seedance 直接执行区。

资产只在直接执行区后置绑定。一般对白和Rendered Text零标签；同片内跨镜续说段重申说话人归属，冒号后台词仍逐字零标签。

`站位锁定`以当前相关人物之间的左右、对面、前后等相对位置为主体，只补充定位所需地标；朝向、姿态、持物和接触保留在后台及对应镜头；首卡不得机械复制一份同义`开镜状态锚点`。连续卡的开镜锚点必须从上一卡真实terminal唯一序列化成自然完成态。后台保留完整terminal与边界接口，直接执行区禁止H/C slot、`MATCH_CONTINUE / EDITORIAL_CUT / SCENE_BREAK`、canonical hash、`阶段=`、`上卡已毕`等内部术语。资产标签`@[...]`仍合法。

文本门禁通过时只可声明`TEXT_STRUCTURAL_PASS`。没有实际生成视频与首尾帧接缝检查时必须同时声明`MEDIA_CONTINUITY_UNVERIFIED`，不得用综合100分暗示成片连续性已验证。

## SoulInk v28最终交付层

用户主分镜为一份完整UTF-8 Markdown，严格按`.agents/skills/18-soulink-v28-export/references/output-format.md`的单区标准化剧本合同输出：首行`**【标准化剧本】**`，恢复场景/人物/道具、片段编号、日夜内外与`片段正文：`外层字段，但不内嵌三类基础设定库。每个`片段正文：`后按实际使用顺序逐行写人物CH绑定，再写本场SC绑定；每条绑定以一个中文句号`。`收尾，然后进入前缀、站位与镜头。最终可见正文不显示`本卡表演状态链`或`固定场景锚点：`，后台记录与Gate继续保留。该视图保留全部集、场、镜头、逐字对白和资产状态；删除内部定位码、后期字幕指令和无对象套话，并用自然时长、最少片段、结构化站位继承和紧凑中文镜头提示词生成最终正文。此项只改排版，不反向改写上游内容规则；人物/场景/道具资产提示词库和集数索引继续作为两份独立Markdown交付。只有用户明确要求时才另行交付内部卡ZIP、DOCX、PPTX或时间戳派生视图。

## 生成后视频验收回路

Skill17仍是提示词工作流最后 Gate。只有视频实际生成后，才调用`media-review-remediation-loop`，按 SINGLE / VARIANTS / SEQUENCE 检查叙事、表演、身份与连续性、摄影风格、声音与技术质量。问题必须绑定时间码/帧证据并给出最小修复与验收项；无足够视频证据时只能签发`INSUFFICIENT_EVIDENCE + MEDIA_CONTINUITY_UNVERIFIED`。报告未通过不得把文本状态升级为媒体通过。

## 增量执行

使用 scripts/incremental_stage_runner_v2_21_0.py 内容哈希。只有输入、规则或依赖变化的阶段标DIRTY；格式-only变更默认从14重跑。多卡finalizer可并行并缓存，但任何输出缺失、报告非PASS或binding coverage异常时强制重跑。

## 默认交付

主交付为一份完整SoulInk v28 `.md`；机器QA、runtime报告、状态账本和内部正式卡保存在项目目录供追溯。用户明确要求整包时，再使用`scripts/package_workflow_v2_21_0.py`打包；未明确要求时不生成DOCX/PPTX。

## V2.26导出接力

先以Skill18构建并验证基础MD，再运行根`scripts/apply_layout_bindings_v2_26.py`生成并复核pending/final视图，具体参数与规则见根`references/md_first_layout_v2_26.md`。不将图片变化用于片界，不把待图视图作为已绑定实图交付。
