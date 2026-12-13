<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.svg">
    <img src="docs/img/hero-light.svg" alt="beerctl: one chip out, one Arduino Nano in. The fridge's display shows 3.2 degrees and a setpoint of 3, then scrolls BEER?" width="100%">
  </picture>
</p>

<p align="center">
  <a href="docs/build-guide.md"><b>Build guide</b></a> ·
  <a href="docs/BUILD-GUIDE.pdf">Print-ready PDF</a> ·
  <a href="docs/hardware.md">Hardware</a> ·
  <a href="docs/pin-map.md">Pin map</a> ·
  <a href="docs/usage.md">Using it</a> ·
  <a href="hardware/README.md">Design files</a>
</p>

<p align="center">
  <a href="https://drksci.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://drksci.com/badge/by-drksci-dark.svg"><img src="https://drksci.com/badge/by-drksci.svg" alt="by drksci" height="20"></picture></a>
</p>

beerctl turns an Omega / Neil Perry Kitchen NPW46 dual-zone wine cooler into a single-zone beer fridge by replacing one chip. An Arduino Nano takes over from the original 28-pin controller, on a plug that sits in the old chip's socket.

> [!WARNING]
> Nothing has run on the fridge yet. Both sketches compile, and that is all that has been proven. The socket's pin map is mostly a guess from a backlit photo until the sniff stage measures it.

## What changes

The glass display, the four touch pads, the fan and relay drivers, the 5 V regulator and every plug stay where they are. The Nano drives the same lines the old chip drove, so it never switches 12 V or mains itself.

<p align="center"><img src="docs/img/system.svg" alt="Block diagram of the main board with only the U1 socket changing" width="860"></p>

## What it does

| | |
|---|---|
| **One zone, colder** | A setpoint from 0 to 18 °C, where the stock wine setting stopped at about 5 °C. |
| **Kind to the compressor** | A 3 minute start delay and a 5 minute rest between runs. |
| **Defrosts itself** | A forced pause after 6 hours of accumulated compressor run time. |
| **Cans survive** | The compressor is cut below −0.5 °C, whatever the setpoint. |
| **Talks back** | After 12 seconds without a touch, the display fills the idle time with `BEER?`, `ICE COLD` and `FEED ME`. |

<p align="center"><img src="docs/img/thermostat.svg" alt="Cabinet temperature cycling between cut-in and cut-out, with compressor on and rest periods underneath" width="860"></p>

The banner's display is drawn from the firmware's own seven-segment font and message list. It is an illustration, not a photo: the order of the four pads on the real glass may differ. Day-to-day operation is in [docs/usage.md](docs/usage.md).

## Build in five stages

The build proves the pin map on a plug-in rig before anything is soldered. The Nano first listens while the original chip runs the fridge, then takes over through the same leads, and only then do those leads get soldered into a plug.

<p align="center"><img src="docs/img/stages.svg" alt="Five stages: bench check, harness, sniff, swap, deliver. Only the last one needs solder" width="100%"></p>

The full procedure is in [docs/build-guide.md](docs/build-guide.md), and as a print-ready PDF in [docs/BUILD-GUIDE.pdf](docs/BUILD-GUIDE.pdf).

<p align="center"><img src="docs/img/rig-modes.svg" alt="The rig in stage 3, where the old chip runs and the Nano listens, and in stage 4, where the Nano drives" width="860"></p>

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

## Three ways to finish

The build guide ends with flying leads. Two tidier finishes stand the Nano over the socket; both are drawn and neither has been built.

<p align="center"><img src="docs/img/finish.svg" alt="Three finishes side by side: flying leads to a Nano beside the board, the Nano on perfboard over the socket, and the Nano on a fabricated board over the socket" width="100%"></p>

