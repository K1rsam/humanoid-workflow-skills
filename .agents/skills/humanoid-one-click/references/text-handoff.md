# 导演文字包与生图接续

全流程和仅文字采用同一个冻结点。开工先按导演 01/02 读稿、集中确认媒介/审美/用途、画幅、模型、站位与交付范围。全流程沿用当次已选出图路线，纯文字可以保留 `DEFERRED`。只有后续实际启动图片阶段时才依据当次授权采用具体路线。

## 冻结

`$h` 指向选中套件的 `humanoid-one-click/scripts/text_handoff.py`。导演完成全范围逐字、镜头、跨集接戏与独审返修后执行：

```powershell
python -X utf8 $h freeze --source $original --storyboard $lockedMD --batch $batch --registry $assetContext --config $directorConfig --choices $choices --review $review --output $textPack
```

- `--source` 是已确认的原剧本，包只登记文件名与 SHA-256。分镜、资产和独审记录均须覆盖开工选定范围。已有素材使用逻辑标识、参考用途和内容哈希。需要指定实图时，通过共享素材库的哈希定位或随素材单独交接。把外部参考登记为 `reference_assets`，其中每项包含 `id/sha256/purpose`，各队列行可引用相应 id。生图端核实照片哈希再使用。三份文字均可在接收机阅读。
- `--storyboard` 是完整的定稿基础分镜 MD，字节原样冻结。新稿按最终规范在场级清单写类别前缀，片段正文使用无类别前缀的 `@[完整名称CH/SC/PR]`。由队列和实际逐集引用同步生成另外两份 MD。母版仅作图像依赖且未出镜时，索引明确区分其用途。
- `--cast-coverage` 可指定导演按原稿制作的角色出镜记录，默认读取 `--config` 同目录的 `cast_coverage.json`。用正本、镜号和当前状态逐个核对可见者，兼顾听者、沉默配角、照片或屏内需要辨认的脸。对原稿里只被提及的人、纯画外声、无法辨认的背景人群登记实际用途。验证失败时按定位修正原稿解读、分镜或三库，并重签受影响的独审。冻结后记录随 `state/` 携带，离线接收可重验。
- `--config` 接导演 `state/project_config.json`。`--choices` 接小型开工选项 JSON，从已确认选项取值，含 `asset_medium`、`aesthetic_direction`、`reference_purpose`（无外部参考亦可填明）、`asset_aspect_ratio`、`episodes`（如 `[1,2,3]` 或 `"1-3"`）、`image_route`、`image_aesthetic_profile`、`reuse_scope` 和用得到的 `reference_assets/image_settings`。均已写入导演配置时可省略 choices。精致年代偶像填 `period_idol`，其他已定审美填 `project`。模型、成片画幅、站位与上限遵从原配置。
- `--batch` 接实际提交批次 JSON 数组。每项必有 `reference/prompt`。新队列用完整逻辑键数组 `depends_on` 标明身份母版、空间母版等依赖，独立资产填 `[]`。旧队列可配 `--registry state/asset_context.json`，其中 `assets[].reference_tag/asset_id/parent_asset_id` 提供同一映射。脚本会读取配置或批次旁的 `asset_context.json`，按同一个 `reference_tag` 合并年龄、身份与造型决定。若有已审角色 `prompt`，必须与实际送模文字一致。每行可保留 `asset_kind/board_layout/state_reason/bundle_ok/bundle_reason/design_constraints/review_focus` 等制图信息。补齐种子母版后再冻结。成稿与实际画面不符时回导演局修受影响稿件并重锁对应独审。
- 人物每个状态写原文允许的 `age` 或 `age_stage`，包括跨年、童年回忆和未写明年龄的情况。保留 `identity_id` 与 `story_character_id`。同人同龄且经导演核准的换装可沿用母版身份与体态决定；若年龄仅见于母版，须用 `same_age_as` 指向已登记的本人同龄母版。同一剧情人物经过多年可另立脸的身份。只作图像依赖的另一人物不能传递这些字段。
- 导演给明确选定的角色状态写 `figure_profile=adult_glamour_female` 和 `figure_profile_reason`，实际送模衣装及体态对应当次审美；其余走 `general`。同一个人有多个出镜造型时，每个状态登记 `wardrobe_occasion` 及可在实际提示词中找到的 `wardrobe_signature`。不同场合确需穿同一套，由导演写有剧情依据的 `wardrobe_continuity_reason`；年龄、身份、劳动或落难情境仍优先。
- 冻结或离线接收指出缺项、冲突或 `issues` 后，执行者按资产键交回导演 03，在该角色状态记录与实际批次里同步局修，重新执行 18、冻结与接收复检。已签包按下文旧包散列更换。只有 `PASS` 的同版批次进入制图；无需为这种已授权返修再次询问用户。
- 每个 `--review` 是已完成独审的结果，字段 `status: "PASS"`、`source_sha256`、`storyboard_sha256`、覆盖同一批角色证据的 `cast_sha256`、完整集号数组 `episodes` 和未解决硬伤 `findings: []`。单份覆盖全稿时使用实际文件 SHA-256。分批独审按每个审阅批次重复传入 `--review`，由 `python -X utf8 $h scope-hash $lockedMD 6-10 --cast-coverage $cast` 计算本批正文和人物证据摘要。独审先从原稿查漏，复核哪些人确实出镜和哪些只在声音、台词中出现，再将这两个值记入回执。修复后只重审受影响批次/接缝再签摘要。既有 review.json 的源、稿、集数、硬伤修闭证据由导演核准后映射到这些字段；计算摘要本身不构成审阅。制作台账保留完整审阅记录。
- `TEXT_ANCHOR` 用文字站位。已选 `MD_FIRST_DEMAND_BASED` 时加 `--layout-plan $textPlan`，采用现有导演布局计划字段：各 `layouts[]` 用 `PENDING`、真实开镜线稿 `prompt` 和 `depends_on`（本集实际基础键）。所有片段无需图时可用零张的按需决定。冻结包不绑定任何真实站位文件。
- 成功回执提供包清单 SHA-256。包中只有三份 MD、`handoff.json` 和供生图接收的 `state/`。完整包整体移动，三份 MD 可单独供人阅读。相同输入重复冻结可复用。局修后重新冻结到同一 `--output`，追加 `--replace-sha256 <当前包回执的散列>`。脚本验证原包与新包后切换；已知上一版在提交后回收，中断重试自动恢复。图片阶段在自己的检查点记录实际消费的包哈希，修订到达时只失效变化项及其依赖。

