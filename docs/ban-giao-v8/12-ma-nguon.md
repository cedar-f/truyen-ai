# 12 · Danh mục mã nguồn và prompt

Mốc `f1bb2ea`. Đường dẫn tính từ gốc repo. Chọn tệp theo nhiệm vụ ở chương 05. Tên hàm và lớp bên dưới là các điểm vào công khai cấp module. Xem thân lớp trong mã khi cần phương thức và hàm nội bộ. Một số gói chỉ dùng để đánh dấu namespace.

## Python · 71 tệp

| Đường dẫn | Dòng | Điểm tra cứu |
|---|---|---|
| `src/truyen_ai/__init__.py` | 1 | — |
| `src/truyen_ai/__main__.py` | 224 | `parser`, `make_run`, `print_review`, `main` |
| `src/truyen_ai/action_direction.py` | 114 | `pace`, `cue`, `brief` |
| `src/truyen_ai/agents.py` | 121 | `CodexTimeout`, `retry_timeout`, `Codex` |
| `src/truyen_ai/anatomy.py` | 239 | `actors`, `risk`, `guide`, `schema`, `details`, `bodies`, `found`, `check_visibility`, `visibility_verified`, `enforce`, `assess` |
| `src/truyen_ai/character_art.py` | 349 | `compact`, `inputs`, `DesignError`, `validate_sheets`, `request`, `plan`, `resolve`, `attach`, `project`, `bind`, `cues`, `finalize` |
| `src/truyen_ai/character_design.py` | 181 | `art_key`, `art_notes`, `analyze`, `at`, `saved`, `inventory`, `supplement` |
| `src/truyen_ai/character_upgrade.py` | 256 | `eligible`, `projections`, `validate_review`, `inspect`, `reconcile`, `protected`, `candidate`, `migrate` |
| `src/truyen_ai/combat.py` | 279 | `settings`, `configure`, `evidence`, `snapshot`, `PlanError`, `resolve`, `plan`, `performance`, `carry_residue`, `brief`, `frame_avoid` |
| `src/truyen_ai/comic.py` | 416 | `page_groups`, `balloon_style`, `page_boxes`, `frame_manifest` |
| `src/truyen_ai/continuity.py` | 229 | `record`, `timeline`, `repair_history`, `stamp`, `history`, `candidate_rows`, `preflight`, `recheck`, `build`, `seal`, `install`, `links`, `attach` |
| `src/truyen_ai/contracts.py` | 105 | `obj`, `array`, `issue_impact`, `needs_script_repair`, `validate` |
| `src/truyen_ai/design_library.py` | 392 | `profile_file`, `profiles`, `mark_style`, `approved_references`, `sync_plans`, `drafts_file`, `source_drafts`, `character_aliases`, `chapter_cast`, `research`, `design_text`, `prop_board_id`, `search_text`, `upload_board`, `save_profile`, `earlier_frames`, `recall_options`, `inferred_panel`, `selected_recall`, `bind_scene_briefs` |
| `src/truyen_ai/director.py` | 423 | `compact`, `portions`, `beats`, `world_plan`, `validate_frames`, `direct`, `stage`, `reconcile`, `expand`, `configure_groups`, `variants` |
| `src/truyen_ai/director_repair.py` | 545 | `locked_reason`, `alignments`, `insert_anchor`, `propose`, `can_split`, `apply`, `insert_coverage`, `revise` |
| `src/truyen_ai/editorial.py` | 397 | `choice`, `key`, `validate_outline`, `ask`, `checked`, `plan`, `direction`, `names`, `indexed`, `metrics`, `check_edit`, `apply_edit`, `polish`, `record`, `read`, `align_evidence`, `prior_visual`, `section_notes`, `holds` |
| `src/truyen_ai/environment.py` | 196 | `snapshot`, `area_key`, `prior`, `resolve`, `plan`, `variant`, `describe`, `connect`, `predecessor` |
| `src/truyen_ai/event_direction.py` | 90 | `validate`, `plan`, `brief` |
| `src/truyen_ai/frame_history.py` | 85 | `path`, `record`, `table`, `choose` |
| `src/truyen_ai/frame_policy.py` | 185 | `classified`, `roles`, `brief`, `instructions`, `classify`, `root`, `severity`, `progress`, `strategy`, `review_description`, `blocked` |
| `src/truyen_ai/gui.py` | 576 | `Desktop` |
| `src/truyen_ai/image_batches.py` | 181 | `image_dependencies`, `first_use_order`, `ImageBatches` |
| `src/truyen_ai/image_masks.py` | 55 | `mask_box`, `repair_crop`, `stitch_crop` |
| `src/truyen_ai/image_review.py` | 582 | `place_checks`, `narrative_checks`, `ImageReviewChanged`, `guarded_repair`, `finish_repair`, `review_input`, `review_file`, `summary`, `needs_staging_review`, `staging_choice`, `review_staging`, `repair_region`, `derivative_region`, `inspect`, `upscale` |
| `src/truyen_ai/location_bible.py` | 299 | `compact`, `key`, `names`, `evidence_book`, `references`, `instructions`, `inputs`, `validate_profiles`, `plan`, `resolve`, `describe`, `projection`, `attach`, `positive`, `negative`, `snapshot`, `catalog`, `set_lock` |
| `src/truyen_ai/location_upgrade.py` | 212 | `restage`, `eligible`, `protected`, `select`, `revise_scene`, `candidate`, `migrate` |
| `src/truyen_ai/media.py` | 619 | `FFmpegExitError`, `VideoReviewError`, `ffmpeg_executable`, `ffmpeg`, `video_review_key`, `video_review_result`, `full_frame`, `check_exported_frames`, `slice_voice`, `verify_video`, `load_audio`, `audio_lines`, `voice_path`, `match_audio`, `pcm`, `convert_audio`, `import_audio`, `export_vbee`, `import_vbee`, `preview`, `synthesize`, `timestamp`, `draw_scene_label`, `labeled_frame`, `render_scene_labels`, `render_output_id`, `camera_effect`, `action_lines`, `action_cut`, `render` |
| `src/truyen_ai/model_suggestions.py` | 26 | — |
| `src/truyen_ai/narration.py` | 67 | `number_words`, `voice_text`, `caption_blocks` |
| `src/truyen_ai/production.py` | 189 | `ordered`, `check`, `stagnating`, `decide`, `drive` |
| `src/truyen_ai/prompt_compiler.py` | 238 | `distinct`, `Frame`, `compile_frame`, `board_guidance` |
| `src/truyen_ai/prompt_library.py` | 29 | `prompt`, `chapter_prompt`, `image_prompt_file` |
| `src/truyen_ai/providers/__init__.py` | 1 | — |
| `src/truyen_ai/providers/credentials.py` | 52 | `Credential`, `read_windows_credential`, `write_windows_credential` |
| `src/truyen_ai/providers/gemini.py` | 233 | `Antigravity`, `parse_quota` |
| `src/truyen_ai/providers/nine_router.py` | 236 | `base_url`, `RouterConfig`, `NoRedirect`, `NineRouterLogin` |
| `src/truyen_ai/providers/nine_router_image.py` | 117 | `image_payload`, `image_bytes` |
| `src/truyen_ai/range_direction.py` | 234 | `selection`, `pending`, `interval`, `source`, `plan_passage`, `replace`, `condense`, `commit` |
| `src/truyen_ai/reader.py` | 321 | `words`, `suggested`, `partition`, `frame_rows`, `locate`, `neighbors`, `operate`, `timeline`, `project`, `versions`, `save_variant`, `require`, `apply`, `duration_rows`, `view`, `suggest` |
| `src/truyen_ai/scene_art.py` | 281 | `effective_camera_cue`, `vary_narration_camera`, `scene_groups`, `scene_context`, `opening_staging`, `background_id`, `background_prompt`, `clean_background_prompt`, `shot_continuity`, `library_file`, `background_library`, `approve_background`, `bind_background`, `group_revision`, `mode_note` |
| `src/truyen_ai/scene_design.py` | 308 | `choice`, `plan_context`, `clean_props`, `resolve`, `prepare`, `bind`, `cues` |
| `src/truyen_ai/scene_upgrade.py` | 92 | `eligible`, `targets`, `candidate`, `migrate` |
| `src/truyen_ai/script_history.py` | 119 | `preserve_previous_review`, `record_review`, `record_edit`, `history` |
| `src/truyen_ai/script_quality.py` | 215 | `text_key`, `field_target`, `findings`, `blockers`, `score`, `verification`, `apply_patches` |
| `src/truyen_ai/sequence_review.py` | 444 | `verify_coverage`, `review_path`, `reader_report_path`, `report`, `locked_frames`, `respect_locks`, `approved_samples`, `verify_design`, `triage`, `assess`, `encounter_groups`, `review_images`, `inspect` |
| `src/truyen_ai/spatial.py` | 311 | `Invalid`, `request`, `unique`, `validate`, `inputs`, `plan`, `projection`, `describe`, `physical_place`, `attach`, `bind_units`, `views`, `camera_plan`, `bind_views`, `background_ids`, `selected`, `at_moment` |
| `src/truyen_ai/spatial_upgrade.py` | 186 | `eligible`, `protection`, `selected`, `split_zones`, `candidate`, `migrate` |
| `src/truyen_ai/store.py` | 470 | `StoryError`, `digest`, `json_text`, `read_json`, `retry_sharing_violation`, `write_bytes`, `write_json`, `slug`, `character_key`, `Store` |
| `src/truyen_ai/studio.py` | 2532 | `model_choices`, `Studio` |
| `src/truyen_ai/studio_chats.py` | 74 | `ChapterChats` |
| `src/truyen_ai/studio_clusters.py` | 244 | `StudioClusters` |
| `src/truyen_ai/studio_flow.py` | 372 | `text`, `settings`, `step_inputs`, `writer_key`, `review_defaults`, `default_flow`, `content_nodes`, `cluster_phase_nodes`, `ordered`, `checked`, `version`, `prepend_image_gate`, `split_media_dependencies`, `split_image_steps`, `prepare_image_flow`, `load_flow`, `save_flow` |
| `src/truyen_ai/studio_jobs.py` | 552 | `StudioJobs`, `StudioJob`, `StudioAgent` |
| `src/truyen_ai/studio_previews.py` | 87 | `preview_path`, `load_preview`, `batch_previews`, `continuity_signature`, `BatchPreview`, `edit_writing_preview` |
| `src/truyen_ai/studio_repairs.py` | 109 | `repair_targets`, `revised_script`, `repair_comparisons`, `valid_location`, `suggest_repairs` |
| `src/truyen_ai/studio_script_quality.py` | 141 | `ScriptAuditor` |
| `src/truyen_ai/studio_state.py` | 366 | `load`, `media_url`, `studio_dir`, `ChapterView`, `ChapterState` |
| `src/truyen_ai/studio_usage.py` | 133 | `UsageLedger` |
| `src/truyen_ai/style_reference.py` | 101 | `load_style`, `set_background_crop`, `style_hash`, `set_style_reference`, `swatches` |
| `src/truyen_ai/video_trash.py` | 39 | `trash_path`, `hidden_videos`, `update_trash` |
| `src/truyen_ai/view_fallback.py` | 90 | `targets`, `validate`, `fallback` |
| `src/truyen_ai/visual_locks.py` | 186 | `director_locked`, `inherited_props`, `detected_boards`, `board_references`, `unique_references`, `design_cues` |
| `src/truyen_ai/visual_prompts.py` | 138 | `filter_positive`, `series_negative`, `series_path`, `language_profile`, `ScriptTerms`, `save_language_profile` |
| `src/truyen_ai/voices.py` | 131 | `voice_label`, `installed_models`, `find_model`, `available_voices`, `settings`, `set_voice`, `chosen_voice`, `local_speech`, `LocalSpeech` |
| `src/truyen_ai/web.py` | 575 | `StudioHTTP`, `StudioHandler`, `serve` |
| `src/truyen_ai/web_auth.py` | 424 | `ChatGPTLogin` |
| `src/truyen_ai/work_control.py` | 15 | `WorkStopped`, `check_cancelled` |
| `src/truyen_ai/workflow.py` | 1909 | `split_source`, `adjacent_context`, `focused_continuity`, `prompts_from_script`, `ChapterRun` |
| `src/truyen_ai/world_bible.py` | 463 | `folder`, `settings`, `configure`, `database`, `stamp`, `file_stamp`, `document`, `chunks`, `invalidate`, `build`, `author_fact`, `phrase`, `retrieve`, `context`, `build_many`, `for_scenes`, `remember_art`, `history`, `looks`, `previous_states`, `inherit_look`, `dashboard`, `hide` |
| `src/truyen_ai/world_migration.py` | 234 | `inspect`, `add_baselines`, `relocate`, `complete_set`, `migrate` |
| `src/truyen_ai/world_source.py` | 195 | `Passage`, `sections`, `index`, `search`, `book_hash`, `art_passages`, `parallel_passages` |

