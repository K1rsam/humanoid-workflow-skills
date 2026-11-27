# Skill 权限矩阵 — V2.7

| Skill | 主要写入 | 明确禁止 |
|---|---|---|
|01 原子化|源manifest/atoms|导演改写、改对白|
|02 剧作分析|dramaturgy/ambiguity|改剧情结果|
|03 视觉圣经|visual bible/style fingerprint|改剧情、改画幅|
|04 场景资产|asset context/每集清单|自动@、人物五官描点|
|05 时长切段|segment map/budget|跨集、默认跨场、删剧情凑秒|
|06 参考/Previs|reference target plan/shot-card blueprint|用参考改剧情、身份、资产空间、母Look；raw ref进Prompt|
|07 导演描述|treatment|新事件/新对白/重排事件|
|08 表演对白|performance|改对白、改走位/镜头结构|
|09 调度走位|blocking|改剧情/关键场景结构|
|10 连续状态|continuity ledger|改分镜/Prompt|
|11 分镜剪辑|shot plan|改原文/事件顺序；机械照搬参考；动作段不得越权重新发明或压缩Skill13A逐招|
|12 摄影执行|cinematography plan / lens-focus-light-physics|改shot顺序、visual owner、blocking、剧情、母Look|
|13 动作VFX（13A/13B）|combatant anchors / action atoms / threat queue / shot bindings / weapon-mount-injury state|改胜负/关键命中结果；13A不得设计镜头；13B不得越权重做摄影机位|
|14 Prompt编译|direct prompt|重新导演/改剧情；泄漏raw reference/后台参数|
|15 完整性核验|coverage/integrity findings|直接重写上游内容|
|16 最终评分|score state|修内容|
|17 最终校准|路由/状态/交付Gate|审美重写PASS+LOCKED内容|

任何Skill只能改“自己负责的字段”，跨权限修改视为HARD FAIL。
