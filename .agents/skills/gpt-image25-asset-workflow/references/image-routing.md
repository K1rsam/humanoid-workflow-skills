# 人物、场景与道具的出图路线

V12 开始前按[试样与确认](casting-pilot.md)准备同版批次、配置和制图工作目录。先跑[预算核算](cost-forecast.md)。新剧单人选角在确认前仅执行已登记的试样，普通任务只允许预检。回执按[最终核对](../../humanoid-one-click/references/production-v12.md)与采用文件逐项匹配。


接入已签包先做[文字包验签](text-to-image.md)。独立任务也要保留当前状态与全部父项。沿用开工确认的范围和已采用图，按下表预览缺图。维护、分析和仅文字任务使用离线检查。

| 资产 | 新剧 `image_route=split` | 参考图 |
| --- | --- | --- |
| 人物、群演 CH | OpenAI 官方 Slot 1，`gpt-image-2.5-flare`，1536×864，high | 同龄换装直连同一已审母版，保持本人骨相和比例，按本态衣装重新画领口、袖口和配饰 |
| 无人场景 SC | 即梦 CLI `seedream_5.5`，1.5K，16:9 | 日转夜、天气、反打要用已审空间图，锚定两处地标，保留通路与陈设位置 |
| 道具、系统面板 PR | 同场景，默认不透明纯色底 | 同物的开合或数值变化用原物，保持形制、材质和信息分区 |
| 明确要求的非儿童 PAIR-Q | Grsai Slot 4，`gpt-image-2.5`，auto，1:3 | 以已采用的单人板为参考，竖条与原板另行合成 21:10 |

同一套通道服务仿真人 `live_action`、`2d`、`3d`。媒介由 `asset_medium` 决定，成片竖横比和基础图横版分别核对。换装只用同一个人的已采用母版，附加服装参考去掉他人脸。不同年龄、易容或同名异人分别核对 `story_character_id`、`identity_id`、`age`、`age_stage`，用 `originalName` 补查遗漏。群像成员需要独立识别时另建单人图。

## 选路与授权

开工单给出缺项范围、固定路线、实际参考用途和已知的计费方式。确认后沿用本轮选择。明确的单项指令优先于项目配置。`image_route` 可以是 `split`、具体路线名，或按类的对象，例如 `{"CH":"openai-2","SC":"seedream","PR":"native"}`。旧 `A` 表示全原生，旧 `B` 表示人物原生、场道即梦。`DEFERRED` 表示尚未确定，在制图接续时根据用户选择传 `--route split` 或指定通道。无法解析的旧配置先核实。独立线稿沿用[站位图专用流程](layout_image_production.md)。

- `openai-1`、`openai-2`、`openai-3` 分别使用 `OPENAI_API_KEY`、`OPENAI_API_KEY_2`、`OPENAI_API_KEY_3` 或本机对应加密槽位。`grsai` 仅使用 `GRSAI_API_KEY` 或已登记为 Grsai 的第 4 槽。兼容原有 `CODEX_IMAGE_API_HOME/credentials`。令牌只在请求时取用，项目文件只记槽号和公开任务标识。
- 正常人物路线返回 `QUOTA_EXHAUSTED_USER_CHOICE_REQUIRED` 时，暂停该官方槽位的后续提交，保留已完成资产。一次列出三个选择，等用户选定。① **推荐即梦 2.5 Pro**，`--route dreamina-pro`，模型 `jm_image_model_lib_s`，1K、high，支持母图。② **更换官方密钥**，用选定的 `--route openai-2` 等；原槽补充额度或更换密钥后加 `--resume-after-quota`。③ **第三方 Grsai 4K**，`--route grsai`，默认 `gpt-image-2.5-flare`、3840×2160、high。切换后写入本次工作记录，按选择只继续未完成项。
- 延续旧 Grsai 规格时按已选 `image_settings.grsai_model` 和 `grsai_size` 设置，支持 `gpt-image-2.5`、`gpt-image-2.5-flare`、`gpt-image-2.6-flare` 及 16:9、2048×1152、3840×2160。重新选型前沿用本项目已确认的档位。
- `native` 返回 `native_required` 和实际 `imagegenArgs`，交宿主原生工具执行并核验真实回执。用户只选原生时保持原路线。给原生工具传 `referenced_image_paths`，没有参考时省略该参数。
- 即梦 5.5、2.5 Pro 和 Q 条在参考审计时的单图报价分别为 4、6 和 600 积分，属于各自平台的历史记录。当前执行以当次报价和结算为准，按实际受理的任务 ID 去重，分别呈现积分、官方 token 用量与可核实扣款。计费口径见[即梦批量规则](../../humanoid-one-click/references/dreamina-batch.md)。

## 预检、执行与续查

用装有 Pillow 的 Python。Windows 上优先检测 Codex 随附解释器，其他机器用已验证的 Python。从同一份完整队列挑选单个逻辑键。默认读队列同目录的 `project_config.json`。独立制图可以传 `--medium 2d` 等。工作区与已签文字包分开，所有本剧任务共用同一个 `--work-dir`。

