// Ticker messages. Words of 4 characters or fewer show as a still frame;
// longer words scroll. Keep each message under 40 characters.
#pragma once
#if defined(__AVR__)
#include <avr/pgmspace.h>
#endif

// Shown any time.
const char M00[] PROGMEM = "BEER?";
const char M01[] PROGMEM = "HOT?";
const char M02[] PROGMEM = "ICE COLD";
const char M03[] PROGMEM = "FEED ME";
const char M04[] PROGMEM = "FEED ME A STRAY CAT";
const char M05[] PROGMEM = "COLD ONE?";
const char M06[] PROGMEM = "DRINK ME";
const char M07[] PROGMEM = "THIRSTY?";
const char M08[] PROGMEM = "OPEN ME";
const char M09[] PROGMEM = "YES CHEF";
const char M10[] PROGMEM = "CHEERS";
const char M11[] PROGMEM = "HELLO";
const char M12[] PROGMEM = "ONE MORE?";
const char M13[] PROGMEM = "STAY COLD";

const char *const MSG_ANY[] PROGMEM = {
  M00, M01, M02, M03, M04, M05, M06, M07, M08, M09, M10, M11, M12, M13
};

// Mixed in while the cabinet is still well above setpoint.
const char W00[] PROGMEM = "HOT?";
const char W01[] PROGMEM = "WAIT";
const char W02[] PROGMEM = "NOT YET";
const char W03[] PROGMEM = "COOLING";
const char W04[] PROGMEM = "GIVE IT A SEC";

const char *const MSG_WARM[] PROGMEM = { W00, W01, W02, W03, W04 };

#define MSG_ANY_COUNT  (sizeof(MSG_ANY) / sizeof(MSG_ANY[0]))
#define MSG_WARM_COUNT (sizeof(MSG_WARM) / sizeof(MSG_WARM[0]))
