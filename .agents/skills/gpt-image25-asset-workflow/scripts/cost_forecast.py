"""Offline image budget. A projected request is not an approval or a debit."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
import math
from pathlib import Path

from validate_records import load, require, unique_rows, verify_file


# Historical examples in references/image-routing.md, never submission ceilings.
EXAMPLES = {
    "seedream": (4, "即梦积分"),
    "dreamina-pro": (6, "即梦积分"),
    "grsai:pair-q": (600, "Grsai积分"),
}
HOLD = {"completed", "pending", "unknown", "submitting", "review_required"}


def _costs(counts, prices):
    lines, unknown = [], 0
    totals = defaultdict(Decimal)
    for (phase, route), count in sorted(counts.items()):
        if route in prices:
            price = prices[route]
            require(isinstance(price, dict), f"{route} 预算单价须为对象")
            amount, unit = price.get("amount"), price.get("unit")
            require(type(amount) in (int, float) and math.isfinite(amount) and amount >= 0
                    and isinstance(unit, str) and unit.strip(), f"{route} 需非负单价和单位")
            source = "project_estimate"
        elif route in EXAMPLES:
            amount, unit = EXAMPLES[route]
            source = "historical_example"
        else:
            amount, unit, source = None, None, "unpriced"
            unknown += count
        subtotal = None
        if amount is not None:
            subtotal = Decimal(str(amount)) * count
            totals[unit] += subtotal
        lines.append(dict(phase=phase, route=route, requests=count, unit=unit, unit_estimate=amount,
                          estimate=float(subtotal) if subtotal is not None else None, source=source))
    return dict(lines=lines, estimated_by_unit={u: float(n) for u, n in totals.items()},
                unpriced_requests=unknown, projected_requests=sum(counts.values()))


def forecast(args, spec, pilot_items=None, *, verify_reuse=False):
    """Use the same queue, route selector and job identities as route_image.

    Only a standalone audit decodes all adopted files. During production a
    manifest entry is provisional until the router verifies that individual
    image. Unknown work is held for reconciliation, never budgeted as a retry.
    """
    from route_image import digest, select_route

    rows = unique_rows(load(args.batch), "reference", "导演队列")
    config_path = args.config or args.batch.with_name("project_config.json")
    config = load(config_path) if args.config or config_path.is_file() else {}
    configured = config.get("image_route", "split")
    prices = (config.get("image_settings") or {}).get("forecast_rates", {})
    require(isinstance(prices, dict), "forecast_rates 须为路线到预估单价的对象")
    if pilot_items is None:
        pilot_items = (config.get("pilot") or {}).get("samples", [])
    samples = unique_rows(pilot_items, "id", "试样")
    keys = set()
    for name, item in samples.items():
        require(name not in {".", ".."} and not any(c in name for c in "/\\:"), "试样 ID 不能是路径")
        require(item["key"] in rows and item["key"].endswith("CH"), "请核对试样对应的人物键")
        keys.add(item["key"])
    current = spec.get("key")
    sample_id = getattr(args, "pilot_id", None)
    pair_q = bool(spec.get("pair_q"))
    revision = spec.get("revision", 1)
    if current is not None:
        require(current in rows, "当前任务不在队列中")
    if sample_id is not None:
        require(sample_id in samples and samples[sample_id]["key"] == current, "当前试样与人物不符")

    root = args.work_dir
    approval = root / "pilot" / "approval.json" if root else None
    approved = bool(approval and approval.is_file())
    selected = load(approval).get("selected", {}) if approved else {}
    adopted = unique_rows(load(args.manifest)["assets"], "asset_id", "采用清单") if args.manifest else {}
    # A directory inventory avoids decoding every in-flight job on every
    # single-image invocation for a long series.
    active = {p.stem for p in (root / "jobs").glob("*.json")} if root else set()
    counts, summary = Counter(), Counter()
    explicit = None

    def book(key, phase, *, pilot=None, q=False):
        nonlocal explicit
        here = key == current and pilot == sample_id and q == pair_q
        which = "repair" if here and revision > 1 else phase
        identifier = digest([key, q])
        previous = {}
        if root and (pilot or identifier in active):
            folder = root / "pilot" / pilot if pilot else root
            path = folder / "jobs" / f"{identifier}.json"
            if not here and not verify_reuse and not pilot:
                summary["awaiting_check"] += 1
                return
            if path.is_file():
                previous = load(path)
        state = previous.get("status")
        replacement = here and state == "completed" and revision > previous.get("revision", 1)
        if state in HOLD and not replacement:
            summary["pilot_held" if pilot else "awaiting_check"] += 1
            if here:
                explicit = dict(key=key, phase=which, previous=state, projected_new_requests=0)
            return
        if previous.get("revision", 1) > 1:
            which = "repair"
        route = spec["route"] if here else select_route(key[-2:], configured)["route"]
        bill_route = route + ":pair-q" if q else route
        counts[which, bill_route] += 1
        summary[which] += 1
        if here:
            explicit = dict(key=key, phase=which, route=bill_route, projected_new_requests=1)

    for key, row in rows.items():
        require(key.endswith(("CH", "SC", "PR")), "无法核算未知类别")
        asset = adopted.get(row.get("asset_id", key))
        repair = key == current and not pair_q and not sample_id and revision > 1
        if not repair and asset and asset.get("status") in ("approved", "exported"):
            if verify_reuse:
                require(not (row.get("filename") and asset.get("export_name"))
                        or row["filename"] == asset["export_name"], f"{key} 采用图名冲突")
                verify_file(asset["final_image"], args.manifest.parent, image=True)
            summary["reusable"] += 1
            if key == current and not pair_q and not sample_id:
                explicit = dict(key=key, phase="reuse", projected_new_requests=0)
        elif key in (selected if approved else keys) and not repair:
            # A winning pilot is expected to become the formal board. Never
            # charge both alternatives AND a third copy in the base forecast.
            summary["pilot_covered"] += 1
            if key == current and not sample_id and not pair_q:
                explicit = dict(key=key, phase="pilot_covered", projected_new_requests=0)
        else:
            book(key, "new")

    for name, item in samples.items():
        if approved and sample_id != name:
            summary["pilot_held"] += 1
        else:
            book(item["key"], "pilot", pilot=name)
    if pair_q:
        book(current, "pair_q", q=True)

    return dict(
        schema="humanoid-image-forecast/v1",
        planned_assets=len(rows), by_category=dict(Counter(k[-2:] for k in rows)),
        reuse_check="files_sha256_pixels" if verify_reuse else "manifest_pending_file_check",
        reusable=summary["reusable"], awaiting_check=summary["awaiting_check"],
        pilot_covered=summary["pilot_covered"], new_assets=summary["new"],
        pilot_planned=len(samples), pilot_new=summary["pilot"], pilot_held=summary["pilot_held"],
        repairs=summary["repair"], pair_q=summary["pair_q"], current=explicit,
        deferred_route=str(configured).lower() == "deferred",
        **_costs(counts, prices),
        note="候选采用后抵扣同键正片。待查任务先核原回执。预估按平台分列，未定价不算免费，不代表授权或实扣。",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", type=Path)
    cli.add_argument("--config", type=Path)
    cli.add_argument("--manifest", type=Path)
    cli.add_argument("--work-dir", type=Path)
    args = cli.parse_args()
    try:
        print(json.dumps(forecast(args, {}, verify_reuse=True), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError, ImportError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
