/* The graphics cards that bus_light.c may touch, and nothing else: PCI vendor and device, maker and model of the card, the address of its light
 * chip on its own bus, its family. The numbers are from OpenRGB a4d6ce2 (GPL-2.0-or-later), Controllers/AsusAuraGPUController/
 * AsusAuraGPUControllerDetect.cpp, GalaxGPUController/GalaxGPUControllerDetect.cpp (address 23) and PalitGPUController/PalitGPUControllerDetect.cpp
 * (address 08, only cards of Palit: the two of Gainward don't say "PALIT"). tests/bus_check.py compares them with that source and with
 * v4/devices/products/makers. */
CARD(0x10de, 0x1c81, 0x1043, 0x85d8, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1050 Gaming OC */
CARD(0x10de, 0x1c82, 0x1043, 0x8611, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1050 Ti Gaming */
CARD(0x10de, 0x1c82, 0x1043, 0x85cd, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1050 Ti Gaming OC */
CARD(0x10de, 0x1c82, 0x1043, 0x85d1, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1050 Ti Gaming OC */
CARD(0x10de, 0x1c03, 0x1043, 0x85a4, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1060 Gaming */
CARD(0x10de, 0x1c03, 0x1043, 0x85ac, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1060 Gaming */
CARD(0x10de, 0x1c03, 0x1043, 0x865b, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1060 Gaming */
CARD(0x10de, 0x1b81, 0x1043, 0x8598, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1070 Gaming */
CARD(0x10de, 0x1b81, 0x1043, 0x8599, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1070 Gaming OC */
CARD(0x10de, 0x1b81, 0x1043, 0x85a2, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1070 OC */
CARD(0x10de, 0x1b82, 0x1043, 0x861d, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1070 Ti Gaming */
CARD(0x10de, 0x1b82, 0x1043, 0x861e, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1070 A8G Ti Gaming */
CARD(0x10de, 0x1b80, 0x1043, 0x8592, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 Gaming OC */
CARD(0x10de, 0x1b80, 0x1043, 0x85aa, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 A8G Gaming */
CARD(0x10de, 0x1b80, 0x1043, 0x85f9, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 Gaming OC */
CARD(0x10de, 0x1b80, 0x1043, 0x85e8, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 Gaming OC 11Gbps */
CARD(0x10de, 0x1b06, 0x1043, 0x85eb, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 Ti Gaming */
CARD(0x10de, 0x1b06, 0x1043, 0x85f1, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 Ti Gaming */
CARD(0x10de, 0x1b06, 0x1043, 0x85ea, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 Ti Gaming OC */
CARD(0x10de, 0x1b06, 0x1043, 0x85e4, 0x29, ASUS) /* ASUS ROG STRIX GeForce GTX 1080 Ti Gaming OC */
CARD(0x10de, 0x1b06, 0x1043, 0x85ec, 0x29, ASUS) /* ASUS ROG Poseidon GeForce GTX 1080 Ti */
CARD(0x10de, 0x2187, 0x1043, 0x8750, 0x2a, ASUS) /* ASUS ROG STRIX GeForce GTX 1650 SUPER A4G Gaming */
CARD(0x10de, 0x2187, 0x1043, 0x874f, 0x2a, ASUS) /* ASUS ROG STRIX GeForce GTX 1650 SUPER Gaming OC */
CARD(0x10de, 0x21c4, 0x1043, 0x8752, 0x2a, ASUS) /* ASUS ROG STRIX GeForce GTX 1660 SUPER Gaming OC */
CARD(0x10de, 0x21c4, 0x1043, 0x8754, 0x2a, ASUS) /* ASUS ROG STRIX GeForce GTX 1660 SUPER Gaming */
CARD(0x10de, 0x2182, 0x1043, 0x86a5, 0x2a, ASUS) /* ASUS ROG STRIX GeForce GTX 1660 Ti Gaming OC */
CARD(0x10de, 0x1f08, 0x1043, 0x8690, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 Gaming */
CARD(0x10de, 0x1f08, 0x1043, 0x868f, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 A6G Gaming */
CARD(0x10de, 0x1f08, 0x1043, 0x868e, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 Gaming OC */
CARD(0x10de, 0x1f08, 0x1043, 0x86d2, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 Gaming OC */
CARD(0x10de, 0x1f08, 0x1043, 0x86d3, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 EVO Gaming */
CARD(0x10de, 0x1f08, 0x1043, 0x880b, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 EVO V2 Gaming */
CARD(0x10de, 0x1e89, 0x1043, 0x8775, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 EVO Gaming OC */
CARD(0x10de, 0x1f06, 0x1043, 0x8730, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 SUPER Gaming */
CARD(0x10de, 0x1f47, 0x1043, 0x8703, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 SUPER A8G EVO Gaming */
CARD(0x10de, 0x1f06, 0x1043, 0x86fb, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 SUPER Gaming OC */
CARD(0x10de, 0x1f47, 0x1043, 0x8702, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 SUPER Gaming */
CARD(0x10de, 0x1f06, 0x1043, 0x86fc, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 SUPER A8G Gaming */
CARD(0x10de, 0x1f06, 0x1043, 0x86fd, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2060 SUPER A8G Gaming */
CARD(0x10de, 0x1f07, 0x1043, 0x8671, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 A8G Gaming */
CARD(0x10de, 0x1f07, 0x1043, 0x8670, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 Gaming OC */
CARD(0x10de, 0x1f02, 0x1043, 0x8796, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 Gaming */
CARD(0x10de, 0x1ec7, 0x1043, 0x86ff, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 SUPER A8G Gaming */
CARD(0x10de, 0x1e84, 0x1043, 0x8728, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 SUPER A8G Gaming */
CARD(0x10de, 0x1e84, 0x1043, 0x8706, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 SUPER A8G Gaming */
CARD(0x10de, 0x1e84, 0x1043, 0x8729, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 SUPER Gaming OC */
CARD(0x10de, 0x1e84, 0x1043, 0x8707, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 SUPER Gaming */
CARD(0x10de, 0x1e84, 0x1043, 0x8727, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2070 SUPER Gaming OC */
CARD(0x10de, 0x1e82, 0x1043, 0x867f, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 Gaming */
CARD(0x10de, 0x1e87, 0x1043, 0x8660, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 A8G Gaming */
CARD(0x10de, 0x1e87, 0x1043, 0x865f, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 Gaming OC */
CARD(0x10de, 0x1e87, 0x1043, 0x8661, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 V2 Gaming OC */
CARD(0x10de, 0x1e81, 0x1043, 0x8712, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 SUPER A8G Gaming */
CARD(0x10de, 0x1e81, 0x1043, 0x8711, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 SUPER Gaming OC */
CARD(0x10de, 0x1e81, 0x1043, 0x876b, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 SUPER White OC */
CARD(0x10de, 0x1e04, 0x1043, 0x8687, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 Ti Gaming */
CARD(0x10de, 0x1e07, 0x1043, 0x866c, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 Ti Gaming */
CARD(0x10de, 0x1e07, 0x1043, 0x866b, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 Ti A11G Gaming */
CARD(0x10de, 0x1e07, 0x1043, 0x866a, 0x2a, ASUS) /* ASUS ROG STRIX GeForce RTX 2080 Ti Gaming OC */
CARD(0x10de, 0x2489, 0x1043, 0x87c6, 0x2a, ASUS) /* ASUS TUF GeForce RTX 3060 Ti Gaming OC */
CARD(0x1002, 0x687f, 0x1043, 0x0555, 0x29, ASUS) /* ASUS AREZ STRIX Radeon RX Vega 56 Gaming OC */
CARD(0x1002, 0x687f, 0x1043, 0x04c4, 0x29, ASUS) /* ASUS ROG STRIX Radeon Vega 64 */
CARD(0x1002, 0x67df, 0x1043, 0x04b0, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 470 Gaming OC */
CARD(0x1002, 0x67df, 0x1043, 0x04fd, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 480 Gaming */
CARD(0x1002, 0x67df, 0x1043, 0x04fb, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 480 Gaming OC */
CARD(0x1002, 0x67ff, 0x1043, 0x04bc, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 560 Gaming */
CARD(0x1002, 0x67ff, 0x1043, 0x04be, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 560 Gaming */
CARD(0x1002, 0x67df, 0x1043, 0x04c2, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 570 Gaming OC */
CARD(0x1002, 0x67df, 0x1043, 0x0588, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 570 Gaming OC */
CARD(0x1002, 0x67df, 0x1043, 0x0517, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 580 Gaming OC */
CARD(0x1002, 0x67df, 0x1043, 0x0519, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 580 Gaming TOP */
CARD(0x1002, 0x67df, 0x1043, 0x056a, 0x29, ASUS) /* ASUS ROG STRIX Radeon RX 590 Gaming */
CARD(0x1002, 0x731f, 0x1043, 0x04ec, 0x2a, ASUS) /* ASUS ROG STRIX Radeon RX 5600 XT Gaming OC */
CARD(0x1002, 0x731f, 0x1043, 0x04e4, 0x2a, ASUS) /* ASUS ROG STRIX Radeon RX 5700 Gaming OC */
CARD(0x1002, 0x731f, 0x1043, 0x04e2, 0x2a, ASUS) /* ASUS ROG STRIX Radeon RX 5700 XT Gaming OC */
CARD(0x1002, 0x731f, 0x1043, 0x05c1, 0x2a, ASUS) /* ASUS ROG STRIX Radeon RX 5700 XT Gaming OC */
CARD(0x1002, 0x731f, 0x1043, 0x05c3, 0x2a, ASUS) /* ASUS ROG STRIX Radeon RX 5700 XT Gaming OC */
CARD(0x10de, 0x1f02, 0x10de, 0x12fe, 0x23, GALAX) /* KFA2 GeForce RTX 2070 EX */
CARD(0x10de, 0x1f07, 0x10de, 0x12ff, 0x23, GALAX) /* KFA2 GeForce RTX 2070 OC */
CARD(0x10de, 0x1e84, 0x10de, 0x139f, 0x23, GALAX) /* GALAX GeForce RTX 2070 SUPER EX Gamer Black */
CARD(0x10de, 0x1e82, 0x10de, 0x12b0, 0x23, GALAX) /* KFA2 GeForce RTX 2080 EX OC */
CARD(0x10de, 0x1e81, 0x10de, 0x13a1, 0x23, GALAX) /* KFA2 GeForce RTX 2080 SUPER EX OC */
CARD(0x10de, 0x1e04, 0x10de, 0x1323, 0x23, GALAX) /* KFA2 GeForce RTX 2080 Ti EX OC */
CARD(0x10de, 0x2484, 0x10de, 0x146b, 0x23, GALAX) /* GALAX GeForce RTX 3070 1-Click OC */
CARD(0x10de, 0x2206, 0x10de, 0x1455, 0x23, GALAX) /* GALAX GeForce RTX 3080 SG */
CARD(0x10de, 0x1c03, 0x10de, 0x1c03, 0x08, PALIT) /* Palit GeForce GTX 1060 */
CARD(0x10de, 0x1b81, 0x10de, 0x1b81, 0x08, PALIT) /* Palit GeForce GTX 1070 */
CARD(0x10de, 0x1b82, 0x10de, 0x1b82, 0x08, PALIT) /* Palit GeForce GTX 1070 Ti */
CARD(0x10de, 0x1b80, 0x10de, 0x1b80, 0x08, PALIT) /* Palit GeForce GTX 1080 */
CARD(0x10de, 0x1b06, 0x10de, 0x1b06, 0x08, PALIT) /* Palit GeForce GTX 1080 Ti */
