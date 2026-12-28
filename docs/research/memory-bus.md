# Lights on memory modules, mainboards and graphics cards that hang on the SMBus

Read on 28 December 2026, before any driver was written. No device was at hand and no bus was opened: everything here is from sources. Since then a first driver was built from it, for four groups: see "What was built" and "Second look" at the end. Nobody has tried it on a real card or module. After writing, about 30 cells were read again against the sources by the same reader: 7 were wrong and 4 left something out, all corrected here. The other cells were read once, so read a row again in its source before building on it.

How sure a cell is: **T** somebody saw it on a real device and wrote it down. **C** it follows from the code of a driver or program that people use. **G** it stands in a guide, without a measurement. **I** our own conclusion from the sources. **?** no source: unknown. A mark holds until the next one in the same cell. Addresses, registers and bytes are hexadecimal, addresses with 7 bits. Numbers in brackets are the sources at the end, with lines after the colon.

## Why this bus is different

A USB device says who it is. A chip on the SMBus does not: it answers to a number between 08 and 77, and any chip may have any number. There is no question that means "who are you". The memory modules' settings chips (SPD) are on the same wires as their lights. They hold what the computer needs to start with this memory. If they are written wrong, it may not start, and the owner can't repair that without a second computer or a programmer.

**Every question is also a write.** To read register 20, the computer sends "20" to the chip and then reads. A chip without registers can take that byte as a command. So "write-free" below means: nothing but reads of a register, at an address where something else has already said that the right chip is there. "Quick write", which most tools use to look whether somebody is there, sends an address with the write bit and nothing else; the manual of `i2cdetect` says it is known to corrupt one kind of memory chip in old ThinkPads, and that the other way, "receive byte", locks the bus on some chips that can only be written, clock chips at 69 most of all [1].

## Linux

| Subject | What is so |
|---|---|
| The way in | **C** `/dev/i2c-N` from the module `i2c-dev`, N differs at each start. The buses of memory come from `i2c-i801` (Intel) and `i2c-piix4` (AMD); graphics cards bring buses of their own through their graphics driver. Some older ASUS boards need `i2c-nct6793`, which is not in the kernel [2] |
| Rights | **C** root, or a rule that opens the file for the user [2]. **I** such a rule opens all chips on that bus to every program of this user, the settings chips too. This project has had a better way since the mouse: a small root helper that knows a few exact messages |
| Kernel drivers at the same addresses | **C** DDR4: `ee1004` has 50 to 57, and the two page addresses 36 and 37 [3:20-28, 247-259]; `jc42` thermometers at 18 to 1F [3:183-214]. DDR5: `spd5118` has 50 to 57, with a page register 0B in the same chip [4:36-49]. The kernel puts them there by itself on machines with 1 to 8 slots [5:364-474] |
| What the kernel stops | **C** choosing an address that has a driver gives the error EBUSY [6:225-241, 409-418]. **C** three ways lead around it: `I2C_SLAVE_FORCE`; `I2C_RDWR`, which never checks [6:442-470]; and unloading the driver, which OpenRGB's guide advises for Kingston Fury DDR5 [2] |
| A trap | **C** after EBUSY the address that was chosen before stays [6:409-418], and OpenRGB doesn't look at the error [7:20-34]. **I** then its next message goes to the chip that it used before. Each choice of an address must be checked |
| The Intel chip's own lock | **C** many boards set "SPD write disable"; then no write to 50 to 57 passes, and the kernel doesn't start `spd5118` at all [8:163, 1173-1179][5:440]. It protects the DDR4 content, not the light chips. **I** it also doesn't protect 36, 37 or DDR5's power chips. AMD: no such lock in the driver [9] |
| AMD's second bus | **C** the "AUX" bus answers at every address, and every read gives 0 [9:968-972]. **I** a test that takes "somebody answers" as proof finds a light chip at each address there |
| Kernel lockdown (Secure Boot) | **C** `i2c-dev`, `i801` and `piix4` have no check for it, and its manual doesn't name them [10]. **I** so a signed kernel lets the bus be used. Modules built by the owner, as `i2c-nct6793`, don't load then |
| Reading what is in the slots, with no rights and no message | **C** `ee1004` and `spd5118` show the settings chip as a file (`eeprom` or `nvmem`): maker, part number, serial number [3][4]. This is the only honest first step: the kernel reads, the app only looks. **T** on DDR5 reads from byte 1FF up gave the error ENXIO on one report, and there the maker's name stands [G5698] |

## Windows

