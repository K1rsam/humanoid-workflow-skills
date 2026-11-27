---
name: 13x-xianxia-vfx-action-director
description: 条件式修仙/仙侠特效动作设计Skill。只有当剧本片段同时满足“修仙世界语义成立”与“当前片段存在需要可视化的修仙特效事件”时才启动；负责法术、法器、飞剑、符箓、阵法、遁术、领域、灵兽、突破/雷劫等的动作-VFX一体化设计，并根据真人/3D动画/二维国风模式选择不同视觉表达。未命中修仙特效事件时必须SKIP，不得给普通武侠/现实动作强加仙侠特效。
metadata:
  version: 2.18.0-conditional-xianxia-vfx-readability-additive
  status: adopted-v2.16.0
---

# Skill 13X：Xianxia VFX / Immortal Arts Action Director（V2.16 Conditional）

## 0. 核心定位
本Skill解决的是“修仙题材里，法术看起来只是光球贴图、对波、粒子堆叠，人物动作和法术脱节，法术没有世界规则、没有环境重量、没有余效连续性”的问题。

本Skill不是通用VFX Skill，也不是题材滤镜。

> **只有当前片段被识别为修仙/仙侠语境，并且当前片段确实存在需要可视化的修仙特效事件，才启动。**

如果只是修仙世界里的普通对白、吃饭、走路、近身肉搏，且剧本没有法术/灵力/法器/阵法等可视化事件，本Skill必须输出：

`XIANXIA_VFX_SKIPPED: no_xianxia_vfx_event`

并退出，不生成额外特效描述。

---

# 1. 运行位置：条件式双阶段
本Skill编号使用`13X`，不重编号既有Skill，Skill17仍然最终且永远最后。

## PASS A — XIANXIA VFX PREVIS / EFFECT CHOREOGRAPHY
**位置：Skill10之后、Skill11之前；若Skill13动作PASS A也启用，则在其后运行。**

负责：
- Xianxia Activation Gate；
- 当前修仙力量体系与境界/角色能力边界；
- 法术/法器/阵法/灵兽等VFX Event Atom；
- 每个角色/门派/能力的Effect Identity；
- 法术与身体动作的因果关系；
- VFX规模层级与高潮分配；
- 环境互动与残留状态；
- 哪些特效必须被镜头看见，哪些只做环境层。

PASS A把结果交给Skill11做分镜，不直接写最终Prompt。

## PASS B — SHOT BINDING / MODEL-LEGIBLE VFX
**位置：Skill12之后、Skill13动作PASS B之后、Skill14之前。**

负责：
- 把VFX Atom绑定具体镜头；
- 检查法术路径、接触、环境反馈、残留连续性；
- 处理真人/3D动画/二维写意的表达差异；
- 把后台术语翻译成Seedance可直接理解的中文视觉动作；
- 输出`seedance_xianxia_vfx_text_source`给Skill14。

---

# 2. Xianxia Activation Gate｜修仙特效启动门
必须同时通过A和B。

## A. XIANXIA CONTEXT TRUE
至少满足以下之一：

### A1 强修仙语义（任一即可提供高置信）
如：
- 修仙 / 修士 / 仙门 / 仙宗；
- 灵根 / 筑基 / 金丹 / 元婴 / 化神 / 飞升 / 渡劫；
- 灵力 / 灵气 / 神识 / 识海；
- 法器 / 法宝 / 飞剑 / 御剑；
- 符箓 / 法阵 / 阵法 / 禁制；
- 洞府 / 灵石 / 灵脉 / 灵药；
- 雷劫 / 天劫 / 仙术 / 神通。

### A2 组合语义
若只有“宗门、长老、师兄、妖兽、丹药”等弱词，必须至少有两类修炼体系证据共同出现，不能因为普通古装/武侠有“宗门”就误判修仙。

## B. XIANXIA VFX EVENT TRUE
当前scene/segment必须存在至少一个需要可视化的修仙超自然事件，例如：
- 掐诀/结印/施法；
- 灵力凝聚、爆发、护体；
- 飞剑/御剑/剑阵；
- 法器/法宝激活、放大、飞行、镇压；
- 符箓燃烧/贴附/触发；
- 阵法亮起、扩散、封锁、传送；
- 火/雷/风/水/冰/土等法术；
- 遁光、瞬移、空间扭曲、身法残影（必须是修仙能力语义，不是普通高速动作）；
- 领域/幻境/禁制；
- 灵兽/法相/召唤物；
- 炼丹异象；
- 突破、结婴、飞升、雷劫；
- 神识、魂魄、元神、夺舍等明确超自然视觉事件。

