# V2.9 Platform Default
宿主平台未显式提供`model`时，工作流解析模型为`Seedance 2.0`。该默认值是平台集成策略，不改变2.0/2.5各自能力上限。

# Seedance 模型知识 Profile（V2.21.1；核验：2026-08-27）

## Source priority
1. 当前抽卡平台实际能力 `platform_capabilities.md`。
2. ByteDance Seed 官方模型页/发布博客。
3. 经项目实测的规则。
4. 公开导演/AI经验，仅作低优先级补充。

> 平台真实能力优先于模型理论能力；项目锁死的产物格式优先于“模型可以接受哪些其他格式”。

## Seedance 2.0 — official facts
官方发布：<https://seed.bytedance.com/zh/blog/official-launch-of-seedance-2-0>
模型页：<https://seed.bytedance.com/en/seedance2_0>

官方确认：
- 统一多模态音视频联合架构，支持文字/图片/音频/视频输入。
- 支持复杂运动、多主体交互、参考构图/动作/运镜/特效/声音等。
- **支持15秒高质量多镜头音视频输出。**
- 官方示例明确说明模型可以参考文字分镜中的**分镜、景别、运镜、画面和文案**。
- 指令遵循、物理准确度、逼真度与可控性强化。

工作流硬限制：单个 2.0 原生执行单元 `<=15s`。

## Seedance 2.5 — official facts
官方博客：<https://seed.bytedance.com/en/blog/one-take-creation-flexible-referencing-introducing-seedance-2-5>

官方确认：
- 单次最长 **30秒** 长叙事。
- 可在30秒内组织多个逻辑相连镜头，强调setup/development/turn/resolution式长叙事。
- 官方示例包含明确的“segmented camera plan”，说明模型能够执行分镜化镜头计划。
- 强化运动稳定、真实感、专业运镜与表演调度。
- 官方示例使用clay render/blockout作为参考，表达构图、人物Blocking、景别切换、运动轨迹和机位变化。
- 官方模型能力只说明模型可接受这些参考语义；当前宿主是否实际暴露图片/视频参考槽位仍以`platform_capabilities.md`为准，未暴露时不得宣称已调用视觉母锚。

工作流硬限制：单个 2.5 原生执行单元 `<=30s`。

V2.21.1生产策略：高风险多人场景先冻结文字Canonical，再确认Scene Blocking Master Anchor，并从同一母锚派生wide/relation-medium/character-medium锚点组。普通场景图只拥有结构/材质；光向或色彩分别需要`LIGHTING_APPROVED`或`LOOK_APPROVED`。公开社交平台案例在缺少种子、资产和失败样本时只作实验候选，不能替代项目A/B复现。

## V2.21.1 Prompt format policy（项目硬规则）
- 默认固定使用V2.21.1双区正式卡；直接执行区为`片段ID + 前缀/锚点 + 时长：N秒 + 镜头N：正文`。
- 镜头编号固定进入最终Prompt。
- **逐镜`时长：N秒`固定进入直接执行区**，作为`storyboard_shotlist`交付、节奏和整数守恒契约；起止时间码仍禁止。
- 逐镜时长不是Seedance视频生成API参数。平台只接收其实际暴露的卡级容器/总时长字段；不得从正式卡臆造逐镜API字段。
- 每镜明确：景别、固定/运镜、机位/角度、人物关系/前景关系、内容。
- 多镜头必须保持动作、视线、屏幕方向与首尾状态连续。
- Prompt不能靠“延续上一段”描述连续性，因为每次抽卡独立；必须写绝对起始状态。
- 2.0 + 30s：30s可作为导演容器，但抽卡执行必须拆成多个 `<=15s` unit。
- 动作/VFX默认仍是分镜法；只有上游平台/项目配置在执行前对具体片段提供显式override，才允许 `continuous_action_vfx`。平台运行中不通过对话追问。

## 资产编译与媒体边界

- 资产标签不是模型能力事实，而是平台/编译Profile：当前V2.21.1正式卡默认使用`INLINE_COMPILED_HANDLE`，只在直接执行区保留已登记`@handle`；核对区、对白正文和屏幕文字零标签。
- 只有宿主明确提供结构化绑定字段且运行配置选择`PLATFORM_FIELD_BINDING`时，发送给模型的执行文本才可去掉内联handle，并由一对一manifest证明绑定覆盖；同一执行单元不得混用两种模式。
- 首帧/尾帧参考在当前宿主默认`DISABLED`。未显式启用且未检查生成媒体时，文本只能设计可剪的`MATCH_CONTINUE`或经遮挡/反应切掩蔽的`EDITORIAL_CUT`，不能承诺完美无缝。
- 文本Gate通过仅标记`TEXT_STRUCTURAL_PASS`；没有实际生成视频与首尾帧接缝检查时必须另标`MEDIA_CONTINUITY_UNVERIFIED`。