| Way | License | Known trouble | Can it be shipped? |
|---|---|---|---|
| Nothing of its own | - | Windows has no general door to the SMBus for programs, as far as the sources read here show; each program below brings a kernel driver | - |
| WinRing0 | not looked up | Every program may read and write the whole machine through it, CVE-2020-14979. Microsoft Defender removes it, and says so: "classified as a known vulnerability", "This detection is valid" [11] | **no, never** |
| InpOut32 | not looked up | OpenRGB used it first and dropped it; anti-cheat programs complain [2] | **no** |
| PawnIO | GPL-2.0-or-later with an exception for programs that only talk to it; its modules LGPL-2.1 [12] | Signed. Only administrators and the system may open it [12, PawnIO.inf.in:39], and it runs only modules signed by its maker [12, signature.cpp]. Its module for Intel takes any address from 0 to 7F, those of the settings chips too [13, SmbusI801.p:821], and only reports the lock [13:782]. One owner says that an anti-cheat program blocks it [14] | not by us: the owner would install it himself, from its own page. It is the only honest way today |
| Graphics cards, through their maker's library (NvAPI for NVIDIA, ADL for AMD) | closed, comes with the graphics driver | the maker's driver does the transfer, no kernel driver of ours | possible, not read further here |

**What this means.** With PawnIO the part that sends would have to run as administrator, and this app refuses that. So Windows would need a second, small service. PawnIO has no list of forbidden addresses, so all safety would be ours. Verdict: **Windows not now**, apart from graphics cards through NvAPI or ADL, after a look of its own.

## Who lives where

| Addresses | Belongs there | Also found there |
|---|---|---|
| 18-1F | thermometers of memory (`jc42`) | Corsair lights, second range |
| 20-23, 27, 39-3D | - | Crucial (20-23, 39-3C), ENE after it was moved, HyperX (27) |
| 30-37 | write protection and page of DDR4 settings chips | - |
| 40, 4E, 4F | ENE on ASUS boards | **DDR5 power chips from 48 on: one module was seen at 48 [15]; I with eight slots they reach to 4F** |
| 50-57 | settings chips | screens' own data on a graphics card's bus (50); Gigabyte, Galax and Colorful cards |
| 58-5F | Corsair lights, Kingston Fury DDR4 | **the clock chips of server DDR5 modules: I from the maker's number 1011b [16]** |
| 60-67 | Kingston Fury DDR5; ENE at 66, 67 | Gigabyte Aorus memory at 67; cards at 60, 61, 67 |
| 68, 6A | Gigabyte and ASRock boards | - |
| 69 | clock chips; "receive byte" can lock the bus [1] | - |
| 70-77 | ENE memory; 77 is where all ENE modules wait at the start | Patriot Viper, T-Force Xtreem at 77 |

**What asking alone can do, in the program that most people use** (OpenRGB a4d6ce2; the same on Windows and Linux):

- **C** If no kernel driver gives the settings chips, it asks them itself. For DDR4 it writes to 36 before it knows what memory it is [17:24-42]. For DDR5, if the chip doesn't look like one, it reads byte 0B and, when 1 to 7 stands there, writes 0 to it [18:24-69]. On DDR4, 0B is no page but the module's voltage, and 3 is a normal value there. **I** a DDR4 module that the test before it missed gets its settings changed, unless it is locked. An owner wrote the same after reading the code [G6111].
- **C** It doesn't put the page back when it ends [18:20-22]. **I** the next program, or a restart without power loss, may then read the wrong page; two reports of memory that is gone after the program closed fit this [G4671, G3821], but nobody proved it.
- **C** The test for ENE runs on each memory bus, for any maker, and gives numbers to whatever answers at 77 by writes to 80F8 and 80F9 [19:149-194], without looking for the ENE sign first.

## Damage that people report

All at gitlab.com/CalcProgrammer1/OpenRGB/-/issues/ with the number, as described by the writer; the answers below them could not be read (401). A report shows what happened after, not always because of.

