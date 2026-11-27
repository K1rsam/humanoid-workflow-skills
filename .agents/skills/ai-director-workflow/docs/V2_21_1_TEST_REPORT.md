# AI Director Workflow V2.21.1 测试报告

测试日期：2026-09-20（Asia/Shanghai）  
测试对象：`ai-director-workflow` V2.21.1 共享技能  
结论：V2.21.1同版勘误的共享自动化测试、结构校验与隔离正向测试全部通过。测试只证明文本/状态合同和工具链行为，不证明任何尚未生成的视频具有媒体连续性。

## 共享测试结果

| 测试命令 | 结果 | 精确计数 |
|---|---|---:|
| `python tests/run_self_tests.py` | PASS | 18项通过 |
| `python tests/run_v2_17_tests.py` | PASS | 31项通过 |
| `python scripts/self_test_v2_21_0.py` | PASS | 1组端到端自检通过 |
| `python -m unittest discover -s tests -p "test*.py"` | PASS | 73个单元测试通过 |
| `skill-creator/scripts/quick_validate.py <skill>` | PASS | frontmatter、命名与scaffold结构有效 |

四组功能测试进程退出码均为0。按测试运行器口径，共记录123个通过项（18 + 31 + 1 + 73）；其中端到端自检为一组综合检查，不与单元测试去重。`quick_validate.py`因系统Python未预装PyYAML，以临时依赖目录运行，未修改技能依赖或系统环境。

## 覆盖重点

- 空间绝对锚点、关系式站位拒绝、固定锚点纯净性与站位漂移检测。
- 首次出镜/同镜位置delta地标合同：独立expected与正式映射精确同集，`STATION / SHOT_LOCAL / ENTRY_PATH`行级映射，并保持未启用旧项目兼容。
- 动作状态增量、逐件道具守恒、正式terminal reducer及跨卡状态继承。
- 对象感知道具交接语义：泛称或同一道具的“转移+持有人不变”冲突被拒绝，明确转移不同道具且仅本人资料保持自持时允许通过。
- V2.21.1紧凑QA启发式：`起幅/落幅/守/到位/定位/首现`被识别为相机或空间执行词；近景不再自动触发微表演提示，明确反应镜和缺交付信息的对白镜仍接受检查。
- `CONFIRMED_FOR_STRUCTURE_ONLY / STRUCTURE_MATERIAL_ONLY`被识别为当前场景参考状态，但仍强制要求`reference_sources`，且不放宽Scene Asset的Blocking所有权。
- Seedance 2.5容器能力、紧凑镜头格式、逐镜时长守恒与Prompt控制预算。
- 新项目初始化强制`runtime_feasibility_required=true`；严格阶段图锁定卡ID、最少必要卡数、N-1相邻边界理由与最终正式卡SHA。
- runtime报告绑定阶段图、Gate代码和正式卡哈希；缺canonical报告、报告过期或任一绑定变化均不可交付。
- 直接执行区拦截H/C slot、剪辑枚举、canonical hash、阶段短语、相对终态短语，以及clean single与虚焦前景肩、关系构图或另一人物首次可见入画互斥，同时保留合法`@[...]`资产标签。
- 净单人画内交接及“单人近景+宽景起幅但无到近景路径”矛盾门禁。
- 当前4:1 QA直接解析V2.21.1紧凑`dirty OTS + 虚焦肩外 + 同侧轴线`句法，并由`qa_validate.py`直接调用，不经旧适配器。
- 跨卡`MATCH_CONTINUE / EDITORIAL_CUT / SCENE_BREAK`接口、机位侧与高风险硬接检测。
- Scene Asset不越权确认人物Blocking，摄影机关注目标必须对应真实手部/道具动作。
- 资产后置绑定、正式文件SHA绑定、增量缓存与V2.21.1严格门禁。
- 发布清单强制包含`state/temporal_beat_graph.json`和`state/runtime_feasibility_report.json`；发布Gate对卡ID式`formal_sha256`做唯一正式卡解析并验证报告新鲜度。
- 隔离一卡正向测试暴露并已回归锁定：compact enforcer保留上游显式Natural Runtime，不再按文字权重覆写；Windows批量finalizer固定UTF-8并安全处理空stdout/stderr；对白前动作实体正常绑定；project-root紧凑QA不再双计raw与formal。

## 验证边界

- 本报告针对共享技能，不沿用任何项目在勘误前生成的PASS或ZIP。
- 隔离正向测试目录只建立了门禁所需最小fixture；runtime、direct semantics、compact、4:1、prompt budget与release contract均实际运行。总`qa_validate.py`因该fixture故意缺少完整01–17状态和八份交付而按预期FAIL，未将缺骨架误报为共享Gate失败。
- 已有项目必须补齐严格runtime字段、重生成canonical报告并重跑当前全部Gate；旧报告不可作为新规则下的通过证据。
- 未确认：实际生成视频、人物像素级身份稳定、首尾帧接缝和最终成片节奏。
- 未运行媒体检查时，项目只能声明`MEDIA_CONTINUITY_UNVERIFIED`，不能从文本Gate推导像素级无缝。

## 发布结论

共享技能的文本、状态、编辑接口与发布工具链可进入生成阶段。完成实际视频生成后，仍须以首尾帧和成片检查验证媒体连续性；本报告不宣称视频已经无缝衔接，也不替代具体项目的重跑报告。
