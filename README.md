# Humanoid 工作流 Skills

在新电脑的 Codex 中打开目标项目，把这一行发给它。

> 请按 README 将 Humanoid V1.3.0 的三个 Skill 一起安装到当前项目，并启用后续自动更新。https://github.com/K1rsam/humanoid-workflow-skills

## 给 Codex 的安装步骤

1. 以当前项目根目录为安装目标。将 [V1.3.0 源码 ZIP](https://codeload.github.com/K1rsam/humanoid-workflow-skills/zip/c2f9ed3e14bcddbd5142ca04d206eb0a7487640d) 下载并解压到临时目录。以该发布版本的完整目录为准。也可用 Git 检出 `v1.3.0`。
2. 把源码 `.agents/skills/` 下的 `humanoid-one-click`、`ai-director-workflow`、`gpt-image25-asset-workflow` 三个目录原样装到目标项目的 `.agents/skills/`。含各自的脚本、参考、测试和隐藏子目录。安装前确认三套齐全。重复安装同版时核对后复用。已有不同版本时先备份已存在的同名原目录，再同批替换。失败时恢复原目录。已有本机参考图按本文的参考图路径保留。
3. 核对一键工作流的 `metadata.version` 为 `1.3.0`，导演和生图的 `metadata.humanoid_release` 均为 `1.3.0`。读取三个本地入口和下面的首次开工说明。使用本机可用的 Python（通常为 `python` 或 `python3`）实际运行更新检查，记录返回的 `status`、`version` 和 `skills_root`。网络不可用或 GitHub 限流时，`fallback` 回执中可用的本地版本照常启用。

```powershell
python -X utf8 ".agents/skills/humanoid-one-click/scripts/update_from_github.py"
```

4. 汇报三个已安装的 `SKILL.md` 绝对路径、基座版本和当前可用版本。安装验收到这里结束。收到剧本和生产口令后再进入制作。

## 第一次开工

在目标项目中给 Codex 正本剧本和集数范围，输入 `调用一键工作流`。也可单独使用 `调用导演` 或 `调用剧本生图`。

1. 每次顶层调用先通过公开接口运行一次更新检查，无需登录。按回执的 `skills_root` 重新读取本轮实际采用的三个入口、所需参考和脚本。GitHub 有更新时整套安装到本机 `.agents/.humanoid-workflow-releases/` 并使用该版。GitHub 不通或下载失败时沿用最近可用的本地版本。一次运行共用同一版本和同一导演工作区。
2. 一键开工时读 [一键入口](.agents/skills/humanoid-one-click/SKILL.md) 的开工选项，再读 [导演入口](.agents/skills/ai-director-workflow/SKILL.md) 的「执行链」和「启动」指定文件，以及 [生图入口](.agents/skills/gpt-image25-asset-workflow/SKILL.md) 的项目接入与参考路由。审美未定时按生图的视觉方向模块拟方案。按导演规定实际执行 **01 剧本原子化 → 02 剧作分析与人物表演 Bible**。先通读正本、核对项目的已有参考和资产，再给出本剧的推荐。
3. 按同一套开工选项一次确认。已有明确选择直接带入。对需选择的项目同时列推荐和备选，并允许自填。

| 开工核对 | 需覆盖的内容 |
| --- | --- |
| 剧本与范围 | 正本、集数、项目名和交付路径。遇正本冲突才请用户裁决。 |
| 媒介与成片画幅 | 仿真人 9:16 竖屏、3D 漫剧 16:9 横屏或用户单独指定的媒介与画幅。 |
| 审美与参考用途 | 用剧本和参考说明本剧推荐，可沿用已确认风格或选新方向。分清身份、服装、审美、场景等参考用途。需要选择审美时，按本剧实际情况给三套文字方案。 |
| 成片模型与上限 | Seedance 2.0 每片 4–15 秒或 Seedance 2.5 每片 4–30 秒，包含 4 秒，可锁更低上限。 |
| 站位 | 默认文字锚点。按需可选站位线稿，开工时选定线稿的生图路线。 |
| 出图路线 | A 用原生 ImageGen。B 用即梦 CLI Seedream 5.5 出场景和道具并随交付汇报积分。人物用原生 ImageGen。优先复用合格图，参考图为 16:9，原生目标约 2K，即梦默认 1920×1080。 |
| 采用权限 | 有会改变制作的资产冲突、参考疑问或用户指定亲自决定的资产时，也在这次确认中解决。 |

4. 选项锁定后，从同一导演项目继续 03，按一键流程完成三库、基础图、分镜、审改和交付。普通返修和实图采用按已锁规则处理，继续执行到交付。生产时按本轮采用版本的阶段索引加载规则，开工表用来核对选项覆盖。

## 统一质量验收

- 同一部剧在不同电脑续做时，使用同一份正本、集数范围、已确认的审美与参考、正式资产清单和采用图。先用一个素材齐备的代表场次跑过正式编译、时序门禁、接戏和导出，再扩批。
- 逐集核对完整台词和动作、同场首尾接戏以及逐镜资产绑定。合并可连续承载的碎片。检查每段实际秒数、片内镜头是否有叙事作用，以及每片提示词首句「全程无BGM，无字幕。」。
- 执行导演正式门禁和一键导出复核。MD 的资产引用使用一个 `@` 和 `[完整状态名加类型码]`，例如 `@[办事员默认状态CH]`。引用图片以 `角色-`、`场景-` 或 `道具-` 命名，尾部去除类型码。核对每条引用都有对应、已实审的 PNG。画面排除项在生图和实图审核执行。
- 正式交付采用同一版通过复核的分镜 MD 和 `引用图片/`。即梦积分按实际回执汇报。细则读本轮所选版本的 [图片规范](.agents/skills/humanoid-one-click/references/image-rules.md)、[节奏与分段](.agents/skills/ai-director-workflow/references/pacing_v21.md) 和 [最终交付规则](.agents/skills/humanoid-one-click/references/final-delivery.md)。

## 本机参考图与版本

公开包附文字参考。可选原图可放在本机生图 Skill 下的 `references/character-aesthetic-library/assets/`、`references/character-five-view-layout/source.png` 和 `references/two-thousand-years-style/assets/`。更新后按回执的 `local_skills_root` 查找本机原图。缺图时使用本剧视觉资料与文字规范，按实际查看过的图片记录对照结果。

自动检查使用 [最新正式 Release](https://github.com/K1rsam/humanoid-workflow-skills/releases/latest)。维护者发布新版时，更新版本号、标签 `vX.Y.Z` 和对应的 GitHub Release。