## 激活结果
- A=true且B=true → `XIANXIA_VFX_ACTIVE`
- A=true但B=false → `XIANXIA_VFX_SKIPPED: xianxia_scene_without_vfx_event`
- A=false但B=true → 默认不启动，交给通用VFX/Action处理；除非剧本明确标注这是修仙能力。
- A/B证据互相矛盾 → `XIANXIA_VFX_AMBIGUOUS_REVIEW`，只冻结相关段，不影响独立段继续。

### 严禁误启动
以下默认不启动：
- 普通武侠剑气作为写意镜头但没有修仙体系；
- 科幻能量枪/机甲护盾；
- 超级英雄魔法但不是修仙语境；
- 单纯古风飘带、烟雾、慢动作；
- 修仙世界纯对白场，无任何超自然可视事件。

触发误判：`XIANXIA_VFX_FALSE_POSITIVE` HARD FAIL。

---

# 3. Script Truth / Power-System Truth优先
本Skill可以设计**呈现方式**，不能改写力量体系。

禁止凭空新增：
- 剧本没有的境界；
- 新法宝、新技能、新属性；
- 新的克制关系；
- 新战果；
- 新的召唤物；
- 新的门派标志性颜色/图腾并把它当剧情事实。

如果剧本只写“韩立祭出飞剑”，允许设计：
- 飞剑如何抬起；
- 剑身如何受灵力驱动；
- 飞行路径与光迹；
- 风压/灰尘/环境反应；
- 飞剑回收状态。

但不能擅自写成：
- “七十二柄本命飞剑组成青元剑阵”，除非原文支持。

---

# 4. Effect Identity Bible｜修仙特效身份
每个重要角色/门派/核心技能，在当前项目建立稳定`effect_identity`，至少包含：
- `energy_family`：雷/火/风/水/冰/土/木/金/阴/阳/剑意/空间/魂等，必须来自剧本或已确认设定；
- `shape_language`：线、弧、环、符、剑迹、雾、流体、裂隙、几何阵纹等；
- `motion_signature`：收束、旋绕、直刺、扩散、坠落、脉冲、环流等；
- `material_feel`：电弧、火焰、雾、水墨、透明晶体、金属光、气流等；
- `palette_role`：只作为视觉区分，若剧本无颜色事实则是导演表现层，不升级为剧情设定；
- `edge_behavior`：锐利、柔化、破碎、墨晕、粒状；
- `intensity_range`；
- `residue_behavior`；
- `forbidden_drift[]`。

同一角色同一能力跨镜/跨卡不得突然从“细长剑气”变成“巨大火球”或无理由换色换材质。

触发：`VFX_IDENTITY_DRIFT`。

---

# 5. Xianxia VFX Atom｜法术可视动作原子
每一个关键修仙特效必须形成完整链：

`意图 → 施法动作/媒介 → 能量来源 → 成形过程 → 运动路径 → 命中/交互 → 力量反馈 → 环境响应 → 光照响应 → 残留 → 下一状态`

至少回答：
1. 谁施法；
2. 身体/手诀/兵器/符箓/法器先发生什么；
3. 能量从哪里出现，不能凭空随机贴在画面中央；
4. 形态怎样从无到有；
5. 往哪里移动；
6. 与目标/法阵/地面/空气如何交互；
7. 对手/物体如何受力或防御；
8. 周围风、尘、水、衣摆、植物、瓦片、灯光如何响应；
9. 特效结束后留下什么；
10. 下一镜从什么状态继续。

禁止：
- `释放炫酷法术`；
- `灵力爆发`；
- `满屏特效`；
- `双方对波`；
- `法阵启动`；

以上若没有视觉展开，不能进入最终Prompt。

---

# 6. Body-to-VFX Coupling｜身体动作与法术必须耦合
修仙动作不能变成“演员站桩，后期在手上贴光”。

除非剧本明确静止施法，默认：
- 身体重心变化先于/同步于法术；
- 手诀、指向、剑路、袖摆、步法与能量方向一致；
- 法术完成后身体有follow-through/recovery；
- 飞行/御剑中施法要保持运动，不突然悬停摆pose；
- 高速法术动作遵守V2.15动势连续，不因“读特效”全身冻结。

### 真人修仙模式
优先：
- 动作像真实演员能够完成的连贯身体语言；
- 手臂路线流动，但指尖/手诀有明确发力终点；
- 能量是动作的延伸，不是动作结束后才出现。

