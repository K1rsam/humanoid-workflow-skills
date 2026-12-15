# V12 人物登记、试样与送模（遵循旧版 V2.1.6 人物审美基线）

先读[人物审美：影视选角感＋商业短剧精致度（V2.1.6）](character_aesthetics.md)、[正式人物五视图模板](../templates/character/character_asset_prompt_template.md)与[三库视觉锚点必要性、共用与名实一致规范](../../humanoid-one-click/references/asset-economy-and-sharing.md)。人物设计默认走 **`image_aesthetic_profile=project`（剧本真源优先，真实骨相、真实年龄感、真实年代/职业衣料与自然体态）**，不默认偶像化或磨皮；对导演明确选定且核实 18–39 岁的漂亮成年女性（`figure_profile=adult_glamour_female`），采用正面弧面/胸省 + 真实 90° 侧面胸峰自然前隆回收到腰前 + 修长比例 + 端庄领口的双视角结构写法（厚冬装保厚度、孕态等优先，严禁套用于未成年/长辈/大妈/丑角）。仅对需要视觉锚点持续辨认的角色建单人五视图；一次性龙套与群演优先归入通用群演合板或随镜描述。

## 从剧本到人物板

1. 逐场标出最能说明身份、年龄、职业、季节及持续造型变化的镜头，记录每组同场人物的外貌区别。同一人同日同装优先复用。短暂动作、神情或湿发只在该镜出现时随镜描述。
2. 分开记录姓名别称对应的 `story_character_id`、本人当前年龄依据、`identity_id`、`hair_version`、服装场合和可见状态。人物选角、衣装和剧情要求同步写入导演登记、送模队列和实际提示词。不得逐件衣服创建独立身份。
3. 用原文和分镜分别核对状态。把保持项写在 `keep`，把当前必须看到的结果写在 `change`。先改掉旧提示中互相矛盾的描述，再生成唯一清稿。拿掉上一套服装的词，移除母图上的手持动作和遮脸姿势。
4. 用下方结构起草，再做五视图、版本、参考、媒介和首批选角检查。导演冻结和离线复核都检查基础稿与 B 案联动稿。不要在冻结后用临时脚本重写队列。

## 一条单人队列记录

以下演示工作稿中的数据关系。按本剧替换人物、实看依据和状态。本例假定本机没有可用原图，避免虚构看图经历。示例还需搭配项目配置、出镜台账、双方案试样和导演独审记录才能冻结。

```json
{
  "reference": "店主值班CH",
  "asset_kind": "character",
  "board_layout": "five_view",
  "story_character_id": "shopkeeper",
  "identity_id": "shopkeeper-adult",
  "age_stage": "adult",
  "role_tier": "lead",
  "hair_version": "swept",
  "figure_profile": "general",
  "figure_profile_reason": "店主常年站柜，肩背厚实，眼梢有笑纹。",
  "wardrobe_occasion": "冬日值班",
  "wardrobe_signature": "深青立领棉袄",
  "casting_design": {
    "casting": "方脸钝颌，宽眉深眼，鼻梁直，唇线收紧",
    "skin": "颊部暖色过渡至眼尾细纹",
    "hair": "银灰短发偏分，两鬓贴耳",
    "wardrobe": "肩袖留余量，深灰直筒裤配布鞋",
    "fabric": "斜纹棉厚领，肘弯圆褶",
    "light": "柔侧光勾亮发缘与深领",
    "keep": "肩背敦实，目光沉稳",
    "change": "袖口加厚，领扣扣至第二颗",
    "contrast": "比同场伙计下颌宽，眉峰较低",
    "reference_studies": [],
    "reference_gap": "公开版未安装原图，此处只依据剧本和文字规范设计"
  },
  "depends_on": [],
  "prompt": "16:9 单人五视图，浅灰底。左一正面与左二90度侧面自锁骨裁切，头部和下巴完全不入画，完整保留鞋底。左三背面从头顶至鞋底完整。右上正脸、右下45度侧脸，双手自然空置。方脸钝颌，宽眉深眼，鼻梁直，唇线收紧。颊部暖色过渡至眼尾细纹。银灰短发偏分，两鬓贴耳。深青立领棉袄。肩袖留余量，深灰直筒裤配布鞋。斜纹棉厚领，肘弯圆褶。柔侧光勾亮发缘与深领。肩背敦实，目光沉稳。袖口加厚，领扣扣至第二颗。"
}
```

