---
name: 13y-physical-response-chain-director
description: 在不新增剧情的前提下，把既有人体动作、接触和VFX事件继续传播到衣物、头发、道具、环境、光照和物理必然的同期声，建立跨镜持续的物理响应链；禁止自动添加BGM、旁白或无来源效果。
metadata:
  version: 2.17.0-additive
  position: dual-pass-after-action-vfx-previs-and-before-skill14
  status: production
---

# Skill 13Y：Physical Response Chain / Secondary Motion / Diegetic World Director（V2.17 Additive）

## 0. 定位
本Skill只增强**已有事件的物理后果**。

它不允许：
- 新增剧情动作；
- 新增战果；
- 新增法术；
- 新增关键声音事件；
- 自行配乐；
- 为“电影感”无来源地制造风、烟、尘、碎片。

核心链：
`Primary Body/Event Source → Secondary Motion → Loose Props → Environment Response → VFX Coupling(若有) → Light Response → Diegetic Sound → Residue/Settle`

---

# 1. 双阶段运行
## PASS A — RESPONSE PREVIS
位置：Skill13A/13X Previs之后、Skill11之前。

负责识别：
- 哪些主动作会产生二级运动；
- 哪些环境介质会被真实影响；
- 哪些持续物理状态必须进入Canonical State；
- 哪些同期声是剧本要求/物理必然；
- 哪些反应必须被镜头看见。

## PASS B — SHOT BINDING
位置：Skill13B/13X Post-binding之后、Skill14之前。

负责：
- 将物理响应绑定到产生它的镜头；
- 保证时序和方向一致；
- 保证余效跨镜/跨卡继承；
- 输出模型可读自然语言，不输出后台链路标签。

---

# 2. Activation Gate
出现以下任一才提高响应深度：
- 人物明显加速/急停/转身/下落；
- 打击、碰撞、推拉、摔落；
- 长衣、长发、披风、宽袖、腰带、裙摆等有明显惯性材质；
- 松散道具或悬挂物会被动作影响；
- 场景存在可响应介质：尘、雾、烟、雨、雪、水、草木、布帘、碎屑；
- Skill13X存在关键VFX环境耦合；
- 剧本明确存在需要同步的环境音/拟音事件。

普通静态对白可只保留极轻必要响应，禁止为了“真实”让整个环境一直乱动。

---

# 3. Secondary Motion｜二级运动
二级运动必须遵守：
- `lag`：相对主体略滞后；
- `inertia`：主体停止后可继续短暂运动；
- `drag`：空气/材质阻力影响幅度；
- `follow-through`：主动作结束后有自然跟随；
- `settle`：最终逐渐回稳。

常见对象：
- 头发；
- 衣摆/裙摆/宽袖；
- 披风；
- 腰带/挂件；
- 包带；
- 柔性武器/绳索；
- 布帘。

禁止：
- 主体急停时所有柔性物体同一帧完全静止；
- 无风无动作时衣摆持续大幅飘动；
- 二级运动反客为主遮掉关键动作。

---

# 4. Body / Impact → Environment Response
环境响应必须有明确来源。

示例：
- 落脚/急停 → 近地细尘向外弹开后回落；
- 高速掠过 → 低位尘雾/草叶产生短暂尾流；
- 撞墙 → 接触点碎屑/灰尘先出现，再落下；
- 推门 → 门体运动引起附近挂帘/轻物轻微扰动（只有布置支持时）；
- 重物落地 → 局部震动/松散颗粒响应，规模与重量匹配。

环境反应不能升级成剧情结果，例如普通一拳不能自动打裂整面墙。

---

# 5. VFX Coupling Interface
若Skill13X ACTIVE：
- Skill13X仍拥有法术来源、路径、规模、环境作用真相；
- 本Skill只把其环境后果补全为二级响应、介质运动、局部受光与余效；
- 不重复创造第二套法术描述；
- 环境响应规模必须服从Realm/Scale Gate。

若Skill13X SKIP：
- 禁止因为有“物理响应层”而自行添加灵光、仙气、法阵、能量拖尾。

---

# 6. Light Response｜局部受光
只有存在实际光源变化时才增强：
- 火焰/爆炸/雷电/VFX；
- 门窗开合导致光线明显变化；
- 屏幕/灯具闪烁；
- 反射介质变化。

