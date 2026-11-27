# V2.19.4 Inline Asset Binding Compiler
## 目的
不改变既有资产匹配机制，只改变最终Seedance可执行Prompt中的资产引用写法。

旧的匹配器继续负责：
- 哪个文本片段匹配哪个场景资产；
- 哪个人名匹配哪个人物资产；
- 哪个道具名匹配哪个道具资产；
- 哪段声音/音色匹配哪个声音资产。

V2.19.4只负责把“已经匹配成功的资产”以内联格式重新编译到Prompt。

## 1. 唯一内联格式
人物：
`林屿@[林屿CH]`

场景：
`听雨阁三号包厢@[听雨阁三号包厢SC]`

道具：
`虾@[虾PR]`

声音：
`林屿的声音@[林屿的声音SE]`

如果一个角色同时存在人物资产和已匹配的声音资产：
`林屿@[林屿CH]@[林屿的声音SE]`

是否追加声音标签，完全由旧资产匹配结果决定；V2.19.4不得因为“角色正在说话”而自行虚构声音资产。

## 2. Scope
必须执行Inline Binding的区域：
- 【Seedance直接执行区】
- `站位锁定：`
- `开镜状态锚点：`
- 各`镜头N：`
- `声音锁定：`中出现且已被旧匹配器识别的声音资产
- Skill10C的【Seedance摆位参考执行区】
- 其他真正提交给生成模型执行的Prompt正文

禁止改写：
- 【剧本核对区｜不参与抽卡】
- `本片段对应原文`
- `分镜原文映射`

原因：核对区必须继续保持V2.18.1的逐字原文，不得插入资产标签破坏源文本完整性。

## 3. Every Occurrence Rule
同一个已匹配资产在同一镜头/同一Prompt中出现多次，每一次显式出现都必须绑定。

正确：
`林屿@[林屿CH]低头剥虾@[虾PR]，肖文山@[肖文山CH]看向林屿@[林屿CH]。`

错误：
`林屿@[林屿CH]低头剥虾，肖文山@[肖文山CH]看向林屿。`

“首次绑定后后面默认继承”不成立。

## 4. Append, Do Not Replace
保留可读实体名称，然后紧接资产标签：
`林屿@[林屿CH]`

禁止退化为：
`@[林屿CH]`

因为自然语言中的人物/物体身份仍然必须对模型和人工审阅可读。

## 5. No Space Rule
实体名与标签之间不加空格：
`林屿@[林屿CH]`
而不是：
`林屿 @[林屿CH]`

## 6. Old Matcher Owns Identity Resolution
V2.19.4不得修改老匹配机制：
- 不新增别名；
- 不自动猜资产；
- 不因为普通名词“看起来像道具”就生成PR标签；
- 不因为出现对白就自动生成SE标签；
- 不自行把“包厢”“圆桌”等泛词升级成场景/道具资产。

只有旧matcher返回confirmed match span后，Inline Binding Pass才能写标签。

若旧matcher把文本别名映射到Canonical asset handle：
可保留原文本词面，后接canonical handle。
例：
`三号包厢@[听雨阁三号包厢SC]`

## 7. Idempotency
已经正确绑定：
`林屿@[林屿CH]`
再次经过compiler必须保持原样，禁止：
`林屿@[林屿CH]@[林屿CH]`

标签内部文本也不得再次进入matcher。

## 8. Overlap / Span
重叠匹配完全沿用旧matcher的最终resolved span。
Inline Binding Pass不得重新执行最长词、别名或模糊匹配逻辑。
它只消费：
`surface_text + canonical_asset_handle + asset_type + span`

## 9. Pronoun Rule
不把“他/她/他们/其”自动改写成人名只为绑定资产。
只有原Prompt里明确出现资产实体名时才内联。

## 10. Source Example

### Before
`OV林屿：八年同学会……镜头收在桌边群像中最安静的林屿。`

### After
`OV林屿@[林屿CH]：八年同学会……镜头收在桌边群像中最安静的林屿@[林屿CH]。`

### Before
`林屿位于画面左中部，李俊保持边缘关系，肖文山在隔桌后景可辨。林屿低头剥虾。`

### After
`林屿@[林屿CH]位于画面左中部，李俊@[李俊CH]保持边缘关系，肖文山@[肖文山CH]在隔桌后景可辨。林屿@[林屿CH]低头剥虾@[虾PR]。`

注意：只有“虾”已经被旧匹配器确认是`虾PR`时才加`@[虾PR]`。

## 11. Compiler Order
Skill14内部顺序：
1. 剧情/对白/摄影/锚点正常编译；
2. Style/空间/VFX等现有编译完成；
3. 调用旧Asset Matcher得到resolved asset spans；
4. 执行Inline Asset Binding Pass；
5. 执行idempotency与scope检查；
6. 交Skill15 QA；
7. Skill17仍然最后。

## 12. HARD FAIL
- `MATCHED_ASSET_TAG_MISSING`
- `ASSET_TAG_FORMAT_DRIFT`
- `ASSET_TAG_CATEGORY_MISMATCH`
- `ASSET_TAG_DOUBLE_BIND`
- `ASSET_TAG_IN_AUDIT_SOURCE`
- `UNMATCHED_ASSET_TAG_INVENTED`
- `ASSET_INLINE_BINDING_NOT_IDEMPOTENT`
- `VOICE_ASSET_BINDING_MISSING`（仅旧matcher已确认SE资产时）
