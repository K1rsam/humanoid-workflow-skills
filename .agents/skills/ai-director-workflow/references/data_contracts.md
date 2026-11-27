# V2.17 Data Contracts

所有Skill必须遵守“输入字段 / 可写字段 / 禁止修改字段 / 输出字段”权限边界。

## Stable identity
后台所有实体使用稳定UID；前台显示序号可变化，但UID不随插镜/改稿重排。主要UID：
- episode_uid
- scene_uid
- atom_uid
- segment_uid
- shot_uid
- character_state_uid
- asset_context_uid
- prompt_uid

## project_config.json
`model`, `requested_container_seconds`, `container_source`, `previous_model`, `model_max_card_seconds`, `director_container_ceiling_seconds`, `effective_card_cap`, 兼容别名`segment_seconds`, `aspect_ratio`, `project_title`, `platform_profile_version`, `knowledge_version`, `locked_visual_bible_version`, `default_prompt_mode`, `interaction_mode`, `parameter_source`。

平台解析规则：
- `interaction_mode = platform_embedded_noninteractive`；
- `aspect_ratio`必须由平台在执行前注入；容器由Capability Resolver根据请求值、来源、当前模型与前一模型解析；
- `model`若上游未传，解析为`Seedance 2.0`；
- 缺失画幅或非法模型/容器组合不得通过对话补齐，调用必须结构化失败；
- `container_source`区分`USER_EXPLICIT / MODEL_DEFAULT / PROJECT_DEFAULT / LEGACY_INHERITED`；非用户显式旧默认在模型切换时必须重算；
- 写入配置后参数LOCKED。

`default_prompt_mode` 固定默认：`storyboard_shotlist`。

## visual_bible.json
至少包含：
- `style_prefix_core_full`
- `style_prefix_core_hash`
- `stage_looks`
- camera/lens/depth/light/DI/texture/movement rules

`style_prefix_core_full`是每个独立A/B/C都必须全文携带的固定母风格核心。

## script_atoms.json
原子类型：`DIALOGUE`, `ACTION`, `REACTION`, `EMOTION`, `INFO`, `PROP`, `ENTRY_EXIT`, `SPACE`, `VFX`, `CONTINUITY_TRIGGER`。
每个原子保留逐字source marker和原始顺序。

## coverage_ledger.json
每个剧情原子：`COVERED`, `MISSING`, `DUPLICATED`, `INHERITED_STATE`, `INTENTIONALLY_REPEATED`。
事件原子默认只执行一次；状态原子可继承但不是再次发生。

## segment_map.json
每个片段含：episode/scene UID、前台编号如`1-1A`、source范围、有效容器上限、自然时长预算、`draw_duration_seconds`、不可切断单元、execution_units、hook/priority信息、`prompt_mode`；多卡边界还含candidate boundary与Edit Interface Ledger引用。

`draw_duration_seconds` = 当前A/B/C整个执行单元在抽卡平台应选择的建议生成总时长。它由真实预算向上匹配平台已验证支持时长；不得超过模型上限。逐镜`duration_seconds`仍为后台字段。

多卡`edit_interface_ledger`至少保存from/to card、terminal/start canonical state、outgoing/incoming visual owner与shot family、motion state、bridge type、同主体/尺度/姿态风险、mask方法、合法例外理由和接口评分。后台接口字段不得渲染进Seedance直接Prompt。

默认 `prompt_mode=storyboard_shotlist`；只有用户显式指定具体打戏/VFX才可为 `continuous_action_vfx`。


## reference_target_plan.json（V2.5）
用户无外部参考时也存在，`status = NO_EXTERNAL_REFERENCE`。

存在外部导演模板/参考图视频时至少包含：
- `status`
- `reference_sources[]`
- `reference_role_map`
- `scene_visual_targets[]`
- `segment_visual_targets[]`
- `shot_reference_targets[]`
- `reference_conflicts[]`
- `director_shot_card_blueprint`

每个`reference_source`至少记录：
- `reference_id`
- `reference_kind`
- `scope`: project/stage/scene/segment/shot
- `role_tags[]`
- `what_to_keep[]`
- `what_to_ignore[]`
- `translation_constraints[]`
- `confidence`: HIGH/MEDIUM/LOW
- `source_resolution_quality`
- `priority`
- `user_explicit`
- `conflicts_with[]`

raw reference id/URL/文件名只允许存在后台，禁止直接进入Seedance Prompt。


## performance_plan / physical_capability（V2.8.2）
每个当前场景重要人物保存：`physical_capability_level`, `allowed_motion_scope[]`, `forbidden_motion_scope[]`, `speech_breath_capacity`, `upper_limb_capacity`, `grip_capacity`, `trunk_support_capacity`, `mobility_capacity`, `assistance_required`, `source_reason`。

