#!/bin/sh
# The only part of V4 Lighting that runs as root. It accepts the job names below and nothing else, but for the USB number in "qmk-access:3434:0e20".
# With --check first, it only says whether the jobs are possible here, and with --rule it only shows the rule that a job would write.
# Neither needs a password.
# Exit codes: 1 failed, 2 wrong use, 3 unknown distribution, 4 not possible on this system,
#             5 worked, but only counts after a restart.
#
# Everything is inside functions and main is called on the last line, so the shell has read the
# whole file before it does anything. Updating the app meanwhile can't change what root runs.
# The app hands this file over by content, together with the other files that it needs: see as_root() in setup.py. Whoever starts it
# by hand from the app's folder has to trust that folder.
# Only the jobs "mouse", "link", "keys" and "bus" take more: they compile native/mouse_light.c, native/light_link.c, native/key_light.c with its
# drivers, and native/bus_light.c, and install the result for root.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
DEBIAN_FRONTEND=noninteractive
NEEDRESTART_MODE=l       # Ubuntu: only list the services it would restart
ZYPP_LOCK_TIMEOUT=120
LC_ALL=C.UTF-8           # setup.py recognizes messages in English
export PATH DEBIAN_FRONTEND NEEDRESTART_MODE ZYPP_LOCK_TIMEOUT LC_ALL
unset LANGUAGE
umask 022
RULES=/etc/udev/rules.d/70-v4-lighting.rules
MOUSE=/usr/local/libexec/v4-lighting/mouse-light             # setup.py reads it too
MOUSE_RULE=/usr/share/polkit-1/actions/v4lighting.mouse.policy
MOUSE_COUNT=/var/lib/v4-lighting
LINK=/usr/local/libexec/v4-lighting/light-link              # this one too
LINK_RULE=/usr/share/polkit-1/actions/v4lighting.link.policy
LINK_COUNT=/run/v4-lighting-light-link
KEY_LIGHT=/usr/local/libexec/v4-lighting/key-light          # and this one
KEY_LIGHT_RULE=/usr/share/polkit-1/actions/v4lighting.keys.policy
BUS=/usr/local/libexec/v4-lighting/bus-light                # and this one
BUS_RULE=/usr/share/polkit-1/actions/v4lighting.bus.policy
BUS_MODULE=/etc/modules-load.d/v4-lighting-bus.conf
QMK_RULES=/etc/udev/rules.d/70-v4-qmk.rules
OPENRGB_RULES=/etc/udev/rules.d/70-v4-openrgb.rules  # of earlier versions
# What no rule here ever opens: an interface whose description has something about keys. That is usage page 7, in each way to write it, a
# keyboard (usage 1:6) or a keypad (1:7). setup.py's KEYS are the same. In doubt it stays closed.
KEYS='*0507*|*060700*|*000700*|*0707000000*|*05010906*|*05010907*'
# The one list of what may be opened: vendor, product, interface, name in the app. setup.py reads it too.
# Only interfaces that carry lighting and nothing else. The others report keys and movement and stay closed.
# release=: the maker gave the number to different controllers, and only this one is known.
LIGHTS='
1532 0287 03 keyboard         Razer BlackWidow V4
1532 0287 04 keyboard-map     Razer BlackWidow V4, where its lights are (HID LampArray)
1532 0c02 00 pad              Razer Goliathus Extended Chroma
1038 113a 00 laptop-keyboard  SteelSeries KLC in MSI laptops
1038 1146 00 laptop-bar       SteelSeries ALC in MSI laptops
048d 6004 01 ite-6004         release=0003 ITE 8291, the keys of Clevo, Tongfang and other laptops
048d 6006 01 ite-6006         release=0003 ITE 8291
048d 600b 01 ite-600b         release=0003 ITE 8291
048d ce00 01 ite-ce00         release=0003 ITE 8291
0b05 1872 00 aura-1872        ASUS Aura, addressable headers
0b05 18a3 00 aura-18a3        ASUS Aura, addressable headers
0b05 18f3 02 aura-18f3        ASUS Aura, mainboards
0b05 1939 02 aura-1939        ASUS Aura, mainboards
0b05 19af 02 aura-19af        ASUS Aura, mainboards
0b05 1bed 02 aura-1bed        ASUS Aura, mainboards
0b05 18aa 01 asus-18aa        ASUS TUF Gaming K7
0b05 194b 01 asus-194b        ASUS TUF Gaming K3
0b05 1a83 01 asus-1a83        ASUS ROG Azoth USB
0b05 1a85 01 asus-1a85        ASUS ROG Azoth 2.4GHz
0b05 18f8 01 asus-18f8        ASUS ROG Strix Scope
0b05 1951 01 asus-1951        ASUS ROG Strix Scope RX
0b05 1b12 01 asus-1b12        ASUS ROG Strix Scope RX EVA-02 Edition
0b05 19f6 01 asus-19f6        ASUS ROG Strix Scope NX Wireless Deluxe USB
0b05 19f8 01 asus-19f8        ASUS ROG Strix Scope NX Wireless Deluxe 2.4GHz
0b05 190c 01 asus-190c        ASUS ROG Strix Scope TKL
0b05 1954 01 asus-1954        ASUS ROG Strix Scope TKL PNK LTD
0b05 1a05 01 asus-1a05        ASUS ROG Strix Scope RX TKL Wireless Deluxe
0b05 19d0 01 asus-19d0        ASUS ROG Strix Scope NX TKL Moonlight White
0b05 1ab3 01 asus-1ab3        ASUS ROG Strix Scope II
0b05 1ab5 01 asus-1ab5        ASUS ROG Strix Scope II RX
0b05 1aae 01 asus-1aae        ASUS ROG Strix Scope II 96 Wireless USB
0b05 1b78 01 asus-1b78        ASUS ROG Strix Scope II 96 RX Wireless USB
0b05 1875 01 asus-1875        ASUS ROG Strix Flare
0b05 18cf 01 asus-18cf        ASUS ROG Strix Flare PNK LTD
0b05 18af 01 asus-18af        ASUS ROG Strix Flare CoD Black Ops 4 Edition
0b05 19fe 01 asus-19fe        ASUS ROG Strix Flare II
0b05 19fc 01 asus-19fc        ASUS ROG Strix Flare II Animate
0b05 193c 01 asus-193c        ASUS ROG Falchion (Wired)
0b05 193e 01 asus-193e        ASUS ROG Falchion (Wireless)
0b05 1b30 01 asus-1b30        ASUS TUF Gaming K3 GEN II
0b05 1c5e 01 asus-1c5e        ASUS TUF Gaming K3 GEN II MIKU EDITION
0b05 1945 02 asus-1945        ASUS TUF Gaming K1
0b05 1899 02 asus-1899        ASUS TUF Gaming K5
0b05 18dd 00 asus-18dd        ASUS ROG Gladius II Core
0b05 1845 02 asus-1845        ASUS ROG Gladius II
0b05 1877 02 asus-1877        ASUS ROG Gladius II Origin
0b05 18b1 02 asus-18b1        ASUS ROG Gladius II Origin COD
0b05 18a0 02 asus-18a0        ASUS ROG Gladius II Wireless
0b05 197b 00 asus-197b        ASUS ROG Gladius III
0b05 1c8d 00 asus-1c8d        ASUS ROG Gladius III Core
0b05 197d 00 asus-197d        ASUS ROG Gladius III Wireless USB
0b05 197f 00 asus-197f        ASUS ROG Gladius III Wireless 2.4Ghz
0b05 1a70 00 asus-1a70        ASUS ROG Gladius III Wireless AimPoint USB
0b05 1a72 00 asus-1a72        ASUS ROG Gladius III Wireless AimPoint 2.4Ghz
0b05 18e5 00 asus-18e5        ASUS ROG Chakram (Wireless)
0b05 18e3 00 asus-18e3        ASUS ROG Chakram (Wired)
0b05 1958 00 asus-1958        ASUS ROG Chakram Core
0b05 1a18 00 asus-1a18        ASUS ROG Chakram X USB
0b05 1a1a 00 asus-1a1a        ASUS ROG Chakram X 2.4GHz
0b05 1977 00 asus-1977        ASUS ROG Spatha X USB
0b05 1979 00 asus-1979        ASUS ROG Spatha X 2.4GHz
0b05 1846 02 asus-1846        ASUS ROG Pugio
0b05 1906 00 asus-1906        ASUS ROG Pugio II (Wired)
0b05 1908 00 asus-1908        ASUS ROG Pugio II (Wireless)
0b05 1847 02 asus-1847        ASUS ROG Strix Impact
0b05 18e1 00 asus-18e1        ASUS ROG Strix Impact II
0b05 1956 00 asus-1956        ASUS ROG Strix Impact II Electro Punk
0b05 19d2 00 asus-19d2        ASUS ROG Strix Impact II Moonlight White
0b05 1947 00 asus-1947        ASUS ROG Strix Impact II Wireless USB
0b05 1949 00 asus-1949        ASUS ROG Strix Impact II Wireless 2.4 Ghz
0b05 1a88 00 asus-1a88        ASUS ROG Strix Impact III
0b05 195c 00 asus-195c        ASUS ROG Keris
0b05 195e 00 asus-195e        ASUS ROG Keris Wireless USB
0b05 1960 00 asus-1960        ASUS ROG Keris Wireless 2.4Ghz
0b05 1a66 00 asus-1a66        ASUS ROG Keris Wireless AimPoint USB
0b05 1a68 00 asus-1a68        ASUS ROG Keris Wireless AimPoint 2.4Ghz
0b05 1910 01 asus-1910        ASUS TUF Gaming M3
0b05 1a9b 02 asus-1a9b        ASUS TUF Gaming M3 Gen II
0b05 1898 02 asus-1898        ASUS TUF Gaming M5
0b05 1891 00 asus-1891        ASUS ROG Balteus
0b05 1890 00 asus-1890        ASUS ROG Balteus Qi
0b05 18d9 00 asus-18d9        ASUS ROG Throne
0b05 18c5 00 asus-18c5        ASUS ROG Throne QI
0b05 1994 00 asus-1994        ASUS ROG Throne QI GUNDAM
0b05 1bb4 01 asus-1bb4        ASUS ROG STRIX XG27UCG
0b05 1bc9 01 asus-1bc9        ASUS ROG STRIX XG27ACDNG
0b05 1c9b 01 asus-1c9b        ASUS ROG SWIFT PG32UCDMR
0b05 1b2b 01 asus-1b2b        ASUS ROG SWIFT PG32UCDM
0b05 1bca 01 asus-1bca        ASUS ROG SWIFT PG32UCDP
0b05 1ba3 01 asus-1ba3        ASUS ROG STRIX XG27AQDMG
0b05 1ac8 02 asus-1ac8        ASUS ROG Aura Monitor Light Bar
0b05 198c 00 asus-198c        ASUS ROG Strix XG27AQ
0b05 1919 00 asus-1919        ASUS ROG Strix XG279Q
0b05 1933 00 asus-1933        ASUS ROG Strix XG27W
0b05 1968 00 asus-1968        ASUS ROG Strix XG32VC
0b05 19b9 00 asus-19b9        ASUS ROG PG32UQ
0b05 186e 00 asus-186e        ASUS ROG Strix XG32VQ
1e71 2001 00 nzxt-2001        NZXT HUE 2
1e71 2002 00 nzxt-2002        NZXT HUE 2 Ambient
1e71 2006 00 nzxt-2006        NZXT Smart Device V2
1e71 2009 00 nzxt-2009        NZXT RGB and Fan Controller
1e71 200d 00 nzxt-200d        NZXT Smart Device V2
1e71 200e 00 nzxt-200e        NZXT RGB and Fan Controller
1e71 200f 00 nzxt-200f        NZXT Smart Device V2
1e71 2010 00 nzxt-2010        NZXT RGB and Fan Controller
1e71 2020 00 nzxt-2020        NZXT RGB and Fan Controller with 6 light channels
1e71 2100 00 nzxt-2100        NZXT Lift
16d2 1f01 00 nollie-16d2-1f01  Nollie 8
16d5 2a08 02 nollie-16d5-2a08  Nollie 8 (firmware 2.1)
16d5 1f11 00 nollie-16d5-1f11  Nollie 1 (firmware 2)
16d5 2a01 02 nollie-16d5-2a01  Nollie 1 (firmware 2.1)
16d2 1616 02 nollie-16d2-1616  Nollie 28 12
16d2 1617 02 nollie-16d2-1617  Nollie L1
16d2 1618 02 nollie-16d2-1618  Nollie L2
3061 4716 00 nollie-3061-4716  Nollie 16
16d5 4716 00 nollie-16d5-4716  Nollie 16 (firmware 2)
16d5 2a16 00 nollie-16d5-2a16  Nollie 16 (firmware 2.1)
3061 4714 00 nollie-3061-4714  Nollie 32
16d5 4714 00 nollie-16d5-4714  Nollie 32 (firmware 2)
16d5 2a32 00 nollie-16d5-2a32  Nollie 32 (firmware 2.1)
16d5 1f01 00 nollie-16d5-1f01  PrismRGB Prism 8 or Nollie 8 (firmware 2)
16d5 2c08 02 nollie-16d5-2c08  PrismRGB Prism 8 (firmware 2.1)
187c 0550 00 alienware-0550   Alienware and Dell G computers, AW-ELC
187c 0551 00 alienware-0551   Alienware and Dell G computers, AW-ELC
1b1c 1b20 01 corsair-1b20     Corsair Strafe RGB
1b1c 1b33 01 corsair-1b33     Corsair K70 LUX RGB
1b1c 1b36 01 corsair-1b36     Corsair K70 LUX
1b1c 1b37 01 corsair-1b37     Corsair K65 LUX RGB
1b1c 1b39 01 corsair-1b39     Corsair K65 RGB RAPIDFIRE
1b1c 1b3f 01 corsair-1b3f     Corsair K68 RED
1b1c 1b44 01 corsair-1b44     Corsair Strafe RED
1b1c 1ba5 01 corsair-1ba5     Corsair K68 RED SHADOW
1b1c 1b2d 01 corsair-1b2d     Corsair K95 RGB Platinum
1b1c 1b38 01 corsair-1b38     Corsair K70 RGB RAPIDFIRE
1b1c 1b48 01 corsair-1b48     Corsair Strafe RGB MK.2
1b1c 1b49 01 corsair-1b49     Corsair K70 RGB MK.2
1b1c 1b4f 01 corsair-1b4f     Corsair K68 RGB
1b1c 1b55 01 corsair-1b55     Corsair K70 RGB MK.2 Low Profile
1b1c 1b6b 01 corsair-1b6b     Corsair K70 RGB MK.2 SE
1b1c 1b11 01 corsair-1b11     Corsair K95 RGB
1b1c 1b13 01 corsair-1b13     Corsair K70 RGB
1b1c 1b17 01 corsair-1b17     Corsair K65 RGB
1b1c 1b3d 01 corsair-1b3d     Corsair K55 RGB
1b1c 1b12 01 corsair-1b12     Corsair M65 RGB
1b1c 1b2e 01 corsair-1b2e     Corsair M65 PRO RGB
1b1c 1b5a 01 corsair-1b5a     Corsair M65 RGB Elite
1b1c 1b1e 01 corsair-1b1e     Corsair Scimitar RGB
1b1c 1b3e 01 corsair-1b3e     Corsair Scimitar PRO RGB
1b1c 1b8b 01 corsair-1b8b     Corsair Scimitar RGB Elite
1b1c 1b2f 01 corsair-1b2f     Corsair Sabre RGB
1b1c 1b32 01 corsair-1b32     Corsair Sabre RGB Optical
1b1c 1b34 01 corsair-1b34     Corsair Glaive RGB
1b1c 1b74 01 corsair-1b74     Corsair Glaive RGB PRO
1b1c 1b3c 01 corsair-1b3c     Corsair Harpoon RGB
1b1c 1b75 01 corsair-1b75     Corsair Harpoon RGB PRO
1b1c 1b5d 01 corsair-1b5d     Corsair Ironclaw RGB
1b1c 1b5c 01 corsair-1b5c     Corsair Nightsword RGB
1b1c 0a34 00 corsair-0a34     Corsair ST100 RGB
1b1c 1b3b 00 corsair-1b3b     Corsair MM800 RGB Polaris
1b1c 1b9b 01 corsair-1b9b     Corsair MM700 RGB
1b1c 1bc9 01 corsair-1bc9     Corsair MM700 RGB 3XL
1b1c 0a14 03 corsair-0a14     Corsair Void Pro Wireless
1b1c 0a1a 03 corsair-0a1a     Corsair Void Pro Wireless
1b1c 0a17 03 corsair-0a17     Corsair Void Pro USB
1b1c 0a1d 03 corsair-0a1d     Corsair Void Pro USB
046d 0a5b 03 logitech-0a5b    Logitech G933
046d 0a5c 03 logitech-0a5c    Logitech G633
046d 0a78 02 logitech-0a78    Logitech G560
046d 0a89 03 logitech-0a89    Logitech G635
046d 0ab5 03 logitech-0ab5    Logitech G733
046d 0afe 03 logitech-0afe    Logitech G733
046d 0b1f 03 logitech-0b1f    Logitech G733
046d c088 02 logitech-c088    Logitech G Pro Wireless (on its cable)
046d c539 02 logitech-c539    Mouse on a Logitech Lightspeed receiver
046d c53a 02 logitech-c53a    Logitech Powerplay
046d c336 01 logitech-c336    Logitech G213
046d c33e 02 logitech-c33e    Logitech G915 (on its cable)
046d c343 02 logitech-c343    Logitech G915 TKL (on its cable)
046d c541 02 logitech-c541    Logitech G915
046d c545 02 logitech-c545    Logitech G915 TKL
046d c547 02 logitech-c547    Logitech G915 or G915 TKL
0738 2221 02 logitech-2221    Logitech X56 stick
0738 a221 02 logitech-a221    Logitech X56 throttle
1038 1392 00 steelseries-1392 SteelSeries Rival 300 Dota 2 Edition
1038 1394 00 steelseries-1394 SteelSeries Rival 300 CS:GO Fade Edition
1038 150a 00 steelseries-150a SteelSeries QCK Prism Cloth Medium
1038 150d 00 steelseries-150d SteelSeries QCK Prism Cloth XL
1038 1514 00 steelseries-1514 SteelSeries QCK Prism Cloth XL CS:GO Neon Rider Ed.
1038 1516 00 steelseries-1516 SteelSeries QCK Prism Cloth 3XL
1038 1518 00 steelseries-1518 SteelSeries QCK Prism Cloth 4XL
1038 151a 00 steelseries-151a SteelSeries QCK Prism Cloth 5XL
1038 151c 00 steelseries-151c SteelSeries QCK Prism Cloth XL CS:GO Neo Noir Ed.
1038 151e 00 steelseries-151e SteelSeries QCK Prism Cloth XL Destiny Ed.
1038 1520 00 steelseries-1520 SteelSeries QCK Prism Cloth XL Destiny 2 Lightfall Ed.
1038 1610 01 steelseries-1610 SteelSeries Apex Pro
1038 1612 01 steelseries-1612 SteelSeries Apex 7
1038 1618 01 steelseries-1618 SteelSeries Apex 7 TKL
1038 161a 03 steelseries-161a SteelSeries Apex 3
1038 161c 01 steelseries-161c SteelSeries Apex 5
1038 1620 01 steelseries-1620 SteelSeries Apex 9 Mini
1038 1622 01 steelseries-1622 SteelSeries Apex 3 TKL
1038 1628 01 steelseries-1628 SteelSeries Apex Pro TKL 2023 Wired
1038 1630 03 steelseries-1630 SteelSeries Apex Pro TKL 2023 Wireless
1038 1632 03 steelseries-1632 SteelSeries Apex Pro TKL 2023 Wireless
1038 1634 01 steelseries-1634 SteelSeries Apex 9 TKL
1038 1640 01 steelseries-1640 SteelSeries Apex Pro 3
1038 1642 01 steelseries-1642 SteelSeries Apex Pro TKL Gen 3 Wired
1038 1644 03 steelseries-1644 SteelSeries Apex Pro TKL Gen 3 Wireless
1038 1646 03 steelseries-1646 SteelSeries Apex Pro TKL Gen 3 Wireless
1038 1702 00 steelseries-1702 SteelSeries Rival 100
1038 170c 00 steelseries-170c SteelSeries Rival 100 DotA 2 Edition
1038 1710 00 steelseries-1710 SteelSeries Rival 300
1038 1714 00 steelseries-1714 Acer Predator Gaming Mouse (Rival 300)
1038 1716 00 steelseries-1716 SteelSeries Rival 300 CS:GO Fade Edition (stm32)
1038 1718 00 steelseries-1718 SteelSeries Rival 300 HP Omen Edition
1038 171a 00 steelseries-171a SteelSeries Rival 300 CS:GO Hyperbeast Edition
1038 171e 00 steelseries-171e SteelSeries Rival 310 CS:GO Howl Edition
1038 1720 00 steelseries-1720 SteelSeries Rival 310
1038 1722 00 steelseries-1722 SteelSeries Sensei 310
1038 1724 00 steelseries-1724 SteelSeries Rival 600
1038 1729 00 steelseries-1729 SteelSeries Rival 110
1038 172e 00 steelseries-172e SteelSeries Rival 600 Dota 2 Edition
1038 1736 00 steelseries-1736 SteelSeries Rival 310 PUBG Edition
1038 1814 00 steelseries-1814 SteelSeries Rival 105
1038 1816 00 steelseries-1816 SteelSeries Rival 106
1038 1824 03 steelseries-1824 SteelSeries Rival 3 (Old Firmware)
1038 1832 00 steelseries-1832 SteelSeries Sensei TEN
1038 1834 00 steelseries-1834 SteelSeries Sensei TEN CS:GO Neon Rider Edition
1038 1836 03 steelseries-1836 SteelSeries Aerox 3 Wired
1038 1838 03 steelseries-1838 SteelSeries Aerox 3 Wireless
1038 183a 03 steelseries-183a SteelSeries Aerox 3 Wireless Wired
1038 184c 03 steelseries-184c SteelSeries Rival 3
1038 1850 03 steelseries-1850 SteelSeries Aerox 5 Wired
1038 1852 03 steelseries-1852 SteelSeries Aerox 5 Wireless
1038 1854 03 steelseries-1854 SteelSeries Aerox 5 Wireless Wired
1038 1858 03 steelseries-1858 SteelSeries Aerox 9 Wireless
1038 185a 03 steelseries-185a SteelSeries Aerox 9 Wireless Wired
1038 185c 03 steelseries-185c SteelSeries Aerox 5 Destiny 2 Edition Wireless
1038 185e 03 steelseries-185e SteelSeries Aerox 5 Destiny 2 Edition Wireless Wired
1038 1860 03 steelseries-1860 SteelSeries Aerox 5 Diablo IV Edition Wireless
1038 1862 03 steelseries-1862 SteelSeries Aerox 5 Diablo IV Edition Wireless Wired
1038 1878 03 steelseries-1878 SteelSeries Aerox 3 CS2 Dragon Lore Edition Wireless
1038 187a 03 steelseries-187a SteelSeries Aerox 3 CS2 Dragon Lore Edition Wireless Wired
1038 1890 03 steelseries-1890 SteelSeries Aerox 3 Wireless Gen 2
1038 0616 02 steelseries-0616 SteelSeries Apex M750
03f0 0490 01 hyperx-0490      HyperX Pulsefire Surge (HP)
03f0 068e 02 hyperx-068e      HyperX Pulsefire Dart (Wireless)
03f0 088e 01 hyperx-088e      HyperX Pulsefire Dart (Wired)
03f0 08c2 02 hyperx-08c2      HyperX Eve 1800 (HP)
03f0 098f 02 hyperx-098f      HyperX Alloy Origins Core (HP)
03f0 0cc2 03 hyperx-0cc2      HyperX Origins 2 65 (HP)
03f0 0d8f 01 hyperx-0d8f      HyperX Pulsefire Core (HP)
03f0 02b5 01 hyperx-02b5      HyperX QuadCast 2 S
0951 16be 02 hyperx-16be      HyperX Alloy Elite RGB
0951 16d3 01 hyperx-16d3      HyperX Pulsefire Surge
0951 16d7 01 hyperx-16d7      HyperX Pulsefire FPS Pro
0951 16dc 02 hyperx-16dc      HyperX Alloy FPS RGB
0951 16de 01 hyperx-16de      HyperX Pulsefire Core
0951 16e1 02 hyperx-16e1      HyperX Pulsefire Dart (Wireless)
0951 16e2 01 hyperx-16e2      HyperX Pulsefire Dart (Wired)
0951 16e4 01 hyperx-16e4      HyperX Pulsefire Raid
0951 16e6 02 hyperx-16e6      HyperX Alloy Origins Core
1e7d 2c88 03 roccat-2c88      Roccat Kone Pro
1e7d 2c8e 02 roccat-2c8e      Roccat Kone Pro Air
1e7d 2c92 01 roccat-2c92      Roccat Kone Pro Air (Wired)
1e7d 2de1 03 roccat-2de1      Roccat Burst Pro
1e7d 2de6 03 roccat-2de6      Roccat Burst Core
1e7d 2e22 00 roccat-2e22      Roccat Kone XTD
1e7d 2e27 00 roccat-2e27      Roccat Kone Aimo
1e7d 2e2c 00 roccat-2e2c      Roccat Kone Aimo 16K
1e7d 3a34 03 roccat-3a34      Roccat Elo 7.1
1e7d 2c8b 03 roccat-2c8b      Roccat Kone XP
048d 5702 00 gigabyte-5702    Gigabyte mainboards, addressable headers
048d 8297 00 gigabyte-8297    Gigabyte mainboards, addressable headers
048d 5711 01 gigabyte-5711    Gigabyte mainboards, addressable headers
26ce 01a2 00 asrock-01a2      ASRock Polychrome mainboards
26ce 01a6 00 asrock-01a6      ASRock DeskMini, addressable strip
103c 84fd 00 hp-84fd          HP Omen 25L, 30L, 40L or 45L
17ef c955 00 lenovo-c955      Lenovo Legion T5 (boards 3787 and 378B)
1462 7c71 00 msi-7c71         MSI MEG Z490 ACE
1462 7c73 00 msi-7c73         MSI MPG Z490 GAMING CARBON WIFI
1462 7c75 00 msi-7c75         MSI MPG Z490 GAMING PLUS
1462 7c77 00 msi-7c77         MSI MEG Z490I UNIFY
1462 7c79 00 msi-7c79         MSI MPG Z490 GAMING EDGE WIFI
1462 7c80 00 msi-7c80         MSI MAG Z490 TOMAHAWK
1462 7c81 00 msi-7c81         MSI MAG B460 TOMAHAWK
1462 7c82 00 msi-7c82         MSI MAG B460M MORTAR WIFI
1462 7c87 00 msi-7c87         MSI B450M BAZOOKA MAX WIFI
1462 7c90 00 msi-7c90         MSI MPG B550 GAMING CARBON WIFI
1462 7c91 00 msi-7c91         MSI MAG B550 TOMAHAWK
1462 7c92 00 msi-7c92         MSI MPG B550I GAMING EDGE WIFI
1462 7c94 00 msi-7c94         MSI MAG B550M MORTAR
1462 7c95 00 msi-7c95         MSI B550M PRO-VDH WIFI
1462 7c98 00 msi-7c98         MSI Z490 PLUS
1462 7d03 00 msi-7d03         MSI MPG Z590 GODLIKE
1462 7d06 00 msi-7d06         MSI MPG Z590 GAMING FORCE
1462 7d07 00 msi-7d07         MSI MPG Z590 GAMING EDGE WIFI
1462 7d08 00 msi-7d08         MSI MAG Z590 TOMAHAWK
1462 7d09 00 msi-7d09         MSI Z590-A PRO WIFI
1462 7d13 00 msi-7d13         MSI MEG B550 UNIFY
1462 7d14 00 msi-7d14         MSI A520M PRO
1462 7d15 00 msi-7d15         MSI MAG B560 TOMAHAWK WIFI
1462 7d17 00 msi-7d17         MSI MAG B560M MORTAR
1462 7d18 00 msi-7d18         MSI MAG B560M PRO-VDH
1462 7d19 00 msi-7d19         MSI MPG B560I GAMIING EDGE WIFI
1462 7d25 00 msi-7d25         MSI PRO Z690-A WIFI DDR4
1462 7d28 00 msi-7d28         MSI MEG Z690 UNIFY-X
1462 7d30 00 msi-7d30         MSI MPG Z690 CARBON WIFI
1462 7d31 00 msi-7d31         MSI MPG EDGE WIFI DDR4
1462 7d36 00 msi-7d36         MSI PRO Z690-P DDR4
1462 7d37 00 msi-7d37         MSI PRO B760M-VC WIFI (MS-7D37) - fans on JRAINBOW2
1462 7d40 00 msi-7d40         MSI MPG B760i EDGE WIFI DDR4
1462 7d41 00 msi-7d41         MSI MAG B660M TOMAHAWK WIFI DDR4
1462 7d42 00 msi-7d42         MSI MAG B660 MORTAR WIFI DDR4
1462 7d43 00 msi-7d43         MSI PRO B660M-A WIFI DDR4
1462 7d50 00 msi-7d50         MSI MEG X570S ACE MAX
1462 7d52 00 msi-7d52         MSI MPG X570S CARBON EK X
1462 7d53 00 msi-7d53         MSI MPG X570S EDGE MAX WIFI
1462 7d54 00 msi-7d54         MSI MAG X570S TOMAHAWK MAX WIFI
1462 7d59 00 msi-7d59         MSI PRO B660-A DDR4
1462 7d69 00 msi-7d69         MSI MEG X670E ACE
1462 7d70 00 msi-7d70         MSI MPG X670E Carbon WIFI
1462 7d73 00 msi-7d73         MSI MPG B650I EDGE WIFI
1462 7d76 00 msi-7d76         MSI MAG B650M MORTAR WIFI
1462 7d89 00 msi-7d89         MSI MPG Z790 CARBON WIFI
1462 7d91 00 msi-7d91         MSI MAG Z790 TOMAHAWK WIFI
1462 7d96 00 msi-7d96         MSI MAG B760 TOMAHAWK WIFI DDR5
1462 7d97 00 msi-7d97         MSI MAG B660 MORTAR MAX WIFI DDR4
1462 7d99 00 msi-7d99         MSI PRO B760M-A WIFI DDR4
1462 7e06 00 msi-7e06         MSI PRO Z790-P WIFI DDR4
1462 7e07 00 msi-7e07         MSI PRO Z790-A WIFI DDR4
31e3 1100 02 wooting-1100     Wooting One
31e3 1101 02 wooting-1101     Wooting One
31e3 1102 02 wooting-1102     Wooting One
31e3 1200 02 wooting-1200     Wooting Two
31e3 1201 02 wooting-1201     Wooting Two
31e3 1202 02 wooting-1202     Wooting Two
31e3 1210 02 wooting-1210     Wooting Two Lekker Edition
31e3 1211 02 wooting-1211     Wooting Two Lekker Edition
31e3 1212 02 wooting-1212     Wooting Two Lekker Edition
31e3 1220 02 wooting-1220     Wooting Two HE
31e3 1221 02 wooting-1221     Wooting Two HE
31e3 1222 02 wooting-1222     Wooting Two HE
31e3 1230 02 wooting-1230     Wooting Two HE (ARM)
31e3 1231 02 wooting-1231     Wooting Two HE (ARM)
31e3 1232 02 wooting-1232     Wooting Two HE (ARM)
31e3 1300 02 wooting-1300     Wooting 60HE
31e3 1301 02 wooting-1301     Wooting 60HE
31e3 1302 02 wooting-1302     Wooting 60HE
31e3 1310 02 wooting-1310     Wooting 60HE (ARM)
31e3 1311 02 wooting-1311     Wooting 60HE (ARM)
31e3 1312 02 wooting-1312     Wooting 60HE (ARM)
31e3 1320 02 wooting-1320     Wooting 60HE+
31e3 1321 02 wooting-1321     Wooting 60HE+
31e3 1322 02 wooting-1322     Wooting 60HE+
31e3 1340 02 wooting-1340     Wooting 60HE v2
31e3 1341 02 wooting-1341     Wooting 60HE v2
31e3 1342 02 wooting-1342     Wooting 60HE v2
31e3 1400 02 wooting-1400     Wooting 80HE
31e3 1401 02 wooting-1401     Wooting 80HE
31e3 1402 02 wooting-1402     Wooting 80HE
31e3 1410 02 wooting-1410     Wooting 80HE+
31e3 1411 02 wooting-1411     Wooting 80HE+
31e3 1412 02 wooting-1412     Wooting 80HE+
31e3 1510 02 wooting-1510     Wooting UwU RGB
31e3 1511 02 wooting-1511     Wooting UwU RGB
31e3 1512 02 wooting-1512     Wooting UwU RGB
2516 003b 01 masterkeys-003b  Cooler Master MasterKeys Pro L
2516 003c 01 masterkeys-003c  Cooler Master MasterKeys Pro S
1532 0504 03 razer-0504        Razer Kraken 7.1 Chroma
1532 0510 03 razer-0510        Razer Kraken 7.1 V2
1532 0527 03 razer-0527        Razer Kraken Ultimate
1532 0533 03 razer-0533        Razer Kraken V3 HyperSense
1532 0537 03 razer-0537        Razer Kraken V3 X
1532 0549 03 razer-0549        Razer Kraken V3
1532 0554 03 razer-0554        Razer Kraken Kitty V2 Pro
1532 0560 03 razer-0560        Razer Kraken Kitty Black Edition V2
1532 056b 05 razer-056b        Razer Kraken V4 (Wired)
1532 056c 05 razer-056c        Razer Kraken V4 (Wireless)
1532 0587 05 razer-0587        Razer Kraken Kitty V3 Pro (Wired)
1532 0588 05 razer-0588        Razer Kraken Kitty V3 Pro (Wireless)
1532 0024 00 razer-0024        Razer Mamba 2012 (Wired)
1532 0025 00 razer-0025        Razer Mamba 2012 (Wireless)
1532 003e 00 razer-003e        Razer Naga Epic Chroma
1532 0043 00 razer-0043        Razer DeathAdder Chroma
1532 0208 02 razer-0208        Razer Tartarus Chroma
1532 0207 02 razer-0207        Razer Orbweaver Chroma
1532 054a 00 razer-054a        Razer Leviathan V2 X
1532 0532 02 razer-0532        Razer Leviathan V2
3842 2422 01 evga-2422        EVGA X12
3842 260e 01 evga-260e        EVGA Z15
3842 2608 01 evga-2608        EVGA Z15
3842 260a 01 evga-260a        EVGA Z20
3842 2610 01 evga-2610        EVGA Z20
04f2 1830 02 alienware-1830   Alienware AW510K
04f2 1968 02 alienware-1968   Alienware AW410K
10f5 503a 04 turtle-503a      Turtle Beach Command Series KP7
1044 7a40 03 gigabyte-7a40    Gigabyte Aorus M2
041e 3256 04 creative-3256    Creative Sound BlasterX G6
1e7d 303e 01 roccat-303e      Roccat Horde Aimo
2516 0065 01 cm-mouse-0065    Cooler Master MM530
2516 0141 01 cm-mouse-0141    Cooler Master MM720
2516 0165 01 cm-mouse-0165    Cooler Master MM730
195d 2061 02 darkproject-2061 Dark Project KD3B V2
264a 3006 01 poseidon-z       Thermaltake Poseidon Z RGB
125f 9418 02 xpg-9418         XPG Summoner
2f0e 0101 01 fnatic-0101      Fnatic Streak
2f0e 0102 01 fnatic-0102      Fnatic miniStreak
04d9 a292 01 annepro-a292     Anne Pro 2
04d9 a293 01 annepro-a293     Anne Pro 2 (C18)
3311 a297 01 annepro-a297     Anne Pro 2 (Hexcore)
3061 4700 03 gzg-4700         GaiZhongGai 68+4 PRO
3061 4701 03 gzg-4701         GaiZhongGai 42 PRO
3061 4770 03 gzg-4770         GaiZhongGai 17+4+Touch PRO
3061 4771 03 gzg-4771         GaiZhongGai 17 PRO
3061 4772 03 gzg-4772         GaiZhongGai 20 PRO
3061 4720 03 gzg-4720         GaiZhongGai Dial
060b 7010 03 cougar-7010      Cougar 700K EVO
3402 0300 02 hyte-0300        HYTE Keeb TKL
2516 01b5 01 arc-a770-01b5    Intel Arc A770 Limited Edition
3842 2422 01 evga-2422        EVGA X12
27b8 01ed 00 thingm-01ed      ThingM blink(1)
04d8 f372 00 luxafor-f372     Luxafor Flag
0e6f 0241 00 lego-0241        Lego Dimensions Toy Pad
0414 7a3f 03 gigabyte-7a3f    Gigabyte Aorus 17X keyboard
0414 7a43 03 gigabyte-7a43    Gigabyte Aorus 15BKF keyboard
0414 8005 03 gigabyte-8005    Gigabyte Aorus 16X keyboard
17ef 60d5 03 lenovo-60d5      Lenovo Legion K500
17ef 619a 01 lenovo-619a      Lenovo Legion K510 Mini Pro
0543 a002 00 viewsonic-a002   ViewSonic XG270QC
3537 100f 02 gamesir-100f     GameSir Nova 2 Lite
3537 1098 02 gamesir-1098     GameSir Nova 2 Lite (wireless)
2d99 a106 04 edifier-a106     Edifier Halo PixelBar
1462 3fa4 00 msi-3fa4         MSI monitor with Mystic Light
043e 9a8a 01 lg-9a8a          LG 27GN950-B
2516 014f 03 cm-keys-014f     Cooler Master CK351
2516 016d 03 cm-keys-016d     Cooler Master CK721
2516 016f 03 cm-keys-016f     Cooler Master MK721
2516 0183 03 cm-keys-0183     Cooler Master CK721 (receiver)
2516 01c3 03 cm-keys-01c3     Cooler Master MK721 (receiver)
2516 01ee 03 cm-keys-01ee     Cooler Master CK721 LINE
2516 01f2 03 cm-keys-01f2     Cooler Master CK721 LINE (receiver)
2516 0067 01 cm-keys-0067     Cooler Master MK750
2516 0069 01 cm-keys-0069     Cooler Master MK850
2516 007f 01 cm-keys-007f     Cooler Master CK550 V1 / CK552
2516 0157 01 cm-keys-0157     Cooler Master SK620 White
2516 0159 01 cm-keys-0159     Cooler Master SK620 Black
2516 01bb 00 cm-01bb          Cooler Master GM27-FQS ARGB
2516 01bf 00 cm-01bf          Cooler Master GM34-CWQ ARGB
2516 014d 01 cm-014d          Cooler Master Radeon RX 6000
2516 015b 01 cm-015b          Cooler Master Radeon RX 6900
2516 0169 03 cm-0169          Cooler Master MM712
145f 0248 01 trust-0248       Trust GXT 180
0db0 0d11 02 msi-0d11         MSI Clutch GM11
0db0 0b30 01 msi-0b30         MSI Vigor GK30
1038 183c 00 steelseries-183c SteelSeries Rival 5
1038 12ec 04 steelseries-12ec SteelSeries Arctis Nova 3
1038 183e 00 steelseries-183e SteelSeries Rival 5 Destiny Edition
0416 c345 02 witmod-c345      Witmod GK8110 / GK8120 (Dark Project KD87A, KD104A and others)
3842 2420 02 evga-2420        EVGA X20
3842 2402 02 evga-2402        EVGA X20 (wireless)
0b05 1835 01 asus-1835        ASUS Sagaris GK1100
1e7d 343a 00 roccat-343a      Roccat Sense Aimo Mid
1e7d 343b 00 roccat-343b      Roccat Sense Aimo XXL
3938 1162 01 aoc-1162         AOC AGON AMM700
22d4 1503 01 glorious-1503    Glorious Model I
2ea8 2125 01 zet-2125         ZET Blade Optical
1044 7a30 00 gigabyte-7a30    Gigabyte AORUS C300 GLASS
2516 004f 01 cm-004f          Cooler Master RGB controller
2516 0089 01 cm-keys-0089     Cooler Master SK630
2516 008d 01 cm-keys-008d     Cooler Master SK650
2516 008f 01 cm-keys-008f     Cooler Master MK730
2516 009f 01 cm-keys-009f     Cooler Master CK530
2516 0145 01 cm-keys-0145     Cooler Master CK550 V2
2516 0147 01 cm-keys-0147     Cooler Master CK530 V2
2516 0149 01 cm-keys-0149     Cooler Master SK622 Black
2516 014b 01 cm-keys-014b     Cooler Master SK622 White
2516 015d 01 cm-keys-015d     Cooler Master SK652
2516 01ab 01 cm-keys-01ab     Cooler Master SK653
0414 7a42 03 gigabyte-7a42    Gigabyte Aorus 17X backlight
0414 7a44 03 gigabyte-7a44    Gigabyte Aorus 15BKF backlight
0414 8012 03 gigabyte-8012    Gigabyte Aorus 16X backlight
3282 0005 02 mountain-0005    Mountain Everest 60 ANSI
3282 0006 02 mountain-0006    Mountain Everest 60 ISO
2f0e 0105 01 fnatic-0105      Fnatic Streak65
1e7d 2cee 00 roccat-2cee      Roccat Kova
1e7d 2cef 00 roccat-2cef      Roccat Kova White
1e7d 2cf0 00 roccat-2cf0      Roccat Kova Black
1e7d 2e7c 00 roccat-2e7c      Roccat Nyth Black
1e7d 2e7d 00 roccat-2e7d      Roccat Nyth White
30fa 1030 01 instant-1030     Advanced GTA 250
30fa 1040 01 instant-1040     Ant Esports GM600
30fa 1440 01 instant-1440     Anko KM43243952
30fa 1540 01 instant-1540     Anko KM43277483
'
# Razer devices that nobody here has tried, read the same way. The rule opens one of these interfaces only if it reports no
# keys. A mouse has its lights on the interface that reports how it moves.
UNTRIED='
264a 1fa5 00 thermaltake-264a-1fa5  Thermaltake Riing Plus hub
264a 1fa6 00 thermaltake-264a-1fa6  Thermaltake Riing Plus hub
264a 1fa7 00 thermaltake-264a-1fa7  Thermaltake Riing Plus hub
264a 1fa8 00 thermaltake-264a-1fa8  Thermaltake Riing Plus hub
264a 1fa9 00 thermaltake-264a-1fa9  Thermaltake Riing Plus hub
264a 1faa 00 thermaltake-264a-1faa  Thermaltake Riing Plus hub
264a 1fab 00 thermaltake-264a-1fab  Thermaltake Riing Plus hub
264a 1fac 00 thermaltake-264a-1fac  Thermaltake Riing Plus hub
264a 1fad 00 thermaltake-264a-1fad  Thermaltake Riing Plus hub
264a 1fae 00 thermaltake-264a-1fae  Thermaltake Riing Plus hub
264a 1faf 00 thermaltake-264a-1faf  Thermaltake Riing Plus hub
264a 1fb0 00 thermaltake-264a-1fb0  Thermaltake Riing Plus hub
264a 1fb1 00 thermaltake-264a-1fb1  Thermaltake Riing Plus hub
264a 1fb2 00 thermaltake-264a-1fb2  Thermaltake Riing Plus hub
264a 1fb3 00 thermaltake-264a-1fb3  Thermaltake Riing Plus hub
264a 1fb4 00 thermaltake-264a-1fb4  Thermaltake Riing Plus hub
264a 1fb5 00 thermaltake-264a-1fb5  Thermaltake Riing Plus hub
1b1c 0c18 00 corsair-1b1c-0c18  Corsair Hydro H100i Platinum
1b1c 0c19 00 corsair-1b1c-0c19  Corsair Hydro H100i Platinum SE
1b1c 0c17 00 corsair-1b1c-0c17  Corsair Hydro H115i Platinum
1b1c 0c29 00 corsair-1b1c-0c29  Corsair Hydro H60i PRO XT
1b1c 0c20 00 corsair-1b1c-0c20  Corsair Hydro H100i PRO XT
1b1c 0c2d 00 corsair-1b1c-0c2d  Corsair Hydro H100i PRO XT v2
1b1c 0c21 00 corsair-1b1c-0c21  Corsair Hydro H115i PRO XT
1b1c 0c22 00 corsair-1b1c-0c22  Corsair Hydro H150i PRO XT
1b1c 0c35 00 corsair-1b1c-0c35  Corsair iCUE H100i Elite RGB
1b1c 0c36 00 corsair-1b1c-0c36  Corsair iCUE H115i Elite RGB
1b1c 0c37 00 corsair-1b1c-0c37  Corsair iCUE H150i Elite RGB
1b1c 0c40 00 corsair-1b1c-0c40  Corsair iCUE H100i Elite RGB White
1b1c 0c41 00 corsair-1b1c-0c41  Corsair iCUE H150i Elite RGB White
1b1c 0c0b 00 corsair-1b1c-0c0b  Corsair Lighting Node PRO
1b1c 0c1a 00 corsair-1b1c-0c1a  Corsair Lighting Node CORE
1b1c 0c1e 00 corsair-1b1c-0c1e  Corsair LS100 Smart Lighting
1b1c 0c23 00 corsair-1b1c-0c23  Corsair iCUE LT100 Smart Lighting Towers
1b1c 1d04 00 corsair-1b1c-1d04  Corsair Carbide SPEC OMEGA RGB
1b1c 1b70 01 corsair-1b70     Corsair M55 RGB PRO
1b1c 1b93 01 corsair-1b93     Corsair Katar Pro
1b1c 1bac 01 corsair-1bac     Corsair Katar Pro XT
1b1c 1b5e 01 corsair-1b5e     Corsair Harpoon RGB Wireless
1b1c 1b4c 01 corsair-1b4c     Corsair Ironclaw RGB Wireless
1b1c 2b32 01 corsair-2b32     Corsair Ironclaw Wireless SE
1b1c 1b7e 01 corsair-1b7e     Corsair Dark Core RGB Pro SE
1b1c 1b9e 01 corsair-1b9e     Corsair M65 RGB Ultra
1b1c 1bb5 01 corsair-1bb5     Corsair M65 RGB Ultra Wireless
1b1c 1bf0 01 corsair-1bf0     Corsair M75
1b1c 1bf1 01 corsair-1bf1     Corsair M75 Wireless
1b1c 1be3 01 corsair-1be3     Corsair Scimitar RGB Elite V2
1b1c 1b6e 01 corsair-1b6e     Corsair K57 RGB Wireless
1b1c 1ba4 01 corsair-1ba4     Corsair K55 RGB PRO
1b1c 1ba1 01 corsair-1ba1     Corsair K55 RGB PRO XT
1b1c 1ba0 01 corsair-1ba0     Corsair K60 RGB PRO
1b1c 1b8d 01 corsair-1b8d     Corsair K60 RGB PRO SE
1b1c 1bad 01 corsair-1bad     Corsair K60 RGB PRO Low Profile
1b1c 1bc7 01 corsair-1bc7     Corsair K60 RGB PRO TKL
1b1c 1bed 01 corsair-1bed     Corsair K60 RGB PRO TKL (white)
1b1c 1b89 01 corsair-1b89     Corsair K95 RGB Platinum XT
1b1c 1baf 01 corsair-1baf     Corsair K65 RGB Mini
1b1c 1bb6 01 corsair-1bb6     Corsair K70 PRO Mini Wireless
1b1c 1bd3 01 corsair-1bd3     Corsair K70 PRO Mini Wireless (white)
1b1c 1bfd 01 corsair-1bfd     Corsair K70 CORE RGB
1b1c 2b01 01 corsair-2b01     Corsair K70 CORE RGB TKL
1b1c 1b73 01 corsair-1b73     Corsair K70 RGB TKL
1b1c 1bb9 01 corsair-1bb9     Corsair K70 RGB TKL Champion Series
1b1c 1bb3 01 corsair-1bb3     Corsair K70 RGB PRO
1b1c 1bc4 01 corsair-1bc4     Corsair K70 RGB PRO (1bc4)
1b1c 1bc6 01 corsair-1bc6     Corsair K70 RGB PRO Opto
1b1c 1bd4 01 corsair-1bd4     Corsair K70 PRO OPX (white)
1b1c 1b7c 01 corsair-1b7c     Corsair K100 RGB Optical
1b1c 1bc5 01 corsair-1bc5     Corsair K100 RGB Optical (1bc5)
1b1c 1b7d 01 corsair-1b7d     Corsair K100 RGB
1e71 170e 00 nzxt-1e71-170e  NZXT Kraken X42, X52, X62 or X72
1e71 1715 00 nzxt-1e71-1715  NZXT Kraken M22
2516 0051 01 amd-2516-0051  AMD Wraith Prism
1e71 2007 00 nzxt-1e71-2007  NZXT Kraken X53, X63 or X73
1e71 2014 00 nzxt-1e71-2014  NZXT Kraken X53, X63 or X73 RGB
1e71 2012 00 nzxt-1e71-2012  NZXT 2023 RGB Controller
1e71 2021 00 nzxt-1e71-2021  NZXT 2023 RGB Controller (1e71:2021)
0cf2 a100 01 lianli-0cf2-a100  Lian Li UNI HUB SL
0cf2 a103 01 lianli-0cf2-a103  Lian Li UNI HUB SL V2
0cf2 a105 01 lianli-0cf2-a105  Lian Li UNI HUB SL V2 (0cf2:a105)
0cf2 a104 01 lianli-0cf2-a104  Lian Li UNI HUB AL V2
0cf2 a200 01 lianli-0cf2-a200  Lian Li Strimer Plus L-Connect 3
16d0 1123 00 srgbmods-16d0-1123  SRGBmods Pico LED Controller
1a86 e316 00 skydimo-1a86-e316  Skydimo SK0902
2516 0173 01 coolermaster-2516-0173  Cooler Master LED Controller A1
2516 01c9 01 coolermaster-2516-01c9  Cooler Master LED Controller A1 V2
2516 01cb 01 coolermaster-2516-01cb  Cooler Master LED Controller A1 Mini
2486 3608 00 drgb-2486-3608  DeepRGB LED V4
2486 3208 00 drgb-2486-3208  DeepRGB L8 V5
2486 3215 00 drgb-2486-3215  DeepRGB U16 V5
2486 3228 00 drgb-2486-3228  DeepRGB C16 V5
2023 1209 00 drgb-2023-1209  DeepRGB LED V3
2023 1221 00 drgb-2023-1221  DeepRGB Ultra V3
2023 1226 00 drgb-2023-1226  DeepRGB CORE V3
2023 1208 00 drgb-2023-1208  DeepRGB LED Controller
2023 1220 00 drgb-2023-1220  DeepRGB ULTRA
2023 1210 00 drgb-2023-1210  DeepRGB SIG AB
2023 1211 00 drgb-2023-1211  DeepRGB SIG CD
2023 1215 00 drgb-2023-1215  DeepRGB Strimer Controller
2023 1407 00 drgb-2023-1407  DeepRGB E8
2023 1416 00 drgb-2023-1416  DeepRGB E16
2486 3204 00 drgb-2486-3204  Airgoo AG-DRGB04
2486 3216 00 drgb-2486-3216  Airgoo AG-DRGB16
2486 3f08 00 drgb-2486-3f08  Airgoo AG-DRGB08
1368 6077 00 drgb-1368-6077  YICO 8 ELITE
1368 6078 00 drgb-1368-6078  YICO 08 ELITE
1368 6079 00 drgb-1368-6079  YICO 08 ELITE
2486 1616 00 drgb-2486-1616  YICO 16 ELITE
2023 1614 00 drgb-2023-1614  YICO 14 LCD
2023 1410 00 drgb-2023-1410  NEEDMAX 10 ELITE
2023 1412 00 drgb-2023-1412  JPU ELITE
# make_razer.py writes from here: tests/support/make_razer.py, from the source of OpenRazer
1532 0044 00 razer-0044        Razer Mamba (Wired)
1532 0045 00 razer-0045        Razer Mamba (Wireless)
1532 0046 00 razer-0046        Razer Mamba Tournament Edition
1532 004c 00 razer-004c        Razer Diamondback Chroma
1532 0050 00 razer-0050        Razer Naga Hex V2
1532 0053 00 razer-0053        Razer Naga Chroma
1532 0059 00 razer-0059        Razer Lancehead (Wired)
1532 005a 00 razer-005a        Razer Lancehead (Wireless)
1532 005c 00 razer-005c        Razer DeathAdder Elite
1532 0060 00 razer-0060        Razer Lancehead Tournament Edition
1532 0064 00 razer-0064        Razer Basilisk
1532 0065 00 razer-0065        Razer Basilisk Essential
1532 0067 00 razer-0067        Razer Naga Trinity
1532 0069 00 razer-0069        Razer Mamba Hyperflux (Wired)
1532 006a 00 razer-006a        Razer Abyssus Elite (D.Va Edition)
1532 006b 00 razer-006b        Razer Abyssus Essential
1532 006c 00 razer-006c        Razer Mamba Elite (Wired)
1532 006e 00 razer-006e        Razer DeathAdder Essential
1532 006f 00 razer-006f        Razer Lancehead Wireless (Receiver)
1532 0070 00 razer-0070        Razer Lancehead Wireless (Wired)
1532 0071 00 razer-0071        Razer DeathAdder Essential (White Edition)
1532 0072 00 razer-0072        Razer Mamba Wireless (Receiver)
1532 0073 00 razer-0073        Razer Mamba Wireless (Wired)
1532 0078 00 razer-0078        Razer Viper
1532 007a 00 razer-007a        Razer Viper Ultimate (Wired)
1532 007b 00 razer-007b        Razer Viper Ultimate (Wireless)
1532 007c 00 razer-007c        Razer DeathAdder V2 Pro (Wired)
1532 007d 00 razer-007d        Razer DeathAdder V2 Pro (Wireless)
1532 007e 00 razer-007e        Razer Mouse Dock
1532 0084 00 razer-0084        Razer DeathAdder V2
1532 0085 00 razer-0085        Razer Basilisk V2
1532 0086 00 razer-0086        Razer Basilisk Ultimate (Wired)
1532 0088 00 razer-0088        Razer Basilisk Ultimate (Receiver)
1532 008a 00 razer-008a        Razer Viper Mini
1532 008c 00 razer-008c        Razer DeathAdder V2 Mini
1532 008d 00 razer-008d        Razer Naga Left-Handed Edition
1532 008f 00 razer-008f        Razer Naga Pro (Wired)
1532 0090 00 razer-0090        Razer Naga Pro (Wireless)
1532 0091 00 razer-0091        Razer Viper 8KHz
1532 0093 00 razer-0093        Razer Naga Classic
1532 0096 03 razer-0096        Razer Naga X
1532 0098 00 razer-0098        Razer DeathAdder Essential (2021)
1532 0099 03 razer-0099        Razer Basilisk V3
1532 00a1 00 razer-00a1        Razer DeathAdder V2 Lite
1532 00a3 00 razer-00a3        Razer Cobra
1532 00a7 00 razer-00a7        Razer Naga V2 Pro (Wired)
1532 00a8 00 razer-00a8        Razer Naga V2 Pro (Wireless)
1532 00aa 00 razer-00aa        Razer Basilisk V3 Pro (Wired)
1532 00ab 00 razer-00ab        Razer Basilisk V3 Pro (Wireless)
1532 00af 00 razer-00af        Razer Cobra Pro (Wired)
1532 00b0 00 razer-00b0        Razer Cobra Pro (Wireless)
1532 00b9 00 razer-00b9        Razer Basilisk V3 X HyperSpeed
1532 00cb 03 razer-00cb        Razer Basilisk V3 35K
1532 00cc 00 razer-00cc        Razer Basilisk V3 Pro 35K (Wired)
1532 00cd 00 razer-00cd        Razer Basilisk V3 Pro 35K (Wireless)
1532 00d6 00 razer-00d6        Razer Basilisk V3 Pro 35K Phantom Green Edition (Wired)
1532 00d7 00 razer-00d7        Razer Basilisk V3 Pro 35K Phantom Green Edition (Wireless)
1532 00e2 03 razer-00e2        Razer Basilisk V4 Pro (Wired)
1532 00e3 03 razer-00e3        Razer Basilisk V4 Pro (Wireless)
1532 00f1 03 razer-00f1        Razer Mouse Dock V2 Pro
1532 0203 02 razer-0203        Razer BlackWidow Chroma
1532 0204 02 razer-0204        Razer DeathStalker Chroma
1532 0205 02 razer-0205        Razer Blade Stealth
1532 0209 02 razer-0209        Razer BlackWidow Tournament Edition Chroma
1532 020f 02 razer-020f        Razer Blade QHD
1532 0210 02 razer-0210        Razer Blade Pro (Late 2016)
1532 0211 02 razer-0211        Razer BlackWidow Chroma (Overwatch)
1532 0215 00 razer-0215        Razer Core
1532 0216 02 razer-0216        Razer BlackWidow X Chroma
1532 021a 02 razer-021a        Razer BlackWidow X Tournament Edition Chroma
1532 021e 02 razer-021e        Razer Ornata Chroma
1532 0220 02 razer-0220        Razer Blade Stealth (Late 2016)
1532 0221 02 razer-0221        Razer BlackWidow Chroma V2
1532 0224 02 razer-0224        Razer Blade (Late 2016)
1532 0225 02 razer-0225        Razer Blade Pro (2017)
1532 0226 02 razer-0226        Razer Huntsman Elite
1532 0227 02 razer-0227        Razer Huntsman
1532 0228 02 razer-0228        Razer BlackWidow Elite
1532 022a 02 razer-022a        Razer Cynosa Chroma
1532 022b 02 razer-022b        Razer Tartarus V2
1532 022d 02 razer-022d        Razer Blade Stealth (Mid 2017)
1532 022f 02 razer-022f        Razer Blade Pro FullHD (2017)
1532 0232 02 razer-0232        Razer Blade Stealth (Late 2017)
1532 0233 02 razer-0233        Razer Blade 15 (2018)
1532 0234 02 razer-0234        Razer Blade Pro 17 (2019)
1532 0239 02 razer-0239        Razer Blade Stealth (2019)
1532 023a 02 razer-023a        Razer Blade 15 Advanced (2019)
1532 023b 02 razer-023b        Razer Blade 15 Base (2018)
1532 023f 02 razer-023f        Razer Cynosa Lite
1532 0240 02 razer-0240        Razer Blade 15 Mercury (2018)
1532 0241 02 razer-0241        Razer BlackWidow (2019)
1532 0243 02 razer-0243        Razer Huntsman Tournament Edition
1532 0244 02 razer-0244        Razer Tartarus Pro
1532 0245 02 razer-0245        Razer Blade 15 Mercury (Mid 2019)
1532 0246 02 razer-0246        Razer Blade 15 Base (Mid 2019)
1532 024a 02 razer-024a        Razer Blade Stealth (Late 2019)
1532 024c 02 razer-024c        Razer Blade Pro (Late 2019)
1532 024d 02 razer-024d        Razer Blade 15 Studio Edition (2019)
1532 024e 03 razer-024e        Razer BlackWidow V3
1532 0252 02 razer-0252        Razer Blade Stealth (Early 2020)
1532 0253 02 razer-0253        Razer Blade 15 Advanced (2020)
1532 0255 02 razer-0255        Razer Blade 15 Base (Early 2020)
1532 0256 02 razer-0256        Razer Blade Pro 17 (Early 2020)
1532 0257 02 razer-0257        Razer Huntsman Mini
1532 0258 03 razer-0258        Razer BlackWidow V3 Mini HyperSpeed (Wired)
1532 0259 02 razer-0259        Razer Blade Stealth (Late 2020)
1532 025a 02 razer-025a        Razer BlackWidow V3 Pro (Wired)
1532 025c 02 razer-025c        Razer BlackWidow V3 Pro (Wireless)
1532 025d 02 razer-025d        Razer Ornata V2
1532 025e 02 razer-025e        Razer Cynosa V2
1532 0266 03 razer-0266        Razer Huntsman V2 Analog
1532 0268 02 razer-0268        Razer Blade 15 Base (Late 2020)
1532 0269 02 razer-0269        Razer Huntsman Mini (JP)
1532 026a 02 razer-026a        Razer Book 13 (2020)
1532 026b 03 razer-026b        Razer Huntsman V2 TKL
1532 026c 03 razer-026c        Razer Huntsman V2
1532 026d 02 razer-026d        Razer Blade 15 Advanced (Early 2021)
1532 026f 02 razer-026f        Razer Blade 15 Base (Early 2021)
1532 0270 02 razer-0270        Razer Blade 14 (2021)
1532 0271 03 razer-0271        Razer BlackWidow V3 Mini HyperSpeed (Wireless)
1532 0276 02 razer-0276        Razer Blade 15 Advanced (Mid 2021)
1532 0279 02 razer-0279        Razer Blade 17 Pro (Mid 2021)
1532 027a 02 razer-027a        Razer Blade 15 (2021 Base)
1532 0282 03 razer-0282        Razer Huntsman Mini Analog
1532 028a 02 razer-028a        Razer Blade 15 Advanced (Early 2022)
1532 028c 02 razer-028c        Razer Blade 14 (2022)
1532 028d 03 razer-028d        Razer BlackWidow V4 Pro
1532 028f 02 razer-028f        Razer Ornata V3
1532 0290 02 razer-0290        Razer DeathStalker V2 Pro (Wireless)
1532 0292 03 razer-0292        Razer DeathStalker V2 Pro (Wired)
1532 0293 02 razer-0293        Razer BlackWidow V4 X
1532 0294 02 razer-0294        Razer Ornata V3 X
1532 0295 03 razer-0295        Razer DeathStalker V2
1532 0296 02 razer-0296        Razer DeathStalker V2 Pro TKL (Wireless)
1532 0298 03 razer-0298        Razer DeathStalker V2 Pro TKL (Wired)
1532 029d 02 razer-029d        Razer Blade 14 (2023)
1532 02a1 02 razer-02a1        Razer Ornata V3
1532 02a2 02 razer-02a2        Razer Ornata V3 X
1532 02a3 02 razer-02a3        Razer Ornata V3 Tenkeyless
1532 02a5 03 razer-02a5        Razer BlackWidow V4 75%
1532 02a6 03 razer-02a6        Razer Huntsman V3 Pro
1532 02a7 03 razer-02a7        Razer Huntsman V3 Pro TKL
1532 02b0 03 razer-02b0        Razer Huntsman V3 Pro Mini
1532 02b3 03 razer-02b3        Razer Blackwidow V4 Pro 75% (Wired)
1532 02b4 02 razer-02b4        Razer Blackwidow V4 Pro 75% (Wireless)
1532 02b9 03 razer-02b9        Razer BlackWidow V4 Mini HyperSpeed (Wired)
1532 02ba 03 razer-02ba        Razer BlackWidow V4 Mini HyperSpeed (Wireless)
1532 02cd 03 razer-02cd        Razer Joro
1532 02cf 03 razer-02cf        Razer Huntsman V3 Pro 8KHz
1532 02d2 02 razer-02d2        Razer BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wireless)
1532 02d4 03 razer-02d4        Razer BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wired)
1532 02d5 02 razer-02d5        Razer BlackWidow V4 Tenkeyless HyperSpeed (Wireless)
1532 02d7 03 razer-02d7        Razer BlackWidow V4 Tenkeyless HyperSpeed (Wired)
1532 02e3 02 razer-02e3        Razer Reclusa X Mini 65%
1532 02e4 03 razer-02e4        Razer Huntsman V3 HE Magnetic Mini
1532 02ea 03 razer-02ea        Razer Huntsman V3 HE Magnetic Tenkeyless 8KHz
1532 0517 00 razer-0517        Razer Nommo Chroma
1532 0518 00 razer-0518        Razer Nommo Pro
1532 0a24 02 razer-0a24        Razer BlackWidow V3 Tenkeyless
1532 0c00 00 razer-0c00        Razer Firefly
1532 0c01 00 razer-0c01        Razer Goliathus
1532 0c04 00 razer-0c04        Razer Firefly V2
1532 0c05 00 razer-0c05        Razer Strider Chroma
1532 0c06 00 razer-0c06        Razer Goliathus Chroma 3XL
1532 0c08 00 razer-0c08        Razer Firefly V2 Pro
1532 0f03 00 razer-0f03        Razer Tiamat 7.1 V2
1532 0f08 00 razer-0f08        Razer Base Station Chroma
1532 0f09 00 razer-0f09        Razer Chroma Hardware Development Kit (HDK)
1532 0f0d 00 razer-0f0d        Razer Laptop Stand Chroma
1532 0f0e 02 razer-0f0e        Razer Chroma PC Case Lighting Kit
1532 0f13 00 razer-0f13        Lian Li O11 Dynamic - Razer Edition
1532 0f19 00 razer-0f19        Razer Kraken Kitty Edition
1532 0f1a 00 razer-0f1a        Razer Core X Chroma
1532 0f1b 00 razer-0f1b        Razer Seiren Emote
1532 0f1d 00 razer-0f1d        Razer Mouse Bungee V3 Chroma
1532 0f20 00 razer-0f20        Razer Base Station V2 Chroma
1532 0f21 00 razer-0f21        Razer Thunderbolt 4 Dock Chroma
1532 0f28 00 razer-0f28        Razer Raptor 27 (165Hz)
1532 0f2b 00 razer-0f2b        Razer Laptop Stand Chroma V2
1532 0f52 00 razer-0f52        Razer Thunderbolt 5 Dock Chroma
1532 0015 00 razer-0015        Razer Naga
1532 001f 00 razer-001f        Razer Naga Epic
1532 0020 00 razer-0020        Razer Abyssus 1800
1532 002e 00 razer-002e        Razer Naga 2012
1532 002f 00 razer-002f        Razer Imperator 2012
1532 0032 00 razer-0032        Razer Ouroboros 2012
1532 0034 00 razer-0034        Razer Taipan
1532 0036 00 razer-0036        Razer Naga Hex (Red)
1532 0037 00 razer-0037        Razer DeathAdder 2013
1532 0038 00 razer-0038        Razer DeathAdder 1800
1532 0039 00 razer-0039        Razer Orochi 2013
1532 003f 00 razer-003f        Razer Naga Epic Chroma (Wireless)
1532 0040 00 razer-0040        Razer Naga 2014
1532 0041 00 razer-0041        Razer Naga Hex
1532 0042 00 razer-0042        Razer Abyssus 2014
1532 0048 00 razer-0048        Razer Orochi (Wired)
1532 004f 00 razer-004f        Razer DeathAdder 2000
1532 0054 00 razer-0054        Razer DeathAdder 3500
1532 005b 00 razer-005b        Razer Abyssus V2
1532 005e 00 razer-005e        Razer Abyssus 2000
1532 005f 00 razer-005f        Razer DeathAdder 2000
1532 0077 00 razer-0077        Razer Pro Click (Receiver)
1532 0080 00 razer-0080        Razer Pro Click (Wired)
1532 0083 00 razer-0083        Razer Basilisk X HyperSpeed
1532 009a 00 razer-009a        Razer Pro Click Mini (Receiver)
1532 009c 00 razer-009c        Razer DeathAdder V2 X HyperSpeed
1532 009e 00 razer-009e        Razer Viper Mini Signature Edition (Wired)
1532 009f 00 razer-009f        Razer Viper Mini Signature Edition (Wireless)
1532 00a5 00 razer-00a5        Razer Viper V2 Pro (Wired)
1532 00a6 00 razer-00a6        Razer Viper V2 Pro (Wireless)
1532 00b2 00 razer-00b2        Razer DeathAdder V3
1532 00b3 00 razer-00b3        Razer HyperPolling Wireless Dongle
1532 00b4 00 razer-00b4        Razer Naga V2 HyperSpeed (Receiver)
1532 00b6 00 razer-00b6        Razer DeathAdder V3 Pro (Wired)
1532 00b7 00 razer-00b7        Razer DeathAdder V3 Pro (Wireless)
1532 00b8 00 razer-00b8        Razer Viper V3 HyperSpeed
1532 00be 00 razer-00be        Razer DeathAdder V4 Pro (Wired)
1532 00bf 00 razer-00bf        Razer DeathAdder V4 Pro (Wireless)
1532 00c0 00 razer-00c0        Razer Viper V3 Pro (Wired)
1532 00c1 00 razer-00c1        Razer Viper V3 Pro (Wireless)
1532 00c2 00 razer-00c2        Razer DeathAdder V3 Pro (Wired)
1532 00c3 00 razer-00c3        Razer DeathAdder V3 Pro (Wireless)
1532 00c4 00 razer-00c4        Razer DeathAdder V3 HyperSpeed (Wired)
1532 00c5 00 razer-00c5        Razer DeathAdder V3 HyperSpeed (Wireless)
1532 00c7 00 razer-00c7        Razer Pro Click V2 Vertical Edition (Wired)
1532 00c8 00 razer-00c8        Razer Pro Click V2 Vertical Edition (Wireless)
1532 00d0 00 razer-00d0        Razer Pro Click V2 (Wired)
1532 00d1 00 razer-00d1        Razer Pro Click V2 (Wireless)
1532 00d3 00 razer-00d3        Razer Basilisk Mobile (Wired)
1532 00d4 00 razer-00d4        Razer Basilisk Mobile (Receiver)
1532 00da 00 razer-00da        Razer Cobra HyperSpeed (Wired)
1532 00db 00 razer-00db        Razer Cobra HyperSpeed (Wireless)
1532 00de 00 razer-00de        Razer Viper V3 Pro SE (Wired)
1532 00df 00 razer-00df        Razer Viper V3 Pro SE (Wireless)
1532 00e5 03 razer-00e5        Razer Viper V4 Pro (Wired)
1532 00e6 03 razer-00e6        Razer Viper V4 Pro (Wireless)
# to here
'

