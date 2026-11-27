# Platform Invocation Contract — V2.17.0

## 目标

宿主平台无对话调用AI导演工作流。模型能力、导演容器上限与剧情自然抽卡时长必须分离，模型切换先重新解析容器，再进入Skill05。

## 输入契约

必需：
- `script`：剧本文件路径或平台挂载路径；
- `aspect_ratio`：`W:H`，如16:9、9:16。

可选：
- `model`：未传时解析为`Seedance 2.0`；
- `requested_container_seconds`：请求的导演容器上限；
- `container_source`：`USER_EXPLICIT / MODEL_DEFAULT / PROJECT_DEFAULT / LEGACY_INHERITED`；
- `previous_model`：切模型时传入；
- `project_title`。

没有请求容器时使用当前模型默认并记录`MODEL_DEFAULT`。兼容参数`segment_seconds`仅代表显式请求值，不能替代来源字段。

## Capability Resolver

当前项目能力表：
- Seedance 2.0：最大15秒，默认15秒；
- Seedance 2.5：最大30秒，默认30秒。

解析结果写入：
- `model_max_card_seconds`
- `minimum_segment_seconds`
- `director_container_ceiling_seconds`
- `effective_card_cap`
- `container_source`

2.0→2.5时，旧15秒若来自`MODEL_DEFAULT`或`LEGACY_INHERITED`，重算为30秒默认上限；若来自`USER_EXPLICIT`，保持15秒。用户显式请求超过模型能力时返回结构化错误。

## 无对话约束

- 禁止询问模型、时长或画幅；
- 缺失画幅或非法组合返回机器可读错误；
- 剧本歧义写入review状态，独立内容继续；
- `draw_duration_seconds` 由自然时长决定。Humanoid 独立片段使用 4 秒及以上的整数秒，且不超过已锁容器上限（Seedance 2.0 最多 15 秒，2.5 最多 30 秒）。低于 4 秒的有效容器上限在初始化时返回结构化错误。

## 初始化示例

模型默认容器：

```bash
python scripts/init_project.py input/script.docx --model "Seedance 2.5" --aspect-ratio 16:9
```

用户明确选择15秒：

```bash
python scripts/init_project.py input/script.docx --model "Seedance 2.5" --requested-container-seconds 15 --container-source USER_EXPLICIT --aspect-ratio 16:9
```

模型切换且旧15秒来自默认：

```bash
python scripts/init_project.py input/script.docx --model "Seedance 2.5" --previous-model "Seedance 2.0" --requested-container-seconds 15 --container-source MODEL_DEFAULT --aspect-ratio 16:9
```

## 环境变量

- `AI_DIRECTOR_MODEL`
- `AI_DIRECTOR_PREVIOUS_MODEL`
- `AI_DIRECTOR_REQUESTED_CONTAINER_SECONDS`
- `AI_DIRECTOR_CONTAINER_SOURCE`
- `AI_DIRECTOR_ASPECT_RATIO`
- 兼容：`AI_DIRECTOR_SEGMENT_SECONDS`

解析完成后写入`project_config.json`并锁定；中途Skill不得自行修改能力或来源真相。