### 独审已渲染的对白镜

批次独审实际读取正本和与交接相同的分镜。用导演 `scripts/humanoid_prompt_quality.py <分镜MD> --cap <已锁秒数> --direction-details` 获取逐镜错词与按场候选。精确重音词写错时先修订并重跑。遇到指向一个话题的指令，读本句语意；连续近景或相同语气集中的场次，读前后动作、谁得到新信息、这次切镜能否让观众看到变化。修去多余切点后按实际成稿重新取候选。

对成稿中仍有根据的候选，在原批次独审 JSON 增加 `direction_review` 列表。每项的 `ids` 为已读的候选 ID，`witness` 选其中一个代表，`excerpt` 摘该候选镜头正文中能定位动作或原话的短语（至少四个字，可略资产标签），`reason` 说明保留此处机位、反应或声调对观众的作用。可同场同类合记。例如独审发现反问前必须让观众看到接收者先收起手中的凭据，就摘实稿里那句动作，说明为何在这个节拍留出反应。无待定项时省略该列表。冻结会核对候选范围、镜文、批次和审核摘要。样例词、通用合格评语和自动填签均不能代替这一步。

## 接收与回执

V4 复用同一份 `state/cast_coverage.json` 保存[源动作到镜头的用图](../../ai-director-workflow/references/source-actions.md#从源动作核对当镜用图)。新冻结和旧稿返修按原剧本核验实际动作、场头、镜内绑定与集数，再用同批独审摘要签发。V3 包按旧回执验读，核验输出标注该版未记录这项检查。

V2 文字包包含三份可读 MD，人物核对资料保存在包内的 `state/cast_coverage.json`。V1 包的旧回执仍可用于有据替换原包及事务恢复。接续旧包制图时从正本补查人物，运行 `freeze` 并用原回执的 `--replace-sha256` 原位升级，有效的已审图按身份和哈希复用。

```powershell
python -X utf8 $h verify $textPack --expect-sha256 $receiptHash
```

有冻结回执时传入散列，可辨别完整包被意外替换。只收到目录时可省略 `--expect-sha256` 做内部一致性校验。含单人人物的旧 V2 包需由来源项目的原稿、角色登记和已审出镜记录重新冻结，旧包回执可用作精确替换依据。新版包在接收端对冻结队列再执行一次与制作端相同的角色检查。成功读 `handoff.json` 的 `state=TEXT_READY`、`image_status=PENDING`；校验失败按错误项修复包，再发起受影响的生成。包未包含原剧本或图片也可从三库和影像选项接续。独立调用时携带完整包；若只有历史三份 MD，从原定稿/开工选项/提示词与真实独审记录重建本包，缺失上游证据准确记录。已通过的质量结论绑定冻结的文件字节，换包不能直接沿用旧回执。

1. 相对包根读取 `state/project_config.json` 和 `state/base_image_prompt_batch.json`。队列保证先父后子，`episodes` 是分镜里确实使用的集数，`required_for_episodes` 还包括下游对母版的需求。资产 ID、目标文件名、提示词散列和依赖均可核对。分镜/提示词通过是文字结论。
2. 工作区单独维护真实候选、任务 ID、有效母版路径及实审记录，合格则登记采用。仅在当次启用站位时，将 `state/layout_plan.json` 复制为工作区**可写计划**，等基础图合格再消费去重的线稿提示词，补入已核验图像与审核证据。图、平台导入、成片各自验收。
3. 全部实际引用的图片通过后，最后导出沿用包内 `分镜.md` 及 `state/project_config.json`，并传入工作区实际的已审 manifest 与按需布局计划。纯文字完成以三份 MD 为成果；全流程最后仍交正式 MD 和扁平的引用图片目录。
