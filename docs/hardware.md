# Hardware reference

Two boards matter: the main board `GB-DG3-1058-MAIN-V1.0`, which carries the controller socket, and the display and touch board `GB-WX05-DISPER-V1.0`, which is not modified. The original controller, U1, is an ABOV MC80F0708 in a 28-pin narrow (0.3 inch) DIP, in a socket.

## Main board

<p align="center"><img src="img/main-board.svg" alt="Main board from the component side with eleven numbered callouts" width="900"></p>

The yellow box is U1 and the yellow dot is its pin 1. The board is upside down in this photo relative to its printing.

| | Part | | Part |
|---:|---|---:|---|
| 1 | Buzzer and its transistor Q4 | 7 | **U1, the chip being replaced** (sticker 1061-V1.0) |
| 2 | ULN2003 driver for the 12 V fans | 8 | X14 to the display: digits, key line, decimal point |
| 3 | Fan plugs (FAN2 to FAN4, X12) | 9 | X1 to the display: segments |
| 4 | Q1, the compressor relay driver | 10 | Three temperature sensor plugs |
| 5 | Power header X15; `COM` is the compressor line | 11 | Segment driver and its resistors |
| 6 | 5 V regulator | | |

More photos are in [`photos/`](../photos): the main board installed and backlit, and both sides of the display board.

## Socket pinout

<p align="center"><img src="img/socket-pinout.svg" alt="U1 socket from above with each pin's traced function and its rig lead" width="900"></p>

Pin 1 is at the notch end, which faces the fan plugs. Solid tags are rig leads to the Nano; dashed tags get no link. The evidence behind each pin is in [pin-map.md](pin-map.md).

## Nano pinout

<p align="center"><img src="img/nano-pinout.svg" alt="Arduino Nano from the labelled side and from the pin side, with the socket pin each lead comes from" width="900"></p>

The two views are mirror images. On the rig the Nano lies on its back with the lead sockets pushed onto its pins, so the right-hand view is the working one. D13 is next to the USB socket on one side and D12 on the other.

## Harness

Socket pins 6 to 12 go to the Nano pin with the same number, pins 1 to 4 go to D2 to D5, and pin 24 goes to the GND beside D2.

| Socket pin | Nano pin | Expected to be | Trace confidence |
|---:|---|---|---|
| 1 | D2 | load driver input | likely |
| 2 | D3 | load driver input | likely |
| 3 | D4 | load driver input | likely |
| 4 | D5 | load driver input | likely |
| 6 | D6 | load driver or segment | traced to bus |
| 7 | D7 | load driver or segment | traced to bus |
| 8 | D8 | buzzer (Q4) | traced |
| 9 | D9 | segment | likely |
| 10 | D10 | segment | likely |
| 11 | D11 | segment | likely |
| 12 | D12 | segment | likely |
| 13 | A0 | segment or sensor | likely |
| 14 | A1 | segment or sensor | likely |
| 15 | A6 | temperature sensor (NTC) | traced |
| 16 | A2 | display digit or key line | traced |
| 17 | A3 | display digit or key line | traced |
| 18 | A4 | display digit or key line | traced |
| 19 | A5 | display digit or key line | traced |
| 20 | A7 | display digit or key line | likely |
| 24 | GND | ground (VSS) | confirmed |
| 25 | D2 (bank 2) | load driver input | traced to bus |
| 26 | D3 (bank 2) | unknown | not visible |
| 27 | D4 (bank 2) | load driver input | traced to bus |
| 28 | D5 (bank 2) | load driver input | traced to bus |
| 5 | no link on the rig; 5V in the finished plug | 5 V supply (VDD) | confirmed |
| 21, 22 | no link | oscillator | local part |
| 23 | no link | reset | local part |

The Nano has fewer pins than the socket, so pins 25 to 28 are checked in a second pass ("bank 2") by moving the plug ends of the four D2 to D5 links. D13 is left unused because its on-board LED would load whatever it listened to, and D0 and D1 stay free for USB serial. A6 and A7 are analogue-only on a Nano, so socket pins 15 and 20 can be read on the rig and not driven.

## Physical wiring

<p align="center"><img src="img/physical-wiring.svg" alt="Finished plug and Nano to scale, with each lead routed from a plug cup to a Nano pad" width="820"></p>

Finished plug and Nano, to scale, with the Nano on its back as it sits in the build. Pad positions come from the standard KiCad footprints in [`hardware/footprints/`](../hardware/footprints). The Nano's rows are 15.24 mm apart and the socket's are 7.62 mm, which is why the Nano cannot sit in the socket. Either GND pin on the Nano will do for socket pin 24. The same map, as data, is in [`hardware/netlist.csv`](../hardware/netlist.csv).

## Schematic

<p align="center"><img src="img/schematic.svg" alt="Schematic: 28-pin socket plug J1 joined to Arduino Nano A1 by named nets" width="900"></p>

The same wiring as a KiCad schematic, in [`hardware/beerctl-plug/`](../hardware/beerctl-plug). It is generated from `netlist.csv` by `tools/schematic.py`; see [`hardware/README.md`](../hardware/README.md).

## Perfboard build

<p align="center"><img src="img/perfboard.svg" alt="Perfboard layout: parts from above, joints on the solder side, and the stack from the side" width="900"></p>

The Nano standing over the socket on off-the-shelf perfboard, with nothing to order. The Nano and the plug share the 2.54 mm pin spacing; only their row widths differ. Untested and provisional; parts, steps and cautions are in [`hardware/README.md`](../hardware/README.md), and the joints are listed in [`hardware/perfboard.csv`](../hardware/perfboard.csv).

## Adapter board

<p align="center"><img src="img/adapter-board.svg" alt="Adapter board, front and back copper: Nano pads outside, plug pads inside, every lead routed" width="900"></p>

The fabricated version of the perfboard build: a two-layer board that has to be ordered, with plug pins Jaycar does not stock. It is provisional and should not be ordered until the sniff stage confirms the pin map; see [`hardware/README.md`](../hardware/README.md).

## Display and touch board

Two 2-digit displays (REL on the left, SET on the right), a RUN LED and four spring touch plates with their own touch chip and 78L05 regulator. Ribbon X1 carries segments `A F G B C E D`; X14 carries ground, supply, five lines and `H` (the decimal point). The segments reach the ribbon through an 18-pin sink driver and a bank of eight resistors, so the display is probably common anode with the digit transistors on the display board.
