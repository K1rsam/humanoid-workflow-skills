# 导演文字包与生图接续

全流程和仅文字采用同一个冻结点。开工先按导演 01/02 读稿、集中确认媒介/审美/用途、画幅、模型、站位与交付范围。全流程沿用当次已选出图路线，纯文字可以保留 `DEFERRED`。只有后续实际启动图片阶段时才依据当次授权采用具体路线。

## 新旧文字包的色彩核对

V2.6.1 新签 V12 自动记录 `color_policy=name-prompt/v1` 和 `checks.color_name_prompt=PASS`。A/B 方案都执行检查。两项必须同时存在且值有效，不用手填。缺两项的历史签发包按原合同验签，如有颜色冲突会在 `legacy_color_audit.warnings` 返回资产名、行号、原因及适用的试样编号。验签通过仅确认历史文件可核对。

实际送模、采用和正式导出仍检查颜色冲突。按原签发套件续做在途项目。转入新版时先保留原包和实图，在新工作副本核实原文、主体颜色和画面排除项，修正受影响的设计与引用，复审并重新冻结，再核对新回执。不要直接修改已签文件。

## 冻结

`$h` 指向选中套件的 `humanoid-one-click/scripts/text_handoff.py`。导演完成全范围逐字、镜头、跨集接戏与独审返修后执行：

```powershell
python -X utf8 $h freeze --source $original --storyboard $lockedMD --batch $batch --registry $assetContext --config $directorConfig --choices $choices --review $review --output $textPack
```

