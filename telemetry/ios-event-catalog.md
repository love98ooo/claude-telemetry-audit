# Claude iOS 事件名清单（1.261123.51）

纯数据附录：从主二进制的字面量池里能取到的全部**具名事件键**，共 **900** 个，按模块族分组。数据来源与复验方式见 `telemetry/ios.md` §0.3 与 §9.1。

```bash
unzip -q -o com.anthropic.claude_v1.261123.51_und3fined.ipa -d tree
strings -a -n 5 tree/Payload/Claude.app/Claude > s.txt
grep -E '^(claudeai|mobile|auth|app|chat|code|cowork|voice|page|billing|mcp_app|corbel)\.[a-z0-9_.]+$' s.txt \
  | grep -vE '\.(json|swift|v1|v2|h|m|cc|cpp|js|ts|css|tsx|plist|png|lock|modulemap)$' \
  | sort -u | wc -l    # → 900
```

等级：事件名本身 `[Observed]`；「这个族归哪个面」是本文的归纳，标 `[Inference]`。

> **这是下限，不是上限。** 该字符串池在本包里被重排过（`telemetry/ios.md` §0.3 坑二：`sift-default`、`https://claude.ai/api` 等一律 `refs=0`），所以不排除有事件名以其它编码存在。真正的全集要靠动态侧——抓一次 `POST /api/event_logging/v2/batch` 的 body。

## 族分布

| 族 | 事件数 | 归属面 `[Inference]` |
|---|---|---|
| `claudeai.code` | 227 | Code 远程编码会话（最重的一族，占四分之一） |
| `claudeai.chat` | 82 | 聊天主流程 |
| `claudeai.(misc)` | 61 |  |
| `claudeai.voice` | 53 | 语音对话、朗读、听写 |
| `claudeai.money` | 51 | 计费 / 额度 / 购买（族名即 `money`） |
| `chat.(misc)` | 27 |  |
| `mobile.login` | 24 | 登录：magic link / SSO / Apple / Google / 验证码 |
| `app.(misc)` | 21 | 启动、生命周期、链接、通知、设置的散点 |
| `claudeai.artifact_gallery` | 19 | 产物画廊 |
| `code.(misc)` | 19 |  |
| `claudeai.cardinal` | 16 | Reflect 每日回顾（服务端下文事件名） |
| `mobile.iap` | 16 | 应用内购买 |
| `claudeai.mcp` | 15 | MCP 连接器 |
| `claudeai.settings` | 14 | 设置页 |
| `claudeai.cowork` | 13 | Cowork 协作会话 |
| `mobile.push` | 13 | 推送到达 / 点击 / 注册 / 会话回复 |
| `claudeai.account_switcher` | 12 | 多账号切换 |
| `claudeai.navigation` | 11 | 侧边栏与导航 |
| `claudeai.iap` | 10 |  |
| `mcp_app.(misc)` | 10 |  |
| `page.(misc)` | 10 |  |
| `claudeai.usage` | 9 | 用量与重置 |
| `cowork.(misc)` | 9 |  |
| `claudeai.memory` | 8 | 记忆文件 |
| `claudeai.message` | 8 | 消息级动作 |
| `app.vitals` | 7 | 启动性能指标 |
| `auth.(misc)` | 7 | 账号级动作散点 |
| `claudeai.incoming_share` | 7 | 从其它 App 分享进来 |
| `claudeai.login` | 7 | 登录（Claude 自有族） |
| `voice.(misc)` | 7 |  |
| `claudeai.quiz` | 6 | 测验卡片 |
| `claudeai.dictation` | 5 | 听写 |
| `claudeai.guided_first_chat` | 5 | 新手引导首聊 |
| `claudeai.onboarding` | 5 | 入门流程 |
| `claudeai.placid_anvil` | 5 | A/B 实验变体族（匿名代号） |
| `claudeai.self_harm_banner` | 5 | 自伤资源横幅 |
| `claudeai.skill` | 5 | 技能 |
| `mobile.(misc)` | 5 |  |
| `claudeai.artifacts` | 4 | 产物 |
| `claudeai.perf` | 4 | 性能采样（每日设备指标 / RUM 比对 / 卡顿） |
| `claudeai.project` | 4 | 项目 |
| `mobile.app_start` | 4 | 启动引导（Cookie 状态） |
| `app.start` | 3 |  |
| `billing.(misc)` | 3 |  |
| `claudeai.account` | 3 | 账号操作 |
| `claudeai.browser_takeover` | 3 | 远程浏览器接管 |
| `claudeai.browser_watch` | 3 | 远程浏览器观看 |
| `claudeai.frame_artifact` | 3 | 画框产物 |
| `claudeai.maps` | 3 | 地图 |
| `claudeai.projects` | 3 | 项目（复数族，与 `claudeai.project` 并存） |
| `claudeai.push` | 3 | 推送设置 |
| `claudeai.rate_limit` | 3 |  |
| `claudeai.recipe` | 3 |  |
| `claudeai.session_end_notice` | 3 |  |
| `claudeai.skills` | 3 |  |
| `claudeai.step_card` | 3 |  |
| `claudeai.translation` | 3 |  |
| `mobile.age_signals` | 3 | 年龄信号 |
| `corbel.(misc)` | 2 |  |

## `claudeai.code`（227）

