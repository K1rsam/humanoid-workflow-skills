---
name: 06x-reference-parameter-lab
description: 用控制变量实验验证视觉、摄影、风格或VFX控制对当前模型是否稳定有效，建立Model Truth证据；仅在明确校准请求、模型变更或反复失控时启用。
metadata:
  version: 2.18.0
  position: conditional-side-loop-after-skill06-or-independent-calibration
  status: production-conditional
---

# Skill 06X：Reference Parameter Lab / Model Visual Calibration（V2.18）

## 0. 定位
本Skill不是新的“提示词词典”，也不是每次跑剧本都必须执行的主链路节点。

它只负责回答：
> **某个候选视觉控制，在指定模型/版本/接口下，是否能重复地产生目标可见结果？**

它建立的是`MODEL_TRUTH`，而不是改写`CINEMATIC_TRUTH`。

- `CINEMATIC_TRUTH`：摄影、表演、构图、物理、叙事上“应该怎样”。
- `MODEL_TRUTH`：当前模型实际上“稳定能做到怎样、怎样写更容易做到”。

最终编译器只使用二者的交集。任何Model Truth都不得覆盖剧本真源、项目锁定风格、空间真相、动作结果和既有硬规则。

---

# 1. Activation Gate｜什么时候启动
仅以下情况启动：
- 用户明确要求验证某个提示词/摄影参数/风格控制；
- 新模型、模型版本或平台接口变化，需要重新标定；
- 外部案例提出新的“神词/参数规律”，准备判断能否进入正式知识库；
- 真实抽卡反复出现某类失控，需要做针对性A/B测试；
- 已有B级规则需要补证据升级。

普通项目生产默认：
`REFERENCE_PARAMETER_LAB_SKIPPED: no_calibration_request`

**不得因为存在Skill06X就拖慢每个项目。**

---

# 2. Test Scope必须先锁定
每个实验必须记录：
- `model_family`
- `model_version_or_date`
- `platform/interface`
- `aspect_ratio`
- `candidate_rule`
- `target_visible_consequence`
- `test_mode`

若模型版本/接口未知，证据最多只能到B级，不能升级为跨版本通用规则。

---

# 3. Controlled Experiment Contract｜控制变量实验契约
实验前必须声明：

## 3.1 Controlled Factor
本轮唯一主动改变的变量或语义，例如：
- 广角/标准/长焦语义；
- “浅景深”与“前中后景都可读”；
- 体积雾强弱；
- 一个构图策略；
- 一个VFX材质/运动词；
- 参数数字 vs 可见结果自然语言。

## 3.2 Locked Variables
除实验变量外尽量固定：
- 角色UID/身份；
- 服装；
- 场景；
- 道具；
- Blocking；
- 表演Beat；
- 光源；
- Render Mode；
- 画幅；
- 关键环境状态。

## 3.3 Declared Dependent Compensation
有些实验为了维持目标画面，允许一个**预先声明的依赖补偿量**变化，但它不能被误判为独立结果。

例如测试焦段时必须明确选择：
- `FIXED_CAMERA_POSITION`：机位位置固定，观察视角/主体大小变化；或
- `FIXED_FRAMING`：主体景别固定，允许摄影机距离作为依赖补偿变化，观察透视/背景尺度变化。

不能一边改焦段、一边无记录地改机位、曝光、主体身份和背景，再把差异全归因于焦段。

---

# 4. Repetition Requirement｜可重复才算证据
同一候选规则至少需要两次独立重复趋势，才允许进入可用规则层。

推荐：
- 每个condition至少2个seed/抽卡；
- 高风险/高价值规则优先3次以上；
- 若结果只出现一次，最多标记为`INSPIRATION`。

评估看的是**趋势重复性**，不是哪张最漂亮。

---

# 5. Visible Consequence Observation｜只记录观众看得到的差异
每个结果至少记录：
- 主体身份是否稳定；
- 构图/景别是否稳定；
- 透视与背景尺度；
- 焦点与信息层可读性；
- 运动可读性；
- 光影/材质/色彩实际变化；
- VFX空间尺度与遮挡；
- 非目标副作用。

