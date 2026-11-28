// beerctl rig: sniff and drive the old MCU's socket (U1) from a Nano on a
// breadboard, before anything gets soldered. See docs/build-guide.md.
//
// Serial monitor: 115200 baud, line ending "Newline". Type ? for help.
//
// Stage A (sniff): the original chip is still running the fridge. Every Nano
// pin is an input and this sketch reports what each socket pin is doing.
// Stage B (drive): the original chip is OUT. Type "arm", then set socket pins
// high / low by hand to confirm what each one controls.
//
// Harness (socket pin -> Nano pin). The Nano runs from USB; only GND is shared.
//   socket 24 (GND) -> Nano GND        socket 5 (5V) -> NOT CONNECTED on the rig
//   fixed leads:  6->D6   7->D7   8->D8   9->D9  10->D10  11->D11  12->D12
//                 (socket pins 6-12 go to the D pin with the same number)
//                13->A0  14->A1  16->A2  17->A3  18->A4  19->A5  15->A6  20->A7
//   bank 1:       1->D2   2->D3   3->D4   4->D5
//   bank 2:      25->D2  26->D3  27->D4  28->D5  (move those four leads)
// D13 is left free on purpose: its on-board LED loads whatever it listens to.
// A6 and A7 are analog-only on a Nano, so 15 and 20 can be read but not driven.

struct Ch { uint8_t pin, sock1, sock2; };
const Ch CH[] = {
  {2, 1, 25},  {3, 2, 26},  {4, 3, 27},  {5, 4, 28},
  {6, 6, 6},   {7, 7, 7},   {8, 8, 8},   {9, 9, 9},
  {10, 10, 10}, {11, 11, 11}, {12, 12, 12},
  {A0, 13, 13}, {A1, 14, 14}, {A6, 15, 15},
  {A2, 16, 16}, {A3, 17, 17}, {A4, 18, 18}, {A5, 19, 19}, {A7, 20, 20},
};
const uint8_t NCH = sizeof(CH) / sizeof(CH[0]);

uint8_t bank = 1;
bool armed = false;

uint8_t portIdx[NCH], portMask[NCH];   // 0 = PIND, 1 = PINB, 2 = PINC; mask 0 = analog-only
uint32_t highs[NCH], edges[NCH], nSamples;

inline uint8_t sockOf(uint8_t i) { return bank == 1 ? CH[i].sock1 : CH[i].sock2; }
inline bool isDigital(uint8_t i) { return portMask[i] != 0; }
inline bool isAnalog(uint8_t i) { return CH[i].pin >= A0; }

void pinLabel(uint8_t i) {
  uint8_t p = CH[i].pin;
  if (p >= A0) { Serial.print('A'); Serial.print(p - A0); Serial.print(' '); }
  else { Serial.print('D'); Serial.print(p); if (p < 10) Serial.print(' '); }
}
void pad(long v, uint8_t width) {
  long t = v < 0 ? -v : v; uint8_t d = v < 0 ? 2 : 1;
  while (t >= 10) { t /= 10; d++; }
  while (d++ < width) Serial.print(' ');
  Serial.print(v);
}
int8_t chanOfSocket(int s) {
  for (uint8_t i = 0; i < NCH; i++) if (sockOf(i) == s) return i;
  return -1;
}

void allHiZ() {
  for (uint8_t i = 0; i < NCH; i++) if (isDigital(i)) pinMode(CH[i].pin, INPUT);
}

// ------------------------------------------------------------ sampling
void sampleStats(uint16_t ms) {
  memset(highs, 0, sizeof(highs));
  memset(edges, 0, sizeof(edges));
  nSamples = 0;
  uint8_t prev[3] = {PIND, PINB, PINC};
  uint32_t t0 = millis();
  while (millis() - t0 < ms) {
    uint8_t cur[3] = {PIND, PINB, PINC};
    for (uint8_t i = 0; i < NCH; i++) {
      uint8_t m = portMask[i];
      if (!m) continue;
      uint8_t p = portIdx[i];
      if (cur[p] & m) highs[i]++;
      if ((cur[p] ^ prev[p]) & m) edges[i]++;
    }
    prev[0] = cur[0]; prev[1] = cur[1]; prev[2] = cur[2];
    nSamples++;
  }
}

// Millivolts on an analog-capable pin: min / mean / max over ~n * 0.26 ms.
void analogStats(uint8_t pin, uint8_t n, uint16_t &mn, uint16_t &avg, uint16_t &mx) {
  uint32_t sum = 0; uint16_t lo = 1023, hi = 0;
  analogRead(pin);
  for (uint8_t k = 0; k < n; k++) {
    uint16_t v = analogRead(pin);
    sum += v; if (v < lo) lo = v; if (v > hi) hi = v;
    delayMicroseconds(150);
  }
  mn = (uint32_t)lo * 5000 / 1023;
  mx = (uint32_t)hi * 5000 / 1023;
  avg = sum * 5000 / 1023 / n;
}
void printVolts(uint16_t mv) {
  Serial.print(mv / 1000); Serial.print('.');
  uint8_t f = (mv % 1000) / 10; if (f < 10) Serial.print('0'); Serial.print(f);
}

