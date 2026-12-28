"""Stub-based tests for the snapshot and rollback image handling in deploy.sh (AT-379, #876).

deploy.sh runs against a fake `docker` (first on PATH) and a fake compose command (COMPOSE=...), so
no docker daemon or network is needed. The stubs keep their state in a temp dir: images.txt lists
the image refs and ids that exist, containers/ctr-<svc>.{image,project} describe running containers,
calls.log records every call. Unexpected subcommands exit 99, so a stray call fails the test.

The stub reproduces the production failure: a container keeps running while its image is gone from
the image store, and `docker tag` of that image fails with "No such image".

Run: python3 -m unittest App/scripts/deploy/deploy_snapshot_test.py
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

DEPLOY = Path(__file__).resolve().parent / "deploy.sh"

FAKE_DOCKER = """#!/usr/bin/env bash
set -uo pipefail
S="$STUB_DIR"
echo "docker $*" >> "$S/calls.log"
has_image() { grep -qxF -- "$1" "$S/images.txt"; }
case "$1" in
  inspect)  # docker inspect -f <format> <container>
    f="$S/containers/$4"
    [ -f "$f.image" ] || { echo "Error: No such object: $4" >&2; exit 1; }
    case "$3" in
      *Labels*) cat "$f.project" ;;
      *.Image*) cat "$f.image" ;;
      *) echo "fake docker: unexpected inspect format: $3" >&2; exit 99 ;;
    esac ;;
  image)  # docker image inspect <ref> | docker image rm <ref>
    case "$2" in
      inspect) has_image "$3" || { echo "Error: No such image: $3" >&2; exit 1; } ;;
      rm)
        has_image "$3" || { echo "Error: No such image: $3" >&2; exit 1; }
        grep -vxF -- "$3" "$S/images.txt" > "$S/images.tmp"
        mv "$S/images.tmp" "$S/images.txt" ;;
      *) echo "fake docker: unexpected image call: $*" >&2; exit 99 ;;
    esac ;;
  tag)  # docker tag <src> <dst>
    has_image "$2" || { echo "Error response from daemon: No such image: $2" >&2; exit 1; }
    echo "$3" >> "$S/images.txt" ;;
  *) echo "fake docker: unexpected call: $*" >&2; exit 99 ;;
esac
"""

FAKE_COMPOSE = """#!/usr/bin/env bash
set -uo pipefail
S="$STUB_DIR"
echo "compose $*" >> "$S/calls.log"
if [ "$1" = ps ]; then  # compose ps -a -q <svc>: the container id, or nothing
  svc="${!#}"
  [ -f "$S/containers/ctr-$svc.image" ] && echo "ctr-$svc"
  exit 0
fi
prev=""
for a in "$@"; do  # keep a copy of the -f override: cmd_rollback deletes it when it returns
  [ "$prev" = -f ] && cp "$a" "$S/override.yml"
  prev="$a"
done
exit 0
"""


class DeployImageTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.bin = root / "bin"
        self.state = root / "state"
        self.bin.mkdir()
        (self.state / "containers").mkdir(parents=True)
        for name, body in (("docker", FAKE_DOCKER), ("compose", FAKE_COMPOSE)):
            stub = self.bin / name
            stub.write_text(body, encoding="utf-8")
            stub.chmod(0o755)
        self.images = self.state / "images.txt"
        self.images.touch()
        self.calls = self.state / "calls.log"

    def tearDown(self):
        self._tmp.cleanup()

    def container(self, svc, image, project="tombola"):
        """A running container of `svc` created from `image` (the image need not exist)."""
        d = self.state / "containers"
        (d / f"ctr-{svc}.image").write_text(image + "\n", encoding="utf-8")
        (d / f"ctr-{svc}.project").write_text(project + "\n", encoding="utf-8")

    def image(self, *refs):
        with self.images.open("a", encoding="utf-8") as f:
            f.writelines(ref + "\n" for ref in refs)

    def images_present(self):
        return set(self.images.read_text(encoding="utf-8").split())

    def deploy(self, command):
        env = {k: v for k, v in os.environ.items() if k != "COMPOSE_PROJECT_NAME"}
        env.update(
            PATH=f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            STUB_DIR=str(self.state),
            COMPOSE=str(self.bin / "compose"),
            DEPLOY_ENV="test",
        )
        return subprocess.run(
            ["bash", str(DEPLOY), command], env=env, capture_output=True, text=True, timeout=60
        )

    def test_snapshot_tags_every_running_image(self):
        self.container("backend", "sha256:img-backend")
        self.container("frontend", "sha256:img-frontend")
        self.container("customer-pwa", "sha256:img-pwa")
        self.image("sha256:img-backend", "sha256:img-frontend", "sha256:img-pwa")

        r = self.deploy("snapshot")

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("snapshot: tagged 3 running image(s)", r.stdout)
        self.assertNotIn("WARNING", r.stderr)
        present = self.images_present()
        for svc in ("backend", "frontend", "customer-pwa"):
            self.assertIn(f"tombola-rollback/tombola-{svc}:previous", present)

    def test_snapshot_skips_service_whose_image_is_missing(self):
        self.container("backend", "sha256:img-backend")
        self.container("frontend", "sha256:img-frontend")
        # The container still runs, but its image was removed from the image store.
        self.container("customer-pwa", "sha256:gone")
        self.image(
            "sha256:img-backend",
            "sha256:img-frontend",
            # Stale rollback tag left by an earlier deploy: it must not survive as a target.
            "tombola-rollback/tombola-customer-pwa:previous",
        )

        r = self.deploy("snapshot")

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(
            "snapshot: WARNING image sha256:gone of service customer-pwa is missing, "
            "no rollback target for this service",
            r.stderr,
        )
        self.assertNotIn("WARNING", r.stdout)
        self.assertIn("snapshot: tagged 2 running image(s)", r.stdout)
        present = self.images_present()
        self.assertIn("tombola-rollback/tombola-backend:previous", present)
        self.assertIn("tombola-rollback/tombola-frontend:previous", present)
        self.assertNotIn("tombola-rollback/tombola-customer-pwa:previous", present)

    def test_rollback_without_previous_tag_for_one_service_does_not_abort(self):
        self.container("backend", "sha256:cur-backend")
        self.container("frontend", "sha256:cur-frontend")
        self.container("customer-pwa", "sha256:cur-pwa")
        self.image("tombola-rollback/tombola-backend:previous")  # only backend has a rollback image

        r = self.deploy("rollback")

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("rollback: no rollback image for frontend, left as is", r.stdout)
        self.assertIn("rollback: no rollback image for customer-pwa, left as is", r.stdout)
        ups = [c for c in self.calls.read_text(encoding="utf-8").splitlines() if " up " in c]
        self.assertEqual(len(ups), 1, ups)
        self.assertTrue(ups[0].endswith(" up -d --no-build --no-deps backend"), ups[0])
        override = (self.state / "override.yml").read_text(encoding="utf-8")
        self.assertIn("backend:", override)
        self.assertIn("image: tombola-rollback/tombola-backend:previous", override)
        self.assertIn("pull_policy: never", override)
        self.assertNotIn("frontend", override)
        self.assertNotIn("customer-pwa", override)


if __name__ == "__main__":
    unittest.main()
