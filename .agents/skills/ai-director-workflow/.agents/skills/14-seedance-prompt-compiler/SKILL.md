---
name: seedance-prompt-compiler
description: 把已锁定的剧本、表演、空间、分镜、摄影、动作/VFX编译为V2.21.0完整双区raw卡，再经强制enforcer与资产finalizer生成正式Prompt；禁止直接交付raw或格式漂移。
metadata:
  version: 2.21.0
  status: production
---

V2.28接入：本阶段规则不变；只读取`references/stage_index_v2_28.md`中“本阶段”条目列出的文件，不再整读pacing/md_first_layout原文（其首次涉及阶段读取一次后作为常驻）。


时长/分片/镜长唯一依据：`references/pacing_v21.md`（V2.27.0全文有效，见stage_index“通用契约”）。本行不再复述。

V2.31.0（Humanoid V1.7.0）现行口径：分镜组织沿用《五岁兽语奶包》节奏修订基准，按完整表达、动作任务、信息到达及反应选择镜头与切点；同一人自然连说的短句可同镜，不按标点或固定秒数机械拆镜；每镜明确拍谁/拍什么、景别与必要动作；原声连续、台词逐字保留、原场次边界保留。中文对白按 6.0 字/秒估时（计划区间 5.2–6.4），成镜实测单镜不超过 7.0 字/秒、≥18 字对白镜均速不低于 4.6 字/秒；>10 秒镜头 0 容忍、>7 秒镜头 ≤15%、均镜 ≤5.0 秒；≥36 字的长对话在同一片段内拆成 2–3 个 3–6 秒镜头，续说镜重申说话人，不在片段之间切断句子。每片 4–30 秒（Seedance 2.5）或 4–15 秒（2.0）整数秒；约 500 字原文对应约 60 秒为软预算。详见技能包根 `references/pacing_v21.md`（V2.31.0）与 `references/humanoid_live_action.md`。

2026-11-03免站位图规则：单人或双人的一场完整戏在30秒内结束时，直接改用文字站位锁定，不生成站位图；在对应片段写`站位锁定：第N集｜人物位置关系。`，N取真实集数。站位需求记NONE、layout_id=null，不填待生成，不列站位图CH引用；长戏拆出的30秒小段不适用。具体判定见`references/md_first_layout_v2_26.md`。


# Skill 14：Seedance Prompt Compiler

从 11 的[逐镜人物分配](../../../references/cast-coverage.md)编入每片段的角色声明，每镜首次出现的人名后紧贴其状态 CH。检查反打、照片和下一片的重入，段首及其他镜头的引用只能证明各自位置。

先完整读取项目根 references/output_format_v2_21_0.md、references/current_rules_v2_21_0.md 与 references/prompt_control_budget_knowledge.md。

## 光影质感替换与格式不变

光影与画面质感只执行技能包根`references/lighting_material_v21.md`：旧光影/DI/质感词串停用，新规则替换其内容，原模板字段与格式保持。03定质感，12定逐镜受光，14编入原前缀和镜头正文，18只读保留；不恢复二代完整流程或站位图制作。

原前缀容纳新版氛围/质感/视觉定义；逐镜光影自然融入原镜头正文。每片首个相关光影句自足承接当前主色与亮暗，后镜具体写受光和必要变化。不得搬入二代多栏字段或参数母版，不改变任何模板行；镜长现在按本次明确采用的v21时长规则执行。

## 输入与不可修改项

读取Skill01原文/UID、05时长、02A/08/08X表演、09/10/10A/10B空间状态、10C母锚状态、11/11X镜头信息、12摄影、13/13X动作VFX及04X资产Registry。不得修改剧情事实、逐字对白、事件顺序、visual/audio owner、world位置、动作结果或卡级Natural Runtime。

## 唯一正式结构

每个A/B/C保持完整双区卡：

    第X集｜场X-X｜片段X-XA

    【剧本核对区｜不参与抽卡】
    本片段对应原文：
    <直接逐字原文>

    分镜原文映射：
    镜头1：<本镜对应逐字原文>

    抽卡时长：N秒

    ━━━━━━━━━━━━━━━━

    【Seedance直接执行区｜整段复制】
    X-XA
    前缀：全程无BGM，无字幕。<完整视觉与当前项目画幅>
    固定场景锚点：<需要时>
    站位锁定：<绝对物理关系与同卡继承>
    开镜状态锚点：<连续卡必填>

    时长：X秒
    镜头1：<自包含执行正文>

取消所有星号和九星分镜分隔行。每镜保留独立时长行和紧随其后的镜头行。逐镜正时长可带小数，精确合计为整数抽卡时长。起止时间码由派生视图累计。

## 核对区

- 本片段对应原文只放该卡直接逐字原文，不含locator、行号、atom/chunk ID或资产标签。
- 分镜原文映射逐镜直接放逐字原文内容，不用代码、行号或摘要。
- 抽卡时长只在核对区；逐镜时长只在直接执行区。
- 核对区不受资产绑定、格式enforcer或摄影润色影响。

## 直接执行区自包含

删除核对区后，Seedance仅看直接区也必须知道人物在哪里、上一卡完成到哪、每镜谁做什么、谁说什么、怎样拍以及本镜收点。禁止“按原文/根据原文/见上文/同上”等跨区引用。