- `--source` 是已确认的原剧本，V8 起登记原文件名、SHA-256 以及确认范围内按原稿物理顺序提取的集、场编号与行号（DOCX 为段落位置）。分镜、资产和独审记录均须覆盖开工选定范围。已有素材使用逻辑标识、参考用途和内容哈希。需要指定实图时，通过共享素材库的哈希定位或随素材单独交接。把外部参考登记为 `reference_assets`，其中每项包含 `id/sha256/purpose`，各队列行可引用相应 id。生图端核实照片哈希再使用。三份文字均可在接收机阅读。
- `--storyboard` 是完整的定稿基础分镜 MD，字节原样冻结。新稿按最终规范在场级清单写类别前缀，片段正文使用无类别前缀的 `@[完整名称CH/SC/PR]`。由队列和实际逐集引用同步生成另外两份 MD。母版仅作图像依赖且未出镜时，索引明确区分其用途。
- `--cast-coverage` 可指定导演按原稿制作的角色出镜记录，默认读取 `--config` 同目录的 `cast_coverage.json`。用正本、镜号和当前状态逐个核对可见者，兼顾听者、沉默配角、照片或屏内需要辨认的脸。对原稿里只被提及的人、纯画外声、无法辨认的背景人群登记实际用途。验证失败时按定位修正原稿解读、分镜或三库，并重签受影响的独审。冻结后记录随 `state/` 携带，离线接收可重验。
- `--config` 接导演 `state/project_config.json`。`--choices` 接小型开工选项 JSON，从已确认选项取值，含 `asset_medium`、`aesthetic_direction`、`reference_purpose`（无外部参考亦可填明）、`asset_aspect_ratio`、`episodes`（如 `[1,2,3]` 或 `"1-3"`）、`image_route`、`image_aesthetic_profile`、`reuse_scope` 和用得到的 `reference_assets/image_settings`。均已写入导演配置时可省略 choices。精致年代偶像填 `period_idol`，其他已定审美填 `project`。模型、成片画幅、站位与上限遵从原配置。
- `--batch` 接实际提交批次 JSON 数组。每项必有 `reference/prompt`。新队列用完整逻辑键数组 `depends_on` 标明身份母版、空间母版等依赖，独立资产填 `[]`。旧队列可配 `--registry state/asset_context.json`，其中 `assets[].reference_tag/asset_id/parent_asset_id` 提供同一映射。脚本会读取配置或批次旁的 `asset_context.json`，按同一个 `reference_tag` 合并年龄、身份与造型决定。三类资产的已审 `prompt` 原样保留。发送前只追加当前媒介和技术约束，记录实际正文哈希。每行可保留 `asset_kind/board_layout/state_reason/bundle_ok/bundle_reason/design_constraints/review_focus` 等制图信息。补齐种子母版后再冻结。成稿与实际画面不符时回导演局修受影响稿件并重锁对应独审。
- 人物每个状态写原文允许的 `age` 或 `age_stage`，包括跨年、童年回忆和未写明年龄的情况。保留 `identity_id` 与 `story_character_id`。同人同龄且经导演核准的换装可沿用母版身份与体态决定；若年龄仅见于母版，须用 `same_age_as` 指向已登记的本人同龄母版。同一剧情人物经过多年可另立脸的身份。只作图像依赖的另一人物不能传递这些字段。
- 导演给明确选定的角色状态写 `figure_profile=adult_glamour_female` 和 `figure_profile_reason`，实际送模衣装及体态对应当次审美；其余走 `general`。同一个人有多个出镜造型时，每个状态登记 `wardrobe_occasion` 及可在实际提示词中找到的 `wardrobe_signature`。不同场合确需穿同一套，由导演写有剧情依据的 `wardrobe_continuity_reason`；年龄、身份、劳动或落难情境仍优先。
- 冻结或离线接收指出缺项、冲突或 `issues` 后，执行者按资产键交回导演 03，在该角色状态记录与实际批次里同步局修，重新执行 18、冻结与接收复检。已签包按下文旧包散列更换。只有 `PASS` 的同版批次进入制图；无需为这种已授权返修再次询问用户。
- 每个 `--review` 是已完成独审的结果，字段 `status: "PASS"`、`source_sha256`、`storyboard_sha256`、覆盖同一批角色证据的 `cast_sha256`、完整集号数组 `episodes` 和未解决硬伤 `findings: []`。单份覆盖全稿时使用实际文件 SHA-256。分批独审按每个审阅批次重复传入 `--review`，由 `python -X utf8 $h scope-hash $lockedMD 6-10 --cast-coverage $cast` 计算本批正文和人物证据摘要。独审逐集单读成片正文，再回正本复核哪些人确实出镜和哪些只在声音、台词中出现，将这两个值记入回执。修复后只重审受影响批次/接缝再签摘要。既有 review.json 的源、稿、集数、硬伤修闭证据由导演核准后映射到这些字段；计算摘要本身不构成审阅。制作台账保留完整审阅记录。
- `TEXT_ANCHOR` 用文字站位。已选 `MD_FIRST_DEMAND_BASED` 时加 `--layout-plan $textPlan`，采用现有导演布局计划字段：各 `layouts[]` 用 `PENDING`、真实开镜线稿 `prompt` 和 `depends_on`（本集实际基础键）。所有片段无需图时可用零张的按需决定。冻结包不绑定任何真实站位文件。
- 成功回执提供包清单 SHA-256。包中只有三份 MD、`handoff.json` 和供生图接收的 `state/`。完整包整体移动，三份 MD 可单独供人阅读。相同输入重复冻结可复用。局修后重新冻结到同一 `--output`，追加 `--replace-sha256 <当前包回执的散列>`。脚本验证原包与新包后切换；已知上一版在提交后回收，中断重试自动恢复。图片阶段在自己的检查点记录实际消费的包哈希，修订到达时只失效变化项及其依赖。

### 逐镜独审与定向返修

V12 在同一批 `review.json` 中保留实际派工标识，新增 `episode_reviews` 逐集签收。使用[逐集单读与展开](../../ai-director-workflow/references/text_batch_evidence.md)得到逐集摘要和待填行，填写后并入原批回执。下例只展示新增部分，摘要由程序提供。

```json
{
  "participants": {"author": "job-17", "finisher": "job-17", "reviewer": "job-31"},
  "episode_reviews": [{
    "episode": 2,
    "body_sha256": "<本集实际正文和引用依赖摘要>",
    "first_read": "第一次敲门时阿宁仍握着钥匙，第二声才拔出来。",
    "issues": [],
    "cut_evidence": {
      "scene": "2-1", "occurrence": 1, "segment": 2, "shot": 3, "source_line": 47,
      "source_quote": "门外第二声敲响，阿宁才拔出钥匙。",
      "shot_quote": "第二声敲门落下，阿宁才将钥匙拔出来",
      "judgment": "第二声落下时钥匙还在锁孔里，观众能听出是哪一声让阿宁收手。"
    }
  }]
}
```

同一执行者全剧沿用同一派工标识。主创负责连续集段、整编和定点返修，独审必须由本轮未担任主创的实际执行者完成。换岗分批签收。只有自检时保留 `status=SELF_REVIEW`，交主控派独审。程序核对身份冲突与版本，主控核实真实分工和读稿先后。

