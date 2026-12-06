# V2.20.9 台词冲击、动作反应与表演准备链

## 1. 两个独立Gate

台词切反应不再只由时长触发：

- 连续台词按自然表达、信息抵达和受作用者的实际反应设计画面。
- `DRAMATIC_IMPACT_GATE`：羞辱、威胁、试探、揭露、善意维护、权力反转或边界侵犯的反应要可见，依剧情选择同镜呈现或在冲击点切受作用人物。

能同镜看清刺激与作用结果时优先连续呈现。切镜转移视觉所有权，台词、Natural Runtime、事件顺序按实际原声和动作执行。

## 2. 交流对子与反应权属分离

`current_exchange_pair`继续唯一拥有relationship single、OTS前景肩与命名轴线。反应镜另读取：

- `direct_addressee`：台词直接说给谁；
- `dramatic_target`：这句话真正打击、维护或改变谁；
- `action_target`：抢夺、推搡、泼酒、夺物等动作直接作用于谁；
- `dramatic_counterparty`：权力变化主要落到谁；
- `authorized_secondary_reactions`：有明确剧本证据的同谋、竞争者或关键旁观者。

次级反应者必须记录具体`evidence`。物理在场、角色重要、资产稳定或靠近说话者都不是反应资格。关系位即使拍反应，也仍只能使用当前交流对子；对子外的合法反应使用clean single、真实群像层或有动机的焦点转移，不能伪造关系轴。

## 3. 连续攻击反应债务

同一人物连续成为点名、嘲讽、施压或善意维护的目标时，建立`reaction_budget`：

- 默认最多允许两个有效冲击连续发生而完全看不到目标；
- 可以用一个有积累过程的反应镜承接多句，不要求逐句切；
- 不同信息极性必须改变反应：羞辱、维护、诱导、真相和侵犯不能共用同一微表情模板；
- `max_reaction_shots`限制过度覆盖，禁止为了“有反应”把每句话剪碎。

## 4. 刺激主观评估

反应强度由角色知道什么、在乎什么和当前阶段决定，不由说话者音量决定。每个REQUIRED反应至少记录：

- `perceived_stakes`
- `knowledge_state`
- `response_mode`
- `required_visible_cues`
- `forbidden_visible_cues`

例如角色并无经济压力时，AA挑衅不得自动演成焦虑或心虚；同一角色在私人物品被抢、亲密对象被冒犯时，可以按Bible中的升级触发进入受控冷硬状态。

主要人物Bible新增：

- `stimulus_appraisal_profiles[]`
- `escalation_triggers[]`

它们只规定如何表演，不改变台词或剧情事实。

## 5. 台词前动作准备链

紧邻对白前的原文动作或连续状态收尾默认按以下顺序进入同一视觉句：

`完成上一动作 → 处理手中已有道具 → 调整姿态 → 锁定视线 → 开口`

若相邻动作与对白属于同一人物、同一机位、同一景别且没有新信息主人，必须合并；禁止把“靠回椅背”和紧接的对白拆成两个相似clean single形成跳切。动作必须在开口前完成，不能让模型同时做互相冲突的手部/躯干动作与口型表演。

## 6. 直接动作受害者反应

抢夺、推搡、夺手机、翻动物品、泼酒等直接作用事件必须形成：

`动作发起 → 接触/控制改变 → 动作目标即时反应 → 结果状态`

反应可在同镜或紧接下一镜出现，但不得延迟超过账本允许范围，不得直到目标开口时才第一次表现其察觉。道具归属、手部状态与目光落点必须继承。

## 7. 边界命令的可执行强度

“严肃地说”“愤怒地说”不构成充分执行说明。边界命令按人物Bible选择可听见、可看见的维度，例如：

- 音量压低而非吼叫；
- 语速短促；
- 重音落在真正的命令词；
- 句尾下沉、不给协商空间；
- 视线锁定动作责任人；
- 与上一动作状态连续的下颌、手部或重心变化。

不得机械要求所有命令都使用同一强度；必须由`escalation_trigger`授权。

## 8. 4:1与镜头经济性

优先级锁定：

`剧情受作用者/反应价值 > 表演与动作连续性 > 当前交流语义 > 净单人近景/当前对子关系位4:1摄影平衡`

4:1只能在视觉主人已经正确后决定使用净单人近景还是合法关系位，不得为了比例改换反应人物。每个反应镜必须通过Shot Necessity Test；没有独特刺激、状态变化或下一句来源的反应镜删除或合并。

## 9. 编译与QA顺序

Raw卡在资产finalizer前依次运行：

1. `enforce_split_dialogue_owner.py`
2. `rebalance_single_relation_coverage_v2_20_11.py --exchange-ledger ... --strict-current-exchange`
3. `enforce_clean_single_closeup_v2_20_6.py` 读取待核机位
4. `enforce_current_exchange_pair_v2_20_8.py --reaction-ledger ...` 核实际说者和受话人
5. `enforce_dialogue_action_reaction_coverage_v2_20_9.py` 核源动作与真实反应，主创据原场局修
6. `finalize_seedance_prompt.py`

Skill17前实际运行：

```text
python scripts/qa_character_stimulus_appraisal_v2_20_9.py <project>/state/character_performance_bible_v2_20_0.json
python scripts/qa_current_exchange_pair_v2_20_8.py <project> --exchange-ledger <project>/state/current_exchange_pair_ledger_v2_20_8.json --reaction-ledger <project>/state/reaction_impact_ledger_v2_20_9.json
python scripts/qa_dialogue_action_reaction_coverage_v2_20_9.py <project> --reaction-ledger <project>/state/reaction_impact_ledger_v2_20_9.json
```

## 10. HARD FAIL

- `REACTION_IMPACT_LEDGER_CARD_MISSING`
- `TARGETED_DIALOGUE_REACTION_MISSING`
- `REACTION_OWNER_WITHOUT_DRAMATIC_CAUSE`
- `SECONDARY_REACTION_EVIDENCE_MISSING`
- `CONSECUTIVE_ATTACK_REACTION_DEBT`
- `REACTION_OVER_COVERAGE`
- `REACTION_APPRAISAL_MISSING`
- `REACTION_APPRAISAL_DRIFT`
- `PRELINE_ACTION_STATE_UNRESOLVED`
- `SAME_SUBJECT_PRELINE_JUMP_CUT`
- `ACTION_TARGET_REACTION_MISSING`
- `BOUNDARY_COMMAND_INTENSITY_UNDERSPECIFIED`
- `CHARACTER_STIMULUS_APPRAISAL_MISSING`
- `CHARACTER_REACTION_MAGNITUDE_FLAT`
- `CHARACTER_ESCALATION_TRIGGER_MISSING`

按具体错误定位返修。表演认知回02A/08，反应权属与镜头选择回08/11/11X，动作状态回10/10B，编译表达回14，再重新经过15→16→17。
### 台词进行中反应与台词落点后反应

- `IMPACT / HELD`表示说话仍在继续，反应镜必须重申画外说话人并锁定听者嘴唇静止；
- `PRE_REPLY`表示上一句已经说完，听者先产生可见反应再开口，不得伪造画外续说；
- `POST_LINE`表示短台词完整落下后立即切反应，不得重复台词来制造audio owner；
- 两类时序都必须保持逐字对白、事件顺序和自然时长不变。
