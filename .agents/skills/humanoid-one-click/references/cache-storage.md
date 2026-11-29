# 跨盘缓存与续跑

导演完成预审后在工作区确定一个 `state`。相同项目在 C、D、E 或其他盘使用同一账本。每个批次先记路径、任务号、父图 ID 和必要摘要；正式图、预检、返修只写当前版本。将导演状态、图片承诺和采用清单保存在项目盘。预检或图文联调读取已采用的图并写当前报告，正式发布才使用导出器。局部修订复用其余图片。候选、原图和联系表选一处保存，跨步骤传路径与 SHA-256。

| 文件与实际读者 | 落盘处理 |
|---|---|
| 工具支持本次任务指定输出目录 | 把输出写到项目盘的工作区；原文件可直接登记为采用图。只在交付时导出引用图。工具需要临时缓存时在对应盘分配本项目专属目录。 |
| C/D/其他盘的本项目输出副本 | 原图与采用清单指向的正本须全字节匹配。先把工作流、引用及续跑读者切到持久正本；宿主支持按项目配置路径时实测重开。回收通过的副本仅留下任务号、源路径、正本路径、大小和 SHA-256 快照。 |
| 宿主仍须读取原路径，或输出目录属于多个项目 | 保留原路径和读取方式。有官方的单任务输出或导入参数时才配置到正本；可变宿主缓存与正式交付图共用可写硬链接会污染采用图。 |
| C 盘 Codex 会话、SQLite/WAL、媒体数据库、浏览器缓存和用户源文件 | 原始日志只登记本次任务 ID、宿主位置和必要摘要。通过工具回执恢复在途任务。宿主目录的删除与保留期限按其自身管理能力处理；本工具仅盘点已提交的具体路径。 |
| 预检报告、拼图、修复候选和临时输出 | 工作区仅维护一套当前检查点和当前待修结果。拼图按需覆盖同一用途的输出，校验成功保留必要审图台账和变动摘要。在途文件、接缝检查点、仍有引用的证据保留到其读者解除。 |
| 非同字节原稿（如 PNG 发布版与改过画质或有 Alpha 的原稿） | 两者可承担不同职责；登记为待处理，保留必要的重修/续跑来源。 |

## 运行

`$cacheTool` 指向本次选定三技能根下 `humanoid-one-click/scripts/cache_inventory.py`。脚本使用 Python 标准库，默认报告逻辑文件字节。稀疏文件、硬链接及压缩卷的实际释放空间以系统卷统计为准。

```powershell
python -X utf8 $cacheTool prepare --state $state --project-id $projectId
python -X utf8 $cacheTool prepare --state $state --project-id $projectId --parent $toolOutputParent
python -X utf8 $cacheTool record --state $state --batch $batchReceipt
python -X utf8 $cacheTool reconcile --state $state --manifest $approvedManifest --details
python -X utf8 $cacheTool reconcile --state $state --manifest $approvedManifest --apply
python -X utf8 $cacheTool resolve --state $state --path $formerCachePath
```

`$projectId` 取 V2 采用清单的 `project_id`。第二条仅为支持指定任务目录的生产工具执行，将返回的 `root` 原样传给该工具；同项目同盘/同父目录复用同一专属根。无重复文件时只使用正本，无需开设专属缓存。禁止把现有共享目录手工标成专属根。

生产器在批次结束时从真实任务回执生成 `$batchReceipt`。如果还有任务在途可先登记，读者迁移且关停写入后再重登同路径。下例的路径、ID 和状态按实况填写。所有路径取实际绝对路径；`dependency_records` 填仍用于读图/返修的当前 JSON，例如工作流状态、续做检查点和引用映射。把消费端实际读取路径改好以后再登记；只改回收清单里的标志不会切换消费者。

```json
{
  "project_id": "series-01",
  "writers_closed": true,
  "consumers": {
    "workflow": "canonical",
    "resume": "canonical",
    "image_references": "canonical",
    "host": "released"
  },
  "dependency_records": ["E:/项目/state/workflow_status.json", "E:/项目/state/current_binding.json"],
  "files": [
    {"kind":"output_copy","job_id":"实际工具任务号","asset_id":"SC01","path":"C:/任务临时目录/humanoid-实际标记/scene.png"}
  ]
}
```

- `output_copy` 登记可证明归属的单个输出。原始会话日志用 `host_log`，在途状态用 `checkpoint`，共享文件用 `shared`，用途不明用 `unknown`。消费方仍依赖旧路径写 `original_required`，用途不明写 `unknown`。缺少依赖记录的文件进入保留清单。
- `reconcile` 从当前采用清单检索画像/场景/道具实审采用条目，复核源文件和正本 SHA-256、任务关闭、消费者、依赖文件哈希和其中的具体路径。原路径或父级仍被链接/重解析、制度外缓存、字段不足和哈希不符都会保留。旧项目未登记的历史缓存只能先盘点，并沿用现有授权处理。只传本轮相关账本，无需扫描磁盘。
- `--apply` 用同一个项目锁防止登记与回收相互覆盖，先提交可恢复的回收意图，再逐文件处理。中断后用同一命令重跑。出现 `recovery_conflict` 时核对原路径和账本中的暂存路径，保留两个版本及任务标识。采用图后续变更时，`resolve` 会报告旧指针失效，继续制作应按当前采用清单查询。恢复依赖旧版本字节的任务释放依赖前保留原始文件。
- `state/cache_inventory.json` 是唯一当前账本，随项目关键状态归档。只用路径、任务 ID、哈希、校验结果及必要的降采样预览交接媒体，避免在工具输出、JSONL 和日志反复嵌入整图 Base64。宿主确实需要的图片仅显示一次。
