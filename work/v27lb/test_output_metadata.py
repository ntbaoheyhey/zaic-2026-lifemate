"""Reject unsafe output paths and oversized or truncated metadata streams."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from output_metadata import content_length, session_files, validate_name, write_bounded


class OutputMetadataTest(unittest.TestCase):
    def test_distinct_full_paths_and_duplicate_path_refusal(self):
        api = MagicMock()
        api.parse_kernel_string.return_value = ('owned', 'job', '1')
        api._kernel_version_label.return_value = '1'
        service = api.build_kaggle_client.return_value.__enter__.return_value.kernels.kernels_api_client
        a = SimpleNamespace(file_name='llm/config.json', url='memory:a')
        b = SimpleNamespace(file_name='asr/config.json', url='memory:b')
        service.list_kernel_session_output.return_value = SimpleNamespace(files=[a, b], next_page_token='')
        self.assertEqual(set(session_files(api, 'owned/job/1')), {'llm/config.json', 'asr/config.json'})
        service.list_kernel_session_output.return_value = SimpleNamespace(files=[a, a], next_page_token='')
        with self.assertRaises(ValueError):
            session_files(api, 'owned/job/1')

    def test_model_header_probe_never_reads_body(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status_code = 200
        response.headers = {'Content-Length': '9000000000'}
        with patch('output_metadata.requests.get', return_value=response) as get:
            self.assertEqual(content_length('https://example.invalid/output'), 9_000_000_000)
        get.assert_called_once_with('https://example.invalid/output', stream=True, timeout=30)
        response.iter_content.assert_not_called()
        response.__exit__.assert_called_once()

    def test_only_canonical_relative_paths(self):
        self.assertEqual(validate_name('release/package/models/llm/config.json'),
                         'release/package/models/llm/config.json')
        for name in ('../x', '/x', 'a/../x', 'a//x', 'a\\x', '', './x'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_name(name)

    def test_correct_stream_and_refuse_wrong_cached_size(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'meta.json'
            write_bounded([b'ab', b'cd'], path, 4, 5)
            self.assertEqual(path.read_bytes(), b'abcd')
            with self.assertRaises(ValueError):
                write_bounded([], path, 3, 5)

    def test_truncated_oversized_and_undeclared_bodies_refused(self):
        for chunks, expected, cap in (([b'abc'], 4, 5), ([b'abcdef'], 4, 5), ([b'a'], 9, 5)):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'meta.json'
                with self.assertRaises(ValueError):
                    write_bounded(chunks, path, expected, cap)
                self.assertFalse(path.exists())


if __name__ == '__main__':
    unittest.main()
