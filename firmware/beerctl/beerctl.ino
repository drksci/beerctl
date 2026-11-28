// beerctl: single-zone beer fridge controller for the Omega / Neil Perry
// NPW46 dual-zone wine cooler. Runs on a daughterboard plugged into the old
// MCU socket on the GB-DG3-1058-MAIN board, driving the original
// GB-WX05-DISPER display/touch board and loads through the existing drivers.
//
// Targets: Arduino Nano (ATmega328P, 5V) or ESP32-C3 (e.g. Jaycar XC5100).
// All tunables are in config.h.

#include <EEPROM.h>
#include "config.h"
#include "font.h"
#include "messages.h"

// Status log: USB serial at 115200 on both targets (the Nano keeps D0/D1 free).
#define LOG Serial

// Loads (compressor, fans, light, buzzer) are only ever driven once config.h
// says the socket map has been confirmed on the rig.
inline void loadWrite(uint8_t pin, bool on) {
  if (MAP_CONFIRMED && pin != PIN_NONE) digitalWrite(pin, on ? HIGH : LOW);
}

// ------------------------------------------------------------ settings
struct Settings {
  uint16_t magic;
  int16_t  setX10;   // setpoint, deg C x10
  uint8_t  hystX10;  // half-differential, deg C x10
  int8_t   calX10;   // cabinet sensor offset, deg C x10
  uint8_t  unitsF;
  uint8_t  ticker;
  uint8_t  beep;
};
const uint16_t SETTINGS_MAGIC = 0xBEE5;
Settings cfg;
bool cfgDirty = false;
uint32_t cfgDirtyAt = 0;

void saveSettings() {
  EEPROM.put(0, cfg);
#if TARGET_ESP32C3
  EEPROM.commit();   // ESP32 emulates EEPROM in flash
#endif
}
void loadSettings() {
#if TARGET_ESP32C3
  EEPROM.begin(64);
#endif
  EEPROM.get(0, cfg);
  if (cfg.magic != SETTINGS_MAGIC ||
      cfg.setX10 < SET_MIN_C * 10 || cfg.setX10 > SET_MAX_C * 10 ||
      cfg.hystX10 < 3 || cfg.hystX10 > 50 ||
      cfg.calX10 < -50 || cfg.calX10 > 50) {
    cfg.magic = SETTINGS_MAGIC;
    cfg.setX10 = SET_DEFAULT_C * 10;
    cfg.hystX10 = HYST_DEFAULT_X10;
    cfg.calX10 = 0;
    cfg.unitsF = 0;
    cfg.ticker = 1;
    cfg.beep = 1;
    saveSettings();
  }
}
void markDirty() { cfgDirty = true; cfgDirtyAt = millis(); }

// ------------------------------------------------------------ display
uint8_t disp[4];          // what the mux shows (segment bitmaps)
uint8_t muxDigit = 0;
uint32_t muxLast = 0;

bool runLedState = false;  // RUN LED / light state (shifted out with the digits in DISP_2X595)
bool lightOn = false;

#if KEY_SOURCE == KEY_SRC_SCAN
bool scanRaw[4];
// A6/A7 on a Nano are analog-only, so read those through the ADC.
inline bool senseHigh() {
#if defined(__AVR__)
  if (PIN_KEY_SENSE == A6 || PIN_KEY_SENSE == A7) return analogRead(PIN_KEY_SENSE) > 512;
#endif
  return digitalRead(PIN_KEY_SENSE);
}
#endif

inline uint8_t segBits(uint8_t bits) { return SEG_ACTIVE_LOW ? (uint8_t)~bits : bits; }

