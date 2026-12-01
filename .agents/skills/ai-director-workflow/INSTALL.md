# 安装与运行

Humanoid 2.2.2 以同一正式 Release 的三套 Skill 同级安装。导演组件 2.35.2 从 [SKILL.md](SKILL.md) 启动，制作时从正本登记出镜人物，按实际片段、镜头和状态键核对。以下为导演包原有的单卡工具用法。

将压缩包解压到AI导演工作流根目录。当前唯一规则入口为 references/current_rules_v2_21_0.md，唯一输出契约为 references/output_format_v2_21_0.md。

## 单卡强制链

1. 生成 *.raw.md、asset_inventory.txt、当前交流对子账本和反应账本。
2. 运行全部剧情/表演/空间/镜头enforcer。
3. 运行紧凑格式编译：

    python scripts/enforce_compact_shot_format_v2_21_0.py --cards-root <raw_cards> --ledger <state/compact_shot_format_ledger_v2_21_0.json> --apply

4. 运行单卡finalizer，或批量并行finalizer：

    python scripts/finalize_seedance_prompts_batch_v2_21_0.py --cards-root <raw_cards> --inventory <state/asset_inventory.txt> --output-root <episodes> --report-root <state/asset_binding_reports> --aspect 9:16 --cache <state/finalizer_cache_v2_21_0.json> --jobs 4

5. 运行格式QA：

    python scripts/qa_compact_shot_format_v2_21_0.py <project> --report <state/compact_shot_format_qa_v2_21_0.json>

6. 运行提示词预算、形式化连续状态、跨段剪辑接口与直接执行语义门禁。
7. 在最终化后的`state/temporal_beat_graph.json`写入`locked_card_ids / minimum_necessary_card_count / card_boundary_reasons / formal_sha256`并运行：

    python scripts/runtime_critical_path_gate.py --project <project> --report <project>/state/runtime_feasibility_report.json
    python scripts/qa_direct_execution_semantics_v2_21_1.py <project> --report <project>/state/direct_execution_semantics_qa_v2_21_1.json
    python scripts/qa_single_relation_ratio_v2_20_11.py --project-root <project> --inventory <project>/state/asset_inventory.txt --ratio-ledger <project>/state/single_relation_ratio_ledger_v2_20_11.json --json <project>/state/single_relation_ratio_qa_v2_20_11.json
    python scripts/qa_validate.py <project>

8. `release_manifest.json`列入阶段图和runtime报告，再运行发行包契约门禁。
9. 完成Skill15→16→17；只有无HARD FAIL、标签语法覆盖完整且真实资产解析状态如实申报的正式卡可进入ZIP。
10. Skill17通过后运行Skill18；`build_natural_timeline.py`输出单一`**【标准化剧本】**`区块，按`第N集`、`N-N`、`场景/人物/道具`、`片段N`、`时长`、日夜内外、`片段正文：`排列。正文首部逐行列出本片段实际使用人物的`CH`绑定和本场`SC`绑定，每条绑定以一个中文句号`。`收尾，再写`前缀：`与`站位锁定：`；最终可见正文不显示`本卡表演状态链`或`固定场景锚点：`。每镜为独占一行的`0-4秒：`和下一行`镜头N：正文`，末段终点必须等于总时长；主分镜不嵌入三类基础设定库。没有真实站位参考图时，站位锁定只从剧本和上一片段终态生成，禁止自动左右槽位。同时在同目录自动生成`*_人物场景道具资产生成提示词.md`与`*_人物场景道具集数索引.md`；三份文件必须同批QA通过。

## 增量执行

使用 scripts/incremental_stage_runner_v2_21_0.py 和项目stage manifest。未变化且PASS输出完整的阶段会标记CACHED；格式-only修改只重跑Skill14及下游。

## 快速回归

    python scripts/self_test_v2_21_0.py
    python -m unittest discover -s tests -p "test*.py"

## V2.26站位视图

以上Skill18先输出并验证基础MD。按`references/md_first_layout_v2_26.md`准备同版`layout_plan.json`，再运行`scripts/apply_layout_bindings_v2_26.py`生成pending/final交付视图。pending允许所选图待生成并如实标记；final核真实图、哈希与上游审图记录。不得绕过视图检查或把待图MD标为可投产。
