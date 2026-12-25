"""What strips on a serial port do with the bytes they get, written from their firmware and not from a sender.

    strip = Adalight(60)                  # or Awa(60), Skydimo(60), Blinkytape(60): a strip of 60 lights that is running
    strip.feed(data, now)                 # any pieces; now is in seconds. feed(b"", now) only lets time pass
    strip.frames                          # [(time, [(r, g, b), ...]), ...]: every picture that came up on the strip
    strip.wrong                           # a text for each sequence, checksum or count that the firmware could not use
    strip.sent                            # a bytearray with what the firmware sent back; the reader empties it
    strip.waiting                         # True in the middle of a frame: the next bytes are taken for its rest
    strip.restart(now)                    # a reset. For strip.boot seconds bytes are lost, then it sends strip.greeting

No line is copied: numbers and rules come from these sources, named with commit and lines.

ADALIGHT   github.com/adafruit/Adalight b9d88f8, Arduino/LEDstream/LEDstream.pde (LGPL-3)
  bytes      41 64 61 "Ada", count - 1 as high and low byte, high ^ low ^ 0x55, then r g b for each light (lines 60-74, 183-189)
  speed      115200 (116). Boards with USB of their own (Teensy, 32u4) ignore it.
  order      r g b, sent on as it came (219); a strip with another order needs another sketch.
  greeting   "Ada\\n" when it is ready (139), and again after each second without a byte (159-162).
  silence    after 15 s without a byte the whole strip goes dark, again every 15 s (85, 164-170). A still picture must be
             repeated more often. So a strip is handed back by sending nothing more; a black frame makes it dark at once.
             Switching it off takes 0.26 s, in which a board with a real serial port keeps only 64 bytes of what arrives.
  frame      no checksum over the colors and no time limit: a frame that breaks off is filled up with the next one (216-223),
             and what comes out is shown. While a frame pauses, a WS2801 strip takes 0.5 ms without clock for its end (11-12).
  count      not compared with the strip, it does not know its length. Too many: the rest is pushed out at the end.
             Too few: the other lights keep their color. High byte counts too: up to 65536 lights.
  search     needs 6 bytes, drops what it compared INCLUDING the first wrong byte (180, 197-198; the comment there says otherwise).
             So a stray "A" before a frame costs that frame, and "Ad" with any third letter passes for "Ada".
             After a wrong checksum it goes on behind the three letters (193-195).
  start      shows red, green, blue, dark on up to 1000 lights (129-137); not in strip.frames.
  reset      opening the port with DTR resets an Arduino Uno. Its bootloader waits 1 s for a program
             (github.com/arduino/ArduinoCore-avr 11b9130, bootloaders/optiboot/optiboot.c, 290 and 311) and eats what comes;
             a byte that it does not understand ends that after 16 ms (verifySpace, 621-628), and the rest of the frame then
             reaches the sketch as garbage. The pattern takes 12000 bytes at 1 MHz, 0.1 s. Boards with a 32u4 are not reset by DTR,
             but closing the port at 1200 baud starts their bootloader for 8 s (cores/arduino/CDC.cpp 107-128).

AWA   github.com/awawa-dev/HyperSerialESP32 4e851a8, include/main.h, framestate.h, base.h, calibration.h, src/main.cpp (MIT);
      HyperSerialPico d71669a has the same rules for the bytes.
  bytes      "Awa", count - 1 as high and low byte, high ^ low ^ 0x55, r g b for each light, three sums (main.h 113-334).
             The sums (framestate.h 232-237) go over the colors, each modulo 255: a += byte; b += a; c += byte ^ (place & 255).
             The third is sent as aa when it is 41 (139-142), or its "A" would cost the next frame.
  white      "AwA": four bytes for the white light (gain, red, green, blue) follow the colors and are in the sums (266-292).
             Every build reads them, only those for RGBW strips use them, from the next frame on (rgb2rgbw while receiving,
             the new table after the sums, 246-249 and 318-324). "AWa": four bytes r g b w for each light, only in builds
             for RGBW and APA102 (124-140); the others take it for garbage.
  speed      2000000 (platformio.ini, build_flags); own builds have 4000000 (ESP32) or 5000000 (S2). The CP2102 stops at 1000000.
             The Pico has USB of its own, ignores the speed, and reads only while DTR is on (source/main.cpp, tud_cdc_connected).
  order      r g b on the wire; the build swaps for its strip.
  sums wrong the frame is not shown, the picture before it stays (294-308, 333); the search goes on at the next byte.
  count      a new count sets the strip up anew (171-181); more than 4096 is refused. 65536 becomes 0 and then it wants ONE light.
             Its ring buffer has 9040 bytes and no guard (main.h 31, 44-62): from 3010 lights on a frame can overrun itself.
  silence    the last picture stays for ever. Only builds with LED_POWER_PIN cut the power after 5 s (powercontrol.h 46, 80-91).
             Dark is a black frame. There is no effect of its own to go back to.
  half frame waits without limit. The 5 s limit in main.h 91-94 cannot act: a call only comes with new data, and
             updateMainStatistics (71-77) has then just set the start time to now.
  hello      "Awa" or "AwA", 2a a2 15 (instead of the check byte dd): it sends statistics and "Awa driver 11."; with 35 only the
             statistics (184-195). HyperHDR adds "hyperhdr", which is skipped. So the count 10915 can never be used.
  too fast   a frame that waits for the strip (30 us for each light) is dropped when the next one begins (framestate.h 91).
  reset      an ESP32 resets when RTS is on while DTR is off, and starts its flash loader instead of the strip if DTR is on
             and RTS off at the release; both on or both off is safe. It then writes its start messages at 115200 baud.
             boot is not in the firmware: HyperHDR waits 0.1 s and up to 1 s more for the greeting (91d42fc,
             sources/led-drivers/serial/EspTools.h 91-132). The Pico and the S2 are not reset by the lines; the Pico says nothing
             until it is asked. The strip keeps its picture through a reset: nothing is sent to it at the start.

SKYDIMO   NO FIRMWARE IS PUBLIC. What follows was seen from the outside, and sources disagree.
  bytes      41 64 61 00 "Ada" and a zero, count as high and low byte, r g b for each light, no checksum.
             The program of the maker: disassembled in github.com/claudiosv/aurora b6a2d4e, docs/protocol/skydimo-serial-re.md
             (30-34, 125-149), and its log in github.com/wang1ang/skydimo-screen-sync 7d71f30, probe_skydimo.py 193-200
             (SK0L32 with 114 lights: 41 64 61 00 00 72 and 342 bytes).
  count      HERE THEY DISAGREE. The maker's program, HyperHDR (91d42fc, DriverSerialSkydimo.cpp 31-36) and Hyperion (15c47e2)
             send the number of lights. OpenRGB sends the number less one since 6315c79 (a4d6ce2, SkydimoSerialController.cpp
             439-447), "tested" with an SK0L32 by the person who changed it; before that it sent the number.
             This class follows the maker; Skydimo(n, last_index=True) follows OpenRGB. If the maker is right, OpenRGB's way leaves
             the last light behind; if OpenRGB is right, the maker's way would leave a frame waiting for three more bytes.
             HyperHDR and Hyperion always send a high byte of 0 and stop at 255 (HyperHDR) or cut it off (Hyperion):
             both are wrong above 255 lights. The models SK0410 (290) and SK0N02 (1024) need the high byte.
  speed      115200 (aurora 89-109, OpenRGB SkydimoSerialController.h 20, HyperHDR schema-skydimo.json).
  order      r g b in all of them; nobody measured it against the light.
  question   "Moni-A" is answered with the model and, after a comma, a number: "SK0L32,...", line end uncertain
             (OpenRGB 166-268 reads up to 63 bytes until CR or LF). The USB bridge 1A86:7523 (CH340) is in thousands of other things.
  silence    the SK0L32 goes dark "when it does not receive a frame for a short period"; OpenRGB and the maker repeat after 1.5 s
             (RGBController_SkydimoSerial.cpp 163-187). The real limit is unknown. Here it is just above 1.5 s: the strictest guess.
  reset      wang1ang switches DTR and RTS off and on, waits 0.8 s, and reads the same line without asking (probe_skydimo.py 86-92,
             165-190, 448-452). HyperHDR waits 0.25 s after opening. Whether bytes are lost is not known.
  hand back  a black frame, or silence; an effect of its own is not known.
  A SECOND DEVICE with the same name and bridge ("Rainbow Music", github.com/GOG1071/skydimo-linux 76baa67, src/skydimo/device.py
  1-47) runs at 1000000, wants "r" and "m" first, and a frame like AWA with the letters "Tnh". It is not simulated here.

BLINKYTAPE   Blinkinlabs' own files Production.ino (the sketch on every new one), SerialLoop.cpp and BlinkyTape.h, and their sender
      blinkytape.py; OpenRGB a4d6ce2, BlinkyTapeController.cpp 42 and 62-104, its Detect 20-21: USB 1d50:605e.
  bytes      r g b for each light, each 0 to 254, then one ff: show. No start, no count, no checksum. Both senders turn ff into fe.
  speed      both senders open the port with 115200, the sketch with 57600. Its 32u4 has USB of its own and ignores it.
             1200 starts its bootloader (resetToBootloader).
  order      r g b on the wire; the sketch swaps for its strip.
  count      a color past the 512th is dropped (MAX_LEDS). The sketch drives 64 lights until a picture has more (SerialLoop.cpp 22-24).
             Too few: the other lights keep their color. A light with one or two bytes before the ff is dropped.
  first      its place is not set to 0 before the first ff (SerialLoop.cpp 10): the first picture after a start may begin at any light.
             A lone ff before it heals that: blinkytape.py sends one when it opens the port ("Flush any incomplete data"), OpenRGB does
             not. Here the place is 0; Blinkytape(n, first=5) begins at light 5.
  garbage    is taken for colors until the next ff.
  silence    the last picture stays for ever. With the first byte the sketch leaves its own pattern and never comes back without a reset,
             so a strip is handed back with a black frame. Nothing that comes over the port is stored.
  brightness the colors are dimmed to at most 93 of 255, by the button only; not in strip.frames.
  size       more than 383 bytes at once hang it under OS X, says blinkytape.py, which writes 300 at a time; elsewhere untested.
  reset      not by DTR (see ADALIGHT, 32u4). It says nothing. How long it takes to start is not known; here 0 s.

What HyperHDR (91d42fc) and the original receivers do NOT agree on, besides Skydimo's count: its Adalight driver starts with
2000000 baud (schema-adalight.json 18-22), the sketch has 115200; its "LightBerry APA102" mode sends the count itself instead
of count - 1 and four bytes for each light (DriverSerialAdalight.cpp 92-121),
which the original sketch does not know. For AWA both sides are the same.
"""
BLACK = (0, 0, 0)
BAUD = {"adalight": 115200, "awa": 2000000, "skydimo": 115200, "blinkytape": 115200}


