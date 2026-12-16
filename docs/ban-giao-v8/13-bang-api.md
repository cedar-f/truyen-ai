# 13 · Bảng tra API nội bộ

Đã đối chiếu 81 cặp phương thức và đường dẫn trong `web.py` tại `f1bb2ea`. Số dòng trỏ tới nhánh định tuyến gốc. Các khóa liệt kê gồm cả trường tùy chọn và các nhánh khác nhau của cùng endpoint. Một số hàm chuyển nguyên body, cấu trúc lồng và điều kiện bắt buộc phải đọc tiếp ở hàm đích. Đây là bảng tìm mã, không phải OpenAPI. Xem hợp đồng, giới hạn và ví dụ ở chương 07.

## GET · 23 đường dẫn

| Đường dẫn | web.py | Khóa tra cứu | Hàm đích hoặc xử lý |
|---|---|---|---|
| `/api/9router` | 255 | — | `studio.router_config.public` |
| `/api/account` | 257 | `refresh` | `studio.provider.account` |
| `/api/active-jobs` | 223 | — | `studio.jobs.running` |
| `/api/bootstrap` | 217 | — | `studio.catalogue` |
| `/api/clusters` | 225 | `story` | `studio.clusters.list` |
| `/api/events` | 247 | `chapter`, `story` | `self._events` |
| `/api/frame-versions` | 180 | `chapter`, `id`, `story` | `frame_history.table`, `run.plan` |
| `/api/gemini/account` | 251 | `refresh` | `studio.gemini.account` |
| `/api/gemini/models` | 253 | `refresh` | `studio.gemini.model_list` |
| `/api/handoff` | 232 | `chapter`, `revision`, `story` | `studio.store.handoff_version` |
| `/api/handoffs` | 227 | `story` | `studio.handoffs` |
| `/api/job` | 245 | `id` | `studio.jobs.get` |
| `/api/library` | 243 | `story` | `studio.videos` |
| `/api/models` | 259 | — | Xem nhánh trực tiếp |
| `/api/reader-versions` | 184 | `chapter`, `id`, `story` | `run.job`, `run.plan` |
| `/api/series-language` | 249 | `story` | `studio._story` |
| `/api/shot-brief` | 239 | `chapter`, `id`, `story` | `self._run(query).shot_brief` |
| `/api/trash` | 219 | — | `studio.store.trashed_stories` |
| `/api/usage` | 235 | `account`, `chapter`, `from`, `model`, `scope`, `state`, `step`, `story`, `until` | `studio.usage.list` |
| `/api/usage-calls` | 237 | `id` | `studio.usage.calls` |
| `/api/video-trash` | 221 | — | `studio.trashed_videos` |
| `/api/view` | 241 | `chapter`, `chatId`, `story` | `studio.view` |
| `/api/world-bible` | 229 | `chapter`, `kind`, `page`, `q`, `story` | `world_bible.dashboard` |

## POST · 58 đường dẫn

