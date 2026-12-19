# Makefile: runs each step of working on the Backlog MCP server, from the repository's root.
#
#   make test      runs the unit tests
#   make run       starts the server on stdio, as Claude Desktop starts it
#   make diagrams  renders each PlantUML diagram in docs/ to the SVG beside it (needs Java and PlantUML)
#   make chm       compiles docs/chm/ into the help file docs/backlog_mcp.chm (needs hhc.exe or chmcmd)
#   make clean     deletes Python's caches
#
# Each tool can be named on the command line, as in: make chm HHC=chmcmd

# The virtual environment's Python, which lays out its folders by platform.
ifeq ($(OS),Windows_NT)
PYTHON ?= .venv/Scripts/python.exe
else
PYTHON ?= .venv/bin/python
endif
# The PlantUML command, which renders the diagrams.
PLANTUML ?= plantuml
# The HTML Help compiler: hhc.exe from Microsoft HTML Help Workshop, or chmcmd from Free Pascal.
HHC ?= hhc
# The help file's project folder, its project file, and the help file it compiles to.
CHM_FOLDER = docs/chm
CHM_PROJECT = backlog_mcp.hhp
CHM_FILE = docs/backlog_mcp.chm

.PHONY: test run diagrams chm clean

test:
	$(PYTHON) -m unittest discover -s tests -t .

run:
	$(PYTHON) server.py

diagrams:
	$(PLANTUML) -tsvg docs/*.puml

# hhc.exe exits with 1 when it succeeds, so the recipe checks the help file instead of the exit code. chmcmd reads the
# project's paths from the folder it starts in, so both compilers start in the project's folder.
chm:
	rm -f $(CHM_FILE)
	-cd $(CHM_FOLDER) && $(HHC) $(CHM_PROJECT)
	test -f $(CHM_FILE)

clean:
	find . -path ./.venv -prune -o -name __pycache__ -type d -prune -exec rm -rf {} +
