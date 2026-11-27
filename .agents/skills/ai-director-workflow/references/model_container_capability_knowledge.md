# Model–Container Capability Knowledge — V2.17.0

## 目标
把“模型能力”“导演容器上限”“剧情自然时长”彻底分开，修复模型从Seedance 2.0切换到2.5后仍继承15秒容器的状态污染。

## 三个不同概念
1. `model_max_card_seconds`：当前模型允许的单张执行卡上限。
2. `director_container_ceiling_seconds`：本次平台/项目允许当前卡最多使用多少秒。
3. `draw_duration_seconds`：当前剧情真正建议抽多少秒，由自然时长决定。

禁止把三者合并成一个`duration`字段。

## 当前项目能力表
- Seedance 2.0：`model_max_card_seconds = 15`
- Seedance 2.5：`model_max_card_seconds = 30`

该表是本项目平台运行约定；未来模型能力变化必须只改能力表，不散落修改各Skill。

## container_source
容器必须记录来源：
- `USER_EXPLICIT`：用户/平台明确选择。切模型后仍尊重，只要不超过新模型能力。
- `MODEL_DEFAULT`：由模型默认产生。切模型必须重新解析。
- `PROJECT_DEFAULT`：项目默认。若模型能力变化使旧值失去语义，由Resolver重新校正。
- `LEGACY_INHERITED`：历史状态继承值。切模型时不得粘住旧模型上限。

## 核心例子
### 2.0 → 2.5，只改模型
旧状态：2.0 / 15秒 / `MODEL_DEFAULT`。
切换2.5后：自动变为2.5 / 30秒上限。
若自然剧情17秒：输出一张17秒卡，不拆成15+2，也不填30秒。

### 2.5 + 用户明确15秒
若`container_source = USER_EXPLICIT`，继续保持15秒。自然剧情17秒时必须按Beat拆卡。

### 2.5 + 自然剧情11秒
即使容器上限30秒，也只输出约11秒的`draw_duration_seconds`，禁止填满30秒。

## 禁止
- 模型版本改变，但容器默认值无条件保持不变；
- 把2.5=30秒理解为每卡必须30秒；
- 用户明确选15秒后擅自升级为30秒；
- Skill05自己猜模型能力，不读取Resolver结果。

## HARD FAIL
- `STALE_CONTAINER_AFTER_MODEL_SWITCH`
- `MODEL_CONTAINER_CAPABILITY_CONFLICT`
- `USER_CONTAINER_OVERRIDE_IGNORED`
- `DRAW_DURATION_EXCEEDS_EFFECTIVE_CAP`
- `MODEL_CAP_AS_DURATION_TARGET`
