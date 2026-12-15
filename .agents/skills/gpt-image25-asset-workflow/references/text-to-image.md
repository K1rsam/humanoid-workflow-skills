# 签收导演文字包，制作现行引用图

接收端先选本项目盘并读[跨盘缓存与收尾](../../humanoid-one-click/references/cache-storage.md)。登记生产器真正使用的目录、已批准图、仍被读取的历史版本及其回执，复用实际可读且哈希相符的参考。已确认冻结的历史原图作只读输入。新候选、采用与交付分别写入，保证以后补一张图时仍能按旧名读到同一版内容。

### 冻结前的资产预审

导演排好镜头、三库及母版后，在原工作区运行以下只读预览。已有包的批次位于 `state/base_image_prompt_batch.json` 时，省略其余参数即可读取同包文件。原工作区若另有导演资产登记，可加 `--registry <登记JSON>`。

```powershell
python -X utf8 "$skillsRoot/gpt-image25-asset-workflow/scripts/check_base_image_prompts.py" --asset-plan "$batch" --storyboard "$storyboard" --project-config "$config" --cast "$cast"
```

`direct_le1` 统计正文绑定（含片段声明）涉及至多一集的队列条目，`shot_bound_le1` 单看镜头正文带键的集数，`required_le1` 连同下游依赖统计。均包含零集。镜头带键数是排查线索，只有人工读原稿和实镜才能确认是否真的出镜。母版保护、跨场绑定与关键递接显示在 `protected`，`reuse_candidates` 提供本场 SC 或可对照的 PR，备选图需另验归属、场合、材质与动作。对单集关键物、跨场道具和有辨认责任的小人物保留所需独立引用。通用器物先按实际用途比对，灶边陈设可核本场 SC 是否已写有并能拍清同物。明确取物特写、计数读屏、跌落捡回、被碰歪后扶正等镜头优先保护该物。镜中另一个物件的动作单独归属。即使没有列为候选，导演仍应依据全剧实际决定可复用的资产。

V12 另查 [源动作与制图取舍](../../ai-director-workflow/references/source-actions.md)。`prop_economy` 逐物列出动作、坐标和承接建议。单镜且无图像依赖的普通物件可以随镜描述、并入已有 CH 或 SC、核对后复用。预览建议不直接修改队列。保留的 `prop_necessity` 观察即使没有现成备选也需逐件签收，在真实镜文证据旁说明必须独立呈现的细节。拟合并的物件先同步动作台账、场头、镜文、图像依赖及队列，再重新预览。

开篇实际出镜、明确主角、跨集频现或跨人套用原因为重点选角复核信号。导演确定的主角应在本人 `role_tier` 登记，源稿明确注明主角时可引用该行。旧登记缺少主创决定时保留当前身份，按镜内实际出场复核，单列 `recurring_focus`。`source_examples` 提供指向本人的年龄陈述，`role_examples` 单列本人身份或职业原句。结合确切年龄、原文明示的阶段和当次造型写依据；原话讨论客人或问别人的年龄不能填到本人年龄栏。原文确实不详可保留 `unknown` 并写清造型依据。按已确认的审美复审；只为导演锁定的合适成年角色采用专属体态。同一身份多套衣服共用一次判断。

修改在冻结前完成；保留的候选写入独审 `asset_plan_review`。填该项的 `ids`、代表项 `witness`、实际 `excerpt`、具体 `reason`。选角逐身份引实际送模的可见细节，说明为何该人物在此场合采用这款衣装、发型或面貌。三位及以上重点人物共用同一批次理由时先改导演的造型登记；若三位不同人物的独审意见共用同一句，逐人重核。多镜器皿或固定件在同场、同备选时可共审。文字阶段的 `actual_generations` 与 `actual_credits` 均为空。出图阶段从既有任务回执核新生成、重试及实际积分，从采用记录核复用和最终合格图，分别报数。预览与观察沿同一工作区和现有回执，无需另存正式版。

### 接图时核对出镜人物

包内 `state/cast_coverage.json` 记录独审后的角色身份、出镜片段和镜号。由同一故事角色 ID 连接生图清单的 `characters[].story_character_id`。从片段、镜号及对应 CH 键找到队列中的 `asset_id` 与图名，再登记或复用这张图的真实采用记录。同一人多个称呼共享身份；按服装、年龄和阶段选择其本人对应母版。独立行动的小配角用单人板；签收为固定组合的合板按实图从左到右排列 `assets[].bindings`，与人物的“左起第几人”逐位核对。只有声音、只被提及和无须辨认的环境人群按导演登记使用。无需为它们推算角色图总数。

