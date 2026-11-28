# Using the fridge

The left display shows the cabinet temperature (one decimal below 10 °C) and the right display shows the setpoint, from 0 to 18 °C. `E1` means the cabinet sensor has failed, and the compressor stays off while it shows.

| Touch | Does |
|---|---|
| UP / DOWN | First touch shows the setpoint. More touches change it; holding repeats. Saved after a few seconds. |
| LIGHT | Toggles the cabinet light. It turns itself off after 15 minutes. |
| MODE, tap | Shows a message straight away. |
| MODE, hold 2 s | Settings: `HYST`, `CAL`, `UNIT`, `TIC` (messages on or off), `BEEP`. UP / DOWN changes, MODE moves on. |

Messages live in [`firmware/beerctl/messages.h`](../firmware/beerctl/messages.h). Words of four letters or fewer show as a still frame and longer ones scroll. M, W, K and X are approximations on a seven-segment display.

## Thermostat cycle

<p align="center"><img src="img/thermostat.svg" alt="Cabinet temperature cycling between cut-in and cut-out, with compressor on and rest periods underneath" width="900"></p>

The compressor cuts in at the setpoint plus the `HYST` value (1.0 °C by default) and cuts out at the setpoint minus it. It waits 3 minutes after power-up before the first start and rests at least 5 minutes between runs, because starting against unequalised pressure trips the overload and is hard on the compressor. Once started it runs for at least 2 minutes.

## Running cold

Below about 3 °C the evaporator runs below freezing and frosts up. The firmware forces an off period of up to 25 minutes after 6 hours of accumulated compressor run time, and runs the interior fan through it. More water reaches the drain than the wine setting ever made, so the drain under the evaporator has to be clear.

The compressor is cut below −0.5 °C cabinet temperature whatever the setpoint. With the zone partition out, the whole cabinet shares the evaporator that used to cool the top zone alone; how close to 0 °C it gets depends on room temperature and the door seals, and has not been measured.

The cabinet sensor belongs mid-height in the airflow, not on the evaporator.

## Faults

| Symptom | Likely cause |
|---|---|
| Wrong segments light | Order of `PIN_SEG` in `config.h` |
| Display dark or inverted | `SEG_ACTIVE_LOW` or `DIGIT_ACTIVE_LOW` is the wrong way round |
| Pads do nothing | `KEY_SOURCE` or the ladder voltages do not match what the sniff stage showed |
| Log says loads are NOT driven | `MAP_CONFIRMED` is still 0 |
| Temperature far off | `NTC_R25` / `NTC_BETA` (try 5k / 3470) or `SERIES_R` |
| Compressor will not start | Inside the 3 minute start-up or 5 minute rest timer; the log shows `wait=1` |

The status log is on USB serial at 115200 baud, one line every five seconds:

```
cab=6.42 evap=-- set=3.0 comp=1 wait=0 defrost=0 runmin=14
```
