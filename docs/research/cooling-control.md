# Temperatures and speeds: how coolers, fans, pumps and power supplies are read and set

Read on 28 December 2026, before any driver for speeds was written. No device was at hand: everything here is from sources, nothing was measured by this project. What an app that only lights a device does to its fans is in `cooling.md`; this file is about ruling them. After writing, about 40 cells were read again against the sources by the same reader: 2 were wrong and 4 left something out, all corrected here. The other cells were read once, so read a row again in its source before building on it.

How sure a cell is: **T** somebody saw it on a real device and wrote it down. **C** it follows from the code of a driver or program that people use. **G** it stands in the guide that comes with such a program, without a measurement. **I** our own conclusion from the sources. **?** no source: unknown. A mark holds until the next one in the same cell. Numbers in brackets are the sources at the end, with lines after the colon. All numbers in messages are hexadecimal unless a unit follows; BE and LE say which byte comes first.

**hwmon** is the Linux kernel's way to show temperatures and speeds as files under `/sys/class/hwmon`. Where a kernel driver exists, the app should use these files and send no message of its own: the kernel driver has the device already, knows its pauses, and two programs that both wait for an answer take each other's. Reading needs no rights. Writing `pwm1` needs root, so the app needs a small helper for it, as it has for the mouse.

## The table, part 1: messages