#if DISPLAY_MODE == DISP_2X595
// 595 #1 = segments, 595 #2 = digits (QA-QD), RUN LED (QE), light (QF).
// The byte for the far register goes out first.
void shift2(uint8_t seg, uint8_t aux) {
  digitalWrite(PIN_595_LATCH, LOW);
  shiftOut(PIN_595_DATA, PIN_595_CLK, MSBFIRST, aux);
  shiftOut(PIN_595_DATA, PIN_595_CLK, MSBFIRST, seg);
  digitalWrite(PIN_595_LATCH, HIGH);
}
void displayService() {
  uint32_t now = micros();
  if (now - muxLast < MUX_US) return;
  muxLast = now;
  muxDigit = (muxDigit + 1) & 3;
  uint8_t dig = DIGIT_ACTIVE_LOW ? (uint8_t)(~(1 << muxDigit) & 0x0F) : (uint8_t)(1 << muxDigit);
  uint8_t aux = dig;
  if (runLedState != (bool)RUN_LED_ACTIVE_LOW) aux |= 0x10;
  if (lightOn) aux |= 0x20;
  shift2(segBits(disp[muxDigit]), aux);
}
#else  // DISP_DIRECT
inline void digitOn(uint8_t i, bool on) {
  digitalWrite(PIN_DIGIT[i], (on != (bool)DIGIT_ACTIVE_LOW) ? HIGH : LOW);
}
inline void segWrite(uint8_t bits) {
  bits = segBits(bits);
  for (uint8_t i = 0; i < 8; i++) digitalWrite(PIN_SEG[i], (bits >> i) & 1);
}
void displayService() {
  uint32_t now = micros();
  if (now - muxLast < MUX_US) return;
  muxLast = now;
#if KEY_SOURCE == KEY_SRC_SCAN
  scanRaw[muxDigit] = senseHigh();   // read while this digit's line is still active
#endif
  digitOn(muxDigit, false);
  muxDigit = (muxDigit + 1) & 3;
  segWrite(disp[muxDigit]);
  digitOn(muxDigit, true);
}
#endif
void showText(const char *s) {
  uint8_t c[4] = {0, 0, 0, 0};
  renderText(s, c, 4);
  memcpy(disp, c, 4);
}

// Two cells for a temperature: "3.5", " 7", "12", "-4", "HI", "-L".
void fmt2(float v, uint8_t *c, bool decimals) {
  if (v >= 99.5) { c[0] = segChar('H'); c[1] = segChar('I'); return; }
  if (v <= -9.5) { c[0] = SEG_MINUS;    c[1] = segChar('L'); return; }
  if (decimals && v >= 0 && v < 9.95) {
    int t = (int)(v * 10 + 0.5);
    c[0] = segDigit(t / 10) | SEG_DP;
    c[1] = segDigit(t % 10);
    return;
  }
  int r = (int)lround(v);
  if (r < 0)       { c[0] = SEG_MINUS; c[1] = segDigit(-r); }
  else if (r < 10) { c[0] = 0;         c[1] = segDigit(r); }
  else             { c[0] = segDigit(r / 10); c[1] = segDigit(r % 10); }
}
// Four cells, one decimal place, right-aligned: " 1.0", "-0.5", "12.5".
void fmt4(int x10, uint8_t *c) {
  memset(c, 0, 4);
  bool neg = x10 < 0;
  int a = neg ? -x10 : x10;
  c[3] = segDigit(a % 10);
  c[2] = segDigit((a / 10) % 10) | SEG_DP;
  uint8_t i = 1;
  if (a >= 100) c[i--] = segDigit((a / 100) % 10);
  if (neg) c[i] = SEG_MINUS;
}

float toUnits(float c) { return cfg.unitsF ? c * 9.0 / 5.0 + 32.0 : c; }

// ------------------------------------------------------------ outputs
uint32_t beepOffAt = 0;
void beep(uint16_t ms) {
  if (!cfg.beep || PIN_BUZZER == PIN_NONE || !MAP_CONFIRMED) return;
#if BUZZER_PASSIVE
  tone(PIN_BUZZER, 2700, ms);
#else
  loadWrite(PIN_BUZZER, true);
  beepOffAt = millis() + ms;
  if (beepOffAt == 0) beepOffAt = 1;
#endif
}
void buzzerService() {
#if !BUZZER_PASSIVE
  if (beepOffAt && (int32_t)(millis() - beepOffAt) >= 0) {
    loadWrite(PIN_BUZZER, false);
    beepOffAt = 0;
  }
#endif
}
void setRunLed(bool on) {
  runLedState = on;
  if (PIN_RUN_LED == PIN_NONE) return;
  digitalWrite(PIN_RUN_LED, (on != (bool)RUN_LED_ACTIVE_LOW) ? HIGH : LOW);
}