## Giao diện Web · 9 tệp

| Đường dẫn | Dòng | Điểm tra cứu |
|---|---|---|
| `src/truyen_ai/web_ui/app.css` | 603 | Giao diện, co giãn và in |
| `src/truyen_ai/web_ui/app.js` | 3130 | Điều phối sự kiện, chọn chương, job, lưu nháp, phục hồi và gọi API |
| `src/truyen_ai/web_ui/editors.js` | 380 | `sourceEditor`, `sceneRows`, `repairRows`, `repairIssueScenes`, `repairComparison`, `appliedRepairEditor`, `repairEditor`, `editorialDetails`, `scriptEditor` |
| `src/truyen_ai/web_ui/flow_three.js` | 496 | `productionBar`, `directorLog`, `visualTabs`, `reportControls`, `combatForm`, `flowThree` |
| `src/truyen_ai/web_ui/index.html` | 58 | Khung ứng dụng |
| `src/truyen_ai/web_ui/panels.js` | 761 | `h`, `anatomyNotes`, `eventNotes`, `states`, `live`, `statusIcon`, `imageReviewLabel`, `manualImageButton`, `directorLock`, `imageStatus`, `imageLocked`, `imageBatchApprovable`, `imageBatchLabels`, `imageCreation`, `imageApproval`, `option`, `button`, `imagePager`, `stopButtons`, `callout`, `empty`, `field`, `modelFields`, `stepSuggestion`, `videoPlayer`, `videoButtons`, `localDate`, `compilerDetails`, `referenceList`, `sceneLabel`, `impactLabel`, `reviewIssues`, `reviewIssueList`, `manualApprovalButton`, `imageRepairText`, `keepImageRepair`, `chapterImageControls`, `narrativeDetails`, `chapterHandoff`, `stepStudio`, `stepForm`, `usageHTML`, `durationText`, `stepLog` |
| `src/truyen_ai/web_ui/usage.js` | 57 | `usagePage`, `usageCalls` |
| `src/truyen_ai/web_ui/visual_design.js` | 110 | `designLibrary`, `designProfileForm`, `shotBriefForm`, `landmarksForm`, `designBoardsForm` |
| `src/truyen_ai/web_ui/world_bible.js` | 182 | `bibleView` |