| No. | Family (USB numbers) | Kernel driver, first version | Reading | Setting a speed |
|---|---|---|---|---|
| 1 | NZXT Kraken X53 to X73 (1e71:2007, 2014), Z53 to Z73 (3008), 2023 (300e), 2023 Elite (300c), 2024 Elite (3012) | **C** `nzxt-kraken3`, 6.9; all six numbers are in 7.4 [1:24-29], when each came in: **?**. 3014 (2024 Plus) only in liquidctl [2:609-620] | **C** report `75`: water at bytes 15 and 16 (tenths), pump rpm 17-18 LE, pump duty 19; from the Z on fan rpm 23-24 LE, fan duty 25 [1:42-52]. The X sends it by itself, the others when asked with `74 01` [1:64] | **C** `72`, channel (1 pump, 2 fan), two bytes that depend on the model, then 40 duties for 20 to 59 °C [1:59-73, 354-377]. Always a whole curve; a fixed speed is a flat curve whose last point is 100 % [1:396-401] |
| 2 | NZXT Kraken X42 to X72 (1e71:170e); M22 (1715) | **C** `nzxt-kraken2`, 5.13, reads only [4] | **C** report by itself: water bytes 1 and 2, fan rpm 3-4 BE, pump rpm 5-6 BE [5:149-151] | **C** `02 4d`, channel and step, temperature, duty; steps from `80` for the fan and from `C0` for the pump [5:34-37, 240-251]. Curves need firmware 3 or later [5:275]. M22: no setting [6] |
| 3 | NZXT Smart Device V2, RGB & Fan Controller (1e71:2006, 200d, 200f, 2009, 200e, 2010, 2011, 2019, 2020) | **C** `nzxt-smart2`, 5.17 [7:792-800] | **C** report `67 02`: kind of fan from byte 16, rpm from 24 LE, duty from 40; `67 04`: voltage and current [7:94-124] | **C** `62 01`, one bit per channel, eight duties [7:156-171] |
| 4 | NZXT RGB & Fan Controller 201f; Control Hub (1e71:2022); H1 V2 (2015) | **C** none in 7.4 | **C** 201f as no. 3 [8:439, 567-578]. H1 V2 also has `75 02` with the pump's rpm, reading only [8:672-702] | **C** 201f as no. 3; Control Hub `62 01`, bits, five duties [9:384-390] |
| 5 | NZXT Smart Device (1e71:1714), Grid+ V3 (1711) | **C** none in 7.4 | **C** report: rpm bytes 3-4, volts 7-8, amperes 9-10, channel in 15 [8:310-327] | **C** `02 4d`, channel, `00`, duty [8:389-390] |
| 6 | Corsair Commander Pro (1b1c:0c10), Obsidian 1000D (1d00) | **C** `corsair-cpro`, 5.9 | **C** `10` which sensors are there, `11` temperature (hundredths, BE), `12` voltage, `20` which fans, `21` rpm, `22` duty [10:33-77] | **C** `23` channel, percent; `24` channel, rpm [10:33-77]; `25` curve of six points, which only liquidctl sends [11] |
| 7 | Corsair HXi and RMi power supplies (1b1c:1c03 to 1c0d, 1c1e, 1c1f, 1c23, 1c27) | **C** `corsair-psu`, 5.11, reads only [12:875-889] | **C** `8D`, `8E` temperatures, `90` fan rpm, `3B` fan duty, `F0` fan mode, voltages and currents [12:60-81] | **C** `F0 01`, then `3B` and the duty [13:273-279] |
| 8 | NZXT E500, E650, E850 power supplies (7793:5911, 5912, 2500) | **C** none in 7.4 | **C** at least 2.5 ms between bytes asked for, and three tries [14] | no message known |
| 9 | Aquacomputer Octo (0c70:f011), Quadro (f00d), Aquaero (f001) | **C** `aquacomputer_d5next`, 5.15; Octo 5.19, Quadro 6.0 [16] | **C** report `01` once a second [15] | **C** read the whole set of settings (feature report `03`), change the percent (hundredths, BE), new checksum, write all back, then a second report `02`; 200 ms between two [15:71-81, 694-727]. The Aquaero has `0B` and `06` in place of `03` and `02` [15:69, 84] |
| 10 | Aquacomputer D5 Next pump (0c70:f00e) | **C** same driver, 5.15 [16] | **C** as no. 9 | **C** as no. 9; pump at `97`, fan at `42` [15:166] |
| 11 | Aquacomputer Farbwerk, Farbwerk 360, flow and leak sensors, Aquastream (0c70:f00a, f010, f012, f003, f014, f0b6, f00b, f0bd) | **C** same driver, Farbwerk 360 since 5.18 [16] | **C** same driver, reads only [15] | no message known |
| 12 | ASUS ROG Ryujin II (0b05:1988), III (1bcb, 1ade, 1ada, 1aa2) | **C** `asus_rog_ryujin`, 6.9; the III are in 7.4, since when: **?** | **C** `EC 99` water, pump and fan rpm; `EC 9A` duty; `EC A0`, `A1` the fan controller [17:67-88] | **C** `EC 1A`, source, pump, fan in percent; `EC 21 00 00` and a duty of 0 to 255 [17:67-88] |
| 13 | ASUS ROG Ryuo I 240 (0b05:1887) | **C** none in 7.4 | none known | **C** `EC 2A` and a duty for the fans [18] |
| 14 | Gigabyte Aorus Waterforce X 240, 280, 360 (1044:7a4d) | **C** `gigabyte_waterforce`, 6.8, reads only | **C** `99 DA`; water at byte 0D, fan and pump rpm [19] | the kernel driver has none |
| 15 | Arctic fan controller (3904:f001) | **C** `arctic_fan_controller`, 7.2 | **C** rpm of ten fans [20] | **C** report `01` and ten percents, always all ten; the device answers with report `02` [20:255-272] |
| 16 | Corsair H60i to H150i Platinum, PRO XT, Elite (1b1c:0c17 to 0c22, 0c29, 0c35 to 0c37, 0c40, 0c41) | **C** none in 7.4 | **C** `3F`, counter and feature, `FF`, checksum at the end [21:376-396]. Water bytes 7 and 8, fan duty and rpm 14-16, 21-23, 42-44, pump 28-30 [21:240-251] | **C** the same frame with `14`: kind and duty or curve of both fans and the pump's mode, all in one message [21:47-81, 398-435]. The third fan has feature 3 |
| 17 | Asetek 690LC: EVGA CLC, old NZXT Kraken (2433:b200), Corsair H80i GT to H115i (1b1c:0c02, 0c03, 0c07 to 0c0a) | **C** none in 7.4. Not a HID device: needs libusb, and on Windows another driver | **C** asked with `14 00 00 00`: water bytes 10 and 14, fan rpm 0-1 BE, pump rpm 8-9 BE [22:211-219] | **C** pump `13` and `32` to `42` for 50 to 100 % [22:39-49, 287-294]; fan `11 00`, six temperatures, six duties [22:261-271] |
| 18 | Corsair Hydro PRO (Asetek Pro; 1b1c:0c12, 0c13, 0c15) | **C** none in 7.4, not a HID device | **C** `A9` water, `41` fan rpm, `31` pump rpm, `33` pump mode [23] | **C** `32` pump mode (0, 1, 2), `40` fan curve of 7 points, `42` fan duty [23] |
| 19 | Corsair H110i GT (CoolIT; 1b1c:0c04) | **C** none in 7.4 | **C** registers. The code has visible mistakes: the top speed is always read from fan 0 [24:344], and the two bytes of an rpm are made with % 255 and a wrong shift [24:357-358] | **C** pump at one of two rpm, 2350 or 2950 [24:55-56, 398-411] |
| 20 | Corsair Commander Core, Core XT, ST, iCUE Link (1b1c:0c1c, 0c2a, 0c32, 0c3f) | **C** none in 7.4 | **C** software mode `01 03 00 02` first, then named channels | **C** the hardware curves `60 6d`, `61 6d`, `62 6d`, which the device keeps [25]. OpenLinkHub uses software mode instead [31] |
| 21 | Lian Li GA II LCD (0416:7395) | **C** none in 7.4 | **C** `01 81`: fan rpm bytes 0-1 BE, pump rpm 2-3 BE, water 5 and 6 [26:306-337] | **C** `8A` pump, `8B` fan, 0 to 100 [26:69-72, 160-169] |
| 22 | Lian Li UNI hubs (0cf2:a100 to a105) | **C** none in 7.4 | **C** input report `E0`, rpm BE from byte 1, on the V2 from byte 2 [27:138-183] | **C** `E0`, `20` and channel, `00`, a byte made from the percent by a formula per model [27:133, 194-211] |
| 23 | MSI MPG Coreliquid K360 (0db0:b130), two more on trial (ca00, ca02) | **C** none in 7.4 | **C** `D0 31`: rpm LE from byte 2, duty from 16; no water temperature [28] | **C** `D0 40` duties, `D0 41` temperatures; the computer has to go on sending the processor's temperature [28:529-543] |
| 24 | Thermaltake Riing, Riing Plus, Quad, Trio hubs (264a, numbers in `cooling.md`) | **C** none in 7.4 | **C** `33 51`, port: duty and rpm LE [29][30:72-76] | **C** `32 51`, port, `01`, percent [29]; for the oldest Riing `03` in place of `01` [29] |
| 25 | Everything else the kernel shows with a `pwm` file: fan plugs of mainboards, graphics cards, notebooks | one driver per chip; they were not read here | **C** `fanN_input`, `tempN_input` [33] | **C** `pwmN_enable` 1, then `pwmN` 0 to 255 [33:345-354]. The kernel does not know whether a fan or a pump is on the plug **I** |