前缀每卡完整复用新版项目质感核心、画幅与当前必要约束，具体人物受光编入镜头正文。环境灯位连续，符合v21条件的女频男女主可用无对应实景灯具的相容造型光。取消旧质感长前缀和固定数值表，不改前缀/镜头等原字段。

每镜编译Skill11/12的起幅、单一路径、落幅、视觉主人、景别、焦点/遮挡、角色化表演和事件收点。固定镜也说明固定理由；不得泄露后台字段或堆无控制价值的数字。

按[Humanoid 仿真人分镜](../../../references/humanoid_live_action.md)在每镜首个可见动作旁点名和绑定，使用 `visible_asset_refs` 核对该镜当前 CH/PR。短镜头也要写完整主体、关键动作及结果。靠前一镜或站位图才能理解的“他/她”和画外声标签不能代替实际镜头用图。

## 空间锚点与继承

- 固定场景锚点、站位锁定、连续卡开镜状态锚点依次位于镜头1前。
- 站位锁定用场景中心、邻座/正对/入口/纵深等自然物理关系，不用screen side作永久座位。
- 同卡多镜明确继承位置、朝向、手部、道具、视线、接触和动作phase；只有镜内拍到的合法变化才更新。
- B/C卡开镜状态绝对重申上一卡terminal，禁止只写“延续上一卡”。
- Gate=REQUIRED时Master Anchor与同源景别组必须CONFIRMED；视觉Anchor不得覆盖文字Canonical。

## 对白、表演与4:1

- 一般对白说话人、冒号后的台词、引号内对白均保持零资产标签和逐字内容。
- 一句完整原话只在一条编号分镜中写一次，现场/OS/VO及标点保持；画面切换按剧情选择，原声连续，不因固定秒数拆镜或重复引文。
- 原声连续跨镜的听者镜明确实际说话人继续、视觉主体不说话且口型相容；必要反应按信息到达同期，不重复起声。
- CLEAN_SINGLE编译为单人近景/单人反应近景且零关系前景；RELATIONSHIP_SINGLE写当前对子唯一虚焦肩背、两人命名视线轴与同侧机位。
- 不把未入画群体行为塞进单人镜；不因4:1改变正确visual owner。

## 动作、VFX与声音

动作镜按人物动作→攻击/VFX来源→成形/路径→接触/作用→人物/环境结果→余效/下一状态编译。关键接触点与结果可读，下一镜从当前phase继续。Skill13X SKIP时不得注入仙气、法阵、飞剑光轨等修仙特效。

前缀首句固定为“全程无BGM，无字幕。”。保留原稿已有的对白、OS/VO、剧情声和与画面相符的必要同期声。源指定的场内信息按实际载体编译；后期字幕留在制作记录。

## Prompt Control Budget

永不删：剧本事实、逐字对白、固定/人物/开镜锚点、关键动作/接触/VFX因果、必要反应、持续状态和当前镜头核心信息。

依次可删：重复氛围词、同义风格词、无价值数字、无动机视觉缺陷、非必要二级运动/同期声、模型可稳定推断背景。目标是每个留下的约束都有任务。

## 资产后置绑定

Skill14只写raw卡，不依赖LLM自行补tag。资产finalizer只扫描直接执行区，对Registry中每次非台词显式出现后置绑定CH/SC/PR/SE；保护核对区、一般对白和Rendered Text；必须幂等。

当前项目画幅通过--aspect显式传入。参考视频、其他项目Profile和历史fixture无权决定画幅。

## 强制机械顺序

1. 生成 *.raw.md、asset_inventory及所需账本。
2. enforce_split_dialogue_owner.py。
3. v21停用enforce_long_dialogue_reaction_cut.py的10秒自动拆句/补反应生产步骤；05/08/11预先完成自然镜长与完整语意的原声分配，14只读编译，不按字数重切。
4. enforce_speaker_first_large_scale_v2_20_11.py。
5. rebalance_single_relation_coverage_v2_20_11.py。
6. enforce_clean_single_closeup_v2_20_6.py。
7. enforce_current_exchange_pair_v2_20_8.py。
8. enforce_dialogue_action_reaction_coverage_v2_20_9.py。
9. enforce_compact_shot_format_v2_21_0.py --apply。
10. finalize_seedance_prompt.py；多卡可用finalize_seedance_prompts_batch_v2_21_0.py。

任何creative Gate失败必须回上游，finalizer不得自行发明反应或关系人物。只有final文件进入交付；raw/cache不进入ZIP。

## 编译前后Schema Gate

- 双区、逐字原文、逐镜映射、卡级时长、片段号、完整前缀与唯一正式Prompt存在。
- 必需锚点在镜头1前且非空；连续卡绝对开镜状态存在。
- 镜头号连续，时长紧贴镜头行，保留核准的小数秒并精确合计到整数片长。
- 直接区剧情自包含，无locator、raw坐标、UID、JSON/YAML、QA/Skill字段、时间码或后台枚举。
- 对白和Rendered Text未被资产污染；已登记资产全部绑定，binding_coverage=1.0。
- finalizer exit code=0；V2.21格式QA PASS。

失败码与路由见 references/hard_fail_registry_v2_21_0.md。不能明确回答“只看当前直接区即可独立执行”时不得PASS。

直接Prompt表演按技能包根`references/character_state_emotion_execution_v2_23_0.md`的“2026-11-05直接Prompt表演核验修正”填写逐镜`direct_prompt_selection`；不以表演标头数量作为产出配额，不为了门禁补无来源情绪套话。