```
claudeai.code.access_blocked.shown
claudeai.code.add_context.viewed
claudeai.code.artifact.closed
claudeai.code.artifact.load_failed
claudeai.code.artifact.loaded
claudeai.code.artifact.opened
claudeai.code.artifact.origin_tapped
claudeai.code.artifact.renderer_crashed
claudeai.code.artifact.share_tapped
claudeai.code.artifact.shown
claudeai.code.attachment.markup_committed
claudeai.code.attachment.markup_opened
claudeai.code.attachment.reordered
claudeai.code.attachments.added
claudeai.code.auto_default_mode.applied
claudeai.code.background_task.output_opened
claudeai.code.background_task.stop_requested
claudeai.code.background_task.transcript_opened
claudeai.code.background_tasks.viewed
claudeai.code.bridge_offline_send_blocked
claudeai.code.bridge_reconnect_wait
claudeai.code.connector_question.answered
claudeai.code.connector_question.viewed
claudeai.code.context_ring.shown
claudeai.code.context_usage_card.expanded
claudeai.code.context_usage_card.shown
claudeai.code.continue_on_cloud.confirmed
claudeai.code.continue_on_cloud.dismissed
claudeai.code.continue_on_cloud.failed
claudeai.code.continue_on_cloud.shown
claudeai.code.continue_on_cloud.succeeded
claudeai.code.continue_on_cloud.tapped
claudeai.code.device_directory_picker.viewed
claudeai.code.device_election.changed
claudeai.code.device_picker.viewed
claudeai.code.devices_cloud.viewed
claudeai.code.devices_section.viewed
claudeai.code.diff.closed
claudeai.code.diff.file.collapse_toggled
claudeai.code.diff.file.opened
claudeai.code.diff.file.selected
claudeai.code.diff.local_changes_fallback.shown
claudeai.code.diff.local_changes_fallback.tapped
claudeai.code.diff.scope.selected
claudeai.code.diff.unchanged_lines.expanded
claudeai.code.diff.viewed
claudeai.code.diff_toggle.shown
claudeai.code.environment_editor.domain_refused
claudeai.code.environment_picker.viewed
claudeai.code.environment_script.saved
claudeai.code.environment_setup.completed
claudeai.code.environment_setup.failed
claudeai.code.environment_setup.viewed
claudeai.code.github_connect.viewed
claudeai.code.library.entry_opened
claudeai.code.library.files_added
claudeai.code.library.folder_changed
claudeai.code.message_action.clicked
claudeai.code.model_selector.effort_selected
claudeai.code.model_selector.persist_failed
claudeai.code.model_selector.selected
claudeai.code.model_selector.ultracode_toggled
claudeai.code.model_selector.viewed
claudeai.code.new_session.chat_composer.shown
claudeai.code.new_session.project_entry_point.viewed
claudeai.code.new_session.project_picked
claudeai.code.new_session.project_selector.viewed
claudeai.code.new_session.tapped
claudeai.code.open_on_start.disabled
claudeai.code.open_on_start.enabled
claudeai.code.open_on_start.landed
claudeai.code.peer_message.shown
claudeai.code.pending_send.dismissed
claudeai.code.pending_send.held
claudeai.code.pending_send.retried
claudeai.code.plan_usage_card.copied_as_image
claudeai.code.plan_usage_card.shown
claudeai.code.plan_usage_contributors.expanded
claudeai.code.preview.pause_warning.answered
claudeai.code.preview.pause_warning.shown
claudeai.code.project.appearance.updated
claudeai.code.project.catch_up.card_actioned
claudeai.code.project.catch_up.opened
claudeai.code.project.connector_suggestion.connect_started
claudeai.code.project.connector_suggestion.declined
claudeai.code.project.connector_suggestion.used
claudeai.code.project.connector_suggestion.viewed
claudeai.code.project.coordinator_model.updated
claudeai.code.project.created
claudeai.code.project.decision_card.choose_failed
claudeai.code.project.decision_card.chosen
claudeai.code.project.decision_card.viewed
claudeai.code.project.draft.kept_local
claudeai.code.project.draft.loaded
claudeai.code.project.draft.save_failed
claudeai.code.project.draft.sent
claudeai.code.project.environment.updated
claudeai.code.project.instructions.updated
claudeai.code.project.member_added
claudeai.code.project.message.deleted
claudeai.code.project.message.first_response
claudeai.code.project.message_quote_reply.started
claudeai.code.project.message_reaction.toggled
claudeai.code.project.message_reply.opened
claudeai.code.project.message_times.revealed
claudeai.code.project.opened
claudeai.code.project.original_item.opened
claudeai.code.project.original_item.source_opened
claudeai.code.project.original_items.shown
claudeai.code.project.overview_swipe.opened
claudeai.code.project.pin.toggled
claudeai.code.project.remote_control_consent.decide_failed
claudeai.code.project.remote_control_consent.decided
claudeai.code.project.remote_control_consent.folder_selector.viewed
claudeai.code.project.remote_control_consent.viewed
claudeai.code.project.repositories.updated
claudeai.code.project.repositories.viewed
claudeai.code.project.setup_suggestion.started
claudeai.code.project.setup_suggestion.viewed
claudeai.code.project.starter_prompt.tapped
claudeai.code.project.starter_prompt.viewed
claudeai.code.project.thread.deleted
claudeai.code.project.thread.opened
claudeai.code.project.thread_checklist.opened
claudeai.code.project.thread_computer.turned_off
claudeai.code.project.thread_defaults.updated
claudeai.code.project.thread_file.opened
claudeai.code.project.thread_file.save_requested
claudeai.code.project.thread_menu.action
claudeai.code.project.thread_notification_permission.not_now_tapped
claudeai.code.project.thread_notification_permission.read
claudeai.code.project.thread_notification_permission.turn_on_tapped
claudeai.code.project.thread_outputs.opened
claudeai.code.project.thread_pin.toggled
claudeai.code.project.upgraded_welcome.row_opened
claudeai.code.project.upgraded_welcome.shown
claudeai.code.project.usage.opened
claudeai.code.project.usage_limit_stop.viewed
claudeai.code.projects.viewed
claudeai.code.prompt_suggestion.outcome
claudeai.code.prompt_suggestion.received
claudeai.code.prompt_suggestion.sent
claudeai.code.prompt_suggestion.shown
claudeai.code.pull_request.approved
claudeai.code.pull_request.changes_requested
claudeai.code.pull_request.create_offer.shown
claudeai.code.pull_request.create_offer.tapped
claudeai.code.pull_request.detail.viewed
claudeai.code.pull_request.marked_ready
claudeai.code.pull_request.number_copied
claudeai.code.pull_request.opened
claudeai.code.pull_request_list.opened
claudeai.code.rate_limit.shown
claudeai.code.raw_markup.shown
claudeai.code.reading_font.changed
claudeai.code.reading_font_picker.viewed
claudeai.code.record_watch.paused
claudeai.code.refusal_fallback_prompt.answered
claudeai.code.refusal_fallback_prompt.shown
claudeai.code.remote_control_setup.command_copied
claudeai.code.remote_control_setup.computer_connected
claudeai.code.remote_control_setup.organization_settings_opened
claudeai.code.remote_control_setup.prefer_cli_tapped
claudeai.code.remote_control_setup.viewed
claudeai.code.repo_less_session_add_repository.selected
claudeai.code.repository_picker.viewed
claudeai.code.routine.api_token.created
claudeai.code.routine.api_token.deleted
claudeai.code.routine.create_viewed
claudeai.code.routine.created
claudeai.code.routine.deleted
claudeai.code.routine.disabled
claudeai.code.routine.draft_requested
claudeai.code.routine.duplicated
claudeai.code.routine.edit_viewed
claudeai.code.routine.edited
claudeai.code.routine.enabled
claudeai.code.routine.opened
claudeai.code.routine.run
claudeai.code.routine.run_history.viewed
claudeai.code.routine.run_opened
claudeai.code.routines.viewed
claudeai.code.routines_filter.selected
claudeai.code.scheduled_task.tool_grant.applied
claudeai.code.scheduled_task.tool_grant.shown
claudeai.code.session.deleted
claudeai.code.session.first_text
claudeai.code.session.init_breakdown
claudeai.code.session.ttft
claudeai.code.session.unarchived
claudeai.code.session_action.selected
claudeai.code.session_add_another_repository.selected
claudeai.code.session_artifacts.opened
claudeai.code.session_computer.disconnected
claudeai.code.session_computer.viewed
claudeai.code.session_feedback.id_copied
claudeai.code.session_feedback.submitted
claudeai.code.session_feedback.viewed
claudeai.code.session_filter.selected
claudeai.code.session_group_by.selected
claudeai.code.session_list.opened
claudeai.code.session_list.peeked
claudeai.code.session_list.search_ended
claudeai.code.session_overview.refreshed
claudeai.code.session_overview.search_used
claudeai.code.session_overview.tab_selected
claudeai.code.session_overview.viewed
claudeai.code.session_pill.shown
claudeai.code.session_reattest.deferred
claudeai.code.session_stream.connect_result
claudeai.code.session_stream.connect_stalled
claudeai.code.session_usage_ring.shown
claudeai.code.side_chat.asked
claudeai.code.side_chat.viewed
claudeai.code.slash_command.invoked
claudeai.code.tab_load.result
claudeai.code.tool_payload.markdown_rendered
claudeai.code.tool_payload.prettified
claudeai.code.tool_permission.auto_mode_reason.viewed
claudeai.code.tool_permission.responded
claudeai.code.trusted_device.credential_not_found
claudeai.code.turn.interrupted
claudeai.code.unsaved_work_notice.dismissed
claudeai.code.unsaved_work_notice.shown
claudeai.code.upgrade_required.shown
claudeai.code.upgrade_required.update_clicked
claudeai.code.usage_context_breakdown.expanded
```