# Lights that Linux drives itself (/sys/class/leds): its driver, name of the light, the one file that sets the color. Only drivers whose
# source shows that no color is stored in the device: see devices/backends/kernel.py. setup.py reads this list too.
LEDS='
playstation input*:rgb:indicator    multi_intensity
playstation input*:red              brightness
playstation input*:green            brightness
playstation input*:blue             brightness
lg-g15      g13:rgb:kbd_backlight   multi_intensity
lg-g15      g15::kbd_backlight      multi_intensity
'

fail() { echo "V4: $2" >&2; exit "$1"; }

# Which package manager is the system's own? Another one can be installed as an ordinary program.
find_manager() {
    ID='' ID_LIKE=''
    [ ! -r /etc/os-release ] || . /etc/os-release
    # Image-based systems may hide it, but the names of the packages stay the same.
    if command -v transactional-update >/dev/null; then manager=zypper; return; fi
    if command -v rpm-ostree >/dev/null; then manager=dnf; return; fi
    for name in $ID $ID_LIKE; do
        case $name in
            debian|ubuntu) manager=apt-get ;;
            fedora|rhel|centos) manager=dnf ;;
            arch) manager=pacman ;;
            suse|opensuse*) manager=zypper ;;
            *) continue ;;
        esac
        ! command -v "$manager" >/dev/null || return 0
    done
    for manager in apt-get dnf pacman zypper; do
        [ "$manager" != apt-get ] || command -v dpkg >/dev/null || continue  # ALT Linux has apt for RPM, with other names
        ! command -v "$manager" >/dev/null || return 0
    done
    manager=
}

