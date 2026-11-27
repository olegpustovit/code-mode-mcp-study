import unittest
from export_research import sanitize, shard_zip
from pathlib import Path
import tempfile
import zipfile


class ExportChecks(unittest.TestCase):
    def test_known_and_pattern_credentials_are_redacted_idempotently(self):
        raw=b'known=very-private-token; cm_'+b'a'*43+b'; Bearer '+b'b'*40+b'; "password": "secret-value"'
        safe,count=sanitize(raw,['very-private-token'])
        self.assertEqual(count,4)
        self.assertNotIn(b'very-private-token',safe)
        self.assertNotIn(b'secret-value',safe)
        self.assertEqual(sanitize(safe,['very-private-token']),(safe,0))

    def test_metrics_and_environment_references_are_preserved(self):
        raw=b'{"input_tokens":123,"pass":false,"api_key":"${API_KEY}","token":"<redacted>"}'
        self.assertEqual(sanitize(raw,[]),(raw,0))


class ArchiveParts(unittest.TestCase):
    def test_parts_preserve_every_member_and_remove_oversized_container(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'results.zip'
            expected = {f'run-{i}.jsonl': bytes(range(256))*20 for i in range(4)}
            with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
                for name,data in expected.items():
                    archive.writestr(name,data)
            parts = shard_zip(path,1000)
            self.assertGreater(len(parts),1)
            self.assertFalse(path.exists())
            actual = {}
            for part in parts:
                with zipfile.ZipFile(part) as archive:
                    actual.update({name:archive.read(name) for name in archive.namelist()})
            self.assertEqual(actual,expected)
