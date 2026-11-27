---
name: 03x-reference-style-hierarchical-look-director
description: 在母视觉圣经之后将外部参考翻译为分层可执行Look，只在项目提供参考或明确要求特定质感时启用；不覆盖资产、站位、剧情和镜头信息责任。
metadata:
  version: 2.19.3
  status: conditional
---

# Skill03X — Reference Style Translation & Hierarchical Look Director
## V2.19.3 additive patch

### Position
Base Skill03 后执行；不替代母视觉圣经，只负责把外部参考翻译为可执行层级Look。

### Trigger
当项目提供视频、截图、片名/风格案例或明确“做成这种质感”时 ACTIVE；否则 SKIP。

### Responsibilities
1. Style Reference Intake：读取参考，拆解可见特征。
2. Style DNA / Conditional Look 分离。
3. 建立 Mother Style Parameter Registry。
4. 建立 World-Level Look Matrix。
5. 对人物建立 Character Beauty Grade。
6. 对每个场景运行 Style Applicability Gate。
7. 维护 Visual Escalation Continuity。
8. 保持 Asset Truth 与 Shot Look 边界。

### Non-ownership
- 不改剧本事实、对白、事件顺序。
- 不改变Natural Runtime。
- 不改变World X/Z、Seat/Zone、Blocking。
- 不自行触发修仙VFX；VFX仍由Skill13X双Gate拥有。
- 不覆盖Skill11X信息责任。
- 不修改已锁定母资产身份/结构。

### Required outputs
后台：
- STYLE_DNA
- WORLD_LEVEL
- CONDITIONAL_LOOK_BUDGET
- CHARACTER_BEAUTY_GRADE
- SCENE_STYLE_APPLICABILITY
- ESCALATION_STATE
- ASSET_TRUTH_BOUNDARY

交给Skill14：
- 可见结果语言，不交付raw内部等级。

### Hard rules
- 参考案例是质量标杆，不是全剧统一滤镜。
- 全剧风格一致性 = Style DNA一致；不同世界等级允许Look强度升级。
- 世界等级越高可越玄，但真实材质/人物可信度不能下降。


## V2.19.6 Project Profile Isolation
- Skill03X不拥有画幅决定权。
- 参考素材比例只记录为参考素材属性，不写入通用Style DNA。
- 项目专属Profile只有显式激活当前项目时可用。
- 《无敌姜家》Profile只属于《无敌姜家》，不得自动应用到其他剧本。
- Style DNA输出不得把FRAME写死成16:9或9:16。