## `claudeai.chat`（82）

```
claudeai.chat.access_block.action_tapped
claudeai.chat.access_block.shown
claudeai.chat.activity.viewed
claudeai.chat.add_context.item_selected
claudeai.chat.attachment.confirmed
claudeai.chat.attachment.markup_committed
claudeai.chat.attachment.markup_opened
claudeai.chat.attachment.reordered
claudeai.chat.citation.clicked
claudeai.chat.computer_status_action.tapped
claudeai.chat.connection_notice.ended
claudeai.chat.dictation_camera.opened
claudeai.chat.dictation_camera.photo_taken
claudeai.chat.dictation_camera.video_started
claudeai.chat.files.opened
claudeai.chat.greeting_line.answered
claudeai.chat.greeting_line.shown
claudeai.chat.interrupted_response.shown
claudeai.chat.jump_list.earlier_requested
claudeai.chat.jump_list.item_selected
claudeai.chat.jump_list.shown
claudeai.chat.linked_computer_details.viewed
claudeai.chat.load_failure.shown
claudeai.chat.message_menu.opened
claudeai.chat.message_search.opened
claudeai.chat.message_search.result_selected
claudeai.chat.messages.collapse_toggled
claudeai.chat.model.selected
claudeai.chat.model_change.dismissed
claudeai.chat.model_change.viewed
claudeai.chat.model_notice.dismissed
claudeai.chat.model_notice.shown
claudeai.chat.model_selector_sheet.viewed
claudeai.chat.new_chat.shown
claudeai.chat.next_step_row.clicked
claudeai.chat.next_step_row.shown
claudeai.chat.passage_follow_up.sent
claudeai.chat.passage_follow_up.shown
claudeai.chat.question.answered
claudeai.chat.question.option_preview.expanded
claudeai.chat.question.shown
claudeai.chat.refusal.viewed
claudeai.chat.reply_hold.ended
claudeai.chat.reply_link.clicked
claudeai.chat.safeguards_admin_steps.tapped
claudeai.chat.safeguards_apply_for_verification.tapped
claudeai.chat.safeguards_edit_and_retry.tapped
claudeai.chat.safeguards_learn_more.tapped
claudeai.chat.safeguards_model_switch_setting.tapped
claudeai.chat.safeguards_request_access.tapped
claudeai.chat.safeguards_send_feedback.tapped
claudeai.chat.scroll_jank
claudeai.chat.selection_reply.cancelled
claudeai.chat.selection_reply.offered
claudeai.chat.selection_reply.quote_added
claudeai.chat.selection_reply.quote_edited
claudeai.chat.selection_reply.quote_opened
claudeai.chat.selection_reply.sent
claudeai.chat.selection_reply.tapped
claudeai.chat.send_upload_wait.ended
claudeai.chat.skill.detail_viewed
claudeai.chat.skill.selected
claudeai.chat.skills.viewed
claudeai.chat.source.shared
claudeai.chat.step.action_tapped
claudeai.chat.suggested_answer.clicked
claudeai.chat.suggested_answer.shown
claudeai.chat.thinking.closed
claudeai.chat.thinking.opened
claudeai.chat.thinking.shown
claudeai.chat.timeline_connection.ended
claudeai.chat.timeline_connection.restored
claudeai.chat.tool_access.mode_selected
claudeai.chat.tool_permission.responded
claudeai.chat.tool_permission.shown
claudeai.chat.tool_timeline.closed
claudeai.chat.tool_timeline.viewed
claudeai.chat.voice_offer.clicked
claudeai.chat.voice_offer.due
claudeai.chat.voice_offer.shown
claudeai.chat.workspace_upgrade.completed
claudeai.chat.workspace_upgrade.started
```

