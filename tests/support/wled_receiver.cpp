// WLED's own real-time code as a program, to receive what V4 Lighting sends.
//
// extracted.inc holds functions copied unchanged from WLED's source (see extract_wled.py):
// handleNotifications, realtimeLock, exitRealtime and setRealtimePixel from udp.cpp, handleDDPPacket and
// handleE131Packet from e131.cpp, and the packet check from ESPAsyncE131.cpp. Only the hardware is replaced here.
// It prints one line per event: "show MODE HEX" when the LEDs change, "normal" when real-time mode ends.
#include <arpa/inet.h>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <functional>
#include <map>
#include <poll.h>
#include <string>
#include <sys/socket.h>
#include <unistd.h>
#include <vector>

typedef uint8_t byte;
#define F(x) x
#define PSTR(x) x
#define DEBUG_PRINTLN(x)
#define DEBUG_PRINTF_P(...)
#define WLED_GLOBAL
#define UDP_IN_MAXSIZE 1472
#define WLED_MAX_NODES 24
#define BLACK 0u
#define RGBW32(r, g, b, w) (uint32_t((w) << 24 | (r) << 16 | (g) << 8 | (b)))
#define E131_MAX_UNIVERSE_COUNT 9
#define E131_DEFAULT_PORT 5568
#define ARTNET_DEFAULT_PORT 6454
#define DDP_DEFAULT_PORT 4048
#define ARTNET_OPCODE_OPDMX 0x5000
#define DDP_PUSH_FLAG 0x01
#define DDP_TIMECODE_FLAG 0x10
#define MAX_3_CH_LEDS_PER_UNIVERSE 170
#define MAX_4_CH_LEDS_PER_UNIVERSE 128
#define MAX_CHANNELS_PER_UNIVERSE 512
#define CALL_MODE_WS_SEND 7
enum { REALTIME_MODE_INACTIVE, REALTIME_MODE_GENERIC, REALTIME_MODE_UDP, REALTIME_MODE_HYPERION, REALTIME_MODE_E131,
       REALTIME_MODE_ADALIGHT, REALTIME_MODE_ARTNET, REALTIME_MODE_TPM2NET, REALTIME_MODE_DDP };
enum { REALTIME_OVERRIDE_NONE, REALTIME_OVERRIDE_ONCE, REALTIME_OVERRIDE_ALWAYS };
enum { DMX_MODE_DISABLED, DMX_MODE_SINGLE_RGB, DMX_MODE_SINGLE_DRGB, DMX_MODE_EFFECT, DMX_MODE_MULTIPLE_RGB,
       DMX_MODE_MULTIPLE_DRGB, DMX_MODE_MULTIPLE_RGBW, DMX_MODE_EFFECT_W, DMX_MODE_EFFECT_SEGMENT, DMX_MODE_EFFECT_SEGMENT_W, DMX_MODE_PRESET };
enum { SEG_OPTION_REVERSED, SEG_OPTION_MIRROR, SEG_OPTION_REVERSED_Y, SEG_OPTION_MIRROR_Y, SEG_OPTION_TRANSPOSED };

unsigned long millis() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1000ul + t.tv_nsec / 1000000;
}

struct IPAddress {
  uint8_t b[4] = {0, 0, 0, 0};
  IPAddress() {}
  IPAddress(uint32_t v) { memcpy(b, &v, 4); }
  uint8_t &operator[](int i) { return b[i]; }
  bool operator==(const IPAddress &o) const { return !memcmp(b, o.b, 4); }
};
struct String : std::string {
  String(const char *s = "") : std::string(s) {}
  void trim() {}
};
struct Node { uint8_t ip[4], age, nodeType; uint32_t build; String nodeName; };
typedef std::map<uint8_t, Node> NodesMap;
NodesMap Nodes;
struct Networks { IPAddress localIP() { return 0u; } } Network;

struct Segment {
  int start = 0, stop = 0, mode = 0, speed = 0, intensity = 0, palette = 0, map1D2D = 0, opacity = 255;
  bool reverse = 0, mirror = 0, reverse_y = 0, mirror_y = 0, transpose = 0, freeze = 0;
  uint32_t colors[3] = {0, 0, 0};
  void setMode(int) {} void setPalette(int) {} void setOption(int, bool) {} void setColor(int, uint32_t) {}
  void setOpacity(int) {} void setPixelColor(int, int, int, int, int) {}
  unsigned length() { return stop; }
};

const char *names[] = {"normal", "generic", "udp", "hyperion", "e131", "adalight", "artnet", "tpm2", "ddp"};
extern byte realtimeMode;

struct Strip {
  std::vector<uint32_t> leds;
  Segment segment;
  unsigned long shown = 0;
  unsigned getLengthTotal() { return leds.size(); }
  unsigned getSegmentsNum() { return 1; }
  unsigned getModeCount() { return 200; }
  unsigned getLastShow() { return shown; }
  Segment &getMainSegment() { return segment; }
  Segment &getSegment(int) { return segment; }
  void setBrightness(int, bool = false) {}
  void setPixelColor(unsigned i, uint32_t c) { leds[i] = c; }
  void setPixelColor(unsigned i, byte r, byte g, byte b, byte w) { leds[i] = RGBW32(r, g, b, w); }
  void show() {
    shown = millis();
    if (!realtimeMode) { puts("normal"); return; }
    std::string line = std::string("show ") + names[realtimeMode] + " ";
    char hex[8];
    for (uint32_t c : leds) { snprintf(hex, sizeof hex, "%06x", c & 0xFFFFFF); line += hex; }
    puts(line.c_str());
  }
} strip;

