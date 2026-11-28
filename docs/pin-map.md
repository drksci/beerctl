# U1 pin map

The original controller is an **ABOV MC80F0708** (8K flash, 8-bit, 5 V) in a 28-pin narrow DIP. The map below combines the pinout in ABOV's datasheet (v1.03, not redistributed here) with a trace of the backlit board photo.

<p align="center"><img src="img/u1-trace-backlit.jpg" alt="Solder side of the main board lit from behind, with each U1 pin's trace coloured and numbered" width="900"></p>

Pin 1 is at the notch end, which faces the buzzer and ULN2003 end of the board.

## Reading or reflashing the original chip

Not practical:

- The chip has a configuration **LOCK bit** ("disable reading user code"), and
  production units are normally locked.
- It's programmed only by ABOV's PGM Plus writer or a universal programmer
  (Elnec, Xeltek), in parallel/writer mode. There's no documented serial
  programming mode that an Uno could drive.
- New firmware would mean ABOV's HMS800 C toolchain, not Arduino.

So the chip is replaced.

## Map

Confidence: **confirmed** = datasheet and photo agree. **traced** = the copper was
followed end to end in the backlit photo. **likely** = the trace leaves the
right way but its far end isn't fully visible.

| Pin | Port (datasheet) | Goes to | Function | Confidence |
|---|---|---|---|---|
| 1 | R04 / AN4 / EC0 | under chip → left bus | load driver input (ULN2003 / Q1 / Q2 / Q3) | likely |
| 2 | R05 / AN5 / T0O | under chip → left bus | load driver input | likely |
| 3 | R06 / AN6 / T2O | under chip → left bus | load driver input | likely |
| 4 | R07 / AN7 / EC1 | under chip → left bus | load driver input | likely |
| 5 | **VDD** | 5V | power | confirmed |
| 6 | R10 / AN0 / PWM1O | top loop → left bus | load driver input | traced to bus |
| 7 | R11 / INT0 / PWM3O | top loop → left bus | load driver input | traced to bus |
| 8 | R12 / INT1 / **BUZO** | long top-edge trace → buzzer end | **buzzer (Q4)** | traced |
| 9 | R13 | under chip → right → 18-pin driver | segment | likely |
| 10 | R14 | under chip → right → 18-pin driver | segment | likely |
| 11 | R15 | under chip → right → 18-pin driver | segment | likely |
| 12 | R16 | under chip → right → 18-pin driver | segment | likely |
| 13 | R17 / AN8 | under chip → right | segment or sensor | likely |
| 14 | R23 / AN9 | under chip → right | segment or sensor | likely |
| 15 | R24 / AN10 | right → 1% resistors by the sensor plugs | **NTC sensor input** | traced |
| 16 | R25 / AN11 | X14 pin 7 | display: digit or key line | traced |
| 17 | R26 / AN12 | X14 pin 6 | display: digit or key line | traced |
| 18 | R30 / AN13 | X14 pin 5 | display: digit or key line | traced |
| 19 | R31 / AN14 | X14 pin 4 | display: digit or key line | traced |
| 20 | R32 / AN15 | toward X14 pin 3 | display: digit or key line | likely |
| 21 | XIN / R33 | small local part | internal oscillator in use, so I/O or unused | traced (local) |
| 22 | XOUT / R34 | small local part | as above | traced (local) |
| 23 | RESET / R35 | local RC | reset | traced (local) |
| 24 | **VSS** | GND, runs to X14 GND | ground | confirmed |
| 25 | R00 / INT3 / SCK | left bus | load driver input | traced to bus |
| 26 | R01 / AN1 / SI | under chip | unknown | not visible |
| 27 | R02 / AN2 / SOUT | left bus | load driver input | traced to bus |
| 28 | R03 / AN3 / INT2 | left bus | load driver input | traced to bus |

## What the map says about the design

- **Display ribbon.** X1 carries segments `A F G B C E D` and X14 carries `GND VCC`,
  five lines and `H` (dp). The segments go U1 → 18-pin sink driver →
  8-resistor bank → ribbon. The five X14 lines come straight from U1 pins 16–20,
  all ADC-capable: four digit drives plus **one key line**. There are only five
  wires for four digits and four touch pads, and the touch board has 1.5 kΩ
  resistor arrays, so the keys are almost certainly a resistor ladder read on a
  single ADC pin. The RUN LED probably rides on a digit as an extra segment.
- **Sensors.** Pin 15 is one NTC input. The other two are among the
  ADC-capable pins that route right (13/14) or the left-bus AN pins (1–4, 26–28).
- **Loads.** The left bus feeds ULN2003 inputs (fans) and Q1 (compressor);
  the Q2/Q3 PTC heater footprints aren't fitted.

## What is still open

Every "likely" row is settled by the sniff stage of the [build guide](build-guide.md), which watches each pin while the original chip runs the fridge. That replaces the continuity checks this map would otherwise need: which socket pins are the eight segments, which of the X14 lines is the key line, which load pin feeds Q1, and where the second and third sensors land.