// ------------------------------------------------------------ sensors
float tCab = NAN, tEvap = NAN;
bool cabFault = true, evapFault = true;
uint32_t sensLast = 0;

// Pin voltage, averaged.
float readPinVolts(uint8_t pin) {
  uint32_t sum = 0;
#if TARGET_ESP32C3
  for (uint8_t i = 0; i < 16; i++) sum += analogReadMilliVolts(pin);
  return sum / 16.0 / 1000.0;
#else
  for (uint8_t i = 0; i < 16; i++) sum += analogRead(pin);
  return sum / 16.0 / 1023.0 * NTC_PULLUP_V;   // ratiometric: ADC ref = pull-up supply
#endif
}
// NTC resistance from: pull-up SERIES_R to NTC_PULLUP_V, NTC to GND, and an
// optional RA/RB divider between that node and the ADC pin. NAN on open/short.
float readNtc(uint8_t pin) {
  float v = readPinVolts(pin);
  float vNode = NTC_DIV_RA > 0 ? v * (NTC_DIV_RA + NTC_DIV_RB) / NTC_DIV_RB : v;
  if (vNode < 0.01 * NTC_PULLUP_V || vNode > NTC_OPEN_FRAC * NTC_PULLUP_V) return NAN;
  float iNtc = (NTC_PULLUP_V - vNode) / SERIES_R;
  if (NTC_DIV_RA > 0) iNtc -= vNode / (NTC_DIV_RA + NTC_DIV_RB);
  if (iNtc <= 0) return NAN;
  float r = vNode / iNtc;
  float invT = 1.0 / 298.15 + log(r / NTC_R25) / NTC_BETA;
  return 1.0 / invT - 273.15;
}
void sensorService() {
  uint32_t now = millis();
  if (now - sensLast < 250) return;
  sensLast = now;

  float c = readNtc(PIN_NTC_CAB);
  if (isnan(c)) { cabFault = true; }
  else {
    c += cfg.calX10 / 10.0;
    tCab = (cabFault || isnan(tCab)) ? c : tCab + 0.08 * (c - tCab);
    cabFault = false;
  }
#if HAVE_EVAP_SENSOR
  float e = readNtc(PIN_NTC_EVAP);
  if (isnan(e)) { evapFault = true; }
  else {
    tEvap = (evapFault || isnan(tEvap)) ? e : tEvap + 0.2 * (e - tEvap);
    evapFault = false;
  }
#endif
}

// ------------------------------------------------------------ thermostat
bool compOn = false, compWaiting = false, defrosting = false;
bool startupDone = false;
uint32_t compChangedAt = 0, compOffAt = 0, defrostStart = 0;
uint32_t runAccumMs = 0, lastThermo = 0;

void setCompressor(bool on) {
  if (on == compOn) return;
  compOn = on;
  compChangedAt = millis();
  if (!on) compOffAt = compChangedAt;
  loadWrite(PIN_COMPRESSOR, on);
  LOG.print(F("compressor ")); LOG.println(on ? F("ON") : F("OFF"));
}