独审先逐集读各片的实际正文及所用图，写清第一眼看到的动作、听到的声响或存疑之处。再核正本、上文和首末镜。每集择一个涉及剧情的切点，原文摘句用源索引行号，镜文摘句可略去资产标签。原场号在同集多次出现时，`occurrence` 按物理出现次序从 1 起算。修过的问题逐条在 `issues` 保留 `id/finding/fix/resolution`，分别记录编号、原问题、原作者的修改和独审的复核意见。无问题时填空数组。局修改稿只重读受影响的集、依赖和接缝，整批换签当前摘要。

签发时核对正本摘句，离线接收重放成片正文、逐集摘要与原文指纹，有 `--original` 时重查源行。V9–V11 已签回执仍按原有批级 `cut_evidence` 验证。V12 导出时须保持前缀、站位、声画、镜序、时窗和引用不变，按冻结的方案投影已审站位图与规范格式。

展开后再看检查报告。传入完整定稿，按本批集数取所负责的候选。跨场前缀和整剧演法的发生频率在全稿上计算。 分集报告显示代表镜属于本批的待签组。跨集前缀组由代表镜所在批读该组涉及地点；跨批改动改变组编号时，再签受影响的代表项。

```powershell
python -X utf8 $quality $lockedMD --review-details --episodes 6-10
```

`$quality` 为导演的 `scripts/humanoid_prompt_quality.py`。明确写出的重读词与本轮原话冲突，直接改当镜。对照正本或连续画面读出的实证缺陷也要返修，复跑后签新的摘要。额外样式可用 `--direction-details` 或 `--shot-evidence-details` 分看对白与时空。在不带参数的总报告中，`mechanical_status` 反映硬错；有待独审的候选时顶层 `status` 为 `REVIEW_REQUIRED`，`independent_review.by_code` 汇总需签收组数。退出码 0 表示机械检查通过。独审保留数以文字包回执为准。没有根据的候选可以保留，普通短答按情境处理。

当独审决定保留，沿用原批次 JSON 的 `direction_review`。每项填 `ids`、其中一个 `witness`、`excerpt` 和 `reason`，对白镜组在同场同类且共享依据时可合记。时空、交接、同期声、声量冲突、动作挤占说话时间、连续长对白和背脸读表情等候选，按报告的每个镜或镜对签收。集中出现的同场模板可按报告的代表镜复看全组。摘句落在报告给出的原文 `cue` 上，可以只摘其中的关键字，也可以带上紧邻的动作。`witness` 的集、场、片段、镜头锁定摘句所在镜；报告列出的其余组员只供还原上下文。摘当镜实际演法、关键动作或确切原话，需要时一个字也成立。遇到一镜多人说话，话题类候选应摘所标记那轮对白或演法。理由用一句话回答命中原因：

| 复审对象 | 读稿时回答的问题 |
|---|---|
| 演法落点、连续模板近景或快切 | 哪个字让谁听清或听不清，或者这次切镜让观众多看到了哪个反应？ |
| 亚秒答话或前置动作 | 台词实际从哪一拍开始，切走时能否说完，声音能否自然延续？ |
| 跨场复用前缀 | 不同时辰或内外环境中，哪处镜文说明观众听到或看到的现场变化？ |
| 时空辨认 | 哪个光源、陈设或空间细节让观众认出这个地点或时刻？ |
| 站位与动作承接 | 谁相对哪个固定物件站在哪里，还是哪一步动作带到了新位置？ |
| 同期声 | 哪个声源在什么动作或台词处响起或停下？剧情需要静默时，说明此处如何听出这次停顿。 |

例如标记镜写“我要报警”时，先从原场核对说给谁、谁在场以及前后动作。感叹号本身不能确定声量；若无证据支持特定的听众范围，改当镜演法。独审记录实际依据，禁止为既有模板补造旁听者或私语动机。没有待签候选时可省略列表。

## 接收与回执