packages() {  # job -> package names here
    case "$manager $1" in
        "pacman compiler") echo gcc ;;
        "dnf compiler"|"zypper compiler") echo gcc glibc-devel ;;
        *" compiler") echo gcc libc6-dev ;;
        *" mouse"|*" link"|*" keys"|*" bus") echo '#include <stdio.h>' | cc -E - >/dev/null 2>&1 || packages compiler ;;  # some have cc without the headers of C
        "pacman sound") echo libpulse ;;
        *" sound") echo pulseaudio-utils ;;
        "pacman numpy") echo python-numpy ;;
        *" numpy") echo python3-numpy ;;
        "pacman qt") echo pyside6 qt6-svg qt6-quick3d ;;
        "apt-get qt")
            # Ubuntu 25.10 and later have a PySide6 that is new enough, see OLDEST in qt.py. Debian 13 has 6.8. For the others the app
            # gets its own copy, without root (qt.py), and this only installs the libraries that the copy takes from the system.
            version=$(apt-cache show --no-all-versions python3-pyside6.qtquick 2>/dev/null | sed -n 's/^Version: //p')
            if [ -n "$version" ] && dpkg --compare-versions "$version" ge 6.9; then
                for part in core gui widgets svg svgwidgets opengl openglwidgets network quick quick3d; do echo "python3-pyside6.qt$part"; done
                for part in quick quick-controls quick-dialogs quick-effects quick-shapes quick-templates quick3d; do echo "qml6-module-qt$part"; done
            else
                echo ca-certificates libegl1 libgl1 libx11-xcb1 libdbus-1-3 libfontconfig1 libfreetype6 libglib2.0-0 libgssapi-krb5-2 \
                    libwayland-client0 libwayland-cursor0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
                    libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-xfixes0 libxcb-xkb1 \
                    libxkbcommon0 libxkbcommon-x11-0
            fi ;;
        *" qt") echo python3-pyside6 ;;
    esac
}

