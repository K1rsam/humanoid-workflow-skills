# V2.19.5 Legacy Asset Registry & Exact Inline Binding

## 根因
V2.19.4的链路写成：
`Skill14 -> 旧Asset Matcher -> resolved spans -> inline`
但完整包里实际没有可调用的旧Asset Matcher / Registry接口，因此resolved spans为空时，Inline Binding会静默NO-OP。

## V2.19.5链路
`旧资产表/显式@Handle -> Skill04X Registry Adapter -> Skill14 exact inline binding -> Skill15 100% coverage QA`

## Before
```text
场景锚点：听雨阁三号包厢。
OV林屿：八年同学会……镜头收在最安静的林屿。
摄影机保持林屿—肖文山主轴同一侧，李俊保持边缘关系。
林屿低头剥虾。
```

## After
```text
场景锚点：听雨阁三号包厢@[听雨阁三号包厢SC]。
OV林屿@[林屿CH]：八年同学会……镜头收在最安静的林屿@[林屿CH]。
摄影机保持林屿@[林屿CH]—肖文山@[肖文山CH]主轴同一侧，李俊@[李俊CH]保持边缘关系。
林屿@[林屿CH]低头剥虾@[虾PR]。
```

## Legacy Handle Fallback
仅对旧资产表已登记实体补：CH / SC / PR / SE。不得扫描正文后把所有名词都资产化。

## Coverage
每张Seedance执行卡：
- expected_occurrences = 执行区中Registry surface的显式出现次数
- bound_occurrences = 正确绑定次数
只要expected>0，coverage必须100%。