新冻结和重新签发使用 [V12](production-v12.md)，补齐逐集首读、全组造型、首批 A/B 和单镜道具必要性证据。在 V10 的身份核对、逐批独审和声画检查上，保留 `originalName`、`sub_type` 和直接依赖，复核同名异人、漏挂和错挂的母版、引用旁路、循环及场道送模冲突。已签发 V4–V11 按原版本验读。实际生成时按[当前出图规则](../../gpt-image25-asset-workflow/references/image-routing.md)核验参考。V8 起保留签发时的源场序核验。冻结时脚本直接读取 `--source`，将原稿编号与分镜中实际出现的场头依次核对。原稿未标场号的集只核分镜编号结构，回执的 `source_scene_order.unnumbered_episodes` 列出这些集。转场、回忆切回、同场增加片段或使用多个场景资产，都沿用来源场号。每场可列多个场景键。修改场序时先核正本，再局修分镜、镜号依赖及独审记录。

跨机接收用原回执 `verify $textPack --expect-sha256 $receiptSha`，脚本用包内冻结的原稿场序复核。V4–V7 按原合同验收并显示 `source_scene_order=NOT_RECORDED_UNDER_V8`。已有正本时可追加 `--original $original` 对任一版本实核，匹配原哈希后比对具体场序。V7 保留重点选角及送模检查。V6 保留当时的选角和送模检查，按原回执接收。V5 沿其签发时的对白、时空和资产候选及签收规则复验，收到原散列可继续制图。V6 的额外观察在回执的 `extended_review` 标为 `VERIFIED_UNDER_V6`，旧版显示 `NOT_RECORDED_UNDER_V6`。成功回执的 `shot_review` 分列本次成稿的候选组数 `candidate_groups`、人工已签保留数 `signed_retained`、未决组数 `open_groups` 和规则直接确认的硬错数 `observed_hard_errors`。这一组数只描述本次成稿与已签记录；不能据此推算全剧创作质量或累计返修数量。既有 V4 包按签发版本复核，回执显示 `shot_review=NOT_RECORDED_UNDER_V5`。正在用旧回执制图的项目可继续；确需改编已签文字时，凭原包散列审核后按当前版签发。