| No. | What | Proven? |
|---|---|---|
| 4934 | collects cases of DDR5 whose settings were corrupted, "does not allow the PC to boot at all" | the project's own list |
| 1171 | settings can be corrupted when two programs use the bus, HyperX Fury on Intel | one writer, who has a trial program with a lock against it |
| 5090 | choosing the page and reading aren't one step, so another program can come between | from the code |
| 6111 | the write to 0B above | from the code |
| 4671, 3821, 3895, 4582, 3753 | DDR5 or DDR4 (Team, Patriot, G.Skill, XPG) gone after the first run, no restart, or a hard stop when lights were looked for; cured by a restart, or only by cutting the power | single owners |
| 616 | dead modules | the writer isn't sure himself |
| 6104 | "receive byte" at 77 blocks the Intel bus for about 4 s with a Patriot Viper Steel; "quick write" doesn't | measured by one |
| MR 2548 | asking at 7E breaks the bus of an ASRock B760 until restart | one |
| 1294 | the light chip of an ASRock X570 Taichi gone for good | one owner |
| 2461, 2050 | lights of an ASUS Z370-A and a Gigabyte B450 dead after changes | single owners |
| **6164** | the light chip of a PowerColor Red Devil RX 9070 XT dead after steady writes; the maker says the memory takes a limited number | one owner and the maker, December 2026 |

github.com/ubihazard/ddr5-spd-recovery is a tool to repair DDR5 settings, written because of such cases [20]. liquidctl's guide says that users or programs "have occasionally crashed systems and even bricked boards or peripherals", and it does nothing on this bus without `--unsafe=smbus` [21]. OpenRGB's README has a warning too.

## Memory modules

File and lines are in OpenRGB `Controllers/` at a4d6ce2 unless said otherwise. "Stored" asks: does a color go into a memory that wears out?

| Family | Address | Recognized how | What the known way can hit instead | Message | Stored? | Verdict |
|---|---|---|---|---|---|---|
| Corsair Vengeance RGB DDR4 (part CMR…) | 58 + slot | **C** without a write: part number from the kernel's file starts with CMR and maker Corsair, then register A6 must read BA [22:314-321, 402-413]. OpenRGB: quick write, then A0 to AF all BA [CorsairVengeanceControllerDetect.cpp:20-43] | Fury DDR4 at the same address, if the part number isn't asked | **C** A4=0, B0, B1, B2 = red, green, blue, A6=0 [CorsairVengeanceController.cpp:50-57]. liquidctl sends the same, and A7=1 before A6 [22]; run on a stand-in it sent A4 B0 B1 B2 A7 A6 | **?** no save message known | **safe to build**, recognition writes nothing |
| Corsair with more lights (Vengeance Pro, Dominator, DDR5) | 58-5F, 18-1F | **C** first reads 43 (1A, 1B, 1C) and 44 (01, 03, 04) [CorsairDRAMControllerDetect.cpp:25-51]. But the next step, asking for the model, writes 61=0 and 21=0 [CorsairDRAMController.cpp:400-487] | 18-1F: thermometers; 58-5F: server clock chips. Register 23 leads to the firmware loader [.h:27] | **C** newer ones: 31 and 32, a block of count, colors, CRC-8 [cpp:93-141]. Older ones: buffer, then 82 "Write/Apply" [212-273, 352-376] | **C** 82: treated as stored (flag AUTOMATIC_SAVE). 31 and 32: treated as not stored | **only with the owner's agreement**, only 58-5F, only by 31 and 32, only when the kernel's file says Corsair |
| Kingston Fury DDR4 (58+), DDR5 (60+) | slot added | **C** settings chip says Kingston, then 08=53 is written; the name in registers 1 to 4, "FURY", is read only after it, and not at all if the settings chip was believed [KingstonFuryDRAMControllerDetect.cpp:86-124, 148-153]. **T** one owner got the name on two modules without the settings chip, still after the 08=53 [G6207]. Whether the name can be read without it: **?** | 08=53 into any other chip at 58 or 60 | **C** 08=53 begin, colors from 50 three a light, 09 mode, 20 brightness, 08=44 end | **?** no save message known | **only with the owner's agreement**, DDR5 first; safe if one owner proves that 1 to 4 can be read before |
| ENE: G.Skill Trident Z, T-Force Delta, XPG, Geil, ASUS partners | 77, then 70-77, 4F, 66, 67, 39-3D | **C** a "receive byte", A0 to AF must read 0 to 15, then the word "Micron" must not stand at 1030, for which a pointer is written [ENESMBusControllerDetect.cpp:92-147]. New modules must first be given a number, blindly [149-194] | Patriot at 77; DDR5 power chips at 4E, 4F; chips that react to 00 | **C** pointer by 00, write by 01, read by 81, block of 3 by 03 [ENESMBusInterface_i2c_smbus.cpp:40-72]; light at 8000 or 8100, order red, blue, green; apply 80A0=01 | **C** 80A0=AA stores, 01 only applies [ENESMBusController.h:26-27, .cpp:455-458] | **not at all** on DDR5 and never the giving of numbers. DDR4 that already has its number: only with agreement, later |
| HyperX DDR4 | 27 | **C** receive byte, and a Kingston settings chip | whatever sits at 27; Crucial's modules start there too | **C** E1=01 … E1=02, E1=03 [HyperXDRAMController.cpp:82-139] | **?** | **not at all**: 27 is one address for all modules, and nothing there says what it is |
| Crucial Ballistix | 27, then 39-3C, 20-23 | **C** moved by writes at 27, without a look at what is there or who made the module [CrucialControllerDetect.cpp:144-177] | HyperX at 27 | as in ENE | **?** | **not at all** |
| Patriot Viper, Viper Steel | 77 | **C** quick write and bytes of the settings chip; the light chip says nothing of itself | ENE at 77 | **C** each command two writes, [reg]=a, [b]=c [PatriotViperController.cpp:210-214] | **?** | **not at all** |
| T-Force Xtreem | 77, then others | **C** reads 90 to A0 first, then gives numbers at E0F8, E0F9 | Patriot, ENE at 77 | as ENE with other registers | **?** | **not at all** |
| Gigabyte Aorus memory | 67 | **C** writes E1=01, then looks; the maker isn't asked | ENE at 67 | not read in full | **?** | **not at all** |

