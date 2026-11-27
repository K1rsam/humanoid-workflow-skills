---
name: 12x-optical-consequence-director
description: 在Skill12之后检查焦段、机位、距离、景深、焦点和运镜是否产生正确可见结果，防止无意义数值堆砌；不替代Skill12的摄影方案所有权。
metadata:
  version: 2.18.0-information-depth-motion-readability
  position: after-skill12-before-action-postbinding
  status: production
---

# Skill 12X：Optical Consequence Director（V2.17 Additive）

## 0. 定位
Skill12仍然拥有摄影机位、镜头语言、灯光与焦点设计。

本Skill只做一件事：
> **验证摄影选择与它应产生的可见物理结果一致。**

不建立第二套摄影方案，不为了“专业感”给每镜硬塞数值。

---

# 1. Lens Intent → Visible Consequence
每个重要摄影选择至少能回答：
- 为什么选更广/更长的视角；
- 摄影机距离是否与焦段意图匹配；
- 人物与背景的透视关系会怎样变化；
- 景深是否服务当前叙事焦点；
- 摄影机运动是否会改变视差、背景速度和动作可读性。

---

# 2. Wide / Normal / Long Lens Logic
## 广角倾向
可用于：
- 强化空间纵深；
- 让近大远小关系更明显；
- 近距离跟拍产生更强运动感；
- 同时交代人物与环境。

风险：
- 过近会强化面部/肢体透视；
- 快速运动更容易产生边缘拉扯和几何不稳定。

## 中焦/标准倾向
可用于：
- 自然人物关系；
- 稳定对白；
- 保持适中空间信息。

## 长焦倾向
可用于：
- 压缩前后景；
- 隔离人物；
- 让远处背景在画面中更显著；
- 减少广角近距夸张。

风险：
- 高速跟拍/复杂横移更容易让空间关系难读；
- 过浅景深可能遮掉关键接触点。

---

# 3. Camera Distance Is Not Optional
焦段不能脱离摄影机距离单独解释。

例如同样“人物中近景”，广角贴近与长焦后撤的空间感不同。

后台必须保存：
- `lens_intent`
- `camera_to_subject_distance_band`
- `perspective_consequence`
- `background_scale_consequence`
- `focus_consequence`

最终Prompt只编译当前模型真正需要的信息。

---

# 4. Focus / Depth of Field Gate
景深必须服务：
- 当前叙事焦点；
- 需要同时读懂的人物数量；
- 动作接触点；
- 前后景信息。

禁止：
- 每镜默认超浅景深；
- 动作镜把攻击者/防守者或接触点虚掉；
- 多人关系镜只剩一个人清楚，导致Blocking信息丢失。

---

# 5. Camera Motion Physics
摄影机运动检查：
- 速度；
- 方向；
- 与主体速度的相对关系；
- 视差强弱；
- 运动模糊/快速背景流动是否会降低可读性；
- 是否与Skill13动作复杂度冲突。

动作复杂度高时，优先降低摄影机复杂度，继承Skill13已有原则。

---

# 6. Numeric Parameter Gate｜数值不是必填装饰
以下参数只有在确实对平台/模型有控制价值时才使用：
- 焦距；
- 光圈；
- 快门；
- ISO；
- EV。

禁止：
- 每镜机械写全套参数；
- 用无依据的精确数值伪装控制力；
- 参数和可见结果互相矛盾。

如果自然语言已经能稳定表达：
`轻微长焦压缩、背景更贴近人物、人物与背景层次清楚`，不必强行补一串数字。

---

# 7. 输出
输出给Skill14/相关shot：
- `optical_consequence_delta`
- `focus_readability_guard`
- `camera_motion_geometry_guard`
- `numeric_parameter_relevance`

最终Prompt不新增独立“光学参数表”。

---

# 8. HARD FAIL
- `OPTICAL_NUMBER_DECORATION`：无控制意义的摄影参数堆砌。
- `LENS_INTENT_CONSEQUENCE_MISMATCH`：焦段/距离与目标空间效果矛盾。
- `FOCUS_STORY_CONFLICT`：景深/焦点让关键剧情信息不可读。
- `CAMERA_MOTION_GEOMETRY_CONFLICT`：运镜与动作/空间关系冲突，造成可读性下降。
- `OPTICAL_FALSE_PRECISION`：摄影控制精度明显高于模型/接口真实能力。

---

# 9. 最终原则
> **先导演意图，再摄影物理，最后只编译必要参数。**

# 10. V2.18 Additive：Information Depth / Motion Readability
本节只增强既有摄影校验，不替代Skill11X或Skill12。

## 10.1 Information Depth Guard
读取Skill11X的：
- `information_depth_layers`
- `focus_owner`
- `critical_read_points`
- `occlusion_policy`

摄影执行必须保证：
- Primary信息始终可读；
- Secondary信息若承担剧情，不得被极浅景深彻底抹除；
- Context可弱化，但不能破坏空间连续性；
- Rack Focus只有在“注意力转移”确实有叙事任务时使用。

新增错误：
- `DEPTH_INFORMATION_LOSS`
- `FOCUS_OWNER_CONFLICT`

## 10.2 Motion Readability Budget
快门/动态模糊不作为装饰参数，而作为动作可读性结果管理。

按动作phase区分：
- `APPROACH / ACCELERATION`：允许适量运动模糊帮助速度成立；
- `CONTACT_READ_POINT`：关键肢体/武器/接触关系必须清楚；
- `IMPACT / DISPLACEMENT`：允许方向性拖影，但不能吃掉受力方向；
- `RECOVERY / TERMINAL`：结束姿态、道具与人物位置必须重新可读。

若为了“速度感”让接触点、持械手、脸或关键道具完全不可辨：
`MOTION_READABILITY_CONFLICT`。

## 10.3 Model Evidence Interface
若某个焦段/光圈/快门数字只来自未经验证的外部案例，不能把它当成硬控制。
- Skill06X A级：可按验证范围使用；
- B级：优先同时写目标可见结果；
- C级：默认不作为生产规则；
- D级：默认拒绝。

最终仍遵守：**先导演意图 → 摄影物理 → 信息责任 → 模型可见结果。**
