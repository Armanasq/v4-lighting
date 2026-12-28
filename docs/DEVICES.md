# Supported devices

<!-- Written by packaging/device_list.py. Do not edit: change the lists in v4/devices and run the script. -->

**Most of these have never been lit on a real device.** Their drivers follow what other projects published, and were tested against
simulated devices only. If you have one, [telling us what it did](https://github.com/Armanasq/v4-lighting/issues/new/choose) is the most
useful thing you can do.

- 966 products of 54 makers have a driver: 882 on USB, and 84 graphics cards and memory modules. 4 of them were tried on a real one: MSI M99 Pro, MSI Titan GT77HX keyboard, Razer BlackWidow V4, Razer Goliathus Extended Chroma.
- 56 of them are not lit by the app: it only reaches what they keep themselves, such as the resolution of a mouse.
- Of the other kinds of lights, tried on a real one: BanlanX SP548E.

## How to read the tables

| Column | Meaning |
|---|---|
| Tried | **yes**: someone saw the right colors on a real one. **no**: only simulated. Such a device stays dark until you switch it on, unless a maker's program lights it |
| Number | On USB: maker and product. Of a graphics card: the maker and model of the card on the PCI bus, and it has to be the listed chip too |
| Linux, Windows | **yes**: the app has a way to light it there. **-**: it has none. **settings only**: it is not lit, but its settings are reached. A program's name: that program has to run, and lights it for the app |

Under Windows, the app's own USB drivers are new and none of them has been tried on a real device there. On Linux, a Razer device without a
driver here is lit through [OpenRazer](https://openrazer.github.io), if that is installed. A device that the app doesn't know gets nothing.
What the app sees on your computer: **Gear → Add lights**.

## Network, Bluetooth, serial and self-describing lights

| Lights | Connection | Tried | Linux | Windows |
|---|---|---|---|---|
| BanlanX SP548E | Bluetooth | **yes** | yes | yes |
| BanlanX SP63xE and SP64xE | Bluetooth | no | yes | - |
| ELK-BLEDOM and relatives | Bluetooth | no | yes | - |
| Elgato lights | Network | no | yes | yes |
| Govee LAN API | Network | no | yes | yes |
| Home Assistant | Network | no, only with the other project's own program | yes | yes |
| LIFX LAN protocol | Network | no | yes | yes |
| Magic Home over Wi-Fi | Network | no | yes | yes |
| Nanoleaf Open API | Network | no | yes | yes |
| Philips Hue bridge | Network | no, only with the other project's own program | yes | yes |
| Pixel controller | Network | no, only with the other project's own program | yes | yes |
| TP-Link Kasa | Network | no | yes | yes |
| Twinkly local interface | Network | no | yes | yes |
| WiZ | Network | no | yes | yes |
| WLED | Network | no, only with the other project's own program | yes | yes |
| Yeelight | Network | no | yes | yes |
| Light strips on a serial port (Adalight, AWA, Skydimo, BlinkyTape) | Serial port | no | yes | - |
| HID LampArray, the open standard | USB | no | yes | yes |
| Keyboards with QMK firmware and VIA | USB | no | yes | yes |
| Keyboards with Vial firmware | USB | no | yes | yes |
| Keychron keyboards with per-key colors | USB | no | yes | yes |

## Devices by maker

[Alienware](#alienware) · [AMD](#amd) · [AOC](#aoc) · [ASRock](#asrock) · [ASUS](#asus) · [Cooler Master](#cooler-master) · [Corsair](#corsair) · [Cougar](#cougar) · [Creative](#creative) · [Dark Project](#dark-project) · [DeepRGB and others](#deeprgb-and-others) · [Edifier](#edifier) · [EVGA](#evga) · [Fnatic](#fnatic) · [GaiZhongGai](#gaizhonggai) · [GALAX](#galax) · [GameSir](#gamesir) · [Gigabyte](#gigabyte) · [Glorious](#glorious) · [HP](#hp) · [HyperX](#hyperx) · [HYTE](#hyte) · [Intel](#intel) · [ITE](#ite) · [KFA2](#kfa2) · [Lego](#lego) · [Lenovo](#lenovo) · [LG](#lg) · [Lian Li](#lian-li) · [Logitech](#logitech) · [Luxafor](#luxafor) · [Mice with the chip of Instant Microelectronics](#mice-with-the-chip-of-instant-microelectronics) · [Mountain](#mountain) · [MSI](#msi) · [Nollie](#nollie) · [NZXT](#nzxt) · [Obinslab](#obinslab) · [Palit](#palit) · [PrismRGB](#prismrgb) · [Razer](#razer) · [Roccat](#roccat) · [Skydimo](#skydimo) · [Sony](#sony) · [SRGBmods](#srgbmods) · [SteelSeries](#steelseries) · [Thermaltake](#thermaltake) · [ThingM](#thingm) · [Trust](#trust) · [Turtle Beach](#turtle-beach) · [ViewSonic](#viewsonic) · [Witmod](#witmod) · [Wooting](#wooting) · [XPG](#xpg) · [ZET GAMING](#zet-gaming)

### Alienware

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Alienware AW410K | keyboard | `04f2:1968` | no | yes | yes |
| Alienware AW510K | keyboard | `04f2:1830` | no | yes | yes |
| Alienware or Dell G computer (AW-ELC) | laptop | `187c:0550` | no | yes | - |
| Alienware or Dell G computer (AW-ELC) | laptop | `187c:0551` | no | yes | - |

### AMD

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| AMD Wraith Prism | cooler | `2516:0051` | no | yes | yes |

### AOC

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| AOC AGON AMM700 | mousepad | `3938:1162` | no | yes | yes |

### ASRock

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| ASRock DeskMini, addressable strip | strip | `26ce:01a6` | no | yes | yes |
| ASRock Polychrome mainboard | motherboard | `26ce:01a2` | no | yes | yes |

### ASUS

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| ASUS Aura addressable headers | motherboard | `0b05:1872` | no | yes | yes |
| ASUS Aura addressable headers | motherboard | `0b05:18a3` | no | yes | yes |
| ASUS Aura mainboard | motherboard | `0b05:18f3` | no | yes | yes |
| ASUS Aura mainboard | motherboard | `0b05:1939` | no | yes | yes |
| ASUS Aura mainboard | motherboard | `0b05:19af` | no | yes | yes |
| ASUS Aura mainboard | motherboard | `0b05:1bed` | no | yes | yes |
| ASUS ROG Aura Monitor Light Bar | light | `0b05:1ac8` | no | yes | yes |
| ASUS ROG Azoth 2.4GHz | keyboard | `0b05:1a85` | no | yes | yes |
| ASUS ROG Azoth USB | keyboard | `0b05:1a83` | no | yes | yes |
| ASUS ROG Balteus | mousepad | `0b05:1891` | no | yes | yes |
| ASUS ROG Balteus Qi | mousepad | `0b05:1890` | no | yes | yes |
| ASUS ROG Chakram (Wired) | mouse | `0b05:18e3` | no | yes | yes |
| ASUS ROG Chakram (Wireless) | mouse | `0b05:18e5` | no | yes | yes |
| ASUS ROG Chakram Core | mouse | `0b05:1958` | no | yes | yes |
| ASUS ROG Chakram X 2.4GHz | mouse | `0b05:1a1a` | no | yes | yes |
| ASUS ROG Chakram X USB | mouse | `0b05:1a18` | no | yes | yes |
| ASUS ROG Falchion (Wired) | keyboard | `0b05:193c` | no | yes | yes |
| ASUS ROG Falchion (Wireless) | keyboard | `0b05:193e` | no | yes | yes |
| ASUS ROG Gladius II | mouse | `0b05:1845` | no | yes | yes |
| ASUS ROG Gladius II Core | mouse | `0b05:18dd` | no | yes | yes |
| ASUS ROG Gladius II Origin | mouse | `0b05:1877` | no | yes | yes |
| ASUS ROG Gladius II Origin COD | mouse | `0b05:18b1` | no | yes | yes |
| ASUS ROG Gladius II Wireless | mouse | `0b05:18a0` | no | yes | yes |
| ASUS ROG Gladius III | mouse | `0b05:197b` | no | yes | yes |
| ASUS ROG Gladius III Core | mouse | `0b05:1c8d` | no | yes | yes |
| ASUS ROG Gladius III Wireless 2.4Ghz | mouse | `0b05:197f` | no | yes | yes |
| ASUS ROG Gladius III Wireless AimPoint 2.4Ghz | mouse | `0b05:1a72` | no | yes | yes |
| ASUS ROG Gladius III Wireless AimPoint USB | mouse | `0b05:1a70` | no | yes | yes |
| ASUS ROG Gladius III Wireless USB | mouse | `0b05:197d` | no | yes | yes |
| ASUS ROG Keris | mouse | `0b05:195c` | no | yes | yes |
| ASUS ROG Keris Wireless 2.4Ghz | mouse | `0b05:1960` | no | yes | yes |
| ASUS ROG Keris Wireless AimPoint 2.4Ghz | mouse | `0b05:1a68` | no | yes | yes |
| ASUS ROG Keris Wireless AimPoint USB | mouse | `0b05:1a66` | no | yes | yes |
| ASUS ROG Keris Wireless USB | mouse | `0b05:195e` | no | yes | yes |
| ASUS ROG PG32UQ | monitor | `0b05:19b9` | no | yes | yes |
| ASUS ROG Poseidon GeForce GTX 1080 Ti | gpu | `1043:85ec` | no | yes | - |
| ASUS ROG Pugio | mouse | `0b05:1846` | no | yes | yes |
| ASUS ROG Pugio II (Wired) | mouse | `0b05:1906` | no | yes | yes |
| ASUS ROG Pugio II (Wireless) | mouse | `0b05:1908` | no | yes | yes |
| ASUS ROG Spatha X 2.4GHz | mouse | `0b05:1979` | no | yes | yes |
| ASUS ROG Spatha X USB | mouse | `0b05:1977` | no | yes | yes |
| ASUS ROG Strix Flare | keyboard | `0b05:1875` | no | yes | yes |
| ASUS ROG Strix Flare CoD Black Ops 4 Edition | keyboard | `0b05:18af` | no | yes | yes |
| ASUS ROG Strix Flare II | keyboard | `0b05:19fe` | no | yes | yes |
| ASUS ROG Strix Flare II Animate | keyboard | `0b05:19fc` | no | yes | yes |
| ASUS ROG Strix Flare PNK LTD | keyboard | `0b05:18cf` | no | yes | yes |
| ASUS ROG STRIX GeForce GTX 1050 Gaming OC | gpu | `1043:85d8` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1050 Ti Gaming | gpu | `1043:8611` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1050 Ti Gaming OC | gpu | `1043:85cd` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1050 Ti Gaming OC | gpu | `1043:85d1` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1060 Gaming | gpu | `1043:85a4` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1060 Gaming | gpu | `1043:85ac` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1060 Gaming | gpu | `1043:865b` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1070 A8G Ti Gaming | gpu | `1043:861e` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1070 Gaming | gpu | `1043:8598` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1070 Gaming OC | gpu | `1043:8599` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1070 OC | gpu | `1043:85a2` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1070 Ti Gaming | gpu | `1043:861d` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 A8G Gaming | gpu | `1043:85aa` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 Gaming OC | gpu | `1043:8592` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 Gaming OC | gpu | `1043:85f9` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 Gaming OC 11Gbps | gpu | `1043:85e8` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 Ti Gaming | gpu | `1043:85eb` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 Ti Gaming | gpu | `1043:85f1` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 Ti Gaming OC | gpu | `1043:85e4` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1080 Ti Gaming OC | gpu | `1043:85ea` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1650 SUPER A4G Gaming | gpu | `1043:8750` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1650 SUPER Gaming OC | gpu | `1043:874f` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1660 SUPER Gaming | gpu | `1043:8754` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1660 SUPER Gaming OC | gpu | `1043:8752` | no | yes | - |
| ASUS ROG STRIX GeForce GTX 1660 Ti Gaming OC | gpu | `1043:86a5` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 A6G Gaming | gpu | `1043:868f` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 EVO Gaming | gpu | `1043:86d3` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 EVO Gaming OC | gpu | `1043:8775` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 EVO V2 Gaming | gpu | `1043:880b` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 Gaming | gpu | `1043:8690` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 Gaming OC | gpu | `1043:868e` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 Gaming OC | gpu | `1043:86d2` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 SUPER A8G EVO Gaming | gpu | `1043:8703` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 SUPER A8G Gaming | gpu | `1043:86fc` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 SUPER A8G Gaming | gpu | `1043:86fd` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 SUPER Gaming | gpu | `1043:8702` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 SUPER Gaming | gpu | `1043:8730` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2060 SUPER Gaming OC | gpu | `1043:86fb` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 A8G Gaming | gpu | `1043:8671` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 Gaming | gpu | `1043:8796` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 Gaming OC | gpu | `1043:8670` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 SUPER A8G Gaming | gpu | `1043:86ff` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 SUPER A8G Gaming | gpu | `1043:8706` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 SUPER A8G Gaming | gpu | `1043:8728` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 SUPER Gaming | gpu | `1043:8707` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 SUPER Gaming OC | gpu | `1043:8727` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2070 SUPER Gaming OC | gpu | `1043:8729` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 A8G Gaming | gpu | `1043:8660` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 Gaming | gpu | `1043:867f` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 Gaming OC | gpu | `1043:865f` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 SUPER A8G Gaming | gpu | `1043:8712` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 SUPER Gaming OC | gpu | `1043:8711` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 SUPER White OC | gpu | `1043:876b` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 Ti A11G Gaming | gpu | `1043:866b` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 Ti Gaming | gpu | `1043:866c` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 Ti Gaming | gpu | `1043:8687` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 Ti Gaming OC | gpu | `1043:866a` | no | yes | - |
| ASUS ROG STRIX GeForce RTX 2080 V2 Gaming OC | gpu | `1043:8661` | no | yes | - |
| ASUS ROG Strix Impact | mouse | `0b05:1847` | no | yes | yes |
| ASUS ROG Strix Impact II | mouse | `0b05:18e1` | no | yes | yes |
| ASUS ROG Strix Impact II Electro Punk | mouse | `0b05:1956` | no | yes | yes |
| ASUS ROG Strix Impact II Moonlight White | mouse | `0b05:19d2` | no | yes | yes |
| ASUS ROG Strix Impact II Wireless 2.4 Ghz | mouse | `0b05:1949` | no | yes | yes |
| ASUS ROG Strix Impact II Wireless USB | mouse | `0b05:1947` | no | yes | yes |
| ASUS ROG Strix Impact III | mouse | `0b05:1a88` | no | yes | yes |
| ASUS ROG STRIX Radeon RX 470 Gaming OC | gpu | `1043:04b0` | no | yes | - |
| ASUS ROG STRIX Radeon RX 480 Gaming | gpu | `1043:04fd` | no | yes | - |
| ASUS ROG STRIX Radeon RX 480 Gaming OC | gpu | `1043:04fb` | no | yes | - |
| ASUS ROG STRIX Radeon RX 560 Gaming | gpu | `1043:04bc` | no | yes | - |
| ASUS ROG STRIX Radeon RX 560 Gaming | gpu | `1043:04be` | no | yes | - |
| ASUS ROG STRIX Radeon RX 570 Gaming OC | gpu | `1043:04c2` | no | yes | - |
| ASUS ROG STRIX Radeon RX 570 Gaming OC | gpu | `1043:0588` | no | yes | - |
| ASUS ROG STRIX Radeon RX 580 Gaming OC | gpu | `1043:0517` | no | yes | - |
| ASUS ROG STRIX Radeon RX 580 Gaming TOP | gpu | `1043:0519` | no | yes | - |
| ASUS ROG STRIX Radeon RX 590 Gaming | gpu | `1043:056a` | no | yes | - |
| ASUS ROG Strix Scope | keyboard | `0b05:18f8` | no | yes | yes |
| ASUS ROG Strix Scope II | keyboard | `0b05:1ab3` | no | yes | yes |
| ASUS ROG Strix Scope II 96 RX Wireless USB | keyboard | `0b05:1b78` | no | yes | yes |
| ASUS ROG Strix Scope II 96 Wireless USB | keyboard | `0b05:1aae` | no | yes | yes |
| ASUS ROG Strix Scope II RX | keyboard | `0b05:1ab5` | no | yes | yes |
| ASUS ROG Strix Scope NX TKL Moonlight White | keyboard | `0b05:19d0` | no | yes | yes |
| ASUS ROG Strix Scope NX Wireless Deluxe 2.4GHz | keyboard | `0b05:19f8` | no | yes | yes |
| ASUS ROG Strix Scope NX Wireless Deluxe USB | keyboard | `0b05:19f6` | no | yes | yes |
| ASUS ROG Strix Scope RX | keyboard | `0b05:1951` | no | yes | yes |
| ASUS ROG Strix Scope RX EVA-02 Edition | keyboard | `0b05:1b12` | no | yes | yes |
| ASUS ROG Strix Scope RX TKL Wireless Deluxe | keyboard | `0b05:1a05` | no | yes | yes |
| ASUS ROG Strix Scope TKL | keyboard | `0b05:190c` | no | yes | yes |
| ASUS ROG Strix Scope TKL PNK LTD | keyboard | `0b05:1954` | no | yes | yes |
| ASUS ROG Strix XG279Q | monitor | `0b05:1919` | no | yes | yes |
| ASUS ROG STRIX XG27ACDNG | monitor | `0b05:1bc9` | no | yes | yes |
| ASUS ROG Strix XG27AQ | monitor | `0b05:198c` | no | yes | yes |
| ASUS ROG STRIX XG27AQDMG | monitor | `0b05:1ba3` | no | yes | yes |
| ASUS ROG STRIX XG27UCG | monitor | `0b05:1bb4` | no | yes | yes |
| ASUS ROG Strix XG27W | monitor | `0b05:1933` | no | yes | yes |
| ASUS ROG Strix XG32VC | monitor | `0b05:1968` | no | yes | yes |
| ASUS ROG Strix XG32VQ | monitor | `0b05:186e` | no | yes | yes |
| ASUS ROG SWIFT PG32UCDM | monitor | `0b05:1b2b` | no | yes | yes |
| ASUS ROG SWIFT PG32UCDMR | monitor | `0b05:1c9b` | no | yes | yes |
| ASUS ROG SWIFT PG32UCDP | monitor | `0b05:1bca` | no | yes | yes |
| ASUS ROG Throne | headset stand | `0b05:18d9` | no | yes | yes |
| ASUS ROG Throne QI | headset stand | `0b05:18c5` | no | yes | yes |
| ASUS ROG Throne QI GUNDAM | headset stand | `0b05:1994` | no | yes | yes |
| ASUS Sagaris GK1100 | keyboard | `0b05:1835` | no | yes | yes |
| ASUS TUF Gaming K1 | keyboard | `0b05:1945` | no | yes | yes |
| ASUS TUF Gaming K3 | keyboard | `0b05:194b` | no | yes | yes |
| ASUS TUF Gaming K3 GEN II | keyboard | `0b05:1b30` | no | yes | yes |
| ASUS TUF Gaming K3 GEN II MIKU EDITION | keyboard | `0b05:1c5e` | no | yes | yes |
| ASUS TUF Gaming K5 | keyboard | `0b05:1899` | no | yes | yes |
| ASUS TUF Gaming K7 | keyboard | `0b05:18aa` | no | yes | yes |
| ASUS TUF Gaming M3 | mouse | `0b05:1910` | no | yes | yes |
| ASUS TUF Gaming M3 Gen II | mouse | `0b05:1a9b` | no | yes | yes |
| ASUS TUF Gaming M5 | mouse | `0b05:1898` | no | yes | yes |
| ASUS TUF GeForce RTX 3060 Ti Gaming OC | gpu | `1043:87c6` | no | yes | - |

### Cooler Master

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Cooler Master CK351 | keyboard | `2516:014f` | no | yes | yes |
| Cooler Master CK530 | keyboard | `2516:009f` | no | yes | yes |
| Cooler Master CK530 V2 | keyboard | `2516:0147` | no | yes | yes |
| Cooler Master CK550 V1 / CK552 | keyboard | `2516:007f` | no | yes | yes |
| Cooler Master CK550 V2 | keyboard | `2516:0145` | no | yes | yes |
| Cooler Master CK721 | keyboard | `2516:016d` | no | yes | yes |
| Cooler Master CK721 (receiver) | keyboard | `2516:0183` | no | yes | yes |
| Cooler Master CK721 LINE | keyboard | `2516:01ee` | no | yes | yes |
| Cooler Master CK721 LINE (receiver) | keyboard | `2516:01f2` | no | yes | yes |
| Cooler Master GM27-FQS ARGB | monitor | `2516:01bb` | no | yes | yes |
| Cooler Master GM34-CWQ ARGB | monitor | `2516:01bf` | no | yes | yes |
| Cooler Master LED Controller A1 | strip | `2516:0173` | no | yes | yes |
| Cooler Master LED Controller A1 Mini | strip | `2516:01cb` | no | yes | yes |
| Cooler Master LED Controller A1 V2 | strip | `2516:01c9` | no | yes | yes |
| Cooler Master MasterKeys Pro L | keyboard | `2516:003b` | no | yes | yes |
| Cooler Master MasterKeys Pro S | keyboard | `2516:003c` | no | yes | yes |
| Cooler Master MK721 | keyboard | `2516:016f` | no | yes | yes |
| Cooler Master MK721 (receiver) | keyboard | `2516:01c3` | no | yes | yes |
| Cooler Master MK730 | keyboard | `2516:008f` | no | yes | yes |
| Cooler Master MK750 | keyboard | `2516:0067` | no | yes | yes |
| Cooler Master MK850 | keyboard | `2516:0069` | no | yes | yes |
| Cooler Master MM530 | mouse | `2516:0065` | no | yes | yes |
| Cooler Master MM712 | mouse | `2516:0169` | no | yes | yes |
| Cooler Master MM720 | mouse | `2516:0141` | no | yes | yes |
| Cooler Master MM730 | mouse | `2516:0165` | no | yes | yes |
| Cooler Master Radeon RX 6000 | gpu | `2516:014d` | no | yes | yes |
| Cooler Master Radeon RX 6900 | gpu | `2516:015b` | no | yes | yes |
| Cooler Master RGB controller | strip | `2516:004f` | no | yes | yes |
| Cooler Master SK620 Black | keyboard | `2516:0159` | no | yes | yes |
| Cooler Master SK620 White | keyboard | `2516:0157` | no | yes | yes |
| Cooler Master SK622 Black | keyboard | `2516:0149` | no | yes | yes |
| Cooler Master SK622 White | keyboard | `2516:014b` | no | yes | yes |
| Cooler Master SK630 | keyboard | `2516:0089` | no | yes | yes |
| Cooler Master SK650 | keyboard | `2516:008d` | no | yes | yes |
| Cooler Master SK652 | keyboard | `2516:015d` | no | yes | yes |
| Cooler Master SK653 | keyboard | `2516:01ab` | no | yes | yes |

### Corsair

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Corsair Carbide SPEC OMEGA RGB | case | `1b1c:1d04` | no | yes | yes |
| Corsair Dark Core RGB Pro SE | mouse | `1b1c:1b7e` | no | yes | yes |
| Corsair Glaive RGB | mouse | `1b1c:1b34` | no | yes | yes |
| Corsair Glaive RGB PRO | mouse | `1b1c:1b74` | no | yes | yes |
| Corsair Harpoon RGB | mouse | `1b1c:1b3c` | no | yes | yes |
| Corsair Harpoon RGB PRO | mouse | `1b1c:1b75` | no | yes | yes |
| Corsair Harpoon RGB Wireless | mouse | `1b1c:1b5e` | no | yes | yes |
| Corsair Hydro H100i Platinum | cooler | `1b1c:0c18` | no | yes | yes |
| Corsair Hydro H100i Platinum SE | cooler | `1b1c:0c19` | no | yes | yes |
| Corsair Hydro H100i PRO XT | cooler | `1b1c:0c20` | no | yes | yes |
| Corsair Hydro H100i PRO XT v2 | cooler | `1b1c:0c2d` | no | yes | yes |
| Corsair Hydro H115i Platinum | cooler | `1b1c:0c17` | no | yes | yes |
| Corsair Hydro H115i PRO XT | cooler | `1b1c:0c21` | no | yes | yes |
| Corsair Hydro H150i PRO XT | cooler | `1b1c:0c22` | no | yes | yes |
| Corsair Hydro H60i PRO XT | cooler | `1b1c:0c29` | no | yes | yes |
| Corsair iCUE H100i Elite RGB | cooler | `1b1c:0c35` | no | yes | yes |
| Corsair iCUE H100i Elite RGB White | cooler | `1b1c:0c40` | no | yes | yes |
| Corsair iCUE H115i Elite RGB | cooler | `1b1c:0c36` | no | yes | yes |
| Corsair iCUE H150i Elite RGB | cooler | `1b1c:0c37` | no | yes | yes |
| Corsair iCUE H150i Elite RGB White | cooler | `1b1c:0c41` | no | yes | yes |
| Corsair iCUE LT100 Smart Lighting Towers | strip | `1b1c:0c23` | no | yes | yes |
| Corsair Ironclaw RGB | mouse | `1b1c:1b5d` | no | yes | yes |
| Corsair Ironclaw RGB Wireless | mouse | `1b1c:1b4c` | no | yes | yes |
| Corsair Ironclaw Wireless SE | mouse | `1b1c:2b32` | no | yes | yes |
| Corsair K100 RGB | keyboard | `1b1c:1b7d` | no | yes | yes |
| Corsair K100 RGB Optical | keyboard | `1b1c:1b7c` | no | yes | yes |
| Corsair K100 RGB Optical (1bc5) | keyboard | `1b1c:1bc5` | no | yes | yes |
| Corsair K55 RGB | keyboard | `1b1c:1b3d` | no | yes | yes |
| Corsair K55 RGB PRO | keyboard | `1b1c:1ba4` | no | yes | yes |
| Corsair K55 RGB PRO XT | keyboard | `1b1c:1ba1` | no | yes | yes |
| Corsair K57 RGB Wireless | keyboard | `1b1c:1b6e` | no | yes | yes |
| Corsair K60 RGB PRO | keyboard | `1b1c:1ba0` | no | yes | yes |
| Corsair K60 RGB PRO Low Profile | keyboard | `1b1c:1bad` | no | yes | yes |
| Corsair K60 RGB PRO SE | keyboard | `1b1c:1b8d` | no | yes | yes |
| Corsair K60 RGB PRO TKL | keyboard | `1b1c:1bc7` | no | yes | yes |
| Corsair K60 RGB PRO TKL (white) | keyboard | `1b1c:1bed` | no | yes | yes |
| Corsair K65 LUX RGB | keyboard | `1b1c:1b37` | no | yes | yes |
| Corsair K65 RGB | keyboard | `1b1c:1b17` | no | yes | yes |
| Corsair K65 RGB Mini | keyboard | `1b1c:1baf` | no | yes | yes |
| Corsair K65 RGB RAPIDFIRE | keyboard | `1b1c:1b39` | no | yes | yes |
| Corsair K68 RED | keyboard | `1b1c:1b3f` | no | yes | yes |
| Corsair K68 RED SHADOW | keyboard | `1b1c:1ba5` | no | yes | yes |
| Corsair K68 RGB | keyboard | `1b1c:1b4f` | no | yes | yes |
| Corsair K70 CORE RGB | keyboard | `1b1c:1bfd` | no | yes | yes |
| Corsair K70 CORE RGB TKL | keyboard | `1b1c:2b01` | no | yes | yes |
| Corsair K70 LUX | keyboard | `1b1c:1b36` | no | yes | yes |
| Corsair K70 LUX RGB | keyboard | `1b1c:1b33` | no | yes | yes |
| Corsair K70 PRO Mini Wireless | keyboard | `1b1c:1bb6` | no | yes | yes |
| Corsair K70 PRO Mini Wireless (white) | keyboard | `1b1c:1bd3` | no | yes | yes |
| Corsair K70 PRO OPX (white) | keyboard | `1b1c:1bd4` | no | yes | yes |
| Corsair K70 RGB | keyboard | `1b1c:1b13` | no | yes | yes |
| Corsair K70 RGB MK.2 | keyboard | `1b1c:1b49` | no | yes | yes |
| Corsair K70 RGB MK.2 Low Profile | keyboard | `1b1c:1b55` | no | yes | yes |
| Corsair K70 RGB MK.2 SE | keyboard | `1b1c:1b6b` | no | yes | yes |
| Corsair K70 RGB PRO | keyboard | `1b1c:1bb3` | no | yes | yes |
| Corsair K70 RGB PRO (1bc4) | keyboard | `1b1c:1bc4` | no | yes | yes |
| Corsair K70 RGB PRO Opto | keyboard | `1b1c:1bc6` | no | yes | yes |
| Corsair K70 RGB RAPIDFIRE | keyboard | `1b1c:1b38` | no | yes | yes |
| Corsair K70 RGB TKL | keyboard | `1b1c:1b73` | no | yes | yes |
| Corsair K70 RGB TKL Champion Series | keyboard | `1b1c:1bb9` | no | yes | yes |
| Corsair K95 RGB | keyboard | `1b1c:1b11` | no | yes | yes |
| Corsair K95 RGB Platinum | keyboard | `1b1c:1b2d` | no | yes | yes |
| Corsair K95 RGB Platinum XT | keyboard | `1b1c:1b89` | no | yes | yes |
| Corsair Katar Pro | mouse | `1b1c:1b93` | no | yes | yes |
| Corsair Katar Pro XT | mouse | `1b1c:1bac` | no | yes | yes |
| Corsair Lighting Node CORE | case | `1b1c:0c1a` | no | yes | yes |
| Corsair Lighting Node PRO | case | `1b1c:0c0b` | no | yes | yes |
| Corsair LS100 Smart Lighting | strip | `1b1c:0c1e` | no | yes | yes |
| Corsair M55 RGB PRO | mouse | `1b1c:1b70` | no | yes | yes |
| Corsair M65 PRO RGB | mouse | `1b1c:1b2e` | no | yes | yes |
| Corsair M65 RGB | mouse | `1b1c:1b12` | no | yes | yes |
| Corsair M65 RGB Elite | mouse | `1b1c:1b5a` | no | yes | yes |
| Corsair M65 RGB Ultra | mouse | `1b1c:1b9e` | no | yes | yes |
| Corsair M65 RGB Ultra Wireless | mouse | `1b1c:1bb5` | no | yes | yes |
| Corsair M75 | mouse | `1b1c:1bf0` | no | yes | yes |
| Corsair M75 Wireless | mouse | `1b1c:1bf1` | no | yes | yes |
| Corsair MM700 RGB | mousepad | `1b1c:1b9b` | no | yes | yes |
| Corsair MM700 RGB 3XL | mousepad | `1b1c:1bc9` | no | yes | yes |
| Corsair MM800 RGB Polaris | mousepad | `1b1c:1b3b` | no | yes | yes |
| Corsair Nightsword RGB | mouse | `1b1c:1b5c` | no | yes | yes |
| Corsair Sabre RGB | mouse | `1b1c:1b2f` | no | yes | yes |
| Corsair Sabre RGB Optical | mouse | `1b1c:1b32` | no | yes | yes |
| Corsair Scimitar PRO RGB | mouse | `1b1c:1b3e` | no | yes | yes |
| Corsair Scimitar RGB | mouse | `1b1c:1b1e` | no | yes | yes |
| Corsair Scimitar RGB Elite | mouse | `1b1c:1b8b` | no | yes | yes |
| Corsair Scimitar RGB Elite V2 | mouse | `1b1c:1be3` | no | yes | yes |
| Corsair ST100 RGB | headset stand | `1b1c:0a34` | no | yes | yes |
| Corsair Strafe RED | keyboard | `1b1c:1b44` | no | yes | yes |
| Corsair Strafe RGB | keyboard | `1b1c:1b20` | no | yes | yes |
| Corsair Strafe RGB MK.2 | keyboard | `1b1c:1b48` | no | yes | yes |
| Corsair Vengeance RGB memory (DDR4, CMR) | memory | `029e:0058` | no | yes | - |
| Corsair Void Pro USB | headset | `1b1c:0a17` | no | yes | yes |
| Corsair Void Pro USB | headset | `1b1c:0a1d` | no | yes | yes |
| Corsair Void Pro Wireless | headset | `1b1c:0a14` | no | yes | yes |
| Corsair Void Pro Wireless | headset | `1b1c:0a1a` | no | yes | yes |

### Cougar

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Cougar 700K EVO | keyboard | `060b:7010` | no | yes | yes |

### Creative

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Creative Sound BlasterX G6 | headset | `041e:3256` | no | yes | yes |

### Dark Project

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Dark Project KD3B V2 | keyboard | `195d:2061` | no | yes | yes |

### DeepRGB and others

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Airgoo AG-DRGB04 | strip | `2486:3204` | no | yes | yes |
| Airgoo AG-DRGB08 | strip | `2486:3f08` | no | yes | yes |
| Airgoo AG-DRGB16 | strip | `2486:3216` | no | yes | yes |
| DeepRGB C16 V5 | strip | `2486:3228` | no | yes | yes |
| DeepRGB CORE V3 | strip | `2023:1226` | no | yes | yes |
| DeepRGB E16 | strip | `2023:1416` | no | yes | yes |
| DeepRGB E8 | strip | `2023:1407` | no | yes | yes |
| DeepRGB L8 V5 | strip | `2486:3208` | no | yes | yes |
| DeepRGB LED Controller | strip | `2023:1208` | no | yes | yes |
| DeepRGB LED V3 | strip | `2023:1209` | no | yes | yes |
| DeepRGB LED V4 | strip | `2486:3608` | no | yes | yes |
| DeepRGB SIG AB | strip | `2023:1210` | no | yes | yes |
| DeepRGB SIG CD | strip | `2023:1211` | no | yes | yes |
| DeepRGB Strimer Controller | strip | `2023:1215` | no | yes | yes |
| DeepRGB U16 V5 | strip | `2486:3215` | no | yes | yes |
| DeepRGB ULTRA | strip | `2023:1220` | no | yes | yes |
| DeepRGB Ultra V3 | strip | `2023:1221` | no | yes | yes |
| JPU ELITE | strip | `2023:1412` | no | yes | yes |
| NEEDMAX 10 ELITE | strip | `2023:1410` | no | yes | yes |
| YICO 08 ELITE | strip | `1368:6078` | no | yes | yes |
| YICO 08 ELITE | strip | `1368:6079` | no | yes | yes |
| YICO 14 LCD | strip | `2023:1614` | no | yes | yes |
| YICO 16 ELITE | strip | `2486:1616` | no | yes | yes |
| YICO 8 ELITE | strip | `1368:6077` | no | yes | yes |

### Edifier

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Edifier Halo PixelBar | speaker | `2d99:a106` | no | yes | yes |

### EVGA

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| EVGA X12 | mouse | `3842:2422` | no | yes | yes |
| EVGA X20 | mouse | `3842:2420` | no | yes | yes |
| EVGA X20 (wireless) | mouse | `3842:2402` | no | yes | yes |
| EVGA Z15 | keyboard | `3842:2608` | no | yes | yes |
| EVGA Z15 | keyboard | `3842:260e` | no | yes | yes |
| EVGA Z20 | keyboard | `3842:260a` | no | yes | yes |
| EVGA Z20 | keyboard | `3842:2610` | no | yes | yes |

### Fnatic

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Fnatic miniStreak | keyboard | `2f0e:0102` | no | yes | yes |
| Fnatic Streak | keyboard | `2f0e:0101` | no | yes | yes |
| Fnatic Streak65 | keyboard | `2f0e:0105` | no | yes | yes |

### GaiZhongGai

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| GaiZhongGai 17 PRO | keyboard | `3061:4771` | no | yes | yes |
| GaiZhongGai 17+4+Touch PRO | keyboard | `3061:4770` | no | yes | yes |
| GaiZhongGai 20 PRO | keyboard | `3061:4772` | no | yes | yes |
| GaiZhongGai 42 PRO | keyboard | `3061:4701` | no | yes | yes |
| GaiZhongGai 68+4 PRO | keyboard | `3061:4700` | no | yes | yes |
| GaiZhongGai Dial | keyboard | `3061:4720` | no | yes | yes |

### GALAX

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| GALAX GeForce RTX 2070 SUPER EX Gamer Black | gpu | `10de:139f` | no | yes | - |
| GALAX GeForce RTX 3070 1-Click OC | gpu | `10de:146b` | no | yes | - |
| GALAX GeForce RTX 3080 SG | gpu | `10de:1455` | no | yes | - |

### GameSir

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| GameSir Nova 2 Lite | gamepad | `3537:100f` | no | yes | yes |
| GameSir Nova 2 Lite (wireless) | gamepad | `3537:1098` | no | yes | yes |

### Gigabyte

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Gigabyte Aorus 15BKF backlight | laptop | `0414:7a44` | no | yes | yes |
| Gigabyte Aorus 15BKF keyboard | laptop | `0414:7a43` | no | yes | yes |
| Gigabyte Aorus 16X backlight | laptop | `0414:8012` | no | yes | yes |
| Gigabyte Aorus 16X keyboard | laptop | `0414:8005` | no | yes | yes |
| Gigabyte Aorus 17X backlight | laptop | `0414:7a42` | no | yes | yes |
| Gigabyte Aorus 17X keyboard | laptop | `0414:7a3f` | no | yes | yes |
| Gigabyte AORUS C300 GLASS | case | `1044:7a30` | no | yes | yes |
| Gigabyte Aorus M2 | mouse | `1044:7a40` | no | yes | yes |
| Gigabyte mainboard, addressable headers | motherboard | `048d:5702` | no | yes | - |
| Gigabyte mainboard, addressable headers | motherboard | `048d:5711` | no | yes | - |
| Gigabyte mainboard, addressable headers | motherboard | `048d:8297` | no | yes | - |

### Glorious

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Glorious Model I | mouse | `22d4:1503` | no | yes | yes |

### HP

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| HP Omen 25L, 30L, 40L or 45L | case | `103c:84fd` | no | yes | yes |

### HyperX

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| HyperX Alloy Elite 2 | keyboard | `0951:1711` | no | yes | - |
| HyperX Alloy Elite 2 (HP) | keyboard | `03f0:058f` | no | yes | - |
| HyperX Alloy Elite RGB | keyboard | `0951:16be` | no | yes | yes |
| HyperX Alloy FPS RGB | keyboard | `0951:16dc` | no | yes | yes |
| HyperX Alloy Origins | keyboard | `0951:16e5` | no | yes | - |
| HyperX Alloy Origins (HP) | keyboard | `03f0:0591` | no | yes | - |
| HyperX Alloy Origins 60 | keyboard | `0951:1734` | no | yes | - |
| HyperX Alloy Origins 60 (HP) | keyboard | `03f0:0c8e` | no | yes | - |
| HyperX Alloy Origins 65 (HP) | keyboard | `03f0:038f` | no | yes | - |
| HyperX Alloy Origins Core | keyboard | `0951:16e6` | no | yes | yes |
| HyperX Alloy Origins Core (HP) | keyboard | `03f0:098f` | no | yes | yes |
| HyperX DuoCast | microphone | `03f0:098c` | no | yes | - |
| HyperX Eve 1800 (HP) | keyboard | `03f0:08c2` | no | yes | yes |
| HyperX Fury Ultra | mousepad | `0951:1705` | no | yes | - |
| HyperX Origins 2 65 (HP) | keyboard | `03f0:0cc2` | no | yes | yes |
| HyperX Pulsefire Core | mouse | `0951:16de` | no | yes | yes |
| HyperX Pulsefire Core (HP) | mouse | `03f0:0d8f` | no | yes | yes |
| HyperX Pulsefire Dart (Wired) | mouse | `03f0:088e` | no | yes | yes |
| HyperX Pulsefire Dart (Wired) | mouse | `0951:16e2` | no | yes | yes |
| HyperX Pulsefire Dart (Wireless) | mouse | `03f0:068e` | no | yes | yes |
| HyperX Pulsefire Dart (Wireless) | mouse | `0951:16e1` | no | yes | yes |
| HyperX Pulsefire FPS Pro | mouse | `0951:16d7` | no | yes | yes |
| HyperX Pulsefire Mat | mousepad | `03f0:0f8d` | no | yes | - |
| HyperX Pulsefire Mat RGB XL | mousepad | `0951:1741` | no | yes | - |
| HyperX Pulsefire Raid | mouse | `0951:16e4` | no | yes | yes |
| HyperX Pulsefire Surge | mouse | `0951:16d3` | no | yes | yes |
| HyperX Pulsefire Surge (HP) | mouse | `03f0:0490` | no | yes | yes |
| HyperX QuadCast 2 S | microphone | `03f0:02b5` | no | yes | yes |
| HyperX QuadCast S | microphone | `0951:171f` | no | yes | - |
| HyperX QuadCast S (HP) | microphone | `03f0:028c` | no | yes | - |
| HyperX QuadCast S (HP) | microphone | `03f0:0294` | no | yes | - |
| HyperX QuadCast S (HP) | microphone | `03f0:048c` | no | yes | - |
| HyperX QuadCast S (HP) | microphone | `03f0:068c` | no | yes | - |
| HyperX QuadCast S (HP) | microphone | `03f0:0d8b` | no | yes | - |
| HyperX QuadCast S (HP) | microphone | `03f0:0f8b` | no | yes | - |

### HYTE

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| HYTE Keeb TKL | keyboard | `3402:0300` | no | yes | yes |

### Intel

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Intel Arc A770 Limited Edition | gpu | `2516:01b5` | no | yes | yes |

### ITE

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Laptop keyboard (ITE 8291) | keyboard | `048d:6004` | no | yes | yes |
| Laptop keyboard (ITE 8291) | keyboard | `048d:6006` | no | yes | yes |
| Laptop keyboard (ITE 8291) | keyboard | `048d:600b` | no | yes | yes |
| Laptop keyboard (ITE 8291) | keyboard | `048d:ce00` | no | yes | yes |

### KFA2

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| KFA2 GeForce RTX 2070 EX | gpu | `10de:12fe` | no | yes | - |
| KFA2 GeForce RTX 2070 OC | gpu | `10de:12ff` | no | yes | - |
| KFA2 GeForce RTX 2080 EX OC | gpu | `10de:12b0` | no | yes | - |
| KFA2 GeForce RTX 2080 SUPER EX OC | gpu | `10de:13a1` | no | yes | - |
| KFA2 GeForce RTX 2080 Ti EX OC | gpu | `10de:1323` | no | yes | - |

### Lego

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Lego Dimensions Toy Pad | accessory | `0e6f:0241` | no | yes | yes |

### Lenovo

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Lenovo Legion K500 | keyboard | `17ef:60d5` | no | yes | yes |
| Lenovo Legion K510 Mini Pro | keyboard | `17ef:619a` | no | yes | yes |
| Lenovo Legion T5 (30AGB10) | case | `17ef:c955` | no | yes | yes |
| Lenovo Legion T5 (30IAS10) | case | `17ef:c955` | no | yes | yes |

### LG

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| LG 27GN950-B | monitor | `043e:9a8a` | no | yes | yes |

### Lian Li

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Lian Li Strimer Plus L-Connect 3 | accessory | `0cf2:a200` | no | yes | yes |
| Lian Li UNI HUB AL V2 | fan | `0cf2:a104` | no | yes | yes |
| Lian Li UNI HUB SL | fan | `0cf2:a100` | no | yes | yes |
| Lian Li UNI HUB SL V2 | fan | `0cf2:a103` | no | yes | yes |
| Lian Li UNI HUB SL V2 (0cf2:a105) | fan | `0cf2:a105` | no | yes | yes |

### Logitech

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Logitech G Pro Wireless (on its cable) | mouse | `046d:c088` | no | yes | yes |
| Logitech G13 | keypad | `046d:c21c` | no | yes | - |
| Logitech G213 | keyboard | `046d:c336` | no | yes | yes |
| Logitech G510 | keyboard | `046d:c22d` | no | yes | - |
| Logitech G510 (with headphones) | keyboard | `046d:c22e` | no | yes | - |
| Logitech G560 | speaker | `046d:0a78` | no | yes | yes |
| Logitech G633 | headset | `046d:0a5c` | no | yes | yes |
| Logitech G635 | headset | `046d:0a89` | no | yes | yes |
| Logitech G733 | headset | `046d:0ab5` | no | yes | yes |
| Logitech G733 | headset | `046d:0afe` | no | yes | yes |
| Logitech G733 | headset | `046d:0b1f` | no | yes | yes |
| Logitech G915 | keyboard | `046d:c541` | no | yes | yes |
| Logitech G915 (on its cable) | keyboard | `046d:c33e` | no | yes | yes |
| Logitech G915 or G915 TKL | keyboard | `046d:c547` | no | yes | yes |
| Logitech G915 TKL | keyboard | `046d:c545` | no | yes | yes |
| Logitech G915 TKL (on its cable) | keyboard | `046d:c343` | no | yes | yes |
| Logitech G933 | headset | `046d:0a5b` | no | yes | yes |
| Logitech Powerplay | mousepad | `046d:c53a` | no | yes | yes |
| Logitech X56 stick | gamepad | `0738:2221` | no | yes | yes |
| Logitech X56 throttle | gamepad | `0738:a221` | no | yes | yes |
| Mouse on a Logitech Lightspeed receiver | mouse | `046d:c539` | no | yes | yes |

### Luxafor

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Luxafor Flag | light | `04d8:f372` | no | yes | yes |

### Mice with the chip of Instant Microelectronics

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Advanced GTA 250 | mouse | `30fa:1030` | no | yes | yes |
| Anko KM43243952 | mouse | `30fa:1440` | no | yes | yes |
| Anko KM43277483 | mouse | `30fa:1540` | no | yes | yes |
| Ant Esports GM600 | mouse | `30fa:1040` | no | yes | yes |

### Mountain

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Mountain Everest 60 ANSI | keyboard | `3282:0005` | no | yes | yes |
| Mountain Everest 60 ISO | keyboard | `3282:0006` | no | yes | yes |

### MSI

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| MSI A520M PRO | motherboard | `1462:7d14` | no | yes | - |
| MSI B450M BAZOOKA MAX WIFI | motherboard | `1462:7c87` | no | yes | - |
| MSI B550M PRO-VDH WIFI | motherboard | `1462:7c95` | no | yes | - |
| MSI Clutch GM11 | mouse | `0db0:0d11` | no | yes | yes |
| MSI M99 Pro | mouse | `04d9:a31c` | **yes** | yes | yes |
| MSI MAG B460 TOMAHAWK | motherboard | `1462:7c81` | no | yes | - |
| MSI MAG B460M MORTAR WIFI | motherboard | `1462:7c82` | no | yes | - |
| MSI MAG B550 TOMAHAWK | motherboard | `1462:7c91` | no | yes | - |
| MSI MAG B550M MORTAR | motherboard | `1462:7c94` | no | yes | - |
| MSI MAG B560 TOMAHAWK WIFI | motherboard | `1462:7d15` | no | yes | - |
| MSI MAG B560M MORTAR | motherboard | `1462:7d17` | no | yes | - |
| MSI MAG B560M PRO-VDH | motherboard | `1462:7d18` | no | yes | - |
| MSI MAG B650M MORTAR WIFI | motherboard | `1462:7d76` | no | yes | - |
| MSI MAG B660 MORTAR MAX WIFI DDR4 | motherboard | `1462:7d97` | no | yes | - |
| MSI MAG B660 MORTAR WIFI DDR4 | motherboard | `1462:7d42` | no | yes | - |
| MSI MAG B660M TOMAHAWK WIFI DDR4 | motherboard | `1462:7d41` | no | yes | - |
| MSI MAG B760 TOMAHAWK WIFI DDR5 | motherboard | `1462:7d96` | no | yes | - |
| MSI MAG X570S TOMAHAWK MAX WIFI | motherboard | `1462:7d54` | no | yes | - |
| MSI MAG Z490 TOMAHAWK | motherboard | `1462:7c80` | no | yes | - |
| MSI MAG Z590 TOMAHAWK | motherboard | `1462:7d08` | no | yes | - |
| MSI MAG Z790 TOMAHAWK WIFI | motherboard | `1462:7d91` | no | yes | - |
| MSI MEG B550 UNIFY | motherboard | `1462:7d13` | no | yes | - |
| MSI MEG X570S ACE MAX | motherboard | `1462:7d50` | no | yes | - |
| MSI MEG X670E ACE | motherboard | `1462:7d69` | no | yes | - |
| MSI MEG Z490 ACE | motherboard | `1462:7c71` | no | yes | - |
| MSI MEG Z490I UNIFY | motherboard | `1462:7c77` | no | yes | - |
| MSI MEG Z690 UNIFY-X | motherboard | `1462:7d28` | no | yes | - |
| MSI monitor with Mystic Light | monitor | `1462:3fa4` | no | yes | yes |
| MSI MPG B550 GAMING CARBON WIFI | motherboard | `1462:7c90` | no | yes | - |
| MSI MPG B550I GAMING EDGE WIFI | motherboard | `1462:7c92` | no | yes | - |
| MSI MPG B560I GAMIING EDGE WIFI | motherboard | `1462:7d19` | no | yes | - |
| MSI MPG B650I EDGE WIFI | motherboard | `1462:7d73` | no | yes | - |
| MSI MPG B760i EDGE WIFI DDR4 | motherboard | `1462:7d40` | no | yes | - |
| MSI MPG EDGE WIFI DDR4 | motherboard | `1462:7d31` | no | yes | - |
| MSI MPG X570S CARBON EK X | motherboard | `1462:7d52` | no | yes | - |
| MSI MPG X570S EDGE MAX WIFI | motherboard | `1462:7d53` | no | yes | - |
| MSI MPG X670E Carbon WIFI | motherboard | `1462:7d70` | no | yes | - |
| MSI MPG Z490 GAMING CARBON WIFI | motherboard | `1462:7c73` | no | yes | - |
| MSI MPG Z490 GAMING EDGE WIFI | motherboard | `1462:7c79` | no | yes | - |
| MSI MPG Z490 GAMING PLUS | motherboard | `1462:7c75` | no | yes | - |
| MSI MPG Z590 GAMING EDGE WIFI | motherboard | `1462:7d07` | no | yes | - |
| MSI MPG Z590 GAMING FORCE | motherboard | `1462:7d06` | no | yes | - |
| MSI MPG Z590 GODLIKE | motherboard | `1462:7d03` | no | yes | - |
| MSI MPG Z690 CARBON WIFI | motherboard | `1462:7d30` | no | yes | - |
| MSI MPG Z790 CARBON WIFI | motherboard | `1462:7d89` | no | yes | - |
| MSI PRO B660-A DDR4 | motherboard | `1462:7d59` | no | yes | - |
| MSI PRO B660M-A WIFI DDR4 | motherboard | `1462:7d43` | no | yes | - |
| MSI PRO B760M-A WIFI DDR4 | motherboard | `1462:7d99` | no | yes | - |
| MSI PRO B760M-VC WIFI (MS-7D37) - fans on JRAINBOW2 | motherboard | `1462:7d37` | no | yes | - |
| MSI PRO Z690-A WIFI DDR4 | motherboard | `1462:7d25` | no | yes | - |
| MSI PRO Z690-P DDR4 | motherboard | `1462:7d36` | no | yes | - |
| MSI PRO Z790-A WIFI DDR4 | motherboard | `1462:7e07` | no | yes | - |
| MSI PRO Z790-P WIFI DDR4 | motherboard | `1462:7e06` | no | yes | - |
| MSI Titan GT77HX keyboard | keyboard | `1038:113a` | **yes** | yes | SteelSeries GG |
| MSI Titan GT77HX rear lights | strip | `1038:1146` | no | - | - |
| MSI Vigor GK30 | keyboard | `0db0:0b30` | no | yes | yes |
| MSI Z490 PLUS | motherboard | `1462:7c98` | no | yes | - |
| MSI Z590-A PRO WIFI | motherboard | `1462:7d09` | no | yes | - |

### Nollie

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Nollie 1 (firmware 2) | strip | `16d5:1f11` | no | yes | yes |
| Nollie 1 (firmware 2.1) | strip | `16d5:2a01` | no | yes | yes |
| Nollie 16 | strip | `3061:4716` | no | yes | yes |
| Nollie 16 (firmware 2) | strip | `16d5:4716` | no | yes | yes |
| Nollie 16 (firmware 2.1) | strip | `16d5:2a16` | no | yes | yes |
| Nollie 28 12 | strip | `16d2:1616` | no | yes | yes |
| Nollie 32 | strip | `3061:4714` | no | yes | yes |
| Nollie 32 (firmware 2) | strip | `16d5:4714` | no | yes | yes |
| Nollie 32 (firmware 2.1) | strip | `16d5:2a32` | no | yes | yes |
| Nollie 8 | strip | `16d2:1f01` | no | yes | yes |
| Nollie 8 (firmware 2.1) | strip | `16d5:2a08` | no | yes | yes |
| Nollie L1 | strip | `16d2:1617` | no | yes | yes |
| Nollie L2 | strip | `16d2:1618` | no | yes | yes |

### NZXT

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| NZXT 2023 RGB Controller | strip | `1e71:2012` | no | yes | yes |
| NZXT 2023 RGB Controller (1e71:2021) | strip | `1e71:2021` | no | yes | yes |
| NZXT HUE 2 | accessory | `1e71:2001` | no | yes | yes |
| NZXT HUE 2 Ambient | accessory | `1e71:2002` | no | yes | yes |
| NZXT Kraken M22 | cooler | `1e71:1715` | no | yes | yes |
| NZXT Kraken X42, X52, X62 or X72 | cooler | `1e71:170e` | no | yes | yes |
| NZXT Kraken X53, X63 or X73 | cooler | `1e71:2007` | no | yes | yes |
| NZXT Kraken X53, X63 or X73 RGB | cooler | `1e71:2014` | no | yes | yes |
| NZXT Lift | mouse | `1e71:2100` | no | yes | yes |
| NZXT RGB & Fan Controller | accessory | `1e71:2009` | no | yes | yes |
| NZXT RGB & Fan Controller | accessory | `1e71:200e` | no | yes | yes |
| NZXT RGB & Fan Controller | accessory | `1e71:2010` | no | yes | yes |
| NZXT RGB & Fan Controller with 6 light channels | accessory | `1e71:2020` | no | yes | yes |
| NZXT Smart Device V2 | accessory | `1e71:2006` | no | yes | yes |
| NZXT Smart Device V2 | accessory | `1e71:200d` | no | yes | yes |
| NZXT Smart Device V2 | accessory | `1e71:200f` | no | yes | yes |

### Obinslab

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Anne Pro 2 | keyboard | `04d9:a292` | no | yes | yes |
| Anne Pro 2 (C18) | keyboard | `04d9:a293` | no | yes | yes |
| Anne Pro 2 (Hexcore) | keyboard | `3311:a297` | no | yes | yes |

### Palit

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Palit GeForce GTX 1060 | gpu | `10de:1c03` | no | yes | - |
| Palit GeForce GTX 1070 | gpu | `10de:1b81` | no | yes | - |
| Palit GeForce GTX 1070 Ti | gpu | `10de:1b82` | no | yes | - |
| Palit GeForce GTX 1080 | gpu | `10de:1b80` | no | yes | - |
| Palit GeForce GTX 1080 Ti | gpu | `10de:1b06` | no | yes | - |

### PrismRGB

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| PrismRGB Prism 8 (firmware 2.1) | strip | `16d5:2c08` | no | yes | yes |
| PrismRGB Prism 8 or Nollie 8 (firmware 2) | strip | `16d5:1f01` | no | yes | yes |

### Razer

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Lian Li O11 Dynamic - Razer Edition | strip | `1532:0f13` | no | yes | - |
| Razer Abyssus 1800 | mouse | `1532:0020` | no | settings only | - |
| Razer Abyssus 2000 | mouse | `1532:005e` | no | settings only | - |
| Razer Abyssus 2014 | mouse | `1532:0042` | no | settings only | - |
| Razer Abyssus Elite (D.Va Edition) | mouse | `1532:006a` | no | yes | Razer Synapse |
| Razer Abyssus Essential | mouse | `1532:006b` | no | yes | Razer Synapse |
| Razer Abyssus V2 | mouse | `1532:005b` | no | settings only | - |
| Razer Base Station Chroma | headset stand | `1532:0f08` | no | yes | - |
| Razer Base Station V2 Chroma | headset stand | `1532:0f20` | no | yes | - |
| Razer Basilisk | mouse | `1532:0064` | no | yes | Razer Synapse |
| Razer Basilisk Essential | mouse | `1532:0065` | no | yes | Razer Synapse |
| Razer Basilisk Mobile (Receiver) | mouse | `1532:00d4` | no | settings only | - |
| Razer Basilisk Mobile (Wired) | mouse | `1532:00d3` | no | settings only | - |
| Razer Basilisk Ultimate (Receiver) | mouse | `1532:0088` | no | yes | Razer Synapse |
| Razer Basilisk Ultimate (Wired) | mouse | `1532:0086` | no | yes | Razer Synapse |
| Razer Basilisk V2 | mouse | `1532:0085` | no | yes | Razer Synapse |
| Razer Basilisk V3 | mouse | `1532:0099` | no | yes | Razer Synapse |
| Razer Basilisk V3 35K | mouse | `1532:00cb` | no | yes | Razer Synapse |
| Razer Basilisk V3 Pro (Wired) | mouse | `1532:00aa` | no | yes | Razer Synapse |
| Razer Basilisk V3 Pro (Wireless) | mouse | `1532:00ab` | no | yes | Razer Synapse |
| Razer Basilisk V3 Pro 35K (Wired) | mouse | `1532:00cc` | no | yes | Razer Synapse |
| Razer Basilisk V3 Pro 35K (Wireless) | mouse | `1532:00cd` | no | yes | Razer Synapse |
| Razer Basilisk V3 Pro 35K Phantom Green Edition (Wired) | mouse | `1532:00d6` | no | yes | Razer Synapse |
| Razer Basilisk V3 Pro 35K Phantom Green Edition (Wireless) | mouse | `1532:00d7` | no | yes | Razer Synapse |
| Razer Basilisk V3 X HyperSpeed | mouse | `1532:00b9` | no | yes | Razer Synapse |
| Razer Basilisk V4 Pro (Wired) | mouse | `1532:00e2` | no | yes | Razer Synapse |
| Razer Basilisk V4 Pro (Wireless) | mouse | `1532:00e3` | no | yes | Razer Synapse |
| Razer Basilisk X HyperSpeed | mouse | `1532:0083` | no | settings only | - |
| Razer BlackWidow (2019) | keyboard | `1532:0241` | no | yes | Razer Synapse |
| Razer BlackWidow Chroma | keyboard | `1532:0203` | no | yes | Razer Synapse |
| Razer BlackWidow Chroma (Overwatch) | keyboard | `1532:0211` | no | yes | Razer Synapse |
| Razer BlackWidow Chroma V2 | keyboard | `1532:0221` | no | yes | Razer Synapse |
| Razer BlackWidow Elite | keyboard | `1532:0228` | no | yes | Razer Synapse |
| Razer BlackWidow Essential | keyboard | `1532:0237` | no | yes | Razer Synapse |
| Razer BlackWidow Tournament Edition Chroma | keyboard | `1532:0209` | no | yes | Razer Synapse |
| Razer BlackWidow V3 | keyboard | `1532:024e` | no | yes | Razer Synapse |
| Razer BlackWidow V3 Mini HyperSpeed (Wired) | keyboard | `1532:0258` | no | yes | Razer Synapse |
| Razer BlackWidow V3 Mini HyperSpeed (Wireless) | keyboard | `1532:0271` | no | yes | Razer Synapse |
| Razer BlackWidow V3 Pro (Wired) | keyboard | `1532:025a` | no | yes | Razer Synapse |
| Razer BlackWidow V3 Pro (Wireless) | keyboard | `1532:025c` | no | yes | Razer Synapse |
| Razer BlackWidow V3 Tenkeyless | keyboard | `1532:0a24` | no | yes | Razer Synapse |
| Razer BlackWidow V4 | keyboard | `1532:0287` | **yes** | yes | Razer Synapse |
| Razer BlackWidow V4 75% | keyboard | `1532:02a5` | no | yes | Razer Synapse |
| Razer BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wired) | keyboard | `1532:02d4` | no | yes | Razer Synapse |
| Razer BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wireless) | keyboard | `1532:02d2` | no | yes | Razer Synapse |
| Razer BlackWidow V4 Mini HyperSpeed (Wired) | keyboard | `1532:02b9` | no | yes | Razer Synapse |
| Razer BlackWidow V4 Mini HyperSpeed (Wireless) | keyboard | `1532:02ba` | no | yes | Razer Synapse |
| Razer BlackWidow V4 Pro | keyboard | `1532:028d` | no | yes | Razer Synapse |
| Razer Blackwidow V4 Pro 75% (Wired) | keyboard | `1532:02b3` | no | yes | Razer Synapse |
| Razer Blackwidow V4 Pro 75% (Wireless) | keyboard | `1532:02b4` | no | yes | Razer Synapse |
| Razer BlackWidow V4 Tenkeyless HyperSpeed (Wired) | keyboard | `1532:02d7` | no | yes | Razer Synapse |
| Razer BlackWidow V4 Tenkeyless HyperSpeed (Wireless) | keyboard | `1532:02d5` | no | yes | Razer Synapse |
| Razer BlackWidow V4 X | keyboard | `1532:0293` | no | yes | Razer Synapse |
| Razer BlackWidow X Chroma | keyboard | `1532:0216` | no | yes | Razer Synapse |
| Razer BlackWidow X Tournament Edition Chroma | keyboard | `1532:021a` | no | yes | Razer Synapse |
| Razer Blade (Late 2016) | laptop | `1532:0224` | no | yes | - |
| Razer Blade 14 (2021) | laptop | `1532:0270` | no | yes | - |
| Razer Blade 14 (2022) | laptop | `1532:028c` | no | yes | - |
| Razer Blade 14 (2023) | laptop | `1532:029d` | no | yes | - |
| Razer Blade 14 (2024) | laptop | `1532:02b6` | no | yes | - |
| Razer Blade 14 (2025) | laptop | `1532:02c5` | no | yes | - |
| Razer Blade 15 (2018) | laptop | `1532:0233` | no | yes | - |
| Razer Blade 15 (2021 Base) | laptop | `1532:027a` | no | yes | - |
| Razer Blade 15 (2023) | laptop | `1532:029e` | no | yes | - |
| Razer Blade 15 Advanced (2019) | laptop | `1532:023a` | no | yes | - |
| Razer Blade 15 Advanced (2020) | laptop | `1532:0253` | no | yes | - |
| Razer Blade 15 Advanced (Early 2021) | laptop | `1532:026d` | no | yes | - |
| Razer Blade 15 Advanced (Early 2022) | laptop | `1532:028a` | no | yes | - |
| Razer Blade 15 Advanced (Mid 2021) | laptop | `1532:0276` | no | yes | - |
| Razer Blade 15 Base (2018) | laptop | `1532:023b` | no | yes | - |
| Razer Blade 15 Base (Early 2020) | laptop | `1532:0255` | no | yes | - |
| Razer Blade 15 Base (Early 2021) | laptop | `1532:026f` | no | yes | - |
| Razer Blade 15 Base (Late 2020) | laptop | `1532:0268` | no | yes | - |
| Razer Blade 15 Base (Mid 2019) | laptop | `1532:0246` | no | yes | - |
| Razer Blade 15 Mercury (2018) | laptop | `1532:0240` | no | yes | - |
| Razer Blade 15 Mercury (Mid 2019) | laptop | `1532:0245` | no | yes | - |
| Razer Blade 15 Studio Edition (2019) | laptop | `1532:024d` | no | yes | - |
| Razer Blade 16 (2023) | laptop | `1532:029f` | no | yes | - |
| Razer Blade 16 (2025) | laptop | `1532:02c6` | no | yes | - |
| Razer Blade 16 (2026) | laptop | `1532:02e0` | no | yes | - |
| Razer Blade 17 (2022) | laptop | `1532:028b` | no | yes | - |
| Razer Blade 17 Pro (Early 2021) | laptop | `1532:026e` | no | yes | - |
| Razer Blade 17 Pro (Mid 2021) | laptop | `1532:0279` | no | yes | - |
| Razer Blade 18 (2023) | laptop | `1532:02a0` | no | yes | - |
| Razer Blade 18 (2024) | laptop | `1532:02b8` | no | yes | - |
| Razer Blade 18 (2025) | laptop | `1532:02c7` | no | yes | - |
| Razer Blade 18 (2026) | laptop | `1532:02e1` | no | yes | - |
| Razer Blade Advanced (Late 2019) | laptop | `1532:024b` | no | yes | - |
| Razer Blade Pro (2017) | laptop | `1532:0225` | no | yes | - |
| Razer Blade Pro (Late 2016) | laptop | `1532:0210` | no | yes | - |
| Razer Blade Pro (Late 2019) | laptop | `1532:024c` | no | yes | - |
| Razer Blade Pro 17 (2019) | laptop | `1532:0234` | no | yes | - |
| Razer Blade Pro 17 (Early 2020) | laptop | `1532:0256` | no | yes | - |
| Razer Blade Pro FullHD (2017) | laptop | `1532:022f` | no | yes | - |
| Razer Blade QHD | laptop | `1532:020f` | no | yes | - |
| Razer Blade Stealth | laptop | `1532:0205` | no | yes | - |
| Razer Blade Stealth (2019) | laptop | `1532:0239` | no | yes | - |
| Razer Blade Stealth (Early 2020) | laptop | `1532:0252` | no | yes | - |
| Razer Blade Stealth (Late 2016) | laptop | `1532:0220` | no | yes | - |
| Razer Blade Stealth (Late 2017) | laptop | `1532:0232` | no | yes | - |
| Razer Blade Stealth (Late 2019) | laptop | `1532:024a` | no | yes | - |
| Razer Blade Stealth (Late 2020) | laptop | `1532:0259` | no | yes | - |
| Razer Blade Stealth (Mid 2017) | laptop | `1532:022d` | no | yes | - |
| Razer Book 13 (2020) | laptop | `1532:026a` | no | yes | - |
| Razer Chroma Hardware Development Kit (HDK) | strip | `1532:0f09` | no | yes | - |
| Razer Chroma PC Case Lighting Kit | strip | `1532:0f0e` | no | yes | - |
| Razer Cobra | mouse | `1532:00a3` | no | yes | Razer Synapse |
| Razer Cobra HyperSpeed (Wired) | mouse | `1532:00da` | no | settings only | - |
| Razer Cobra HyperSpeed (Wireless) | mouse | `1532:00db` | no | settings only | - |
| Razer Cobra Pro (Wired) | mouse | `1532:00af` | no | yes | Razer Synapse |
| Razer Cobra Pro (Wireless) | mouse | `1532:00b0` | no | yes | Razer Synapse |
| Razer Core | gpu | `1532:0215` | no | yes | - |
| Razer Core X Chroma | gpu | `1532:0f1a` | no | yes | - |
| Razer Cynosa Chroma | keyboard | `1532:022a` | no | yes | Razer Synapse |
| Razer Cynosa Chroma Pro | keyboard | `1532:022c` | no | yes | Razer Synapse |
| Razer Cynosa Lite | keyboard | `1532:023f` | no | yes | Razer Synapse |
| Razer Cynosa V2 | keyboard | `1532:025e` | no | yes | Razer Synapse |
| Razer DeathAdder 1800 | mouse | `1532:0038` | no | settings only | - |
| Razer DeathAdder 2000 | mouse | `1532:004f` | no | settings only | - |
| Razer DeathAdder 2000 | mouse | `1532:005f` | no | settings only | - |
| Razer DeathAdder 2013 | mouse | `1532:0037` | no | settings only | - |
| Razer DeathAdder 3500 | mouse | `1532:0054` | no | settings only | - |
| Razer DeathAdder Chroma | mouse | `1532:0043` | no | yes | Razer Synapse |
| Razer DeathAdder Elite | mouse | `1532:005c` | no | yes | Razer Synapse |
| Razer DeathAdder Essential | mouse | `1532:006e` | no | yes | Razer Synapse |
| Razer DeathAdder Essential (2021) | mouse | `1532:0098` | no | yes | Razer Synapse |
| Razer DeathAdder Essential (White Edition) | mouse | `1532:0071` | no | yes | Razer Synapse |
| Razer DeathAdder V2 | mouse | `1532:0084` | no | yes | Razer Synapse |
| Razer DeathAdder V2 Lite | mouse | `1532:00a1` | no | yes | Razer Synapse |
| Razer DeathAdder V2 Mini | mouse | `1532:008c` | no | yes | Razer Synapse |
| Razer DeathAdder V2 Pro (Wired) | mouse | `1532:007c` | no | yes | Razer Synapse |
| Razer DeathAdder V2 Pro (Wireless) | mouse | `1532:007d` | no | yes | Razer Synapse |
| Razer DeathAdder V2 X HyperSpeed | mouse | `1532:009c` | no | settings only | - |
| Razer DeathAdder V3 | mouse | `1532:00b2` | no | settings only | - |
| Razer DeathAdder V3 HyperSpeed (Wired) | mouse | `1532:00c4` | no | settings only | - |
| Razer DeathAdder V3 HyperSpeed (Wireless) | mouse | `1532:00c5` | no | settings only | - |
| Razer DeathAdder V3 Pro (Wired) | mouse | `1532:00b6` | no | settings only | - |
| Razer DeathAdder V3 Pro (Wired) | mouse | `1532:00c2` | no | settings only | - |
| Razer DeathAdder V3 Pro (Wireless) | mouse | `1532:00b7` | no | settings only | - |
| Razer DeathAdder V3 Pro (Wireless) | mouse | `1532:00c3` | no | settings only | - |
| Razer DeathAdder V4 Pro (Wired) | mouse | `1532:00be` | no | settings only | - |
| Razer DeathAdder V4 Pro (Wireless) | mouse | `1532:00bf` | no | settings only | - |
| Razer DeathStalker Chroma | keyboard | `1532:0204` | no | yes | Razer Synapse |
| Razer DeathStalker V2 | keyboard | `1532:0295` | no | yes | Razer Synapse |
| Razer DeathStalker V2 Pro (Wired) | keyboard | `1532:0292` | no | yes | Razer Synapse |
| Razer DeathStalker V2 Pro (Wireless) | keyboard | `1532:0290` | no | yes | Razer Synapse |
| Razer DeathStalker V2 Pro TKL (Wired) | keyboard | `1532:0298` | no | yes | Razer Synapse |
| Razer DeathStalker V2 Pro TKL (Wireless) | keyboard | `1532:0296` | no | yes | Razer Synapse |
| Razer Diamondback Chroma | mouse | `1532:004c` | no | yes | Razer Synapse |
| Razer Firefly | mousepad | `1532:0c00` | no | yes | Razer Synapse |
| Razer Firefly V2 | mousepad | `1532:0c04` | no | yes | Razer Synapse |
| Razer Firefly V2 Pro | mousepad | `1532:0c08` | no | yes | Razer Synapse |
| Razer Goliathus | mousepad | `1532:0c01` | no | yes | Razer Synapse |
| Razer Goliathus Chroma 3XL | mousepad | `1532:0c06` | no | yes | Razer Synapse |
| Razer Goliathus Extended Chroma | mousepad | `1532:0c02` | **yes** | yes | Razer Synapse |
| Razer Huntsman | keyboard | `1532:0227` | no | yes | Razer Synapse |
| Razer Huntsman Elite | keyboard | `1532:0226` | no | yes | Razer Synapse |
| Razer Huntsman Mini | keyboard | `1532:0257` | no | yes | Razer Synapse |
| Razer Huntsman Mini (JP) | keyboard | `1532:0269` | no | yes | Razer Synapse |
| Razer Huntsman Mini Analog | keyboard | `1532:0282` | no | yes | Razer Synapse |
| Razer Huntsman Tournament Edition | keyboard | `1532:0243` | no | yes | Razer Synapse |
| Razer Huntsman V2 | keyboard | `1532:026c` | no | yes | Razer Synapse |
| Razer Huntsman V2 Analog | keyboard | `1532:0266` | no | yes | Razer Synapse |
| Razer Huntsman V2 TKL | keyboard | `1532:026b` | no | yes | Razer Synapse |
| Razer Huntsman V3 HE Magnetic Mini | keyboard | `1532:02e4` | no | yes | Razer Synapse |
| Razer Huntsman V3 HE Magnetic Tenkeyless 8KHz | keyboard | `1532:02ea` | no | yes | Razer Synapse |
| Razer Huntsman V3 Pro | keyboard | `1532:02a6` | no | yes | Razer Synapse |
| Razer Huntsman V3 Pro 8KHz | keyboard | `1532:02cf` | no | yes | Razer Synapse |
| Razer Huntsman V3 Pro Mini | keyboard | `1532:02b0` | no | yes | Razer Synapse |
| Razer Huntsman V3 Pro TKL | keyboard | `1532:02a7` | no | yes | Razer Synapse |
| Razer HyperPolling Wireless Dongle | mouse | `1532:00b3` | no | settings only | - |
| Razer Imperator 2012 | mouse | `1532:002f` | no | settings only | - |
| Razer Joro | keyboard | `1532:02cd` | no | yes | Razer Synapse |
| Razer Kraken 7.1 Chroma | headset | `1532:0504` | no | yes | Razer Synapse |
| Razer Kraken 7.1 V2 | headset | `1532:0510` | no | yes | Razer Synapse |
| Razer Kraken Kitty Black Edition V2 | headset | `1532:0560` | no | yes | Razer Synapse |
| Razer Kraken Kitty Edition | headset | `1532:0f19` | no | yes | Razer Synapse |
| Razer Kraken Kitty V2 Pro | headset | `1532:0554` | no | yes | Razer Synapse |
| Razer Kraken Kitty V3 Pro (Wired) | headset | `1532:0587` | no | yes | Razer Synapse |
| Razer Kraken Kitty V3 Pro (Wireless) | headset | `1532:0588` | no | yes | Razer Synapse |
| Razer Kraken Ultimate | headset | `1532:0527` | no | yes | Razer Synapse |
| Razer Kraken V3 | headset | `1532:0549` | no | yes | Razer Synapse |
| Razer Kraken V3 HyperSense | headset | `1532:0533` | no | yes | Razer Synapse |
| Razer Kraken V3 X | headset | `1532:0537` | no | yes | Razer Synapse |
| Razer Kraken V4 (Wired) | headset | `1532:056b` | no | yes | Razer Synapse |
| Razer Kraken V4 (Wireless) | headset | `1532:056c` | no | yes | Razer Synapse |
| Razer Lancehead (Wired) | mouse | `1532:0059` | no | yes | Razer Synapse |
| Razer Lancehead (Wireless) | mouse | `1532:005a` | no | yes | Razer Synapse |
| Razer Lancehead Tournament Edition | mouse | `1532:0060` | no | yes | Razer Synapse |
| Razer Lancehead Wireless (Receiver) | mouse | `1532:006f` | no | yes | Razer Synapse |
| Razer Lancehead Wireless (Wired) | mouse | `1532:0070` | no | yes | Razer Synapse |
| Razer Laptop Stand Chroma | strip | `1532:0f0d` | no | yes | - |
| Razer Laptop Stand Chroma V2 | strip | `1532:0f2b` | no | yes | - |
| Razer Leviathan V2 | speaker | `1532:0532` | no | yes | yes |
| Razer Leviathan V2 X | speaker | `1532:054a` | no | yes | yes |
| Razer Mamba (Wired) | mouse | `1532:0044` | no | yes | Razer Synapse |
| Razer Mamba (Wireless) | mouse | `1532:0045` | no | yes | Razer Synapse |
| Razer Mamba 2012 (Wired) | mouse | `1532:0024` | no | yes | Razer Synapse |
| Razer Mamba 2012 (Wireless) | mouse | `1532:0025` | no | yes | Razer Synapse |
| Razer Mamba Elite (Wired) | mouse | `1532:006c` | no | yes | Razer Synapse |
| Razer Mamba Hyperflux (Wired) | mouse | `1532:0069` | no | yes | Razer Synapse |
| Razer Mamba Tournament Edition | mouse | `1532:0046` | no | yes | Razer Synapse |
| Razer Mamba Wireless (Receiver) | mouse | `1532:0072` | no | yes | Razer Synapse |
| Razer Mamba Wireless (Wired) | mouse | `1532:0073` | no | yes | Razer Synapse |
| Razer Mouse Bungee V3 Chroma | accessory | `1532:0f1d` | no | yes | - |
| Razer Mouse Dock | light | `1532:007e` | no | yes | - |
| Razer Mouse Dock V2 Pro | light | `1532:00f1` | no | yes | - |
| Razer Naga | mouse | `1532:0015` | no | settings only | - |
| Razer Naga 2012 | mouse | `1532:002e` | no | settings only | - |
| Razer Naga 2014 | mouse | `1532:0040` | no | settings only | - |
| Razer Naga Chroma | mouse | `1532:0053` | no | yes | Razer Synapse |
| Razer Naga Classic | mouse | `1532:0093` | no | yes | Razer Synapse |
| Razer Naga Epic | mouse | `1532:001f` | no | settings only | - |
| Razer Naga Epic Chroma | mouse | `1532:003e` | no | yes | Razer Synapse |
| Razer Naga Epic Chroma (Wireless) | mouse | `1532:003f` | no | settings only | - |
| Razer Naga Hex | mouse | `1532:0041` | no | settings only | - |
| Razer Naga Hex (Red) | mouse | `1532:0036` | no | settings only | - |
| Razer Naga Hex V2 | mouse | `1532:0050` | no | yes | Razer Synapse |
| Razer Naga Left-Handed Edition | mouse | `1532:008d` | no | yes | Razer Synapse |
| Razer Naga Pro (Wired) | mouse | `1532:008f` | no | yes | Razer Synapse |
| Razer Naga Pro (Wireless) | mouse | `1532:0090` | no | yes | Razer Synapse |
| Razer Naga Trinity | mouse | `1532:0067` | no | yes | Razer Synapse |
| Razer Naga V2 HyperSpeed (Receiver) | mouse | `1532:00b4` | no | settings only | - |
| Razer Naga V2 Pro (Wired) | mouse | `1532:00a7` | no | yes | Razer Synapse |
| Razer Naga V2 Pro (Wireless) | mouse | `1532:00a8` | no | yes | Razer Synapse |
| Razer Naga X | mouse | `1532:0096` | no | yes | Razer Synapse |
| Razer Nommo Chroma | speaker | `1532:0517` | no | yes | - |
| Razer Nommo Pro | speaker | `1532:0518` | no | yes | - |
| Razer Orbweaver Chroma | keypad | `1532:0207` | no | yes | Razer Synapse |
| Razer Ornata Chroma | keyboard | `1532:021e` | no | yes | Razer Synapse |
| Razer Ornata V2 | keyboard | `1532:025d` | no | yes | Razer Synapse |
| Razer Ornata V3 | keyboard | `1532:028f` | no | yes | Razer Synapse |
| Razer Ornata V3 | keyboard | `1532:02a1` | no | yes | Razer Synapse |
| Razer Ornata V3 Tenkeyless | keyboard | `1532:02a3` | no | yes | Razer Synapse |
| Razer Ornata V3 X | keyboard | `1532:0294` | no | yes | Razer Synapse |
| Razer Ornata V3 X | keyboard | `1532:02a2` | no | yes | Razer Synapse |
| Razer Orochi (Wired) | mouse | `1532:0048` | no | settings only | - |
| Razer Orochi 2013 | mouse | `1532:0039` | no | settings only | - |
| Razer Ouroboros 2012 | mouse | `1532:0032` | no | settings only | - |
| Razer Pro Click (Receiver) | mouse | `1532:0077` | no | settings only | - |
| Razer Pro Click (Wired) | mouse | `1532:0080` | no | settings only | - |
| Razer Pro Click Mini (Receiver) | mouse | `1532:009a` | no | settings only | - |
| Razer Pro Click V2 (Wired) | mouse | `1532:00d0` | no | settings only | - |
| Razer Pro Click V2 (Wireless) | mouse | `1532:00d1` | no | settings only | - |
| Razer Pro Click V2 Vertical Edition (Wired) | mouse | `1532:00c7` | no | settings only | - |
| Razer Pro Click V2 Vertical Edition (Wireless) | mouse | `1532:00c8` | no | settings only | - |
| Razer Raptor 27 (165Hz) | monitor | `1532:0f28` | no | yes | - |
| Razer Reclusa X Mini 65% | keyboard | `1532:02e3` | no | yes | Razer Synapse |
| Razer Seiren Emote | microphone | `1532:0f1b` | no | yes | - |
| Razer Strider Chroma | mousepad | `1532:0c05` | no | yes | Razer Synapse |
| Razer Taipan | mouse | `1532:0034` | no | settings only | - |
| Razer Tartarus Chroma | keypad | `1532:0208` | no | yes | Razer Synapse |
| Razer Tartarus Pro | keypad | `1532:0244` | no | yes | Razer Synapse |
| Razer Tartarus V2 | keypad | `1532:022b` | no | yes | Razer Synapse |
| Razer Thunderbolt 4 Dock Chroma | accessory | `1532:0f21` | no | yes | - |
| Razer Thunderbolt 5 Dock Chroma | accessory | `1532:0f52` | no | yes | - |
| Razer Tiamat 7.1 V2 | headset | `1532:0f03` | no | yes | Razer Synapse |
| Razer Viper | mouse | `1532:0078` | no | yes | Razer Synapse |
| Razer Viper 8KHz | mouse | `1532:0091` | no | yes | Razer Synapse |
| Razer Viper Mini | mouse | `1532:008a` | no | yes | Razer Synapse |
| Razer Viper Mini Signature Edition (Wired) | mouse | `1532:009e` | no | settings only | - |
| Razer Viper Mini Signature Edition (Wireless) | mouse | `1532:009f` | no | settings only | - |
| Razer Viper Ultimate (Wired) | mouse | `1532:007a` | no | yes | Razer Synapse |
| Razer Viper Ultimate (Wireless) | mouse | `1532:007b` | no | yes | Razer Synapse |
| Razer Viper V2 Pro (Wired) | mouse | `1532:00a5` | no | settings only | - |
| Razer Viper V2 Pro (Wireless) | mouse | `1532:00a6` | no | settings only | - |
| Razer Viper V3 HyperSpeed | mouse | `1532:00b8` | no | settings only | - |
| Razer Viper V3 Pro (Wired) | mouse | `1532:00c0` | no | settings only | - |
| Razer Viper V3 Pro (Wireless) | mouse | `1532:00c1` | no | settings only | - |
| Razer Viper V3 Pro SE (Wired) | mouse | `1532:00de` | no | settings only | - |
| Razer Viper V3 Pro SE (Wireless) | mouse | `1532:00df` | no | settings only | - |
| Razer Viper V4 Pro (Wired) | mouse | `1532:00e5` | no | settings only | - |
| Razer Viper V4 Pro (Wireless) | mouse | `1532:00e6` | no | settings only | - |

### Roccat

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Roccat Burst Core | mouse | `1e7d:2de6` | no | yes | yes |
| Roccat Burst Pro | mouse | `1e7d:2de1` | no | yes | yes |
| Roccat Elo 7.1 | headset | `1e7d:3a34` | no | yes | yes |
| Roccat Horde Aimo | keyboard | `1e7d:303e` | no | yes | - |
| Roccat Kone Aimo | mouse | `1e7d:2e27` | no | yes | yes |
| Roccat Kone Aimo 16K | mouse | `1e7d:2e2c` | no | yes | yes |
| Roccat Kone Pro | mouse | `1e7d:2c88` | no | yes | yes |
| Roccat Kone Pro Air | mouse | `1e7d:2c8e` | no | yes | yes |
| Roccat Kone Pro Air (Wired) | mouse | `1e7d:2c92` | no | yes | yes |
| Roccat Kone XP | mouse | `1e7d:2c8b` | no | yes | yes |
| Roccat Kone XTD | mouse | `1e7d:2e22` | no | yes | yes |
| Roccat Kova | mouse | `1e7d:2cee` | no | yes | yes |
| Roccat Kova Black | mouse | `1e7d:2cf0` | no | yes | yes |
| Roccat Kova White | mouse | `1e7d:2cef` | no | yes | yes |
| Roccat Nyth Black | mouse | `1e7d:2e7c` | no | yes | yes |
| Roccat Nyth White | mouse | `1e7d:2e7d` | no | yes | yes |
| Roccat Sense Aimo Mid | mousepad | `1e7d:343a` | no | yes | yes |
| Roccat Sense Aimo XXL | mousepad | `1e7d:343b` | no | yes | yes |

### Skydimo

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Skydimo SK0902 | headset stand | `1a86:e316` | no | yes | yes |

### Sony

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Sony DualSense | gamepad | `054c:0ce6` | no | yes | - |
| Sony DualSense Edge | gamepad | `054c:0df2` | no | yes | - |
| Sony DualShock 4 | gamepad | `054c:05c4` | no | yes | - |
| Sony DualShock 4 | gamepad | `054c:09cc` | no | yes | - |
| Sony DualShock 4 | gamepad | `054c:0ba0` | no | yes | - |

### SRGBmods

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| SRGBmods Pico LED Controller | strip | `16d0:1123` | no | yes | yes |

### SteelSeries

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Acer Predator Gaming Mouse (Rival 300) | mouse | `1038:1714` | no | yes | yes |
| SteelSeries Aerox 3 CS2 Dragon Lore Edition Wireless | mouse | `1038:1878` | no | yes | yes |
| SteelSeries Aerox 3 CS2 Dragon Lore Edition Wireless Wired | mouse | `1038:187a` | no | yes | yes |
| SteelSeries Aerox 3 Wired | mouse | `1038:1836` | no | yes | yes |
| SteelSeries Aerox 3 Wireless | mouse | `1038:1838` | no | yes | yes |
| SteelSeries Aerox 3 Wireless Gen 2 | mouse | `1038:1890` | no | yes | yes |
| SteelSeries Aerox 3 Wireless Wired | mouse | `1038:183a` | no | yes | yes |
| SteelSeries Aerox 5 Destiny 2 Edition Wireless | mouse | `1038:185c` | no | yes | yes |
| SteelSeries Aerox 5 Destiny 2 Edition Wireless Wired | mouse | `1038:185e` | no | yes | yes |
| SteelSeries Aerox 5 Diablo IV Edition Wireless | mouse | `1038:1860` | no | yes | yes |
| SteelSeries Aerox 5 Diablo IV Edition Wireless Wired | mouse | `1038:1862` | no | yes | yes |
| SteelSeries Aerox 5 Wired | mouse | `1038:1850` | no | yes | yes |
| SteelSeries Aerox 5 Wireless | mouse | `1038:1852` | no | yes | yes |
| SteelSeries Aerox 5 Wireless Wired | mouse | `1038:1854` | no | yes | yes |
| SteelSeries Aerox 9 Wireless | mouse | `1038:1858` | no | yes | yes |
| SteelSeries Aerox 9 Wireless Wired | mouse | `1038:185a` | no | yes | yes |
| SteelSeries Apex 3 | keyboard | `1038:161a` | no | yes | yes |
| SteelSeries Apex 3 TKL | keyboard | `1038:1622` | no | yes | yes |
| SteelSeries Apex 5 | keyboard | `1038:161c` | no | yes | yes |
| SteelSeries Apex 7 | keyboard | `1038:1612` | no | yes | yes |
| SteelSeries Apex 7 TKL | keyboard | `1038:1618` | no | yes | yes |
| SteelSeries Apex 9 Mini | keyboard | `1038:1620` | no | yes | yes |
| SteelSeries Apex 9 TKL | keyboard | `1038:1634` | no | yes | yes |
| SteelSeries Apex M750 | keyboard | `1038:0616` | no | yes | yes |
| SteelSeries Apex Pro | keyboard | `1038:1610` | no | yes | yes |
| SteelSeries Apex Pro 3 | keyboard | `1038:1640` | no | yes | yes |
| SteelSeries Apex Pro TKL 2023 Wired | keyboard | `1038:1628` | no | yes | yes |
| SteelSeries Apex Pro TKL 2023 Wireless | keyboard | `1038:1630` | no | yes | yes |
| SteelSeries Apex Pro TKL 2023 Wireless | keyboard | `1038:1632` | no | yes | yes |
| SteelSeries Apex Pro TKL Gen 3 Wired | keyboard | `1038:1642` | no | yes | yes |
| SteelSeries Apex Pro TKL Gen 3 Wireless | keyboard | `1038:1644` | no | yes | yes |
| SteelSeries Apex Pro TKL Gen 3 Wireless | keyboard | `1038:1646` | no | yes | yes |
| SteelSeries Arctis Nova 3 | headset | `1038:12ec` | no | yes | yes |
| SteelSeries QCK Prism Cloth 3XL | mousepad | `1038:1516` | no | yes | yes |
| SteelSeries QCK Prism Cloth 4XL | mousepad | `1038:1518` | no | yes | yes |
| SteelSeries QCK Prism Cloth 5XL | mousepad | `1038:151a` | no | yes | yes |
| SteelSeries QCK Prism Cloth Medium | mousepad | `1038:150a` | no | yes | yes |
| SteelSeries QCK Prism Cloth XL | mousepad | `1038:150d` | no | yes | yes |
| SteelSeries QCK Prism Cloth XL CS:GO Neo Noir Ed. | mousepad | `1038:151c` | no | yes | yes |
| SteelSeries QCK Prism Cloth XL CS:GO Neon Rider Ed. | mousepad | `1038:1514` | no | yes | yes |
| SteelSeries QCK Prism Cloth XL Destiny 2 Lightfall Ed. | mousepad | `1038:1520` | no | yes | yes |
| SteelSeries QCK Prism Cloth XL Destiny Ed. | mousepad | `1038:151e` | no | yes | yes |
| SteelSeries Rival 100 | mouse | `1038:1702` | no | yes | yes |
| SteelSeries Rival 100 DotA 2 Edition | mouse | `1038:170c` | no | yes | yes |
| SteelSeries Rival 105 | mouse | `1038:1814` | no | yes | yes |
| SteelSeries Rival 106 | mouse | `1038:1816` | no | yes | yes |
| SteelSeries Rival 110 | mouse | `1038:1729` | no | yes | yes |
| SteelSeries Rival 3 | mouse | `1038:184c` | no | yes | yes |
| SteelSeries Rival 3 (Old Firmware) | mouse | `1038:1824` | no | yes | yes |
| SteelSeries Rival 300 | mouse | `1038:1710` | no | yes | yes |
| SteelSeries Rival 300 CS:GO Fade Edition | mouse | `1038:1394` | no | yes | yes |
| SteelSeries Rival 300 CS:GO Fade Edition (stm32) | mouse | `1038:1716` | no | yes | yes |
| SteelSeries Rival 300 CS:GO Hyperbeast Edition | mouse | `1038:171a` | no | yes | yes |
| SteelSeries Rival 300 Dota 2 Edition | mouse | `1038:1392` | no | yes | yes |
| SteelSeries Rival 300 HP Omen Edition | mouse | `1038:1718` | no | yes | yes |
| SteelSeries Rival 310 | mouse | `1038:1720` | no | yes | yes |
| SteelSeries Rival 310 CS:GO Howl Edition | mouse | `1038:171e` | no | yes | yes |
| SteelSeries Rival 310 PUBG Edition | mouse | `1038:1736` | no | yes | yes |
| SteelSeries Rival 5 | mouse | `1038:183c` | no | yes | yes |
| SteelSeries Rival 5 Destiny Edition | mouse | `1038:183e` | no | yes | yes |
| SteelSeries Rival 600 | mouse | `1038:1724` | no | yes | yes |
| SteelSeries Rival 600 Dota 2 Edition | mouse | `1038:172e` | no | yes | yes |
| SteelSeries Sensei 310 | mouse | `1038:1722` | no | yes | yes |
| SteelSeries Sensei TEN | mouse | `1038:1832` | no | yes | yes |
| SteelSeries Sensei TEN CS:GO Neon Rider Edition | mouse | `1038:1834` | no | yes | yes |

### Thermaltake

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Thermaltake Poseidon Z RGB | keyboard | `264a:3006` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fa5` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fa6` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fa7` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fa8` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fa9` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1faa` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fab` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fac` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fad` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fae` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1faf` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fb0` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fb1` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fb2` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fb3` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fb4` | no | yes | yes |
| Thermaltake Riing Plus hub | fan | `264a:1fb5` | no | yes | yes |

### ThingM

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| ThingM blink(1) | light | `27b8:01ed` | no | yes | yes |

### Trust

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Trust GXT 180 | mouse | `145f:0248` | no | yes | yes |

### Turtle Beach

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Turtle Beach Command Series KP7 | keypad | `10f5:503a` | no | yes | yes |

### ViewSonic

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| ViewSonic XG270QC | monitor | `0543:a002` | no | yes | yes |

### Witmod

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Witmod GK8110 / GK8120 (Dark Project KD87A, KD104A and others) | keyboard | `0416:c345` | no | yes | yes |

### Wooting

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| Wooting 60HE | keyboard | `31e3:1300` | no | yes | yes |
| Wooting 60HE | keyboard | `31e3:1301` | no | yes | yes |
| Wooting 60HE | keyboard | `31e3:1302` | no | yes | yes |
| Wooting 60HE (ARM) | keyboard | `31e3:1310` | no | yes | yes |
| Wooting 60HE (ARM) | keyboard | `31e3:1311` | no | yes | yes |
| Wooting 60HE (ARM) | keyboard | `31e3:1312` | no | yes | yes |
| Wooting 60HE v2 | keyboard | `31e3:1340` | no | yes | yes |
| Wooting 60HE v2 | keyboard | `31e3:1341` | no | yes | yes |
| Wooting 60HE v2 | keyboard | `31e3:1342` | no | yes | yes |
| Wooting 60HE+ | keyboard | `31e3:1320` | no | yes | yes |
| Wooting 60HE+ | keyboard | `31e3:1321` | no | yes | yes |
| Wooting 60HE+ | keyboard | `31e3:1322` | no | yes | yes |
| Wooting 80HE | keyboard | `31e3:1400` | no | yes | yes |
| Wooting 80HE | keyboard | `31e3:1401` | no | yes | yes |
| Wooting 80HE | keyboard | `31e3:1402` | no | yes | yes |
| Wooting 80HE+ | keyboard | `31e3:1410` | no | yes | yes |
| Wooting 80HE+ | keyboard | `31e3:1411` | no | yes | yes |
| Wooting 80HE+ | keyboard | `31e3:1412` | no | yes | yes |
| Wooting One | keyboard | `31e3:1100` | no | yes | yes |
| Wooting One | keyboard | `31e3:1101` | no | yes | yes |
| Wooting One | keyboard | `31e3:1102` | no | yes | yes |
| Wooting Two | keyboard | `31e3:1200` | no | yes | yes |
| Wooting Two | keyboard | `31e3:1201` | no | yes | yes |
| Wooting Two | keyboard | `31e3:1202` | no | yes | yes |
| Wooting Two HE | keyboard | `31e3:1220` | no | yes | yes |
| Wooting Two HE | keyboard | `31e3:1221` | no | yes | yes |
| Wooting Two HE | keyboard | `31e3:1222` | no | yes | yes |
| Wooting Two HE (ARM) | keyboard | `31e3:1230` | no | yes | yes |
| Wooting Two HE (ARM) | keyboard | `31e3:1231` | no | yes | yes |
| Wooting Two HE (ARM) | keyboard | `31e3:1232` | no | yes | yes |
| Wooting Two Lekker Edition | keyboard | `31e3:1210` | no | yes | yes |
| Wooting Two Lekker Edition | keyboard | `31e3:1211` | no | yes | yes |
| Wooting Two Lekker Edition | keyboard | `31e3:1212` | no | yes | yes |
| Wooting UwU RGB | keypad | `31e3:1510` | no | yes | yes |
| Wooting UwU RGB | keypad | `31e3:1511` | no | yes | yes |
| Wooting UwU RGB | keypad | `31e3:1512` | no | yes | yes |

### XPG

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| XPG Summoner | keyboard | `125f:9418` | no | yes | yes |

### ZET GAMING

| Product | Kind | Number | Tried | Linux | Windows |
|---|---|---|---|---|---|
| ZET Blade Optical | keyboard | `2ea8:2125` | no | yes | yes |
