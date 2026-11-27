# Rolling Continuity Checkpoint Knowledge（V2.17）

## 原则
Checkpoint的触发频率由状态风险决定，不由镜头数量决定。

高风险状态包括：
- world relation；
- pose/facing/gaze；
- contact；
- prop/hand；
- injury/fatigue/capability；
- motion/action phase；
- VFX persistent state；
- scene physical residue。

## Event-driven triggers
卡边界、换场、Blocking大变化、人物进出、道具转手、接触建立/解除、伤势变化、动作exchange结束、VFX状态变化、持续场景损坏/烟尘/水痕等发生时立即commit。

## Delta discipline
每个变化必须有来源拥有者和原因；无来源的变化不能提交。
Checkpoint发现冲突时不自己导演，只把问题回炉给状态拥有者。
