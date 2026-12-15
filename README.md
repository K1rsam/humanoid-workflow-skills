# Humanoid 工作流 Skills · V2.6.1

把剧本制作成分镜、图片提示词、资产索引和可复核的交付包。支持仿真人、3D 漫剧与 2D 风格。三个入口在项目内成套使用。

[下载项目安装包](https://github.com/K1rsam/humanoid-workflow-skills/releases/download/v2.6.1/humanoid-skills-v2.6.1.zip) · [下载全量 SHA-256 清单](https://github.com/K1rsam/humanoid-workflow-skills/releases/download/v2.6.1/humanoid-skills-v2.6.1.sha256) · [版本记录](.agents/skills/humanoid-one-click/references/versions.md)

## 在新电脑安装

在 Codex 打开目标项目，发送下面这句话即可。

> 请读取 https://github.com/K1rsam/humanoid-workflow-skills 的 README，从 V2.6.1 正式 Release 下载项目安装包和全量校验清单，校验全部文件后，将三个 Skill 安装到当前项目。保留已有本机参考图，验证项目版入口，暂不启动生产。

1. 将同一版本的 ZIP 和清单放进一个新建的空目录。公开安装包有 **491 个文件**，清单里的路径相对于解压目录。可以在这个目录用 Python 3.12 验收。

```python
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile

release = Path("humanoid-skills-v2.6.1")
rows = Path(f"{release}.sha256").read_text(encoding="utf-8-sig").splitlines()
expected = {name: digest for digest, name in (row.split("  ", 1) for row in rows)}
if len(expected) != len(rows) or len(rows) != 491:
    raise SystemExit("清单条数或名称异常")
out = Path("verified")
out.mkdir()
with ZipFile(f"{release}.zip") as archive:
    if sorted(archive.namelist()) != sorted(expected):
        raise SystemExit("安装包和清单路径不符")
    for name, digest in expected.items():
        parts = name.split("/")
        if parts[0] != "skills" or any(part in ("", ".", "..") or ":" in part or "\\" in part for part in parts):
            raise SystemExit("路径异常")
        data = archive.read(name)
        if sha256(data).hexdigest() != digest:
            raise SystemExit(f"内容校验失败 {name}")
        dest = out.joinpath(*parts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
director = "skills/ai-director-workflow/"
manifest = "SHA256SUMS.txt"
nested_rows = (out / director / manifest).read_text(encoding="utf-8-sig").splitlines()
nested = {name: digest for digest, name in (row.split("  ", 1) for row in nested_rows)}
actual = {key.removeprefix(director): value for key, value in expected.items()
          if key.startswith(director) and key != director + manifest}
if nested != actual or len(nested) != len(nested_rows):
    raise SystemExit("导演内部校验清单与安装包不符")
print("已验证", len(rows), "个文件")
```

2. 把 `verified/skills/` 内的三个完整目录放入目标项目的 `.agents/skills/`。同版可核对后复用。不同版本先备份三个同名目录和本机参考图，再整套替换，保留项目中其他 Skill。导演的隐藏子目录保留在原处。失败时恢复备份。若使用 [GitHub 源码包](https://github.com/K1rsam/humanoid-workflow-skills/archive/refs/tags/v2.6.1.zip)，需从仓库子目录 `.agents/skills/` 取文件，按相同相对路径核对。
3. 核对三个 `SKILL.md` 的元数据。套件版本为 2.6.1，导演为 2.39.1，生图为 2.12.1。在项目根目录运行以下命令。

```powershell
python -X utf8 ".agents/skills/humanoid-one-click/scripts/update_from_github.py"
```

4. 检查 `status=project`、`version=2.6.1` 以及 `skills_root` 指向目标项目。项目版检查最新正式 Release 并提示可用更新，保留本机版本。网络不可用时查看 `reason`，仍可使用校验过的项目版。安装结束后报告三个入口路径。到这里无需生图。

## 三种调用

| 口令 | 入口与交付 |
| --- | --- |
| 调用一键工作流 | [humanoid-one-click](.agents/skills/humanoid-one-click/SKILL.md) 串联预审、文字冻结、试样、批量制图和最终交付。 |
| 调用导演，只做文字 | [ai-director-workflow](.agents/skills/ai-director-workflow/SKILL.md) 交付分镜、三库生图提示词、资产集数索引和可移机的完整文字包。 |
| 调用剧本生图 | [gpt-image25-asset-workflow](.agents/skills/gpt-image25-asset-workflow/SKILL.md) 接收文字包或独立任务，复核已有图、补制、返修和验收。 |

## V2.6.1 如何开工

**先定制作范围。** 每次顶层调用先执行更新检查，按回执的项目路径读取三个入口。核对正本、集数、交付方式、媒介、成片画幅、视觉方向、参考用途、模型与片长、站位方式和生图授权。预估超过 210 分钟或 160 集，且用户未要求一次完成全剧时，开工前先给出分季建议。已有明确选择直接沿用。全程使用同一版技能和同一导演工作区，进行中的旧项目保留原有版本与回执。

**先写再审。** 主创负责连续集段和返修，独审逐集先看实际镜文，再对照原稿、前后镜和相关资产。普通拿放随镜描写，随身细节和场景陈设可并入已有图。需要读字、识别、交接和追踪变化的物件按剧情保留。新签发文字包用 V12，V1–V11 沿各自规则核验。详见[文字交接](.agents/skills/humanoid-one-click/references/text-handoff.md)。

**按需建库。** 人物保留实质换装、跨龄和持续体态，短时淋湿、披衣等写进镜头。场景先统一地点名，合并同一空间的局部角度。通用物品跨人物、场景复用，独立辨认的关键物证继续保留。详见[三库共用与色彩检查](.agents/skills/humanoid-one-click/references/asset-economy-and-sharing.md)。

**选角后再扩量。** 新剧默认使用 `image_aesthetic_profile=project`，沿用 V2.1.6 的人物审美基线。按剧本真实年龄、职业和时代，分别设计面部、发型、服装、材质和光影。用户明确选定精致年代偶像风时使用 `period_idol`。试样通常 6–10 张，优先展示两位核心人物各自的 A/B 方案、同场重要角色和关键换装。续季保留已认可的身份。内部审查后集中给用户确认一次，仅采用选中的方案。普通换装直接沿用同人同龄的已审根母版，关键剧情状态另查正侧面。

**按授权调用。** 优先复用符合本剧要求的已审资产，预估新增图、试样、返修和费用。默认人物用 OpenAI 官方，场景、道具和系统面板用即梦 Seedream 5.5。额度不足暂停，交由用户选路。失败时先查已有请求和结果。详见[出图路线与授权](.agents/skills/gpt-image25-asset-workflow/references/image-routing.md)。

**逐项验收。** 新签 V12 和送图前用 `check_base_image_prompts.py` 核对红色物件的主体颜色、背景与排除项。历史文字包验签只提示此类冲突。脚本只能识别部分文本冲突，仍须打开成图核对主体颜色和材质。看全身轮廓和原尺寸局部，比较同场人物及同人跨状态，核对剧情与五视图版式。记录具体位置、可见现象和返修结论。交付前核对实际采用图、母图、执行回执与审核后的分镜。移机时保留完整目录和清单。详见[交付规则](.agents/skills/humanoid-one-click/references/final-delivery.md)。

## 本机参考图和运行环境

公开版含文字观察、脚本、测试及规则。可选的本机授权参考图按原相对路径保留在生图 Skill 下的 `references/character-aesthetic-library/assets/`、`references/character-five-view-layout/source.png` 和 `references/two-thousand-years-style/assets/`。没有原图时使用本剧资料和文字规范，如实记录看过的参考。个人图片、项目数据、会话和服务凭据不随公开包分发。

使用本机 Python 3.12 或兼容环境。实图验收和拼页需 Pillow，按剧本格式准备文档读取依赖。接入服务前在本机配置所选渠道的工具与登录信息。Windows 可在当前进程设 `PYTHONUTF8=1` 以便子脚本处理中文路径。
