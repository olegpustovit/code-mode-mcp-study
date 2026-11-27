import subprocess
import sys
import unittest
from pathlib import Path


class LargeFixtureChecks(unittest.TestCase):
    def test_profile_isolated_and_all_ten_prompts_format(self):
        code = '''import heavy
old = (heavy.PREFIX, heavy.TEAM_KEY, heavy.EXPENSE, heavy.MANIFEST)
heavy.large_fixture()
assert heavy.COUNT == 5000
assert not heavy.PREFIX.startswith(old[0])
assert heavy.TEAM_KEY != old[1] and heavy.EXPENSE != old[2] and heavy.MANIFEST != old[3]
assert heavy.issue_row(4999)['title'] == 'eval-seed-scale-heavy-4999'
assert len(heavy.tasks()) == 10
for task in heavy.tasks():
    prompt = task['prompt'].format(run='test')
    assert '5,000' in prompt and 'eval-seed-heavy' not in prompt
heavy.self_check()
'''
        result = subprocess.run([sys.executable, '-c', code], cwd=Path(__file__).parent,
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