| Đường dẫn | web.py | Khóa tra cứu | Hàm đích hoặc xử lý |
|---|---|---|---|
| `/api/9router` | 375 | `enabled`, `key`, `url` | `studio.set_router` |
| `/api/9router/check` | 377 | — | `studio.check_router` |
| `/api/audition` | 455 | `chapter`, `emotion`, `story`, `text`, `voice` | `studio.audition` |
| `/api/background-landmarks` | 444 | `chapter`, `id`, `landmarks`, `revision`, `story` | `run.save_landmarks` |
| `/api/bundle` | 460 | `chapter`, `id`, `story` | `studio.export_bundle` |
| `/api/chapter` | 406 | `chapter`, `source`, `sourceUrl`, `story`, `title` | `studio.store.add_chapter` |
| `/api/chat` | 425 | `chapter`, `chatId`, `message`, `scope`, `settings`, `step`, `story` | `studio.start_chat` |
| `/api/chat-create` | 450 | `chapter`, `story` | `studio.create_chat` |
| `/api/chat-delete` | 452 | `chapter`, `chatId`, `story` | `studio.delete_chat` |
| `/api/clusters` | 417 | `contentOnly`, `firstChapter`, `impactLimit`, `instruction`, `lastChapter`, `story`, `timeoutMinutes` | `studio.clusters.start` |
| `/api/combat-settings` | 349 | `chapter`, `options`, `scriptRevision`, `story` | `combat.configure` |
| `/api/confirm` | 523 | `acceptErrors`, `chapter`, `id`, `reviewRevision`, `revision`, `scope`, `story` | `studio.confirm` |
| `/api/design-profile` | 430 | `chapter`, `character`, `profile`, `story`, `version` | Xem nhánh trực tiếp |
| `/api/design-research` | 427 | `chapter`, `character`, `refresh`, `story` | `studio.start_research` |
| `/api/direct-range` | 347 | `chapter`, `first`, `guidance`, `last`, `resume`, `revision`, `story` | `studio.direct_range` |
| `/api/director-lock` | 540 | `chapter`, `id`, `locked`, `revision`, `story` | `run.set_director_lock` |
| `/api/flow` | 411 | `flow`, `scope`, `story` | `studio.set_flow` |
| `/api/frame-select` | 334 | `chapter`, `file`, `id`, `revision`, `story` | `frame_history.choose` |
| `/api/gemini/login` | 373 | — | `studio.gemini.login` |
| `/api/image-approve` | 544 | `chapter`, `id`, `manual`, `revision`, `story` | `studio.approve_image` |
| `/api/image-approve-all` | 489 | `chapter`, `kind`, `repairs`, `revisions`, `story`, `suggestions` | `studio.approve_image_batch` |
| `/api/image-audit` | 476 | `chapter`, `id`, `revision`, `story` | `studio.start_image_audit` |
| `/api/image-audit-all` | 489 | `chapter`, `kind`, `repairs`, `revisions`, `story`, `suggestions` | `studio.start_image_audit_batch` |
| `/api/image-auto-all` | 486 | `chapter`, `preview`, `repairs`, `revisions`, `story`, `suggestions` | `studio.start_image_auto_batch` |
| `/api/image-generate` | 467 | `chapter`, `id`, `region`, `repair`, `revision`, `story` | `studio.start_image` |
| `/api/image-prompt` | 535 | `chapter`, `id`, `prompt`, `revision`, `story` | `run.edit_image_prompt` |
| `/api/image-reference` | 462 | `chapter`, `name`, `prompt`, `story` | `run.add_reference_job` |
| `/api/image-repair-all` | 489 | `chapter`, `kind`, `repairs`, `revisions`, `story`, `suggestions` | `studio.start_image_repair_batch` |
| `/api/image-run-all` | 489 | `chapter`, `kind`, `repairs`, `revisions`, `story`, `suggestions` | `studio.start_image_batch` |
| `/api/image-upscale` | 476 | `chapter`, `id`, `revision`, `story` | `studio.start_image_audit` |
| `/api/job-control` | 421 | `chapter`, `id`, `mode`, `story` | `studio.jobs.control` |
| `/api/login` | 379 | — | `studio.codex.login` |
| `/api/project` | 381 | `story`, `style`, `title` | `studio.create_project` |
| `/api/project-purge` | 398 | `deletedAt`, `story` | `studio.purge_project`, `studio.restore_project` |
| `/api/project-restore` | 398 | `deletedAt`, `story` | `studio.purge_project`, `studio.restore_project` |
| `/api/project-style` | 392 | `story`, `style` | `studio.set_style` |
| `/api/project-trash` | 395 | `story` | `studio.trash_project` |
| `/api/reader-ai` | 340 | `action`, `before`, `chapter`, `cut`, `id`, `instruction`, `revision`, `story` | `reader.suggest` |
| `/api/reader-edit` | 340 | `action`, `anchor`, `before`, `chapter`, `cut`, `file`, `id`, `revision`, `story`, `toNext` | `reader.apply` |
| `/api/run` | 415 | `autoAll`, `autoRepair`, `chapter`, `chatId`, `contentOnly`, `impactLimit`, `instruction`, `next`, `phase`, `repairMode`, `resumeJob`, `reviewRevision`, `scope`, `scriptRevision`, `settings`, `step`, `stopAtReader`, `story`, `surface`, `timeoutMinutes` | `studio.start_flow` |
| `/api/scene-group` | 480 | `chapter`, `id`, `revision`, `splitAt`, `staging`, `story`, `variant` | `studio.edit_scene_group` |
| `/api/script` | 515 | `chapter`, `revision`, `script`, `story` | `studio.update_script` |
| `/api/script-approve-manual` | 504 | `chapter`, `scriptRevision`, `story` | `studio.approve_script_manually` |
| `/api/script-preview` | 518 | `chapter`, `revision`, `script`, `story` | `studio.update_script_preview` |
| `/api/script-repairs` | 507 | `chapter`, `fixes`, `guidance`, `issueNumber`, `reviewRevision`, `sceneDraft`, `sceneId`, `story` | `studio.apply_script_repairs`, `studio.start_script_repairs` |
| `/api/script-repairs-apply` | 507 | `chapter`, `fixes`, `guidance`, `issueNumber`, `reviewRevision`, `sceneDraft`, `sceneId`, `story` | `studio.apply_script_repairs`, `studio.start_script_repairs` |
| `/api/sequence-report` | 338 | `chapter`, `revision`, `story` | `studio.start_sequence_report` |
| `/api/series-language` | 370 | `language`, `story` | `studio._story` |
| `/api/settings` | 413 | `settings`, `story` | `studio.set_defaults` |
| `/api/shot-brief` | 434 | `chapter`, `equipment`, `id`, `landmarks`, `panel`, `recallId`, `recallMode`, `revision`, `shot`, `story`, `useDesign` | `run.save_shot_brief` |
| `/api/shot-layout-remove` | 471 | `chapter`, `id`, `revision`, `story` | `run.save_shot_layout` |
| `/api/source` | 500 | `chapter`, `revision`, `source`, `story` | `studio.update_source` |
| `/api/style-reference-remove` | 385 | `story` | `studio.store.chapters`, `studio.chapter` |
| `/api/upload` | 282 | `board`, `chapter`, `character`, `id`, `kind`, `name`, `origin`, `revision`, `story` | `studio.upload`, `reader.apply`, `world_source.index` |
| `/api/video-restore` | 419 | `story`, `videos` | `studio.update_video_trash` |
| `/api/video-trash` | 419 | `story`, `videos` | `studio.update_video_trash` |
| `/api/voice` | 457 | `chapter`, `speaker`, `story`, `voice` | `studio.assign_voice` |
| `/api/world-bible` | 352 | `action`, `chapter`, `description`, `detail`, `id`, `key`, `kind`, `known_by`, `period`, `reveal`, `revision`, `settings`, `start`, `story`, `subject`, `until` | `studio.start_bible`, `world_bible.configure`, `world_bible.hide`, `world_bible.author_fact` |