## The table, part 2: what can go wrong

"Lowest" is the lowest speed that a source sets or names. It is not a promise that the pump cools enough there.

| No. | Lowest, pump | Lowest, fan | Kept in the device? | App ends or crashes | Computer sleeps | Danger |
|---|---|---|---|---|---|---|
| 1 | **C** 20 %, the kernel raises anything lower [1:39, 215-216], liquidctl too [2:57-72] | **C** 0 [2:57-72] | **G** as long as it has power, even with the computer off [3:8] | **I** same: the curve runs in the cooler by its own water sensor, and the kernel driver changes nothing when it is removed [1:985-994] | **C** the driver wakes it again but does not write the curve back [1:839-848]; liquidctl asks for `initialize` after sleep [2:687-690] | **C** `FF FF` as water means a fault; the driver asks "is SATA power connected?" [1:754-756]. **C** "can get confused when hammered" [2:364-370]. **T** wrong temperature on one X63 [2, issue 172] |
| 2 | **G** 50 %; NZXT's own program does not offer 50 to 60 [6:79-84]. The code allows 0 [5:35-36] | **G** 25 % [6:79-84]; the code allows 0 | **G** while it has power [6:10] | **I** same | **?** | **C** liquidctl's `initialize` puts the curves back to the first ones [5:129-134] |
| 3 | drives no pump by design; a pump on a fan plug: **?** | **C** 1 % is about 9 V, 0 turns the fan off [7:164-169] | **?**; `60 03` puts them back [7:256] | **I** the last speed stays: no code gives it back | **C** the driver looks for the fans again, which puts the speeds back, and nobody writes the old ones [7:583-596, 707-722] | a fixed speed that stays when the program that knew the temperature is gone |
| 4, 5 | H1 V2: not settable [8] | **C** 0 [8:133] | **G** no. 5: while it has power [8, guide:14] | **I** the last speed stays | **?** | as no. 3 |
| 6 | **?** pumps may hang on it. OpenLinkHub: 50 % [31, cpro.go:1155-1175] | **C** 0 | **C** curves yes; **G** the kind of fan plug survives a restart [11, guide:43] | **I** the last speed stays; the driver gives nothing back | **C** no code for sleep in the driver; the effect: **?** | **C** another program on the same device disturbs the driver's answers (`cooling.md`) |
| 7 | none | **C** 30 % [13:42] | **?** | **I** the last fixed speed stays, which on a power supply is a danger | **C** the driver starts it again [12:865] | **C** liquidctl's `initialize` gives the fan back to the power supply, but in the same step writes the mode of the overcurrent protection, `D8` [13:179-185]. Never copy that |
| 9 | **?** a pump may hang on it | **C** 0 | **?** probably: the whole settings are written, and Aquacomputer's program always sends the second report too | **I** the last value stays | **?** | **C** a channel that follows a curve of its own takes no fixed value: the driver has no `pwm_enable`, and liquidctl changes the mode itself [16:494-500]. Every change is a write of all settings; the wear is unknown |
| 10 | **C** 0: nothing holds it back [16, guide] | **C** 0 | **?** as no. 9 | **I** as no. 9 | **?** | **C** the one pump here that a wrong `pwm1` can stop through the kernel |
| 12 | **C** 0 to 100, no floor in the kernel or liquidctl [17][18:207] | **G** the small fan needs about 10 % (II) or 30 % (III) [18] | **?** | **I** the last value stays | **C** no code for sleep; effect: **?** | **C** on the III a pump duty takes the pump away from the mainboard's plug. After power-on it reports 40 % while such a pump runs at full speed [17:328-340]. The driver has no way to give the pump back to that plug |
| 15 | **?** | **C** 0 | **C** no: 40 % after the power was gone [20:255-272] | **?** | **C** back to 40 %, the program must write again [20:255-272] | **C** one message sets all ten fans, and the driver can't ask what they are at: it takes 40 % for each one that nobody set, so setting one can slow the others [20, .rst] |
| 16 | **C** three modes, no message stops the pump [21:47-81]. OpenLinkHub raises a pump below 50 to 70 % [31, platinum.go:1868-1880] | **C** 0; OpenLinkHub 20 % | **I** curves run in the cooler by its water sensor, 100 % from 60 °C [21] | **I** same | **C** needs a new start after sleep [21:213] | **T** firmware before 1.1.0: a second fan that was stopped came back only after power was cut [21, issue 201]. One message sets everything, so what was there before must be known |
| 17 | **C** 50 % [22:39-49] | **C** 0 | **C** `21` stores, in a memory with few writes [22:36, 194-198][22, guide:104-112]. Without it: until power goes | **I** the curve goes on in the cooler | **?** | **C** one USB number for two kinds of cooler with different messages [22] |
| 18 | **C** three modes | **C** 0 | **?** | **I** goes on in the cooler | **?** | not a HID device |
| 19 | **C** 2350 rpm | **?** | **?** | **?** | **?** | mistakes in the only source |
| 20 | **C** OpenLinkHub 50 to 70 %, Titan 31 % [31, lsh.go:3513-3532] | **C** OpenLinkHub 20 % | **C** the hardware curves, yes | **T** back to its own curves after about 30 s (`cooling.md`) | **?** | **T** controllers that no longer answered until their firmware was written again [25, issues 598 and 623] |
| 21 | **C** 0, no floor; what is safe: **?** | **C** 0 | **?** | **?** | **?** | a pump that can be told 0 |
| 22 | no pump | **C** 0 % sends a byte of its own (28, 0A or 07), whose speed is **?**; 1 % is about 800, 270 or 220 rpm if the formulas mean rpm **I** [27:194-211] | **?** | **T** a100 at full speed held after the end (`cooling.md`) | **?** | `10 31`, `42`, `62` give the fan back to the mainboard: the way out |
| 23 | **G** 60 % [28, guide:62-70] | **G** 20 % | **?** | **I** the cooler goes on with the last temperature it was told: a processor that gets hot later is not cooled more | **?** | the cooler does not know the temperature by itself |
| 24 | **?** no floor in either program; Thermaltake pumps hang on these hubs | **C** 0 | **C** `32 53` stores; **T** it froze a Riing Quad hub (`cooling.md`, issue 125) | **C** the last speed stays on the Riing Plus (`cooling.md`); Quad and Trio: **?** | **?** | nobody can tell a pump from a fan on a port |
| 25 | **?** | **?** some fans stop below a value and need a higher one to start: `MINSTOP`, `MINSTART` [32] | driver and board decide | **C** `fancontrol` gives the old mode back at a normal end, or sets full speed [32:566-590]; killed hard: the last speed stays **I** | **?** | a fan plug that drives a pump |

