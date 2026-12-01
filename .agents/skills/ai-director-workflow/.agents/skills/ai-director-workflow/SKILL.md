---
name: ai-director-workflow
description: 调用本套 Humanoid 导演，在剧本预审和选项确认后完成可移交的分镜与三库文字。
metadata:
  version: 2.35.2
  humanoid_release: "2.2.2"
  status: production
---

# 调用导演

读取[套件导演主入口](../../../SKILL.md)，以下流程、按需参考、命令路径均从该入口目录解析。独立调用先读稿预审并一次集中确认，默认完成分镜、三库生图提示词、资产集数索引和制图交接。已有同版开工记录时从对应阶段接续。图像制作在文字冻结后按授权进入生图阶段。