void thermostatService() {
  uint32_t now = millis();
  uint32_t dt = now - lastThermo;
  if (dt < 500) return;
  lastThermo = now;

  if (!startupDone && now >= (uint32_t)STARTUP_DELAY_S * 1000UL) startupDone = true;
  if (compOn) runAccumMs += dt;

  float set = cfg.setX10 / 10.0, hyst = cfg.hystX10 / 10.0;
  bool evapOk = HAVE_EVAP_SENSOR && !evapFault;

  // Defrost bookkeeping
  if (!defrosting && runAccumMs >= (uint32_t)DEFROST_EVERY_MIN * 60000UL) {
    defrosting = true; defrostStart = now; runAccumMs = 0;
    LOG.println(F("defrost start"));
  }
  if (defrosting) {
    bool done = (now - defrostStart >= (uint32_t)DEFROST_MAX_MIN * 60000UL) ||
                (evapOk && tEvap >= DEFROST_END_C);
    if (done) { defrosting = false; LOG.println(F("defrost end")); }
  }
  if (!compOn && evapOk && tEvap >= EVAP_RESET_C) runAccumMs = 0;

  bool want = compOn;
  bool urgentOff = false;
  if (cabFault) {
    if (FAILSAFE_ON_MIN > 0) {
      uint32_t period = (uint32_t)FAILSAFE_PERIOD_MIN * 60000UL;
      want = (now % period) < (uint32_t)FAILSAFE_ON_MIN * 60000UL;
    } else {
      want = false; urgentOff = true;
    }
  } else {
    if (!compOn && tCab >= set + hyst) want = true;
    if (compOn && tCab <= set - hyst) want = false;
    if (tCab <= FREEZE_GUARD_C) { want = false; urgentOff = true; }
  }
  if (defrosting) want = false;

  compWaiting = false;
  if (want && !compOn) {
    if (startupDone && now - compChangedAt >= (uint32_t)MIN_OFF_S * 1000UL) setCompressor(true);
    else compWaiting = true;
  } else if (!want && compOn) {
    if (urgentOff || defrosting || now - compChangedAt >= (uint32_t)MIN_ON_S * 1000UL) setCompressor(false);
  }

  // Fans
  bool fanIn = compOn || defrosting ||
               (compOffAt && now - compOffAt < (uint32_t)FAN_IN_OVERRUN_S * 1000UL) ||
               (now % ((uint32_t)STIR_EVERY_MIN * 60000UL) < (uint32_t)STIR_FOR_S * 1000UL);
  bool fanOut = compOn || (compOffAt && now - compOffAt < (uint32_t)FAN_OUT_OVERRUN_S * 1000UL);
  loadWrite(PIN_FAN_IN, fanIn);
  loadWrite(PIN_FAN_OUT, fanOut);
}

// ------------------------------------------------------------ light
uint32_t lightOnAt = 0;
void setLight(bool on) {
  lightOn = on; lightOnAt = millis();
  loadWrite(PIN_LIGHT, on);
}
void lightService() {
  if (LIGHT_TIMEOUT_MIN && lightOn &&
      millis() - lightOnAt >= (uint32_t)LIGHT_TIMEOUT_MIN * 60000UL) setLight(false);
}

// ------------------------------------------------------------ keys
struct Key {
  bool raw, stable, longFired;
  uint32_t changedAt, pressedAt, lastRepeat;
};
Key keys[4];
enum { EV_NONE, EV_PRESS, EV_LONG, EV_REPEAT };
uint32_t lastTouchAt = 0;

#if KEY_SOURCE == KEY_SRC_LADDER
int8_t ladderKey = -1;      // which pad the key line's voltage matches, -1 = none
uint32_t ladderAt = 0;
void keySample() {
  if (millis() - ladderAt < 5) return;
  ladderAt = millis();
  uint16_t mv = (uint32_t)analogRead(PIN_KEY_SENSE) * 5000UL / 1023;
  ladderKey = -1;
  for (uint8_t i = 0; i < 4; i++)
    if (mv + KEY_LADDER_TOL_MV >= KEY_LADDER_MV[i] && mv <= KEY_LADDER_MV[i] + KEY_LADDER_TOL_MV) ladderKey = i;
}
bool keyRead(uint8_t i) { return ladderKey == (int8_t)i; }
#elif KEY_SOURCE == KEY_SRC_SCAN
void keySample() {}
bool keyRead(uint8_t i) {
  bool v = scanRaw[KEY_SCAN_SLOT[i]];
  return KEY_ACTIVE_LOW ? !v : v;
}
#else
void keySample() {}
bool keyRead(uint8_t i) {
  bool v = digitalRead(PIN_KEY[i]);
  return KEY_ACTIVE_LOW ? !v : v;
}
#endif
// Poll one key, return an event.
uint8_t keyPoll(uint8_t i) {
  Key &k = keys[i];
  uint32_t now = millis();
  bool r = keyRead(i);
  if (r != k.raw) { k.raw = r; k.changedAt = now; }
  if (k.stable != k.raw && now - k.changedAt >= 30) {
    k.stable = k.raw;
    if (k.stable) {
      k.pressedAt = now; k.lastRepeat = now; k.longFired = false;
      lastTouchAt = now;
      return EV_PRESS;
    }
  }
  if (k.stable) {
    lastTouchAt = now;
    if (!k.longFired && now - k.pressedAt >= LONG_PRESS_MS) { k.longFired = true; return EV_LONG; }
    if (now - k.pressedAt >= REPEAT_DELAY_MS && now - k.lastRepeat >= REPEAT_EVERY_MS) {
      k.lastRepeat = now;
      return EV_REPEAT;
    }
  }
  return EV_NONE;
}

