---
name: screenplay-atomizer
description: 完整读取整本剧本并原子化为可追溯源事实；建立稳定UID、canonical实体、逐字对白和剧情原子。只做源事实，不做导演改写。
---

# Skill 01：剧本原子化识别与熟读

## 任务
完整熟读整本剧本，把“不可篡改的源事实”变成结构化真源。禁止只读前几集后凭记忆继续。

## 输入字段
- 原始剧本文件
- `project_config.json`

## 可写字段
- `script_manifest.json`
- `script_atoms.json`
- canonical entities / aliases
- stable UID / source markers

## 禁止修改字段
- 原剧本文字
- 对白内容/标点所表达的打断、停顿、抢话意义
- 集/场归属
- 原事件先后顺序

## 原子类型
`DIALOGUE / ACTION / REACTION / EMOTION / INFO / PROP / ENTRY_EXIT / SPACE / VFX / CONTINUITY_TRIGGER`

每个原子必须含：稳定UID、episode_uid、scene_uid、source_start/end、verbatim text、sequence_index、参与人物、是否事件/状态、是否不可切断。

## 强制识别
沿用每场已读的原子与人物别名，写出[逐场角色证据](../../../references/cast-coverage.md)中的 identities 和 sources。再读一遍场头未列名的动作、反应、手部与进出；在原行区分具体人、纯画外声音、台词提及和匿名环境群体。

- 按正本出现顺序记录每个场头的集号、场号和原文位置，保留原有跳号及回切顺序。同一场内的换地点、闪回、镜头提示和场景资产变化，记在该场的原子上。
- 场头的内外、日夜、地点
- 人物与别名/称谓映射
- 动作、反应、对白、旁白、画外音、内心独白、电话声等声音类别
- 道具/关键信息/进入离开/状态变化
- 明确蒙太奇、回忆、梦境、时间跳跃、平行事件
- 破折号/省略号/抢话/被打断等对白节奏

## 完成标准
- 每集有完整 `source_text_full`
- 每个后续剧情事实可反查到原子UID与逐字原文
- 集数或文本解析异常只标记，不自行补剧情