## `claudeai.(misc)`（61）

```
claudeai.admin_requests_link.opened
claudeai.annatto.update_failed
claudeai.annatto.viewed
claudeai.app.process_started
claudeai.app.return_settled
claudeai.app_start.launch_settled
claudeai.artifact.comment.summon_handoff_settled
claudeai.artifact_viewer.first_requests
claudeai.card_list.cta_clicked
claudeai.card_list.viewed
claudeai.chart.export.result
claudeai.chat_row.action_chosen
claudeai.chat_row.peeked
claudeai.command.invoked
claudeai.conversation.feedback.sent
claudeai.conversation_search.session_ended
claudeai.email_tracking_link.opened
claudeai.event_queue.stale_batch
claudeai.github_state.fix_clicked
claudeai.github_state.shown
claudeai.go_to.item_selected
claudeai.home.feed_row_opened
claudeai.home_screen_shortcut.requested
claudeai.image_gallery.image.viewed
claudeai.image_gallery.image.zoomed
claudeai.image_search.result.clicked
claudeai.intune.installed_app_handoff.attempted
claudeai.itinerary.day_selected
claudeai.itinerary.viewed
claudeai.link_preview.opened
claudeai.link_preview.viewed
claudeai.list_message_box.shown
claudeai.log_out.load_error_question.answered
claudeai.log_out.load_error_question.shown
claudeai.message_file.offline_copy.shown
claudeai.message_file.preview.opened
claudeai.model_selector.closed
claudeai.model_selector.locked_model_attempted
claudeai.multi_select.select_all_used
claudeai.multi_select.started
claudeai.options_card.option_changed
claudeai.options_card.viewed
claudeai.permission_prompt.held_tap
claudeai.profile.photo.updated
claudeai.profile.photo.viewed
claudeai.quick_action.opened
claudeai.read_aloud.reachability_checked
claudeai.referral.guest_pass.share_tapped
claudeai.referral.guest_pass.viewed
claudeai.sidebar.multi_select.action_run
claudeai.sidebar.multi_select.selected
claudeai.sketch_talk.opened
claudeai.sketch_talk.sent
claudeai.source_card.link_clicked
claudeai.source_card.viewed
claudeai.system_permission_request.result
claudeai.system_search.result_opened
claudeai.tidy_tulip.viewed
claudeai.translations.download.settled
claudeai.webview.navigation_denied
claudeai.widget.placement_detected
```

## `claudeai.voice`（53）

