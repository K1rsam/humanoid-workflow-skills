# 19 Version Manager — V2.0

小改v1.1/v1.2，身份或关键结构变化v2.0/v3.0；这是资产版本，与本技能V2.0.0分开。版本号保留在内部台账，最终图片名称不用v2等英语后缀。CURRENT只指向当前有依据的正式版本；每项图片最终只保留采用且核验通过的版本，替代图未通过前保留当前有效图。

人物记录的identity_master保存实际图片路径、哈希、hair_version、board_layout=five_view与已确认的两个face_regions（右侧正脸/45度脸的稳定身份区，排除可变衣领）。旧母版缺board_layout按seven_view及三处区域核验，不代表新任务默认；同一人物新年龄/正式发型/头部配件状态可建立关联记录，不用一个母版覆盖不同头部造型。

人物母版键：identity_id/age_stage/identity_version/hair_version；服装另有costume_id。hair_version 同时区分基础发型与帽子、帽徽、头巾、发饰的佩戴状态，例如 hair_v1_none 与 hair_v1_cap；同人改变配件保持 identity_id，不另造脸。换装引用同键的右侧两处稳定身份区，正式发型、头部配件或年龄变化建立关联新母版；列出受影响资产，不能静默混用旧造型。旧记录保留，实际核对后再绑定，禁止只改版本名便宣称配件已修正。

状态顺序为queued、designed、generated、reviewed、approved、exported；失败转revision_needed。reviewed不等于approved，approved不等于已完整导出。每次保存来源版本、本轮修改、保持核心、证据文件、确认或持续授权依据和CURRENT指向。

APPROVED/ALTERNATES/REJECTED仅内部管理。旧清单与质量记录保留，缺schema_version=2.0.0或缺实图证据时先迁移/补查，不假造批准日期或观察。

清单assets与质量记录的pixel_copy_required必须一致。新服装板不同于已绑定母版时必须提供实际区域比较，检查目标必须就是最终图，不能用另一张临时图的比较结果替代。

交付前只采用正式确认且通过实图检查的版本；最终确定后先核对MD、索引及调用表，再清理被替换旧图、废稿和重复图片；核对实际文件、PNG解码、哈希、完整名称、目录无子目录无碰撞。最终只有角色-/场景-/道具-开头且无英语后缀的图片；内部提示词、记录、试图和质检报告在外。部分完成说明真实数量，不称全剧完成。
