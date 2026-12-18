from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class ProductBuildHookTests(unittest.TestCase):
    def test_sim_runtime_packages_shared_browser_components(self) -> None:
        source = (REPOSITORY_ROOT / "scripts/product-sim-env-build.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn('mkdir -p "${files_dir}/web-bridge/gar-components"', source)
        self.assertIn(
            'cp -R "${tools_dir}/web-simulator/components/." "${files_dir}/web-bridge/gar-components/"',
            source,
        )

    def test_network_pipeline_forces_rtp_jpeg_compatible_format(self) -> None:
        source = (REPOSITORY_ROOT / "repos/app/camera_tx.py").read_text(
            encoding="utf-8"
        )

        self.assertIn('"! videoconvert ! video/x-raw,format=I420 "', source)

    def test_local_menu_uses_a_legible_outlined_normal_font_and_jpeg_quality_control(
        self,
    ) -> None:
        source = (REPOSITORY_ROOT / "repos/app/camera_tx.py").read_text(
            encoding="utf-8"
        )

        self.assertIn('font-desc="Sans 14"', source)
        self.assertIn("draw-outline=true", source)
        self.assertIn("JPEG_QUALITY_OPTIONS = (60, 75, 85, 95)", source)

    def test_sim_service_uses_gar_managed_system_environment(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "scripts").mkdir()
            shutil.copy2(
                REPOSITORY_ROOT / "scripts" / "product-sim-build.sh", root / "scripts"
            )
            shutil.copyfile(REPOSITORY_ROOT / 'product.json', root / 'product.json')
            shutil.copytree(REPOSITORY_ROOT / 'tools', root / 'tools')
            shutil.copytree(REPOSITORY_ROOT / 'hardware', root / 'hardware')
            (root / "repos/app").mkdir(parents=True)
            (root / "repos/tools/targets/linux-device/runtime").mkdir(
                parents=True
            )
            shutil.copytree(REPOSITORY_ROOT / 'repos/tools/composition', root / 'repos/tools/composition',
                            ignore=shutil.ignore_patterns('__pycache__'))
            helper = 'targets/linux-device/runtime/gpio-input/python/gar_gpio_debounce.py'
            (root / 'repos/tools' / helper).parent.mkdir(parents=True)
            shutil.copyfile(REPOSITORY_ROOT / 'repos/tools' / helper, root / 'repos/tools' / helper)
            shutil.copytree(REPOSITORY_ROOT / 'repos/board', root / 'repos/board',
                            ignore=shutil.ignore_patterns('.git', '__pycache__'))
            (root / "panel").mkdir()
            (root / "repos/app/camera_tx.py").touch()
            (root / "repos/app/requirements.txt").touch()

            result = subprocess.run(
                ["bash", str(root / "scripts/product-sim-build.sh")],
                cwd=root,
                text=True,
                capture_output=True,
                env={**os.environ, "EVV_STREAM_DISCOVERY_PEERS": "192.0.2.10"},
                check=False,
            )

            self.assertEqual(0, result.returncode, result.stderr)
            service = (
                root / "artifacts/from-codespace/files/gar-sim-app.service"
            ).read_text(encoding="utf-8")
            environment_file = "EnvironmentFile=-/etc/gar/system/gar-stream-tx.env"
            self.assertIn(environment_file, service)
            self.assertGreater(
                service.index(environment_file),
                service.index("Environment=EVV_STREAM_DISCOVERY_PORT=5601"),
                "the GAR topology port must override the static fallback",
            )
            self.assertNotIn("EVV_STREAM_DISCOVERY_PEERS", service)
            self.assertNotIn("/etc/gar/gar-stream-tx.env", service)
            self.assertNotIn("192.0.2.10", service)
            self.assertIn(
                "Environment=EVV_STREAM_METRICS_PATH=/run/gar/metrics/gar-stream-tx.json",
                service,
            )
            self.assertIn("Environment=GAR_CAMERA_WIDTH=2048", service)
            self.assertIn("Environment=GAR_CAMERA_HEIGHT=1536", service)
            self.assertIn("Environment=EVV_CAMERA_TEST_PATTERN=1", service)
            manifest = json.loads(
                (root / "artifacts/from-codespace/artifact.json").read_text(
                    encoding="utf-8"
                )
            )
            files = manifest["deploy"]["app"]["files"]
            self.assertFalse(
                any(item["dest"] == "/etc/gar/gar-stream-tx.env" for item in files)
            )


if __name__ == "__main__":
    unittest.main()
