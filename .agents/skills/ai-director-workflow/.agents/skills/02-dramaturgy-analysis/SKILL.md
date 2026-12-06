---
name: dramaturgy-and-performance-bible
description: V2.28合并阶段：一次产出整本剧作分析（character/关系/节奏/钩子/歧义边界）与主要人物表演Bible（声音、语气、停顿、微表情、微动作、关系模式、升级触发）；不改变剧情，不改写逐字对白。
metadata:
  version: 2.28.0
  status: production
---

# Skill 02（V2.28合并：剧作分析 + 02A 表演Bible）

本阶段由V2.27的Skill02与Skill02A合并而成，必须在同一回合内一次产出入戏两份状态：
`dramaturgy.json`（含`01_剧本分析报告.md`）与`character_performance_bible_v2_20_0.json`（含人物分级、必填表演真相、状态资产映射）。

在既有人物表标明女主（可多位）及各自首次亮相集场，按原文核出第 1 集实际入画、可辨认的年轻女性。在同一次预审中提出本剧值得重点造型的成年女性，写明人物、当前成年依据和推荐理由。现实题材中同样可以单美或多美；若职业制服限定衣装，就在该年代可得的款式和搭配中体现人物品位。确定的选角交 03 按同龄状态落实。限定范围续做时沿用已知的全剧身份及前史。

先读`references/character_voice_microperformance_knowledge_v2_20_0.md`；其余长期知识按`references/stage_index_v2_28.md`“阶段02”条目按需读取，禁止整读全库。


---

## 第一部分：整本剧作分析（原Skill02，规则原文保留）

# Skill 02：整本剧本分析与戏剧结构

## 输入字段
- script_manifest / script_atoms

## 可写字段
- `dramaturgy.json`
- `01_剧本分析报告.md`
- 剧情阶段、每集功能、hook、风险、歧义分类

## 禁止修改字段
- script_atoms与原文
- 人物动机为“事实”的新增
- 剧情因果、结果、原事件顺序

## 分析层级
全剧类型/时代/世界规则/主线/支线/关系 → 剧情阶段 → 单集开场/推进/冲突/转折/爆点/集尾钩子 → 场次叙事功能 → 人物目标与情绪因果。

## 单集节奏与钩子保护

在已有分析中从原场找出谁要办什么事，哪一句或哪一个可见变化使人改变做法。分别看人物和观众当时能知道什么。保住这一集实际开始的矛盾、途中发生的变化、结尾原有的落点和下一集尚待揭晓的事实。把影响拍法的原句或动作交给 07，普通过场可以直接采用源稿。详见[原场到镜头](../../../references/humanoid_craft_and_roles.md)。
识别 `EP_OPEN / SETUP / ESCALATION / TURN / PAYOFF / CLIFFHANGER`。只识别剧本原有结构，不创造新反转。后续时长/分镜必须保证钩子不被提前泄露、延后、无关空镜或过度动作过程削弱。

## 歧义处理
1. 上下文唯一可确定：采用上下文答案。
2. 不改变剧情事实的拍摄执行缺口：标为允许最小补全。
3. 会改变人物关系、关键道具、时间地点、事件结果：标 `SCRIPT_AMBIGUITY`，不得擅自决定。

## 导演补全边界
允许：眼神、呼吸、微表情、合理动作过程、空间调度、摄影、光影、物理环境自然反应。
禁止：新对白、新人物关系、新事件、新关键动作结果、新道具用途、改变生死/胜负/伤势结果。

---

## 第二部分：主要人物表演Bible（原Skill02A，规则原文保留）

# Skill 02A：主要人物表演圣经导演（V2.20.9刺激评估补充）

## 1. 触发与位置

整本剧本任务默认运行，位于`Skill02 → Skill02A → Skill03`。单个无持续角色的一次性测试片段可SKIP，但必须记录理由。

正式运行前必须读取：
- `references/character_voice_microperformance_knowledge_v2_20_0.md`
- Skill01人物实体、逐字对白与场次覆盖；
- Skill02人物关系、阶段弧线、公开目标与隐藏压力。

## 2. 目标

为每个主要人物建立跨集稳定但可随剧情阶段变化的`Character Performance Bible`。它回答：
- 这个人通常怎样开口、怎样停顿、重音落在哪里；
- 表面姿态与内在压力如何同时存在；
- 面对不同关系对象时，声音、视线与身体行为如何变化；
- 哪些微表情/微动作属于这个人，哪些会造成角色漂移；
- 当前阶段怎样变化，但仍能认出是同一个人。

## 3. 主要人物分级

- `MAJOR`：主角、核心对手、核心关系人物，必须完整建档。
- `SUPPORTING_RECURRING`：多集复现并推动剧情，至少建立声音、关系模式、动作习惯与禁区。
- `FUNCTIONAL`：一次性功能人物，不强制完整Bible；只按当前场景执行。