// ------------------------------------------------------------ UI
enum Mode { M_TEMPS, M_SET, M_TICKER, M_MENU, M_NOTICE };
Mode mode = M_TEMPS;
uint32_t modeAt = 0;
void enterMode(uint8_t m) { mode = (Mode)m; modeAt = millis(); }

// Notice: show a 4-char string briefly, then go back to temps.
char noticeBuf[6];
uint32_t noticeMs = 0;
void notice(const char *s, uint32_t ms) {
  strncpy(noticeBuf, s, 5); noticeBuf[5] = 0;
  noticeMs = ms;
  enterMode(M_NOTICE);
}

// ---- ticker
char msgBuf[41];
uint8_t msgPos = 0;          // index of the next word in msgBuf
uint8_t wordCells[40], wordN = 0;
uint8_t scrollOff = 0;
uint8_t tickPhase = 0;       // 0 show/scroll, 1 gap
uint32_t tickAt = 0;
int8_t lastMsgIdx = -1;

bool loadNextWord() {
  while (msgBuf[msgPos] == ' ') msgPos++;
  if (!msgBuf[msgPos]) return false;
  char w[41]; uint8_t n = 0;
  while (msgBuf[msgPos] && msgBuf[msgPos] != ' ' && n < 40) w[n++] = msgBuf[msgPos++];
  w[n] = 0;
  wordN = renderText(w, wordCells, sizeof(wordCells));
  scrollOff = 0; tickPhase = 0; tickAt = millis();
  return true;
}
void startTicker() {
  bool warm = !cabFault && tCab > cfg.setX10 / 10.0 + WARM_MARGIN_C;
  const char *p;
  if (warm && random(2)) {
    p = (const char *)pgm_read_ptr(&MSG_WARM[random(MSG_WARM_COUNT)]);
  } else {
    int8_t idx;
    do { idx = random(MSG_ANY_COUNT); } while (idx == lastMsgIdx && MSG_ANY_COUNT > 1);
    lastMsgIdx = idx;
    p = (const char *)pgm_read_ptr(&MSG_ANY[idx]);
  }
  strncpy_P(msgBuf, p, sizeof(msgBuf) - 1);
  msgBuf[sizeof(msgBuf) - 1] = 0;
  msgPos = 0;
  if (loadNextWord()) enterMode(M_TICKER);
}
void tickerFrame() {
  uint32_t now = millis();
  memset(disp, 0, 4);
  if (tickPhase == 1) {                       // blank gap between words
    if (now - tickAt >= WORD_GAP_MS) { if (!loadNextWord()) enterMode(M_TEMPS); }
    return;
  }
  if (wordN <= 4) {                           // still word, centred
    uint8_t off = (4 - wordN) / 2;
    memcpy(disp + off, wordCells, wordN);
    if (now - tickAt >= WORD_HOLD_MS) { tickPhase = 1; tickAt = now; }
    return;
  }
  memcpy(disp, wordCells + scrollOff, 4);     // long word: scroll
  uint8_t last = wordN - 4;
  uint32_t hold = (scrollOff == 0 || scrollOff == last) ? WORD_HOLD_MS / 2 : SCROLL_STEP_MS;
  if (now - tickAt >= hold) {
    tickAt = now;
    if (scrollOff < last) scrollOff++;
    else tickPhase = 1;
  }
}

// ---- menu
enum { MI_HYST, MI_CAL, MI_UNITS, MI_TICKER, MI_BEEP, MI_COUNT };
const char *const MENU_LABEL[MI_COUNT] = {"HYST", "CAL", "UNIT", "TIC", "BEEP"};
uint8_t menuItem = 0;
uint32_t menuItemAt = 0;

