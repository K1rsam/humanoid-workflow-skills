# Humanoid 工作流 Skills

在新电脑的 Codex 中打开目标项目，把这一行发给它。

> 请读取这个仓库的 README，把同一正式 Release 的三个 Skill 安装到当前项目，之后调用时自动检查更新。https://github.com/K1rsam/humanoid-workflow-skills

## V2.5.0 下载与校验

[下载项目安装包](https://github.com/K1rsam/humanoid-workflow-skills/releases/download/v2.5.0/humanoid-skills-v2.5.0.zip) · [下载 SHA-256 清单](https://github.com/K1rsam/humanoid-workflow-skills/releases/download/v2.5.0/humanoid-skills-v2.5.0.sha256) · [版本记录](.agents/skills/humanoid-one-click/references/versions.md)

安装包内的 `skills/` 对应项目的 `.agents/skills/`。先解压到空目录，在解压目录按清单核对 462 个文件，再按下文第 2 步安装。清单路径相对于解压目录。公开版保留文字规则，不包含本机参考原图、账号凭据或剧本。GitHub 自动生成的源码包另含仓库目录和 README，按下文第 1 步定位。

## 给 Codex 的安装步骤

1. 以当前项目根目录为安装目标。将 [V2.5.0 源码 ZIP](https://github.com/K1rsam/humanoid-workflow-skills/archive/refs/tags/v2.5.0.zip) 下载并解压到临时目录。也可先从正式 Release 查出该标签的提交号，按提交下载。以同一次发布的完整目录为准。也可用 Git 检出 `v2.5.0`。
2. 把源码 `.agents/skills/` 下的 `humanoid-one-click`、`ai-director-workflow`、`gpt-image25-asset-workflow` 三个目录原样装到目标项目的 `.agents/skills/`。含各自的脚本、参考、测试和隐藏子目录。安装前确认三套齐全。重复安装同版时核对后复用。已有不同版本时先备份已存在的同名原目录，再同批替换。失败时恢复原目录。已有本机参考图按本文的参考图路径保留。
3. 核对一键工作流的 `metadata.version` 为 `2.5.0`，导演和生图的 `metadata.humanoid_release` 均为 `2.5.0`。导演组件版本为 2.38.0，生图为 2.11.0。读取三个本地入口和下面的首次开工说明。使用本机可用的 Python（通常为 `python` 或 `python3`）实际运行更新检查，记录返回的 `status`、`version` 和 `skills_root`。项目版返回 `status=project`。网络不可用或 GitHub 限流时，查看 `reason` 并继续使用本地版本。

```powershell
python -X utf8 ".agents/skills/humanoid-one-click/scripts/update_from_github.py"
```

4. 汇报三个已安装的 `SKILL.md` 绝对路径、基座版本和当前可用版本。安装验收到这里结束。收到剧本和生产口令后再进入制作。

本版已在 Python 3.12 验证。使用现有项目 Python 或 Codex 提供的运行时。实图复核和审图拼页使用 Pillow；在首次安装时按需补到同一项目环境。Windows 可在该进程设置 `PYTHONUTF8=1`，让子脚本也按 UTF-8 传递中文输出。

## 第一次开工

在目标项目中给 Codex 正本剧本和集数范围，输入 `调用一键工作流`。也可单独使用 `调用导演` 或 `调用剧本生图`。

1. 每次顶层调用先通过公开接口运行一次更新检查，无需登录。按回执的 `skills_root` 重新读取本轮实际采用的三个入口、所需参考和脚本。V2.5.0 项目版保留本地规则，通过 `upstream_version` 和 `update_available` 提示新版。确认升级后按安装步骤成套替换。一次运行共用同一版本和同一导演工作区。
2. 一键开工时读 [一键入口](.agents/skills/humanoid-one-click/SKILL.md) 的开工选项，再读 [导演入口](.agents/skills/ai-director-workflow/SKILL.md) 的「执行链」和「启动」指定文件，以及 [生图入口](.agents/skills/gpt-image25-asset-workflow/SKILL.md) 的项目接入与参考路由。审美未定时按生图的视觉方向模块拟方案。按导演规定实际执行 **01 剧本原子化 → 02 剧作分析与人物表演 Bible**。先通读正本、核对项目的已有参考和资产，再给出本剧的推荐。
3. 按同一套开工选项一次确认。已有明确选择直接带入。对需选择的项目同时列推荐和备选，并允许自填。

| 开工核对 | 需覆盖的内容 |
| --- | --- |
| 剧本与范围 | 正本、集数、项目名和交付路径。遇正本冲突才请用户裁决。 |
| 交付方式 | 全流程、仅导演文字、从文字包接续制图。仅文字可把出图路线留到接续时确定。 |
| 媒介与成片画幅 | 仿真人 9:16 竖屏、2D 或 3D 漫剧 16:9 横屏，也可单独指定媒介与画幅。 |
| 审美与参考用途 | 用剧本和参考说明本剧推荐，可沿用已确认风格或选新方向。分清身份、服装、审美、场景等参考用途。需要选择审美时，按本剧实际情况给三套文字方案。 |
| 成片模型与上限 | Seedance 2.0 每片 4–15 秒或 Seedance 2.5 每片 4–30 秒，包含 4 秒，可锁更低上限。 |
| 站位 | 默认文字锚点。按需可选站位线稿，开工时选定线稿的生图路线。 |
| 出图路线 | 优先复用合格图。新剧默认人物用 OpenAI 官方，场景、道具和系统面板用即梦 Seedream 5.5。先预览，确认后执行。额度不足时暂停，由用户选路。旧 A、B 路线继续可用。详见[出图路线与授权](.agents/skills/gpt-image25-asset-workflow/references/image-routing.md)。 |
| 采用权限 | 有会改变制作的资产冲突、参考疑问或用户指定亲自决定的资产时，也在这次确认中解决。 |

4. 选项锁定后，从同一导演项目继续 03，在任何新图提交前完成全范围的分镜、三库生图提示词、资产集数索引、文字独审和可携带交接包。完整模式随后自动接制图。普通返修和实图采用按已锁规则处理，继续执行到交付。生产时按本轮采用版本的阶段索引加载规则，开工表用来核对选项覆盖。

## 统一质量验收

- 新签文字包使用 V11，旧包按签发版本核验。换装前核对本人、年龄和已采用的母版，提交后核对图生图回执。系统面板默认使用不透明纯色底。

- 主创直接写本批镜头，整编按人物能知道什么、相机能拍到什么、声音和物件何时到位复核。独审在已有批回执记录一处原文、镜头及观众可见或可听的依据。正式卡保留同一份已选定的镜文。按导演[从原场写到镜头](.agents/skills/ai-director-workflow/references/humanoid_craft_and_roles.md)和[文字交接](.agents/skills/humanoid-one-click/references/text-handoff.md)执行。

- 逐集核对原剧本场头与最终 MD。场内换地点或回切时，可以为相应片段换用场景图，场号仍沿用正本，场内片段连续编号。

- 新仿真人项目在首次读稿预审一并确认成年重点选角。生活写实与精致年代偶像风都可采用修长、自然丰满的成人体态和本年代偏新潮的衣着，按具体人物、年龄和场合落实，从文本交接到实图逐项核验。
- 自 V6 起，文字包在完整稿上定位跨地跳时、交接、跨场复用的前缀、重复演法和声窗，再按镜或同因组复看。资产复核引用本人的选角依据和可实现当场动作的替代物。既有 V6、V5、V4 包均按签发口径接续。
- 文字交接包自 V3 起携带本人身份、当场年龄、导演选型和逐场衣装。同人跨季或跨龄保留当前状态，工作、日常与正式场合按剧情换装。接手生图和交付时复查实际送模文字与采用记录。
- 同一部剧在不同电脑续做时，使用同一份正本、集数范围、已确认的审美与参考、正式资产清单和采用图。先完成全部文字审核。制图阶段用代表场次的实图核对身份、时辰、手中物和固定空间，再扩到全剧。
- 从原稿逐场登记实际入画的人，包含无名配角、被辨认的照片或回忆中的人。按段核对片头身份声明、逐镜动作旁引用和制图队列。跨段重现的同一人须有稳定身份和可辨认的参考。逐集核对完整台词、动作和首尾接戏。合并可连续承载的碎片。检查每段实际秒数、片内镜头是否有叙事作用，以及每片提示词首句「全程无BGM，无字幕。」。
- 执行导演正式门禁和一键导出复核。MD 的资产引用使用一个 `@` 和 `[完整状态名加类型码]`，例如 `@[办事员默认状态CH]`。引用图片以 `角色-`、`场景-` 或 `道具-` 命名，尾部去除类型码。核对每条引用都有对应、已实审的 PNG。画面排除项在生图和实图审核执行。
- 正式交付采用同一版通过复核的分镜 MD 和 `引用图片/`。即梦积分按实际回执汇报。细则读本轮所选版本的 [图片规范](.agents/skills/humanoid-one-click/references/image-rules.md)、[节奏与分段](.agents/skills/ai-director-workflow/references/pacing_v21.md) 和 [最终交付规则](.agents/skills/humanoid-one-click/references/final-delivery.md)。

## 三种调用

| 给 Codex 的话 | 本次交付 |
| --- | --- |
| 调用一键工作流，做这部剧。 | 导演先读稿分析，一次确认。全剧文字冻结后接着制图，最后给出分镜 MD 和引用图片。 |
| 调用导演，只做文字，给另一台电脑接着制图。 | 给出包含分镜、三库生图提示词、资产集数索引的文字包，同时携带项目选项、准确文件名、依赖、集数、批次和检查回执。复制整个文字包到新机器。 |
| 调用剧本生图，接这个文字包。 | 从包清单校验开始，优先复用合格图，缺项按依赖补制。用实际图片复核分镜并发布。已冻结的剧情与开工选择可在新机续用。 |

包格式、复核与移机命令见[文字交接](.agents/skills/humanoid-one-click/references/text-handoff.md)。实图联调查当前路径和哈希；正式发布只写变化的文件。可指定输出位置的工具优先落到项目盘。C、D 或其他盘上已登记的本项目副本，经采用 SHA 和读者依赖核准后才回收并保留快照指针。共享宿主日志、仍在执行的任务按宿主依赖保留。见[增量发布](.agents/skills/humanoid-one-click/references/final-delivery.md)和[跨盘存储](.agents/skills/humanoid-one-click/references/cache-storage.md)。

在 Windows 上，已确认归属的新任务可把专属生成目录联接到项目盘，再用宿主实际回执核验落点。有历史文件的混合目录保留原名；当次新图在收尾时可指向已验证的只读原图。独有保留件按项目清单原位保留。正式交付和可写采用图单独管理，避免重写历史原图。详见[存储与恢复](.agents/skills/humanoid-one-click/references/cache-storage.md)。

## 本机参考图与版本

公开包附文字参考。可选原图可放在本机生图 Skill 下的 `references/character-aesthetic-library/assets/`、`references/character-five-view-layout/source.png` 和 `references/two-thousand-years-style/assets/`。更新后按回执的 `local_skills_root` 查找本机原图。缺图时使用本剧视觉资料与文字规范，按实际查看过的图片记录对照结果。

自动检查使用 [最新正式 Release](https://github.com/K1rsam/humanoid-workflow-skills/releases/latest)。维护者发布新版时，更新版本号、标签 `vX.Y.Z` 和对应的 GitHub Release。