class Strip:
    greeting, boot = b"", 0.

    def __init__(self, lights):
        self.lights, self.shown = lights, [BLACK] * lights
        self.frames, self.wrong, self.sent = [], [], bytearray()
        self.ready, self.last, self.garbage = None, None, b""
        self.start()

    def restart(self, now):
        self.ready = now + self.boot
        self.garbage = b""
        self.start()

    def feed(self, data, now):
        if self.ready is not None:
            if now < self.ready:
                if data:
                    self.fault(f"{len(data)} bytes lost while the board starts")
                return
            self.sent += self.greeting
            self.last, self.ready = self.ready, None
        if self.last is None:
            self.last = now
        self.idle(now)
        for byte in data:
            self.byte(byte, now)
        if data:
            self.last = now

    def idle(self, now):
        pass

    def fault(self, text):
        self.garbage = b""
        self.wrong.append(text)

    def skip(self, data):
        """Bytes that no frame begins with. What comes in one piece is one entry."""
        if not self.garbage:
            self.wrong.append("")
        self.garbage += data
        self.wrong[-1] = f"not understood: {self.garbage[:32].hex(' ')}{' ...' if len(self.garbage) > 32 else ''}"

    def fits(self, count):
        if count != self.lights:
            self.fault(f"count {count} for a strip of {self.lights} lights")

    def show(self, colors, now):
        """What the strip got replaces its first lights; the others keep their color, too many run out at the end."""
        self.shown = (colors + self.shown[len(colors):])[:self.lights]
        self.frames.append((now, self.shown))

    def dark_after(self, seconds, now):
        if now - self.last > seconds and any(any(color) for color in self.shown):
            self.show([BLACK] * self.lights, self.last + seconds)