```
claudeai.voice.add_context.viewed
claudeai.voice.attachments.added
claudeai.voice.attachments.viewed
claudeai.voice.audio_interruption.began
claudeai.voice.audio_interruption.ended
claudeai.voice.built_in_mic_preference.changed
claudeai.voice.chat_agent_device_verification.ended
claudeai.voice.chat_agent_setting.changed
claudeai.voice.chat_agent_setting.viewed
claudeai.voice.degraded_notice.shown
claudeai.voice.end_call.tapped
claudeai.voice.entry.shown
claudeai.voice.entry.tapped
claudeai.voice.feedback_reason.dismissed
claudeai.voice.feedback_reason.submitted
claudeai.voice.language_prompt
claudeai.voice.language_suggestion.accepted
claudeai.voice.language_suggestion.dismissed
claudeai.voice.language_suggestion.shown
claudeai.voice.language_suggestion.undone
claudeai.voice.language_suggestion.withheld
claudeai.voice.media_connection.ended
claudeai.voice.mic_permission_prompt.result
claudeai.voice.mic_permission_prompt.shown
claudeai.voice.model_selector.opened
claudeai.voice.stop_work.shown
claudeai.voice.stop_work.tapped
claudeai.voice.text_box.closed
claudeai.voice.text_box.opened
claudeai.voice.text_box.shown
claudeai.voice.training_consent.delete_prompt.dismissed
claudeai.voice.training_consent.delete_prompt.viewed
claudeai.voice.training_consent.delete_recordings.submitted
claudeai.voice.training_consent.delete_row.viewed
claudeai.voice.training_consent.opt_in_prompt.dismissed
claudeai.voice.training_consent.opt_in_prompt.submitted
claudeai.voice.training_consent.opt_in_prompt.viewed
claudeai.voice.training_consent.session_share.dismissed
claudeai.voice.training_consent.session_share.submitted
claudeai.voice.training_consent.session_share.viewed
claudeai.voice.training_consent.settings.changed
claudeai.voice.training_consent.settings.viewed
claudeai.voice.training_consent.share_preference_prompt.dismissed
claudeai.voice.training_consent.share_preference_prompt.submitted
claudeai.voice.training_consent.share_preference_prompt.viewed
claudeai.voice.training_consent.turn_off_prompt.dismissed
claudeai.voice.training_consent.turn_off_prompt.submitted
claudeai.voice.training_consent.turn_off_prompt.viewed
claudeai.voice.typed_message.echoed_late
claudeai.voice.typed_message.not_sent
claudeai.voice.typed_message.submitted
claudeai.voice.written_answer.shown
claudeai.voice.written_answer.toggled
```

## `claudeai.money`（51）

```
claudeai.money.add_widget.viewed
claudeai.money.bank_choice.answered
claudeai.money.bank_choice.ran_out
claudeai.money.bank_choice.shown
claudeai.money.bank_link.left_open_found
claudeai.money.bank_link_offer.shown
claudeai.money.bank_link_offer.tapped
claudeai.money.card.added
claudeai.money.card.control_used
claudeai.money.card.edit_finished
claudeai.money.card.edit_viewed
claudeai.money.card.edited
claudeai.money.card.part_dropped
claudeai.money.card.range_picked
claudeai.money.card.removed
claudeai.money.card.reordered
claudeai.money.chat.started
claudeai.money.chat_widget.loaded
claudeai.money.chat_widget.offered
claudeai.money.chat_widget.shown
claudeai.money.dashboard.cards_seen
claudeai.money.dashboard.listed_at_chat_start
claudeai.money.dashboard.save_failure_shown
claudeai.money.dashboard.save_tried_again
claudeai.money.dashboard.shown
claudeai.money.hide_account.shown
claudeai.money.insights.followed_up
claudeai.money.insights.loaded
claudeai.money.insights.refreshed
claudeai.money.link_button.tapped
claudeai.money.link_page.answered
claudeai.money.link_page.shown
claudeai.money.loaded
claudeai.money.new_chat.started
claudeai.money.notice.shown
claudeai.money.notice.tapped
claudeai.money.recent_chat.tapped
claudeai.money.recent_chats.list_loaded
claudeai.money.row_details.viewed
claudeai.money.row_edit.finished
claudeai.money.row_edit.viewed
claudeai.money.setup.finished
claudeai.money.setup.link_step_message.shown
claudeai.money.setup.sign_in_warning.shown
claudeai.money.setup.sign_in_warning.tapped
claudeai.money.setup.step_shown
claudeai.money.statements.file_read
claudeai.money.statements.offered
claudeai.money.statements.opened
claudeai.money.statements.send_finished
claudeai.money.viewed
```

## `chat.(misc)`（27）

```
chat.answer_send
chat.connector_add
chat.connector_auth
chat.conversation_create
chat.conversation_delete
chat.conversation_open
chat.conversation_search
chat.conversation_update
chat.device_tool_run
chat.feedback_send
chat.file_download
chat.file_preview
chat.file_share
chat.file_upload
chat.incognito_conversation_create
chat.message_send
chat.message_stream_complete
chat.model_switch
chat.notification_open
chat.project_create
chat.project_file_upload
chat.project_share_update
chat.share_receive
chat.share_update
chat.shared_chat_open
chat.turn_stop
chat.workspace_upgrade
```

## `mobile.login`（24）

```
mobile.login.apple.failed
mobile.login.apple.finished
mobile.login.apple.started
mobile.login.authenticated_dropped
mobile.login.email.code_verification_error
mobile.login.email.magic_link_dropped
mobile.login.email.magic_link_send_error
mobile.login.email.magic_link_sent
mobile.login.email.magic_link_success
mobile.login.email.magic_link_verification_error
mobile.login.email.sending_magic_link
mobile.login.email.sso_callback_dropped
mobile.login.email.sso_external_browser_opened
mobile.login.email.sso_initiated
mobile.login.email.sso_success
mobile.login.email.sso_verification_error
mobile.login.email.sso_verifying_callback
mobile.login.email.verifying_code
mobile.login.email.verifying_magic_link
mobile.login.google.error
mobile.login.google.finished
mobile.login.google.started
mobile.login.link.dropped_not_pending
mobile.login.logged_out
```

## `app.(misc)`（21）

```
app.bootstrap
app.launch
app.lifecycle
app.link_open
app.notification_open
app.settings_save
app.state
app.take_control_first_picture
app.take_control_fps_five
app.take_control_fps_fourteen
app.take_control_fps_nine
app.take_control_fps_nineteen
app.take_control_fps_twenty_three
app.take_control_fps_zero
app.take_control_hand_back
app.take_control_input_to_picture
app.take_control_input_unshown
app.take_control_input_without_network
app.take_control_picture_drawn_median
app.take_control_picture_drawn_ninetieth_percentile
app.training_choice_save
```

