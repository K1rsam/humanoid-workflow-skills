# V2.19.3 Style Applicability Gate & Escalation Continuity

## 1. Reference Style Decomposition
任何参考视频/截图先拆成：
1. INVARIANT_STYLE_DNA：可跨全剧继承的渲染/摄影/材质质量。
2. CONDITIONAL_LOOK：只在特定世界等级、环境或剧情事件下启用的色彩、神性光、粒子、森林雾、水花、超自然辉光等。

禁止把参考视频的具体环境、颜色、特效密度直接等同于全剧母风格。

## 2. Scene Style Applicability Gate
每个场景开工前依次判断：
1. 当前 World Level = L1/L2/L3/L4？
2. 当前场景的现实环境与光源是什么？
3. 当前剧情是否发生修仙VFX事件？
4. 参考片哪些特征属于 Style DNA，必须继承？
5. 哪些属于 Conditional Look，当前允许到什么强度？
6. 是否存在 Asset Truth / Shot Look 边界冲突？

### 示例
姜家大厅 L1：
- 高级皮肤/发丝/材质：YES
- 柔和高光滚降：YES
- 电影级空间层次：YES
- 满屏金色粒子：NO
- 强神性体积光：LOW/NO unless motivated
- 固定绿金滤镜：NO

大瀑布 L3：
- 高级皮肤/材质：YES
- 水汽空气层：YES
- 神性侧逆光/体积光：YES
- 剧情有灵气或法术时的克制粒子/飞剑轨迹：YES
- 游戏技能堆叠：NO

缥缈仙城 L4：
- 超现实尺度：YES
- 多层空气透视：YES
- 神性高空光线：YES
- 高阶VFX：YES when story-motivated
- 材质/光照游戏化：NO

## 3. Visual Escalation Continuity
L1→L2→L3→L4 是“同一个世界的视觉升级”，不是更换风格片种。
升级项可包括：
- 空间尺度
- 建筑工艺与礼制
- 空气纵深
- 神性光
- VFX规模
- 超现实程度
但以下 Style DNA 不得下降：
- 真人可信度
- 材质真实性
- 柔和高光
- 暗部密度
- 色彩完成度
- 摄影动机
- VFX物理融合

## 4. Seedance 2.5 Compilation Policy
最终 Prompt采用“半参数化”：
- 后台可使用 enum / 0–5等级 / 分类字段；
- 前台优先编译成模型可看见的视觉结果；
- 禁止把内部 `FANTASY_DENSITY=3.5/5`、`BEAUTY_GRADE=4/5` 等机器字段直接泄露；
- 只有焦段/机位等在当前镜头确有控制价值且模型实测支持时，才允许保留少量数字参数；
- 避免毫米、百分比、伪物理精度。

## 5. Hard Fail
- MOTHER_VISUAL_BIBLE_MISSING
- STYLE_REFERENCE_NOT_DECOMPOSED
- REFERENCE_STYLE_OVERAPPLIED
- WORLD_LEVEL_LOOK_CONFLICT
- STYLE_DNA_DROPPED
- CONDITIONAL_LOOK_UNMOTIVATED
- CHARACTER_BEAUTY_GRADE_DRIFT
- ASSET_SHOT_LOOK_CONTAMINATION
- VISUAL_ESCALATION_FLAT
- STYLE_INTERNAL_PARAMETER_LEAK
- UNAUTHORIZED_STYLE_MIX