Numbers 8, 11, 13 and 14 are left out here: they set nothing, or nothing is known.

## Verdicts, best first

Ordered by (how many products) x (how sure). How many people own each is unknown; what is counted are USB numbers and models named in the sources.

| Rank | Family | Verdict | Reason |
|---|---|---|---|
| 1 | 25, all temperatures and speeds the kernel shows | **read** through hwmon | one reader covers every row with a kernel driver. No message of our own, no rights, nothing can break |
| 2 | 1, Kraken X3, Z3, 2023, 2024 Elite | **read and set** through hwmon | six numbers; the curve lives in the cooler; the kernel holds the pump at 20 % or more |
| 3 | 3, Smart Device V2, RGB & Fan | **read and set** through hwmon | nine numbers, fans only. Needs the watchdog, and new values after sleep |
| 4 | 6, Commander Pro | **read and set** through hwmon, percent only | old and well tried. The owner must say which plug has a pump |
| 5 | 9, Octo, Quadro, Aquaero | **read** now; **set** only after wear is known | whether every write is stored is unknown |
| 6 | 7, Corsair power supplies | **read only** | a power supply rules its own fan; nothing is won by taking that away |
| 7 | 16, Corsair Platinum, PRO XT, Elite | **read** by our own message; **set** later, curve and pump mode only, from firmware 1.1.0 | thirteen numbers and the app lights them already, but no kernel driver, and one message sets all |
| 8 | 12, Ryujin II and III | **read** through hwmon; **set** the pump with our own floor only | no floor in any source |
| 9 | 2, Kraken X2, M22 | **read** through hwmon | setting needs our own message beside the kernel driver; the floor of 50 % is only in a guide |
| 10 | 15, Arctic | **read and set** through hwmon | very sure, but one product and a very new kernel |
| 11 | 14, Waterforce; 11, other Aquacomputer | **read only** through hwmon | no message to set |
| 12 | 22, Lian Li UNI; 4 and 5, other NZXT hubs | **read** later | fans only, so little danger; without a kernel driver they need the watchdog in full |
| 13 | 10, D5 Next | **read** through hwmon; not set | it can be stopped, and wear is unknown |
| 14 | 24, Thermaltake hubs | **read** later; not set | pump and fan look the same |
| 15 | 17 and 18, Asetek | **not now** | not HID devices, and one number for two protocols |
| 16 | 8, NZXT power supplies; 13, Ryuo | **not now** | few products, little to read |
| 17 | 20, Commander Core, ST, iCUE Link | **not at all** | devices were lost until their firmware was written again |
| 18 | 23, MSI Coreliquid; 21, GA II LCD; 19, H110i GT | **not at all** | the cooler needs a living program; no known floor; mistakes in the only source |