def triples(data):
    return list(zip(data[::3], data[1::3], data[2::3]))


class Adalight(Strip):
    greeting, boot = b"Ada\n", 1.1  # the bootloader of an Uno, and the pattern

    def start(self):
        self.buffer, self.missing, self.colors, self.told = bytearray(), 0, bytearray(), None
        if self.ready is not None:
            self.shown = [BLACK] * self.lights  # the end of the pattern

    @property
    def waiting(self):
        return bool(self.missing or self.buffer)

    def idle(self, now):
        self.told = max(self.told or 0, self.last)
        while now - self.told > 1:
            self.told += 1
            self.sent += self.greeting
        self.dark_after(15, now)

    def byte(self, byte, now):
        if self.missing:
            self.colors.append(byte)
            self.missing -= 1
            if not self.missing:
                self.show(triples(self.colors), now)
            return
        self.buffer.append(byte)
        while len(self.buffer) >= 6 and not self.missing:
            compared = next((i + 1 for i in range(3) if self.buffer[i] != b"Ada"[i]), 3)
            high, low, check = self.buffer[3:6]
            if compared < 3:
                self.skip(bytes(self.buffer[:compared]))
                del self.buffer[:compared]
            elif check != high ^ low ^ 0x55:
                self.fault(f"wrong check byte in {self.buffer.hex(' ')}")
                del self.buffer[:3]
            else:
                if self.buffer[2] != ord("a"):
                    self.fault(f"accepted by accident: {self.buffer.hex(' ')}")
                self.garbage = b""
                self.missing, self.colors = 3 * (256 * high + low + 1), bytearray()
                self.fits(256 * high + low + 1)
                self.buffer.clear()


