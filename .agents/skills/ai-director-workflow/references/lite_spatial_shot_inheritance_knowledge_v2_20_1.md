# V2.20.1 轻量空间锚点与镜头继承知识

## 目标

解决同一场景中“大景人物关系正确，切到中景、近景后人物被重新排列”的生成风险。本补丁不改变后台空间真相，只改善正式 Prompt 的轻量翻译与镜头间状态继承。

## 双层空间契约

### 后台 Canonical Truth（保持精确）

Skill09/10/10A/10B继续维护：

- Ground-plane World X/Z；
- seat/zone identity、adjacency、opposite、row/ring；
- Pose、Facing、Contact、Prop-hand、Gaze、Motion/Action Phase；
- Scene Frame 和 Rolling Checkpoint。

这些信息用于计算、核验和跨卡续接，不得因为“轻量”而删掉。

### 正式 Prompt Translation（轻量可见）

将当前镜头必需的空间信息压缩成四层：

1. **场景中心**：固定建筑、桌面、车辆或门窗等空间参照物；
2. **人物物理关系**：同桌邻座、隔桌正对、靠窗座、门侧站位、两人之间等；
3. **摄影机观察方向**：从轴线哪一侧观察、从谁的肩后看向谁；它只是当前 Camera Projection，不是人物永久座位；
4. **镜头继承**：后续镜头继承已建立的座位/位置关系、朝向姿态、手部动作、道具状态、视线和接触/动作阶段；若无剧本走位，只改摄影机距离、角度、景别和焦点。

## 镜头继承协议

- 镜头1用绝对自然语言落实当前空间。
- 同一张卡内的后续镜头可以明写“继承上一镜”，但必须列出要继承的状态类型，不得只写“位置不变”。
- 为减少重复，可在镜头1前的`站位锁定：`中写一次本卡的继承契约，后续镜头只标明摄影变化与剧本事件引起的 delta。
- 跨 A/B/C 卡续接不得只写“继承上一卡”；必须在`开镜状态锚点：`中把上一卡 terminal state 重申为绝对完成态。
- 宽景、关系中景、人物中近景来自同一 Master Anchor/Canonical State。景别切换只改变观察尺度，不自动触发人物换座、换位、换手、改朝向或道具复位。

## 正式 Prompt 禁用表达

- 时钟方位：“九点位”、“七点半方向”、“三点钟位”；
- raw坐标/slot：`world_x`、`world_z`、`screen_x`、`seat_id`、`zone_id`等；
- 伪精确距离：纬度、经度、厘米级人物距离；
- 将“画面左/右”当作人物永久物理位置。“画面左/右”只能用于当前镜头构图或短暂动作投影。

## 优先级

`Scene Frame / Canonical State / Rolling Checkpoint > Scene Blocking Master Anchor > 当前摄影机投影 > 景别构图偏好`。

视觉母锚与文字 Canonical 冲突时，重选视觉锚帧；不得改文字 Canonical 去迁就错误图片。