V4 复用同一份 `state/cast_coverage.json` 保存[源动作到镜头的用图](../../ai-director-workflow/references/source-actions.md#从源动作核对当镜用图)。新冻结和旧稿返修按原剧本核验实际动作、场头、镜内绑定与集数，再用同批独审摘要签发。V3 包按旧回执验读，核验输出标注该版未记录这项检查。

V2 文字包包含三份可读 MD，人物核对资料保存在包内的 `state/cast_coverage.json`。旧包缺少出镜或设计证据时，使用 `verify $textPack --inspect-legacy` 只读核对指纹及仍可验证的记录。回执若为 `LEGACY_CAST_UNVERIFIED` 或 `LEGACY_DESIGN_UNVERIFIED` 仅供回查。V1 包的旧回执仍可用于有据替换原包及事务恢复。接续旧包制图时从正本补查人物，运行 `freeze` 并用原回执的 `--replace-sha256` 原位升级，有效的已审图按身份和哈希复用。

```powershell
python -X utf8 $h verify $textPack --expect-sha256 $receiptHash
```

有冻结回执时传入散列，可辨别完整包被意外替换。只收到目录时可省略 `--expect-sha256` 做内部一致性校验。含单人人物的旧 V2 包需由来源项目的原稿、角色登记和已审出镜记录重新冻结，旧包回执可用作精确替换依据。新版包在接收端对冻结队列再执行一次与制作端相同的角色检查。成功读 `handoff.json` 的 `state=TEXT_READY`、`image_status=PENDING`；校验失败按错误项修复包，再发起受影响的生成。包未包含原剧本或图片也可从三库和影像选项接续。独立调用时携带完整包；若只有历史三份 MD，从原定稿/开工选项/提示词与真实独审记录重建本包，缺失上游证据准确记录。已通过的质量结论绑定冻结的文件字节，换包不能直接沿用旧回执。

1. 相对包根读取 `state/project_config.json` 和 `state/base_image_prompt_batch.json`。队列保证先父后子，`episodes` 是分镜里确实使用的集数，`required_for_episodes` 还包括下游对母版的需求。资产 ID、目标文件名、提示词散列和依赖均可核对。分镜/提示词通过是文字结论。
2. 工作区单独维护真实候选、任务 ID、有效母版路径及实审记录，合格则登记采用。仅在当次启用站位时，将 `state/layout_plan.json` 复制为工作区**可写计划**，等基础图合格再消费去重的线稿提示词，补入已核验图像与审核证据。图、平台导入、成片各自验收。
3. 全部实际引用的图片通过后，最后导出沿用包内 `分镜.md` 及 `state/project_config.json`，并传入工作区实际的已审 manifest 与按需布局计划。纯文字完成以三份 MD 为成果；全流程最后仍交正式 MD 和扁平的引用图片目录。


已核实异地人物直接闯入本镜、交接结果互相冲突或声源与动作矛盾时，先改镜文、绑定和前后接戏，再重算候选。能从当前画面、相邻镜或正本明确支持的回忆切入解释时，把该处证据写进保留理由。

## 导演资产取舍与接续

整编完成分镜、人物登记和三库批次后，独审运行 `text_handoff.py asset-plan`，传入与冻结相同的 `--storyboard --batch --config --source`，有独立的 `--choices --registry --cast-coverage` 时一并传入。用返回的镜文与资产键核实道具是否能随已有场景实现，以及重点演员的年龄、身份和首次亮相设计。需调整时先在导演登记、实际提示词与镜文中改正，重新生成候选。

对决定保留的候选，把 JSON 数组写在配置旁的 `asset_plan_review.json` 或随 `freeze --asset-review` 指定文件。每条记录提供 `ids`、代表项 `witness`、从该项摘取的 `excerpt` 和针对这次取舍的 `reason`。无候选时可省略文件。V6 的 `verify` 从随包的分镜、队列、人物登记和已选审美重算。项目内保存签收，制图只读最终文字包、对应的资产与实图采用记录。

## 生活写实与年代偶像风的逐人选角

对新仿真人项目，02 在既有集中预审中列出首集实际出现的年轻女性、全部女主及导演指定的其他重点女性，说明哪位角色适合高挑修长、胸型自然丰满并按当时潮流打扮，哪位因年龄或剧情需要保留自然造型。03 把已定人选对到本范围实际的母版和各套同龄换装。两种审美都保留本人的年龄、职业、生活条件与具体身形；服装的当时新意由剪裁、面料、色块或配件兑现。其他媒介走现有合同。

把 `featured_casting` 写入导演配置或已确认开工 choices，由冻结器带进同版 `state/project_config.json`。同一人物的不同年龄线可分行。下面的林雯为虚构演示；`source_line` 必须对应本人在本项目 `cast_coverage.json` 原文登记的真实行号。

```json
{"featured_casting":{"decisions":[{"references":["林雯上班装CH","林雯赴宴装CH"],"figure_profile":"adult_glamour_female","age_origin":"casting","source_line":18,"reason":"在柜台工作时用收省短外衣和挺括斜纹布，赴宴改窄驳领套装；演出年龄选为26–30岁。"}]}}
```

- `age_origin=script` 用角色本人的原作年龄。`casting` 在故事角色已明确成年的基础上记录预审选择的演出年龄或范围，同人换装按该决定在每个 CH 的 `age` 写入确认值。源行没有直接年龄用语时，仅在开工确有明确角色成年设定后可补 `adult_role_confirmation`，如“原剧预审明确林雯这个角色已成年”。认定的是故事角色在本时间线的年龄；不确定就选自然造型。演员年龄、恋爱线及职业不能替角色确认成年。
- 对进入本次预审、因本人剧情需要保留自然体态的重点女性，登记 `references`、`figure_profile=general` 和具体理由。首集所有可辨认人物照常在导演台账与 CH 提示词设计；明确未成年的自然造型等可省略成年专项名单，在本人的队列保留适龄造型。全范围确无适用人选时，使用 `decisions=[]` 并写 `empty_reason`。导演承担该判断，沿用一次预审和已获授权，在开工时确认该项，制图首批另集中选样一次。
- 预审清单与实际 CH 逐状态对账。**从 V2.4.0 起，不仅 `adult_glamour_female`，全剧所有同人同龄多状态角色（含 `general` 与男配）均须在 `depends_on` 追到唯一共同的锁脸母版 CH（推荐星型单跳直连母版），且纯母版 `story_character_id` 在 `freeze` 阶段即与 `cast_coverage.identities` 强一致对账**。已选身份的每个同龄换装具备可执行的正侧身形与该场的完整衣装提示词。冻结与接收两端均复核这份清单；直接接收已签 V4–V10 旧包时按原回执离线兼容验读。
- 需要评估全剧或分季区间的精确总时长、`<5s` 片段、180–250 分钟季终候选集及本季实际所需生图资产数（含传递父图闭包与可延后到下一季的资产数）时，运行：
  `python -X utf8 $h scope-plan $textPackOrMD --episodes 1-138`