## Mainboards

Only older boards have lights on this bus: OpenRGB's guide names mostly the X370, Z270, X470 and Z370 generations [2]. Newer ones use USB, which the app has.

| Family | Address | Recognized how | What it can hit instead | Message | Stored? | Verdict |
|---|---|---|---|---|---|---|
| MSI X470 Gaming Pro Carbon (MS-7B78), the only one of its kind | 29 | **C** without a write: name of the board, number of the bus chip, then F1=78 and F2=0A read [MSIMysticLightSMBusController] | nothing found | **C** 88, 89, 8A color, 9F mode, sent three times with 30 ms | **?** | **safe to build**, but it is one board |
| ASUS Aura on the board (ENE) | 40, 4E, 4F | **C** as ENE; only if the bus chip's maker of the board is ASUS, or isn't known (0 or FFFF) [ENESMBusControllerDetect.cpp:224-261] | 4E, 4F: DDR5 power chips, on a board with DDR5 | as ENE | as ENE | **only with the owner's agreement**, DDR4 boards only |
| Gigabyte RGB Fusion 2 | 68 | **C** list of board names, then a quick write | - | **C** blocks from 20 on, 17=01 FF applies | **?** | **only with the owner's agreement** |
| Gigabyte RGB Fusion, old | 28 | **C** F2 reads C4; the driver writes at once when it starts | EVGA board at 28 | - | **?** | **not at all** |
| ASRock Polychrome, ASR RGB | 6A | **C** a quick write, then a block read of register 0 gives the version [ASRockSMBusControllerDetect.cpp:48-73] | 1294 above: a chip gone for good | **C** 30 to 35 | **C** treated as stored in all modes | **not at all** |
| EVGA X99, ACX30 | 28 | **C** needs an unlock, 0E=E5, E9 | Gigabyte at 28 | - | **C** treated as stored in all modes | **not at all** |

## Graphics cards

Better ground: the card has a bus of its own, so no memory module can be hit, and its PCI numbers (maker, chip, maker of the card, model) say exactly which card it is, without a message. But the same bus may carry the voltage controller and the screens' data. "Entries" are cards in OpenRGB's list.