## `claudeai.artifact_gallery`（19）

```
claudeai.artifact_gallery.artifact.action
claudeai.artifact_gallery.artifact.opened
claudeai.artifact_gallery.empty_state.shown
claudeai.artifact_gallery.filter.selected
claudeai.artifact_gallery.folder.artifact_moved
claudeai.artifact_gallery.folder.artifacts_moved_out
claudeai.artifact_gallery.folder.created
claudeai.artifact_gallery.folder.deleted
claudeai.artifact_gallery.folder.move_shown
claudeai.artifact_gallery.folder.moved
claudeai.artifact_gallery.folder.opened
claudeai.artifact_gallery.folder.pin_changed
claudeai.artifact_gallery.folder.renamed
claudeai.artifact_gallery.layout.changed
claudeai.artifact_gallery.loaded
claudeai.artifact_gallery.new_artifact.chat_started
claudeai.artifact_gallery.new_artifact.type_picked
claudeai.artifact_gallery.search.ended
claudeai.artifact_gallery.sort.changed
```

## `code.(misc)`（19）

```
code.answer_send
code.channel_artifact_open
code.channel_artifact_reveal
code.channel_message_send
code.channel_overview_tab_switch
code.channel_panel_crash
code.channel_stream_open
code.channel_thread_open
code.channel_working_state
code.file_upload
code.github_connect
code.message_reply
code.routine_update
code.session_create
code.session_resume
code.stream_frames
code.tab_load
code.turn_complete
code.turn_stop
```

## `claudeai.cardinal`（16）

```
claudeai.cardinal.break_reminder_set
claudeai.cardinal.chart_metric_changed
claudeai.cardinal.chat_opened
claudeai.cardinal.feedback
claudeai.cardinal.fluency_link_clicked
claudeai.cardinal.goal_checkin_clicked
claudeai.cardinal.goal_checkin_shown
claudeai.cardinal.memory_settings_clicked
claudeai.cardinal.page_viewed
claudeai.cardinal.period_changed
claudeai.cardinal.quiet_hours_updated
claudeai.cardinal.reflect_prompt_clicked
claudeai.cardinal.regenerate_clicked
claudeai.cardinal.result_shown
claudeai.cardinal.section.viewed
claudeai.cardinal.skills_cta_clicked
```

## `mobile.iap`（16）

```
mobile.iap.entitlement.sync_failed
mobile.iap.entitlement.synced
mobile.iap.pro.store_view.dismissed
mobile.iap.pro.store_view.purchase.error
mobile.iap.pro.store_view.purchase.success
mobile.iap.pro.store_view.record_purchase.error
mobile.iap.pro.store_view.record_purchase.success
mobile.iap.pro.store_view.tapped_purchase
mobile.iap.pro.upsell.tapped_button
mobile.iap.tapped_restore_purchases
mobile.iap.usage_credits.purchase.initiated
mobile.iap.usage_credits.purchase.resolved
mobile.iap.usage_credits.store.catalog.dismissed
mobile.iap.usage_credits.store.catalog.viewed
mobile.iap.usage_credits.upsell.shown
mobile.iap.usage_credits.upsell.tapped
```

## `claudeai.mcp`（15）

```
claudeai.mcp.account_kind.picked
claudeai.mcp.account_kind.shown
claudeai.mcp.auth.completed
claudeai.mcp.auth.init
claudeai.mcp.create_server
claudeai.mcp.delete_server
claudeai.mcp.directory_type.picked
claudeai.mcp.institutions.link_opened
claudeai.mcp.institutions.link_sign_in_ended
claudeai.mcp.institutions.link_started
claudeai.mcp.institutions.unlinked
claudeai.mcp.institutions.viewed
claudeai.mcp.suggestion.actioned
claudeai.mcp.suggestion.viewed
claudeai.mcp.tools.refresh.tapped
```

## `claudeai.settings`（14）

```
claudeai.settings.billing.subscription_management.action_tapped
claudeai.settings.billing.subscription_management.shown
claudeai.settings.billing.subscription_management.store_closed
claudeai.settings.billing.subscription_management.store_opened
claudeai.settings.interface_font.changed
claudeai.settings.local_devices.remove.completed
claudeai.settings.local_devices.rename.completed
claudeai.settings.network_egress.allowed_domain.added
claudeai.settings.network_egress.allowed_domain.removed
claudeai.settings.network_egress.template.selected
claudeai.settings.preference.toggled
claudeai.settings.preferred_browser.selected
claudeai.settings.preferred_browser.viewed
claudeai.settings.response_font.changed
```

## `claudeai.cowork`（13）

```
claudeai.cowork.auto_default_notice.acknowledged
claudeai.cowork.auto_default_notice.shown
claudeai.cowork.new_task.pressed
claudeai.cowork.resume_warm.outcome
claudeai.cowork.scheduled_task.deleted
claudeai.cowork.scheduled_task.detail_page_viewed
claudeai.cowork.scheduled_task.disabled
claudeai.cowork.scheduled_task.enabled
claudeai.cowork.scheduled_task.run
claudeai.cowork.scheduled_task.updated
claudeai.cowork.unsupervised_mode.disabled
claudeai.cowork.unsupervised_mode.enabled
claudeai.cowork.unsupervised_mode.picker.viewed
```

## `mobile.push`（13）

