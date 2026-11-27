# V2.28.0 执行协议：上下文预算、并行编译、失败码回炉、计时

本协议只规定“怎么执行”，不改变任何创作规则或质量Gate。冲突时规则以references/原文为准。

## 1. 上下文档位（Context Slots）

一次完整导演任务只允许三层上下文：

1. **常驻层**：根`SKILL.md` + 常驻集合（见`stage_index_v2_28.md`）。任何时刻不得整读references/全库；72个知识文件中一次任务平均只应触达8–12个。
2. **阶段层**：当前回合只加载该阶段的子skill与该阶段产物。上一阶段的中间JSON以“摘要+路径”引用，不整段复贴。
3. **交付层**：15/16/17只读`state/gates_v2_28_report.json`与评分报告，不重读正式卡全文；只有失败码指向具体卡时才读对应卡段。

违反此分层的典型信号：对话里第二次出现同一规则段落原文、为“核对格式”重读output_format全文、在17阶段通读整本MD。出现即判定上下文浪费，立即停止并改走索引。

## 2. 并行编译（Skill14 分批合同）

整集正式卡（raw卡）按卡分批编译。批次划分以`state/temporal_beat_graph.json`的卡序为准，**每批3–4张卡**，相邻批次的边界卡带上一批terminal状态作为开镜锚点输入（只传边界状态摘要，不传整卡正文）。

- 若当前运行环境支持子任务并行（Agent/批处理），每批作为一个独立子任务并行执行，最终由主线程合并并运行enforcers/finalizer。
- 若不支持并行，按批次串行执行；规则不变，只是失去墙钟收益，不得因此合并批次或跳卡。
- 每批产出后立即登记批次哈希（卡ID列表+输入摘要SHA），重跑时哈希未变且PASS的批次直接复用。
- 并行不改变任何Gate：finalizer、预算Gate、语义Gate对合并后全量卡运行，与串行结果必须逐字节一致（除时间戳类字段）。

## 3. 门禁失败码回炉（替代整链重跑）

15/16/17的唯一入口是：

```bash
python scripts/run_all_gates_v2_28.py --project <project> [--json <path>]
```

报告`state/gates_v2_28_report.json`结构：

```json
{
  "status": "FAIL|PASS",
  "gates": [{"name":"...","status":"PASS|FAIL|SKIP","exit":0,"codes":["..."],"report":"state/..."}],
  "return_upstream": [{"code":"...","route":"02|05|09|11|12|13|14","evidence":"..."}],
  "timings_ms": {"<gate>": 123}
}
```

回炉规则（V2.28精确路由，替代“任何失败重跑15→16→17整链”）：

| 失败码来源 | 路由 | 重跑范围 |
|---|---|---|
| 原文/映射/说话人 | 01或14 | 受影响的卡 → run_all_gates |
| 时长/分片/卡界 | 05 | beat graph → 11对应段 → 受影响卡 → run_all_gates |
| 站位/连续/terminal | 09 | 受影响卡 → run_all_gates |
| 视觉主人/轴线/4:1/覆盖 | 11 | 受影响卡 → run_all_gates |
| 焦段/光/物理 | 12 | 受影响卡 → run_all_gates |
| 动作接触/受力/VFX | 13 | 受影响卡 → run_all_gates |
| 格式/标签/预算/语义冲突 | 14 | 受影响卡 → run_all_gates |
| 发布契约/报告过期 | 17 | 重生成报告与SHA绑定 → run_all_gates |

回炉只允许修改失败码证据里点名的卡或结构；禁止顺手润色已PASS内容。修复后一律以`run_all_gates_v2_28.py`为准，禁止用目测宣告通过。

## 4. 评分（Skill16的V2.28执行方式）

评分不再整读全部卡：按`references/scoring_rubric.md`的维度和单项最低分，从`gates_v2_28_report.json`、`state/`下分域报告与每卡的结构摘要机械汇总生成`score_state.json`与`06_评分报告.md`。任何维度缺少证据（如媒体未生成）保持`null/UNVERIFIED`，不得用总分掩盖HARD FAIL。Skill17然后只依据评分+失败码签发PASS+LOCKED/NEEDS_REVIEW/REVIEW_DEPENDENT。

## 5. 计时与性能验收

每回合结束向`state/stage_timings.jsonl`追加：

```json
{"stage":"14.batch2","started_at":"2026-11-18T10:00:00+08:00","ended_at":"2026-11-18T10:06:12+08:00","status":"PASS","batch_cards":["EP1-03","EP1-04","EP1-05"],"turn_tokens_estimate":24000,"notes":"并行批次，无回炉"}
```

交付说明附阶段耗时表（阶段/时长/是否回炉），并对以下V2.28预算做偏差登记：启动读取≤4分钟；01–13创作层≤30分钟（60秒样片量）；14编译≤8分钟；15–17门禁≤5分钟。超出预算的回合必须写明原因（如条件回合启用、回炉轮次），这是后续继续优化的输入数据。