| Family | Entries | Address | Recognized how, after the PCI numbers | Message | Stored? | Verdict |
|---|---|---|---|---|---|---|
| **ASUS Aura** (GTX 10 and 16, RTX 20, one RTX 3060 Ti, RX 400 to 5000, Vega) | 77, of which 70 are built | 29, 2A | **C** without a write: 20 and 21 must read 15 89 [AsusAuraGPUControllerDetect.cpp:22-42]. liquidctl reads the same [23:385-422] | **C** 04, 05, 06 color, 07 mode (1 steady) [AsusAuraGPUController.h:21-28]; the same in liquidctl, which also tries address 60 [23:315-324, 512-523] | **G** no: "normally volatile", gone when the card loses power [23:482-484]. **C** 0E=01 stores, only on request [23:525-527] | **safe to build. The best first one** |
| Galax, v1 (GTX 10, 16, RTX 20, 30) | 11 with v2, 8 of them v1 | 23 (all 8 entries; no entry has 32) | **C** without a write, but weak: at 23 only one byte, 00 reads 27 or 30 [GalaxGPUControllerDetect.cpp:25-54] | **C** 02, 03, 04 color, 05, 06 mode | **?** no save message in v1 | **safe to build**, after wear is asked |
| Galax, v2 (RTX 40) | with v1 | 51, 50 | **C** without a write [56-77]; 50 is also where screens' data sit | **C** as v1, 30 mode | **C** 40=5A stores | 51 safe to build, 50 not |
| EVGA Pascal | 5 | 49 | **C** PCI numbers only, no look at the chip [EVGAPascalGPUController] | **C** 09, 0A, 0B color, 0C mode; liquidctl agrees [23:164-293] | **C** 23=E5 stores | **only with the owner's agreement**; the first message is a guess that the list is right |
| EVGA GP102 | 8 | 4A, 2A, 4F | **C** a read test per zone | registers per zone | **?** | **only with the owner's agreement** |
| EVGA Turing | 26 | 49 | **C** PCI numbers only | needs an unlock at 0E | **C** by request | **only with the owner's agreement**, later |
| EVGA Ampere | 60 | 2D | **C** the firmware's number is read, no write | B2 switches writing on | **C** by request | **only with the owner's agreement** |
| MSI, v1 and v2 | 83 and 49 | 68 | **C** PCI numbers only | registers | **C** register 3F stores, with 1 (v1) or 0 (v2), by request | **only with the owner's agreement** |
| ASUS with ENE (RTX 30 to 50, RX 6000 to 9000) | 178 | 67 | **C** the ENE test, with a pointer written | as ENE | as ENE | **only with the owner's agreement**; the largest group, so the second step after Aura |
| Palit, Gainward v1 | 7 | 08 | **C** reads the word "PALIT" from 07 on; if it isn't there, a quick write, whose answer is good enough [PalitGPUControllerDetect.cpp:25-68] | registers | **?** | with "PALIT": safe to build; without: not at all. The PCI numbers don't help here: 5 of the 7 have NVIDIA's own as the maker of the card. The two of Gainward don't say "PALIT" |
| Palit, Gainward v2 | 62 | 49 | **C** without a write, but weak: 00 reads 0 and E0 less than 5 [70-88]. A chip that reads all zeros passes | registers | **?** | **only with the owner's agreement** |
| PNY Lovelace, Epic-X | 13 and 7 | 60 | **C** PCI numbers only | registers | **?** | **only with the owner's agreement** |
| Sapphire Nitro Glow | 34 | 55 (v1), 28 (v3) | **C** a "receive byte" that somebody answers [SapphireGPUControllerDetect.cpp:36] | registers | **?** | **only with the owner's agreement** |
| Gigabyte RGB Fusion, Fusion 2, Blackwell | 88, 104, 32 | 47, 62, 63, 70, 71, 73, 75, 50 … | **C** writes AB … or a block of 64 bytes, then looks at the answer | blocks | **C** AA, or 13 01, stores, by request | **not at all** as known; needs a way that reads first. 50 never |
| Colorful | 43 and 2 | 61, 50 | **C** writes a packet, looks at the answer; the Turing ones are not looked at | packet | **?** and by request | **not at all** as known |
| Zotac Turing | 4 | 49 | **C** the command that switches the lights on is the test: "not really sure it's mandatory" [ZotacTuringGPUControllerDetect.cpp:18-28] | packet | **?** | **not at all** |
| Zotac V2, Blackwell; Manli | 17, 3; 1 | 49, 4B; 49 | **C** by packets | packet | **C** treated as stored in all modes | **not at all** |
| PowerColor Red Devil | 12 | 22 | **C** without a write, 82 is read | 30, 31 | **T** yes, and it killed one [G6164] | **not at all** |
| ASRock | 9 | 36, which on a memory bus is the page address of DDR4 | **C** PCI numbers, then not read further here | save 12 | **C** by request | **not at all** until it is read again |
| NVIDIA's own cards | - | - | through NvAPI on Windows | - | **?** | not here |

## Where the well-known way is a guess that happens to work

- **"Somebody answers at 77, so it is an ENE module."** It is given a number before anybody looks for the ENE sign. A Patriot module sits at 77 too.
- **"A quick write was answered, so it is the light."** Gigabyte boards, Patriot, Palit without its name.
- **"The card is on the list, so the chip is at 49."** EVGA Pascal and Turing, MSI, PNY: nothing is read before the first write.
- **"Two bytes look right."** Palit v2: a chip that reads zeros passes, and AMD's second bus reads zeros everywhere.
- **"The write itself is the test."** Zotac, Colorful, Gigabyte cards.
- **"If 0B can be written, it is DDR5."** A write to the settings chip to learn which chip it is.
- **"No save message is known, so it isn't stored."** That is what "**?**" under Stored means. PowerColor shows what comes of it.

