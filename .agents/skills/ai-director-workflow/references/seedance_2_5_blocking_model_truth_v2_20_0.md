# Seedance 2.5 Blocking / 景别连续性证据卡（V2.20.0）

## A级：官方能力事实

来源：ByteDance Seed官方发布页：
<https://seed.bytedance.com/en/blog/one-take-creation-flexible-referencing-introducing-seedance-2-5>

可纳入生产的事实：
- 最长30秒长叙事；
- 支持多镜头计划、运动与表演调度；
- 支持多种参考输入；
- 官方展示使用clay render/blockout表达构图、人物走位、景别变化、运动轨迹与机位变化。

边界：官方模型能力不等于当前宿主界面一定暴露相同数量/类型的参考槽位。必须先读取`platform_capabilities.md`；接口未提供时不得假装已引用视觉锚点。

## C级：公开案例，仅保留为实验候选

- 抖音同提示词对比：<https://jingxuan.douyin.com/m/video/7608157776037299130>
- YouTube 30秒连续镜头演示：<https://www.youtube.com/watch?v=Ii5vlQMsgl8>

这些案例缺少完整种子、参考资产、失败样本与复现实验，不能证明多人场景跨景别身份/座位必然稳定。只可生成A/B实验假设，不直接写入生产Prompt。

## V2.20生产结论

1. 先冻结文字Canonical Seat/Zone Topology。
2. Gate=REQUIRED时，先生成无剧情的Scene Blocking Reference Clip。
3. 必须选出`CONFIRMED` Master Anchor，才能生成正式首卡。
4. 从同一Master Anchor派生景别锚点组：
   - `wide_master`：人数、席位、场景结构；
   - `relation_medium`：当前交流关系、邻接、轴线；
   - `character_medium`：人物身份、服装、发型与当前座位背景关系。
5. 景别锚点必须是同一世界状态的裁切/重构，不得分别独立抽取后重新排人。
6. 正式镜头依然以`上一卡终态 > Canonical State > Master Anchor > Scene Asset`为真相优先级。

## 待验证实验

对同一多人饭局场景固定剧本、资产、画幅、容器、镜头表，比较：
- A：仅人物CH + 场景SC；
- B：CH/SC + 单张宽景母锚；
- C：CH/SC + 同源景别锚点组。

至少重复三轮，分别记录身份一致、座位邻接、服装、背景结构、反打换席和中景重置。未形成重复趋势前，不把“某个神词”升级为Model Truth。
