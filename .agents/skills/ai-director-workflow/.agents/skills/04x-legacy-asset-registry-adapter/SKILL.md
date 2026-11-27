---
name: 04x-legacy-asset-registry-adapter
description: 把当前任务明确给出的CH、SC、PR和SE资产Handle注册为最高优先级资产真源，为Seedance正式卡提供精确、幂等的后置绑定；不从普通正文猜测资产。
metadata:
  version: 2.19.6
  status: production
---

# Skill04X — Explicit Asset Inventory Registry Adapter
## V2.19.6

### 目的
V2.19.5仍然存在两个实际缺口：
1. 没有把用户当前任务中已经明确给出的`@[...CH/SC/PR/SE]`定义为强制Registry输入源；
2. 因此可能出现“场景SC有绑定，但人物CH/道具PR完全不绑定”的部分生效状态。

V2.19.6规定：**当前任务显式资产Handle是Registry的P0最高优先级真源。**

### Position
读取当前任务输入后立即运行，必须早于Skill14。

## 1. P0 Current Task Explicit Asset Inventory
必须扫描当前任务/项目输入中的资产声明，例如：

```text
场景：@[听雨阁三号包厢SC]
人物：@[林屿CH] @[肖文山CH] @[李俊CH]
道具：@[虾PR]
声音：@[林屿的声音SE]
```

也兼容：
```text
@林屿CH
@听雨阁三号包厢SC
@虾PR
```

只要Handle明确，就必须注册。

## 2. Handle → Exact Surface
- `@[林屿CH]` → surface=`林屿`, handle=`林屿CH`, type=`CH`
- `@[听雨阁三号包厢SC]` → surface=`听雨阁三号包厢`, handle=`听雨阁三号包厢SC`, type=`SC`
- `@[虾PR]` → surface=`虾`, handle=`虾PR`, type=`PR`
- `@[林屿的声音SE]` → surface=`林屿的声音`, handle=`林屿的声音SE`, type=`SE`

只移除末尾CH/SC/PR/SE，不修改主体名称。

## 3. Lower Priority Sources
P1：平台/项目资产表已有Canonical Handle。
P2：旧资产表确认资产存在但没Handle时，按旧格式补CH/SC/PR/SE。
P3：只有显式alias才能登记别名。

不得从普通正文猜资产。

## 4. Exact Matching
1. 只匹配Registry中已登记surface/alias。
2. `OV林屿`、`OS林屿`中的林屿可命中CH。
3. `剥虾`中的虾可命中已登记PR。
4. 不把代词改写成人名。
5. 重叠时最长已登记surface优先。
6. 已经正确带`@[handle]`的实体必须跳过，保证idempotency。
7. `@[...]`内部绝不再次匹配。

## 5. Rendered Text Protection
以下观众可见文字内容不插资产tag：
- `【字幕：...】`
- `【屏幕文字：...】`
- `【手机内容：...】`
- 其他明确要求原样显示的UI文字

例如：
`【字幕：林屿 家庭煮夫】`
保持原样。

但字幕块外：
`林屿低头剥虾`
必须变成：
`林屿@[林屿CH]低头剥虾@[虾PR]`

## 6. Mandatory Handoff
必须输出：
- asset_registry_status
- asset_registry
- asset_surface_index
- explicit_asset_inventory_count
- legacy_naming_fallback_used

当前任务只要出现任一`@[...CH/SC/PR/SE]`，Registry不得EMPTY。

## 7. No Silent / Partial No-op
以下HARD FAIL：
- 当前任务有显式Handle但Registry没构建；
- Registry READY且执行区有registered surface却0绑定；
- 输入同时有SC/CH/PR，但最终只SC绑定，CH/PR漏掉；
- Inline Binding Pass被跳过。

## 8. Scope
Audit Source继续逐字原文、0标签：
- 本片段对应原文
- 分镜原文映射

执行区必须绑定：
- 场景锚点/场景名
- 站位锁定
- 开镜状态锚点
- 镜头正文
- 声音锁定
- Blocking Reference执行正文
