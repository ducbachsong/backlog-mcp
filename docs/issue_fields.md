# configs/issue_fields.json

The ticket fields `create_issue`, `update_issues` and `add_comment` can set, one entry for each, named as the tools'
arguments and `clear_fields` spell it. The server reads the file once at startup, into one `IssueField` for each entry,
and `build_issue_fields` turns the tools' arguments into one form body from it.

| Entry | What it means | When it is used |
|---|---|---|
| `form_parameter` | The name Backlog takes the field's value under, from Backlog's "Add Issue" and "Update Issue" API. A name ending in `[]` is sent once for each value. | Every time the field is set or cleared. |
| `metadata_kind` | The metadata kind of `configs/backlog_api_config.json` whose names the value is looked up in, so `'Closed'`, `'clos'` and `'4'` all work. `null` when the value is sent as it is given. | Setting the field; and, for issue type, priority, category and milestone, `get_issues` filters. |
| `has_many_values` | Whether the field takes a comma-separated list of names, sent as a repeated parameter. | Setting or clearing the field. |
| `can_clear` | Whether `clear_fields` may blank the field out. Backlog clears a single-value field with `''` and a list field with `['']`. | `clear_fields`. |

The fields, with the names Backlog shows them under in Japanese:

| Field | Backlog's name |
|---|---|
| `summary` | 件名 |
| `description` | 詳細 |
| `status` | 状態 |
| `assignee` | 担当者 |
| `priority` | 優先度 |
| `issue_type` | 種別 |
| `resolution` | 完了理由 |
| `milestone` | マイルストーン |
| `category` | カテゴリー |
| `version` | 発生バージョン |
| `start_date` | 開始日 |
| `due_date` | 期限日 |
| `estimated_hours` | 予定時間 |
| `actual_hours` | 実績時間 |
| `parent_issue_id` | 親課題 |