void menuAdjust(int8_t d) {
  switch (menuItem) {
    case MI_HYST:   cfg.hystX10 = constrain(cfg.hystX10 + d * 5, 5, 50); break;
    case MI_CAL:    cfg.calX10  = constrain(cfg.calX10 + d * 5, -50, 50); break;
    case MI_UNITS:  cfg.unitsF ^= 1; break;
    case MI_TICKER: cfg.ticker ^= 1; break;
    case MI_BEEP:   cfg.beep ^= 1; break;
  }
  markDirty();
}
void menuFrame() {
  uint32_t now = millis();
  if (now - menuItemAt < 900) { showText(MENU_LABEL[menuItem]); return; }
  switch (menuItem) {
    case MI_HYST: fmt4(cfg.hystX10, disp); break;
    case MI_CAL:  fmt4(cfg.calX10, disp); break;
    case MI_UNITS: showText(cfg.unitsF ? "  *F" : "  *C"); break;
    case MI_TICKER: case MI_BEEP:
      showText((menuItem == MI_TICKER ? cfg.ticker : cfg.beep) ? "  ON" : " OFF"); break;
  }
}

// ---- setpoint editing (1 step in the display unit)
void adjustSet(int8_t d) {
  int16_t x10;
  if (cfg.unitsF) {
    int f = (int)lround(cfg.setX10 / 10.0 * 9.0 / 5.0 + 32.0) + d;
    x10 = (int16_t)lround((f - 32) * 50.0 / 9.0);
  } else {
    x10 = (int16_t)(lround(cfg.setX10 / 10.0) + d) * 10;
  }
  cfg.setX10 = constrain(x10, SET_MIN_C * 10, SET_MAX_C * 10);
  markDirty();
}

void tempsFrame(bool flashSet) {
  uint8_t c[4];
  if (cabFault) { c[0] = segChar('E'); c[1] = segDigit(1); }
  else fmt2(toUnits(tCab), c, !cfg.unitsF);
  float s = toUnits(cfg.setX10 / 10.0);
  bool whole = fabs(s - lround(s)) < 0.05;
  fmt2(s, c + 2, !whole);
  if (flashSet && (millis() / SET_FLASH_MS) % 2) { c[2] = c[3] = 0; }
  memcpy(disp, c, 4);
}

void handleKeys() {
  keySample();
  for (uint8_t i = 0; i < 4; i++) {
    uint8_t ev = keyPoll(i);
    if (ev == EV_NONE) continue;
    if (ev == EV_PRESS) beep(25);

    if (mode == M_MENU) {
      if (i == KEY_MODE && ev == EV_PRESS) {
        if (++menuItem >= MI_COUNT) { enterMode(M_TEMPS); notice("SAVE", 800); }
        menuItemAt = millis();
      } else if ((i == KEY_UP || i == KEY_DOWN) && ev != EV_LONG) {
        menuAdjust(i == KEY_UP ? 1 : -1);
        menuItemAt = millis() - 1000;   // skip the label, show the value
      }
      modeAt = millis();
      continue;
    }

    if (i == KEY_UP || i == KEY_DOWN) {
      if (ev == EV_LONG) continue;
      if (mode != M_SET) { enterMode(M_SET); continue; }   // first touch just shows SET
      adjustSet(i == KEY_UP ? 1 : -1);
      modeAt = millis();
    } else if (i == KEY_LIGHT && ev == EV_PRESS) {
      setLight(!lightOn);
      notice(lightOn ? "LItE" : " OFF", 700);
    } else if (i == KEY_MODE) {
      if (ev == EV_LONG) { menuItem = 0; menuItemAt = millis(); enterMode(M_MENU); }
      // short press on release would be nicer; a press starts a message right away
      else if (ev == EV_PRESS) startTicker();
    }
  }
}

