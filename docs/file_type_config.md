# configs/file_type_config.json

The file types the server tells apart. The server reads the file once at startup, into `FileTypeConfig`.

| Entry | What it means | When it is used |
|---|---|---|
| `default_mime_type` | The MIME type of a file whose type is not known. | Guessing a stashed file's type, uploading a file without a type, and a download without a Content-Type header. |
| `mime_types_by_extension` | MIME types by file extension, for common text formats. The Windows registry, which Python's `mimetypes` consults, misses or mislabels these, so they are looked up here first. | Guessing a stashed file's type from its name. |
| `image_mime_types` | The MIME types shown to Claude as images, and referenced inline in a comment, issue or wiki body when attached. | `get_attachments` and `manage_files(action='view')`; attaching files with `embed_images=True`. |
| `text_mime_prefixes` | The starts of the MIME types shown to Claude as text rather than as base64. | `get_attachments` and `manage_files(action='view')`. |
