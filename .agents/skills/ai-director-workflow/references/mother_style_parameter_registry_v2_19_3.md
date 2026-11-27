# V2.19.3 Mother Style Parameter Registry
## Reference Style Translation & Hierarchical Look Matrix

> 本文件定义“半参数化母风格”。内部参数用于工作流决策，不等于 Seedance 2.5 原生 API 参数。
> Skill14 必须把这些内部参数翻译成可见结果语言；除非当前镜头确有摄影控制价值，不得把 `1/5`、枚举名、伪精确百分比直接泄露到最终 Prompt。

## 1. Style DNA｜项目永久参数

| Internal Parameter | Locked Value | 执行含义 |
|---|---|---|
| FRAME | PROJECT_INHERITED_ONLY | 画幅由当前项目/平台参数注入，Style DNA不拥有画幅 |
| RENDER_MODE | LIVE_ACTION_FANTASY_CINEMATIC | 真人实拍为底，高规格CG/VFX自然融合 |
| REALISM | HIGH | 骨相、肤质、毛发、动作和环境真实 |
| CG_POLISH | MEDIUM_HIGH | 高完成度但禁止游戏CG化 |
| EASTERN_IDENTITY | HIGH | 东方玄幻视觉身份，不西幻化 |
| MATERIAL_REALISM | VERY_HIGH | 木石金属织物水体必须可信 |
| SKIN_REALISM | VERY_HIGH | 保留皮肤纹理、年龄层与微瑕疵 |
| BEAUTY_STYLIZATION | MEDIUM | 美型但不网红化/二次元化 |
| HIGHLIGHT_ROLLOFF | SOFT | 高光柔和滚降，不HDR炸白 |
| BLACK_DENSITY | MEDIUM_HIGH | 暗部有密度但保留细节 |
| SHARPNESS | MEDIUM | 主体清楚，不数码过锐 |
| BLOOM | LOW_MEDIUM | 只在合理亮部形成轻柔辉光 |
| FILM_CLEANNESS | HIGH | 干净电影成片质感 |
| CAMERA_STYLE | MOTIVATED_RESTRAINED | 摄影克制、由叙事驱动 |
| VFX_PHILOSOPHY | PHYSICAL_READABLE | 特效有来源/路径/作用/反馈/余效且可读 |

这些参数为全剧 Style DNA。世界等级改变时，不得丢失 Style DNA。

## 2. World-Level Look Matrix｜世界层级视觉矩阵

内部等级 0–5 仅用于决策和相对强弱，不直接进入最终 Seedance Prompt。

| Parameter | L1 落地家族/城池 | L2 城主/宗门 | L3 高阶修行空间 | L4 顶级仙界门面 |
|---|---:|---:|---:|---:|
| FANTASY_DENSITY | 1.0 | 2.0 | 3.5 | 5.0 |
| ENV_SCALE | 2.0 | 3.0 | 4.0 | 5.0 |
| GODRAY_LEVEL | 1.0 | 2.0 | 4.0 | 4.5 |
| ATMOSPHERIC_DEPTH | 2.0 | 3.0 | 4.0 | 5.0 |
| FLOATING_PARTICLES | 0–1 | 1.0 | 2.5 | 3.5 |
| SUPERNATURAL_LIGHT | 0–1 | 1.5 | 3.0 | 4.5 |
| VFX_SCALE | 1.0 | 2.0 | 4.0 | 5.0 |
| ARCHITECTURE_GRANDEUR | 2.0 | 3.0 | 3.5 | 5.0 |
| DREAMINESS | 1.0 | 2.0 | 3.0 | 4.0 |
| REALITY_GROUNDING | 5.0 | 4.5 | 4.0 | 3.5 |

### 2.1 L1
高级感来自真实人物、材质、摄影、空间层次和DI完成度。默认不主动加入仙雾、神光、悬浮粒子或无来源发光。

### 2.2 L2
允许适量宗门/权力空间规格、空气纵深、克制轮廓光与少量玄幻视觉暗示，但仍以现实空间可信为主。

### 2.3 L3
自然尺度明显放大；允许水汽、体积光、神性逆光和剧情有依据的能量粒子/VFX，强调强者修炼环境。

### 2.4 L4
释放超现实空间尺度、仙岛/天宫/云海/瀑布、多层空气透视和最高等级奇观；仍保持真实材质与电影光照，禁止游戏CG堆叠。

