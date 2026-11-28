# beerctl

beerctl turns an Omega / Neil Perry Kitchen NPW46 dual-zone wine cooler into a single-zone beer fridge by replacing one chip. An Arduino Nano takes over from the original 28-pin controller, on a plug that sits in the old chip's socket. Nothing has run on the fridge yet (read: both sketches compile, and that is all that has been proven).

<p align="center"><img src="docs/img/finished-build.svg" alt="A 28-pin plug on a riser in the old chip's socket, with flying leads to an Arduino Nano" width="860"></p>

## What changes

The glass display, the four touch pads, the fan and relay drivers, the 5 V regulator and every plug stay where they are. The Nano drives the same lines the old chip drove, so it never switches 12 V or mains itself.

<p align="center"><img src="docs/img/system.svg" alt="Block diagram of the main board with only the U1 socket changing" width="860"></p>

The firmware runs one zone with a setpoint from 0 to 18 °C, where the stock wine setting stopped at about 5 °C. It enforces a 3 minute start delay and a 5 minute rest between compressor runs, forces a defrost pause after 6 hours of accumulated run time, and cuts the compressor below −0.5 °C so cans survive. When nobody has touched the glass for 12 seconds, the display fills the idle time with `BEER?`, `ICE COLD` and `FEED ME`.

## Parts

Four catalogue items, $30.30 at Jaycar on 28 November 2026, on top of a Nano clone and its USB cable.

<p align="center"><img src="docs/img/parts-chain.svg" alt="The rig and the finished build drawn as chains of parts" width="860"></p>

| Part | Purpose | Qty | Total | Jaycar |
|---|---|---:|---:|---|
| 28-pin IC socket, 300 mil (narrow) | One takes the jumper pins on the rig and gets stretched. The other is the permanent riser under the plug. | 2 | $1.50 | [PI6510](https://www.jaycar.com.au/28-pin-production-low-cost-ic-socket-300mil/p/PI6510) |
| 14-pin machined-pin IC socket | End to end they are the 28-pin plug, with a lead soldered into each cup. | 2 | $2.80 | [PI6454](https://www.jaycar.com.au/14-pin-gold-insert-machined-pin-ic-socket/p/PI6454) |
| Jumper lead mixed pack, 100 pieces | 28 plug-plug leads for the rig, and 21 plug-socket leads that end up as the plug's wiring. | 1 | $19.50 | [WC6027](https://www.jaycar.com.au/jumper-lead-mixed-pack-100-pieces/p/WC6027) |
| Mini breadboard, 170 tie points | Holds the old chip while the Nano listens to it. Rig only. | 1 | $6.50 | [PB8817](https://www.jaycar.com.au/p/PB8817) |

A single 28-pin machined socket, [PI6466](https://www.jaycar.com.au/28-pin-gold-insert-machined-pin-ic-socket/p/PI6466) ($3.25), can replace both PI6454 if it is the narrow kind. Jaycar's page does not say which it is, so the 14-pin pair is the listed part: 14-pin sockets only come narrow.

## Build

The socket's pin map is mostly a guess from a backlit photo, so the build proves it on a plug-in rig before anything is soldered. The Nano first listens while the original chip runs the fridge, then takes over through the same leads, and only then do those leads get soldered into a plug.

| Stage | What happens | Solder |
|---|---|---|
| Bench check | The rig sketch is flashed over USB. The fridge is not involved. | none |
| Harness | Jumper leads run from the chip socket to a breadboard holding the old chip. | none |
| Sniff | The Nano reports what every socket pin does while the old chip is in control. | none |
| Swap | The old chip comes out and the Nano drives the fridge through the same leads for a day. | none |
| Deliver | The proven leads are soldered into one plug, which goes into the socket on its riser. | one plug |

The full procedure is in [docs/build-guide.md](docs/build-guide.md), and as a print-ready PDF in [docs/BUILD-GUIDE.pdf](docs/BUILD-GUIDE.pdf). Board photos, both pinouts, the harness table and a to-scale wiring drawing are in [docs/hardware.md](docs/hardware.md).

## Status

- `firmware/rig` and `firmware/beerctl` compile for the Arduino Nano (ATmega328P) at 8.7 KB and 11.7 KB. Neither has run on hardware.
- 4 of the 28 socket pins are confirmed or traced end to end: 5 V, ground, the buzzer and one temperature sensor. The rest are marked "likely" in [docs/pin-map.md](docs/pin-map.md) until the sniff stage measures them.
- `config.h` ships with `MAP_CONFIRMED 0`. In that state the firmware runs the display, pads and sensor, and never drives the compressor, fans, light or buzzer.
- How the four touch pads reach the chip is unknown. Five display wires serve four digits and four pads, so the pads almost certainly share one line; the firmware reads a shared line either as a resistor ladder or once per digit slot of the display scan.

Three approaches were dropped along the way. Reflashing the original chip is not practical: the ABOV MC80F0708 carries a read-lock bit, programs only on a parallel writer and needs ABOV's own C toolchain. A perfboard daughterboard gave way to the socket plug because Jaycar stocks no machined male header strips; an untested perfboard layout that stands on wire posts soldered into the plug's cups is in [hardware/README.md](hardware/README.md). An ESP32-C3 target is still in the source, uncompiled and unsupported.

## Safety

The power board carries 240 V for the compressor relay and transformer. Its cover stays on, and the fridge is unplugged at the wall before any lead on the main board is plugged, unplugged or moved. Whether the low-voltage side of this fridge is isolated from mains has not been confirmed, so a laptop connected to the rig by USB runs on battery.

## Repository layout

```
firmware/rig/       sniff and drive the socket from the Nano over serial (stages 1 to 4)
firmware/beerctl/   the controller: pins and options in config.h, messages in messages.h
docs/               build guide (Markdown and PDF), hardware reference, pin map, usage
docs/img/           figures, generated by tools/guide.py
hardware/           netlist, KiCad schematic, perfboard layout and adapter board for the finished plug, and the footprints they are made from
photos/             the boards as found
tools/guide.py      regenerates the figures and the PDF
tools/schematic.py  regenerates the KiCad schematic from hardware/netlist.csv
tools/board.py      regenerates the adapter board from hardware/netlist.csv
tools/perfboard.py  regenerates the perfboard layout from hardware/netlist.csv
```

`python3 tools/guide.py` rebuilds `docs/BUILD-GUIDE.pdf` and `docs/img/*.svg` with headless Chrome or Chromium, and runs `tools/schematic.py`, `tools/perfboard.py` and `tools/board.py` first. The PDF is set in Inter and JetBrains Mono (both SIL OFL); the generator reads them from `docs/fonts/inter.woff2` and `docs/fonts/jetbrains-mono.woff2`, which are not committed, and falls back to fonts of the same names installed on the system without them.

## Licence

MIT. See [LICENSE](LICENSE).