## Prompt và kỹ năng runtime · 45 tệp

| Đường dẫn | Dòng | Điểm tra cứu |
|---|---|---|
| `.agents/skills/bien-kich-truyen/SKILL.md` | 6 | Biên kịch một đoạn thành cảnh, lời kể, thoại và lời bình có căn cứ cho Truyện AI. |
| `.agents/skills/chuan-bi-hinh/SKILL.md` | 30 | Tách cụm cảnh, dựng bố cục, soạn prompt ảnh và giữ liên tục bối cảnh, nhận diện, động tác từ kịch bản đã duyệt. |
| `.agents/skills/chuan-bi-hinh/references/lien-tuc-khung.md` | 17 | lien-tuc-khung |
| `.agents/skills/chuan-bi-hinh/references/mau-prompt-khung.md` | 19 | mau-prompt-khung |
| `.agents/skills/doc-hieu-truyen/SKILL.md` | 6 | Trích dữ kiện và người nói từ một đoạn truyện có mã trong Truyện AI. |
| `.agents/skills/kiem-dinh-kich-ban/SKILL.md` | 10 | So kịch bản, thoại và lời bình với đoạn truyện nguồn và ghi lỗi cụ thể cho Truyện AI. |
| `src/truyen_ai/prompts/flow2/agent-turn-dual.md` | 12 | Biến `instructions`, `payload`, `policy`, `series` |
| `src/truyen_ai/prompts/flow2/agent-turn.md` | 9 | Biến `guide`, `instructions`, `payload` |
| `src/truyen_ai/prompts/flow2/cli-turn.md` | 8 | Biến `instructions`, `payload`, `skill` |
| `src/truyen_ai/prompts/flow2/design-research.md` | 11 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/dual-read.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/dual-script-review.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/dual-script.md` | 3 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/dual-storyboard.md` | 3 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/image-audit-background.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/image-audit-reference.md` | 3 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/image-audit-scored.md` | 6 | Biến `guidance` |
| `src/truyen_ai/prompts/flow2/image-audit-shot.md` | 5 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/image-audit-verify.md` | 4 | Biến `issues`, `number` |
| `src/truyen_ai/prompts/flow2/image-audit.md` | 12 | Biến `attachments`, `checks`, `height`, `image`, `width` |
| `src/truyen_ai/prompts/flow2/qa-script-audit.md` | 12 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/qa-script-patch.md` | 3 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/qa-script-verify.md` | 3 | Biến `mode` |
| `src/truyen_ai/prompts/flow2/reading-batch.md` | 3 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/script-repair.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-background-request.md` | 5 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-background-style.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-background.md` | 5 | Biến `layout`, `location`, `variant` |
| `src/truyen_ai/prompts/flow2/visual-camera.md` | 4 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-execution-language.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-imagegen-references.md` | 2 | Biến `files` |
| `src/truyen_ai/prompts/flow2/visual-imagegen.md` | 3 | Biến `image` |
| `src/truyen_ai/prompts/flow2/visual-negative-background.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-negative-reference.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-negative-shot.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-output.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-panel.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-previous.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-quality.md` | 1 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-reference-local.md` | 1 | Biến `name`, `style` |
| `src/truyen_ai/prompts/flow2/visual-reference-match.md` | 7 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-reference.md` | 3 | Chỉ dẫn tĩnh |
| `src/truyen_ai/prompts/flow2/visual-shot-local.md` | 3 | Biến `details`, `panel` |
| `src/truyen_ai/prompts/flow2/visual-shot.md` | 7 | Biến `panel` |
| `src/truyen_ai/prompts/flow2/visual-style.md` | 1 | Chỉ dẫn tĩnh |