建好本机采用清单后，在出图前和交付前分别执行下列检查；最终导出也复用同一身份核验。

```powershell
python -X utf8 "$skillsRoot/gpt-image25-asset-workflow/scripts/validate_records.py" --manifest "$manifest" --text-package "$package" --before-generation
python -X utf8 "$skillsRoot/gpt-image25-asset-workflow/scripts/validate_records.py" --manifest "$manifest" --text-package "$package" --receipts "$runReceipts"
```

第一次可用 queued 角色记录锁定制图范围，第二次要求出镜人物逐一对应 approved/exported 的实图和审图证据。若外机包缺少逐镜身份、旧清单把独立角色塞进群像，或正文实际出镜者在队列中失踪，依[角色漏项补齐规则](../modules/05_asset_inventory.md)定点补正、重签文字包。补图后核对所有使用这一角色的片段，已实审的其他资产沿用。

### 制作与交付

1. 从本次选定的 Skill 根目录执行 `python -X utf8 "$skillsRoot/humanoid-one-click/scripts/text_handoff.py" verify "$package"`。包可在另一台电脑、不同盘符或带中文空格的目录。核验返回成功才按 [文字交接协议](../../humanoid-one-click/references/text-handoff.md) 接收。读取包内 `handoff.json`、三份 MD、`state/project_config.json` 及 `state/base_image_prompt_batch.json`。开工明确只要文字时结束；之后用户明确“接这个包生图”即可从此处开始，同一套已锁风格与参数继续。读取[统一出图路线](image-routing.md)。`DEFERRED` 包先预览，本次确定获准的路线后才执行。
2. 机器队列的 `reference`、`filename`、`asset_id`、`episodes` 和直接 `depends_on` 共同决定接收对象。逐项登记当前项目和采用图。外机的绝对路径仅作线索，新机从实际可访问的文件核对 SHA-256、身份和母版关系。需要依赖的子项等真正的父图验收后才提交；父图若只供派生，在最终引用目录仅放 MD 真正使用的图。若传来旧版三份 MD，先走共享协议的 freeze 补齐事实与映射并 verify；若独立只做单资产则按原有项目接入执行。
3. 优先复用。保存本轮采用所依据的资产 ID、提示词哈希、实际父图哈希、适用审美、实图路径和审图记录。已有采用图及证据一致、且满足本次镜头可见事实时直接复用。同名图、旧版图或记录不全时先核图，仍相符就补录，无需重画。仅台词或片段时码变动时对照用途，图像条件相同即可沿用。父图替换后查实际依赖它的变体；无关角色、空间和道具继续沿用。重复启动先按原任务 ID 查询已提交项，结果未知保存原回执，独立项继续。
4. 用已选审美检查实际提交的批次：默认遵循旧版 V2.1.6 人物审美与剧本真源，使用 `check_base_image_prompts.py <批次JSON> --aesthetic-profile project`（脚本现已默认 `project`）；保留五视版式、敏感标志、道具拆分等技术检查，写实人物保留真实年龄感、自然骨相、职业晒痕、粗布/工装等应有质感。仅当用户当次明确指定精致年代偶像风时才传 `--aesthetic-profile period_idol`。默认板使用三库锁定的静态状态与本剧物件构造。阶段内按已选路线实际出图、实审和定向返修，积分以可核回执随交付报告。
5. **让资产能演出这一镜。** 读图前先看索引中的具体使用镜头，把关键操作记入现有质检项的观察。人物若必须从左内袋取出信，核对其本人左侧是否有可开合的口袋；反打改变画面左右，角色自身左右仍由同一件衣服决定。独立传递、分别验读的道具分开绑定，确认数量、封口、把手、票种和文字面能入镜。只在揭晓时才打开的盒子要分清当前开合状态；镜外声音、路过的普通物件沿用导演登记。群演合板按图上左至右辨人，特写或分别接递物品者如无法稳定指认，回到其对应文字资产和出现镜头修正，重签受影响的包。
6. 同场景的日、暮、夜或反打状态沿直接父图核对两处剧情可见的固定参照，如门口与窗、柜台与通道。检查同一人物能否依已写方向进出，灯源与窗外时辰是否成立。对 9:16 成片，用竖构图观察该镜的脸、关键手势、道具读数和受话人能否注意到；审看的是镜头取景可能性，基础图仍交完整横版。孤立的站位图和剧情剧照仅在用户本次有对应要求时生成。已启用站位时，读包内独立计划，拷贝**文字计划**到工作区补实际路径、哈希与实审记录，按起始时刻/遮脸线稿规则制作。
7. 缺陷与修正记录定位到具体资产、镜头和可见部位。缺必需配件、门窗错位、老大与老二混淆时优先修图，再联调所用片段。涉及原剧事实、说者、台词或片界则由导演定点复核；锁包有改动重新冻结和验签。分镜、三库和索引不因新机改变资产名。
8. **直接对实图清单审阅。** 首轮可用现有 `build_review_sheets.py sheets <asset_manifest.json> <工作区当前审图目录>`、`build_review_sheets.py cast-faces <asset_manifest.json> <同目录> --leads 姓名` 及 **`build_review_sheets.py identity-rows <asset_manifest.json> <同目录> --batch "$package/state/base_image_prompt_batch.json"`** 从 V2 清单的实际采用路径构图（`identity-rows` 专门把每个多状态角色的 `[★母版 → 各套换装]` 脸部与全身排在同一行，一眼拦截换装变脸与体型漂移）。命令也支持原扁平图片目录；报告中的真实红色疑点、明确人数群像（核实人数不增不减）以及可读道具均打开原图，金额逐字符核对。待采用候选先就地查看；清单模式仅纳入 approved/exported，并核对图名与文件哈希。返修复用未变页面，使用同一目录和台账。输出目录与图片目录分开。按 MD 引用与角色/场景/道具逐一对照，所有必需图及适用检查通过后，运行套件只读绑定核验，再按[最终交付](../../humanoid-one-click/references/final-delivery.md)发布 MD 和扁平图片目录（纯母版由 `export_delivery.py` 自动保留在工作区，不混入最终 `引用图片/`）。
9. 本次任务返回前执行[存储收尾](../../humanoid-one-click/references/cache-storage.md#每次任务返回前)，独立制图、已完部分的交接和中断也写记录。验读原位置、采用和交付 PNG，核对真实解码、尺寸、内容哈希及实际文件身份。重试沿原回执恢复，返修只写新候选，并验证历史名仍能读取旧字节。跨盘空间汇总注明实际分配量，尚未回收的项目保留路径、原因和续做点。

## 实际送模稿与同人换装

人物造型遵循旧版 V2.1.6 [人物审美](character_aesthetics.md)与[服装引擎](../modules/08_costume_engine.md)：严格以剧本年龄、身份、职业、时代与经济条件为准，保留真实体态与真实衣料质感，不默认套用 `adult_glamour_female` 或偶像剧提档改写；单人同龄换装采用单跳星型依赖直连本人已审根母版，通过 `images/edits` 或原像素锁脸确保零变脸、清除母版旧领口/旧袖口残留。

由 [route_image.py](../scripts/route_image.py) 自动核对实际发送的参数。手工接入原生工具或其他执行器时，用发送给工具的那批参数运行以下检查。参数批次每行用导演键 `key` 与实际参数 `imagegenArgs`；其中 `prompt` 为实际发送的全文。原生工具将已有文件列入 `referenced_image_paths`；API 编辑的 `image` 为将要上传的本机文件路径列表。相对路径从该参数批次所在目录解析。确认后沿用刚核过的文件和参数；单父图时传含正脸、转侧脸与身体正侧视的完整采用母版。多父图必须全部实传，通道容量不足先处理该项的路线或依赖。实际换装在原生工具中也应提交已知本地文件路径，便于核对其来源。

```powershell
python -X utf8 scripts/check_base_image_prompts.py <导演完整队列JSON> --aesthetic-profile project --submissions <本次待调用的参数JSON> --manifest <本机采用清单JSON> --normalize-out <规范化送模JSON>
python -X utf8 scripts/check_base_image_prompts.py <导演完整队列JSON> --verify-receipts <执行回执JSON或目录> --manifest <本机采用清单JSON>
```

先核本人根母版（五视图版式、无头裁切、左三留顶、真实年龄与骨相、不撞脸），获准后再单跳派生必要换装。换装与本人根母版并排核对同脸与新衣落点，避免把上一套旧领口、旧衣色带入新图。批次校验检查实际文本、用图路径及哈希；实际审美、年代真实感与换装一致性必须打开实图并看。
