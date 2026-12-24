#!/bin/sh
# Starts diyHue with three lamps that exist only in its memory. Runs in its own image, see tests/network_check.py.
mkdir -p config
cat > config/lights.yaml <<'Y'
"1": {name: Left, modelid: LCT015, protocol: dummy, protocol_cfg: {}}
"2": {name: Right, modelid: LCT015, protocol: dummy, protocol_cfg: {}}
"3": {name: Shelf, modelid: LCT015, protocol: dummy, protocol_cfg: {}}
Y
cat > config/groups.yaml <<'Y'
"1": {type: Entertainment, name: Desk area, lights: ["1", "2"], locations: {"1": [{x: -0.5, y: 0.2, z: 0}], "2": [{x: 0.5, y: 0.2, z: 0}]}}
Y
exec python3 -u HueEmulator3.py --docker
