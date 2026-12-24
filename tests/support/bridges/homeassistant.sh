#!/bin/sh
# Starts Home Assistant with its own demonstration lights. Runs in its own image, see tests/network_check.py.
mkdir -p /tmp/ha
cat > /tmp/ha/configuration.yaml <<'Y'
homeassistant: {name: Test home}
api:
config:
demo:
onboarding:
websocket_api:
zeroconf:
Y
exec python3 -m homeassistant -c /tmp/ha