struct WiFiUDP {
  int fd = -1;
  sockaddr_in from{};
  std::vector<uint8_t> data = std::vector<uint8_t>(9000);
  size_t size = 0;
  void begin(int port) {
    fd = socket(AF_INET, SOCK_DGRAM | SOCK_NONBLOCK, 0);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_port = htons(port);
    if (bind(fd, (sockaddr *)&a, sizeof a)) { perror("bind"); exit(1); }
  }
  size_t parsePacket() {
    socklen_t n = sizeof from;
    ssize_t got = fd < 0 ? 0 : recvfrom(fd, data.data(), data.size(), 0, (sockaddr *)&from, &n);
    return size = got > 0 ? got : 0;
  }
  IPAddress remoteIP() { return from.sin_addr.s_addr; }
  int read(uint8_t *to, size_t n) { n = std::min(n, size); memcpy(to, data.data(), n); return n; }
};
struct AsyncUDPPacket {
  WiFiUDP &udp;
  int port;
  uint8_t *data() { return udp.data.data(); }
  int localPort() { return port; }
  IPAddress remoteIP() { return udp.remoteIP(); }
};
struct AsyncUDP {};

struct DeserializationError { operator bool() { return true; } };
struct JsonObject { bool isNull() { return true; } };
struct Document { template <class T> T as() { return T(); } } document, *pDoc = &document;
DeserializationError deserializeJson(Document &, uint8_t *) { return {}; }
void deserializeState(JsonObject) {}
bool requestJSONBufferLock(int) { return true; }
void releaseJSONBufferLock() {}
void handleSet(void *, String) {}
void updateInterfaces(int) {}
void notify(byte, bool = false) {}
void parseNotifyPacket(uint8_t *) {}
void sendTPM2Ack() {}
byte gamma8(byte v) { return v; }
int scaledBri(int v) { return v; }

// WLED's defaults, except DMXMode, which its user sets, and the length of the strip.
WiFiUDP notifierUdp, notifier2Udp, rgbUdp;
bool udpConnected = true, udp2Connected = false, udpRgbConnected = false, e131NewData = false, receiveDirect = true,
     receiveGroups = true, nodeListEnabled = true, useMainSegmentOnly = false, arlsForceMaxBri = false,
     arlsDisableGammaCorrection = true, gammaCorrectCol = true, e131SkipOutOfSequence = false;
byte notificationCount = 0, udpNumRetries = 0, notificationSentCallMode = 0, realtimeMode = 0, realtimeOverride = 0, bri = 128,
     briT = 128, briLast = 128, e131Priority = 0, DMXMode = DMX_MODE_MULTIPLE_RGB, e131LastSequenceNumber[E131_MAX_UNIVERSE_COUNT],
     tpmPacketCount = 0;
uint16_t e131Universe = 1, DMXAddress = 1, DMXSegmentSpacing = 0, tpmPayloadFrameSize = 0, realtimeTimeoutMs = 2500;
int arlsOffset = 0;
unsigned long notificationSentTime = 0, realtimeTimeout = 0;
IPAddress realtimeIP;

byte currentPreset = 0, currentPlaylist = 0, presetCycCurr = 0;
#define CALL_MODE_NOTIFICATION 6
void applyPreset(int, int = 0) {}
void stateUpdated(int) {}
void realtimeLock(uint32_t timeoutMs, byte md);
void setRealtimePixel(uint16_t i, byte r, byte g, byte b, byte w);
void exitRealtime();
#include "extracted_header.inc"
E131Priority highPriority(3);
void handleArtnetPollReply(IPAddress) {}
#include "extracted.inc"

int main(int count, char **arguments) {
  strip.leds.resize(count > 1 ? atoi(arguments[1]) : 30);
  strip.segment.stop = strip.leds.size();
  if (count > 2) e131Universe = atoi(arguments[2]);
  if (count > 3) receiveDirect = atoi(arguments[3]);  // "Receive UDP realtime" in the Sync settings
  setvbuf(stdout, nullptr, _IOLBF, 1 << 20);
  notifierUdp.begin(21324);
  WiFiUDP others[3];
  int ports[3] = {E131_DEFAULT_PORT, ARTNET_DEFAULT_PORT, DDP_DEFAULT_PORT};
  for (int i = 0; i < 3; i++) others[i].begin(ports[i]);
  ESPAsyncE131 e131(handleE131Packet);
  puts("ready");
  while (true) {
    pollfd all[] = {{notifierUdp.fd, POLLIN, 0}, {others[0].fd, POLLIN, 0}, {others[1].fd, POLLIN, 0}, {others[2].fd, POLLIN, 0}};
    poll(all, 4, 2);
    for (int i = 0; i < 3; i++)
      while (others[i].parsePacket()) e131.parsePacket(AsyncUDPPacket{others[i], ports[i]});
    handleNotifications();
  }
}