```
mobile.push.chat_data_push_received
mobile.push.chat_notification_clicked
mobile.push.chat_notification_upsell_clicked
mobile.push.chat_notification_upsell_shown
mobile.push.code_session_notification_clicked
mobile.push.code_session_permission_action_tapped
mobile.push.dispatch_notification_clicked
mobile.push.notification_displayed
mobile.push.notification_tapped
mobile.push.registration_failure
mobile.push.registration_success
mobile.push.session_reply_action_result
mobile.push.session_reply_action_submitted
```

## `claudeai.account_switcher`（12）

```
claudeai.account_switcher.account_added
claudeai.account_switcher.account_list.viewed
claudeai.account_switcher.account_removed
claudeai.account_switcher.account_switch_failed
claudeai.account_switcher.account_switched
claudeai.account_switcher.add_account_tapped
claudeai.account_switcher.link_switch_offer.tapped
claudeai.account_switcher.link_switch_offer.viewed
claudeai.account_switcher.organization_choice.different_email_tapped
claudeai.account_switcher.organization_choice.viewed
claudeai.account_switcher.organization_chosen
claudeai.account_switcher.viewed
```

## `claudeai.navigation`（11）

```
claudeai.navigation.arrangement.changed
claudeai.navigation.arrangement.viewed
claudeai.navigation.list.viewed
claudeai.navigation.opened
claudeai.navigation.pinned_code_projects.viewed
claudeai.navigation.sidebar.toggled
claudeai.navigation.tab.selected
claudeai.navigation.tab_news.shown
claudeai.navigation.tab_shortcuts.new_selected
claudeai.navigation.tab_shortcuts.opened
claudeai.navigation.two_windows.started
```

## `claudeai.iap`（10）

```
claudeai.iap.app_store_receipt.token_prefetch.resolved
claudeai.iap.held_plan_note.shown
claudeai.iap.held_plan_note.store_opened
claudeai.iap.other_account_notice
claudeai.iap.plan_catalog.empty
claudeai.iap.pro.benefit_row.viewed
claudeai.iap.pro.upsell.shown
claudeai.iap.purchase_check
claudeai.iap.purchase_check.notice_action
claudeai.iap.upgrade_group_check
```

## `mcp_app.(misc)`（10）

```
mcp_app.bridge_event
mcp_app.height_first_updated
mcp_app.initialized
mcp_app.interaction
mcp_app.load_retry_result
mcp_app.prefill_consent
mcp_app.settings_toggled
mcp_app.widget_paint
mcp_app.widget_render
mcp_app.wrapper_page_load
```

## `page.(misc)`（10）

```
page.code_session_open_render
page.code_session_open_time
page.code_session_transition_start_time
page.code_tab_load_time
page.load
page.onboarding_complete
page.paid_conversion
page.projects_load
page.recents_load
page.upgrade_load
```

## `claudeai.usage`（9）

```
claudeai.usage.all_models.opened
claudeai.usage.load.finished
claudeai.usage.refresh.tapped
claudeai.usage.reset.result
claudeai.usage.reset.tapped
claudeai.usage.resets.shown
claudeai.usage.section.shown
claudeai.usage.section.tapped
claudeai.usage.viewed
```

## `cowork.(misc)`（9）

```
cowork.answer_send
cowork.conversation_create
cowork.conversation_open
cowork.file_upload
cowork.message_reply
cowork.message_send
cowork.scheduled_task_update
cowork.tab_load
cowork.turn_complete
```

## `claudeai.memory`（8）

```
claudeai.memory.file.deleted
claudeai.memory.file.edit.completed
claudeai.memory.file.edit.failed
claudeai.memory.file.edit.submitted
claudeai.memory.file.indicator.opened
claudeai.memory.file.indicator.shown
claudeai.memory.file.link.opened
claudeai.memory.files.viewed
```

## `claudeai.message`（8）

```
claudeai.message.first_text
claudeai.message.perceived_ttft
claudeai.message.response_complete
claudeai.message.response_failed
claudeai.message.selection.started
claudeai.message.selection_copied
claudeai.message.sent
claudeai.message.streaming_abandoned
```

## `app.vitals`（7）

```
app.vitals.start.cold.value
app.vitals.start.prewarmed
app.vitals.start.reason
app.vitals.start.screen
app.vitals.start.type
app.vitals.start.value
app.vitals.start.warm.value
```

## `auth.(misc)`（7）

```
auth.account_delete
auth.account_switch
auth.claude.com
auth.hold_review_load
auth.login
auth.phone_code_send
auth.signup
```

## `claudeai.incoming_share`（7）

```
claudeai.incoming_share.chat.settled
claudeai.incoming_share.chooser.code_projects.viewed
claudeai.incoming_share.chooser.code_sessions.viewed
claudeai.incoming_share.chooser.decided
claudeai.incoming_share.chooser.viewed
claudeai.incoming_share.code_project.settled
claudeai.incoming_share.code_session.settled
```

## `claudeai.login`（7）

```
claudeai.login.attestation.resolved
claudeai.login.provider_sso_page.browser_opened
claudeai.login.refusal_remedy.tapped
claudeai.login.refusal_retry.tapped
claudeai.login.second_factor.error
claudeai.login.second_factor.passed
claudeai.login.second_factor.viewed
```

## `voice.(misc)`（7）

```
voice.dictation
voice.read_aloud
voice.session_end
voice.session_start
voice.turn_complete
voice.turn_persisted
voice.turn_responded
```

## `claudeai.quiz`（6）

```
claudeai.quiz.answered
claudeai.quiz.finished
claudeai.quiz.flashcard.revealed
claudeai.quiz.restarted
claudeai.quiz.started
claudeai.quiz.viewed
```

