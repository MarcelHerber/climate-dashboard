"""Offline tests for scripts/publish_synoptic_paths.sh against a local bare remote.

The checkout mirrors GitHub Actions: shallow, sparse (cone) on scripts/ and
data/synoptic_charts/. Other workflows push to the same folder meanwhile.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "publish_synoptic_paths.sh"
ROOT = "data/synoptic_charts"
SEED = {
    f"{ROOT}/index.json": '{"generated_utc": "2026-11-27T09:51:36+00:00"}\n',
    f"{ROOT}/dwd_tkb.json": '{"map_count": 5}\n',
    f"{ROOT}/images/dwd_a.webp": "RIFF-a",
    f"{ROOT}/images/dwd_old.webp": "RIFF-old",
    f"{ROOT}/noaa_wpc_fronts_geo.json": '{"fronts": 1}\n',
    f"{ROOT}/imo_probe.json": '{"probe": 1}\n',
    "scripts/update_synoptic_original_charts.py": "print('x')\n",
    "README.md": "dashboard\n",
}
OWNED = (f"{ROOT}/index.json", f"{ROOT}/dwd_tkb.json", f"{ROOT}/images")


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()


def write(base: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


class PublishSynopticPathsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.remote = self.tmp / "remote.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.remote))
        seed = self.tmp / "seed"
        git(self.tmp, "init", "-q", "-b", "main", str(seed))
        self.identity(seed)
        write(seed, SEED)
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "seed")
        git(seed, "push", "-q", str(self.remote), "main")
        self.url = self.remote.as_uri()
        self.work = self.tmp / "work"
        git(self.tmp, "clone", "-q", "--depth", "1", "--sparse", self.url, str(self.work))
        git(self.work, "sparse-checkout", "set", "scripts", ROOT)
        self.identity(self.work)

    @staticmethod
    def identity(repo: Path) -> None:
        git(repo, "config", "user.name", "climate-dashboard-bot")
        git(repo, "config", "user.email", "bot@example.invalid")

    def other_workflow_pushes(self, rel: str, content: str) -> str:
        other = self.tmp / f"other-{len(list(self.tmp.iterdir()))}"
        git(self.tmp, "clone", "-q", self.url, str(other))
        self.identity(other)
        write(other, {rel: content})
        git(other, "commit", "-q", "-am", f"other workflow updates {rel}")
        git(other, "push", "-q", "origin", "main")
        return git(other, "rev-parse", "HEAD")

    def publish(self, *paths: str, attempts: int = 3) -> subprocess.CompletedProcess:
        env = {**os.environ, "PUBLISH_RETRY_DELAY": "0", "PUBLISH_ATTEMPTS": str(attempts)}
        return subprocess.run(["bash", str(SCRIPT), "Publish charts", *paths],
                              cwd=self.work, env=env, text=True, capture_output=True)

    def remote_file(self, rel: str) -> str | None:
        try:
            return git(self.remote, "show", f"main:{rel}")
        except subprocess.CalledProcessError:
            return None

    def remote_head(self) -> str:
        return git(self.remote, "rev-parse", "main")

    def hook(self, body: str) -> None:
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        hook.chmod(0o755)

    # ---------------------------------------------------------------------

    def test_only_owned_paths_change_and_concurrent_files_survive(self):
        fronts_commit = self.other_workflow_pushes(f"{ROOT}/noaa_wpc_fronts_geo.json", '{"fronts": 2}\n')
        write(self.work, {f"{ROOT}/index.json": '{"generated_utc": "2026-12-07T13:30:00+00:00"}\n',
                          f"{ROOT}/images/dwd_new.webp": "RIFF-new",
                          f"{ROOT}/imo_probe.json": '{"probe": 2}\n'})
        (self.work / ROOT / "images" / "dwd_old.webp").unlink()
        status_before = git(self.work, "status", "--porcelain")
        head_before = git(self.work, "rev-parse", "HEAD")

        result = self.publish(*OWNED)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2026-12-07T13:30", self.remote_file(f"{ROOT}/index.json"))
        self.assertEqual(self.remote_file(f"{ROOT}/images/dwd_new.webp"), "RIFF-new")
        self.assertIsNone(self.remote_file(f"{ROOT}/images/dwd_old.webp"))
        self.assertEqual(self.remote_file(f"{ROOT}/images/dwd_a.webp"), "RIFF-a")
        # Files of other workflows: neither reverted nor taken from this checkout.
        self.assertEqual(self.remote_file(f"{ROOT}/noaa_wpc_fronts_geo.json"), '{"fronts": 2}')
        self.assertEqual(self.remote_file(f"{ROOT}/imo_probe.json"), '{"probe": 1}')
        self.assertEqual(self.remote_file("README.md"), "dashboard")
        self.assertEqual(git(self.remote, "rev-parse", "main^"), fronts_commit)
        changed = git(self.remote, "diff", "--name-only", "main^", "main").splitlines()
        self.assertEqual(sorted(changed), [f"{ROOT}/images/dwd_new.webp", f"{ROOT}/images/dwd_old.webp",
                                           f"{ROOT}/index.json"])
        # The checkout itself is untouched, so later steps still see their inputs.
        self.assertEqual(git(self.work, "status", "--porcelain"), status_before)
        self.assertEqual(git(self.work, "rev-parse", "HEAD"), head_before)
        self.assertIn('"probe": 2', (self.work / ROOT / "imo_probe.json").read_text())

    def test_unchanged_paths_create_no_commit(self):
        head = self.remote_head()
        result = self.publish(*OWNED)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No changes", result.stdout)
        self.assertEqual(self.remote_head(), head)

    def test_second_publication_is_a_no_op(self):
        write(self.work, {f"{ROOT}/dwd_tkb.json": '{"map_count": 4}\n'})
        self.assertEqual(self.publish(*OWNED).returncode, 0)
        head = self.remote_head()
        again = self.publish(*OWNED)
        self.assertIn("No changes", again.stdout)
        self.assertEqual(self.remote_head(), head)

    def test_retries_after_a_rejected_push(self):
        self.hook('if [ ! -f "$GIT_DIR/rejected-once" ]; then touch "$GIT_DIR/rejected-once"; '
                  'echo "simulated race" >&2; exit 1; fi\nexit 0\n')
        write(self.work, {f"{ROOT}/index.json": '{"v": 2}\n'})
        result = self.publish(*OWNED)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Push rejected (attempt 1 of 3)", result.stderr)
        self.assertEqual(self.remote_file(f"{ROOT}/index.json"), '{"v": 2}')

    def test_gives_up_when_every_push_is_rejected(self):
        self.hook("exit 1\n")
        head = self.remote_head()
        write(self.work, {f"{ROOT}/index.json": '{"v": 3}\n'})
        result = self.publish(*OWNED, attempts=2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("giving up after 2 attempts", result.stderr)
        self.assertEqual(self.remote_head(), head)

    def test_owned_file_missing_in_checkout_is_deleted_on_main(self):
        (self.work / ROOT / "dwd_tkb.json").unlink()
        self.assertEqual(self.publish(f"{ROOT}/dwd_tkb.json").returncode, 0)
        self.assertIsNone(self.remote_file(f"{ROOT}/dwd_tkb.json"))
        self.assertIsNotNone(self.remote_file(f"{ROOT}/index.json"))

    def test_works_in_a_blobless_partial_clone(self):
        git(self.remote, "config", "uploadpack.allowFilter", "true")
        blobless = self.tmp / "blobless"
        git(self.tmp, "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", self.url, str(blobless))
        git(blobless, "sparse-checkout", "set", "scripts", ROOT)
        self.identity(blobless)
        self.other_workflow_pushes(f"{ROOT}/noaa_wpc_fronts_geo.json", '{"fronts": 3}\n')
        write(blobless, {f"{ROOT}/images/dwd_new.webp": "RIFF-new"})
        self.work = blobless
        result = self.publish(*OWNED)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("A\tdata/synoptic_charts/images/dwd_new.webp", result.stdout)
        self.assertEqual(self.remote_file(f"{ROOT}/noaa_wpc_fronts_geo.json"), '{"fronts": 3}')
        self.assertEqual(self.remote_file(f"{ROOT}/images/dwd_new.webp"), "RIFF-new")

    def test_refuses_paths_outside_the_synoptic_folder(self):
        head = self.remote_head()
        for path in ("README.md", "data/synoptic_charts/../../README.md", "data"):
            with self.subTest(path=path):
                result = self.publish(path)
                self.assertEqual(result.returncode, 2)
                self.assertIn("refusing path", result.stderr)
        self.assertEqual(self.remote_head(), head)
        self.assertEqual(self.publish().returncode, 2)


if __name__ == "__main__":
    unittest.main()