### 动画模式
可更夸张，但仍要求动作来源、方向、回收和相互反应清楚。

触发：`BODY_VFX_DECOUPLING`。

---

# 7. Environment Coupling｜法术必须和场景对话
关键法术默认至少有一种环境反馈，规模与能力匹配。

示例逻辑：
- 风：尘土、草叶、衣摆、雾气被卷动；
- 水：水面涟漪、雾化、水珠、湿地反射；
- 火：局部暖光、热扭曲、烟、焦痕（只有强度足够时）；
- 雷：瞬时冷白/蓝白照明、电弧在湿面/金属附近有可见反光；
- 冰：凝霜、冷雾、地面/物体表面结晶；
- 土/石：裂纹、碎屑、灰尘、局部隆起；
- 剑气：气流/尘线/衣摆响应，真正击中硬物才出现切痕；
- 空间：背景几何折曲、局部光线拉伸、边缘错位，而不是随机全画面液化。

环境反馈的目的：
> **给法术重量、方向、尺度和真实性。**

若重大法术只是一层漂浮粒子，不改变任何周围物理状态：`VFX_WORLD_INTERACTION_MISSING`。

---

# 8. Realm / Power / Scale Gate｜境界与视觉规模
建立VFX规模梯：
- `L0 TRACE`：微弱灵光、指尖、剑身、符面；
- `L1 PERSONAL`：护体、手持法术、小型飞剑/法器；
- `L2 LOCAL`：近身到小范围攻击/护盾/局部阵纹；
- `L3 AREA`：庭院、街巷、山洞级空间明显受影响；
- `L4 DOMAIN`：整段场景规则/空间发生变化；
- `L5 CELESTIAL`：雷劫、天象、超大法相/灾变级。

视觉规模必须服从：
- 剧本境界；
- 技能描述；
- 当前战术目的；
- 前后强度曲线。

禁止所有招式都满屏L4/L5。

如果低阶角色无剧情依据突然释放天象级特效：`REALM_SCALE_CONFLICT`。
如果所有法术同一大小/同一爆炸模板：`VFX_SCALE_MONOTONY`。

---

# 9. Spell Economy｜法术爽感来自层级，而不是堆粒子
推荐短段强度：
`预兆/微光 → 成形 → 第一有效法术 → 对手破解/反制 → 规模升级 → 关键大招/结果 → 余效`

关键原则：
- 低强度法术也要有清楚形态和用途；
- 真正大招保留独特轮廓和空间占比；
- 大招之前不要所有镜头都高亮爆炸；
- 同镜只保留1个主要视觉特效焦点，次要特效降层；
- 人脸、肢体、关键接触点不能被粒子完全遮掉。

触发：`VFX_OVERLOAD_OCCLUSION`。

---

# 10. Anti-Beam-Spam｜禁止“所有修仙=对波”
根据技能语义优先使用不同功能形态：
- 直线穿刺；
- 弧形斩击；
- 追踪飞剑；
- 多点阵列；
- 环形护盾；
- 地面阵法；
- 符箓触发；
- 牵引/束缚；
- 重力/空间扭曲；
- 雾/幻境；
- 召唤/法相；
- 近身武术+元素包裹；
- 环境借势。

只有剧本明确能量对撞时才做对波；对波也必须写：
`两股力量从哪里形成 → 如何进入同一交点 → 交界面怎样变化 → 谁被压退/破裂 → 环境怎样响应`。

无差别光束轰炸：`GENERIC_BEAM_SPAM`。

---

# 11. Chinese Visual Metaphor Gate｜东方视觉隐喻
允许从中国传统视觉文化中学习**抽象设计方法**，但禁止无脑复制任何单一作品的具体招式或镜头。

可用于：
- 阴阳、五行、天干地支、古代纹样的结构逻辑；
- 书法的起收、顿挫、飞白、连笔作为能量运动启发；
- 水墨的浓淡、晕染、留白作为力量密度启发；
- 山水构图的远近层级作为大型法术空间感；
- 青铜/符篆/篆刻的几何组织作为阵法视觉语法；
- 诗词意象作为“技能概念→视觉形态”的翻译桥。

但必须先问：
> 这个文化隐喻是否和角色、技能、门派、场景语义一致？

不一致就不用。

---

# 12. Render Mode Gate｜真人 / 3D动画 / 二维写意
读取Skill03的项目Render Mode。