void uiService() {
  uint32_t now = millis();
  switch (mode) {
    case M_TEMPS:
      tempsFrame(false);
      if (cfg.ticker && now - modeAt >= TEMPS_HOLD_MS &&
          now - lastTouchAt >= IDLE_BEFORE_TICKER_MS) startTicker();
      break;
    case M_SET:
      tempsFrame(true);
      if (now - modeAt >= SET_EDIT_TIMEOUT_MS) enterMode(M_TEMPS);
      break;
    case M_TICKER:
      tickerFrame();
      break;
    case M_MENU:
      menuFrame();
      if (now - modeAt >= MENU_TIMEOUT_MS) enterMode(M_TEMPS);
      break;
    case M_NOTICE:
      showText(noticeBuf);
      if (now - modeAt >= noticeMs) enterMode(M_TEMPS);
      break;
  }

  // RUN LED: on = cooling, slow blink = waiting on compressor rest, fast blink = defrost
  bool led = compOn;
  if (defrosting) led = (now / 150) % 2;
  else if (compWaiting) led = (now / 600) % 2;
  setRunLed(led);

  // Save settings once things have been quiet for a few seconds.
  if (cfgDirty && mode != M_MENU && now - cfgDirtyAt >= 4000) {
    saveSettings();
    cfgDirty = false;
    LOG.println(F("settings saved"));
  }
}

// ------------------------------------------------------------ status log
uint32_t logAt = 0;
void logService() {
  if (millis() - logAt < 5000) return;
  logAt = millis();
  LOG.print(F("cab=")); if (cabFault) LOG.print(F("FAULT")); else LOG.print(tCab, 2);
  LOG.print(F(" evap=")); if (evapFault) LOG.print(F("--")); else LOG.print(tEvap, 2);
  LOG.print(F(" set=")); LOG.print(cfg.setX10 / 10.0, 1);
  LOG.print(F(" comp=")); LOG.print(compOn);
  LOG.print(F(" wait=")); LOG.print(compWaiting);
  LOG.print(F(" defrost=")); LOG.print(defrosting);
  LOG.print(F(" runmin=")); LOG.println(runAccumMs / 60000UL);
}

// ------------------------------------------------------------ main
void setup() {
  // Loads off before anything else.
  // Until the map is confirmed these pins stay inputs and nothing is switched.
  if (MAP_CONFIRMED) {
    const uint8_t loads[] = {PIN_COMPRESSOR, PIN_FAN_IN, PIN_FAN_OUT, PIN_LIGHT, PIN_BUZZER};
    for (uint8_t i = 0; i < sizeof(loads); i++) {
      if (loads[i] == PIN_NONE) continue;
      digitalWrite(loads[i], LOW); pinMode(loads[i], OUTPUT);
    }
  }
  Serial.begin(115200);
  for (uint8_t i = 0; i < 4; i++) {
#if DISPLAY_MODE != DISP_2X595
    pinMode(PIN_DIGIT[i], OUTPUT); digitOn(i, false);
#endif
#if KEY_SOURCE == KEY_SRC_PINS
    pinMode(PIN_KEY[i], KEY_PULLUP ? INPUT_PULLUP : INPUT);
#endif
  }
#if KEY_SOURCE == KEY_SRC_SCAN && defined(__AVR__)
  if (PIN_KEY_SENSE != A6 && PIN_KEY_SENSE != A7) pinMode(PIN_KEY_SENSE, KEY_PULLUP ? INPUT_PULLUP : INPUT);
#endif
  if (PIN_RUN_LED != PIN_NONE) pinMode(PIN_RUN_LED, OUTPUT);
  setRunLed(false);
#if DISPLAY_MODE == DISP_DIRECT
  for (uint8_t i = 0; i < 8; i++) pinMode(PIN_SEG[i], OUTPUT);
#else
  pinMode(PIN_595_LATCH, OUTPUT);
  pinMode(PIN_595_DATA, OUTPUT);
  pinMode(PIN_595_CLK, OUTPUT);
#endif

  loadSettings();
  randomSeed(analogRead(PIN_NTC_CAB) ^ micros());
  for (uint8_t i = 0; i < 4; i++) keys[i].raw = keys[i].stable = keyRead(i);

  // Hello: light everything briefly so a dead segment is obvious, then a greeting.
  memset(disp, 0xFF, 4);
  uint32_t t = millis();
  while (millis() - t < 800) displayService();
  strcpy(msgBuf, "BEER CTL");
  msgPos = 0;
  if (loadNextWord()) enterMode(M_TICKER);
  LOG.println(MAP_CONFIRMED ? F("beerctl up") : F("beerctl up: MAP_CONFIRMED is 0, loads are NOT driven"));
}

void loop() {
  displayService();
  sensorService();
  displayService();
  thermostatService();
  handleKeys();
  uiService();
  lightService();
  buzzerService();
  logService();
}
