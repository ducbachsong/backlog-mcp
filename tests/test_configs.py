"""test_configs.py: checks that the JSON files in configs/ agree with each other and with the code that reads them."""

import unittest

from backlog_mcp import config


class ConfigFilesTest(unittest.TestCase):
    """The configs name only things that exist, and build the URLs Backlog expects."""

    def test_every_field_kind_has_an_endpoint(self):
        metadata_endpoints = config.BACKLOG_API_CONFIG.get_metadata_endpoints()
        for field_name in config.ISSUE_FIELDS:
            issue_field = config.ISSUE_FIELDS[field_name]
            metadata_kind = issue_field.get_metadata_kind()
            if metadata_kind is None:
                continue
            with self.subTest(field=field_name):
                self.assertIn(metadata_kind, metadata_endpoints)

    def test_list_fields_are_looked_up_by_name(self):
        for field_name in config.ISSUE_FIELDS:
            issue_field = config.ISSUE_FIELDS[field_name]
            has_many_values = issue_field.get_has_many_values()
            if not has_many_values:
                continue
            with self.subTest(field=field_name):
                metadata_kind = issue_field.get_metadata_kind()
                self.assertIsNotNone(metadata_kind)

    def test_base_url(self):
        base_url = config.BACKLOG_API_CONFIG.make_base_url("space.backlog.com")
        self.assertEqual(base_url, "https://space.backlog.com/api/v2")

    def test_limit_count(self):
        page_size = config.BACKLOG_API_CONFIG.get_page_size()
        smallest_count = config.BACKLOG_API_CONFIG.limit_count(0)
        largest_count = config.BACKLOG_API_CONFIG.limit_count(page_size + 1)
        self.assertEqual(smallest_count, 1)
        self.assertEqual(largest_count, page_size)

    def test_file_types(self):
        file_types = config.FILE_TYPE_CONFIG
        is_png_an_image = file_types.is_image_mime_type("image/png")
        is_tiff_an_image = file_types.is_image_mime_type("image/tiff")
        is_plain_text = file_types.is_text_mime_type("text/plain")
        is_json_text = file_types.is_text_mime_type("application/json")
        is_pdf_text = file_types.is_text_mime_type("application/pdf")
        self.assertTrue(is_png_an_image)
        self.assertFalse(is_tiff_an_image)
        self.assertTrue(is_plain_text)
        self.assertTrue(is_json_text)
        self.assertFalse(is_pdf_text)


if __name__ == "__main__":
    unittest.main()
