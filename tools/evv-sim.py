"""Use the target Python App with its existing GStreamer test-pattern source."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen

from embedded_workbench.linux_sim import build_devices, local_devices, with_loopback_network
from embedded_workbench.simulation import endpoint, until

ROOT = Path(__file__).resolve().parents[1]
PRODUCT = json.loads((ROOT / "product.json").read_text(encoding="utf-8"))
TOOLS_RUNTIME = ROOT / PRODUCT["components"]["tools"] / "targets/linux-device/runtime"
OUTPUT = ROOT / "artifacts/evv/simulation"
HEALTH = PRODUCT["evv"]["simulator"]["health_url"]
BASE = f"http://{endpoint(HEALTH).netloc}"
METRICS = endpoint(HEALTH).path

APP = OUTPUT / "files/gar-stream-tx"


def composition(*args):
    return subprocess.check_output([sys.executable, str(ROOT / "tools/product.py"), *args], text=True).strip()


def build():
    subprocess.run(["bash", str(ROOT / "scripts/evv-build-simulation.sh")], check=True)
    hardware = Path(composition("hardware", "--environment", "simulation"))
    build_devices(TOOLS_RUNTIME, OUTPUT / "devices", hardware)
    environment = composition("environment", "--environment", "simulation", "--format", "json")
    (OUTPUT / "environment.json").write_text(environment + "\n", encoding="utf-8")


def run():
    entrypoint = APP / PRODUCT["launch"]["entrypoint"]
    if not entrypoint.is_file():
        raise ValueError("Run evv product build --for simulation first")
    hardware = ROOT / PRODUCT["hardware"]["simulation"]
    env_path = OUTPUT / "environment.json"
    env = json.loads(env_path.read_text(encoding="utf-8"))
    with local_devices(runtime=TOOLS_RUNTIME, hardware=hardware,
                       binaries=OUTPUT / "devices", port=endpoint(HEALTH).port) as sim:
        sim.start_bridge(OUTPUT / "files/panel")
        sim.start_stubs()
        env.update(GAR_GPIO_CHIP=str(sim.chip), GAR_CAMERA_TEST_PATTERN="1",
                   GAR_STREAM_METRICS_PATH=str(sim.directory / "gar-stream-tx.json"))
        sim.launch(with_loopback_network([sys.executable, str(entrypoint)]), env=env)
        sim.wait()


def request(path, data=None):
    request = BASE + path
    if data is not None:
        request = Request(request, json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=3) as response:
        return json.load(response)


def test():
    def frame():
        return request("/api/state")["spi"]["ili9341"]["pixels"]

    raw = base64.b64decode(until(frame), validate=True)
    if len(raw) != 320 * 240 * 2 or len(set(zip(raw[::2], raw[1::2]))) <= 1:
        raise ValueError("The display did not return a rendered 320 x 240 RGB565 frame")
    start = request(METRICS)["encoder"]["rotate_count"]
    request("/api/rotary/rotate", {"direction": 1})
    until(lambda: request(METRICS)["encoder"]["rotate_count"] > start)
    print("PASS: App consumed the virtual rotary input and produced an ILI9341 frame")
    print("Frame SHA-256:", hashlib.sha256(raw).hexdigest())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "run", "test"))
    try:
        {"build": build, "run": run, "test": test}[parser.parse_args().action]()
    except KeyboardInterrupt:
        pass
    except (OSError, KeyError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"StreamTx Product: {error}")
