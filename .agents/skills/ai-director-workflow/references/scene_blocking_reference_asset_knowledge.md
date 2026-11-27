# Scene Blocking Reference Asset Knowledge｜V2.19.2

## 目的
解决独立视频抽卡时“身份和场景连续，但人物座位/左右/邻接关系被重新初始化”的问题。

## 四类真源职责
- Character Asset：身份、脸、发型、服装等外观身份真相；
- Scene Asset：房间结构、固定陈设、材质、门窗等世界结构真相；
- Scene Blocking Master Anchor：本场开戏初始人物Blocking的视觉真相；
- Canonical State / Previous Terminal：剧情运行后的当前动态空间真相。

优先级：
`Previous Reliable Terminal > Current Canonical State > Active Scene Blocking Master Anchor > Scene Asset`。

## Blocking Topology最小字段
- adjacency：相邻/隔席；
- left/right/front/back world relation；
- facing / pose；
- seat/standing zone；
- key prop ownership；
- entry/exit anchor；
- baseline camera side / axis。

## Reference Clip原则
- 单独资产，不进成片；
- 默认每个高风险场景一次；
- 稳定中全景/全景；
- 只允许低幅度自然idle；
- 不对白、不推进剧情、不换位、不复杂运镜；
- 目标是提供足够稳定帧供选取Master Anchor，而不是表演。

## 何时重建Anchor
不因为换镜头重建。
只有剧情合法造成重大重新Blocking，且新的稳定布局会持续多卡并再次具有高空间风险时，才建立新版本。


## V2.19.2 Camera-Independent Seat Topology
对固定座位/稳定阵型场景，文字Canonical必须先建立内部stable slot：
- `seat_id / zone_id`；
- ring/row order；
- adjacency；
- opposite/across；
- scene-relative landmark relation；
- world X/Z。

最终Prompt不输出slot代码，只翻译成自然语言关系。

### 永久锚点禁区
“画面左/右”属于Camera Projection，不能作为跨卡永久席位定义。换机位允许screen side翻转，但不允许seat/adjacency变化。

### 双锚职责
- Text Canonical：定义人物应该在哪里；
- Master Anchor：让模型看到这份空间真相；
- Previous Terminal：剧情运行后的当前真相；
- Camera：只观察，不拥有座位。

若Master Anchor与Canonical不一致，拒绝视觉Anchor，不能倒过来改文字Canonical。