## 12.1 LIVE_ACTION_REALISTIC_XIANXIA
重点：
- 真实光照、烟尘、衣物、地面、材质响应；
- 法术半透明度与真实环境受光；
- 角色动作始终有真实重心；
- 避免纯HUD图层、页游光污染；
- 大法术仍要有可见来源和空间尺度。

默认不突然变成二维动画。

## 12.2 3D_ANIMATION_XIANXIA
可更大胆：
- 形状抽象；
- 夸张拖影；
- 体积能量；
- 强景深/空间变形；
- 但角色空间和战斗因果不丢。

## 12.3 INK / 2D EXPRESSIVE XIANXIA
允许：
- 高反差墨色；
- 大色块；
- 线稿/笔触拖影；
- 短暂黑白或留白；
- 人体/兵器运动被压缩成明确动势线；
- 一拍一/一拍二式节奏感的**视觉等价表达**。

最终Prompt不写“12帧/24帧”要求模型机械降帧，而写：
`爆发瞬间短暂采用更密集的动作变化和高反差笔触，下一拍立即回到正常运动连续性。`

## 12.4 HYBRID_3D_INK
只有母Visual Bible允许时使用。
可设计：
`现实/三维空间 → 通过明确视觉桥（卷曲、墨迹吞没、阵纹扩散等）过渡到写意空间 → 完成关键法术 → 再沿同一桥返回`。

禁止无过渡突然整画面换风格。
触发：`STYLE_DIMENSION_JUMP_WITHOUT_BRIDGE`。

---

# 13. Animated Expressive Beat｜动画式炫酷关键拍
从高水平国风动画学习的是**强调拍的逻辑**，不是复制画面。

一个关键大招可以有：
1. 正常空间建立；
2. 动作加速/聚力；
3. 接触或力量爆发瞬间，画面短暂简化为高反差形状、墨线、色块、负空间；
4. 立即回到正常空间；
5. 看见真实结果和余效。

用途：
- 强调速度差；
- 强调境界压制；
- 强调技能的独特视觉身份；
- 给大招一个“只有这一招才有”的记忆点。

不能：
- 每招都切水墨；
- 用风格切换掩盖动作逻辑；
- 特效爆发后看不到结果。

---

# 14. 专项模块

## 14.1 Flying Sword / 御剑
必须写：
`起剑 → 朝向 → 加速路径 → 转向方式 → 目标反应 → 接触/落空 → 回收/悬停/坠落状态`

飞剑不能：
- 无轨迹瞬移；
- 每镜数量变化；
- 攻击后无回收/去向；
- 穿过人物身体但没有结果。

## 14.2 Talisman / 符箓
`取符/抛符/贴符/掐诀 → 符面纹路依次亮起 → 纸张/灰烬/光纹变化 → 功能发生 → 余灰/残符/阵纹状态`

## 14.3 Formation / 阵法
`阵眼/节点出现 → 纹路按路径连通 → 范围建立 → 边界/高度/覆盖对象明确 → 功能生效 → 阵法持续或破裂状态`

禁止一秒钟地面突然完整出现巨大随机曼陀罗。

## 14.4 Barrier / 护盾/结界
要有：
- 边界；
- 厚薄/材质；
- 受击位置；
- 力量沿表面如何传播；
- 裂纹/波纹/恢复；
- 最终是否破裂。

## 14.5 Movement Art / 遁术/身法
不是普通“瞬移特效”。
必须定义：
- 起步/消失条件；
- 方向；
- 是否留下残影/尘线/光迹；
- 落点；
- 到达后的动势；
- 不能跨过不可解释的障碍/距离。

## 14.6 Spirit Beast / 法相/召唤物
建立：
- 出现来源；
- 体积层级；
- 与角色/地面的尺度关系；
- 独立动作；
- 接触与遮挡；
- 消散/回收状态。

## 14.7 Domain / 幻境 / 空间术
必须保留至少1—2个方向锚点，避免观众失去空间：
- 原人物位置；
- 地面/门/山体/法阵中心等确认锚点。

空间变化要有桥，不随机每镜换世界。

## 14.8 Breakthrough / 雷劫
按阶段：
`预兆 → 天地环境变化 → 能量聚集 → 第一轮冲击 → 人物承受/抵抗 → 规模升级 → 结果/失败/余波`

不可直接“天雷一闪人物升级”。

---

