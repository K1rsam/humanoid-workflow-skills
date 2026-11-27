---
name: media-review-remediation-loop
description: 在AI Director文本工作流通过并实际生成视频后，对单片、候选版本或连续卡进行证据化审片，签发READY/后期修复/局部重生成/拒绝/证据不足，并把问题精确路由回原阶段。
metadata:
  version: 2.21.1
  status: production
---

# 生成视频验收与修复回路

本回路不是第18个文本生产阶段。Skill17仍是提示词包最后且唯一交付 Gate；只有实际视频已经生成并需要验收时，才在生成之后启用本回路。

## 必须读取

- `references/generated_video_review_gate_v2_21_1.md`
- 当前项目 `state/project_config.json`
- 已交付正式卡、连续性状态与当前生成视频

## 输入与证据

接受 SINGLE / VARIANTS / SEQUENCE。必须实际查看视频或带时间码帧；只看到 Prompt、缩略图、文件名或他人结论时，证据基础为 `INSUFFICIENT_EVIDENCE`。

每个问题写入 `state/generated_video_review.json`，包含媒体 ID、时间范围/帧号、类别、严重度、置信度、观察、影响、建议、修复方式、验收项与 OPEN/RESOLVED 状态。

## 运行门禁

```text
python scripts/generated_video_review_gate_v2_21_1.py <project>/state/generated_video_review.json \
  --report <project>/state/generated_video_review_gate_report.json \
  --markdown <project>/11_生成视频验收报告.md
```

门禁失败不得签发媒体通过。所有素材证据不足时必须明确未完成验收，不能总结为可发布。

## 修复原则

优先最小可行修复：纯剪辑、音量、字幕、短局部遮挡可 POST_FIX；身份、Blocking、动作相位、道具守恒或关键因果错误通常局部重生成；真源或系统性风格错误回对应上游。回炉后只重跑受影响链，但新视频必须重新验收。

本回路不直接篡改已经通过的 Prompt，也不以综合分掩盖 HIGH/CRITICAL 问题。