class Awa(Strip):
    """white: None for a build for RGB strips, "cold" or "neutral" for RGBW. Then a light is (r, g, b, w) as it is driven."""
    boot = 1.1  # an upper limit, see above

    def __init__(self, lights, white=None):
        self.white = {None: None, "cold": (255, 160, 160, 160), "neutral": (255, 176, 176, 112)}[white]
        super().__init__(lights)
        self.greeting = b"\r\nWelcome!\r\nAwa driver 11.\r\n" + (
            b"NeoPixelBus ws281x type (GRB).\r\n" if not white else b"NeoPixelBus SK6812 %s GRBW. \r\n" % white.encode()
            + b"RGBW => Gain: %d/255, red: %d, green: %d, blue: %d\r\n" % self.white)
        if white:
            self.shown = [(0, 0, 0, 0)] * lights

    def start(self):
        self.head, self.body, self.farewell = b"", None, b""

    @property
    def waiting(self):
        return bool(self.head)

    def drop(self, text):
        self.fault(text)
        self.head, self.body = b"", None

    def byte(self, byte, now):
        if self.body is not None:
            return self.payload(byte, now)
        head = self.head + bytes([byte])
        if len(head) <= 3:
            if any(good.startswith(head) for good in (b"Awa", b"AwA") + ((b"AWa",) if self.white else ())):
                self.head = head
            elif not self.head and self.farewell[:1] == head:
                self.farewell = self.farewell[1:]
            else:
                self.skip(head)
                self.head = b""
            return
        self.head = head
        if len(head) < 6:
            return
        high, low, check = head[3:]
        count = (256 * high + low + 1) & 0xffff  # 16 bits
        if check == high ^ low ^ 0x55:
            if count > 4096:
                return self.drop(f"count {count} is more than 4096")
            self.garbage = b""
            self.fits(count)
            self.each = 4 if head[1:2] == b"W" else 3
            self.colors = max(count, 1) * self.each  # it compares after the first light, so a count of 0 takes one
            self.body, self.size = bytearray(), self.colors + (4 if head[2:3] == b"A" else 0)
        elif (high, low) == (0x2a, 0xa2) and check in (0x15, 0x35):
            self.sent += b"HyperHDR frames: 0 (FPS), receiv.: 0, good: 0, incompl.: 0, mem1: 0, mem2: 0, heap: 0\r\n"
            self.sent += b"\r\nWelcome!\r\nAwa driver 11.\r\n" if check == 0x15 else b""
            self.head, self.farewell, self.garbage = b"", b"hyperhdr", b""
        else:
            self.drop(f"wrong check byte in {head.hex(' ')}")

    def payload(self, byte, now):
        if len(self.body) < self.size:
            self.body.append(byte)
            if len(self.body) == self.size:
                a = b = c = 0
                for place, value in enumerate(self.body):
                    a = (a + value) % 255
                    b = (b + a) % 255
                    c = (c + (value ^ place & 255)) % 255
                self.sums = [a, b, 0xaa if c == 0x41 else c]
            return
        if byte != self.sums.pop(0):
            return self.drop(f"wrong sum {3 - len(self.sums)} of 3 in a frame of {self.size} bytes")
        if not self.sums:
            colors = self.body[:self.colors]
            if self.each == 4:
                lights = list(zip(colors[::4], colors[1::4], colors[2::4], colors[3::4]))
            else:
                lights = [self.split(light) for light in triples(colors)] if self.white else triples(colors)
            self.show(lights, now)
            if self.white and self.size > self.colors:
                self.white = tuple(self.body[self.colors:])
            self.head, self.body = b"", None

    def split(self, color):
        """The part of the color that the white light takes over (calibration.h 65-81, framestate.h 259-268)."""
        gain, *parts = self.white
        table = lambda part, value: (part * value + 127) // 255
        white = min(map(table, parts, color))
        return (*(value - table(part, white) for part, value in zip(parts, color)), table(gain, white))