```powershell
$imagePython = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
if (-not (Test-Path -LiteralPath $imagePython)) { $imagePython = 'python' }
& $imagePython -B -c "from PIL import Image"
$images = Join-Path $skillsRoot 'gpt-image25-asset-workflow/scripts'
$batch = Join-Path $package 'state/base_image_prompt_batch.json'
$runImage = Join-Path $images 'route_image.py'
$jobDir = Join-Path $work 'image-production'
$baseArgs = @($batch, '--key', '茶室夜景SC', '--work-dir', $jobDir, '--manifest', $manifest, '--canvas-id', $canvasId)
& $imagePython -B -X utf8 $runImage @baseArgs
```

用实际队列键替换样例。独立首张母图若尚无清单可省略 `--manifest`，官方 API 无需画布。`dry_run` 显示选路、模式、参考图及哈希、最终提示词；不联网、无计费。`reuse_review` 给出已采用文件，先看图对本次镜头，仍合适就复用。仅在确需定向返修时递增 `--revision 2` 等。按 `reference_assets` 登记的外部图片逐个用 `--reference` 传入，核对实际授权、用途和 SHA-256。缺母图、错身份、循环依赖、引用旁路必须先修上游。不要截短完整队列来消除依赖。

确认本次生成及参考上传在授权范围内后才使用 `--execute`。即梦的 `--credit-ceiling` 是本次已授权的单张上限，不能从报价自动推导用户授权。收到 `approval_required` 后沿原任务补入用户批准的额度。官方、Grsai 不传即梦积分参数。

```powershell
& $imagePython -B -X utf8 $runImage @baseArgs --execute --credit-ceiling $approvedLimit
```

每项先记录任务身份，支持并行处理相互独立的键。官方有图自动调用 `/images/edits`，Grsai 传入原图字节，即梦按画布和哈希复用上传、建立资源节点、用 `--mode i2i --ref node:…` 及提示词占位符绑定，复核草稿和报价再提交。母版批准后才排变体。衍生任务达到 10 张先跑 2–3 张，检查回执与同人横排，再扩大批次。

- `pending` 或 `resumable=true` 沿用原命令、原版本和原目录续查。即梦按提交身份或资源 ID 恢复，Grsai 已受理任务只查原 ID。`unknown` 且缺少可续查 ID、`review_required` 或文件与回执冲突时，保留现场，核清是否受理与已落盘原图后再决定。遇到限流、凭据或权限错误分别处理，不能据此换供应商。
- `completed` 表示候选已落盘。出现 `SIZE_OR_ALPHA_REVIEW_REQUIRED` 时先解决尺寸或透明问题。核对 `pixels` 与实际图片，再登记正式采用。`jobs/` 存当前状态，`history/` 按请求保留结果，`candidates/` 存候选，`receipts/` 保存已完成的普通制图回执，`q-receipts/` 单列 Q 条。工作记录留在工作区。
- 衍生图逐批与最终发布前执行下方核对。全量回执齐备时另加 `--require-all-derived-receipts`。用旧图接续时保留原始审图和复用证据。缺回执的历史用图按原签发版本核实，禁止编造本轮生成记录。

```powershell
& $imagePython -B -X utf8 "$images/check_base_image_prompts.py" $batch --verify-receipts "$jobDir/receipts" --manifest $manifest
```

## 画面与像素验收

- 人物按年龄体态、脸眼、发型轮廓、肤质气质、服装工艺区别主配角。保持原五视板。左一、左二按锁骨裁切，左三背身与右侧头像保留头顶净空。单侧配件看人物自身左右。衣装换了要查旧领口和袖口残留，连续戏保留原服装。老年人要有符合年龄的脸、颈手和姿态。
- 场景满幅、单机位、无人。日景装饰光源服从原剧情。单件道具按镜头用途自然展示一至两态，独立交接的物件分开。数量有剧情作用时按原数实审。`画内原文｜` 只列须清晰读出的字、日期、金额和单位，其他细字用不成字的纹理。放大逐字核实。
- 系统面板建议 `sub_type=system-panel`，写明本剧的边框材质、主题图形和读数分区。例如航海剧用贝母边框、潮汐纹与船锚顶冠，上栏显示潮位，底栏显示剩余时间。2D 按线色块表达，3D 按材质与体积表达，仿真人按剧内屏幕或光学显示的质感表达。默认高反差不透明纯色底。画面是否纯净、字是否准确仍要看原图。
- 仅用户明确要求后期叠层时填写 `--transparency-purpose` 或 `image_settings.panel_transparency_purpose`，在采用清单对应项填写 `background_mode=rgba` 和 `transparency_purpose`。普通图用 `image_pixel_review.py inspect 输入.png`，透明面板加 `--allow-rgba-panels`。需清理时用 `clean 原件.png 工作副本.png --allow-rgba-panels --clean-exterior-haze`，仅处理从边界连通的低透明雾和零透明残色，复查后另行采用。全不透明冗余通道可用普通 `clean` 转 RGB 副本。
- 非儿童 Q 条在用户明确要求并允许第三方参考用途时，选已审 CH 键加 `--pair-q`。该通道无额度时，按用户已选备用路线用 `--pair-q --route openai-1` 的 low 档。实审竖条后用 `image_pixel_review.py q-pair 母版.png 竖条.png 合板.png --non-child`。合板保留母版原像素，竖条按需要等比缩小。另交合板，常规三库继续使用 16:9 正式板。