# Only this form may get into a rule: vendor and product as udev writes them.
usb_number() {
    case $1 in
        [0-9a-f][0-9a-f][0-9a-f][0-9a-f]:[0-9a-f][0-9a-f][0-9a-f][0-9a-f]) ;;
        *) fail 2 "not a USB number like 3434:0e20: $1" ;;
    esac
}

# Refuse before anything is changed. Runs without root too, and on NixOS without any other program.
check() {
    names=
    for job; do
        case $job in
            access|remove-access|remove-mouse|remove-link|remove-keys|remove-bus|remove-openrgb) ;;
            mouse|link|keys|bus) command -v pkexec >/dev/null || fail 4 "This system has no pkexec, which this needs. Install it (polkit) and try again"
                names="$names $(echo $(packages "$job"))" ;;
            qmk-access) ;;  # without a number only this question can be asked, see main
            qmk-access:*) usb_number "${job#*:}" ;;
            compiler|sound|numpy|qt) names="$names $(echo $(packages "$job"))" ;;
            *) fail 2 "unknown job: $job" ;;
        esac
    done
    names=${names# }
    if [ -e /etc/NIXOS ]; then
        fail 4 "NixOS only changes through configuration.nix. Needed there: ${names:+the equivalent of these Debian packages: }${names:-the rule in $0, in services.udev.packages as 70-v4-lighting.rules (extraRules would come too late)}"
    fi
    case " $* " in *" access "*|*" qmk-access"*)
        command -v udevadm >/dev/null || fail 4 "This system has no udev, which gives programs access to devices. Install udev (part of systemd) and try again" ;;
    esac
    [ -n "$names" ] || return 0
    image="Programs can't be installed into this system while it runs."
    if command -v transactional-update >/dev/null; then
        fail 4 "$image In a terminal: sudo transactional-update pkg install $names   Then restart"
    elif [ -e /run/ostree-booted ] && command -v rpm-ostree >/dev/null; then
        fail 4 "$image In a terminal: rpm-ostree install $names   Then restart"
    elif [ -e /run/ostree-booted ]; then
        fail 4 "$image It would need these packages in its image: $names"
    elif [ "$ID" = steamos ]; then
        fail 4 "$image SteamOS removes added packages at every update. To do it anyway, in a terminal: sudo steamos-readonly disable && sudo pacman -S $names"
    fi
    [ -n "$manager" ] || fail 3 "Install the equivalent of these Debian packages: $names"
}