## What to build first

**ASUS Aura cards at 29 and 2A, on Linux, steady color only.** Reasons: the card's own bus, so no memory module can be hit; exact PCI numbers, then a sign of two bytes that is only read; five registers of one byte; two programs that agree; a written statement that nothing is stored without 0E; 77 cards. The weak points, in full: the cards are old, GTX 10 to RTX 20 and RX 400 to 5000; that "volatile" is the word of one guide, not a measurement we know; a card may lose its color in sleep; and nobody here has such a card.

**Second:** Corsair Vengeance RGB DDR4 (CMR…), but it is on the memory's bus. **Before it,** and worth more to most people: only *show* the memory modules from the kernel's own files, with no message on the bus.

How it should be built:

1. A small root helper, as for the mouse. The app gives a color, never an address or a register. The helper finds the card itself from `/sys/bus/pci`, and its bus under that card.
2. The allow-list, in the helper: read 20 and 21; write 04, 05, 06 any value, 07 only 01; address 29 or 2A. 0E isn't in the program at all.
3. `I2C_SLAVE`, never `_FORCE`, never `I2C_RDWR`. If the answer isn't 0, stop. If a kernel driver has the address, stop.
4. The sign 15 89 is read again before each change, not only at the start: after sleep the number of the bus may mean another bus.
5. Read back 04 to 07 after the write. If they aren't what was sent, stop until the next start of the app.
6. At most one change a second and the wear limits of `docs/SAFETY.md`, rule 8, until somebody has measured that nothing is stored. No effects.
7. Off until the owner switches it on, with one sentence on what could happen.
8. A lock between programs is missing on Linux. If OpenRGB runs, stop.

## What was built

`v4/native/bus_light.c`, a program that runs as root, installed only when the owner switches such a light on and agrees. 70 ASUS, 8 Galax and KFA2 v1, 5 Palit with "PALIT", and Corsair's CMR modules. All points above hold, with these differences, each with its reason:

