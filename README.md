# Backlog MCP Server

An [MCP](https://modelcontextprotocol.io) server that lets Claude Desktop (or any MCP client) work in
[Backlog](https://backlog.com/): search and change issues, comments, wiki pages, milestones, custom fields,
notifications and files, from a conversation with Claude.

## Goal

Claude should be able to do in one tool call what a person does in one visit to Backlog. So the server:

- sends a whole change to an issue (fields, comment, mention, files) as **one** request, so Backlog's
  課題の変更履歴 gets one entry instead of one for each field;
- takes names where Backlog wants ids ('Closed', 'Tanaka', 'Sprint 3'), and refuses a name that matches more than one
  option instead of guessing;
- works with several Backlog spaces at once, each one a **source** named in `.env`;
- keeps the API key out of everything it answers, and never sends a write twice.

## Overview

![The server, from its start to its stop](docs/0_server_activity_diagram.svg)

[`docs/0_server_activity_diagram.puml`](docs/0_server_activity_diagram.puml) draws the whole server. Each of its
actions has a diagram of its own, numbered the same, and each section below links to the one that draws it.
`make diagrams` renders the SVGs.

## What it does

- **22 tools** for issues, comments, wiki pages, categories, issue types, milestones, custom fields, attachments,
  activity, notifications, watchers and stars. Tools are grouped by subject, with a `kind` or `action` argument, rather
  than one tool for each endpoint, so Claude has less to read.
- **Several spaces**: configure any number of Backlog spaces and pick one by name in each tool call.
- **One request for each change**: `update_issues` and `add_comment` send every field change, the comment and the
  mention in one PATCH.
- **Every ticket field**: 状態 / 担当者 / 優先度 / 種別 / マイルストーン / カテゴリー / 発生バージョン / 開始日 / 期限日 /
  予定時間 / 実績時間 / 完了理由, each set by name or by id ('Closed', 'clos' and '4' all work), and `clear_fields` to
  blank them. A partial name that matches several options (two members called Tanaka) is refused, with the candidates
  listed.
- **Real mentions**: `mention_user_ids` posts a highlighted `@Name` that notifies the user (bell and email), as typing
  `@` in Backlog does. Plain `@Name` text does neither.
- **Files on every write**: `add_comment`, `create_issue`, `update_issues` and `manage_wiki_page` take
  `attachments=[...]`. The files go up with the change, and images are shown in the text, not only in the file list.
- **A file stash**: files read from Backlog, fetched from the web or written by Claude are kept in a folder for this run,
  under short handles (`f1`, `f2`). Copying a comment with its screenshots to another ticket, even in another space,
  never passes the image through the conversation.
- **Batch mode on every tool**: every tool but `get_sources` takes `items=[{...}, {...}]`, one set of arguments for each
  call, and answers for all of them at once. See [Batch mode](#batch-mode).
- **Several keys at once**: `get_issue`, `get_comments`, `update_issues` and `delete_issue` take up to 50 keys and work
  on them in parallel. Duplicates are dropped, and a longer list is refused rather than cut short.
- **Safe retries**: a request refused by the rate limit (HTTP 429) is sent again after a wait. After a timeout or a
  dropped connection only reads are sent again, so a slow write never posts the same comment twice.
- **Typed arguments**: `action`, `kind`, `relation`, `scope` and `order` list their values in the tool's schema, so a
  typo is refused at once.
- Every tool that creates, changes or deletes says in its description that the client should confirm with the user
  first.

## Structure

```
server.py               starts the server; Claude Desktop configs start it by this path
Makefile                runs each step: test, run, diagrams, chm, clean
configs/                facts about Backlog and the server's own settings, as JSON
  backlog_api_config.json   the API's URL parts, page size, fixed ids and the metadata endpoints
  issue_fields.json         the ticket fields, the form parameter each is sent as, which ones can be cleared
  server_config.json        retries, timeouts, worker counts, how much text a listing keeps, file limits
  file_type_config.json     which MIME types are shown as images and as text
docs/                   the diagrams, the documents for configs/, and the help file
  *.puml, *.svg             the activity diagrams, and the SVG each renders to
  *.md                      one document for each file in configs/, explaining each entry
  chm/                      the help file's project; make chm compiles it to docs/backlog_mcp.chm
tests/                  the checks make test runs (standard library only, no network)
src/                    the server: a Python package, whose import registers every tool
  version.py            the server's version, set in this one place
  config_files.py       finds and reads the files in configs/
  config.py             the settings from .env and configs/, read once at start
  json_names.py         the JSON keys and fixed values the server reads and writes
  structures/           the things the server holds: Error, Source, StashEntry, IssueFilter and the rest
  api/                  the HTTP layer to Backlog
    endpoints.py          Backlog's endpoints
    secrets.py            scrubs API keys out of errors (read this first)
    sources.py            finds a source by name
    http.py               sends every request to Backlog
    metadata.py           the project's lists, cached, and finding an id by name
    json_trimming.py      trims Backlog's JSON for listings
    issue_pages.py        reads issues and comments a page at a time
    parallel.py           runs one job for each key at once
  stash.py              the folder that holds files between tool calls
  issue_keys.py         checks issue keys
  issue_fields.py       turns ticket field values into Backlog's form; mentions
  attachment_upload.py    checks and uploads the files a write attaches
  batch.py              batch mode: the `items` argument every tool gets
  app.py                the FastMCP server and main
  tools/                the 22 tools, one module for each subject
    metadata.py           get_sources, get_project_metadata
    issues.py             get_issues, get_issue, get_related_issues, create_issue, update_issues, delete_issue
    comments.py           get_comments, add_comment, manage_comment
    attachments.py        get_attachments
    files.py              manage_files
    project_settings.py   manage_project_setting
    wiki.py               get_wikis, manage_wiki_page
    activity.py           get_activities, get_recently_viewed, get_notifications, mark_notifications_read
    social.py             manage_watchers, add_star
```

Each module imports only the ones before it: `version`, `config_files`, `json_names` → `structures/` → `config` →
`api/`, `stash` → `issue_keys`, `issue_fields`, `attachment_upload` → `batch` → `app` → `tools/`. Importing
`src` registers every tool, because each tool module puts its tools on the server with `@mcp.tool()` when it is
imported.

Facts about Backlog and the server's settings live in `configs/`, not in the code; each file has a document in `docs/`
that explains its entries. Every function has a page in the help file, `docs/backlog_mcp.chm`.

**Adding a tool:** put it in the `tools/` module for its subject (or add a module and import it in
`tools/__init__.py`), under `@mcp.tool()` and `@batch_in_parallel` (reads) or `@batch_in_order` (writes). Reach
Backlog through `api.get`, `api.post`, `api.patch` and `api.delete`, never `requests` itself: that path keeps the API
key out of errors.

## Flow

The server runs in six actions ([level 0](docs/0_server_activity_diagram.puml)):

1. **Start the server** ([diagram 1](docs/1_start_server_activity_diagram.puml)): read `.env` and `configs/`,
   find the sources, register the tools, delete stash folders that old runs left, and serve on stdio.
2. **Read issues and comments** ([diagram 2](docs/2_read_issues_activity_diagram.puml)): `get_issues`, `get_issue`,
   `get_related_issues` and `get_comments`.
3. **Update issues** ([diagram 3](docs/3_update_issues_activity_diagram.puml)): `create_issue`, `update_issues`,
   `delete_issue`, `add_comment` and `manage_comment`.
4. **Move files** ([diagram 4](docs/4_move_files_activity_diagram.puml)): `get_attachments`, `manage_files`, and the
   files every write attaches.
5. **Read and change the project** ([diagram 5](docs/5_manage_project_activity_diagram.puml)): metadata, project
   settings, wiki pages, activity, notifications, watchers and stars.
6. **Delete this run's stash folder**, when the client disconnects.

Two parts run from every action, so each is drawn once, in a frame of its own one level down from the whole server:

- **Batch mode** ([diagram 0.1](docs/0_1_batch_mode_activity_diagram.puml)) wraps every tool but `get_sources`: it checks the
  arguments, runs the `items`, and turns every error into the answer `{'error': message}`.
- **The HTTP request** ([diagram 0.2](docs/0_2_http_request_activity_diagram.puml)) carries every request to Backlog: it adds
  the API key, sends again only when that cannot act twice, and scrubs the key from every error.

## Setup

### 1. Install the dependencies

```bash
uv sync
# or
pip install -e .
```

Requires Python 3.11 or later.

### 2. Configure your Backlog spaces

Copy `.env.example` to `.env` and fill in your spaces. Each space needs three variables with the same `<NAME>` at the
end:

```
BACKLOG_API_KEY_<NAME>=...
BACKLOG_HOST_<NAME>=...
PROJECT_KEY_<NAME>=...
```

`<NAME>` in lower case is the source's name, the `source` argument of every tool. Add as many spaces as you need, each
with its own `<NAME>`. `DEFAULT_SOURCE=<name>` picks the source used when a tool is given none; without it, the first
source is used.

Get your API key from Backlog under **Personal Settings → API**.

Optional file settings (their defaults are in [`configs/server_config.json`](docs/server_config.md)):

| Variable | Default | Meaning |
|---|---|---|
| `BACKLOG_MCP_UPLOAD_DIRS` | your Downloads and Desktop | Folders local files may be attached from, separated by `;` on Windows (`:` elsewhere). The stash folder is always allowed. |
| `BACKLOG_MCP_TEMP_DIR` | `<system temp>/backlog-mcp` | Where the stash folders go. |
| `BACKLOG_MCP_MAX_FILE_MB` | `50` | The largest file that can be stashed or uploaded. |
| `BACKLOG_MCP_STASH_MAX_MB` | `500` | The most the stash may hold. |

### 3. Register the server with Claude Desktop

Copy [`claude_desktop_config.example.json`](claude_desktop_config.example.json) to your Claude Desktop config's place,
fill in the real `command` and `args` paths and your credentials, and merge it into your `mcpServers` block if you
already have other servers:

```json
{
  "mcpServers": {
    "backlog": {
      "command": "/path/to/backlog-mcp/.venv/Scripts/python.exe",
      "args": ["/path/to/backlog-mcp/server.py"],
      "env": {
        "BACKLOG_API_KEY_SPACE1": "your_api_key_here",
        "BACKLOG_HOST_SPACE1": "your-space.backlog.com",
        "PROJECT_KEY_SPACE1": "YOUR_PROJECT_KEY"
      }
    }
  }
}
```

Your filled-in `claude_desktop_config.json` holds live credentials: keep it out of version control (`.gitignore`
already lists it).

### 4. Install the tools for the documents (optional)

Only `make diagrams` and `make chm` need these:

- [Java](https://adoptium.net/) and [PlantUML](https://plantuml.com/download), with `plantuml` on the `PATH`.
- Microsoft HTML Help Workshop (`hhc.exe`), or `chmcmd` from Free Pascal: `make chm HHC=chmcmd`.
- GNU make, to run the `Makefile` (on Windows, from Git Bash).

On Windows, winget installs all but PlantUML, which is one file, `plantuml.jar`, from PlantUML's releases on GitHub:

```
winget install EclipseAdoptium.Temurin.21.JRE
winget install FreePascal.FreePascalCompiler
winget install ezwinports.make
make diagrams PLANTUML="java -jar <folder>/plantuml.jar"
make chm HHC=C:/FPC/3.2.2/bin/i386-win32/chmcmd.exe
```

## Running each step

The `Makefile` runs each step from the repository's root:

| Command | What it does |
|---|---|
| `make test` | Runs the unit tests: `python -m unittest discover -s tests -t .` |
| `make run` | Starts the server on stdio, as Claude Desktop starts it. |
| `make diagrams` | Renders each `docs/*.puml` to the SVG beside it. |
| `make chm` | Compiles `docs/chm/` into the help file `docs/backlog_mcp.chm`. |
| `make clean` | Deletes Python's caches. |

`make` uses `.venv`'s Python; name another with `make test PYTHON=python3`. After you change the server, restart
Claude Desktop so it starts the new code.

## Tools

### Batch mode

Drawn in [diagram 0.1](docs/0_1_batch_mode_activity_diagram.puml).

Every tool but `get_sources` takes an optional `items` argument: a list of up to 50 objects, each holding that tool's
own arguments for one call. Arguments given at the top level are shared by every item.

```
add_comment(items=[{'issue_key': 'A-1', 'content': 'Fixed in v2'},
                   {'issue_key': 'A-7', 'content': 'Duplicate of A-1'}])

update_issues(status='Closed', items=[{'issue_keys': ['A-1'], 'resolution': 'Fixed'},
                                      {'issue_keys': ['A-7'], 'resolution': 'Duplicate'}])

get_issues(count_only=True, items=[{'status': 'open'}, {'status': 'in_progress'},
                                   {'status': 'closed'}])
```

A batch answers `{'total', 'failed', 'results': [...]}`, one result for each item, in the items' order. Each result
looks exactly like the answer to a single call. An item that fails becomes `{'error': ...}` in its place and does not
stop the others. Tools that read run their items at once. Tools that write run them one after another, so comments
land in the order given. Images from `get_attachments` and `manage_files(action='view')` are sent as image blocks after
the JSON, and each one's place says `{'image': n}`.

### Sources and metadata

Drawn in [diagram 5](docs/5_manage_project_activity_diagram.puml).

- `get_sources`: the configured sources and the server's version.
- `get_project_metadata`: every lookup list in one call: `project`, `statuses`, `users`, `issue_types`, `categories`,
  `milestones`, `versions`, `priorities`, `resolutions`, `custom_fields`, and the space's `projects` and `myself`. Each
  list is read once a run, so `kinds='all'` is cheap.

### Issues

Drawn in [diagram 2](docs/2_read_issues_activity_diagram.puml) (reading) and
[diagram 3](docs/3_update_issues_activity_diagram.puml) (writing).

- `get_issues`: search and filter; `count_only=True` answers only the count. `status` takes `open`, `in_progress`,
  `resolved`, `closed` or `all` (any case, comma-separated); an unknown status is an error, never a filter quietly
  dropped.
- `get_issue`: one or many keys, read in parallel; `full=False` for trimmed records.
- `get_related_issues`: the parent, the sub-tasks, or both.
- `get_recently_viewed`: the issues or wiki pages viewed last.
- `create_issue`: create an issue with every field set at once. Without `priority` the issue gets Normal (中), whatever
  language the space uses.
- `update_issues`: **the write tool.** One or many keys; sets any of 状態 / 担当者 / 優先度 / 種別 / 完了理由 /
  マイルストーン / カテゴリー / 発生バージョン / 開始日 / 期限日 / 予定時間 / 実績時間, and `summary`, `description`,
  `parent_issue_id`, a `comment`, `mention_user_ids` and `clear_fields`, in one request for each issue. Arguments left
  at their default are not touched; for 予定時間 and 実績時間 that default is `null`, so `0` is a real value.
- `delete_issue`: one or many keys.

### Comments

Drawn in [diagram 2](docs/2_read_issues_activity_diagram.puml) (reading) and
[diagram 3](docs/3_update_issues_activity_diagram.puml) (writing).

- `get_comments`: one or many issues; `last_n=0` for every comment, `last_n=N` for the newest N, trimmed.
- `add_comment`: a comment, a mention, field changes and files, in one request.
- `manage_comment`: `action='update'` or `'delete'`.

### Attachments and files

Drawn in [diagram 4](docs/4_move_files_activity_diagram.puml).

- `get_attachments`: lists an issue's or wiki page's files (or one comment's, with `comment_id`); `attachment_id` shows
  one file. `save=True` downloads them into the stash and answers with handles.
- `manage_files`: the stash: `list`, `add` (from a local `path` in an upload folder, a public `url`, `text` Claude
  wrote, or `data_base64`), `view`, `remove`, `clear`, and `list_dir` to find what the user just saved to Downloads or
  Desktop.

`get_comments` marks every comment that attached files with `attachments: [{id, name}]`.

**Copying a comment with its images to another ticket:**

```
get_comments(['A-1'])                                  → comment 123 has [bug.png]
get_attachments('A-1', comment_id=123, save=True)      → handle 'f1'
add_comment('B-5', content=<copied text>, attachments=['f1'])
```

Files keep their names, so `![image][bug.png]` in the copied text still shows the image. Pass another `source` in the
last call to copy across spaces.

**Limits:** images pasted into the Claude Desktop chat cannot be attached, because the client never hands their bytes
to tools. Save the image to Downloads or Desktop and ask Claude to attach it from there. The stash is deleted when the
server stops; attach anything you want to keep to a ticket or wiki page first.

### Project settings

Drawn in [diagram 5](docs/5_manage_project_activity_diagram.puml).

- `manage_project_setting`: `kind` of `category`, `issue_type`, `milestone` or `custom_field`, and `action` of `add`,
  `update` or `delete`. Forgets the cached lists when it succeeds.

### Wiki

Drawn in [diagram 5](docs/5_manage_project_activity_diagram.puml).

- `get_wikis`: list, read one page (`wiki_id`), or `count_only`.
- `manage_wiki_page`: `action='create'`, `'update'` or `'delete'`.

### Activity and notifications

Drawn in [diagram 5](docs/5_manage_project_activity_diagram.puml).

- `get_activities`: `scope='project'` or `'space'`.
- `get_notifications`: list, or `count_only`.
- `mark_notifications_read`: one notification, or all of them when `notification_id=0`.

### Watchers and stars

Drawn in [diagram 5](docs/5_manage_project_activity_diagram.puml).

- `manage_watchers`: `action='list'`, `'add'` or `'delete'`.
- `add_star`: star an issue, a comment or a wiki page.

## Security

Drawn in [diagram 0.2](docs/0_2_http_request_activity_diagram.puml).

Backlog takes the API key as an `?apiKey=` query parameter, so the key is part of every request's URL, and `requests`
puts the whole URL in its error messages. Those messages reach the MCP client. `api/secrets.py` scrubs the key out of
every error that leaves the HTTP layer. If you add code that talks to Backlog outside `api/http.py`, scrub its errors
too.

Ticket text can steer the model, so the file tools are fenced in: local files can only be read from
`BACKLOG_MCP_UPLOAD_DIRS` and the stash (paths are resolved first, so `..` and symlinks cannot escape), and
`manage_files` only fetches public `http(s)` URLs; loopback, private and link-local addresses are refused at every
redirect.

Issue keys are checked against the `PROJECT-123` shape before they go into a request's path, and the HTTP layer refuses
any endpoint with `..`, `?` or `#`, so a crafted key cannot send a call (a DELETE, say) to another endpoint.

## Versioning

The version is set in one place, `src/version.py`. `pyproject.toml` reads it from there, the server reports it
to MCP clients when they connect (`serverInfo.version`), and `get_sources` answers it as `server_version`. Raise it
there for each release, then restart Claude Desktop.

## License

No license given: all rights reserved.
