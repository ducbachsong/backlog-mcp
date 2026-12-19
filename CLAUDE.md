# How code is written here

These rules apply to every file. A file that has not been rewritten to them yet keeps its earlier style, and stays
consistent with itself, until it is.

## Rules we follow

- Python: PEP 8 and PEP 257. Where this file says something else, this file wins.
- Folder layout: by role, as the Pitchfork layout does.
- Flow diagrams: UML 2.5 activity diagrams in PlantUML, numbered by level as IDEF0 and data flow diagrams are.
- Function and program reference: a Windows Compiled HTML Help file (CHM), laid out as Sandcastle builds HTML Help
  projects, with the sections of a Unix man page.
- Commits: git's own guidance (SubmittingPatches), the Linux kernel's submitting-patches, and the seven rules of How to
  Write a Git Commit Message (cbea.ms/git-commit).
- Names: the word the field already uses. A **tool** is what MCP calls a function the client can call; a **source** is
  one Backlog space configured in `.env`.

## Layout

- The repository's root holds folders by role:
  - `src/` the server, a Python package imported as `src`. `api/` holds the HTTP layer to Backlog, `tools/` the MCP
    tools and `structures/` the
    structures.
  - `tests/` the checks `make test` runs.
  - `configs/` the JSON files that hold facts about Backlog and the server's own settings.
  - `docs/` the diagrams, the documents that explain the JSON files, and the help file with its sources.
  - `server.py` stays at the root, because Claude Desktop configs start the server by that path.
- The server runs from the repository (`server.py`, or an editable install), so code finds `configs/` from the
  repository's root.
- No folder is named for a vague kind (`helpers/`, `utils/`, `lib/`, `misc/`).
- A name is spelled one way everywhere: in files, code, JSON keys and documents (`filename`, never `file_name`).
- Do not make a file for something a function in the existing flow can do. A module that only one other module
  imports is folded into that module, in a section of its own, and deleted.
- Code is written once. Tools that differ only in their endpoint or their defaults share one function.
- A lookup several modules need belongs in the module that owns the data (`find_source(source_name)` in
  `api/sources.py`).
- `.gitignore` lists only what this project writes, anchored at the root where it can be (`/.venv/`).

## Facts live in data, not in code

- Facts about Backlog (the ticket fields, the form parameter each is sent as, which ones can be cleared, the metadata
  kinds and their endpoints, the fixed status and priority ids) live in JSON files under `configs/`, each fact in one
  file. Code reads them from there and never writes the same fact again.
- The server's own settings (retries, timeouts, worker counts, how much text a listing keeps) live in `configs/` too.
  Settings that differ per machine (API keys, hosts, upload folders, size limits) come from `.env`, as `config.py`
  reads them, with their defaults in `configs/`.
- A config holds each value exactly as the code takes it (`"normal_priority_id": 3`, not a name to look up).
- Every entry a JSON file defines is used. One that is never used is deleted.
- A JSON file whose entries need explaining has a document in `docs/` that explains each entry: what it means, where
  its value comes from, when it is used. A change to an entry changes the document in the same commit.
- A failure is data, not an error: in batch mode, or for one key among several, a failed item gives
  `{'error': message}` in its place and the others go on.

## Code

- Order inside a module: the constants, then the module's main functions (in a tool module, its tools), then the
  helpers they call, in the order they are first called. Values worked out when the module is imported (the settings
  read at start, the server object) come last, under the heading `Values worked out at import`.
- No path, endpoint, JSON key, JSON value or name written as a literal inside a function body: each is a constant at the
  top of the module (`ISSUES_ENDPOINT`, `ISSUE_KEY_KEY`, `MARKDOWN_TEXT`). JSON keys end in `_KEY` and JSON values in
  `_TEXT`. Format strings for messages stay where they are used.