# Lights of any maker that follow the HID LampArray standard. The device says so in the description of an interface, which
# is read item by item, as the kernel does. Whatever else is there, nothing in it may be a key (usage page 7), a keyboard or
# a keypad (usages 1:6 and 1:7), a mouse or pointer (1:2, 1:1, and X and Y, 1:30 and 1:31), or a touchpad, screen or pen (page 0x0D). A page also counts for the short usages before it. What makes that hard to
# follow keeps it closed: long items, saved states, and ranges with long usages or on page 1. setup.py's lamps() decides
# the same. No quotes inside, and below 1024 characters: older versions of udev take no more.
lamp_rule() {
    cat <<'RULE'
PROGRAM=="/bin/sh -c 'set -- $$(od -An -v -tu1 %S%p/device/report_descriptor); f=1 k=0 p=0 q=0 u=0; while [ $$# != 0 ]; do h=$$(($$1&252)) n=$$(($$1&3)) v=0; shift; [ $$n != 3 ] || n=4; [ $$# -ge $$n ] || exit 1; case $$n in 1) v=$$1;; 2) v=$$(($$1+$$2*256));; 4) v=$$(($$1+$$2*256+$$3*65536+$$4*16777216));; esac; shift $$n; case $$h in 4) p=$$((v&65535)) q=$$p;; 8) u=$$((v&65535)) q=$$p; [ $$n != 4 ] || q=$$((v>>16)); case $$u in 1|2|6|7|48|49) k=1;; esac;; 24|40) [ $$n != 4 ] || exit 1; k=1 q=$$p;; 160) [ $$v:$$q:$$u != 1:89:1 ] || f=0; k=0 u=0;; 128|144|176|192) k=0 u=0;; 164|180|252) exit 1;; esac; case $$q$$k in 7?|11|13?) exit 1;; esac; done; exit $$f'", TAG+="uaccess"
RULE
}

