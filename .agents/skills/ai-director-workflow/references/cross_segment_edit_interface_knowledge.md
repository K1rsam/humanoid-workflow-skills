# Cross-Segment Edit Interface Knowledge — V2.17.0

## 1. 目标
独立A/B/C抽卡最终会进入同一条后期时间线。跨卡接口必须同时满足：剧情连续、空间连续、动作连续、视觉可剪、独立生成差异可隐藏。

## 2. 为什么“状态一样”仍然不好剪
若A尾镜与B首镜都是同一演员正面近景，即便世界状态完全正确，两个独立生成结果仍可能出现：
- 脸型/发丝/衣领微变；
- 眼线与下巴角度跳；
- 手的位置跳；
- 背景透视/光线轻微漂；
- 呼吸和表情相位不同。

因此跨卡不仅要`state equality`，还要设计`visual seam masking`。

## 3. 最佳接口不是强制换人，而是换“视觉句法”
最常用方法：
- 人物进门：A拍跨门槛，B拍室内侧后/背影继续；
- A拍男二威胁落句，B先拍男主/旁观者反应；
- A拍单人近景，B用关系镜重新进入；
- A人物向右出画，B从新机位保持右向运动；
- A在车身/门框遮挡最满时结束，B从遮挡后揭示；
- A结束于动作中间可匹配阶段，B换角度继续该动作，不重演。

## 4. “反应镜”不能滥用
反应镜只有当一句话/事件真的落到该人物身上时才是高质量接口。不能为了避开同主体硬切而凭空给每个人加无意义reaction。

## 5. 同主体跨卡允许条件
同一人物A尾→B首并非绝对禁止。以下可合法：
- 明确match-on-action；
- 从正面切背面/侧后；
- 景别有明显叙事升级/降级；
- 机位变化足够，且轴线/视线正确；
- 遮挡转场；
- 情绪上必须hold同一个人且没有更优visual owner。

必须记录`same_subject_exception_reason`。

## 6. 接口不能破坏Canonical State
A尾画面若人物已经进门，B不能为了拍背影让他重新进一次门。B只能从“已经过门槛”的状态继续。

## 7. 多人对白接口
优先：
- A尾落在speaker → B首listener reaction；
- A尾clean single → B首dirty OTS/relation two-shot；
- 交流对子发生变化 → B首关系镜重建三角；
- 有新人物进入 → A尾用其进入/众人转头，B首从原阵营或新人物背后建立新关系。

避免：同一个speaker在两个独立卡里连续相似MCU/CU。

## 8. 动作戏接口
动作不允许为了好剪停住。高质量接口来自：
- 人物从遮挡物后穿出；
- 一方被击退到新空间边界；
- 一轮exchange结束后的持续恢复/滑退；
- 武器/拳脚回收过程中match-on-action；
- 威胁从画外进入造成视线转移。

A尾动量必须传给B首，不能用“双方站定重新起手”隐藏接缝。

## 9. 修仙/VFX接口
可利用：
- 灵光遮挡峰值；
- 符纸/飞剑从前景掠过；
- 法阵亮度变化；
- 人物遁光出画/进入新空间；
- 爆炸尘雾后的关系重建。

但VFX状态必须连续，不能用闪白/爆炸掩盖法术状态重置。

## 10. Interface Risk等级
- LOW：遮挡、进出画、背影、反应切、清楚match action。
- MEDIUM：关系镜重建、明显角度/景别变化。
- HIGH：同主体、同景别、同角度、静态状态独立硬接。

若存在LOW/MEDIUM合法候选，禁止选择HIGH只为接近容器秒数。

## 10A. 机器接口合同

每个同场边界至少保存：

- `boundary_mode`：`MATCH_CONTINUE / EDITORIAL_CUT / SCENE_BREAK`；
- A尾与B首的`visual_owner / shot_size / camera_side / camera_angle_deg / motion_state`；
- `terminal_canonical_state_hash / start_canonical_state_hash`；
- `visual_discontinuity_mask_method`或同主体例外理由；
- B首是否重演A尾已完成动作。

边界数据必须来自正式卡末镜/首镜及terminal reducer，不得从预填计划对象复制。没有接口记录即`EDIT_INTERFACE_UNDESIGNED`。

## 11. QA问题
每个跨卡边界问：
1. 后期剪辑师在哪里下刀？
2. 两个独立生成结果即使脸/手/背景有5%微差，这个切点能否隐藏？
3. B首是否重新演了A尾已经完成的动作？
4. 是否同主体同景别同构图？若是，为什么必须这样？
5. 这个接口是否新增了无意义镜头或时长？
