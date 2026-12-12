# 制图预算与重跑核算

启动或换机时，用同一份完整导演队列、当前本机采用清单和固定的制图工作目录执行离线核算。脚本仅读文件，不上传、不取凭据、不发图。首次开工尚无采用清单时省略 `--manifest`。

```powershell
python -B -X utf8 "$images/cost_forecast.py" $batch --manifest $manifest --work-dir $jobDir
```

- `planned_assets` 与 `by_category` 为文字队列的逻辑资产数，包括只作为父图的项目。每种状态按逻辑键计一次。独立合板、本地裁切、单纯文字描述不会自动增加请求。
- `reusable` 为队列内本机已采用或已导出的图片。独立脚本核实文件、哈希及可见像素，仍需看图检查本次适用性。单图调用的快速版先按清单状态预估，由调用器核实该项和相关父图。
- `new_assets` 为预期另行制作的普通图。`pilot_planned`、`pilot_new`、`pilot_held` 分别记录配置中计划、待生成、已选定或待查的试样数。`pilot_covered` 为预计可由合格试样直接覆盖的正式图片数。两份方案竞争同一个正式位置时，两份试样都有成本，采用的那张不重复计算。试样未获采用且需要重新制作时，重新核算。
- `repairs` 统计本次明确递增的版本及需重新提交的在册返修，不凭空加固定废片率。`pair_q` 单独列出本次明确请求的 Q 条。已落盘、受理中或结果未明的任务在 `awaiting_check` 或 `pilot_held` 中列出，先查旧记录。快速核算将非本次的在册普通任务统一列为待查。需要逐项核实其状态时复跑独立脚本。
- `projected_requests` 是当前情形下预期还需新提交的请求数。`current` 显示本次请求。单项改道只影响本项，不会给其他项目切换路线。`deferred_route=true` 时其余项目沿用分流假设，正式调用前按用户选择重算。

## 单价与口径

`lines` 按阶段、路线分组。`estimated_by_unit` 按币种或平台积分分别合计，`unpriced_requests` 单独列出没有可靠单价的请求数。即梦 5.5、2.5 Pro 和 Grsai Q 条在默认情况下仅使用[历史参考价](image-routing.md)。官方通道实际费用可能随输入、参考图和输出用量改变。未知单价保持空值。给用户展示预算时列明假设、尚未定价的请求和各单位的小计。

有经核实的本剧单张预算时，在开工配置的 `image_settings.forecast_rates` 内按路线配置 `amount` 及 `unit`。例如下面的数值仅为演示，Q 条使用独立路线后缀。

```json
{
  "image_settings": {
    "forecast_rates": {
      "openai-1": {"amount": 0.25, "unit": "USD"},
      "seedream": {"amount": 6, "unit": "即梦积分"},
      "grsai:pair-q": {"amount": 600, "unit": "Grsai积分"}
    }
  }
}
```

此处单价不改变授权额度，不传给供应商。实际提交仍按[统一调用器](image-routing.md)检查当次报价和用户授权，最终按受理 ID 去重并分别报告报价、实扣、退款及尚未结算的任务。
