// beerctl configuration. Everything you might need to change after tracing the
// socket and measuring the sensors lives in this file (see docs/build-guide.md).
#pragma once
#include <Arduino.h>

// ============================================================ build
// The controller sits on a plug in the old MCU's DIP-28 socket (U1) and reuses
// the main board's drivers, plugs and 5V supply. See docs/hardware.md.
// The target is picked from the IDE / arduino-cli board selection. Arduino Nano
// (ATmega328P, 5V) is the supported one; the ESP32-C3 block is uncompiled.
// Each socket-pin assignment comes from the sniff stage of docs/build-guide.md.

#define PIN_NONE 255
// How the four touch pads reach the controller:
#define KEY_SRC_PINS   0   // one digital pin per pad (PIN_KEY[4])
#define KEY_SRC_LADDER 1   // one analog line, a different voltage per pad (PIN_KEY_SENSE)
#define KEY_SRC_SCAN   2   // one line, read once per digit slot of the display scan (PIN_KEY_SENSE)
#define DISP_DIRECT 1   // Nano: segments and digits on direct pins
#define DISP_2X595  2   // ESP32-C3: two chained 74HCT595s (segments; digits + RUN + light)

#if defined(ARDUINO_ARCH_ESP32)
// ------------------------------------------------ ESP32-C3 (XC5100 / "SuperMini" layout)
// Usable GPIO: 0-10, 20, 21. 3.3V logic, NOT 5V tolerant.
// 2, 8, 9 are boot strapping pins: they only drive 595 inputs here, which
// leaves boot alone. 8 also has the onboard LED, 9 the BOOT button.
#define TARGET_ESP32C3 1
#define DISPLAY_MODE DISP_2X595
#define PIN_595_DATA   8   // -> 74HCT595 #1 SER (pin 14); #1 QH' (pin 9) -> #2 SER
#define PIN_595_CLK    9   // -> both SRCLK (pin 11)
#define PIN_595_LATCH  2   // -> both RCLK (pin 12)
// 595 #1 QA-QH -> socket segment pins a..dp
// 595 #2 QA-QD -> socket digit pins DIG1-4, QE -> RUN LED (if it has a socket pin)
const uint8_t PIN_KEY[4]   = {3, 4, 5, 6};  // via 10k/20k dividers (key lines are 5V)
const uint8_t PIN_DIGIT[4] = {PIN_NONE, PIN_NONE, PIN_NONE, PIN_NONE};
const uint8_t PIN_SEG[8]   = {PIN_NONE, PIN_NONE, PIN_NONE, PIN_NONE, PIN_NONE, PIN_NONE, PIN_NONE, PIN_NONE};
#define PIN_RUN_LED    PIN_NONE // on 595 #2 QE
#define PIN_LIGHT      PIN_NONE // on 595 #2 QF (spare)
#define PIN_COMPRESSOR 7   // -> socket pin feeding Q1's base resistor
#define PIN_FAN_IN     10  // -> socket pin feeding the ULN2003 input for the fan you keep
#define PIN_FAN_OUT    20  // -> socket pin for the condenser-fan ULN input (UART0 RX; console is native USB)
#define PIN_BUZZER     21  // -> socket pin feeding Q4's base resistor (chirps during the boot log)
#define PIN_NTC_CAB    0   // ADC1_CH0, via 10k/20k divider from the socket sensor pin
#define PIN_NTC_EVAP   1   // ADC1_CH1, same
#define MAP_CONFIRMED  1
#define KEY_SOURCE     KEY_SRC_PINS
#define PIN_KEY_SENSE  PIN_NONE
#define KEY_PULLUP     0   // dividers set the level; use 1 + no divider if the keys are open-drain
// The old board's sensor pull-ups go to 5V, so each ADC pin sits behind a
// 10k/20k divider on the daughterboard; readNtc() accounts for it.
#define NTC_PULLUP_V   5.0
#define NTC_DIV_RA     10000.0
#define NTC_DIV_RB     20000.0
#define NTC_OPEN_FRAC  0.95

#elif defined(ARDUINO_AVR_NANO)
// ------------------------------------------------ Arduino Nano
#define TARGET_ESP32C3 0
#define DISPLAY_MODE DISP_DIRECT
// Pins follow the breadboard rig harness (firmware/rig, docs/hardware.md),
// so the same jumpers run this firmware once the sniff results are in. D0/D1
// stay free: serial logging and uploads work with everything connected.
//
// PROVISIONAL until the sniff: which socket pin is which segment / digit /
// load is a best guess from the board trace. Leave MAP_CONFIRMED at 0 until
// these lines match what the rig reported; while it is 0 the compressor, fans,
// light and buzzer pins are never driven.
#define MAP_CONFIRMED 0
//                              a  b  c  d  e   f   g   dp
const uint8_t PIN_SEG[8]   = {9, 10, 11, 12, A0, A1, 6, 7}; // sockets 9 10 11 12 13 14 + 6 7 (guess)
const uint8_t PIN_DIGIT[4] = {A2, A3, A4, A5};              // sockets 16 17 18 19
#define KEY_SOURCE       KEY_SRC_LADDER
#define PIN_KEY_SENSE    A7 // socket 20: the one key line (ladder voltage, or scanned with the digits)
#define PIN_RUN_LED      PIN_NONE // set if the sniff shows it has its own socket pin
#define PIN_COMPRESSOR   2  // one of sockets 1-4 / 25-28: whichever the sniff says feeds Q1
#define PIN_FAN_IN       3  // ULN2003 input for the interior fan
#define PIN_FAN_OUT      4  // ULN2003 input for the condenser fan
#define PIN_LIGHT        5  // cabinet light, if it has a driver channel
#define PIN_BUZZER       8  // socket 8 (traced) -> Q4
#define PIN_NTC_CAB      A6 // socket 15 (traced) -> sensor divider
#define PIN_NTC_EVAP     PIN_NONE // second sensor: set once found, and set HAVE_EVAP_SENSOR 1
#define PIN_595_DATA  PIN_NONE
#define PIN_595_CLK   PIN_NONE
#define PIN_595_LATCH PIN_NONE
#define KEY_PULLUP     0
#define NTC_PULLUP_V   5.0
#define NTC_DIV_RA     0.0
#define NTC_DIV_RB     1.0
#define NTC_OPEN_FRAC  0.99

