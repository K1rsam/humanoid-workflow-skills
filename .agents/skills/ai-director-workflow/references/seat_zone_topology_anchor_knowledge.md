# Seat / Zone Topology Anchor Knowledge｜V2.19.2

## 目标
把“附近、左边、右边”升级成Camera-Independent的可继承空间拓扑，解决多人圆桌/会议/群像在反打或独立抽卡时重新排座。

## 四层状态
1. `world_x/world_z`：防整体漂移；
2. `seat_id/zone_id`：防人物换到另一把椅子/另一区域；
3. `adjacency / row / ring / opposite`：防人物顺序交换；
4. `screen projection`：仅当前镜头构图，可随Camera改变。

## 固定座位模板
- 圆桌：稳定seat ring + 邻座 + 对座；
- 长桌：head/foot + world-side A/B + row order；
- 排椅/教室：row/seat order；
- 沙发：furniture id + seat order。

## Prompt翻译原则
后台可使用S01/S02等稳定ID，最终Seedance只写自然语言：
“甲保持基准席；乙紧邻甲右手边；丙隔桌正对甲；摄影机换角度只改变画面投影，所有人不换座。”

## 禁止
- 用“永远在画面左侧”定义人物真实位置；
- 为了反打构图移动人物座位；
- 视觉Anchor坐错后修改Canonical迁就图片。
