# 正本场头与批次接缝

在 01 原子化前运行。它复用导演的 DOCX 正文提取器，按原文件 SHA-256 建一个当前索引；每场记录原始场头、地点/日夜/人物原文及行号、首句原文和本场正文起止行。作者、整编、独审从同一个索引定位正本，原稿中早于首个场号的动作或对白也纳入范围。

~~~
python -X utf8 <导演目录>/scripts/text_batch_evidence.py source <正本.docx> --output <工作区>/state/source_evidence.json
~~~

核对索引覆盖本次原文范围。前置书名、提要等行数记在 before_first_episode_lines；若这些行含正文，先核实并补足来源归属。单场无场号仍按紧随集头的场景资料开工。开头没有“第1集”但有真实的 1-1 时按实识别；只有第2集时就从第2集开始。纯单集裸稿采用已确认的 --default-episode N。遇重复或倒序集号先用原文解决。报告对原文保留范围，01 的剧本原子与逐字校验仍负责判定对白、画外声和动作。跨电脑重定位时以源文件哈希识别。

## 本批写稿材料

02 已经全读正本。长剧进入本批时，用 `brief` 取所选各集的完整文字、原始行号和这批直接使用的资产键。已有真实上批末镜时一同带入。主创、整编和独审共用这份材料及其指纹；各岗直接处理同一份工作稿。当前稿沿用原场、已确认的厅室拓扑和人物状态。确需补图就在该镜登记真实缺项。

~~~powershell
python -X utf8 <导演目录>/scripts/text_batch_evidence.py brief <正本.docx> --episodes 6-9 --expect-source-sha256 <开工源稿指纹> --assets <工作区>/state/base_image_prompt_batch.json --previous-md <上批采用稿.md>
~~~

第一批省去 `--previous-md`，建库前可省去 `--assets`。输入是本项目已经选用的相邻稿，核对返回的 `md_sha256` 与其已有采用记录。一段仍在手中使用的道具跟实际动作续挂；仅供制图依赖的母版不会因此被派给镜头。前置提要和设定沿用 01/02 取证的已确认结论。默认写到标准输出；需要跨岗位传递文件时加 `--output`，每批只用同一份工作区材料。

## 整编与独审接缝

整编交锁后读实际的标准化主分镜 MD。按现实批次的尾集号选择 --batch-ends，例如 2、4、6 集分三批。省略该项时取输入中每对相邻集；有意跨集选段用独审意见注明断点。初跑返回待审双方的真实末镜、首镜、声明、站位或已授权线稿绑定、视听前缀和边界时间。独审逐对写出实际发生的接续或换场依据，填在每行 note 内；整批回执一次登记。原始 JSON 的其余字段保留。

~~~
python -X utf8 <导演目录>/scripts/text_batch_evidence.py seams <标准分镜.md> --ledger <工作区>/state/seam_reviews.sqlite --batch-ends 2,4,6 --output <工作区>/state/seam_pending.json
python -X utf8 <导演目录>/scripts/text_batch_evidence.py approve <标准分镜.md> --ledger <工作区>/state/seam_reviews.sqlite --batch-ends 2,4,6 --reviews <已填写的seam_pending.json>
python -X utf8 <导演目录>/scripts/text_batch_evidence.py seams <标准分镜.md> --ledger <工作区>/state/seam_reviews.sqlite --batch-ends 2,4,6 --require-reviewed
~~~

seams 默认只读台账；加 --require-reviewed 时，未审边界返回 1，输入或格式错误返回 2。approve 检查整组依据后一次提交，旧稿证据无效时重取当前边界。一次仅存相邻边界哈希和独审意见；当前报告覆盖写，成功后可回收。批中段改动后重新核正文与受影响集的内容哈希，接口与上下游站位、场景、首末镜未变的原审结论继续有效。局部状态在上一镜改变、末镜没有写出变化时，整编要先把真实终态落实到末镜或续镜的开镜锚点，再复核边界。该门禁验证已读版本与独审记录的对应关系，质量脚本、原文核验和实图审核仍按各自阶段执行。
