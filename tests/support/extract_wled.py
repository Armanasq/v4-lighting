"""Copies whole functions out of WLED's source for wled_receiver.cpp:  extract_wled.py SOURCE_FOLDER OUTPUT_FOLDER"""
import re
import sys
from pathlib import Path

source, output = map(Path, sys.argv[1:])


def body(text, start):
    """From `start` to the closing brace at the beginning of a line."""
    begin = text.index(start)
    return text[begin:text.index("\n}", begin) + 2]


udp, e131, parser, header = ((source / name).read_text() for name in ("udp.cpp", "e131.cpp", "ESPAsyncE131.cpp", "ESPAsyncE131.h"))
functions = [body(e131, "void handleDDPPacket("), body(e131, "void handleE131Packet("),
             *re.findall(r"const byte ESPAsyncE131::.*?;", parser),
             body(parser, "ESPAsyncE131::ESPAsyncE131("), body(parser, "void ESPAsyncE131::parsePacket("),
             *(body(udp, start) for start in ("void realtimeLock(", "void exitRealtime(", "void setRealtimePixel(", "void handleNotifications("))]
(output / "extracted.inc").write_text("\n\n".join(functions).replace("private:", "public:"))
start = header.index("// E1.31 Packet Structure")
end = header.rindex("#endif")
(output / "extracted_header.inc").write_text(
    "\n".join(re.findall(r"^#define (?:P_|ARTNET_OPCODE_OPPOLL).*$", header, re.M)) + "\n" + header[start:end].replace("private:", "public:"))
