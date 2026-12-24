"""A profile from colors for all lights, as RoomLight.match() finds them for a wall that somebody wants in a color."""
import numpy as np

from ..core.looks import LAYERS
from ..engine.room_light import linear


def layers(frames, devices, most=LAYERS):
    """One layer for each color in `frames`, {device id: rows x columns x 3 bytes}. A profile has no room for more than `most`
    of them, so until they fit the two are joined that change the light the least. What is black needs none."""
    lit = {}
    for device in devices:
        cells = np.frombuffer(frames.get(device.id, b""), np.uint8).reshape(-1, 3)
        for led in device.leds if len(cells) else ():
            color = tuple(cells[led.row * device.columns + led.column].tolist())
            if any(color):
                lit.setdefault(color, {}).setdefault(device.id, []).append([led.row, led.column])
    light = np.array([linear(r << 16 | g << 8 | b) for r, g, b in lit]).reshape(-1, 3)
    many = np.array([float(sum(map(len, group.values()))) for group in lit.values()])
    groups = [[group] for group in lit.values()]
    while len(groups) > most:
        cost = ((light[:, None] - light) ** 2).sum(2) * many[:, None] * many / (many[:, None] + many)  # Ward 1963
        np.fill_diagonal(cost, np.inf)
        a, b = sorted(divmod(int(cost.argmin()), len(groups)))
        light[a] = (light[a] * many[a] + light[b] * many[b]) / (many[a] + many[b])
        many[a] += many[b]
        groups[a] += groups.pop(b)
        light, many = np.delete(light, b, 0), np.delete(many, b)
    result = []
    for color, joined in zip((light.clip(0, 1) ** (1 / 2.2) * 255 + .5).astype(int).tolist(), groups):
        where = {}
        for group in joined:
            for device, cells in group.items():
                where.setdefault(device, []).extend(cells)
        result.append({"pattern": "sync", "colors": [color[0] << 16 | color[1] << 8 | color[2]],
                       "lights": [{"device": device, "cells": sorted(cells)} for device, cells in where.items()]})
    return result