## Lệnh và ví dụ · 27 tệp

| Đường dẫn | Dòng | Điểm tra cứu |
|---|---|---|
| `examples/hac-am-tay-du/art/chuong-01-storyboard.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/chuong-01-them-khung.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/dong-doi-va-kim-co.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/duong-tang-model-sheet.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/hoa-qua-son-trong-suy-nghi.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/hoi-uc-dien-da.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/linh-son-ngu-hanh-son.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/ngo-khong-model-sheet.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/nhu-lai-model-sheet.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/prompts-lop-ke.md` | 90 | Chỉ dẫn tĩnh |
| `examples/hac-am-tay-du/art/tay-hanh-va-cuoc-cuoc.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/art/vai-phu-model-sheet.png` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/chuong-01.txt` | 13 | chuong-01 |
| `examples/hac-am-tay-du/import-art-expanded.py` | 61 | `main` |
| `examples/hac-am-tay-du/import-art-remake.py` | 83 | `extract_panel`, `main` |
| `examples/hac-am-tay-du/import-art.py` | 44 | `main` |
| `examples/hac-am-tay-du/kich-ban-co-loi-binh.json` | 557 | kich-ban-co-loi-binh |
| `examples/hac-am-tay-du/muc-luc.json` | 13 | muc-luc |
| `examples/hac-am-tay-du/voice-previews/25hours.wav` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/voice-previews/vais1000.wav` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/voice-previews/vieneu-ngoc-huyen.wav` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/voice-previews/vieneu-quynh-anh.wav` | — | Tệp mẫu nhị phân |
| `examples/hac-am-tay-du/voice-previews/vivos.wav` | — | Tệp mẫu nhị phân |
| `scripts/flow-01-ca-bo.ps1` | 113 | flow-01-ca-bo |
| `scripts/flow-02-tung-chuong.ps1` | 84 | flow-02-tung-chuong |
| `scripts/run.ps1` | 32 | Chọn Python và gọi CLI |
| `scripts/setup.ps1` | 85 | Cài runtime |