- `role_tier` 可取核心主演 `lead`、重要角色 `main`、主要反派 `antagonist`、普通配角 `support`、短暂登场 `minor`。这里的 `minor` 仅指戏份，年龄另按 `age` 或 `age_stage` 判断。纯配角片段在项目配置的 `no_lead_reason` 说明范围。已知主演不能全部降成配角。
- `casting_design` 前六项依次记录选角、皮肤与妆容、发型、服装、面料和光影。另有 `keep` 和 `change` 两项可见特征。正文中逐项保留原短句及 `wardrobe_signature`。 `contrast` 只用于并排比较，不将其他人写进单人提示。
- 从 `gpt-image25-asset-workflow/scripts` 导入 `image_craft.render_design(row)` 可拼出可见部分。先把返回文字和本剧版式、年龄、体态等要求组成 `prompt` 再冻结。统一调用器执行 `compile_prompt(row, medium=...)` 补技术指令并重查。仿真人按皮肤与衣料，3D 按体块与表面，2D 按线条与形色分别写具体决定。
- 群演用 `asset_kind=extras` 或 `group`，动物用 `animal`，分别选相符版式，省略单人 `casting_design`。角色中无法单独辨认的背景人群无需分拆成选角试样。
- 年龄和体态专门要求沿用已审导演选择。儿童、年龄未明者按自然比例设计。明确孕期、分娩、产后、术后等改变轮廓的状态，在 `state_reason` 登记本人剧情依据并在 `change` 写状态和可见结果。已有明确孕月须保留该月数。以“八个月孕肚侧面明显前凸，前片留量，前摆略抬”为例，不能同时加入“腰前流畅回收”。

## 参考与版本

- `reference_studies` 逐项写实际看过的图。仅作观察可写 `{"source":"参考02","observation":"深色针织和呢料按织纹和反光分层，只取材料关系","usage":"study"}`。实际入模用 `usage=input`，`source` 填项目 `reference_assets` 中登记的 ID，行内 `reference_assets` 恰好列出这些 ID。模型输入另核对文件哈希与使用许可。项目内部母图走 `depends_on`，不重复登记成外部输入。完全没有可用原图时才填空列表和具体 `reference_gap`。
- 同人同龄只有一个身份母图。其他所有状态在 `depends_on` 直接列出该母图逻辑键，稳定的 `casting` 沿用同一段。年龄变化保留故事身份，按新年龄观察成长特征。
- 同发型沿用相同 `hair_version` 和 `hair`。只换衣服、湿发或一时凌乱时，把临时变化放入 `change`。真正剪发或由短发改盘髻时同步更新 `hair_version`、`hair` 及 `hair_change_reason`。写清本次造型和剧情依据。用额角、耳侧和后脑复查，脸部参考不得带回旧领、旧肩或旧发饰。
- 新剧首批 6–10 张。A 使用已登记正文，B 的 `alternate` 内含替代的 `casting_design`、`prompt` 及变化后的 `wardrobe_signature`。若同人多个状态共同继承 B 案，在同一试样 `related` 按各自 CH 键列同结构替换项，仍须保留各自的剧情状态。已确认身份的续季保持选角，只比较发型和服装方向。

## 退回与复核

按原始需求、实际送模、采用图三列定位问题。若要求被改写，按状态修正导演登记并重新冻结。若指令正确而画面不符，按当前指令和实图定位返修。身份通过、换装通过和状态通过分别核对。自动检查只判断有依据的结构、文本与一致性问题，不能证明演员吸引力或成图合格。