#else
#error "Select an Arduino Nano or an ESP32-C3 board (the daughterboard needs A6/A7 or the C3 layout)"
#endif
#if KEY_SOURCE != KEY_SRC_PINS
const uint8_t PIN_KEY[4] = {PIN_NONE, PIN_NONE, PIN_NONE, PIN_NONE};
#endif

// Polarity: the original segment driver sinks, so HIGH = segment on. Confirm
// both with the trace before first power-up.
#define SEG_ACTIVE_LOW   0
#define DIGIT_ACTIVE_LOW 0

// Which PIN_KEY index is which pad. Fill in from the rig's "w" output.
#define KEY_UP     0
#define KEY_DOWN   1
#define KEY_LIGHT  2
#define KEY_MODE   3
#define KEY_ACTIVE_LOW 1   // 1 = pad pulls the line low when touched (PINS and SCAN)
// KEY_SRC_LADDER: the line's voltage (mV) while each pad is touched, in
// PIN_KEY index order, from the rig's "w" output. Anything else = no touch.
const uint16_t KEY_LADDER_MV[4] = {600, 1500, 2400, 3300};
#define KEY_LADDER_TOL_MV 250
// KEY_SRC_SCAN: which digit slot (0-3, PIN_DIGIT order) carries each pad.
const uint8_t KEY_SCAN_SLOT[4] = {0, 1, 2, 3};
#define RUN_LED_ACTIVE_LOW 0
#define BUZZER_PASSIVE 1   // 1 = passive piezo (tone()), 0 = active 5V buzzer

// 0 = defrost runs on the timer alone. Set to 1 once PIN_NTC_EVAP is a real pin.
#define HAVE_EVAP_SENSOR (PIN_NTC_EVAP != PIN_NONE)

// ============================================================ thermistor
// Measure the probe resistance at a known temperature to confirm these.
// Common values in these fridges: 10k/B3435 or 5k/B3470.
#define NTC_R25     10000.0
#define NTC_BETA    3435.0
#define SERIES_R    10000.0  // the old board's sensor pull-up resistor: read its bands or measure it

// ============================================================ thermostat
#define SET_MIN_C       0     // lowest selectable setpoint (deg C)
#define SET_MAX_C       18
#define SET_DEFAULT_C   3
#define HYST_DEFAULT_X10 10   // +/-1.0 C around setpoint (cut-in set+1, cut-out set-1)
#define FREEZE_GUARD_C  -0.5  // compressor off below this cabinet temp, no matter what

#define STARTUP_DELAY_S  180  // after power-up, wait before the first start
#define MIN_OFF_S        300  // compressor rest time (lets pressures equalise)
#define MIN_ON_S         120  // avoid short cycling

// Defrost: after this much accumulated compressor run time, force an off period.
#define DEFROST_EVERY_MIN   360
#define DEFROST_MAX_MIN     25
#define DEFROST_END_C       4.0  // ends early once the evaporator reaches this
#define EVAP_RESET_C        2.0  // evaporator above this during an off cycle = already clear

// If the cabinet sensor fails: 0 = compressor off (safe for cans),
// otherwise run this many minutes on per FAILSAFE_PERIOD_MIN.
#define FAILSAFE_ON_MIN      0
#define FAILSAFE_PERIOD_MIN  30

// ============================================================ fans
#define FAN_IN_OVERRUN_S   90   // interior fan keeps going after the compressor stops
#define FAN_OUT_OVERRUN_S  30
#define STIR_EVERY_MIN     10   // run the interior fan briefly when idle to even out temps
#define STIR_FOR_S         45

#define LIGHT_TIMEOUT_MIN  15   // 0 = light stays on until toggled

// ============================================================ display
#define MUX_US            2000  // per-digit on time (4 digits -> 125 Hz refresh)
#define TEMPS_HOLD_MS     9000  // how long temps show between ticker messages
#define IDLE_BEFORE_TICKER_MS 12000 // no ticker until this long after the last touch
#define WORD_HOLD_MS      1100
#define WORD_GAP_MS        140
#define SCROLL_STEP_MS     280
#define SET_FLASH_MS       400
#define SET_EDIT_TIMEOUT_MS 5000
#define MENU_TIMEOUT_MS   10000
#define LONG_PRESS_MS      2000
#define REPEAT_DELAY_MS     600
#define REPEAT_EVERY_MS     160
#define WARM_MARGIN_C       4.0  // "still cooling" message pool kicks in above set+this
