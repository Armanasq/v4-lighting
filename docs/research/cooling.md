# What pumps and fans do while an app lights a cooler or hub

Read on 25 December 2026, before any of these drivers was written. No device was at hand: everything here is from sources, nothing was measured by this project. A second reader who had not made the table checked it against the sources; the cells he found wrong or too sure are corrected here.

How sure a cell is: **T** somebody measured it on a real device and wrote it down. **C** it follows from the code of a program that people use (which messages exist, and which are not sent). **?** no source. "Same" means the same as the cell on its left.

| Protocol | Only opened, asked | While colors come | App ends | App crashes, or is killed | Verdict |
|---|---|---|---|---|---|
| Thermaltake Riing Plus hub (264a:1fa5 to 1fb5) | **T** `fe 33` changes neither fan speed nor light: one hub, 1fa5, firmware 2.0.3, that was awake already [1]. The other numbers, and the first `fe 33` after power comes on: **C** | **C** speed has its own message, `32 51`, that is not sent; a hub holds the speed it was told last [1][2] | **C** same | same | light |
| Thermaltake Riing Quad and Trio hubs (264a:2260 to 2270, 232b, 2135 to 2145) | `fe 33` wakes them as it does the Riing Plus hub [2][3][4]. What it does to their fans: **?** | **C** speed is the same `32 51` [2][4], not sent | lights go back to the rainbow within seconds [3][4]; whether the speed goes back too: **?** | same | not enough known: one owner has to read `33 51` before and after `fe 33`, and after ten quiet seconds |
| DeepRGB, Airgoo, YICO, NEEDMAX, JPU light hubs (2486, 2023, 1368, without an F in the name) | **C** nothing is sent | **C** no message for fans in the source [5], and shops name no fan plugs for the AG-DRGB08 and 16 | **T** the hub's own light comes back after about 0.5 s, on one 2486:3216 [30]. The others: **C** OpenRGB repeats every 0.5 s [5] | same | light |
| The same makers' hubs with fan plugs (2486:3616, 3628, 3636, 3f16, 3f28, 3217, 3229, 3232, and 2023:1408) | nothing | **?** Fans have their own messages, `00 30 33`, on the same interface, and one of them (`F0`) changes fans and light together [31]. Each fan output follows the board, a fixed speed or the program, as stored [31]. A shop calls the speed of the AG-F8-DRGB08 "synchronous", from the board [6]. Nobody read a fan's speed while colors came | **T** a speed that a program renews falls back to about 1000 rpm within 15 s, one 3217 [31]. After colors: **?** | same | not enough known |
| NZXT Kraken X42 to X72 (1e71:170e), M22 (1715) | **C** nothing that changes it: status comes by itself [7]. Never copy liquidctl's `initialize`: it resets the fan and pump profiles | **C** speeds have their own message `02 4d`, light `02 4c` [7]; what is set stays while it has power [8]. The M22 lets nobody set its pump [8] | **C** same [8] | same | light |
| NZXT Kraken X53 to X73 (1e71:2007, 2014) | **C** `10 01` and `20 03` only ask [9] | **C** pump has `72`, light `22` and `2a` [9]; the pump curve runs in the cooler by its own water sensor [9][10]. "Can get confused when hammered" with messages [9]: keep a pause | **C** same: settings stay while it has power [11] | same | light |
| NZXT RGB Controller (1e71:2012, 2021) | **C** as above | drives no fan: "fan speed is controlled externally" [12] | same | same | light |
| NZXT RGB & Fan and Control Hub (1e71:2011, 2019, 201f, 2022), NZXT boards (2005, 200b, 201b), Kraken 2024 (3012, 3014) | **C** `10 01` and `20 03` only ask; never `60 03`: it looks for fans anew and resets their speed [13] | **?** and how to light: OpenRGB and liquidctl disagree, or only one knows it | ? | ? | not enough known |
| NZXT HUE+ generation Smart Device (1e71:1714) | `01 5c` looks for fans anew; whether they change speed then: **?** | **C** speed `02 4d`, light `02 4b` [14] | **C** stays while it has power [14] | same | not enough known |
| Corsair Lighting Node Pro, Core, LS100, LT100, Spec Omega (1b1c:0c0b, 0c1a, 0c1e, 0c23, 1d04) | Pro and Core "do not have any fans to control" [15]; the others: **C** no program has a fan message for them | same | lights go back after 20 s [16] | same | light; never 34, 35, 37 while streaming: those are the effects it keeps |
| Corsair Commander Pro, Obsidian 1000D (1b1c:0c10, 1d00) | **C** `02` only asks | **C** fans follow the curve in the device [15], but the device answers every message, and Linux's own driver `corsair-cpro` takes any report that comes while it waits for one, up to 300 ms, whoever asked [17]. A wrong temperature or speed then reaches the program that rules the fans | same | same | **blocked** wherever that driver holds the device, which is the normal case on Linux |
| Corsair H60i to H150i Platinum, RGB PRO XT, Elite (1b1c:0c17, 0c18, 0c19, 0c20, 0c21, 0c22, 0c29, 0c2d, 0c35, 0c36, 0c37, 0c40, 0c41) | **C** one question, command 0 with `FF`, which liquidctl's `get_status` sends each time it reads the speeds [18]. The speeds themselves are command 0 with `14` | **C** speeds are commands 0 and 3 with `14` as first data [18][19]. Command 3 is also a light set-up message: only the exact known tables may go out, never one made by a program. Fan profiles run in the cooler by its own water sensor [18]. Messages less than 5 ms apart lock it up [16]. What the fans do after power-on when nobody ever set them: **?**, and light changes nothing about that | **C** same | same; the last color stays **C** | light, at least 5 ms between messages |
| Corsair Commander Core, Core XT, Duo, iCUE Link (1b1c:0c1c, 0c1d, 0c2a, 0c32, 0c3c, 0c3d, 0c3e, 0c56, 0c3f) | nothing, but color needs software mode `01 03 00 02` [20] | **T** stored curves do not run in software mode [21] | back to hardware mode | back after about 30 s [21], one source | **blocked**; lighting them means ruling the fans too, which is another program |
| Lian Li UNI hub SL (0cf2:a100), SL V2 (a103, a105), AL V2 (a104) | **C** nothing is sent | **C** speed is `2x`, and following the board `10 31` (SL) or `10 62` (V2); light uses other numbers [22][23]. `10` is also the effect of port 0, so an effect numbered 31, 42 or 62 would be a fan message: only the steady effect may go out | **T** a100 at full speed: held after a clean end [24]. All else **C** | **C** same [22] | light |
| Lian Li UNI hub AL (a101), SL Infinity (a102) | **C** same; following the board is `10 42` (AL), `10 62` (Infinity) [22] | same | same | same | not enough known: nobody wrote down the size of their reports, and wrong sizes are thrown away in silence [25] |
| Lian Li Strimer Plus (0cf2:a200) | a cable, no fans [23] | same | same | same | light |
| Lian Li GA II Trinity (0416:7371, 7373) | pump and fans have their own messages on the same interface in the sister GA II LCD [26]; for the Trinity: **?** | **?** | ? | ? | not enough known |
| Cooler Master ARGB, small ARGB, A1, A1 Mini, RGB controllers (2516:1011, 1000, 0173, 01c9, 01cb, 004f) | **C** no message for fans, but the reset `b1` knows a kind "fan": never sent [27] | same | A1: leave the live mode with `80 01 02 00` | A1: light after a crash **?** | light for some, see families |
| AMD Wraith Prism (2516:0051) | light only: the fan's plug is on the board [28]. It is asked for its firmware | same | same | same | light |
| SRGBmods Pico (16d0:1123) | light only [29] | same | own light after 10 s [29] | same | light |
| EK Loop Connect (0483:5750) | runs fans and a pump; no source on them. The number is an example number of the chip's maker, others use it too | ? | ? | ? | not enough known |
| Gigabyte ATC800 (1044:7a42), Castor3 (0414:7a5e), Cryorig H7 (1e71:1712) | ? | OpenRGB is the only source, and says nothing of fans or pump | ? | ? | not enough known |
| Zalman Z Sync (1c57:7ed0) | - | firmware 0.7.1 locks up when modes change (safety/pc.json) | - | - | **blocked** |

