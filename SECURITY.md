# Security

## Supported versions

Only the newest release gets fixes.

## Report a vulnerability

Please do not open a public issue. Use **Report a vulnerability** on the
[Security tab](https://github.com/Armanasq/v4-lighting/security) of the repository, which only the maintainer can read. Say what you did,
what happened and what you expected. You should hear back within two weeks. This is a project of one person, so there is no bounty.

## What matters most here

- The parts that run as root on Linux: `v4/system/setup-root.sh`, the rules it installs and the helpers for the mouse and for Bluetooth.
- Anything a device or a light on the network can send that makes the app run code, read files or crash in a way that can be steered.
- A way for another user of the computer to change what the app does.
- A message to a device that is not on a driver's list.