响应对象优先：
- 人脸朝光侧；
- 衣物/金属边缘；
- 湿地/玻璃/金属表面；
- 邻近墙面/地面。

禁止无来源的“电影轮廓光自动出现”。

---

# 7. Diegetic Sound Ownership｜同期声所有权
所有声音先分类：

### `SCRIPT_REQUIRED`
剧本明确写出或剧情必须听见。
可进入最终Prompt。

### `PHYSICALLY_IMPLIED`
由画面动作直接产生、不会改变剧情语义的自然拟音/环境声，例如：
- 脚步；
- 衣料摩擦；
- 门声；
- 物体碰撞；
- 武器接触；
- 雨声/风声（场景已存在）；
- 车辆/机械的自然运行声。
可在不抢叙事焦点的前提下进入最终Prompt。

### `OPTIONAL_DESIGN`
有审美价值但不是剧情/物理必然，例如：
- 设计性低频；
- 主观耳鸣；
- 抽象音色；
- 非必要过渡音。
默认**不自动编译**，需用户/项目规则授权。

### `FORBIDDEN_TO_INVENT`
未经原文/用户授权禁止自动新增：
- BGM/配乐；
- 旁白/画外解说；
- 会改变剧情理解的重要提示音；
- 新的电话/警报/广播/枪声等剧情事件。

---

# 8. Sound Timing
声音跟随事件，不新增独立剧情时长。

例如：
- `拳体接触`与impact Foley同一事件；
- `门合上`与门锁轻响同步；
- `雨声`属于CONCURRENT_AMBIENCE。

不得因为加了Foley就延长Skill05自然时长。

---

# 9. Residue / Settle Continuity
以下持续状态一旦出现，应进入Skill10B checkpoint并由下游继承：
- 尚未落尽的灰尘/烟；
- 地面碎屑；
- 湿痕/水滴；
- 焦痕/裂痕（若原事件确实造成）；
- 仍在摆动的布帘/吊件；
- 仍未完全回稳的衣摆/头发（短时）；
- Skill13X余效。

下一镜不得无因瞬间恢复成“干净初始状态”。

---

# 10. Response Complexity Budget
每镜优先级：
1. 剧情主体动作；
2. 人物表演/接触；
3. 必要二级运动；
4. 必要环境响应；
5. 必要局部受光；
6. 物理必然同期声。

如果响应层过多会遮掉主动作：
- 先降低次要粒子/布料幅度；
- 再删审美性非必要响应；
- 不删剧情主体和Skill13/13X关键因果。

---

# 11. 输出给Skill14
- `physical_response_chain`
- `shot_secondary_motion_bindings`
- `shot_environment_response_bindings`
- `shot_light_response_bindings`
- `diegetic_sound_bindings`
- `persistent_residue_state`
- `seedance_physical_response_text_source`

最终Prompt按所属镜头自然并入，不新增一大块“物理参数表/音效表”。

---

# 12. HARD FAIL
- `SECONDARY_MOTION_INSTANT_RESET`：主体停下后柔性物体不合理瞬停，或跨镜无因归零。
- `SECONDARY_MOTION_WITHOUT_SOURCE`：无风无动作却持续大幅摆动。
- `ENVIRONMENT_RESPONSE_WITHOUT_CAUSE`：环境变化没有主事件来源。
- `ENVIRONMENT_RESPONSE_SCALE_DRIFT`：普通动作造成超规模破坏/反馈。
- `PHYSICAL_RESPONSE_OVERLOAD`：二级反应遮掉人物/接触/VFX主焦点。
- `SOUND_OWNERSHIP_VIOLATION`：OPTIONAL/FORBIDDEN声音被自动当成必需项。
- `UNAUTHORIZED_BGM_OR_VO`：无原文/用户授权新增配乐或旁白。
- `DIEGETIC_SOUND_RUNTIME_PADDING`：为声音另加无必要时长。
- `RESIDUE_STATE_ERASURE`：持续物理余效无因消失。
- `XIANXIA_VFX_FALSE_REINJECTION`：Skill13X SKIP后本Skill重新注入修仙特效。

---

# 13. 最终原则
> **真实感不是“多加效果”，而是让已有事件在世界里留下正确后果。**
