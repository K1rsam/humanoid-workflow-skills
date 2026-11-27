# Spatial Coordinate & State Anchor Knowledge — V2.13

## 1. 结论
纯剧本平台下，跨独立Seedance抽卡最稳的文本侧方案不是依赖场景图片物件，也不是把`x=0.3,y=0.6`直接发给模型，而是：

> **后台维护Ground-plane World X/Z + Relation Topology + State；前台翻译成短、绝对、可见的自然语言。**

World truth用于跨卡连续；Screen XY只用于当前镜头构图。

## 2. 为什么Screen XY不能当人物真实位置
反打、侧拍、绕拍会让同一物理人物在画面左右翻转。如果把screen_x/y当world truth，就会为了保持画面左右而让角色真的换位。

另外站立、跪地、坐下会显著改变身体中心在画面中的Y，但人物地面位置可能完全没变。因此人物world位置应锁`ground_contact_anchor`，不是身体中心。

## 3. 坐标约定
同scene建立归一化地面坐标：
- X：左右 0..1
- Z：近→远 0..1
- Y：只有真实高度差才使用

默认0.05量化，避免假精确。换机位不重建scene frame。

## 4. 六层硬锚点
1. Ground-plane World X/Z
2. Relation Topology / Depth
3. Pose
4. Facing + Gaze
5. Contact + Prop-hand
6. Motion / Action Phase

Screen XY是第七层软投影，不是物理真相。

## 5. 纯剧本来源
允许：
- SCRIPT_EXPLICIT
- SCRIPT_DERIVED
- DIRECTORIAL_BLOCKING

禁止从不存在的场景图或资产中假设物件。剧本只写“车旁”，就只允许写“同一辆车旁/车辆侧面”，不得升级成“灰色SUV右后门”。

## 6. 人物命名
剧本有姓名时最终Prompt优先姓名；无名同类角色才使用稳定空间身份。后台UID永远不因显示名变化而改变。

## 7. A终态=B起态
同场无时间跳跃：
- world_x/z
- pose
- relation topology
- contact
- prop-hand
- physical state
- gaze（关键状态）
- motion/action phase
必须等值。

任何变化必须有剧本动作、Skill09合法Blocking路径或Skill13动作结果。

## 8. Seedance自然语言翻译
后台：
`赵七=(0.45,0.55), 犯人=(0.55,0.40), relation=left_rear/contact`

前台：
`犯人已经半跪在场景前部中央；赵七固定站在他左后方近距离，右手仍压住他的左肩。两人不重新拉开距离。`

默认不输出裸坐标数字。

## 9. 多人示例
四人押解关系可抽象为：
- 被押者：前部中央，半跪
- 护卫A：左后近距、接触左肩
- 护卫B：右后近距、接触右肩
- 审讯者/官员：左前数步，独立站立

换反打后screen side允许变化，但“左后护卫/右后护卫/控制接触”拓扑不变，除非镜头明确拍到换位。

## 10. HARD FAIL
- world reset
- relation topology reset
- pose reset
- contact reset
- prop-hand reset
- motion/action rewind
- screen/world conflation
- unsupported scene anchor
- anchor over-specification
