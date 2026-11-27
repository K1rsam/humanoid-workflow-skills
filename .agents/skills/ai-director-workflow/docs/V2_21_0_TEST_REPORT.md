# V2.21.0测试报告

测试日期：2026-09-05  
平台：Windows，本地Codex工作区自带Python运行时

## 回归样本

- 项目：既有《龙族少主》前10集正式项目副本
- 卡数：58
- 镜头数：310
- 卡级Natural Runtime合计：1373秒
- 画幅：9:16
- 模型配置：Seedance 2.5，30秒容器上限

## 格式与后编译

| 检查 | 结果 | 用时 |
|---|---:|---:|
| V2.21紧凑时长格式编译 | PASS | 0.1403秒 |
| 4线程finalizer冷运行 | PASS，58/58实际处理 | 1.5819秒 |
| 相同输入finalizer热缓存 | PASS，58/58缓存命中 | 0.0435秒 |
| 正式卡格式QA | PASS，58卡/310镜/1373秒守恒 | 0.0840秒 |

正式卡逐镜只保留`时长：N秒`与`镜头N：正文`；星号/九星分隔为0；镜头编号连续；逐镜时长为正整数且逐卡守恒；finalizer报告全部`binding_coverage=1.0`。

## 全量质量回归

下列17项全部PASS，总用时1.8714秒：

1. final output schema
2. split dialogue ownership
3. 10秒长对白语义保持
4. 群像与情绪Coverage
5. 单人近景逻辑
6. 净单人近景:关系位4:1
7. 净单人近景与命名轴线
8. current exchange pair
9. 台词/动作反应Coverage
10. 说话人优先与大景必要性
11. 人物刺激评估
12. 主要人物Performance Bible
13. Scene Blocking Anchor Pyramid
14. 直接对白覆盖
15. 轻量空间与同卡镜头继承
16. V2.21紧凑格式
17. 结构总检

## 增量执行回归

- 首次执行：`compact_format`与`compact_format_qa`均实际运行并PASS。
- 第二次相同输入：两阶段均返回`CACHED`，用时字段为0。
- 原地规范化阶段完成后重新计算内容哈希，避免首次缓存记录陈旧。
- 子阶段stdout/stderr不再污染调度器JSON；失败时仅在阶段记录中保留尾部诊断。

## 自测覆盖

`scripts/self_test_v2_21_0.py`已PASS，覆盖：

- 旧九星行移除与负例拦截；
- 逐镜正整数时长及卡级守恒；
- 重复编译幂等；
- 对白体零资产标签；
- 直接区人物/场景后置绑定；
- finalizer冷运行与热缓存命中。

## 结论

V2.21.0的格式变更、资产后编译、当前导演规则与全量QA兼容。性能优化来自内容哈希、最小脏化与受控并行，不跳过finalizer或任何适用HARD FAIL Gate。