## Rules for a controller that can't do harm

1. **Use the kernel's files where they exist, else read only.** The first version sets nothing by a message of its own. Reason: the kernel driver is tried by more people, and two programs on one device take each other's answers.
2. **A pump never goes below its floor, and never to 0.** The floor is the highest one that any source names: Kraken X3 and later 20 % by the driver, but NZXT's own curves are not known to us; Kraken X2 60 %; Asetek 50 %; Corsair 70 %; MSI 60 %. Where no source names one: 60 %, or do not set. That 60 % is our choice, not a measured value. Reason: a stopped pump lets the processor overheat in seconds while the fans turn on happily.
3. **An unknown plug counts as a pump** until the owner says it is a fan. Reason: neither the kernel nor any hub can tell them apart.
4. **Fans may stop only if the owner allows it**, and then with two values, one to stop and a higher one to start. Reason: a fan that stands still needs more than one that turns; `fancontrol` has both for that [32].
5. **A temperature that is missing, wrong or old means full speed, not the last value.** Wrong: an error from the file, `FF FF`, below 0 or above 110 °C, or the same report for more than 2 s where the driver doesn't say so itself. Reason: the kernel drivers give an error then [1:297-307, 754-756][15:1027-1035], and the last good value is the one from before it got hot.
6. **From 59 °C water, or a limit for the processor, everything goes to 100 %**, whatever the curve says. Reason: the kernel forces the last point of a Kraken curve to 100 % [1:396-401], and NZXT's guide says the liquid must never reach 60 °C [3:81].
7. **Prefer a curve in the device** to a loop in the app. Reason: only that goes on when the app, the desktop or the whole system stops.
8. **At a normal end, give the control back**: the old value of `pwmN_enable`, else full speed. Check it by reading. Reason: this is what `fancontrol` does [32:566-590]. `pwmN_enable` 0 is not "off" but "no control, full speed" [33:345-354]; on the Kraken it means 100 % too [1:433-468].
9. **A watchdog is a second program**, not a thread of the app. It is the root helper that writes the files: the app tells it "curve and temperature source" or renews a value at least every 5 s; after 15 s without a word, when the pipe closes, or when it gets a signal, it does what rule 8 says. It must be able to do this without the app, without the settings file and without memory it doesn't have yet. Reason: a program that is killed runs no last lines. The kernel has the same idea for ThinkPads: the fan goes back to a safe level when no command comes within a time of at most 120 s [34]. The seconds here are our choice.
10. **If the watchdog itself may die**, systemd starts it again and its first act is rule 8 (`Restart=always`, `ExecStopPost`). A stopped system stops both: then only rule 7 helps. Reason: this hole can't be closed from software.
11. **Before sleep, give the control back; after it, start anew**: find the device again, read it, write the values again. Reason: Smart Device V2 and Arctic forget their speeds in sleep [7:707-722][20:255-272], and the Kraken's curve is not written back [1:839-848]. A pause of 2 s after waking keeps old values out.
12. **Up at once, down slowly.** Rise without delay; go lower only when it is 3 °C cooler than at the last rise and has been for 10 s; at most 5 % lower per second. Reason: a fan that follows each peak of a processor is loud and tires; a delay upwards costs safety. The numbers are our choice, to be tried.
13. **Write only what changed, by at least 2 %, and not more often than once a second**; Aquacomputer at least 200 ms between two [15:71]. Reason: a Kraken gets confused when hammered [2:364-370], and where it is unknown whether a write is stored, each saved one counts.
14. **Never send what stores**: Asetek `21`, Thermaltake `32 53`, the power supplies' `D8`, the hardware curves of the Commander Core. Aquacomputer's settings stay read-only until it is known what they wear.
15. **Look at the result.** After a change the rpm must follow within 10 s. A pump at 0 rpm, or a fan at 0 that should turn: everything to 100 % and a message to the owner. Reason: a loose plug looks like success to the one who only writes.
16. **One ruler only.** If `fancontrol`, `coolercontrold`, `liquidctl` or another program holds the device, or `pwmN_enable` changes by itself, let go and say so. Reason: two curves on one fan give neither.
17. **Off by default**, per device, and the first run shows only what it would do. Reason: `docs/SAFETY.md`, rule 3.