class Skydimo(Strip):
    boot = .8  # a guess, see above
    quiet = 1.6  # also a guess: OpenRGB repeats a picture after 1.5 s

    def __init__(self, lights, last_index=False, model=b"SK0L32"):
        self.more, self.greeting = int(last_index), model + b",\1\2\3\r\n"
        super().__init__(lights)

    def start(self):
        self.head, self.missing, self.colors = b"", 0, bytearray()

    @property
    def waiting(self):
        return bool(self.missing or self.head)

    def idle(self, now):
        self.dark_after(self.quiet, now)

    def byte(self, byte, now):
        if self.missing:
            self.colors.append(byte)
            self.missing -= 1
            if not self.missing:
                self.show(triples(self.colors), now)
            return
        self.head += bytes([byte])
        while self.head and not any(good.startswith(self.head[:len(good)]) for good in (b"Ada\0", b"Moni-A")):
            self.skip(self.head[:1])  # how the real one searches is not known
            self.head = self.head[1:]
        if self.head == b"Moni-A":
            self.sent += self.greeting
            self.head = self.garbage = b""
        elif len(self.head) == 6:
            count = 256 * self.head[4] + self.head[5] + self.more
            self.head = self.garbage = b""
            self.fits(count)
            self.missing, self.colors = 3 * count, bytearray()


