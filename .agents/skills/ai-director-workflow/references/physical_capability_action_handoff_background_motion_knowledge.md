# Physical Capability / Background Action / Action Handoff Knowledge（V2.8.2）

## 目的
本知识库解决真实抽卡暴露的三类问题：
1. 角色身体状态与动作权限不匹配，例如临终病人主动抬手接物；
2. 战场/群体动作背景人物站桩，画面像等候开拍；
3. 动作镜头之间时间倒退，同一对手上一镜已经接近/交叉，下一镜又回到远处重新接近。

核心原则：
> **角色只能做当前身体状态允许的动作；背景必须像一个已经在运行的世界；同一动作时间线只向前，不倒带。**

---

# 1. Physical Capability Envelope｜身体能力包络

身体状态不是一个形容词，而是动作权限。

推荐等级：
- `NORMAL`：正常自主活动；
- `LIMITED`：受伤/疲劳/高龄/轻度虚弱，可自主活动但幅度、速度或持续时间受限；
- `SEVERELY_LIMITED`：重伤/极弱，只允许低幅度自主动作，不默认允许起身、走动、主动伸手承重；
- `MINIMAL`：临终/濒危，只允许眼神、呼吸、嘴部、极小头部变化、手指等微动作；
- `PASSIVE`：主要依赖他人搬动/扶持，仅允许剧本支持的极小反应；
- `UNCONSCIOUS_IMMOBILE`：无自主动作，除非剧本明确出现苏醒/反射等变化。

等级是上限，不是表演模板。必须继续由剧本决定具体允许动作。

## 1.1 每个重要人物至少维护
- `physical_capability_level`
- `allowed_motion_scope[]`
- `forbidden_motion_scope[]`
- `speech_breath_capacity`
- `upper_limb_capacity`
- `grip_capacity`
- `trunk_support_capacity`
- `mobility_capacity`
- `assistance_required`
- `source_reason`

## 1.2 状态改善规则
身体能力只能因为：
- 剧本明确恢复/治疗；
- 明确时间跳跃；
- 明确药物/超自然效果；
- 前文已经建立的状态变化
而提升。不能为了让镜头更方便而自动恢复。

---

# 2. Joint Action Ownership｜共同动作责任归属

两个人共同完成一个动作时，必须拆清“谁主动，谁被动”。

至少记录：
- `action_owner`
- `passive_receiver`
- `receiver_cooperation_level`
- `active_limb_owner`
- `assistance_action`
- `receiver_allowed_response`

例如原文：`他把硬币塞进男人掌心。男人手指缓缓握住硬币。`

正确动作责任：
- 男主 = `action_owner`
- 病人 = `passive_receiver`
- 病人手臂 = 不主动抬起
- 男主托住/翻开病人无力的手掌并放入硬币
- 病人之后只允许手指微弱收拢

禁止自动改成：
- 病人主动伸手；
- 病人抬臂迎接；
- 病人坐起配合；
除非原文明确如此。

---

# 3. Background Action Field｜背景动作场

真实战斗/骚乱/追逐/繁忙场景的背景不是静态布景。影视现场存在“Background Action”概念：背景演员通常在主表演开始前就被cue进入运动，使主角行动发生在一个已经活起来的世界里，而不是所有人等主角动了才同时启动。

参考：
- NYC Mayor's Office of Media and Entertainment Glossary：Background/Atmosphere演员会在主演员Action之前收到Background Action cue。
  https://www.nyc.gov/site/mome/industries/glossary.page
- The Screen Combat Handbook：大型场面常先cue Background Action，让场景先活起来，再开始中心剧情动作。
  https://api.pageplace.de/preview/DT0400.9781351027410_A38996125/preview-9781351027410_A38996125.pdf

## 3.1 Battle Background Motion Class
- `ACTIVE_BATTLEFIELD`：背景总体必须持续运动；
- `FORMATION_HOLD`：队形可守位，但必须有合理微运动/警戒/旗帜/坐骑动态，不是整排木桩；
- `TEMPORARY_LULL`：剧情明确短暂停战/震惊/等待号令；
- `AFTERMATH`：战后，可有低强度救援/拖拽/移动，不强制持续交战。

默认正在发生战斗 = `ACTIVE_BATTLEFIELD`。

## 3.2 Background Action Track
不要给每个路人单独编剧情。按区域维护简单动作轨道：
- `background_track_id`
- `zone_id`
- `group_signature`
- `visible_action`
- `world_motion_direction`
- `pace`
- `entry_edge`
- `exit_edge`
- `continuity_phase`
- `salience_level`
- `promotion_to_active_threat_reason`

