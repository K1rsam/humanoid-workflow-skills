# Pipeline Flow — V2.26.0

```text
项目初始化（workflow 2.26.0 / 模型 / 容器上限 / 画幅 / 编译Profile）
        ↓
01 剧本原子化与逐字真源
        ↓
02 剧作分析 → 02A 主要人物表演Bible
        ↓
03 母视觉圣经 → 03X 参考风格分层（按需）
        ↓
04 场景资产语境 → 04X 旧资产注册适配（按需）
        ↓
05 采用6.0字/秒中心（5.2–6.4字/秒，快不超7.0字/秒） / 同期关键路径 / 剧情分段，换图与走位不强切
        ↓
06 参考目标 → 06X 参数实验（按需） → 07 导演Treatment
        ↓
08 对白表演 → 08X 生理与身体力学
        ↓
09 Blocking → 10 连续状态 → 10B 滚动检查点
        ↓
13A【动作条件分支】动作预演 → 13X-A【修仙双Gate】
        ↓
10A 唯一地标与坐标状态 → 10C【复杂场景】文字锚点与按需图卡规划，实图可PENDING
        ↓
11 分镜剪辑 → 11X 信息责任与跨卡接口 → 12 摄影执行
        ↓
13B 动作绑定 → 13X-B / 13Y【条件分支】VFX与受力反应
        ↓
14 只生成raw → 确定性enforcers → finalizer
        ↓
Prompt预算 / 静态锚点纯净 / 动作delta / 道具守恒
/ FORMAL_SHOT_REPLAY终态 / 跨卡edit-interface / 发布契约Gate
        ↓
15 只读完整性QA → 16 分域证据汇总 → 17 最终校准（创作与质量最后Gate）
        ↓
18 SoulInk v28只读导出 → 单区标准化剧本整本MD（逐片段CH/SC绑定；隐藏可见表演链与固定锚点元话术）+ 资产生成提示词MD + 资产集数索引MD → 格式/绑定/站位/时间段/索引一致性验收
        ↓
基础MD验证 → pending适配视图（CH计划引用、TEXT_READY_LAYOUT_PENDING）
        ↓
去重需求与代表性图文联调 → 调用剧本生图按需补图 → 实图审核
        ↓
final适配视图（CH人物区首行、仅已审图隐藏文字站位）
        ↓
LAYOUT_BINDING_PASS → 基础资产/适用Gate/导入条件核验 → READY_FOR_GENERATION
+ MEDIA_CONTINUITY_UNVERIFIED（未生成或未检查媒体时）
```

17只按失败码路由回真实上游，并重新运行受影响链路、所有后编译Gate与15→16→17；不得直接润色已签发的正式卡。18仅把已通过的正式状态编译成SoulInk v28交付视图，不参与创作裁决。

常见路由：

- 逐字源、语法主语、群体别名或代词归属 → 01/08
- reference role/scope/approval → 04/06/10C
- Natural Runtime、不可伪并行或语音排练缺口 → 05/08/13
- Blocking、唯一地标、逐件道具或terminal reducer → 09/10/10A/10B
- visual owner、轴线、覆盖与跨卡剪辑风险 → 11/11X
- lens、focus、light、crop与几何可读性 → 12
- 动作接触、受力、武器/车辆与VFX状态 → 13/13X/13Y
- Prompt过载、格式、资产标签或语义冲突 → 14
- 过期报告、无域PASS、实体资产误报或发布路径泄漏 → 15/17

步骤按用户所选阶段执行，已授权范围内可连续处理；不恢复二代被禁用分支，不自动生成参考视频。完整交接见`references/md_first_layout_v2_26.md`。