// ------------------------------------------------------------ s: sniff table
void cmdSniff() {
  sampleStats(1500);
  Serial.print(F("\nbank ")); Serial.print(bank);
  Serial.print(F(", ")); Serial.print(nSamples * 1000UL / 1500); Serial.println(F(" samples/s"));
  Serial.println(F("sock nano high% edges/s   Vmin  Vavg  Vmax  reading"));
  for (uint8_t i = 0; i < NCH; i++) {
    pad(sockOf(i), 3); Serial.print(F("   ")); pinLabel(i);
    int duty = -1; uint32_t eps = 0;
    if (isDigital(i)) {
      duty = highs[i] * 100 / nSamples;
      eps = edges[i] * 1000UL / 1500;
      pad(duty, 5); pad(eps, 9);
    } else Serial.print(F("    -        -"));
    uint16_t mn = 0, av = 0, mx = 0;
    if (isAnalog(i)) {
      analogStats(CH[i].pin, 200, mn, av, mx);
      Serial.print(F("   ")); printVolts(mn); Serial.print(F("  ")); printVolts(av);
      Serial.print(F("  ")); printVolts(mx);
    } else Serial.print(F("      -     -     -"));
    Serial.print(F("  "));
    bool pulsing = eps > 20 || (isAnalog(i) && mx - mn > 1500);
    if (pulsing) Serial.print(F("pulsing (display scan / buzzer?)"));
    else if (isAnalog(i) && av > 400 && av < 4600) Serial.print(F("steady mid level (sensor / key ladder?)"));
    else if (isAnalog(i) ? av >= 4600 : duty > 50) Serial.print(F("steady HIGH"));
    else Serial.print(F("steady LOW"));
    Serial.println();
  }
}

// ------------------------------------------------------------ t: state histogram
// Which combinations of pins are high together, and for how long. On a
// multiplexed display this prints one row per digit: the digit line that is
// active plus the segment pattern shown on it.
struct St { uint32_t s, n; };
St st[28];
void cmdStates() {
  uint8_t used = 0, last = 0; bool overflow = false;
  uint32_t total = 0, t0 = millis();
  while (millis() - t0 < 1500) {
    uint32_t s = (uint32_t)(PIND & 0xFC) | ((uint32_t)(PINB & 0x1F) << 8) | ((uint32_t)(PINC & 0x3F) << 16);
    total++;
    if (used && st[last].s == s) { st[last].n++; continue; }
    uint8_t k = 0;
    while (k < used && st[k].s != s) k++;
    if (k == used) {
      if (used == sizeof(st) / sizeof(st[0])) { overflow = true; continue; }
      st[used].s = s; st[used].n = 0; used++;
    }
    st[k].n++; last = k;
  }
  Serial.print(F("\nbank ")); Serial.print(bank); Serial.println(F(": pin states seen (1 = high), most common first"));
  Serial.print(F("  time%  sock:"));
  for (uint8_t i = 0; i < NCH; i++) if (isDigital(i)) pad(sockOf(i), 3);
  Serial.println();
  for (uint8_t r = 0; r < used; r++) {
    uint8_t best = 0;
    for (uint8_t k = 1; k < used; k++) if (st[k].n > st[best].n) best = k;
    uint32_t tenths = st[best].n * 1000 / total;
    if (tenths >= 3) {
      pad(tenths / 10, 5); Serial.print('.'); Serial.print(tenths % 10); Serial.print(F("%      "));
      for (uint8_t i = 0; i < NCH; i++) {
        if (!isDigital(i)) continue;
        uint8_t byteN = portIdx[i] == 0 ? 0 : portIdx[i] == 1 ? 1 : 2;
        bool on = (st[best].s >> (8 * byteN)) & portMask[i];
        Serial.print(F("  ")); Serial.print(on ? '1' : '.');
      }
      Serial.println();
    }
    st[best].n = 0;
  }
  if (overflow) Serial.println(F("(more states than fit; a line is floating or carrying a tone)"));
}

// ------------------------------------------------------------ w: watch for changes
void cmdWatch() {
  int8_t refDuty[NCH]; uint16_t refMv[NCH]; bool first = true;
  Serial.println(F("watching. Touch each pad, open the door, wait for the compressor... any key stops."));
  uint32_t t0 = millis();
  while (!Serial.available()) {
    sampleStats(200);
    for (uint8_t i = 0; i < NCH; i++) {
      int8_t duty = isDigital(i) ? (int8_t)(highs[i] * 100 / nSamples) : -1;
      uint16_t mn, av = 0, mx;
      if (isAnalog(i)) analogStats(CH[i].pin, 48, mn, av, mx);
      bool dutyMoved = isDigital(i) && abs(duty - refDuty[i]) >= 12;
      bool voltMoved = isAnalog(i) && abs((int)av - (int)refMv[i]) >= 300;
      if (first) { refDuty[i] = duty; refMv[i] = av; continue; }
      if (!dutyMoved && !voltMoved) continue;
      pad((millis() - t0) / 1000, 5); Serial.print(F(" s  socket ")); Serial.print(sockOf(i));
      Serial.print(F(" (")); pinLabel(i); Serial.print(')');
      if (isDigital(i)) {
        Serial.print(F("  high ")); Serial.print(refDuty[i]); Serial.print(F("% -> ")); Serial.print(duty); Serial.print('%');
      }
      if (isAnalog(i)) {
        Serial.print(F("  ")); printVolts(refMv[i]); Serial.print(F(" V -> ")); printVolts(av); Serial.print(F(" V"));
      }
      Serial.println();
      refDuty[i] = duty; refMv[i] = av;
    }
    first = false;
  }
  while (Serial.available()) Serial.read();
  Serial.println(F("stopped"));
}