# Keyboards of any maker with QMK firmware, by the start of the description of their "raw HID" (usage FF60:61). It never reports keys by
# itself. But it is also how a keyboard is set up, and most firmware tells there which keys are pressed when it is asked. So this is not
# part of the job "access": the user is told that and decides. A second application in it or keys (as in KEYS) keep it closed.
qmk_rule() {
    cat <<'RULE'
PROGRAM=="/bin/sh -c 'x=$$(od -An -v -tx1 %S%p/device/report_descriptor | tr -cd a-f0-9); case $$x in *a101*a101*|*[012]b????0700*|*0507*|*060700*|*000700*|*0707000000*|*05010906*|*05010907*) exit 1;; 0660ff0961a101*) exit 0;; esac; exit 1'", TAG+="uaccess"
RULE
}

# For the keyboards that the user agreed to: this one, and those that the rule already has. A rule for all of them, from an older version, goes away.
qmk_rules() {
    usb_number "$1"
    all=$({ echo "$1"
            sed -n 's/^ATTRS{idVendor}=="\([0-9a-f]\{4\}\)", ATTRS{idProduct}=="\([0-9a-f]\{4\}\)", GOTO="v4_qmk_ask"$/\1:\2/p' "$QMK_RULES" 2>/dev/null || true
          } | sort -u)
    cat <<RULES
# Installed by V4 Lighting for keyboards with QMK firmware that you agreed to. Remove it with: v4lighting.py --uninstall
SUBSYSTEM!="hidraw", GOTO="v4_qmk_end"
$(for number in $all; do echo "ATTRS{idVendor}==\"${number%:*}\", ATTRS{idProduct}==\"${number#*:}\", GOTO=\"v4_qmk_ask\""; done)
GOTO="v4_qmk_end"
LABEL="v4_qmk_ask"
$(qmk_rule)
LABEL="v4_qmk_end"
RULES
}

