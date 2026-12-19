"""file_type_config.py: the file types the server tells apart, from configs/file_type_config.json."""

from ..config_files import DEFAULT_FILE_TYPE_CONFIG_PATH, read_config_json

DEFAULT_MIME_TYPE_KEY = "default_mime_type"  # the type of a file whose type is not known
MIME_TYPES_BY_EXTENSION_KEY = "mime_types_by_extension"  # the types the operating system may not know
IMAGE_MIME_TYPES_KEY = "image_mime_types"  # the types shown as images
TEXT_MIME_PREFIXES_KEY = "text_mime_prefixes"  # the starts of the types shown as text


class FileTypeConfig:
    """The file types the server tells apart: which are images, which are text, and what an unknown file is."""

    def __init__(self) -> None:
        """Makes an empty config, which read_file_type_config fills with the setters."""
        self._default_mime_type = ""  # The MIME type of a file whose type is not known.
        self._mime_types_by_extension = {}  # MIME types by file extension, for the ones the operating system misses.
        self._image_mime_types = []  # The MIME types Claude is shown as images, and embedded in a body as images.
        self._text_mime_prefixes = []  # The starts of the MIME types Claude is shown as text.

    def get_default_mime_type(self) -> str:
        return self._default_mime_type

    def set_default_mime_type(self, default_mime_type: str) -> None:
        self._default_mime_type = default_mime_type

    def get_mime_types_by_extension(self) -> dict:
        return self._mime_types_by_extension

    def set_mime_types_by_extension(self, mime_types_by_extension: dict) -> None:
        self._mime_types_by_extension = mime_types_by_extension

    def get_image_mime_types(self) -> list:
        return self._image_mime_types

    def set_image_mime_types(self, image_mime_types: list) -> None:
        self._image_mime_types = image_mime_types

    def get_text_mime_prefixes(self) -> list:
        return self._text_mime_prefixes

    def set_text_mime_prefixes(self, text_mime_prefixes: list) -> None:
        self._text_mime_prefixes = text_mime_prefixes

    def is_image_mime_type(self, mime_type: str) -> bool:
        """Whether a file of this MIME type is shown as an image."""
        return mime_type in self._image_mime_types

    def is_text_mime_type(self, mime_type: str) -> bool:
        """Whether a file of this MIME type is shown as text."""
        for text_mime_prefix in self._text_mime_prefixes:
            if mime_type.startswith(text_mime_prefix):
                return True
        return False


def read_file_type_config(path: str = DEFAULT_FILE_TYPE_CONFIG_PATH) -> FileTypeConfig:
    """Returns the file types configs/file_type_config.json describes."""
    config_json = read_config_json(path)
    file_type_config = FileTypeConfig()
    file_type_config.set_default_mime_type(config_json[DEFAULT_MIME_TYPE_KEY])
    file_type_config.set_mime_types_by_extension(config_json[MIME_TYPES_BY_EXTENSION_KEY])
    file_type_config.set_image_mime_types(config_json[IMAGE_MIME_TYPES_KEY])
    file_type_config.set_text_mime_prefixes(config_json[TEXT_MIME_PREFIXES_KEY])
    return file_type_config