class Blinkytape(Strip):
    def __init__(self, lights, first=0):
        self.first = first
        super().__init__(lights)

    def start(self):
        self.place, self.light, self.colors = self.first, bytearray(), self.shown + [BLACK] * (512 - self.lights)

    @property
    def waiting(self):
        return bool(self.light or self.place)

    def byte(self, byte, now):
        if byte == 255:
            if self.light:
                self.fault(f"{len(self.light)} bytes too many before the ff")
            if self.place:  # a lone ff shows the same again
                self.fits(self.place)
            self.show(self.colors[:], now)
            self.place, self.light = 0, bytearray()
            return
        self.light.append(byte)
        if len(self.light) == 3:
            if self.place >= 512:
                self.fault("more than 512 lights")
            else:
                self.colors[self.place] = tuple(self.light)
                self.place += 1
            self.light = bytearray()


# Worked out by hand from the checks above.
#
# Adalight, one light ff 80 01: "Ada" 41 64 61; count - 1 = 0: 00 00; 00 ^ 00 ^ 55 = 55; the color as it is.
#   two lights: 00 01, check 54. 257 lights: 256 = 01 00, check 54. 300 lights: 299 = 01 2b, 01 ^ 2b = 2a, ^ 55 = 7f.
#
# AWA, one light ff 80 01: "Awa" 41 77 61 and the same count and check, then
#   a: ff = 255 = 0; + 80 = 128; + 01 = 129 = 81
#   b: 0; 0 + 128 = 128; 128 + 129 = 257 = 2 = 02
#   c: ff ^ 0 = 255 = 0; + (80 ^ 1 = 81 = 129) = 129; + (01 ^ 2 = 03) = 132 = 84
# One light 10 14 1e has c = 10 + (14 ^ 1 = 15) + (1e ^ 2 = 1c) = 16 + 21 + 28 = 65 = 41, so aa is sent; a = 16 + 20 + 30 = 66 = 42;
#   b = 16 + 36 + 66 = 118 = 76.
# Two lights 1 2 3, 250 0 7: a = 1 3 6 256=1 1 8; b = 1 4 10 11 12 20; c = 1, + 2^1=3: 4, + 3^2=1: 5, + 250^3=249: 254,
#   + 0^4=4: 258=3, + 7^5=2: 5. So 08 14 05.
# 257 lights 1 2 3, 771 bytes: a = 257 * 6 = 1542 = 6 * 255 + 12: 0c.
#   b counts each byte as often as bytes are left: light t gives 771-3t + 2(770-3t) + 3(769-3t) = 4618 - 18t; over 257 lights
#   257 * 4618 - 18 * 32896 = 1186826 - 592128 = 594698 = 2332 * 255 + 38: 26.
#   c: in 768 bytes each of 1, 2, 3 meets each place 0..255 once, and 0+...+255 = 32640 = 128 * 255 = 0; left are places 0, 1, 2:
#   1^0 + 2^1 + 3^2 = 1 + 3 + 1 = 5: 05.
#
# Skydimo: 41 64 61 00 and the count itself: 1 = 00 01; 290 = 01 22 (this one is also written in aurora's notes, line 195);
#   256 = 01 00. "skydimo last index" is OpenRGB's way: 0 = 00 00, 255 = 00 ff.
#
# Blinkytape: the colors, ff as fe, then ff. 512 lights are the most.
SHORT, TWO, MANY = [(255, 128, 1)], [(1, 2, 3), (250, 0, 7)], [(1, 2, 3)] * 257
VECTORS = {
    "adalight": [(SHORT, bytes.fromhex("416461 000055 ff8001")),
                 (TWO, bytes.fromhex("416461 000154 010203 fa0007")),
                 (MANY, bytes.fromhex("416461 010054" + "010203" * 257)),
                 ([(9, 8, 7)] * 299 + SHORT, bytes.fromhex("416461 012b7f" + "090807" * 299 + "ff8001"))],
    "awa": [(SHORT, bytes.fromhex("417761 000055 ff8001 810284")),
            ([(16, 20, 30)], bytes.fromhex("417761 000055 10141e 4276aa")),
            (TWO, bytes.fromhex("417761 000154 010203 fa0007 081405")),
            (MANY, bytes.fromhex("417761 010054" + "010203" * 257 + "0c2605"))],
    "skydimo": [(SHORT, bytes.fromhex("41646100 0001 ff8001")),
                (TWO, bytes.fromhex("41646100 0002 010203 fa0007")),
                ([(9, 8, 7)] * 289 + SHORT, bytes.fromhex("41646100 0122" + "090807" * 289 + "ff8001"))],
    "skydimo last index": [(SHORT, bytes.fromhex("41646100 0000 ff8001")),
                           (TWO, bytes.fromhex("41646100 0001 010203 fa0007")),
                           ([(9, 8, 7)] * 255 + SHORT, bytes.fromhex("41646100 00ff" + "090807" * 255 + "ff8001"))],
    "blinkytape": [(SHORT, bytes.fromhex("fe8001 ff")),
                   (TWO, bytes.fromhex("010203 fa0007 ff")),
                   (MANY, bytes.fromhex("010203" * 257 + "ff")),
                   ([(9, 8, 7)] * 511 + SHORT, bytes.fromhex("090807" * 511 + "fe8001 ff"))],
}
MAKE = {"adalight": Adalight, "awa": Awa, "skydimo": Skydimo, "skydimo last index": lambda lights: Skydimo(lights, True),
        "blinkytape": Blinkytape}


