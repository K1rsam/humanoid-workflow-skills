# 正本场头与批次接缝

在 01 原子化前运行。它复用导演的 DOCX 正文提取器，按原文件 SHA-256 建一个当前索引；每场记录原始场头、地点/日夜/人物原文及行号、首句原文和本场正文起止行。作者、整编、独审从同一个索引定位正本，原稿中早于首个场号的动作或对白也纳入范围。

~~~
python -X utf8 <导演目录>/scripts/text_batch_evidence.py source <正本.docx> --output <工作区>/state/source_evidence.json
~~~

核对索引覆盖本次原文范围。前置书名、提要等行数记在 before_first_episode_lines；若这些行含正文，先核实并补足来源归属。单场无场号仍按紧随集头的场景资料开工。开头没有“第1集”但有真实的 1-1 时按实识别；只有第2集时就从第2集开始。纯单集裸稿采用已确认的 --default-episode N。遇重复或倒序集号先用原文解决。报告对原文保留范围，01 的剧本原子与逐字校验仍负责判定对白、画外声和动作。跨电脑重定位时以源文件哈希识别。

## 本批写稿材料

02 已经全读正本。长剧进入本批时，用 `brief` 取所选各集的完整文字、原始行号和这批直接使用的资产键。已有真实上批末镜时一同带入。作者用于写稿和整编。独审先按下一节单独读实际片段，再展开这份材料核对。当前稿沿用原场、已确认的厅室拓扑和人物状态。确需补图就在该镜登记真实缺项。

~~~powershell
python -X utf8 <导演目录>/scripts/text_batch_evidence.py brief <正本.docx> --episodes 6-9 --expect-source-sha256 <开工源稿指纹> --assets <工作区>/state/base_image_prompt_batch.json --previous-md <上批采用稿.md>
~~~

第一批省去 `--previous-md`，建库前可省去 `--assets`。输入是本项目已经选用的相邻稿，核对返回的 `md_sha256` 与其已有采用记录。一段仍在手中使用的道具跟实际动作续挂；仅供制图依赖的母版不会因此被派给镜头。前置提要和设定沿用 01/02 取证的已确认结论。默认写到标准输出；需要跨岗位传递文件时加 `--output`，每批只用同一份工作区材料。

## V12 逐集单读与展开

开工按[逐集派工](episode_dispatch.md)固定连续集段。原作者完成整编并交锁，每路累计 3 集待审时停止领新集，有返修先修。主控按实际集序给独审派稿，独审未参与本轮创作。同一个审阅者先单读、再展开和签收，发现问题交回原作者，在当前稿上复审。

下例在导演目录下运行。`$MD` 是完整标准分镜，`$Queue` 是同版队列，`$Source` 是项目正本，`$SourceHash` 是开工时锁定的 SHA-256。原队列存在继承字段时，两条命令均加上与冻结相同的 `--registry $Registry --cast-coverage $Cast`。已合并的队列可直接用。首批省略上一批末镜。换版按不同输出名保留旧问题。

~~~powershell
python -X utf8 scripts/text_batch_evidence.py first-read $MD --episodes 6-8 --assets $Queue --output $First
python -X utf8 scripts/text_batch_evidence.py context $MD --episodes 6-8 --assets $Queue --first-read $First --source $Source --expect-source-sha256 $SourceHash --previous-md $Previous --output $Context
~~~

1. 先运行第一行。独审只打开 `$First`，逐集按 `segments` 的物理顺序单独读每片。只给各片的时窗、正文和当片使用的参考键。若已有对应通过验收的图，同时看当片所用版本。图片未制作时只核可见文字和引用，在实图阶段补验。不要提前递交正本、改写理由、上批结论或机器提示。
2. 逐片检查角色与镜头各自的方向、遮挡、声源、动作起止和信息揭晓时机。每集在 `episodes[].first_read` 用一句独立观察记录能看清的一拍或疑点，保留脚本给出的其余字段。读过的内容相互矛盾时写明位置。
3. 再运行第二行。脚本核单读稿与当前每片的原场出现顺序、时窗、展开前缀、站位、镜文、直接用图设计及上游母版。改稿或换母版使相应集的 `body_sha256` 变化。核对 `$Context` 的原稿、相邻末镜、用图和 `advisory` 后再查看正式镜头检查报告。意见需结合原文判断，保留剧情明确安排的错觉、异象和真实动作。
4. 将 `$Context` 的 `episode_reviews` 合入同一批[文字回执](../../humanoid-one-click/references/text-handoff.md)，按集填 `cut_evidence` 和返修条目 `issues`。每集证据指向当集、原场号、第几次出现、片、镜及正本行。涉及同一场号第 2 次出现时，保留原场号并写 `occurrence=2`。客观问题逐条解决，新稿重读受影响的集与边界。未受影响的独审证据可以复用。

每集的摘要只证明版本一致。真实独审、实图复核与派工记录由主控确认。V9–V11 已签包仍按旧证据验读。

## 整编与独审接缝

整编交锁后读实际的标准化主分镜 MD。按现实批次的尾集号选择 --batch-ends，例如 2、4、6 集分三批。省略该项时取输入中每对相邻集；有意跨集选段用独审意见注明断点。初跑返回待审双方的真实末镜、首镜、声明、站位或已授权线稿绑定、视听前缀和边界时间。独审逐对写出实际发生的接续或换场依据，填在每行 note 内；整批回执一次登记。原始 JSON 的其余字段保留。

~~~
python -X utf8 <导演目录>/scripts/text_batch_evidence.py seams <标准分镜.md> --ledger <工作区>/state/seam_reviews.sqlite --batch-ends 2,4,6 --output <工作区>/state/seam_pending.json
python -X utf8 <导演目录>/scripts/text_batch_evidence.py approve <标准分镜.md> --ledger <工作区>/state/seam_reviews.sqlite --batch-ends 2,4,6 --reviews <已填写的seam_pending.json>
python -X utf8 <导演目录>/scripts/text_batch_evidence.py seams <标准分镜.md> --ledger <工作区>/state/seam_reviews.sqlite --batch-ends 2,4,6 --require-reviewed
~~~

seams 默认只读台账；加 --require-reviewed 时，未审边界返回 1，输入或格式错误返回 2。approve 检查整组依据后一次提交，旧稿证据无效时重取当前边界。一次仅存相邻边界哈希和独审意见；当前报告覆盖写，成功后可回收。批中段改动后重新核正文与受影响集的内容哈希，接口与上下游站位、场景、首末镜未变的原审结论继续有效。局部状态在上一镜改变、末镜没有写出变化时，整编要先把真实终态落实到末镜或续镜的开镜锚点，再复核边界。该门禁验证已读版本与独审记录的对应关系，质量脚本、原文核验和实图审核仍按各自阶段执行。