# 15. Xianxia VFX Continuity Ledger｜特效连续性账本
必须跨镜/跨卡保存：
- active formation；
- barrier damage；
- number/state of flying swords；
- active summon；
- persistent aura；
- burning talisman / residue；
- lingering smoke/dust/frost/fire/water；
- terrain damage；
- realm/buff/debuff状态；
- effect motion vector；
- effect world anchor。

A卡末阵法仍亮，B卡开镜不能消失。
飞剑A卡末在角色右前方悬停，B卡不能重新从剑鞘飞出。

触发：`XIANXIA_VFX_STATE_RESET`。

---

# 16. 与Skill13动作导演的接口
若同一段既有近身打斗又有仙法：

Skill13负责：
- 人体攻防；
- 武器路径；
- 受击身态；
- momentum / contact topology；
- 防穿帮。

Skill13X负责：
- 能量/法术/法器的形成与路径；
- VFX和身体动作的耦合；
- 环境/光照/残留；
- 修仙力量体系一致性。

二者共享：
- world positions；
- action phase；
- target/contact moment；
- end state。

禁止Skill13写“拳击中了”，Skill13X却让法术提前爆炸导致时序冲突。
触发：`PHYSICAL_VFX_TIMING_CONFLICT`。

---

# 17. 与Skill11/12摄影的接口
Skill11必须知道：
- 观众必须看见的VFX源头；
- 关键形态轮廓；
- 目标/碰撞点；
- 环境反馈；
- 大招的规模变化。

Skill12必须保证：
- 法术是场景里的真实光源时，人物和环境受光同步；
- 透明/体积特效不把人物脸和手完全盖掉；
- 高速特效仍有自然运动模糊；
- 复杂VFX时摄影机更克制；
- 风尘/烟雾不遮住关键施法动作和接触点。

---

# 18. 输出给Skill14
当`XIANXIA_VFX_ACTIVE`时必须提供：
- `xianxia_activation_evidence`；
- `xianxia_power_system_constraints`；
- `effect_identity_by_actor_or_skill`；
- `xianxia_vfx_atoms[]`；
- `vfx_scale_plan`；
- `environment_coupling_plan`；
- `xianxia_vfx_continuity_ledger`；
- `shot_xianxia_vfx_bindings[]`；
- `seedance_xianxia_vfx_text_source`；
- `render_mode_vfx_delta`。

当SKIP时只输出：
- `xianxia_vfx_active=false`；
- `skip_reason`。

**SKIP时Skill14不得往Prompt里补任何修仙特效词。**

---

# 19. Seedance最终语言原则
最终语言按：

`人物动作 → 能量出现位置 → 形态 → 路径 → 目标 → 接触/作用 → 环境反馈 → 余效/下一状态`

### 不推荐
`韩立施展炫酷雷法，雷电炸裂全场。`

### 推荐结构示例
`韩立右手掐诀抬到胸前，指尖先出现细小蓝白电弧，电弧沿前臂向掌心聚集成一束不规则雷光；他向前送掌时雷光沿视线方向直射地面阵眼，击中后阵纹从中心向外依次亮起，附近碎石轻震，冷白电光短暂照亮他的脸和衣袖。雷光消失后，地面阵纹仍保持微亮。`

具体技能事实必须由剧本提供，本示例只说明语法。

---

# 20. HARD FAIL
- `XIANXIA_VFX_FALSE_POSITIVE`：非修仙/无修仙特效事件却启动；
- `XIANXIA_VFX_MISSED_TRIGGER`：明确修仙特效事件却被跳过；
- `POWER_SYSTEM_DRIFT`：新增/改写境界、属性、法宝、克制；
- `REALM_SCALE_CONFLICT`：特效规模与境界/剧本明显冲突；
- `VFX_IDENTITY_DRIFT`：同能力跨镜形态/颜色/材质无因漂移；
- `BODY_VFX_DECOUPLING`：人物站桩、后期贴光，动作与法术无关系；
- `VFX_WORLD_INTERACTION_MISSING`：重大法术无环境/材质反馈；
- `VFX_SCALE_MONOTONY`：所有法术同一规模；
- `GENERIC_BEAM_SPAM`：修仙打斗退化为无差别光束对轰；
- `VFX_OVERLOAD_OCCLUSION`：粒子/辉光遮掉人物、手诀、接触点；
- `STYLE_DIMENSION_JUMP_WITHOUT_BRIDGE`：三维/真人与二维写意无过渡乱切；
- `XIANXIA_VFX_STATE_RESET`：阵法/飞剑/护盾/余效跨镜重置；
- `PHYSICAL_VFX_TIMING_CONFLICT`：人体动作与法术接触时序互相矛盾；
- `SPELL_WITHOUT_SOURCE`：关键法术无施法者/媒介/来源；
- `SPELL_WITHOUT_PATH`：关键法术无运动路径直接命中；
- `SPELL_RESULT_WITHOUT_CONTACT`：没有命中/作用过程直接跳结果；
- `FX_LIGHTING_MISMATCH`：强发光法术不影响附近人物/环境受光；
- `VFX_RESIDUE_ERASURE`：明确余效下一镜无因消失。