共同动作保存`joint_action_ownership[]`：`action_uid`, `action_owner`, `passive_receiver`, `receiver_cooperation_level`, `active_limb_owner`, `assistance_action`, `receiver_allowed_response`, `source_atom_uid`。

`MINIMAL/PASSIVE/UNCONSCIOUS_IMMOBILE`不得无source override执行超过上限的主动动作。


## blocking_plan.json
每个scene必须有`scene_blocking_map`：
- `scene_anchor_map`
- `relationship_axes`
- `triad_blocking_maps`（适用时）
- 每个人物：`world_anchor_id`, `world_relation_text`, `screen_x`, `screen_y`, `depth_layer`, `facing_direction`, `eyeline_target`, `distance_relations`, `posture`, `held_props`
- 合法位置变化：`position_change_reason`, `movement_path`, `end_world_anchor`

每个segment生成`segment_blocking_lock`，供Skill14编译到直接Prompt。

## continuity_ledger.json
双层坐标：
- world-space：人物相对场景/人物/关键道具的真实关系
- screen-space：当前镜头左中右、前中后、归一化screen_x/y、朝向、视线、运动方向

同时记录姿态、手持物、情绪、动作相位、scene state、lighting state、time-space state、handoff。

新增`blocking_pin_ledger`：每镜start/end人物world anchor和screen mapping。无明确走位时world anchor不得跳变。

## shot_plan.json
每镜必须有：
- `shot_uid`
- `beat_id`
- `pov_owner`
- `shot_intent`
- `information_goal`
- `must_preserve`
- `new_visual_information`
- `audio_owner`
- `visual_owner`
- `camera_subject`
- `reaction_subject`
- `reaction_trigger`
- `reaction_timing`
- `lip_sync_guard`
- `shot_size`
- `shot_crop`
- `shot_size_rank`
- `shot_size_reason`
- `camera_angle`
- `camera_height`
- `camera_position`
- `framing_relationship`
- `composition_pressure`
- `negative_space_direction`
- `foreground_relation`
- `foreground_depth_strategy`
- `foreground_anchor`
- `foreground_source`
- `foreground_focus_behavior`
- `foreground_obstruction_check`
- `foreground_exception_reason`
- `axis_side`
- `eyeline_target`
- `tension_device`
- `entry_visual_method`
- `exit_visual_method`
- `cut_relationship`
- `camera_movement`
- `camera_movement_path`
- `camera_movement_reason`
- `focus_strategy`
- `lens_semantics`
- `blocking`
- `performance`
- `dialogue_verbatim`
- `cut_trigger`
- `start_state`
- `end_state`
- `duration_seconds`
- `source_atoms`
- `continuity_in/out`
- `character_world_anchors`
- `character_screen_pins`
- `position_change_reason`

### 相邻镜头衔接字段
- `previous_shot_uid`
- `same_subject_as_previous`
- `shot_scale_delta`
- `estimated_angle_delta_degrees`
- `transition_family`
- `transition_separation_reason`
- `same_scale_exception_reason`

### 两/三人coverage字段
- `ots_exception_reason`
- `triad_grouping`
- `current_exchange_pair`
- `third_character_visibility`
- `triad_eyeline_map`
- `triad_axis_id`


### Eye Trace字段（V2.4）
- `outgoing_eye_anchor`
- `incoming_eye_anchor`
- `outgoing_screen_x/y`
- `incoming_screen_x/y`
- `eye_trace_driver`
- `eye_trace_distance`
- `eye_trace_exception_reason`

### Coverage Economy字段（V2.4）
- `coverage_role`
- `shot_unique_value[]`
- `deletion_impact`
- `redundancy_with_shot_uid`
- `merge_candidate_with_shot_uid`
- `keep_reason`
- `coverage_economy_score`

### Reference / Previs字段（V2.5）
- `reference_target_ids[]`
- `reference_role_tags[]`
- `reference_adoption_reason`
- `reference_rejection_reason`
- `director_shot_card_view`

`reference_target_ids`只用于后台追溯。最终Prompt必须渲染已经消化后的摄影/调度语言，而不是reference id。

### 时间调制字段
- `time_motion_profile`：normal / slow_motion_insert / speed_ramp
- `slow_motion_trigger`
- `slow_motion_subject`
- `return_to_normal_trigger`
- `time_emphasis_reason`

`duration_seconds`为逐镜后台字段，不得直接渲染进Seedance抽卡文本。片段级`draw_duration_seconds`必须渲染在剧本核对区的`抽卡时长：N秒`，但不得进入Seedance直接执行区。

对广角/全景镜头，若无 `foreground_exception_reason`，则 `foreground_depth_strategy` 与 `foreground_anchor` 不能为空；最终Prompt应体现前景—中景—后景关系。


## cinematography_plan.json（V2.6）
由Skill12生成，不改变shot order/blocking。

