# 剧本生图 V2.9.8

Humanoid V2.3.0 的图片阶段接收已锁定的文字包，支持在另一台电脑从同一份三库提示词、集数索引和分镜继续。调用 `$gpt-image25-asset-workflow` 或说“调用剧本生图”。独立按剧本制作、复用旧资产及指定单图返修也从[入口](SKILL.md)进入。

- [接收与实审](references/text-to-image.md)规定签收命令、直接父图、画风选择和逐图验收依据。
- 人物默认原生 ImageGen。场景、道具和本次启用的站位线稿按开工路线制作。仿真人成片常用 9:16，三库正式图用 16:9。人物横版五视图按[布局规范](references/character-five-view-layout/guide.md)。
- 只读复核可从采用清单直接读取各盘原图。首次审完一套，后续逐项核验变化与受影响的派生图。[实图证据与发布条件](modules/17_quality_gate.md)
- 旧版记录、五视图数据版本与历史更新见 [CHANGELOG.md](CHANGELOG.md)。