禁止用“更电影、更高级、更有质感”作为唯一证据。
必须展开成可观察结果。

---

# 6. Confound Detector｜混杂变量检测
若出现以下无计划变化，必须记录：
- `IDENTITY_DRIFT`
- `WARDROBE_DRIFT`
- `CAMERA_DISTANCE_DRIFT`
- `BLOCKING_DRIFT`
- `EXPOSURE_LIGHT_DRIFT`
- `BACKGROUND_DRIFT`
- `COMPOSITION_DRIFT`
- `PERFORMANCE_DRIFT`
- `VFX_SCALE_DRIFT`

若混杂变量足以解释目标差异：
`TEST_INVALIDATED_BY_CONFOUND`

不得把该结果升级为规则。

---

# 7. Evidence Grade｜证据分级

## A — VERIFIED
- 多次可重复；
- 混杂受控；
- 可见结果与候选规则一致；
- 模型/版本/接口范围明确。

可进入正式`MODEL_TRUTH_REGISTRY`。

## B — PROBABLE
- 有重复趋势；
- 仍有轻微不稳定或样本不足。

可作为辅助控制，但Skill14必须优先同时写目标可见结果，不能只依赖该术语/数字。

## C — INSPIRATION
- 偶然漂亮；
- 不可稳定复现；或
- 混杂过多。

只进入灵感池，不进入正式规则。

## D — REJECTED
- 无稳定效果；
- 副作用大于收益；
- 与目标可见结果经常相反。

默认不进入生产Prompt。

---

# 8. Model Truth Registry｜正式登记
每条规则至少保存：
- `rule_id`
- `model_scope`
- `candidate_instruction`
- `target_visible_consequence`
- `evidence_grade`
- `repeat_count`
- `known_confounds`
- `failure_modes`
- `preferred_model_legible_phrasing`
- `last_verified_date`

模型/接口发生显著升级后，旧A/B规则自动降为`REVERIFY_REQUIRED`，不能假装永久有效。

---

# 9. 与主链路接口
## Skill03
风格标签/术语若要成为模型执行规则，可由本Skill验证；未经验证仍必须拆成可见属性。

## Skill11X
本Skill不决定镜头叙事责任；只验证某种实现手段是否稳定。

## Skill12/12X
摄影理论由Skill12拥有；Skill06X只验证“怎样表达给模型更有效”。

## Skill13/13X
可验证Motion Blur、VFX材质、尺度、光效等模型语言，但不得改变动作/VFX剧情结果。

## Skill14
A/B级规则可以被编译器消费；C级默认不自动；D级默认拒绝。

## Skill15
检查生产输出是否把未验证的模型猜测冒充硬规则，或泄露实验后台字段。

---

# 10. 输出
本Skill只输出后台实验资产，不新增Seedance最终Prompt顶层字段：
- `experiment_plan`
- `locked_variable_manifest`
- `controlled_factor`
- `declared_dependent_compensation`
- `result_observation_matrix`
- `confound_report`
- `evidence_grade`
- `model_truth_candidate`

---

# 11. HARD FAIL
- `MULTI_VARIABLE_EXPERIMENT`：未声明就同时改变多个关键变量。
- `CONFOUND_UNACCOUNTED`：存在明显混杂却仍宣称单变量因果。
- `SINGLE_SAMPLE_RULE_PROMOTION`：单次漂亮结果直接升级正式规则。
- `MODEL_SCOPE_MISSING`：规则没有模型/版本/接口范围却宣称通用。
- `MODEL_TRUTH_OVERRIDES_SCRIPT`：模型经验反过来改剧本真源/胜负/事件。
- `MODEL_TRUTH_OVERRIDES_CINEMATIC_INTENT`：为迎合模型而无导演决策地改变核心叙事意图。

---

# 12. 最终原则
> **先有电影上的目标，再做模型上的验证。**
>
> 一次漂亮是案例；重复可控才是规则。
