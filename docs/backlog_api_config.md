# configs/backlog_api_config.json

The facts about Backlog's API that hold in every space. They come from Backlog's API documentation
(developer.nulab.com/docs/backlog), not from a choice made here, so change one only when Backlog changes. The server
reads the file once at startup, into `BacklogApiConfig`.

| Entry | What it means | When it is used |
|---|---|---|
| `url_scheme` | The scheme of every request URL. | Building a source's base URL. |
| `api_folder` | The folder the API sits under on a space's host. | Building a source's base URL. |
| `api_version` | The version of the API the server speaks. | Building a source's base URL, which reads `https://<host>/api/v2`. |
| `page_size` | The most rows a list endpoint returns at once, and the largest `count` it accepts. | Paging through issues, comments and sub-tasks, and capping every `count` and `limit` a tool takes. |
| `status_ids` | The ids of the four statuses every project has, by the names `get_issues` takes in `status`. | Turning `status='open,closed'` into status ids. Custom statuses are found by name through `get_project_metadata` instead. |
| `normal_priority_id` | The id of the Normal (中) priority. Priority ids are the same in every space; only their names follow the API user's language. | `create_issue`, when no priority is given. |
| `default_issue_type_color` | The colour a new issue type gets, one of the ten Backlog allows. | `manage_project_setting` adding an issue type without a colour. |
| `metadata_endpoints` | Each metadata kind, and the endpoint that lists it. `{project_key}` stands for the source's project key. The order is the order `kinds='all'` returns them in. | `get_project_metadata`, and looking up a ticket field's name to find its id. |