## Sources

1. github.com/djffkfl365/riing-rs 240076ed, docs/design/0002-protocol.md and 0003-lighting-and-devices.md, "Hardware results (2026-11-29)", on one hub 264a:1fa5: "Does `fe 33` reset fan speed? no, 50 % stayed 50 %".
2. github.com/MoshiMoshi0/TTController 724a7392, Plugins/Controllers/TTController.Plugin.RiingPlusController, RiingQuadController and RiingTrioController: Init, SetSpeed, SetRgb. Issue 125 there: saving (`32 53`) freezes a Riing Quad hub. Issue 64: on a Riing Trio a steady color goes back to the rainbow after a few seconds.
3. OpenRGB a4d6ce27, Controllers/ThermaltakeRiingController.
4. github.com/MillsAirCode/thermaltake-ledfanbox, thermaltake_ledfanbox.py: 264a:232b, speed `32 51`, "controller reverts after ~3s".
5. OpenRGB a4d6ce27, Controllers/DRGBController.
6. Newegg 1WK-01MC-00002, Airgoo AG-F8-DRGB08, by search extract only.
7. liquidctl 292dc561, liquidctl/driver/kraken2.py; OpenRGB, Controllers/NZXTKrakenController.
8. liquidctl, docs/kraken-x2-m2-guide.md lines 10 and 18.
9. liquidctl, liquidctl/driver/kraken3.py.
10. Linux 6.12, Documentation/hwmon/nzxt-kraken3.rst.
11. liquidctl, docs/kraken-x3-z3-guide.md line 8.
12. liquidctl, docs/nzxt-hue2-guide.md line 52.
13. Linux 6.12, drivers/hwmon/nzxt-smart2.c: "fan detection resets pwm values"; liquidctl, smart_device.py lines 431 to 442, 535 and 536.
14. liquidctl, docs/nzxt-smart-device-v1-guide.md lines 14 and 28, liquidctl/driver/smart_device.py.
15. liquidctl, docs/corsair-commander-guide.md lines 71 to 105.
16. OpenRGB, CorsairLightingNodeController.cpp lines 30 to 60; CorsairHydroPlatinumController.cpp, SendColors.
17. Linux 6.12, drivers/hwmon/corsair-cpro.c, ccp_raw_event() and send_usb_cmd(), and its table of devices.
18. liquidctl, liquidctl/driver/hydro_platinum.py and docs/corsair-platinum-pro-xt-guide.md.
19. OpenLinkHub, src/devices/elite.
20. OpenRGB, CorsairCommanderCoreController and CorsairICueLinkController; OpenLinkHub, src/devices/cc, ccxt, lsh.
21. github.com/matteodevenuto/omarchy-corsair-cooling: "Fan curves stored on the controller only run in hardware mode"; github.com/Lolig4/neorgb.
22. github.com/Fallstop/w-connect, docs/protocol.md and docs/extended-protocol-evidence.md.
23. github.com/ronaldorcampos/louver, louver/devices.py (AL V2 and Strimer Plus, on real ones).
24. github.com/Fallstop/w-connect, docs/validation.md.
25. github.com/artemistomaras/lianli-unihub-rgb, README: a105 declares 352 bytes and throws shorter reports away (OpenRGB issue 5539).
26. liquidctl, docs/developer/protocol/lian_li_ga-2-lcd.md; OpenRGB, LianLiGAIITrinityController.
27. OpenRGB, Controllers/CoolerMasterController, CMARGBController, CMSmallARGBController, CMARGBGen2A1Controller, CMRGBController.
28. OpenRGB, Controllers/AMDWraithPrismController; github.com/gfduszynski/cm-rgb, cm_rgb/ctrl.py. The board's fan plug: shop and forum texts only.
29. OpenRGB, Controllers/SRGBmodsController/SRGBmodsPicoController.
30. github.com/murdarch/airgoo-led-driver f5f7635c, airgoo.py and CLAUDE.md, tried by its author on one AG-DRGB16. Added after the second reader's check.
31. github.com/Rin010/FanControl.DRGB 2f9e2ebd, docs/protocol.md and VALIDATION.zh-CN.md, measured on one U16 V5F (2486:3217, firmware 0.9.212.38). Added after the second reader's check.
