# V12 人物实图复核

## 先看实图，再记录判断

在本技能目录运行。工作目录、审图输出和正式引用图片目录彼此分开。审图工具读取平铺 PNG 目录或已采用清单。对未采用候选使用独立工作目录。预览图不进入交付库。

```powershell
python scripts/build_review_sheets.py sheets 试审原图 审图/全身
python scripts/build_review_sheets.py details 试审原图 审图/局部 --only 角色-记者外勤.png
python scripts/build_review_sheets.py cast-faces 试审原图 审图/同场 --blind --only 角色-记者外勤.png --only 角色-编辑日常.png
python scripts/build_review_sheets.py identity-rows 试审原图 审图/换装 --batch state/base_image_prompt_batch.json
```

| 模式 | 先观察 | 验收记录 |
|---|---|---|
| thumbnail | 暂不放大，观察轮廓、颜色、领脸明暗和第一眼气质 | 主角身份或职业如何从全身读出 |
| native | 原尺寸看发根、鬓角、眉眼、唇颊、领肩、袖口、裤脚和鞋 | 写出眼神、发束、材质或受力的具体位置。细节看不清须回原图 |
| cast | 同场匿名比对正脸和斜侧，先记录编号，再查 blind_faces_report.json 的编号表 | 区分眉眼、颧颊和下颌，不能只靠换色、眼镜和发饰。无其他人时说明范围和个人记忆点 |
| continuity | 按首次出场顺序并排看本人母图与各套造型 | 点明哪处仍像本人、哪处必须改变、旧造型有没有残留。首套核对设计依据 |
| layout | 全板核对五格，再对原剧本关键镜头 | 检查每格裁切、五官无遮挡、衣色款式一致、鞋脚与状态可见 |

五视图要逐格记录。左一 front_body 正面从锁骨至鞋底。左二 side_body 为严格侧身，检验衣层、体量和剧情状态。左三 back 从后脑发顶到鞋跟。右上 front_face 正脸，右下 angled_face 约 45°，两格均要看下颌、帽饰及衣领。格数不对、头像遮挡、指定衣色缺失或持续状态与事实冲突时退回。暂时表情与手持动作留给分镜。

衣色有争议时可在中性光、无边缘的衣料内部手选矩形，记录左上角 x、y 及宽高。以下仅为调用示例。

```powershell
python scripts/image_pixel_review.py garment-sample 试审原图/角色-记者外勤.png 810 240 100 80 --expected 23416D
```

输出图像 SHA-256、区域、中位 RGB 和色相差。对照色来自已核实的设计或标为示意的色样。色相差超过 60°、过暗或接近灰色时返回 REVIEW，需看原图确认。脚本不识别衣服，也不判断造型好坏。仿真人观察肤质和实际面料，3D 观察形体、发束建模与着色，2D 观察轮廓和形色概括。

## 质量记录

继续用 V2 资产与质检 JSON。新项目的采用清单顶层增加 `"review_protocol":"humanoid-review/v12"`。接收冻结包时还要把交接文件自身的 SHA-256 记入 `text_handoff_sha256`。V1–V11 无需补造记录。

- 单人角色的 `role_tier`、故事身份和发型版本须与实际选中的队列一致。动物使用 `asset_kind=animal`、`stage=animal`、`bindings=[]`、`has_people=false`，保留角色文件名前缀和 CH 引用，按种类、个体标记、实际形态和布局验收。
- 沿用 [V2 检查项](../modules/17_quality_gate.md)。每个适用的通过项在 `image_ids` 引用这张最终图，逐项写不同可见事实。对比本人时把母图证据一并登记在 `images` 与 `identity_consistency.image_ids`，对比同场人物时在 `cast_distinction.image_ids` 引用对照图。不要把整套评语复制到其他图片。
- 单人板的质量 JSON 新增 `visual_review`。以下是待审结构，字段值须由逐图观察填写。试样阶段使用预览工具给出的同名五项，不要求 panels。正式板即使来自试样也要补齐逐格观察。

```json
{
  "sha256": "填写当前实图的64位小写哈希",
  "keep": "逐字对应已选 casting_design.keep",
  "change": "逐字对应已选 casting_design.change",
  "thumbnail": {"status": "pending", "location": "全身轮廓", "observation": "待观察"},
  "native": {"status": "pending", "location": "右上与左一", "observation": "待观察"},
  "cast": {"status": "pending", "location": "同场正脸与斜侧", "observation": "待观察"},
  "continuity": {"status": "pending", "location": "同人正侧与母图", "observation": "待观察"},
  "layout": {"status": "pending", "location": "左三格及右两格", "observation": "待观察"},
  "panels": {
    "front_body": "待观察",
    "side_body": "待观察",
    "back": "待观察",
    "front_face": "待观察",
    "angled_face": "待观察"
  }
}
```

五项状态为 pending、pass、fail 或 unclear。看不清记 unclear，对应 V2 检查项为 pending。存在任何未决项时 `passed=false`。系统性缺陷将母版转为 `revision_needed`，暂停其衍生，追溯已使用旧图的任务。修图或更换母图后重新取哈希、复核受影响图和回执。工具只检查证据一致性，审美仍由检查者看原图判断。

冻结包内同片出镜的主角、重要角色、反派，相互之间及与常规配角之间，每对演员至少有一份匿名并看证据。任选一方的 `checks.cast_distinction.image_ids` 引用本人和对方已采用图，描述可见差别。比较按故事人物去重，换装或再同场无需重复登记同一对。单人片段、群演、动物和 minor 不额外触发配对。

## 身份与区域

`identity_master` 的 `board_layout` 使用 five_view。分别登记 `hair_regions`、`face_regions`、`collar_regions`。每组为两个 [x,y,width,height] 整数矩形，按右上、右下排序。取发顶观察带、五官稳定区、领肩观察带，上下分离，横向对应。锁脸区域只用 face_regions。不可沿用整张头像格坐标。看不清稳定区、头姿不匹配或遮住面部时重新制作。

- 每个同人同龄发型使用一份确认的区域和母图。换装继续比对稳定区原像素，不能将新衣装自封为新身份。
- 真实发型变更由导演在队列登记 `hair_change_reason`。同一故事身份、同龄身份及版本下，可为新发型登记独立 `character_id` 及已审发型母图。定稿仍直接依赖唯一同龄身份母图，实审要同时核对本人。后续同发型换装继续核验该发型母图稳定区。
- 孕期、医疗等明确身体状态以已登记的 `state_reason` 和 `casting_design.change` 为准，侧面对照剧情要求。禁止日常收腰和常规身形条件覆盖这些事实。

## 验证

```powershell
python scripts/validate_records.py --manifest state/manifest.json --text-package 文字包 --before-generation
python scripts/validate_records.py --manifest state/manifest.json --text-package 文字包 --work-dir image-production
python scripts/validate_records.py --manifest state/manifest.json --prompt-batch state/base_image_prompt_batch.json --config state/project_config.json --work-dir image-production
```

前两条为冻结文字包登记和最终核对。第三条仅供独立生图。正式采用需要当前试样选择、对应文件和生产回执，默认读取工作目录下 receipts，必要时可用 `--receipts` 指定。单独检查 `--manifest` 或 `--quality` 不等同于完成交付验收。
