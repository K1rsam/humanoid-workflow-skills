# Humanoid V2.6.1 制作与验收

本页供一键、导演与生图三个入口共用。新项目使用 V12。旧包按原签发版本读取，已开工的旧项目保留原来三件套的完整副本和任务目录。切勿用新规则批量改写历史文件。

## 1 · 先决定观众要看清什么

导演读完正本，选两位核心人物及重要配角、对手，**默认遵循旧版 V2.1.6 [人物审美：影视选角感＋商业短剧精致度](../../gpt-image25-asset-workflow/references/character_aesthetics.md) 与剧本真源优先原则（`image_aesthetic_profile=project`）**，按真实年龄、自然骨相、职业与经济条件完成造型设计（不再默认偶像化、磨皮或强推 `adult_glamour_female` 曲线公式）。摄影、选角吸引力与身体状态分别判断。

- 先并排看同场人物。遮去姓名、发饰和服装信息，正脸、斜侧仍须有各自的神态与轮廓。再缩小看肩颈、衣长、裤裙比例和鞋型，检查演员在远景里能否区分。
- 工作服、家常服和正式亮相要体现不同功能。冷天看衣层、袖口和鞋裤衔接，夏装看薄边、细褶和垂感。旧衣按受力位置与穿用情境表现。妆发要与年龄、季节和动作相符。
- 先保留本人的五官与骨相，再列这次必须变化的具体特征。身体、伤病、梳妆、季节和剧情指定颜色优先。短暂表情或一镜弄湿的发丝随镜写。视觉变化需要延续时才考虑新图。
- 仿真人保留皮肤的中间调、发丝与衣料质感。3D 按形体、发束、表面粗糙度和轮廓受光设计。2D 用线形、留白和色块层次。参考图按[实图指南](../../gpt-image25-asset-workflow/references/character-aesthetic-library/guide.md)实际打开，观察用和入模用分开登记。

导演 03 根据[动作与用图](../../ai-director-workflow/references/source-actions.md)与[三库视觉锚点必要性、共用与名实一致规范](asset-economy-and-sharing.md)分配镜头与建库。不按集数定机械配额，一切按“是否需要固定视觉锚点”取舍：人物保留实质换装与持续体态/年龄衍生，砍掉瞬态湿衣/披衣/散发/同款不同地名假换装及单段龙套五视图、通用群演合板跨集复用；场景先锁标准地点名防分裂、微角落归母景、单段过场路景走通用景；道具将单片段普通拿放/餐食随镜、穿戴并入 CH、固定陈设并入 SC、日常高频工具去前缀共用，仅读字/物证/形态翻转/面板建专属 PR；严守名实色彩一致（正常红灯笼/红棉袄等必须如实画红，只禁政治敏感徽记）。不要删动作。整编后复查近景是否升级、上游母图是否仍有下游依赖，核对场头、引用、三库与索引。

## 2 · 签发与接收

1. 依照[逐集派工](../../ai-director-workflow/references/episode_dispatch.md)和[先单读再复核](../../ai-director-workflow/references/text_batch_evidence.md)作业。先看实际片段及当时可用的图，后核正本、邻镜和程序提示。每位作者负责连续集段及返修。凡本路已有 3 集待审，先清积压。
2. 在配置中登记 `handoff_version=12`。按[首批选样](../../gpt-image25-asset-workflow/references/casting-pilot.md)准备 A/B 和相关换装。测试单人状态数较少的片段时只用实际需要的样图。纯空景、道具及纯群演任务无需单人选样。新剧独立生图也使用同版配置。
3. 运行[文字冻结与接收](text-handoff.md)中的 `asset-plan`。读 `prop_economy` 的汇总和逐项证据，结合实际镜头完成必要性复核。拟合并的项先修导演登记和正文，重算受影响集。保留项按程序返回的 ID 填入实质理由。
4. 用 `freeze` 签发。文字包包含初始队列、完整备选及依赖。其 `PLAN_VERIFIED_NOT_APPROVAL` 状态只表示计划已校验。文字模式到此结束。收到新制图委托后以同一份清单摘要执行 `verify`。修改设计须先修源稿、复审受影响集再重新签发，保留上一版快照。

## 3 · 制图与验收

下例从项目根目录运行。将路径换成本次任务的实际目录。脚本使用本机 Python，审图需要 Pillow。

~~~powershell
$skillsRoot = ".agents/skills"
$one = "$skillsRoot/humanoid-one-click/scripts"
$images = "$skillsRoot/gpt-image25-asset-workflow/scripts"
$batch = "$textPack/state/base_image_prompt_batch.json"
$jobDir = "$workspace/image-production"
$manifest = "$workspace/state/asset_manifest.json"
python -B -X utf8 "$one/text_handoff.py" verify $textPack --expect-sha256 $receiptSha
python -B -X utf8 "$images/cost_forecast.py" $batch --work-dir $jobDir
~~~

- 先报[制图预算](../../gpt-image25-asset-workflow/references/cost-forecast.md)，已有清单时追加 `--manifest $manifest`。逐项列明旧图、新图、试样、返修、在途请求与未定价项。正式执行前核对原授权。人物默认官方 OpenAI，场景道具默认即梦。额度不足由用户选路。
- 按[选样步骤](../../gpt-image25-asset-workflow/references/casting-pilot.md)先生成隔离试样，内部筛出合格的一组，展示两位核心演员 A/B、重要同场演员和高风险换装。用户看样一次后登记实际选择。选中候选沿用原始字节，未选候选不进入正式库。核心方向改变时只重看受影响的选择。后续从原工作目录接着做。
- 采用清单登记 `review_protocol=humanoid-review/v12` 和 `text_handoff_sha256`。逐图执行[五项实审](../../gpt-image25-asset-workflow/references/visual-review-v12.md)，填写具体部位与观察，对照实际图、剧情和已采用母版。程序校验证据和文件关系。选角是否有吸引力、服装是否适合剧情由审图者查看原图判断。
- 先核对原回执和候选，再决定返修。正式调用只把本轮采用的有效回执放进 `receipts/`。历史版本、备选、Q 条及失败请求留在各自位置。保留试样目录和确认记录，换机时一起迁移。

### 复用和处理后的候选

源图复用时保留历史审图记录，在本项目重新审图并登记本次采用依据。经过本地版式整理或身份区域处理的图片保留原始候选、原请求回执和新图。以下两种情况按实际来源择一执行。只登记证据，不提交请求。

~~~powershell
# 旧图保持原字节，已有历史实审与本次适配复核
python -B -X utf8 "$one/adoption_receipts.py" $batch --work-dir $jobDir --manifest $manifest --key $key --input $originalPNG --source-review $oldQuality --basis $reuseReason
# 生成后做过局部处理，输入本次处理前候选
python -B -X utf8 "$one/adoption_receipts.py" $batch --work-dir $jobDir --manifest $manifest --key $key --input $candidatePNG --basis $operation
~~~

## 4 · 正式交付

~~~powershell
python -B -X utf8 "$images/validate_records.py" --manifest $manifest --text-package $textPack --work-dir $jobDir
~~~

按[最终交付](final-delivery.md)先执行只读核验，再正式发布。输入为冻结包、用户选中的实际方案、已审清单和回执。每个生成键核对正式文件、实际提示词、媒介、母图和送入模型的全部参考。每个复用键核对原图及原验收依据。出现错图、读不清、确认过期或源稿变化时，先定位相关任务及受影响的依赖，保留无关工作。发布时只导出实际直接引用图。