## What is not known

- Whether Aquacomputer's settings report writes to a permanent memory.
- What the pump of a Ryujin, D5 Next, GA II LCD or of a Thermaltake port needs at least.
- What most of the devices do in sleep: only the kernel's own handling was found, not what the devices do.
- When single models came into a kernel driver that existed already.
- The drivers for mainboard plugs (`nct6775`, `it87`, `asus-ec-sensors`) and graphics cards were not read.
- Windows: none of these files exist there. Reading would need our own messages for each device, and the mainboard's sensors need a kernel driver, with the same trouble as in `memory-bus.md`.

## Sources

Linux is torvalds/linux at tag v7.4, GPL-2.0; first versions were found by asking for the file at each tag from v5.8. liquidctl is github.com/liquidctl/liquidctl 292dc561, 16 June 2026, GPL-3.0-or-later; guides are in its `docs/`. OpenLinkHub is github.com/jurkovic-nikola/OpenLinkHub 4bf0a064, 24 December 2026.

1. Linux, drivers/hwmon/nzxt-kraken3.c.
2. liquidctl, driver/kraken3.py; issue 172 there.
3. liquidctl, kraken-x3-z3-guide.md.
4. Linux, drivers/hwmon/nzxt-kraken2.c.
5. liquidctl, driver/kraken2.py.
6. liquidctl, kraken-x2-m2-guide.md.
7. Linux, drivers/hwmon/nzxt-smart2.c.
8. liquidctl, driver/smart_device.py; nzxt-smart-device-v1-guide.md.
9. liquidctl, driver/control_hub.py.
10. Linux, drivers/hwmon/corsair-cpro.c.
11. liquidctl, driver/commander_pro.py; corsair-commander-guide.md.
12. Linux, drivers/hwmon/corsair-psu.c.
13. liquidctl, driver/corsair_hid_psu.py; corsair-hxi-rmi-psu-guide.md.
14. liquidctl, driver/nzxt_epsu.py.
15. Linux, drivers/hwmon/aquacomputer_d5next.c.
16. liquidctl, driver/aquacomputer.py; its first lines list the kernel versions; aquacomputer-d5next-guide.md.
17. Linux, drivers/hwmon/asus_rog_ryujin.c.
18. liquidctl, driver/asus_ryujin.py, asus_ryuo.py; asus-ryujin-guide.md:88, asus-ryujin3-guide.md:66.
19. Linux, drivers/hwmon/gigabyte_waterforce.c.
20. Linux, drivers/hwmon/arctic_fan_controller.c.
21. liquidctl, driver/hydro_platinum.py; corsair-platinum-pro-xt-guide.md; issue 201.
22. liquidctl, driver/asetek.py; asetek-690lc-guide.md.
23. liquidctl, driver/asetek_pro.py.
24. liquidctl, driver/coolit.py.
25. liquidctl, driver/commander_core.py, where all models are named "(broken)" (60-65); issues 598, 623, 705, 583, 520.
26. liquidctl, driver/ga2_lcd.py.
27. liquidctl, driver/lianli_uni.py.
28. liquidctl, driver/msi.py; msi-mpg-coreliquid-guide.md.
29. github.com/MoshiMoshi0/TTController 724a7392, Plugins/Controllers: SetSpeed in the proxies of the Riing (53), Riing Plus (78), Quad (55) and Trio (64) controllers.
30. github.com/chestm007/linux_thermaltake_riing, linux_thermaltake_rgb/devices/__init__.py, branch master on the day of reading.
31. OpenLinkHub, src/devices: lsh/lsh.go, platinum/platinum.go, cc/cc.go, cpro/cpro.go.
32. github.com/lm-sensors/lm-sensors, prog/pwm/fancontrol, branch master on the day of reading.
33. Linux, Documentation/ABI/testing/sysfs-class-hwmon.
34. Linux, Documentation/admin-guide/laptops/thinkpad-acpi.rst, "fan safety watchdog", from line 1218.
