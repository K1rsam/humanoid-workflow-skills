# 生成视频证据化验收门禁（V2.21.1 融合增强）

本门禁位于文本工作流 Skill17 通过、视频实际生成之后。它不会把文本 QA 冒充成成片 QA，也不会在没有视频/时间码帧证据时签发媒体连续性通过。

## 三种模式

- `SINGLE`：检查一条成片的叙事、表演、身份、画面、动作、声音与技术问题；
- `VARIANTS`：对同一片段的多个版本按硬要求、风险和修复成本排序；
- `SEQUENCE`：检查多卡拼接、A 尾/B 首、站位、身份、光向、动作相位、道具与声音跨卡连续。

## 五个审查模块

1. Story / causality：事件、信息主人、因果与结果是否清楚；
2. Performance / dialogue：说话人、口型、表演强度与反应归属；
3. Identity / continuity：人物、服装、场景、道具、Blocking、光向与动作 phase；
4. Cinematography / style：构图、焦点、运动、动机光、风格一致性与 AI 痕迹；
5. Audio / technical：对白可懂度、爆音、静音、字幕/文字、黑帧、编码和拼接异常。

## 证据链

每个问题必须包含：媒体 ID、时间范围或帧号、类别、严重度、置信度、可见/可听观察、对叙事或生成的影响、最小修复方法及可复验验收项。不得只写“感觉不对”“不够电影”。

证据基础只有：

- `VIDEO_DIRECT`：实际观看视频，并记录覆盖起止；
- `TIMECODED_FRAMES`：检查带时间码的帧序列，并记录帧数和覆盖起止；
- `INSUFFICIENT_EVIDENCE`：没有足够媒体证据，只能给出待检项，不能签发通过。

## 决策与诚实状态

决策限 `READY / POST_FIX / REGENERATE_SEGMENT / REJECT / INSUFFICIENT_EVIDENCE`。只有所有媒体完整覆盖、无未解决 HIGH/CRITICAL、决定为 READY 时，才可写 `MEDIA_CONTINUITY_VALIDATED`；其余必须为 `MEDIA_CONTINUITY_UNVERIFIED`。

全体素材证据不足时，汇总必须明确“证据不足，未完成媒体验收”，严禁输出“全部可直接发布”。

## 修复路由

- 原文/剧情错误→01/02；人物理解与表演→02A/08；Natural Runtime→05；
- 参考污染→06；Blocking/道具/跨卡状态→09/10/10A/10B/10C；
- 信息主人、切点、接缝→11/11X；摄影/光影/焦点→12；动作/VFX→13；
- Prompt 表达或资产绑定→14；纯剪辑、声音、字幕或局部后期→POST_FIX。

回炉后只重做受影响链，但新生成视频必须重新提交本门禁，旧报告不得复用。
