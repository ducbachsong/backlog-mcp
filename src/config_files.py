"""config_files.py: where the JSON files in configs/ are, and how they are read.

The server runs from the repository, so configs/ is found at the repository's root, beside src/.
"""

import json
import os

# The folder of JSON files, under the repository's root.
CONFIGS_FOLDER_NAME = "configs"
# The facts about Backlog's API.
BACKLOG_API_CONFIG_FILENAME = "backlog_api_config.json"
# The ticket fields the tools can set.
ISSUE_FIELDS_FILENAME = "issue_fields.json"
# The server's own settings.
SERVER_CONFIG_FILENAME = "server_config.json"
# The file types the server tells apart.
FILE_TYPE_CONFIG_FILENAME = "file_type_config.json"
# The encoding every file in configs/ is written in.
CONFIG_ENCODING = "utf-8"


def read_config_json(path: str) -> dict:
    """Returns the JSON object a file in configs/ holds."""
    with open(path, encoding=CONFIG_ENCODING) as config_file:
        config_json = json.load(config_file)
    return config_json


#===------------------------------------------------------------------------===#
# Paths worked out at import
#===------------------------------------------------------------------------===#

_THIS_FILE = os.path.abspath(__file__)
_PACKAGE_FOLDER = os.path.dirname(_THIS_FILE)
# The repository's root, which holds src/ and configs/.
REPOSITORY_FOLDER = os.path.dirname(_PACKAGE_FOLDER)
# The folder of JSON files.
CONFIGS_FOLDER = os.path.join(REPOSITORY_FOLDER, CONFIGS_FOLDER_NAME)
# The paths the readers take when no other path is given.
DEFAULT_BACKLOG_API_CONFIG_PATH = os.path.join(CONFIGS_FOLDER, BACKLOG_API_CONFIG_FILENAME)
DEFAULT_ISSUE_FIELDS_PATH = os.path.join(CONFIGS_FOLDER, ISSUE_FIELDS_FILENAME)
DEFAULT_SERVER_CONFIG_PATH = os.path.join(CONFIGS_FOLDER, SERVER_CONFIG_FILENAME)
DEFAULT_FILE_TYPE_CONFIG_PATH = os.path.join(CONFIGS_FOLDER, FILE_TYPE_CONFIG_FILENAME)