一镜通常只需要1—3条背景轨道。

例：
- 左后景3名骑兵持续从左向右疾驰穿过；
- 右后景两名步兵边后退边格挡；
- 更远处旗阵缓慢向前推进，旗帜和尘土持续受风运动。

## 3.3 Background Pre-roll｜背景预启动
动作镜开镜时，背景默认已经在运动。

模型可读写法：
> `镜头开始时后景已经处于持续运动中，不是整排人物静止等待：左后景骑兵持续横向疾驰，右后景两名士兵边退边格挡，远处旗阵缓慢前压。`

避免：
> `背景敌军停留在远处战线。`

这种“停留”容易被生成模型读成站桩。

## 3.4 背景不能抢主戏
背景要“活”，但不能成为第二套主交锋：
- 背景动作简单；
- 错峰、不整齐同步；
- 不突然贴近主角；
- 不出现比主角更强的视觉高潮；
- 需要进入主交锋的背景敌人，必须先被Active Threat Queue提升并显示接近路径。

---

# 4. Background Motion Continuity｜背景动作连续性

相邻镜头中同一背景zone若仍可见：
- 运动方向不能无因反转；
- 已经出画的人群不能重置回起点；
- 骑兵/步兵战线推进阶段不能倒退；
- 旗帜、烟尘、火势、雨向等物理运动继续继承。

屏幕方向可因机位改变而重新映射，但world-space运动方向不变。

---

# 5. Action Handoff / No-Rewind｜动作接力与禁止倒带

影视连续性剪辑的基础是match on action：下一镜继续上一镜动作，而不是把动作从头再演。Adobe将match on action描述为第二镜从不同视角匹配/继续第一镜动作；这种连续性对于拳击、车辆运动、坠落等动作序列尤其重要。

参考：
- Adobe Continuity Editing
  https://www.adobe.com/creativecloud/video/hub/ideas/what-is-continuity-editing-in-film.html
- Adobe Sequence Shot / Match on Action
  https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles/sequence-shot.html
- StudioBinder Screen Direction：同一场景运动方向若无原因反转会造成混乱。
  https://www.studiobinder.com/blog/what-is-screen-direction-in-film/

## 5.1 Exchange Progress Clock
同一`exchange_uid`维护单调向前的阶段：
1. `STAGING`
2. `APPROACH`
3. `WEAPON_RANGE`
4. `ATTACK_INITIATION`
5. `CONTACT_OR_EVASION`
6. `PASS_THROUGH_OR_DISPLACEMENT`
7. `RECOVERY_OR_SEPARATION`
8. `NEXT_EXCHANGE_SETUP`

保存：
- `start_phase_index`
- `end_phase_index`
- `end_distance_band`
- `end_world_positions`
- `end_motion_vectors`
- `end_weapon_states`
- `cut_match_anchor`

同一exchange中：
> `next.start_phase_index >= previous.end_phase_index`

除非明确存在新一轮交锋/后撤再冲锋，并且过程已经被拍出来。

## 5.2 No-Rewind Gate
禁止：
- 上一镜两骑已经进入武器距离，下一镜又隔很远迎面接近；
- 上一镜两人已经并排/交叉，下一镜又回到交叉前；
- 上一镜敌人已经倒地，下一镜又站着出同一招；
- 上一镜拳已经击中，反打镜重新从挥拳起手完整演一遍。

## 5.3 切镜起始状态写法
不要只写“接着上一镜”。
直接写绝对状态：
> `镜头3开镜时，两匹马已经完成近距离交叉，敌骑位于主角左后方并继续向后拉远；双方不重新拉开到迎面接近状态。`

跨A/B/C同样用绝对状态，不依赖相对引用。

---

# 6. Mounted Combat Temporal Continuity｜骑战时间连续

骑战的空间阶段尤其容易被AI重置。必须同时继承：
- 两马world heading；
- speed state；
- lane；
- relative distance；
- 是否已进入weapon range；
- 是否已经side-by-side/crossed；
- 骑手武器恢复位。

例如上一镜结尾：
`两马几乎并排，已经发生第一次刀枪接触。`

下一镜合法起点：
- 两马并排继续；
- 正在交叉；
- 交叉后分离。

非法起点：
- 两马重新相隔十几米从正面逼近。

---

# 7. Seedance动作文本的编译优先级

动作镜头内优先保留：
1. 当前绝对空间关系；
2. 当前动作阶段，不倒带；
3. 逐招动作因果；
4. 当前可见背景动作轨道；
5. 结束状态；
6. 摄影/电影质感。

信息过载时，先删重复形容词和不必要运镜，不删1—5。