- **Effects of the ASUS cards** (07=02 breathing, 07=04 the card's own colors): both sources have them, and they are one write, not a stream. 07=03 flashes, and nobody knows how fast: it isn't offered.
- **Limits**: 6 in a minute, 50 in a day, 1000 in a year in the root program, and 40 a day in the app before that. A color goes out only after it has stood still.
- **The bus**: on NVIDIA the one named "NVIDIA i2c adapter 1 at …" (only their own driver has it). On AMD "AMDGPU i2c bit bus OEM 0x97", which cards with Polaris have since Linux 6.15 and nothing else uses [25]. "AMDGPU DM i2c OEM bus" of the newer cards is not in the program, see below. None or two: nothing is sent. **T** for one Palit card: the owner of a GTX 1070 (10DE:1B81, maker of the card 10DE:1B81) sets its color on Linux through just this bus of NVIDIA's, and on none of the other six [G5870].
- **A computer that stops** (4888 below): the program notes on disk that it begins and that it is done. If it finds a beginning without an end, it never asks that light again, until an administrator deletes the note.

## Second look

Read again on 28 December 2026: the groups that were "only with the owner's agreement". For each: what can go wrong, who does it today, what owners report, and the safe way. **None of these is built yet.** "Lists" are OpenRGB's at a4d6ce2; whether owners were happy can't be counted, as its tracker mostly holds complaints and wishes. Searched were the titles for each maker's name, "dead" and "bricked", 40 newest each; "no harm found" means no more than that. "Since" is the date in the head of the driver's file. Everywhere: all four PCI numbers, the card's own bus, the root program with its list, its limits and its note on disk, no save message, one still color, read back.

| Group | What can go wrong | Who does it, since when | What owners report | The safe way | Decision |
|---|---|---|---|---|---|
| ENE on ASUS cards, 67 (178) | a pointer is written before the name can be read; 80A0=AA stores; the AMD ones share the bus of the stops in 4888 | OpenRGB, ENESMBusController | not searched by name; none among the titles with "dead" or "bricked" | first only reads: A0 to AF must be 0 to 15, sixteen bytes and so the strongest sign of all groups. Then the pointer to 1000, the name must begin with "AUMA0-" and be one that OpenRGB lists. 80A0 only 01. The list of allowed transfers has to learn word and block writes for that, so its check grows first | **build, off until the owner switches it on.** The next step: it is the largest group and the newest cards |
| EVGA Pascal, 49 (5) | nothing says who answers; 23=E5 stores | OpenRGB, September 2020; liquidctl the same registers | no harm found | read 09 to 0C first; 0C must be 0, 1, 2 or 5, else stop. Two programs agree on it | **build, off until the owner switches it on** |
| EVGA GP102, 4A, 2A, 4F (8) | registers for each zone | OpenRGB | 3563: a zone is missing. No harm found | its own test reads one register that must be 1F or 91; no write before that | **build, off until the owner switches it on** |
| EVGA Turing, 49 (26) | the unlock 0E=E5 E9 F5 F9 is close to the one that stores, 0E=E5 E9 F0 | OpenRGB, April 2021 | wishes only | read 60 first, it must be 00, 01, 0F or 22. Only the whole unlock is on the list, never F0, 1F or 23 | **build, off until the owner switches it on**, after the two above |
| EVGA Ampere, 2D (60) | B2 opens it for writing | OpenRGB | 2607: a card whose version can't be read, nothing happens then. 2790: dark after hibernation | the version of the firmware is a block read, no write; without a valid one stop | **build, off until the owner switches it on.** Needs block reads, as ENE |
| MSI v1 and v2, 68 (83 and 49) | nothing says who answers; 3F stores | OpenRGB, v2 since January 2023 | 5857: in "Direct" the light is dark most of the time, as each color goes through a mode in between; 4260: off doesn't work. No harm found | read 22 first, it must be one of the listed modes. One still color, never a stream, 20 ms between writes on v2, 3F not in the program | **build, off until the owner switches it on.** Its plain sentence has to say that the card is only known by its number |
| PNY Lovelace, Epic-X, 60 (13 and 7) | blocks of 7 bytes go to an address that never says anything: a wrong one isn't noticed, nor is a lost one, and nothing can be given back | OpenRGB, October 2023 and April 2025 | 3816: a log of the maker's program, that shows how it talks. 5834: not found. No harm found | none: no source names one register that can be read | **leave out: a fact is missing**, a byte that can be read. One owner's read of the chip would change this |
| Sapphire v1, 55 (6) | nothing says who answers | OpenRGB, July 2020 | 3181: not all modes. No harm found | on the Polaris cards 5 registers can be read, 00 must be a listed mode | **build, off until the owner switches it on**, but only the Polaris cards |
| Sapphire v3, 28 (30) | see the reports | OpenRGB, February 2021 | **3514: a 7900 XT Nitro+ whose mode came back at each start and which neither OpenRGB nor the maker's program found any more. 4888: with an RX 9070 XT the whole computer stops as soon as the light is looked for, the writer names others with the same, and again after a restart** | none known; the cause of both is unknown | **leave out: harm is shown.** Again when 4888's cause is known |
| Kingston Fury, 58 and 60 on (memory) | 08=53 is written before the name can be read, on the bus with the settings chips | OpenRGB, July 2024; 6207: one owner by his own program | many "not found", mostly because a kernel driver has the settings chip, which OpenRGB wants itself; 4420 and 4884: slow when streamed. No dead module of this kind found | the kernel's own file says maker (Kingston) and part (KF…), which OpenRGB doesn't use; nothing at 50 to 57 is touched. Only then 08=53 at that slot, "FURY" and the model must be read, else 08=44 and stop. DDR5 modules whose file can't be read (5698) get nothing | **build, off until the owner switches it on.** Whether it stores: unknown, so the limit |

What this changes: 6 groups that waited for "an agreement" have a way that reads before it writes. What they need first is a longer list of allowed transfers (words and blocks) with its own check.

**Left out: 7 AMD cards of ASUS (Vega, Navi 10).** They hang on the kind of bus of 4888. That report is about newer cards (Navi 48), and none names these, but its cause is unknown, and the note on disk only keeps a computer from stopping a second time. So the owner decided on 28 December 2026 that neither the cards nor that bus are in the program. Again when 4888's cause is known.

## How to test it without a device

- **A stand-in in memory, no root**: the transfer functions of the helper get a table of 256 bytes for each address in place of `/dev/i2c-N`. It writes down every transfer. The test fails on any address or register that isn't in the list above, on any quick write or receive byte, and on any write before 15 and 89 were read.
- **It must also be hostile**: a chip at 29 that reads 00, one that reads FF, one that answers 15 and then an error, EBUSY when the address is chosen, a write that is lost, a settings chip at 50 and 0 at every address like AMD's second bus. In none of these may a write happen.
- **The known answer from outside**: the table of registers is written down by somebody who hasn't seen the driver, from liquidctl's `nvidia.py` [23], while the driver is written from OpenRGB. For red (FF, 00, 00) liquidctl sends 07=01, 04=FF, 05=00, 06=00, and nothing else; the order may differ, the content of the registers at the end may not. For the Corsair blocks later: CRC-8 of the text "123456789" is F4.
- **With root, on a machine set apart or in a virtual one**: the kernel's `i2c-stub`, `modprobe i2c-stub chip_addr=0x29` gives a bus with a chip of plain memory [24]. It tests the real calls (`I2C_SLAVE`, `I2C_SMBUS`). Its limits: it takes any quick write, needs a bit set for block transfers, knows no sign and no lights. So it proves the plumbing, not the message. The two bytes 15 and 89 have to be put there first by `i2cset`, on the stub's bus only. This isn't for a developer's normal machine: a wrong bus number there is a real bus.
- **The last step can't be simulated**: one owner with such a card, who reads 20 and 21, sees the color, cuts the power, and writes down whether the color is gone. Until then the verdict stays "not tried".

## What is not known

- Whether colors are stored on Vengeance RGB, Fury, HyperX, Crucial, Patriot, PNY, Palit, Sapphire and Galax v1.
- Whether Kingston Fury's name can be read before 08=53.
- Whether a DDR5 power chip is harmed by the ENE test at 4E or 4F. No report says so; the addresses alone say it could be reached.
- How many of the reports are really from a program that writes, and how many from memory that was bad.
- What NvAPI and ADL let an ordinary user do on Windows.
- WinRing0's and InpOut32's licenses, not looked up because neither may be used.

## Sources

Linux is torvalds/linux at tag v7.4, GPL-2.0. OpenRGB is gitlab.com/CalcProgrammer1/OpenRGB a4d6ce2, 22 December 2026, GPL-2.0-or-later. liquidctl is github.com/liquidctl/liquidctl 292dc561, 16 June 2026, GPL-3.0-or-later. "[G…]" is the number of an issue at OpenRGB.

1. manpages.debian.org, i2cdetect(8), "Warning" and the options `-q` and `-r`.
2. OpenRGB, Documentation/SMBusAccess.md.
3. Linux, drivers/nvmem/ee1004.c (before 7.3 in drivers/misc/eeprom).
4. Linux, drivers/hwmon/spd5118.c, in the kernel since 6.11.
5. Linux, drivers/i2c/i2c-smbus.c.
6. Linux, drivers/i2c/i2c-dev.c.
7. OpenRGB, i2c_smbus/Linux/i2c_smbus_linux.cpp.
8. Linux, drivers/i2c/busses/i2c-i801.c.
9. Linux, drivers/i2c/busses/i2c-piix4.c.
10. man7.org, kernel_lockdown(7).
11. support.microsoft.com, the page on "VulnerableDriver:WinNT/Winring0".
12. github.com/namazso/PawnIO 9d529658, 14 August 2026: driver.cpp, signature.cpp, PawnIO.inf.in, license files.
13. github.com/namazso/PawnIO.Modules b232c3aa, 1 December 2026: SmbusI801.p, SmbusPIIX4.p.
14. github.com/namazso/PawnIO.Setup, issue 1.
15. docs.buspirate.com, devices, DDR5: a scan of one module.
16. docs.amd.com, PG456, address composition; the sum is ours.
17. OpenRGB, SPDAccessor/DDR4DirectAccessor.cpp.
18. OpenRGB, SPDAccessor/DDR5DirectAccessor.cpp.
19. OpenRGB, Controllers/ENESMBusController/ENESMBusControllerDetect.cpp.
20. github.com/ubihazard/ddr5-spd-recovery, README.
21. liquidctl, docs/ddr4-guide.md:94-130.
22. liquidctl, liquidctl/driver/ddr4.py.
23. liquidctl, liquidctl/driver/nvidia.py; docs/nvidia-guide.md:173-183.
24. Linux, drivers/i2c/i2c-stub.c, Documentation/i2c/i2c-stub.rst.
25. Linux, drivers/gpu/drm/amd/amdgpu/amdgpu_i2c.c:220-228, and the display part of the same driver.