## 3. Lighting Parameters
- LIGHT_DIRECTION = MOTIVATED_SIDE_OR_BACK
- KEY_SOFTNESS = MEDIUM_SOFT
- HIGHLIGHT_ROLLOFF = SOFT
- RIM_LIGHT = CONDITIONAL
- VOLUMETRIC_LIGHT = WORLD_LEVEL_AND_SCENE_MOTIVATED
- SHADOW_DENSITY = MEDIUM
- SHADOW_DETAIL = PRESERVED
- SPECULAR_CONTROL = RESTRAINED
- SKIN_HIGHLIGHT = SOFT_NATURAL

### Compiler-visible result
光源具有明确现实来源，以自然侧光/侧逆光和环境光塑形；高光柔和滚降不过曝；暗部有密度但五官与材质可读；只有在合理逆光条件下才出现克制轮廓光与体积光。

## 4. Color Parameters
- SATURATION = RESTRAINED_MEDIUM
- COLOR_SEPARATION = HIGH
- SKIN_TONE = NATURAL_WARM_NEUTRAL
- BLACK = NEUTRAL_OR_SLIGHTLY_COOL
- HIGHLIGHT = WARM_NEUTRAL
- COLOR_CAST = SCENE_MOTIVATED

### World palette guidance
- L1: 木棕 / 灰蓝 / 暖中性 / 克制灰绿
- L2: 自然土色 + 冷玉色 / 暗金点缀
- L3: 深自然绿 / 石灰 / 水青 + 暖金白高光
- L4: 云白 / 云灰 / 玉青 / 深绿 + 金银点缀 + 发光暖白高光

禁止把参考片的“绿金森林”机械刷到所有 L1 室内。

## 5. Character Beauty Grade
内部等级用于决定“美型程度”，不改变身份、年龄和生活痕迹。

- Grade A / 4/5：主角、高阶美型强者、女性剑修、贵公子型强者等。
- Grade B / 3/5：青年主线、年轻宗门/世家人物。
- Grade C / 1.5–2.5/5：长老、老祖、战场强者、操劳型家主等，重点保留年龄、皱纹、风霜和真实骨相。

永久锁定：
FACE_REALISM=VERY_HIGH
SKIN_TEXTURE=PRESERVED
MAKEUP=RESTRAINED
HAIR_DETAIL=HIGH
EYE_CLARITY=HIGH
BEAUTY_FILTER=OFF
PLASTIC_SKIN=FORBIDDEN

## 6. Depth of Field
- FACE_CLOSEUP = SHALLOW_MEDIUM
- DIALOGUE_RELATION = MEDIUM
- GROUP_SCENE = MEDIUM_DEEP
- ACTION_CONTACT = READABLE
- ENVIRONMENT_ESTABLISHING = DEEP

景深服从信息责任，不服从“越浅越电影”。

## 7. Camera Energy
- CAMERA_ENERGY = 2.5/5 DEFAULT
- HANDHELD = LOW
- DOLLY = CONDITIONAL
- ORBIT = RARE
- CRANE = SCALE_SHOTS_ONLY
- FAST_CAMERA = ACTION_MOTIVATED_ONLY
- SLOW_MOTION = STORY_MOTIVATED_ONLY

## 8. VFX Readability Parameters
- VFX_PRIMARY = MAX_1
- VFX_SECONDARY = 0–2
- ENV_RESPONSE = REQUIRED_WHEN_APPLICABLE
- RESIDUAL_EFFECT = REQUIRED_AFTER_MAJOR_EFFECT
- FACE_OCCLUSION = FORBIDDEN
- CONTACT_OCCLUSION = FORBIDDEN

VFX 只在 Skill13X 双 Gate 通过时执行。世界等级不能代替剧情事件 Gate。

## 9. Material Parameters
- WOOD = visible grain + believable aging
- STONE = mineral detail + micro roughness
- METAL = controlled specular + real edge response
- FABRIC = weave + weight + natural folds
- LEATHER = matte / condition-aware wear
- WATER = physical reflection + refraction + wet edges
- SKIN = natural subsurface softness + visible texture
- HAIR = strand breakup under rim light

## 10. Asset Truth vs Shot Look
### Asset Truth
母资产锁身份、结构、材质和长期复用本体。使用中性摄影棚/中性电影光，不烧入具体日夜、体积雾、VFX、战损、场景专属Bloom或剧情色彩Look。

### Shot Look
正式镜头才根据 Style DNA + World Level + Scene Override 注入光线、空气层、调色、景深、VFX、天气和剧情状态。

视觉参考不得反向污染母资产边界。


## V2.19.6 Aspect Ratio Correction
FRAME不属于通用Style DNA。任何参考风格或项目案例都不得覆盖当前项目画幅。