## Giao diện và media

GET và HEAD dùng cùng nhánh. `/media/<đường dẫn tương đối trong data>` chỉ phục vụ loại tệp được hỗ trợ. Với `.srt` có thể yêu cầu `?vtt=1`. Các tài nguyên tĩnh được ánh xạ cố định.

| URL | Tệp trong web_ui |
|---|---|
| `/` | `index.html` |
| `/app.css` | `app.css` |
| `/app.js` | `app.js` |
| `/panels.js` | `panels.js` |
| `/editors.js` | `editors.js` |
| `/usage.js` | `usage.js` |
| `/visual_design.js` | `visual_design.js` |
| `/flow_three.js` | `flow_three.js` |
| `/world_bible.js` | `world_bible.js` |

## POST upload

| kind | Đuôi chấp nhận |
|---|---|
| `image` | `.jpeg`, `.jpg`, `.png`, `.webp` |
| `style-reference` | `.jpeg`, `.jpg`, `.png`, `.webp` |
| `design-board` | `.jpeg`, `.jpg`, `.png`, `.webp` |
| `shot-layout` | `.jpeg`, `.jpg`, `.png`, `.webp` |
| `reader` | `.jpeg`, `.jpg`, `.png`, `.webp` |
| `world-source` | `.epub` |
| `audio` | `.m4a`, `.mp3`, `.ogg`, `.wav` |
