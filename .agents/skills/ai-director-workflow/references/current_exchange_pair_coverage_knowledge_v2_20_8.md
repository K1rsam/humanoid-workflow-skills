# V2.20.8 当前交流对子与关系镜语义所有权

## 核心分离

`physical_presence`、Canonical Blocking与`current_exchange_pair`是三种不同状态：

- `physical_presence`回答谁仍在现场；
- Canonical Blocking回答人物实际站在哪里、如何朝向、持有什么；
- `current_exchange_pair`回答当前一句话、反应或关系位只属于哪两个人。

人物仍在场不等于仍在当前交流对子。非当前交流人物不得仅凭“物理在场”成为前景肩、反打对象、长对白听者或关系轴成员。

## 每Beat必备字段

对话、问答、汇报、质问、打断、私下交谈及画外续说Beat必须建立：

- `audio_owner`
- `visual_owner`
- `addressed_listener`
- `current_exchange_pair=[A,B]`
- `exchange_revision`
- `pair_revision_reason`（仅对子变化时）
- `nonparticipant_presence`（仍在场但不参与本轮交流者）

`current_exchange_pair`必须来自剧本说话对象、相邻问答、明确称呼、视线/动作接收者和本Beat表演设计；禁止按资产清单顺序、人物姓名排序、站位锁定出现顺序或“第一个在场主要人物”选择。

## 对子切换

出现以下事件后，下一镜设计前必须重新判定对子：

- 人物进入、离开、下台、转身走开、跟上或追上；
- 私下交谈从群体场面中分离；
- 新人物接话、打断、被点名或接管汇报；
- 电话/免提/OS/OV改变声音来源或实际听者；
- 主要对峙对象变化。

对子切换只更新交流语义，不允许借机重排Canonical站位。未进入新对子的人可以留在远处背景，但不得继续拥有关系镜资格。

## 长对白反应镜

长对白需要切听者时：

1. `audio_owner`保持原说话人；
2. `visual_owner`只能是`current_exchange_pair`中另一人；
3. 反应读取该听者的人物Bible；
4. 听者不说话、嘴唇静止；
5. 非对子人物不得因为更重要、资产更稳定或仍在画面中而被选为听者。

若对子缺失或说话人不属于对子，必须RETURN_UPSTREAM，禁止从所有在场人物中猜选。

## 4:1单人Coverage

净单人近景/当前对子关系位4:1只在语义合法的候选池内平衡：

- `clean single`不得保留任何人物关系前景、虚焦肩背或“从某人一侧保留关系背景”；
- `relationship single`的主体与前景肩主人必须恰好组成`current_exchange_pair`；
- 当前Beat没有合法对子时，该镜只能保持净单人，配额转移到同集其他合法对话Beat；
- 比例目标不得覆盖关系语义真相。

## 编译与QA顺序

Raw卡在资产finalizer之前依次运行：

1. `rebalance_single_relation_coverage_v2_20_11.py --exchange-ledger ... --strict-current-exchange`
2. `enforce_clean_single_closeup_v2_20_6.py` 只读核对已选构图
3. `enforce_current_exchange_pair_v2_20_8.py` 只读定位须核实的人物关系
4. `finalize_seedance_prompt.py`

正式项目在Skill17前运行：

`python scripts/qa_current_exchange_pair_v2_20_8.py <project> --exchange-ledger <project>/state/current_exchange_pair_ledger_v2_20_8.json`

## HARD FAIL

- `CURRENT_EXCHANGE_PAIR_MISSING`
- `CURRENT_EXCHANGE_PAIR_STALE_AFTER_BEAT_CHANGE`
- `LONG_DIALOGUE_SPEAKER_OUTSIDE_CURRENT_PAIR`
- `CURRENT_EXCHANGE_PARTNER_NOT_PHYSICAL`
- `RELATION_SINGLE_OWNER_OUTSIDE_CURRENT_PAIR`
- `NONPARTICIPANT_RELATIONSHIP_LEAK`
- `RELATION_VISUAL_OWNER_OUTSIDE_CURRENT_PAIR`
- `RELATION_FOREGROUND_NOT_CURRENT_PARTNER`
- `NONPARTICIPANT_REACTION_OWNER`
- `CLEAN_SINGLE_RELATIONSHIP_LEAK`

这些错误不得由4:1比例、命名轴线完整性或总分平均覆盖。关系判定回Skill08/11，物理在场回09/10/10B，反应表演回08/08X，编译语法回14，再重新经过15→16→17。