if __name__ == "__main__":
    for name, vectors in VECTORS.items():
        for colors, data in vectors:
            if name == "blinkytape":  # it has no 255
                colors = [tuple(min(part, 254) for part in color) for color in colors]
            for size in (1, 7, len(data)):  # twice in a row, whole and in pieces
                strip = MAKE[name](len(colors))
                for start in range(0, 2 * len(data), size):
                    strip.feed((data * 2)[start:start + size], start / 1e6)
                assert [frame for _, frame in strip.frames] == [colors] * 2 and not strip.wrong and not strip.waiting, (name, strip.wrong)
        if name == "blinkytape":  # it has no start to look for, see below
            continue
        # Garbage without the first letter costs nothing, and one bad check byte costs one frame.
        colors, good = vectors[0]
        broken = good[:3] + bytes([1]) + good[4:]
        strip = MAKE[name](1)
        strip.feed(b"\r\n\0xyz" + good, 0)
        assert len(strip.frames) == 1 and strip.wrong == ["not understood: 0d 0a 00 78 79 7a"], (name, strip.wrong)
        strip.feed(broken + good * 3, 0)
        assert strip.shown == colors and len(strip.wrong) > 1, name

    one, two = VECTORS["adalight"][0][1], VECTORS["adalight"][1][1]
    strip = Adalight(2)
    strip.feed(b"A" + one, 0)
    assert not strip.frames  # the stray letter cost the frame
    strip = Adalight(2)
    strip.feed(two, 0)
    strip.feed(one, 1)
    assert strip.frames[1] == (1, [(255, 128, 1), (250, 0, 7)]) and strip.wrong == ["count 1 for a strip of 2 lights"]
    strip.feed(b"", 15.9)
    assert len(strip.frames) == 2 and strip.sent == b"Ada\n" * 14
    strip.feed(two[:8], 16.1)
    assert strip.frames[2] == (16, [BLACK] * 2) and strip.waiting
    strip.feed(two, 17)  # the half frame before it swallows the first bytes: wrong colors, as on the real one
    assert strip.frames[3] == (17, [(1, 2, 0x41), (0x64, 0x61, 0)])
    strip.restart(20)
    strip.feed(two, 20.5)
    strip.feed(two, 21.2)
    assert len(strip.frames) == 5 and strip.wrong[-1] == "12 bytes lost while the board starts" and strip.sent.endswith(b"Ada\nAda\n")
    strip.feed(b"Adx\0\1\x54" + two[6:], 21.3)
    assert len(strip.frames) == 6 and "accident" in strip.wrong[-1]

    one, two = VECTORS["awa"][0][1], VECTORS["awa"][2][1]
    strip = Awa(2)
    strip.feed(two, 0)
    strip.feed(two[:-1] + b"\6" + two[:8] + b"\0" + two[9:] + two, 1)
    assert len(strip.frames) == 2 and [text[:9] for text in strip.wrong] == ["wrong sum", "wrong sum", "not under"], strip.wrong
    strip.feed(b"", 1000)
    assert strip.shown == TWO and len(strip.frames) == 2  # it keeps the picture
    strip.restart(1000)
    strip.feed(two, 1001)
    assert len(strip.frames) == 2 and not strip.sent and strip.shown == TWO  # lost, but the light stays
    strip.feed(two, 1001.2)
    assert len(strip.frames) == 3 and strip.sent == strip.greeting
    before = len(strip.wrong)
    strip.feed(bytes.fromhex("417741 2aa215") + b"hyperhdr", 1002)
    assert b"Awa driver 11." in strip.sent and len(strip.wrong) == before
    strip.feed(b"Awa\x10\0\x45", 1003)
    strip.feed(b"Awa\xff\xff\x55" + one[6:], 1003)
    assert strip.wrong[-2:] == ["count 4097 is more than 4096", "count 0 for a strip of 2 lights"]
    # With white (20, 160, 160, 160), one light 200 100 50: sums over seven bytes. The new values count from the next frame on.
    # Cold: 160 * 200 / 255 = 125, 63, 31: white 31 takes 160 * 31 / 255 = 19 of each: 181 81 31 and 31. Then the gain is 20: 2.
    frame = bytes.fromhex("417741 000055 c86432 14a0a0a0")  # a: 200 300=45 95 115 275=20 180 340=85 -> 55
    # b: 200 245 340=85 200 220 400=145 230 -> e6; c: 200, 100^1=101: 46, 50^2=48: 94, 20^3=23: 117, 160^4=164: 26, 160^5=165: 191,
    # 160^6=166: 357=102 -> 66
    frame += bytes.fromhex("55e666")
    strip = Awa(1, "cold")
    strip.feed(frame * 2, 0)
    assert [colors for _, colors in strip.frames] == [[(181, 81, 31, 31)], [(181, 81, 31, 2)]] and not strip.wrong, (strip.frames, strip.wrong)
    strip = Awa(1)
    strip.feed(frame, 0)
    assert strip.shown == [(200, 100, 50)]  # a build for RGB reads the four bytes and ignores them

    strip = Skydimo(1)
    strip.feed(b"Moni-A", 0)
    assert strip.sent.startswith(b"SK0L32") and not strip.wrong
    strip.feed(VECTORS["skydimo"][0][1], 1)
    strip.feed(b"", 2.5)
    assert len(strip.frames) == 1
    strip.feed(b"", 2.7)
    assert strip.shown == [BLACK]

    strip = Blinkytape(2)
    strip.feed(bytes.fromhex("010203 040506 ff 070809 ff 0a"), 0)  # too few: the second light stays; a byte too many: dropped
    assert strip.frames == [(0, [(1, 2, 3), (4, 5, 6)]), (0, [(7, 8, 9), (4, 5, 6)])]
    assert strip.waiting
    strip.feed(bytes.fromhex("ff ff"), 1000)
    assert strip.shown == [(7, 8, 9), (4, 5, 6)] and len(strip.frames) == 4 and not strip.waiting and not strip.sent
    assert strip.wrong == ["count 1 for a strip of 2 lights", "1 bytes too many before the ff"]
    strip.feed(bytes.fromhex("010203" * 513 + "ff"), 1001)
    assert strip.wrong[2:] == ["more than 512 lights", "count 512 for a strip of 2 lights"] and strip.shown == [(1, 2, 3)] * 2
    strip = Blinkytape(2, first=1)
    strip.feed(VECTORS["blinkytape"][1][1], 0)
    assert strip.shown == [BLACK, (1, 2, 3)]  # the first picture is one light too far
    strip = Blinkytape(2, first=1)
    strip.feed(b"\xff" + VECTORS["blinkytape"][1][1], 0)
    assert strip.shown == TWO  # not after a lone ff
    print("serial_strips.py: all as worked out by hand")