### per-shot cinematography_execution
至少可包含：
- `shot_uid`
- `lens_intent`
- `focal_length_family`
- `numeric_focal_length_candidate_mm`
- `numeric_parameter_prompt_allowed`
- `camera_subject_distance_intent`
- `perspective_effect`
- `depth_compression_intent`
- `lens_continuity_family`, `lens_movement_compatibility`, `camera_path_clearance`
- `focus_strategy`
- `focus_start_subject`
- `focus_end_subject`
- `focus_transfer_trigger`
- `depth_of_field_intent`
- `motivated_key_source`
- `key_direction` / `key_quality` / `shadow_side`
- `fill_intent` / `rim_separation_source` / `practical_light_state`
- `cct_family_or_range` / `exposure_intent` / `highlight_protection`
- `background_separation`
- `natural_crop_strategy` / `crop_protected_features` / `edge_frame_reason`
- `sound_bridge_type` / `sound_bridge_source` / `sound_bridge_target` / `sound_bridge_story_reason`

### per-segment scene_physical_state_lock
- `weather_state`
- `wind_vector_text`
- `rain_vector_text`
- `surface_wetness_state`
- `environment_motion_map`
- `hair_cloth_physics`
- `physical_state_continuity_in/out`
- `population_policy`

### geometry_visibility_budget
- `confirmed_geometry_visible`
- `geometry_must_hide`
- `geometry_not_required_to_reveal`
- `spatial_reveal_budget`

精确毫米/K/EV/FPS默认后台；只有`numeric_parameter_prompt_allowed=true`时Skill14才可写入直接Prompt。

## prompt_plan.json
每个逻辑片段一个正式prompt版本；存：
- `segment_uid`
- `display_segment_id`
- `prompt_mode`
- `style_prefix_core_full`
- `style_prefix_full`
- `style_prefix_hash`
- `blocking_lock_text`
- `scene_physical_state_text`（必要时并入完整前缀CURRENT_SCENE_ABSOLUTE_STATE）
- `dialogue_participant_count`
- `dialogue_coverage_profile`
- `ots_exception_reason`
- `source_verification_text`
- `shot_source_map`
- `execution_units`
- `direct_prompt`
- `first_appearance_expected[]`（启用合同时由production/shot plan独立推导；每项使用规范对象，或稳定键`character|shot|landmark|mode`）
- `first_appearance_landmarks[]`（启用合同时每段必有数组；每项至少含`character`, `shot`, `landmark`, `mode`，且与expected精确同集）

`first_appearance_landmarks.mode`只允许：
- `STATION`：角色与地标必须同时出现在`站位锁定`行；
- `SHOT_LOCAL`：角色与地标必须同时出现在声明的`镜头N`行；
- `ENTRY_PATH`：角色与入口/路径地标必须同时出现在声明的`镜头N`行。

字段缺失、模式非法、镜号非法、expected/landmarks数组缺失、两集合不相等或正式`direct_prompt`无同一行映射时，统一硬失败`FIRST_APPEARANCE_LANDMARK_MISSING`。expected不得从landmarks回抄；须由上游production/shot plan独立推导，才能发现少报。未启用配置时保持旧项目兼容。

`storyboard_shotlist`的direct_prompt必须含“前缀：”“站位锁定：”“镜头1：”。每个独立片段必须完整包含`style_prefix_core_full`，不能用“保持/延续/同上”缩写。

最终`direct_prompt`不得出现raw `reference_id`、URL、文件名、UI chip、内部媒体ID或“参考图/照这个视频”等依赖性引用。

最终渲染文件中，每个segment还必须出现物理隔离的`【剧本核对区｜不参与抽卡】`，其中显示`source_verification_text`和`shot_source_map`。

## dependency_graph.json
记录原子→片段→分镜→状态→Prompt→后续依赖。精准回炉只标DIRTY真实依赖链；无关PASS内容保持LOCKED。


### Director Shot Card / result review（V2.6）
Director Shot Card是canonical state的聚合view，可选挂载：`generation_results`, `target_match_assessment`, `human_acceptance`, `golden_case_candidate`, `reusable_lesson_candidate`。这些字段不得成为剧本/资产真源，也不得进入Seedance直接Prompt。


## prop_transfer_ledger（V2.6）
关键道具跨人物交接的唯一状态账本：`prop_id`, `giver_character`, `receiver_character`, `giver_hand`, `receiver_hand`, `handoff_world_anchor`, `handoff_height_relation`, `transfer_phase`, `ownership_before`, `ownership_after`, `source_atom_uid`。`transferred`后不得在后续镜头重复递交。

## action_vfx_plan.json（V2.7 dual-pass）
动作segment的Skill13分为PREPASS与POSTPASS，但共用一份canonical state。