allow_qmk_access() {
    mkdir -p "${QMK_RULES%/*}"
    qmk_rules "$1" > "$QMK_RULES.new"
    mv -f "$QMK_RULES.new" "$QMK_RULES"
    reload_rules installed
}

# Its description has nothing about keys. setup.py's interfaces() asks the same.
no_keys_rule() {
    sed "s/@KEYS@/$KEYS/" <<'RULE'
ENV{V4_KEYS}=="ask", PROGRAM=="/bin/sh -c 'x=$$(od -An -v -tx1 %S%p/device/report_descriptor | tr -cd a-f0-9); case $$x in @KEYS@) exit 1;; ?*) exit 0;; esac; exit 1'", ENV{V4_KEYS}="none"
RULE
}

models() {  # what else the line of each model sets
    while read -r vendor product interface _ more _; do
        case $more in release=*) more="ATTRS{bcdDevice}==\"${more#release=}\", " ;; *) more= ;; esac
        case $vendor in ''|'#') ;; *) echo "${more}ATTRS{idVendor}==\"$vendor\", ATTRS{idProduct}==\"$product\", ENV{V4_LIGHTS_$interface}=\"1\"${1-}" ;; esac
    done
}

tags() {  # what each line asks for first
    while read -r vendor _ interface _; do
        case $vendor in ''|'#') ;; *) echo "${1-}ENV{V4_LIGHTS_$interface}==\"1\", ATTRS{bInterfaceNumber}==\"$interface\", TAG+=\"uaccess\"" ;; esac
    done | sort -u
}

reload_rules() {
    before=$(for node in /dev/hidraw*; do ! given "$node" || echo "$node"; done)  # by the rules until now: udev has not read the new ones yet
    udevadm control --reload || fail 5 "The rule is $1. Restart the computer to finish"
    udevadm trigger --subsystem-match=hidraw --subsystem-match=leds --action=change || true  # setup.py checks the result
    udevadm settle --timeout=5 || true
    # What only the rule before had opened would stay open until it is unplugged
    for node in $before; do given "$node" || chmod 600 "$node" || true; done
}

access_rules() {
    # uaccess gives access to the person logged in at this computer, not to everyone.
    # Two steps, because the product and the interface are different parents of the device for udev.
    # Files in /sys can't be given to one person, so these are for every program here: a color, and nothing else of the device.
    leds=$(echo "$LEDS" | while read -r driver name file; do
        [ -z "$driver" ] || echo "SUBSYSTEM==\"leds\", DRIVERS==\"$driver\", KERNEL==\"$name\", TEST==\"$file\", RUN+=\"/bin/chmod a+w /sys%p/$file\""
    done)
    cat <<RULES
# Installed by V4 Lighting. Remove it with: v4lighting.py --uninstall
$leds
SUBSYSTEM!="hidraw", GOTO="v4_end"
$(lamp_rule)
ENV{V4_KEYS}="ask"
$(echo "$LIGHTS" | models)
$(echo "$UNTRIED" | models ', ENV{V4_KEYS}="ask"')
$(no_keys_rule)
$(echo "$UNTRIED" | tags 'ENV{V4_KEYS}=="none", ')
ENV{V4_KEYS}!="none", GOTO="v4_end"
$(echo "$LIGHTS" | tags)
LABEL="v4_end"
RULES
}

allow_access() {
    mkdir -p "${RULES%/*}"
    access_rules > "$RULES.new"
    mv -f "$RULES.new" "$RULES"
    reload_rules installed
}