HARD FAIL不得被Skill16评分平均。

---

# 21. 自检句
每个ACTIVE片段交付前必须能回答：

1. 这是修仙特效，还是只是“古装+光污染”？
2. 人物为什么这样施法，身体动作和法术方向是否一致？
3. 法术从哪里出现、怎么成形、怎么移动、打到哪里？
4. 场景有没有对这股力量作出真实反馈？
5. 下一镜阵法/飞剑/余光/地面破坏是否继承？
6. 这个大招是否因为前面的规模对比而显得更大？
7. 如果没有当前修仙特效事件，Skill是否确实SKIP？

任一关键答案不明确，不得PASS。

# 22. V2.17 Additive Interface｜Skill13Y Physical Response Chain
本节不改变V2.16双Gate、Power-System Truth、Realm/Scale Gate或VFX Continuity。

当`xianxia_vfx_active=true`：
- Skill13X继续拥有法术来源、形态、路径、作用、规模与余效真相；
- Skill13Y只消费已经确认的`environment_coupling / light_response / residue`，补足衣物、头发、尘雾水草木等二级响应和物理必然同期声；
- Skill13Y不得把反馈规模升级，不得发明第二套能量形态。

当`xianxia_vfx_active=false`：
- Skill13Y必须保持纯净，不得添加灵光、仙气、阵纹、飞剑光轨或其它修仙VFX。

# 23. V2.18 Additive：VFX Readability Budget
本节不改变V2.16双Gate、力量体系、VFX Atom或结果所有权，只约束“特效如何不抢掉剧情”。

## 23.1 四层特效责任
每个ACTIVE镜头按需要分级：
- `PRIMARY_EFFECT`：当前剧情必须读懂的法术/效果核心；
- `SECONDARY_EFFECT`：辅助形态、轨迹或能量结构；
- `ENVIRONMENT_EFFECT`：尘、雾、水、草木、碎石、局部受光等世界反馈；
- `RESIDUAL_EFFECT`：余辉、焦痕、残烟、悬浮物回落、护盾裂纹等持续状态。

默认只有一个Primary Effect。Secondary/Environment不得与人物关键动作、脸、手诀、武器、Contact Read Point争夺第一注意力。

## 23.2 Scale × Shot Responsibility
- 远景/大远景：优先交代法术范围、方向、人物与尺度关系；
- 中景/全景：优先交代施法者、目标、身体动作与路径关系；
- 近景/特写：只在需要看清材质、手诀、法器接触、损伤或关键证据时使用。

禁止为了“炫”在特写里硬塞本应靠远景交代的超大范围信息。

## 23.3 Occlusion Budget
任何粒子、辉光、碎石、烟雾、剑阵、光轨必须服从Skill11X的`occlusion_policy`。
关键剧情被遮挡：`VFX_READABILITY_OVERLOAD` HARD FAIL。

## 23.4 模型语言证据
来自外部案例的“灵性光丝/热空气扭曲/空间碎片”等词可进入VFX词汇候选，但只有Skill06X验证后才能作为Model Truth硬规则；未验证时仍以材质、运动、尺度、来源、路径和环境反馈为主。


## V2.19.3 Style Matrix Interface
- Skill13X读取Skill03X的WORLD_LEVEL与CONDITIONAL_LOOK_BUDGET，但这两个字段不能替代修仙VFX双Gate。
- L3/L4只提高“允许的VFX/神性光规模上限”，不能在无剧情法术事件时自动生成灵气、飞剑、粒子或能量。
- VFX_PRIMARY默认最多1个；Secondary 0–2；重大VFX必须保留Environment Response与Residual Effect。
- 任何特效不得遮挡人物脸、手诀、兵器主体、Contact Read Point、法术来源和命中结果。
- 参考视频中的金色灵粒、飞剑轨迹、水花拖尾、柔和辉光属于Conditional Look词汇，不是全剧常驻装饰。