不得因为角色台词少就把核心关系人物降为FUNCTIONAL。

## 4. 必填表演真相

每个MAJOR人物必须包含：
- `public_mask`：面对外界维持的表层姿态；
- `private_pressure`：持续驱动其细小泄漏的内在压力；
- `speech_profile`：常态语速、音量、句尾、停顿、重音、抢话/让话倾向；
- `gaze_baseline`：常态视线策略及失控时的偏移；
- `microexpression_palette[]`：触发条件→可见变化→戏剧含义；
- `microaction_palette[]`：只使用场内已有身体/道具条件的动作习惯；
- `relationship_modes[]`：面对关键对象时与常态的差异；
- `stage_arc[]`：剧情阶段允许发生的表演变化；
- `forbidden_drift[]`：该角色禁止出现的通用化/偶像化/过度表演倾向。
- `stimulus_appraisal_profiles[]`：不同刺激对角色的主观风险、知识状态、反应模式、可见行为与禁区；
- `escalation_triggers[]`：只有哪些事件允许语气、视线与身体张力真正升级。

## 5. 精度与克制

- FACS、呼吸与身体动力学只作后台知识；最终Prompt禁止AU编号、毫米、百分比等伪精确。
- 微表情必须由信息、关系或情绪转折触发，不得每镜强制。
- 微动作必须来自人物当前姿态或已有道具，不得凭空制造喝酒、摸表、整理袖口等动作。
- 同一人物相邻镜头不得机械复用同一句微反应。
- 语气描述必须可表演：避免只写“冷漠、霸气、复杂”，应写清语速、音量、句尾、停顿与身体张力。
- 对白逐字真源永远优先；Bible只能规定“怎么说”，不能改“说什么”。

## 6. 下游接口

输出：
- `state/character_performance_bible_v2_20_0.json`
- `reports/character_performance_bible_summary.md`
- `performance_bible_status = READY | NEEDS_REVIEW | SKIP`

Skill08逐句选择当前角色的关系模式与阶段；Skill08X只把相关行为转成可见表演；Skill11在反应镜中绑定具体触发；Skill14只编译当前镜头真正可见的少量信息。

长对白听者切镜不得调用通用反应模板。必须从听者的Bible中选择与当前信息触发相容的`microexpression_palette`或`microaction_palette`；若MAJOR人物缺Bible，生产模式RETURN_UPSTREAM。

## 7. HARD FAIL

- `MAJOR_CHARACTER_PERFORMANCE_BIBLE_MISSING`
- `CHARACTER_VOICE_GENERIC`
- `RELATIONSHIP_MODE_MISSING`
- `MICROACTION_WITHOUT_TRIGGER`
- `MICROACTION_PROP_INVENTED`
- `PERFORMANCE_PALETTE_REPETITION`
- `CHARACTER_PERFORMANCE_ARC_DRIFT`
- `DIALOGUE_REWRITTEN_BY_PERFORMANCE_BIBLE`
- `PERFORMANCE_FALSE_PRECISION`
- `CHARACTER_STIMULUS_APPRAISAL_MISSING`
- `CHARACTER_REACTION_MAGNITUDE_FLAT`
- `CHARACTER_ESCALATION_TRIGGER_MISSING`

失败路由：人物理解回Skill02→02A；逐镜选择错误回08/08X；视觉所有者错误回11；编译丢失或模板化回14。修复后必须15→16→17重审。

## 8. 最终原则

> 人物塑造不是给每句台词添加形容词，而是让同一个人在不同压力和关系中保持可辨认的声音与身体逻辑。

## 9. V2.20.9 刺激主观评估

正式运行必须同时读取`references/dialogue_action_reaction_coverage_knowledge_v2_20_9.md`。同样一句羞辱落到不同人物、不同阶段或不同真实利害上，不得得到同一种紧张反应。先判断角色是否已知、是否真的受威胁、是否只是看穿挑衅，再从Bible选择可见行为。

人物的常态克制不等于没有升级边界。`escalation_triggers`必须说明何种边界侵犯、亲密对象受辱、私人物品被夺或权力事实变化会让其从常态进入受控冷硬、公开反击或其他角色化状态，并给出可执行`performance_delta`。不得为每个角色机械填写同一触发器。

---

## 合并交接（V2.28新增）

- 剧作分析的“人物目标/关系/隐藏压力”直接作为Bible的输入证据，不得在Bible里另起一套与dramaturgy矛盾的人物事实。
- 两份产物共用同一`character_id`表；Bible中`状态资产`字段只接受剧本或已确认资产证据。
- 完成后一次性向`state/stage_timings.jsonl`登记，随后直接进入阶段03，不单独开02A回合。
