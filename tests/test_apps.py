import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import io
import json
import os
import subprocess
import sys
import hashlib
import shutil
from urllib.error import HTTPError
from contextlib import redirect_stdout

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import discovery
spec = importlib.util.spec_from_file_location("apps", Path(__file__).resolve().parents[1] / "scripts/resolve-apps.py")
apps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apps)


def release():
    return {"tag_name": "v2.22.4", "assets": [{"name": "Heroic-2.22.4-linux-amd64.deb", "browser_download_url": "https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher/releases/download/v2.22.4/Heroic-2.22.4-linux-amd64.deb", "digest": "sha256:" + "a" * 64}]}


class ApplicationInputsTests(unittest.TestCase):
    def test_stable_release_requires_exact_asset_and_digest(self):
        self.assertEqual(apps.heroic_asset(release())["version"], "2.22.4")
        for change in ({"prerelease": True}, {"draft": True}, {"tag_name": "latest"}, {"assets": []}):
            value = release(); value.update(change)
            with self.assertRaises(ValueError): apps.heroic_asset(value)
        for field, value in (("digest", ""), ("browser_download_url", "https://attacker.invalid/heroic.deb")):
            item = release(); item["assets"][0][field] = value
            with self.assertRaises(ValueError): apps.heroic_asset(item)

    def test_only_exact_reviewed_prerelease_asset_is_allowed(self):
        beta = release()
        pin = json.loads((Path(__file__).resolve().parents[1] / "docker/packages/heroic.json").read_text())
        tag = pin["tag"]
        beta["tag_name"] = tag
        beta["prerelease"] = True
        name = f"Heroic-{tag[1:]}-linux-amd64.deb"
        beta["assets"][0].update(
            name=name,
            browser_download_url=f"https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher/releases/download/{tag}/{name}",
            digest="sha256:" + pin["sha256"],
        )
        self.assertEqual(apps.heroic_asset(beta, pin=pin)["version"], "3.0.0-beta.3")
        for change in ({"tag_name": "v3.0.0-beta.2"}, {"draft": True}, {"prerelease": False}):
            with self.assertRaises(ValueError):
                apps.heroic_asset(beta | change, pin=pin)
        beta["assets"][0]["digest"] = "sha256:" + "b" * 64
        with self.assertRaisesRegex(ValueError, "differs from"):
            apps.heroic_asset(beta, pin=pin)

    def test_base_release_recipe_and_package_change_identity(self):
        original = {"base": "a", "heroic": "2.22.4", "recipe": "a", "packages": "1.0"}
        self.assertEqual(apps.identity(original), apps.identity(dict(reversed(list(original.items())))))
        for key in original:
            changed = dict(original); changed[key] += "-changed"
            self.assertNotEqual(apps.identity(original), apps.identity(changed))

    def test_download_checksum_failure_never_replaces_existing_asset(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "heroic.deb"
            target.write_bytes(b"previous")
            with patch.object(apps, "urlopen", return_value=io.BytesIO(b"wrong")):
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    apps.download({"url": "https://example.invalid", "sha256": "a" * 64}, target)
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertFalse(target.with_suffix(".partial").exists())

    def test_asset_retries_transport_failure_but_not_missing_asset(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "asset.deb"
            asset = {"url":"https://example.invalid/asset", "sha256":hashlib.sha256(b"good").hexdigest()}
            with patch.object(apps, "urlopen", side_effect=[TimeoutError("timeout"), io.BytesIO(b"good")]), \
                 patch.object(apps.time, "sleep"):
                apps.download(asset, target)
            self.assertEqual(target.read_bytes(), b"good")
            with patch.object(apps, "urlopen") as request:
                apps.download(asset, target)
                request.assert_not_called()
            target.write_bytes(b"corrupt")
            with patch.object(apps, "urlopen", side_effect=HTTPError("url",404,"missing",{},None)) as request:
                with self.assertRaises(HTTPError):
                    apps.download(asset, target)
                self.assertEqual(request.call_count, 1)
            with patch.object(apps, "urlopen", return_value=io.BytesIO(b"good")):
                apps.download(asset, target)
            self.assertEqual(target.read_bytes(), b"good")

    def test_application_recipe_hash_includes_nested_launch_scripts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docker/apps").mkdir(parents=True)
            (root / "scripts").mkdir()
            (root / "docker/packages").mkdir()
            for name in ("common", "steam", "heroic"):
                (root / f"docker/packages/{name}.txt").write_text(name)
            for name in ("package-plan.sh", "resolve-packages.sh", "lock-packages.py", "install-packages.sh"):
                (root / "scripts" / name).write_text(name)
            (root / ".dockerignore").write_text("context")
            (root / "docker/apps/asound.conf").write_text("audio")
            (root / "docker/apps.Dockerfile").write_text("FROM test")
            (root / "scripts/resolve-apps.py").write_text("resolver")
            (root / "scripts/discovery.py").write_text("discovery")
            script = root / "docker/apps/launch.sh"
            script.write_text("first")
            first = apps.recipe_hash(root, "steam")
            script.write_text("second")
            self.assertNotEqual(first, apps.recipe_hash(root, "steam"))
            second = apps.recipe_hash(root, "steam")
            (root / "scripts/discovery.py").write_text("changed-discovery")
            self.assertNotEqual(second, apps.recipe_hash(root, "steam"))
            third = apps.recipe_hash(root, "steam")
            (root / ".dockerignore").write_text("changed context")
            self.assertNotEqual(third, apps.recipe_hash(root, "steam"))
            steam = apps.recipe_hash(root, "steam")
            heroic = apps.recipe_hash(root, "heroic")
            (root / "docker/packages/heroic.txt").write_text("changed Heroic packages")
            self.assertEqual(steam, apps.recipe_hash(root, "steam"))
            self.assertNotEqual(heroic, apps.recipe_hash(root, "heroic"))
            for app, other in (("heroic", "steam"), ("steam", "heroic")):
                before = {name: apps.recipe_hash(root, name) for name in (app, other)}
                folder = root / "docker/apps" / app
                folder.mkdir()
                (folder / "run.sh").write_text("new launcher")
                self.assertNotEqual(before[app], apps.recipe_hash(root, app))
                self.assertEqual(before[other], apps.recipe_hash(root, other))

    def test_heroic_disables_only_launcher_check_before_start(self):
        script = Path(__file__).resolve().parents[1] / "docker/apps/run.sh"
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            config = home / "xdg/heroic/config.json"
            shim = home / "heroic"
            shim.write_text('#!/bin/sh\ncat "$XDG_CONFIG_HOME/heroic/config.json"\n')
            shim.chmod(0o755)
            env = dict(os.environ, HOME=directory, XDG_CONFIG_HOME=str(home / "xdg"),
                       PATH=f"{directory}:{os.environ['PATH']}", APP_KIND="heroic", RUN_GAMESCOPE="1")
            def launch():
                return subprocess.run(["bash", str(script)], env=env, text=True, capture_output=True)

            self.assertIs(json.loads(launch().stdout)["defaultSettings"]["checkForUpdatesOnStartup"], False)
            profile = {"version": "v0", "defaultSettings": {
                "winePrefix": "/custom", "autoSyncSaves": True, "checkForUpdatesOnStartup": True}}
            config.write_text(json.dumps(profile))
            profile["defaultSettings"]["checkForUpdatesOnStartup"] = False
            self.assertEqual(json.loads(launch().stdout), profile)
            inode = config.stat().st_ino
            self.assertEqual(launch().returncode, 0)
            self.assertEqual(config.stat().st_ino, inode)
            config.write_text("{")
            self.assertNotEqual(launch().returncode, 0)
            self.assertEqual(config.read_text(), "{")

    def test_heroic_ui_scale_follows_stream_height(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            shim = Path(directory) / "heroic"
            shim.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n")
            shim.chmod(0o755)
            env = {
                **os.environ,
                "APP_KIND": "heroic",
                "GAMESCOPE_HEIGHT": "1080",
                "HOME": directory,
                "XDG_CONFIG_HOME": str(Path(directory) / ".config"),
                "PATH": f"{directory}:{os.environ['PATH']}",
                "RUN_GAMESCOPE": "1",
            }
            base = [
                "--console",
                "--fullscreen",
                "--no-sandbox",
                "--ozone-platform=x11",
                "--enable-features=UseOzonePlatform,WaylandWindowDecorations",
            ]
            for height, expected in (
                ("2160", base + ["--force-device-scale-factor=2"]),
                ("1440", base + ["--force-device-scale-factor=1.5"]),
                ("1200", base),
                ("1080", base),
            ):
                env["GAMESCOPE_HEIGHT"] = height
                result = subprocess.run(
                    ["bash", str(root / "docker/apps/run.sh")],
                    env=env,
                    text=True,
                    capture_output=True,
                    check=True,
                )
                self.assertEqual(result.stdout.splitlines(), expected)

    def test_wolf_only_resolver_edits_do_not_change_application_recipe(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(source / "docker", root / "docker")
            shutil.copytree(source / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy2(source / ".dockerignore", root / ".dockerignore")
            before = {app: apps.recipe_hash(root, app) for app in ("steam", "heroic")}
            dockerfile = root / "docker/apps.Dockerfile"
            original_recipe = dockerfile.read_text()
            dockerfile.write_text(original_recipe.replace("ENV APP_KIND=heroic", "ENV APP_KIND=heroic EXTRA=1"))
            self.assertEqual(before["steam"], apps.recipe_hash(root, "steam"))
            self.assertNotEqual(before["heroic"], apps.recipe_hash(root, "heroic"))
            dockerfile.write_text(original_recipe)
            resolver = root / "scripts/resolve.py"
            original = resolver.read_text()
            changed = original.replace('"minimum_version": "1.28.9"', '"minimum_version": "1.28.8"').replace('    "scripts/apply-wolf-security.py",\n', '')
            self.assertNotEqual(original, changed)
            resolver.write_text(changed)
            self.assertEqual(before, {app: apps.recipe_hash(root, app) for app in before})
            helper = root / "scripts/discovery.py"
            helper.write_text(helper.read_text() + "\n# discovery changed\n")
            for app in before:
                self.assertNotEqual(before[app], apps.recipe_hash(root, app))

    def test_application_shared_discovery_retries_and_rejects_missing_digest(self):
        with patch.object(discovery, "urlopen", side_effect=[TimeoutError("timeout"), io.BytesIO(b'{"images": []}')]) as request, \
             patch.object(discovery.time, "sleep"):
            with self.assertRaisesRegex(ValueError, "no amd64 linux digest"):
                apps.discover_base_digest()
            self.assertEqual(request.call_count, 2)
        with patch.object(discovery, "urlopen", side_effect=HTTPError("url", 404, "missing", {}, None)) as request:
            with self.assertRaises(HTTPError):
                apps.github_api("repos/example/release")
            self.assertEqual(request.call_count, 1)

    def test_shared_discovery_changes_trigger_application_workflows(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/apps.yml").read_text()
        filters = [line for line in workflow.splitlines() if line.strip().startswith("paths:")]
        self.assertEqual(len(filters), 2)
        for line in filters:
            self.assertIn("'scripts/discovery.py'", line)
            self.assertNotIn("'scripts/resolve.py'", line)

    def test_steam_discovery_never_resolves_or_acquires_heroic(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(apps, "discover_base_digest", return_value="sha256:" + "b" * 64), \
             patch.object(apps, "recipe_hash", return_value="c" * 64), \
             patch.object(apps, "github_api") as api, patch.object(apps, "download") as download, \
             patch("sys.argv", ["resolve-apps.py", "--app", "steam", "--output", directory]), redirect_stdout(io.StringIO()):
            apps.main()
            import json
            manifest = json.loads((Path(directory) / "manifest.json").read_text())
        self.assertNotIn("heroic", manifest["inputs"])
        self.assertNotIn("refresh", manifest["inputs"])
        self.assertNotIn("tag", manifest)
        api.assert_not_called()
        download.assert_not_called()
