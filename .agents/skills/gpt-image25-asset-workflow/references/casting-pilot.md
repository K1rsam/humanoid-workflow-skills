# V12 人物首批选样与批量放行

## 冻结前确定谁需要试样

在项目配置中写 `handoff_version=12`。对照[人物登记](casting_v12.md)选择两位核心人物，优先主演，按同场戏份和选角难度决定同层级人选。每人一组 A/B，A 取正式队列的身份母图，B 取另一种独立设计。其余选两位重要配角或对手、同人跨服装或剧情状态，按实际风险加特殊年龄或易混淆人物，总计 6–10 张。人少时下限为实际单人人物状态数加可做双方案的人数，最多取 6，不为凑数增加新资产。纯空景、纯群演或纯道具任务无需人物试样。

`project_config.json` 中的 `pilot.samples` 是数组，编号只用英文字母、数字、下划线、短横线，1–48 个字符。每项 `key` 必须是完整单人键。以下用数据关系示意。

```python
# 先从实际人物设计中提取 B 的完整字段，每个换装状态独立组织。
def override(b_row):
    return {k: b_row[k] for k in ("prompt", "casting_design", "wardrobe_signature")}

config["pilot"] = {"samples": [
    {"id":"lead1-a", "key":"店主值班CH"},
    {"id":"lead1-b", "key":"店主值班CH", "alternate":override(keeper_b),
     "related":{"店主冬装CH":override(keeper_winter_b)}},
    {"id":"lead2-a", "key":"学徒便装CH"},
    {"id":"lead2-b", "key":"学徒便装CH", "alternate":override(apprentice_b)},
    {"id":"manager", "key":"经理常服CH"},
    {"id":"clerk", "key":"伙计常服CH"},
    {"id":"winter", "key":"店主冬装CH"}
]}
```

- B 案在选角、发型和穿搭上都要有实质差异。核对剧情事实、气质、骨相、发束轮廓、衣长及鞋裤关系，单纯换颜色或改写形容词退回。续季已有定妆时，在 B 项另填 `"continuation": true`，A/B 共用实名登记的同一人物输入图，保持 `casting` 不变，比较允许变化的妆发和服装。正式队列和 B 案都需通过检查。
- `related` 仅列同一故事人物需联动的其他键。被选定时按键更新面部、发型和服装描述，各自的年龄、主身份、同龄母图、发型版本关系及剧情状态仍按导演登记。不得借此改写人员、依赖、参考图或执行媒介。A/B 不合格时先改工作稿再冻结，不直接改已签收队列。
- 主角试样只在身份根图上进行。依赖未采用母图的试样须等母图先单独内审。前期用 A 案做换装试验，临时母图和独立验收文字写入工作目录 `pilot/` 下的隔离采用清单。确认 B 后，A 依赖的换装不可转正，正式按 B 方案重做。

## 生产与续跑

下例的 `$images` 指本技能脚本目录，`$batch` 指完整队列，`$jobDir` 是全剧唯一制图工作目录。先独立跑[预算核算](cost-forecast.md)，给用户列未定价项、各平台预计请求、试样和可抵扣数。用户授权后才传 `--execute`。文字工作期间只准备设计和试样顺序，不提交。

```powershell
python -B -X utf8 "$images/cost_forecast.py" $batch --work-dir $jobDir
python -B -X utf8 "$images/route_image.py" $batch --key "店主值班CH" --pilot-id lead1-a --work-dir $jobDir
python -B -X utf8 "$images/route_image.py" $batch --key "店主值班CH" --pilot-id lead1-a --work-dir $jobDir --execute
python -B -X utf8 "$images/route_image.py" $batch --key "店主值班CH" --pilot-id lead1-b --work-dir $jobDir --execute
```

逐张执行其余编号。换装试样还要传 `--manifest "$jobDir/pilot/asset_manifest.json"`。登记的输入用 `--reference` 逐图提供，观察图不入模。每次正式请求前写出 `forecast.json`，候选和回执隔离于 `pilot/<id>/`。试样和正式制作共用同一额度暂停记录。

按[原定路线](image-routing.md)生产。未完成请求用相同参数和相同目录续查，状态不明时不重发。确认失败或实图需要返修才递增 `--revision`。官方额度耗尽时停下，由用户决定下一步。宿主原生路线返回 `native_required` 后保留实际调用证据，以原命令追加 `--native-receipt FILE` 导入。文件包含 `status=completed`、`request_id`、`model`、`key`、`prompt_sha256`、`mode`、`reference_sha256s`、`output` 和 `sha256`。原生输入与输出必须能核实，证据不全时待查，不生成虚构记录。

## 审图、一次选定和正式采用

```powershell
python -B -X utf8 "$images/casting_pilot.py" preview $batch --work-dir $jobDir
```

1. 打开返回的每张原图和对照页，审阅全身、正脸、斜侧、领肩、衣身、同场辨识及换装层次。填写返回的 `review_form`，按[五项实审](visual-review-v12.md)逐图在 `reviews` 内填写 `thumbnail`、`native`、`cast`、`continuity`、`layout` 的 `status`、`location` 和 `observation`。只有看清且符合设计的才记 `pass`。保留绑定的图像摘要与 `keep`、`change`，不合格的先返修，再重新出表。
2. 把通过内审的一组对照页和必要的原图一并交给用户。收到明确选择后才填 `confirmed=true`、`user_confirmation` 原话、`selected` 的正式键到样图编号映射。每位核心人物二选一。通过审查且准备复用的配角等单张也列入映射。其余图保持隔离。不可自行填写用户确认。
3. 运行下列命令，`$decision` 指填写完的那张表。脚本只提升选中图的执行回执，返回的图仍须完成正式五视图与身份检查。正式队列按所选方向执行，原文字包保持只读。

```powershell
python -B -X utf8 "$images/casting_pilot.py" approve $batch --work-dir $jobDir --decision $decision
python -B -X utf8 "$images/route_image.py" $batch --key "店主值班CH" --work-dir $jobDir
python -B -X utf8 "$images/casting_pilot.py" verify $batch --work-dir $jobDir --manifest $manifest
```

已选键返回 `reuse_review` 和原图路径。将其按原摘要采用，补齐正式质量记录与主清单后再做衍生图。正式调用不带 `--pilot-id`，也不再使用隔离清单。未选图不得改名进入正式库。交付前保留工作目录中的原图、试样、任务、选定记录及有效执行回执，最后运行上例的 `verify`。正常换装按已选母图执行。核心选角或风格需要重定时保留其余已通过的证据，只让用户重新看受影响的部分，再核对整组确认记录。