## `claudeai.dictation`（5）

```
claudeai.dictation.auto_send.cancelled
claudeai.dictation.auto_send.scheduled
claudeai.dictation.auto_send.sent
claudeai.dictation.auto_send.sent_early
claudeai.dictation.live_activity.request.resolved
```

## `claudeai.guided_first_chat`（5）

```
claudeai.guided_first_chat.connect_tapped
claudeai.guided_first_chat.connectors_unavailable
claudeai.guided_first_chat.done_tapped
claudeai.guided_first_chat.shown
claudeai.guided_first_chat.start_failed
```

## `claudeai.onboarding`（5）

```
claudeai.onboarding.join_team.answered
claudeai.onboarding.join_team.left
claudeai.onboarding.join_team.requested
claudeai.onboarding.step.completed
claudeai.onboarding.step.viewed
```

## `claudeai.placid_anvil`（5）

```
claudeai.placid_anvil.entry_request.answered
claudeai.placid_anvil.entry_request.filled
claudeai.placid_anvil.entry_request.shown
claudeai.placid_anvil.entry_window.opened
claudeai.placid_anvil.entry_window.send_ended
```

## `claudeai.self_harm_banner`（5）

```
claudeai.self_harm_banner.handoff.completed
claudeai.self_harm_banner.handoff.failed
claudeai.self_harm_banner.number_copy.completed
claudeai.self_harm_banner.number_copy.failed
claudeai.self_harm_banner.safety_plan.tapped
```

## `claudeai.skill`（5）

```
claudeai.skill.proposal.action_tapped
claudeai.skill.proposal.instructions_viewed
claudeai.skill.proposal.viewed
claudeai.skill.suggestion.add_clicked
claudeai.skill.suggestion.viewed
```

## `mobile.(misc)`（5）

```
mobile.chat_list.app_store_review_prompt_shown
mobile.networking.request_failed
mobile.networking.request_success
mobile.required_update.shown
mobile.sentry.event
```

## `claudeai.artifacts`（4）

```
claudeai.artifacts.ready_made_card.opened
claudeai.artifacts.ready_made_card.rated
claudeai.artifacts.ready_made_card.shown
claudeai.artifacts.ready_made_card.summary
```

## `claudeai.perf`（4）

```
claudeai.perf.daily_device_metrics
claudeai.perf.memory_breakdown
claudeai.perf.memory_warning
claudeai.perf.rum_shadow.compared
```

## `claudeai.project`（4）

```
claudeai.project.details.updated
claudeai.project.share.viewed
claudeai.project.upgrade_notice.shown
claudeai.project.visibility.updated
```

## `mobile.app_start`（4）

```
mobile.app_start.bootstrap.no_cookie
mobile.app_start.bootstrap.redirect_to_login
mobile.app_start.bootstrap.valid_cookie
mobile.app_start.launch_completed
```

## `app.start`（3）

```
app.start
app.start.cold
app.start.warm
```

## `billing.(misc)`（3）

```
billing.credits_purchase
billing.plan_upgrade
billing.purchase_record_failure
```

## `claudeai.account`（3）

```
claudeai.account.restricted.appeal_tapped
claudeai.account.restricted.sign_out_tapped
claudeai.account.restricted.viewed
```

## `claudeai.browser_takeover`（3）

```
claudeai.browser_takeover.ended
claudeai.browser_takeover.offered
claudeai.browser_takeover.started
```

## `claudeai.browser_watch`（3）

```
claudeai.browser_watch.closed
claudeai.browser_watch.offered
claudeai.browser_watch.opened
```

## `claudeai.frame_artifact`（3）

```
claudeai.frame_artifact.card.viewed
claudeai.frame_artifact.invitation.action_settled
claudeai.frame_artifact.invitation.shown
```

## `claudeai.maps`（3）

```
claudeai.maps.interacted
claudeai.maps.place_kit.load_ended
claudeai.maps.viewed
```

## `claudeai.projects`（3）

```
claudeai.projects.new_project.kind_switch.shown
claudeai.projects.new_project.kind_switched
claudeai.projects.new_project.tapped
```

## `claudeai.push`（3）

```
claudeai.push.chat_notification_upsell.dismissed
claudeai.push.notification.dismissed
claudeai.push.notification_settings.changed
```

## `claudeai.rate_limit`（3）

```
claudeai.rate_limit.notice.upgrade_shown
claudeai.rate_limit.options.selected
claudeai.rate_limit.options.viewed
```

## `claudeai.recipe`（3）

```
claudeai.recipe.timer.alarm_schedule.result
claudeai.recipe.timer.started
claudeai.recipe.timer.stopped
```

## `claudeai.session_end_notice`（3）

```
claudeai.session_end_notice.dismissed
claudeai.session_end_notice.renew_tapped
claudeai.session_end_notice.shown
```

## `claudeai.skills`（3）

```
claudeai.skills.skill.deleted
claudeai.skills.skill.inline_edit.succeeded
claudeai.skills.skill.save_failed
```

## `claudeai.step_card`（3）

```
claudeai.step_card.started
claudeai.step_card.view_switched
claudeai.step_card.viewed
```

## `claudeai.translation`（3）

```
claudeai.translation.copied
claudeai.translation.played
claudeai.translation.viewed
```

## `mobile.age_signals`（3）

```
mobile.age_signals.check_completed
mobile.age_signals.check_started
mobile.age_signals.user_blocked
```

## `corbel.(misc)`（2）

```
corbel.turn_complete
corbel.turn_responded
```
