"""Fictional V12 design fixture shared by handoff, variant and casting tests."""
from image_craft import render_design


BOARD = ("16:9 单人五视图，浅灰底。左一正面与左二90度侧面自锁骨裁切，头部和下巴完全不入画，"
         "完整保留鞋底。左三背面从头顶至鞋底完整。右上正脸、右下45度侧脸，双手自然空置。")


def attach_design(row):
    if not row["reference"].endswith("CH"):
        return row
    winter = bool(row.get("depends_on"))
    row.update(story_character_id="keeper", identity_id="keeper-adult", role_tier="lead",
               hair_version="swept", board_layout="five_view",
               wardrobe_occasion="冬日值班" if winter else "开铺前",
               wardrobe_signature="深青立领棉袄" if winter else "灰褐翻领棉袄",
               casting_design=dict(
                   casting="方脸钝颌、宽眉深眼，鼻梁直而唇线收紧",
                   skin="肤色自然，眼尾细纹与颊部暖色分明",
                   hair="银灰短发偏分，两鬓贴耳",
                   wardrobe="肩袖留余量，直筒裤配深色布鞋",
                   fabric="棉斜纹领口厚，肘弯圆褶",
                   light="柔侧光勾亮发缘与深领",
                   contrast="比伙计下颌宽，眉骨较低",
                   keep="肩背敦实，目光沉稳",
                   change="加厚衣领并扣住领扣" if winter else "领口敞开露出内衬",
                   reference_studies=[dict(source="服装样卡", usage="study", observation="取斜纹在折面上的明暗变化")]))
    row["prompt"] = BOARD + render_design(row)
    return row


def alternate(row):
    variant = dict(wardrobe_signature="深褐双排扣棉袄" if row.get("depends_on") else "橄榄色短棉袄",
                   casting_design={**row["casting_design"],
                                   "casting": "窄颧长脸、眉尾舒展，鼻尖圆，薄唇微抿",
                                   "hair": "银灰短发向后梳，露出额角",
                                   "contrast": "比伙计眉弓舒展，面中更长",
                                   "keep": "长脸薄唇，眼神和蔼",
                                   "wardrobe": "圆肩厚袖，束脚长裤搭棕皮短靴"})
    variant["prompt"] = BOARD + render_design({**row, **variant})
    return variant
