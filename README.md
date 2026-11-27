# Humanoid 工作流 Skills

当前版本为 **V1.3.0**。一键工作流、导演和剧本生图共用一套项目记录，完成分镜 MD 和引用图片交付。

## 安装和使用

下载 Release 的 Source code ZIP，或克隆仓库。将仓库 `.agents/skills/` 下三个目录一并复制到 Codex 项目的 `.agents/skills/`。在项目中输入 `调用一键工作流`，也可独立使用 `调用导演` 或 `调用剧本生图`。按各 Skill 准备对应的 Python 和出图工具。

仓库发布 Skill、运行脚本和文字参考。可选的本机参考原图可放在生图 Skill 的 `references/character-aesthetic-library/assets/` 与 `references/character-five-view-layout/source.png`。风格案例帧可放在生图 Skill 的 references/two-thousand-years-style/assets/。缺少参考图时，可使用本剧视觉资料与文字规范继续。

## 自动检查更新

安装 V1.3.0 或更新版本后，每次单独启动一键工作流、导演或剧本生图，Skill 会先用本机 Python 检查 [最新正式 Release](https://github.com/K1rsam/humanoid-workflow-skills/releases/latest)。一键流程检查一次，三个 Skill 在同一版本下执行。检查使用公开接口，无需登录。

有新版时，整套 Skill 缓存到安装目录同级的 `.humanoid-workflow-releases/`，本次直接读取新版。GitHub 不可用或更新失败时，使用最近可用的本地版本。可选的原图继续从本机安装目录读取。

维护者发布更新时，版本号、稳定标签 `vX.Y.Z` 和对应的 GitHub Release 应一致。

## 入口

- [一键工作流](.agents/skills/humanoid-one-click/SKILL.md)
- [导演](.agents/skills/ai-director-workflow/SKILL.md)
- [剧本生图](.agents/skills/gpt-image25-asset-workflow/SKILL.md)