# The light of the MSI M99 Pro mouse, 04d9:a31c. Linux gives its light controls no device file, and a rule for the whole mouse
# would let every program of the user send it any command. So root gets a small program that can only read its light and set
# one color and one effect, with a limit (native/mouse_light.c), and polkit lets the person at this computer start just that.
allow_mouse() {
    mkdir -p "$MOUSE_COUNT"
    allow_program "$MOUSE" "$MOUSE_RULE" v4lighting.mouse "Set the light of the MSI M99 Pro mouse" "V4 Lighting wants to set the light of the mouse" \
        "$1/../native/holtek_mouse.h" "$1/../native/mouse_light.c"
}

# Linux opens a Bluetooth connection with long pauses between two turns, and only root may ask for shorter ones. This program can ask for
# just that, with one address (native/light_link.c).
allow_link() {
    allow_program "$LINK" "$LINK_RULE" v4lighting.link "Make the Bluetooth connection to a light faster" "V4 Lighting wants to make the Bluetooth connection to a light faster" \
        "$1/../native/light_link.c"
}

# The lights of some graphics cards and memory modules hang on a bus that has other chips too, some of which the computer needs to start. No rule
# opens it to anybody. Root gets a small program that finds the listed ones by itself and takes a color, never an address (native/bus_light.c). It needs
# the kernel's i2c-dev, whose device files are only for root.
allow_bus() {
    mkdir -p "$MOUSE_COUNT" "${BUS_MODULE%/*}"
    allow_program "$BUS" "$BUS_RULE" v4lighting.bus "Set the light of a graphics card or of memory modules" "V4 Lighting wants to set the light of the graphics card or of the memory" \
        "$1/../native/bus_cards.h" "$1/../native/bus_light.c"
    printf '%s\n' "# Installed by V4 Lighting. Remove it with: v4lighting.py --uninstall" i2c-dev > "$BUS_MODULE"
    modprobe i2c-dev || true  # it is loaded with the next start then
}

# The lights of devices whose colors go to a part that also reports keys, or to one without a device file. A rule for the user would let every
# program of his read what he types. This program takes colors only, and can't read keys (native/key_light.c). Its drivers all have the same names
# for their functions, as each is a library of its own in the app, so here each gets its name in front.
allow_keys() {
    parts=$KEY_LIGHT.parts
    rm -rf "$parts"
    mkdir -p "$parts"
    for driver in $(key_drivers "$1/../native/key_light.c"); do
        names=
        for call in open lights place version frame release close; do names="$names -Dhl_$call=${driver}_hl_$call"; done
        # shellcheck disable=SC2086
        cc -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -DHL_KEYS $names \
            -c -o "$parts/$driver.o" "$1/../native/$driver.c" || fail 1 "$driver.c could not be built"
    done
    cc -r -nostdlib -o "$parts/all" "$parts"/*.o || fail 1 "The drivers could not be put together"
    set -- "$1"
    for name in $(key_sources "$1/../native/key_light.c"); do set -- "$@" "$1/../native/$name"; done
    shift
    allow_program "$KEY_LIGHT" "$KEY_LIGHT_RULE" v4lighting.keys "Set the colors of keyboards and other lights" "V4 Lighting wants to set the colors of a light" "$@"
    rm -rf "$parts"
    parts=
}

# The names of the drivers in key_light.c, and the files that it is made of, itself as the last one. setup.py reads them there too.
key_drivers() { sed -n 's/^#define FAMILIES(X) //p' "$1" | sed 's/X(\([a-z0-9_]*\))/\1/g'; }
key_sources() {
    echo hid_light.h hid_keys.h hid_table.h
    for driver in $(key_drivers "$1"); do echo "$driver.c"; done
    echo key_light.c
}

# Builds a program that the person at the computer can start as root without a password. Its source comes last, after the headers. What allow_keys()
# has built before is in $parts.
allow_program() {
    program=$1 rule=$2 action=$3 about=$4 asks=$5
    shift 5
    for source; do :; done
    mkdir -p "${program%/*}" "${rule%/*}"
    cc -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now \
        -o "$program.new" "$source" ${parts:+"$parts/all"} || fail 1 "${source##*/} could not be built"
    chmod 755 "$program.new"
    cat > "$rule.new" <<POLICY
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<!-- Installed by V4 Lighting. It goes away with the uninstall option of v4lighting.py -->
<policyconfig>
  <action id="$action">
    <description>$about</description>
    <message>$asks</message>
    <defaults>
      <allow_any>no</allow_any>
      <allow_inactive>no</allow_inactive>
      <allow_active>yes</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">$program</annotate>
  </action>
</policyconfig>
POLICY
    mv -f "$program.new" "$program"  # the rule comes last: it never allows a program that isn't there
    mv -f "$rule.new" "$rule"
    cat "$@" | sha256sum > "$program.source"  # setup.py sees from it whether this is the newest
}

# The folder with the count stays: it says how often the mouse was written, and which lighting it had at first.
remove_mouse() {
    rm -f "$MOUSE_RULE" "$MOUSE" "$MOUSE.source" "$MOUSE_RULE.new" "$MOUSE.new"
    rmdir "${MOUSE%/*}" 2>/dev/null || true
}

remove_link() {
    rm -f "$LINK_RULE" "$LINK" "$LINK.source" "$LINK_RULE.new" "$LINK.new" "$LINK_COUNT"
    rmdir "${LINK%/*}" 2>/dev/null || true
}

remove_keys() {
    rm -rf "$KEY_LIGHT_RULE" "$KEY_LIGHT" "$KEY_LIGHT.source" "$KEY_LIGHT_RULE.new" "$KEY_LIGHT.new" "$KEY_LIGHT.parts"
    rmdir "${KEY_LIGHT%/*}" 2>/dev/null || true
}

# The counts stay, as with the mouse. i2c-dev stays loaded until the next start: another program may use it.
remove_bus() {
    rm -f "$BUS_RULE" "$BUS" "$BUS.source" "$BUS_RULE.new" "$BUS.new" "$BUS_MODULE"
    rmdir "${BUS%/*}" 2>/dev/null || true
}

# The rule that earlier versions added for OpenRGB. Only if its first line says that it is ours.
remove_openrgb() {
    ! head -n 1 "$OPENRGB_RULES" 2>/dev/null | grep -q '^# Installed by V4 Lighting' || rm -f "$OPENRGB_RULES"
}

# Whether the rules of this system give a device file to the person at the computer. Newer versions of udev also list what once was.
given() {
    udevadm info --query=property --name="$1" 2>/dev/null | sed -n 's/^CURRENT_TAGS=/1&/p; s/^TAGS=/2&/p' | sort | head -n 1 | grep -q ':uaccess:'
}

remove_access() {
    # Without its rule a device stays open until it is unplugged. So all that were given are closed here, whoever is named in their list
    # of access: the group's part limits that too. Then udev goes over them again and opens those for which another program has a rule.
    given=$(for node in /dev/hidraw*; do ! given "$node" || echo "$node"; done)
    rm -f "$RULES" "$QMK_RULES" "$RULES.new" "$QMK_RULES.new"
    remove_openrgb
    for node in $given; do chmod 600 "$node" || true; done  # it may be unplugged just now
    echo "$LEDS" | while read -r _ name file; do
        for light in /sys/class/leds/$name/$file; do [ -z "$file" ] || [ ! -e "$light" ] || chmod go-w "$light"; done
    done
    reload_rules removed
}

# No package is ever removed, and changed settings files are kept.
apt() { apt-get -y --no-remove --no-install-recommends -o Acquire::Retries=3 -o DPkg::Lock::Timeout=120 -o Dpkg::Options::=--force-confold "$@"; }

apt_refresh() {
    # The timeout above does not cover the lock on the package lists.
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
        # Shown even if it worked: without a network it only warns, and that explains the failure after it.
        if problem=$(apt update 2>&1); then echo "$problem" >&2; break; fi
        echo "$problem" >&2
        case $problem in *"get lock"*) sleep 10 ;; *) break ;; esac
    done  # one broken extra repository fails the refresh, but not necessarily the installation
}

install() {
    case $manager in
        apt-get)
            apt install "$@" && return
            apt_refresh
            # A killed installation leaves packages half set up: finish those first.
            [ -z "$(ls /var/lib/dpkg/updates 2>/dev/null)" ] || dpkg --configure -a || true
            apt --fix-broken install "$@" || fail 1 "apt could not install $*" ;;
        dnf) dnf -y --setopt=install_weak_deps=False install "$@" || fail 1 "dnf could not install $*" ;;
        pacman)
            for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
                [ ! -e /var/lib/pacman/db.lck ] || sleep 10
            done
            # Never "pacman -Sy <name>": new packages on an old system can break it. With no package
            # list at all, one full update that includes the new packages is the only correct way.
            # With an old list the user decides about that update, not this program.
            # Tried twice, because it gives up on a slow server but keeps what it has downloaded.
            # Without --needed, because an interrupted installation counts as installed for pacman.
            set -- --noconfirm "$@"
            if ls /var/lib/pacman/sync/*.db >/dev/null 2>&1; then
                pacman -S "$@" || pacman -S "$@" || fail 1 "pacman could not install $names"
            else
                pacman -Syu "$@" || pacman -Syu "$@" || fail 1 "pacman could not update the system and install $names"
            fi ;;
        zypper)
            # These four exit codes are remarks about a finished installation, such as "restart needed".
            zypper --non-interactive install --no-recommends "$@" || case $? in
                102|103|106|107) ;;
                *) fail 1 "zypper could not install $*" ;;
            esac ;;
    esac
}

main() {
    only_check=
    [ "${1-}" != --check ] || { only_check=1; shift; }
    [ $# -gt 0 ] || fail 2 "no job given"
    case "$1 ${2-}" in
        "--rule access") access_rules; exit 0 ;;
        "--rule qmk-access:"*) qmk_rules "${2#*:}"; exit 0 ;;
    esac
    find_manager
    check "$@"
    [ -z "$only_check" ] || { echo "$names"; exit 0; }
    case " $* " in *" qmk-access "*) fail 2 "qmk-access needs the number of the keyboard" ;; esac
    [ "$(id -u)" = 0 ] || fail 2 "setup needs administrator rights"
    own='' parts=''
    trap 'rm -rf "$own" "$RULES.new" "$QMK_RULES.new" "$MOUSE.new" "$MOUSE_RULE.new" "$LINK.new" "$LINK_RULE.new" "$KEY_LIGHT.new" "$KEY_LIGHT_RULE.new" "$KEY_LIGHT.parts" "$BUS.new" "$BUS_RULE.new"' EXIT
    trap 'exit 1' HUP INT TERM  # without this the line above would not count for them
    case " $* " in *" mouse "*|*" link "*|*" keys "*|*" bus "*)  # now, and not after packages were installed: until then others could have changed it
        own=$(mktemp -d /tmp/v4-lighting.XXXXXX)
        mkdir "$own/system" "$own/native"
        cp "$(dirname "$0")/../native/holtek_mouse.h" "$(dirname "$0")/../native/mouse_light.c" "$(dirname "$0")/../native/light_link.c" \
            "$(dirname "$0")/../native/bus_cards.h" "$(dirname "$0")/../native/bus_light.c" "$own/native"
        for name in $(key_sources "$(dirname "$0")/../native/key_light.c"); do cp "$(dirname "$0")/../native/$name" "$own/native"; done ;;
    esac
    cd /
    exec </dev/null  # nothing may stop and wait for an answer
    for job; do
        case $job in
            access) allow_access ;;
            mouse|link|keys|bus)
                names=$(packages "$job"); [ -z "$names" ] || install $names
                "allow_$job" "$own/system" ;;
            remove-mouse) remove_mouse ;;
            remove-link) remove_link ;;
            remove-keys) remove_keys ;;
            remove-bus) remove_bus ;;
            qmk-access:*) allow_qmk_access "${job#*:}" ;;
            remove-openrgb) remove_openrgb; reload_rules removed ;;
            remove-access) remove_access ;;
            qt)
                [ "$manager" != apt-get ] || apt_refresh  # only a fresh list says whether it has PySide6
                names=$(echo $(packages qt)); install $names ;;
            *) names=$(packages "$job"); install $names ;;
        esac
    done
    exit 0
}

main "$@"
