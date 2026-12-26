import subprocess
import tempfile
import unittest
from pathlib import Path

from check_permanent_branch_sync import verify


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, text=True, capture_output=True)


class BranchSynchronizationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Local test")
        git(self.repo, "config", "user.email", "local@invalid.example")
        self.commit("base")
        git(self.repo, "branch", "develop")

    def commit(self, message="release"):
        git(self.repo, "commit", "--allow-empty", "-m", message)

    def test_exact_sync_and_two_release_commits(self):
        self.assertEqual(verify(self.repo, "main", "develop"), 0)
        self.commit()
        self.assertEqual(verify(self.repo, "main", "develop"), 1)
        self.commit()
        self.assertEqual(verify(self.repo, "main", "develop"), 2)
        self.commit()
        with self.assertRaisesRegex(ValueError, "3 first-parent"):
            verify(self.repo, "main", "develop")
        git(self.repo, "branch", "-f", "develop", "main")
        self.assertEqual(verify(self.repo, "main", "develop"), 0)

    def test_ahead_and_divergent_develop_are_rejected(self):
        git(self.repo, "checkout", "develop")
        self.commit("unauthorized develop change")
        with self.assertRaisesRegex(ValueError, "ahead of or divergent"):
            verify(self.repo, "main", "develop")
        git(self.repo, "checkout", "main")
        self.commit()
        with self.assertRaisesRegex(ValueError, "ahead of or divergent"):
            verify(self.repo, "main", "develop")

    def test_merge_counts_one_release_not_every_topic_commit(self):
        git(self.repo, "checkout", "-b", "topic")
        self.commit("topic 1")
        self.commit("topic 2")
        self.commit("topic 3")
        git(self.repo, "checkout", "main")
        git(self.repo, "merge", "--no-ff", "topic", "-m", "merge PR")
        self.assertEqual(verify(self.repo, "main", "develop"), 1)

    def test_invalid_refs_and_excessive_limits_fail_closed(self):
        with self.assertRaises(subprocess.CalledProcessError):
            verify(self.repo, "missing", "develop")
        with self.assertRaisesRegex(ValueError, "maximum|at most"):
            verify(self.repo, "main", "develop", max_lag=3)


if __name__ == "__main__":
    unittest.main()