| Finish | Needs | Where |
|---|---|---|
| Flying leads | The four Jaycar parts above. | [docs/build-guide.md](docs/build-guide.md) |
| Perfboard | A pad-per-hole board and resistor leg offcuts. Nothing to order. | [hardware/README.md](hardware/README.md#perfboard-build), [perfboard.csv](hardware/perfboard.csv) |
| Fabricated board | A board house order, and machined male pin strips that Jaycar does not stock. | [hardware/README.md](hardware/README.md#adapter-board), [KiCad project](hardware/beerctl-plug) |

## Design files

Everything is generated from one pin map, so the drawings, the KiCad files and the guide cannot disagree.

<table>
  <tr>
    <td width="50%"><a href="docs/hardware.md#schematic"><img src="docs/img/schematic.svg" alt="Schematic: the 28-pin plug joined to the Nano by named nets"></a></td>
    <td width="50%"><a href="docs/hardware.md#physical-wiring"><img src="docs/img/physical-wiring.svg" alt="Plug and Nano to scale with every lead routed"></a></td>
  </tr>
  <tr>
    <td><b>Schematic.</b> A KiCad sheet of the plug and the Nano, one named net per lead.</td>
    <td><b>Wiring, to scale.</b> Drawn from the standard KiCad footprints.</td>
  </tr>
  <tr>
    <td><a href="docs/hardware.md#perfboard-build"><img src="docs/img/perfboard.svg" alt="Perfboard layout: parts from above, joints on the solder side, and the stack"></a></td>
    <td><a href="docs/hardware.md#socket-pinout"><img src="docs/img/socket-pinout.svg" alt="The U1 socket from above with each pin's traced function"></a></td>
  </tr>
  <tr>
    <td><b>Perfboard.</b> Every joint on the 2.54 mm grid, listed in a CSV.</td>
    <td><b>Socket pinout.</b> What the board traces say each pin does.</td>
  </tr>
</table>

Board photos, both pinouts and the harness table are in [docs/hardware.md](docs/hardware.md). The evidence behind each pin is in [docs/pin-map.md](docs/pin-map.md).

## Status

- `firmware/rig` and `firmware/beerctl` compile for the Arduino Nano (ATmega328P) at 8.7 KB and 11.7 KB. Neither has run on hardware.
- 4 of the 28 socket pins are confirmed or traced end to end: 5 V, ground, the buzzer and one temperature sensor. The rest are marked "likely" in [docs/pin-map.md](docs/pin-map.md) until the sniff stage measures them.
- `config.h` ships with `MAP_CONFIRMED 0`. In that state the firmware runs the display, pads and sensor, and never drives the compressor, fans, light or buzzer.
- How the four touch pads reach the chip is unknown. Five display wires serve four digits and four pads, so the pads almost certainly share one line; the firmware reads a shared line either as a resistor ladder or once per digit slot of the display scan.
- The KiCad schematic passes ERC and the fabricated board passes DRC on KiCad 9.0.9. Neither the perfboard layout nor the fabricated board has been built.

Three approaches were dropped along the way. Reflashing the original chip is not practical: the ABOV MC80F0708 carries a read-lock bit, programs only on a parallel writer and needs ABOV's own C toolchain. A perfboard daughterboard on machined male header strips gave way to the socket plug because Jaycar stocks no such strips; the perfboard finish above stands on wire posts in the plug's cups instead. An ESP32-C3 target is still in the source, uncompiled and unsupported.

## Safety

> [!CAUTION]
> The power board carries 240 V for the compressor relay and transformer. Its cover stays on, and the fridge is unplugged at the wall before any lead on the main board is plugged, unplugged or moved.

Whether the low-voltage side of this fridge is isolated from mains has not been confirmed, so a laptop connected to the rig by USB runs on battery.

## Repository layout

```
firmware/rig/       sniff and drive the socket from the Nano over serial (stages 1 to 4)
firmware/beerctl/   the controller: pins and options in config.h, messages in messages.h
docs/               build guide (Markdown and PDF), hardware reference, pin map, usage
docs/img/           figures, all generated by the scripts in tools/
hardware/           netlist, KiCad schematic, perfboard layout and adapter board for the finished plug, and the footprints they are made from
photos/             the boards as found
tools/guide.py      regenerates the figures and the PDF, and runs the scripts below
tools/brand.py      the README banner, stages strip and finishes figure
tools/schematic.py  the KiCad schematic, from hardware/netlist.csv
tools/perfboard.py  the perfboard layout, from hardware/netlist.csv
tools/board.py      the adapter board, from hardware/netlist.csv
```

`python3 tools/guide.py` rebuilds `docs/BUILD-GUIDE.pdf` and `docs/img/*.svg` with headless Chrome or Chromium. The PDF is set in Inter and JetBrains Mono (both SIL OFL); the generator reads them from `docs/fonts/inter.woff2` and `docs/fonts/jetbrains-mono.woff2`, which are not committed, and falls back to fonts of the same names installed on the system without them.

## Support

This project turns a wine fridge into a beer fridge, so supporting it with a beer is thematically compulsory. The goal is the sniff stage: measure the socket's real pin map, then let the Nano chill its first carton.

<p><a href="https://ko-fi.com/Z6F22BJVPR"><picture><source media="(prefers-color-scheme: dark)" srcset="https://drksci.com/badge/shout-a-beer-dark.svg"><img src="https://drksci.com/badge/shout-a-beer.svg" alt="Shout a beer on Ko-fi" height="20"></picture></a></p>

## Licence

MIT. See [LICENSE](LICENSE).