- A value that could change (Backlog's API version, the page size) is a constant of its own, never buried in a longer
  string, and a function builds the URL from it.
- A file path is a parameter with a default (`path=DEFAULT_ISSUE_FIELDS_PATH`): callers pass a path only to read
  another file.
- Fill a structure field by field with its setters and named variables. No unpacking (`key, value = pair`,
  `for name, source in sources.items()`): read each part into a variable with its own name.
- Return several values as a structure, never a tuple.
- No `bool` parameter that switches a function between two jobs: write two functions. A tool's arguments are its
  public interface and stay as they are (`count_only`), but inside the tool each job is a function of its own.
- A short statement stays on one line: do not break it in two only to stay under a line length. A function's
  parameters are always on one line, however long.
- No call inside another call: not as an argument (`api.get(source, make_url(...))`), not in a loop's header, not
  chained (`str(value).strip()`). Read each result into a named variable first.
- Keep deciding and answering apart: a function that works something out returns a structure, and the tool turns it
  into the dict it answers with.
- Keep functions short; one function does one thing.
- Write the way that reads most simply, even when another way is shorter.
- Use what the project already has (`api.get`, the stash) before writing something new beside it.
- When code is deleted, everything that only it used goes with it in the same change: helpers, structures, imports,
  parameters, config entries and the comments that describe them.

## Structures

- The things the server holds and works with are structures: a source's settings, a stashed file, the issue search
  filter, a comment with its mentions. Backlog's own JSON that the server only passes on or trims stays a dict, in a
  variable whose name ends in `_json` (`issue_json`).
- Each structure is a class in `src/structures/`, one file each, the file named for the class in lower case
  (`IssueFilter` in `structures/issue_filter.py`). Its name is singular.
- A structure has private fields with a leading underscore, each with a `#` comment beside it saying what it holds;
  then a `get_`/`set_` pair for each field, with no comment; then its other methods, each with its docstring. A list
  that grows one item at a time also gets an `add_` method. Code uses only these, never a field.
- No nested classes. A kind of a structure inherits from it.
- Every enum sits in `structures/enums.py`, with lower-case members. A tool argument with fixed values stays a
  `Literal`, which is how FastMCP lists the values in the tool's schema.

## Errors

- Report errors by raising the project's one exception, `Error` in `structures/error.py`. No `ValueError` or
  `RuntimeError` beside it.
- Every message is a general constant in `structures/error.py` (`NOT_FOUND`, `UNKNOWN_VALUE`). What is particular to
  this case (a key, a path, a value) is passed as details after it: `Error(NOT_FOUND, handle)` reads
  `not found: f3`. A message may say how to recover, because Claude reads it.
- Errors are turned into `{'error': message}` in one place, where a tool's answer is made. Every error leaves the
  server with its API key scrubbed.

## Names

- The tools' names and their arguments are the server's public interface. They do not change unless the user asks.
- Name a value by what it holds, in whole words: `issue_key`, `source_config`, `response`, `error`, never `k`, `cfg`,
  `r` or `e`. No type labels (`_list`, `_dict`, `_map`).
- A name says whether it holds one thing or many: a list's name ends in `s` (`issue_keys`).
- A variable that holds a structure carries the structure's whole name, with what is particular to it around it
  (`issue_filter` for `IssueFilter`, `saved_stash_entry` for `StashEntry`).
- A function's name starts with a verb that says what it does (`make_url`, not `_url`).
- Put the unit in the name when there is one (`timeout_seconds`, `max_file_megabytes`).
- Booleans read as a question (`is_last_attempt`, `has_files`).
- No prefix that names who uses the code (`backlog_`) inside the package. The `.env` names stay as they are, because
  users already have them in their files.
- Ask before renaming anything the user has not named, with two or three short candidates.

## Comments

- A module's docstring starts with its file name and what it is for (`"""stash.py: the folder that holds files
  between tool calls."""`), then a short paragraph on what it holds.
- A function's or class's docstring says what it does in one or two sentences. How it works goes in `#` comments next
  to the code.
- The 22 tools keep their full docstrings, with Args and Returns: FastMCP sends a tool's docstring to Claude as the
  tool's manual, so it must say every argument and every answer.
- Each constant has a comment saying what it holds.
- A module cut into parts marks each part with a heading: the title, in sentence case, between two lines of
  `#===---...---===#`, each 80 characters long. No other kind of heading or separator (`# ── Local paths ──`).
- Explain why, not what. Say only what stays true. No examples in comments, except in a tool's docstring.
- Comments wrap at 120 columns.

## Documents

- The README says the server's goal, its structure, its flow, how to set it up and how to run each step. It shows the
  overview diagram and links each section to the diagram that draws it. A change to what it describes changes it in
  the same commit.
- Plain words. No words that sound machine-written ("delve", "leverage", "seamless", "robust", "crucial").

## Diagrams

- Each main flow has a UML 2.5 activity diagram in `docs/`, written in PlantUML, with the SVG it renders beside it
  under the same name. The whole server is level 0 (`0_server_activity_diagram.puml`). Each action on it carries a
  number, and the diagram that draws that action starts with the same number (`3_update_issues_activity_diagram.puml`
  draws action 3). The number is also the first word of the diagram's title.
- A part of a flow that runs from several places (batch mode, the HTTP request) is drawn once in a frame of its own,
  and each action that runs it says so in a note. One that runs from every action of the whole server is a diagram one
  level down from level 0 (`0_1_batch_mode_activity_diagram.puml`).
- `start` and `stop` mark where a run begins and ends. Each action is named in plain words, with the function that does
  it on a second line in monospace. A decision has a guard in square brackets on each way out. Steps that run at the
  same time are a fork and a join. The files and endpoints a step reads or writes go in a note beside it.
- A diagram's file starts with a `'` comment that says what it draws and the command that renders it
  (`plantuml -tsvg docs/<name>.puml`).
- A change to a flow changes its diagram, and its SVG, in the same commit.

## Help file

- Every function and the program (`server.py`) has a page in `docs/backlog_mcp.chm`. Getters and setters have none.
- Its project is in `docs/chm/`: `backlog_mcp.hhp` (every page), `backlog_mcp.hhc` (the folders, files and functions as
  the repository lays them out) and `backlog_mcp.hhk` (every function by its name) at its root; the pages in `html/`,
  written by hand; the stylesheet in `styles/`.
- In `html/`: `index.htm` and `programs.htm`; `functions/` one page per function, named for it (`apply_mentions.htm`,
  a method as `StashEntry.make_answer.htm`, a name two modules share with its module first, as `http.get.htm`);
  `programs/` one page per program; `files/` the repository's folders, an `index.htm` in each and one page per source
  file (`files/src/stash.py.htm`). The tests have no function pages; their files' pages list their checks.
- A function's page has its name, what it does in a few words and its file; Synopsis (the import it needs and its
  `def` line); Description, with a table of its parameters; Return value; Errors; See also (what it calls, what calls
  it).
- `make chm` compiles the help file into `docs/`, and the compiled file is committed with its pages.
- A change to a function changes its page, the contents and the index in the same commit, and the help file is
  compiled again.

## Makefile

- The `Makefile` runs every step (`test`, `run`, `diagrams`, `chm`, `clean`), with a head comment listing each target
  and what it does.

## Commits

- Commit only when the user asks. No `Co-Authored-By` line.
- One commit holds one change that can be judged on its own, and the tests pass after each one. Before committing a
  large change, show the list of commits with their subjects.
- The subject sums up the change in 50 characters or fewer, capitalized, in the imperative mood, with no full stop and
  no type prefix (`Read the ticket fields from configs`, not `feat: read fields.`). Older commits here use prefixes;
  new ones do not.
- The body, wrapped at 72 columns, says what changed and why: the problem it solves and why the result is better. It
  never says which rules the change follows.
- A change to code, its diagram, its help page, its JSON document and the README go in the same commit.