### PREPASS必备
- `is_action_segment`
- `combat_goal`
- `combat_style_profiles[]`
- `combatant_anchor_maps[]`
- `active_threat_queues[]`
- `action_route_maps[]`
- `combat_action_atoms[]`
- `exchange_units[]`
- `weapon_state_ledger[]`
- `mounted_combat_states[]`
- `action_complexity_budget[]`
- `action_stage_look_delta[]`
- `shot_local_combat_anchor_source_by_shot`

### Combat Action Atom
- `combat_action_uid`
- `attacker_id`, `defender_id`
- `start_anchor`, `distance_band`
- `weapon_state_before`
- `attack_family`, `attack_line`, `footwork`
- `defense_response`
- `contact_result`, `force_vector`, `body_displacement`
- `weapon_state_after`, `injury_delta`
- `recovery_guard`, `next_opening`, `completion_state`


### V2.10 Technique / Impact / Combat Gaze
动作战斗新增canonical字段：
- `combat_technique_identities[]`: `character_id`, `range_profile`, `primary_tools`, `signature_technique_motifs`, `forbidden_or_unlikely_moves`, `spectacle_move_permission`, `technique_reason`；
- `technique_chain_grammars[]`: `exchange_uid`, `exchange_goal`, `setup_action`, `opponent_response`, `opening_created`, `primary_attack`, `defense_or_evasion`, `counter_action`, `follow_up`, `payoff_or_setback`, `recovery_state`, `next_opening`；
- `opponent_intelligence_maps[]`: `combatant_id`, `defensive_habit`, `counter_preference`, `pressure_response`, `adaptation_after_hit`, `panic_threshold`；
- `impact_beat_ledger[]`: `impact_uid`, `impact_grade`, `attacker_id`, `defender_id`, `technique_label`, `visible_path`, `contact_point`, `contact_visibility`, `defender_displacement`, `attacker_recoil_or_recovery`, `environment_response`, `cloth_hair_prop_response`, `audio_response_if_supported`, `post_hit_expression`, `post_hit_body_state`, `impact_read_hold_required`；
- `combat_gaze_states[]`: `shot_uid`, `character_id`, `gaze_target_anchor`, `gaze_phase`, `gaze_behavior`, `head_eye_alignment`, `threat_awareness_state`, `reacquisition_trigger`, `post_hit_focus_state`, `gaze_exception_reason`；
- `end_expression_states[]`: `shot_uid`, `character_id`, `breath_state`, `jaw_tension`, `eye_target`, `eye_focus_quality`, `brow_eyelid_state`, `pain_or_control_state`, `emotional_intent`；
- `range_transition_states[]`: `exchange_uid`, `range_start`, `range_end`, `transition_cause`；
- `setpiece_progression[]`: 已确认场景中的空间压力路线，不允许发明环境。

prompt_plan动作段可额外保存：`combat_technique_text_by_shot`, `impact_text_by_shot`, `combat_gaze_text_by_shot`, `requires_combat_gaze_guard`, `requires_impact_guard`。

### V2.8.2 Action Handoff / Background Motion
PREPASS/POSTPASS新增：
- `background_motion_class`
- `background_action_tracks[]`: `background_track_id`, `zone_id`, `group_signature`, `visible_action`, `world_motion_direction`, `pace`, `entry_edge`, `exit_edge`, `continuity_phase`, `salience_level`
- `background_action_text_by_shot`
- `background_action_track_states[]`: `background_track_id`, `shot_uid`, `phase_index`, `world_motion_direction`, `world_position_band`
- `action_handoff_states[]`: `exchange_uid`, `shot_uid`, `start_phase_index`, `end_phase_index`, `start_distance_band`, `end_distance_band`, `start_world_positions`, `end_world_positions`, `start_motion_vectors`, `end_motion_vectors`, `cut_match_anchor`, `same_exchange_replay`
- `no_rewind_guard=true`

同一exchange默认`next.start_phase_index >= previous.end_phase_index`。动态战斗锚点保存于`shot_local_combat_anchors[]`，最终Prompt不再要求独立全局`战斗锚点锁定：`块。


### POSTPASS
- `shot_action_bindings[]`
- `action_continuity_deltas[]`
- `action_visibility_failures[]`

### prompt_plan动作字段（V2.8.2）
动作segment额外保存：
- `is_action_segment=true`
- `shot_local_combat_anchor_text_by_shot`
- `background_action_text_by_shot`
- `background_action_track_states[]`: `background_track_id`, `shot_uid`, `phase_index`, `world_motion_direction`, `world_position_band`
- `action_handoff_text_by_shot`
- `action_stage_look_text`

最终直接Prompt把动态敌我锚点、背景持续动作和handoff状态就近写入所属镜头；不再默认显示独立全局`战斗锚点锁定：`块。不得暴露combat_action_uid等后台字段。