// ------------------------------------------------------------ v: live volts
void cmdVolts() {
  Serial.print(F("sock:"));
  for (uint8_t i = 0; i < NCH; i++) if (isAnalog(i)) pad(sockOf(i), 6);
  Serial.println();
  while (!Serial.available()) {
    Serial.print(F("  V: "));
    for (uint8_t i = 0; i < NCH; i++) {
      if (!isAnalog(i)) continue;
      uint16_t mn, av, mx; analogStats(CH[i].pin, 64, mn, av, mx);
      Serial.print(F("  ")); printVolts(av);
    }
    Serial.println();
    delay(700);
  }
  while (Serial.available()) Serial.read();
}

// ------------------------------------------------------------ drive
void cmdDrive(char c, int sock, int ms) {
  if (!armed) { Serial.println(F("not armed. Pull the original chip out first, then type: arm")); return; }
  int8_t i = chanOfSocket(sock);
  if (i < 0) { Serial.println(F("that socket pin isn't wired in this bank")); return; }
  if (!isDigital(i)) { Serial.println(F("that lead is on A6/A7 (input only). Move it to a free D pin to drive it.")); return; }
  uint8_t p = CH[i].pin;
  if (c == 'z') pinMode(p, INPUT);
  else if (c == 'p') {
    if (ms < 1) ms = 300;
    if (ms > 5000) ms = 5000;
    digitalWrite(p, HIGH); pinMode(p, OUTPUT); delay(ms); digitalWrite(p, LOW);
  } else { digitalWrite(p, c == 'h'); pinMode(p, OUTPUT); digitalWrite(p, c == 'h'); }
  Serial.print(F("socket ")); Serial.print(sock);
  Serial.println(c == 'h' ? F(" HIGH") : c == 'l' ? F(" LOW") : c == 'z' ? F(" released") : F(" pulsed"));
}

void help() {
  Serial.println(F(
    "\n--- beerctl rig ---\n"
    "b 1 | b 2   which bank the D2-D5 leads are on (1: socket 1-4, 2: socket 25-28)\n"
    "s           sniff: what every pin is doing (1.5 s)\n"
    "t           states: which pins are high together (decodes the display scan)\n"
    "w           watch: print pins as they change. any key stops\n"
    "v           live volts on the analog-capable leads. any key stops\n"
    "arm         allow driving. ONLY with the original chip out of the rig\n"
    "h N / l N   drive socket pin N high / low      z N   release it\n"
    "p N [ms]    pulse socket pin N high (default 300 ms)\n"
    "x           release everything and disarm"));
  Serial.print(F("bank ")); Serial.print(bank); Serial.println(armed ? F(", ARMED") : F(", listening only"));
}

char line[24]; uint8_t len = 0;

void run() {
  char c = line[0];
  int a = 0, b = 0;
  char *p = line + 1;
  while (*p == ' ') p++;
  a = atoi(p);
  while (*p && *p != ' ') p++;
  b = atoi(p);
  if (!strcmp(line, "arm")) {
    armed = true;
    Serial.println(F("ARMED. The original chip must be out, or two outputs will fight. x disarms."));
  } else if (c == '?') help();
  else if (c == 'b') { if (a == 1 || a == 2) bank = a; Serial.print(F("bank ")); Serial.println(bank); }
  else if (c == 's') cmdSniff();
  else if (c == 't') cmdStates();
  else if (c == 'w') cmdWatch();
  else if (c == 'v') cmdVolts();
  else if (c == 'x') { allHiZ(); armed = false; Serial.println(F("all released, disarmed")); }
  else if (c == 'h' || c == 'l' || c == 'z' || c == 'p') cmdDrive(c, a, b);
  else if (c) Serial.println(F("? for help"));
}

void setup() {
  for (uint8_t i = 0; i < NCH; i++) {
    uint8_t p = CH[i].pin;
    if (p == A6 || p == A7) { portIdx[i] = 0; portMask[i] = 0; }
    else if (p >= A0) { portIdx[i] = 2; portMask[i] = 1 << (p - A0); }
    else if (p >= 8)  { portIdx[i] = 1; portMask[i] = 1 << (p - 8); }
    else              { portIdx[i] = 0; portMask[i] = 1 << p; }
  }
  allHiZ();
  Serial.begin(115200);
  help();
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') { line[len] = 0; len = 0; run(); }
    else if (len < sizeof(line) - 1) line[len++] = c;
  }
}
