# GaN MPPT tools

Python 3.11 or newer and [uv](https://docs.astral.sh/uv/) are required.
Dependencies are declared in `pyproject.toml` and resolved in `uv.lock`.

Run from the repository root:

```powershell
uv sync --project tools --locked
uv run --project tools --locked python tools/gui/server.py
uv run --project tools --locked python tools/console.py --list
uv run --project tools --locked python tools/plotter.py --list
uv run --project tools --locked python tools/iv_curve.py <csv>
```

The GUI prints its local URL. Select a serial port and connect when the board
is ready. Captures are saved under the repository's ignored `captures/` folder.

Use the channel toggles above the V-I plane to overlay multiple channels.
Each channel has its own colour, trail and best-power marker. The V-I plane
and time-series plots have separate Pause buttons. Pausing freezes the view
for inspection while live values and captures continue; Resume returns to
the current live data.

To replay an existing capture without connecting to hardware:

```powershell
uv run --project tools --locked python tools/gui/server.py --replay <csv> --speed 4
```

The scripts retain their inline dependency metadata for standalone use.
Use the explicit `python` commands above to run with the project's locked
dependencies. Add shared dependencies with `uv add --project tools <package>`.

`gen_ntc_table.py` writes to `firmware/Inc/drivers/ntc_table.h` and requires
`.agents/NCU18XH103F6SRB.csv`, which is not currently included in the repository.

For measurement 24 startup and high/low/high MPPT response capture, see
[MPPT_RESPONSE.md](MPPT_RESPONSE.md). `measure_mppt_response.py` also supports
offline analysis and plotting with `--replay`.

For fixed-source-current, PI-only input-voltage steps (25 -> 27 -> 25 V), see
[PI_RESPONSE.md](PI_RESPONSE.md). This requires the `mode_pi_test` firmware build.

For fixed-source-current, PI-only input-voltage steps (25 -> 27 -> 25 V), see
[PI_RESPONSE.md](PI_RESPONSE.md). This requires the `mode_pi_test` firmware build.

Fixed-voltage efficiency staircase (2026-11-07, requires updated firmware):

```powershell
uv run --project tools --locked python tools/measure_efficiency.py --port COM6 --kind staircase --frequency-khz 300 --fixed-vin 27 --warmup-seconds 60 --step-a 0.1 --settle-seconds 1 --average-seconds 1
```

Flash Release with Ctrl+Shift+B first, then disconnect the GUI from COM6.
The dedicated efficiency mode holds a 27 V input reference at 300 kHz, with P&O disabled.
It uses auto-mode INA228 averaging (1052 us conversions, 16 averages, 33.664 ms
per cycle) and records at 25 Hz. PI uses fresh averaged feedback, limiting duty
changes to one unit (0.1 percentage point) per 40 ms observation; at >=8.5 A it
backs off two units. Existing hard limits and hardware faults remain active.
Firmware timeout is 600 s. The script warms at 8 A for 60 s, then visits
76 levels from 8 to 0.5 A. Each 2.5 s hold reserves 1 s settling, 1 s averaging
and 0.5 s for VISA timing. Total source time is 250 s, plus baseline/shutdown.
The fixed-voltage test uses target +3 V compliance, capped at 32 V (30 V for
the 27 V target); this leaves margin below the firmware's 35 V input guard.
Input regulation relies on current-limit
operation. Remove the parallel dark panel with the supply off for this test.

Analysis starts each window 1 s after setpoint verification and excludes windows
that cannot finish before the next command or shutdown. CSV includes mean input
voltage/current and peak voltage-reference error for checking regulation; a
one-second delay alone does not certify settling. Raw data is retained.
Replay reads the saved settings; plots are PNG only. Ctrl+C requests PWM STOP
and PSU OFF. Frequency is still a firmware label, not telemetry readback.
The capture metadata identifies the averaged sensor configuration. Sensor-averaged
samples are retained in measure.csv; they are not unfiltered ADC observations.

Efficiency repeat after warm-up (300 kHz firmware, channel A):

```powershell
uv run --project tools --locked python tools/measure_efficiency.py --port COM6 --kind continuous --frequency-khz 300 --warmup-seconds 300
```

This holds the PSU current limit at 8 A for 300 s, then sweeps 8 to 0.5 A
for 600 s at 35 V compliance, with no final hold. Capture includes warm-up,
but the efficiency curve uses only the descending sweep, in 5 s bins.
Results are under captures/measure_effiency/300kHz/continuous; replay reads
the saved warm-up metadata. The frequency flag labels the capture; it does
not flash or change the firmware frequency. Current mode_measure source is
300 kHz. Disconnect other COM6 clients before running. Ctrl+C requests PSU
OFF and MCU STOP through the existing combined runner.
Host verification: profile timing/limits, warm-up exclusion on replay and
invalid warm-up rejection pass. No powered run performed for this change.

## Five-panel sunlight validation

Build/flash the updated Release firmware first (Ctrl+Shift+B), then disconnect
the GUI/serial console and run:

```powershell
uv run --project tools --locked python tools/measure_solar_five.py --port COM6 --sweep-min-v 10 --sweep-seconds 30 --run-seconds 60
```

No PSU or scope is used. All five channels use normal INA228 averaging.
The firmware waits 2 s with PWM off, sweeps duty from zero toward 70% over
30 s, stops each channel when its measured input reaches 10 V, then waits
2 s for recovery and runs actual mode_auto for 60 s. A 200 ms endpoint hold
allows averaged readings to settle. Total nominal duration is 94.2 s.
Each fresh observation permits at most one duty unit upward. Sweep duty
is not MPPT control: it traverses the curve; the subsequent tracking phase
uses the existing auto controller (currently Kp0.001/Ki0.15, normal 40 ms
feedback, 100 ms minimum P&O interval). Switching frequency is retained
(default 300 kHz), not read back by the script.

A channel starting below the requested minimum is marked limited/skipped.
A channel that cannot reach 10 V before the time/duty limit is also marked
limited. A 70% duty ceiling may prevent reaching 12 V at the connected bus
voltage; curves only show measured coverage. The wrapper preserves hardware
faults and checks finite/fresh telemetry on every channel, 35 <= bus <50.4 V,
input <35 V, output <50.4 V, input <9.5 A, output <8 A, and reverse currents
above -10 A. It requires <=0.5 A input/output per channel before starting.
STOP/Ctrl+C stops all five PWM outputs; a terminal status with zero running
bits confirms shutdown. Firmware has its own total-duration timeout.

Timestamped folders under captures/solar_five contain:
- telemetry.csv and serial.bin: normal ordered stream snapshots and raw bytes.
- channel_a_iv.csv through channel_e_iv.csv: per-channel partial sweep points.
- solar_iv.png and solar_pv.png: five I-V/P-V sweeps with matching-color active MPPT points; stars mark sampled sweep peaks.
- solar_active_region.png: per-channel I-V and P-V sweep curves with auto switching points overlaid.
- channel_a_active.csv through channel_e_active.csv: plotted auto operating points.
- solar_mppt.png: five-channel voltage, current and power during auto operation.
- run.json and channels.json: completion, shutdown, coverage and switching evidence.

The normal stream repeats 40 ms sensor observations at 5 ms intervals; plots
select approximately 40 ms observations, without extra smoothing. Sensor
readings are averaged, not simultaneous raw ADC conversions. The sweep and
MPPT phases occur at different times, so changing sunlight can shift their
power and voltage. These plots do not establish tracking efficiency.
Firmware/host tests and Debug/Release builds pass; this mode has not yet
been flashed or verified on five powered panels (COM6 unavailable at delivery).

## Long solar tracking without a sweep

```powershell
uv run --project tools --locked python tools/measure_solar_tracking.py --port COM6 --duration-seconds 1200
```

Runs all five channels in ordinary auto for 20 minutes (the default), without
a sweep, PSU or scope. Disconnect other serial clients first. Ctrl+C stops
early and saves partial data. Existing auto firmware is used unchanged.
STOP is sent on completion, interruption or capture failure; normal auto has
no shutdown acknowledgement, so the script does not claim confirmed shutdown.

`captures/solar_tracking/<timestamp>_solar_tracking` contains `telemetry.csv`,
`serial.bin`, `run.json`, `solar_tracking.png`, `solar_energy.png` and
`energy.json`. Plots show each panel's input voltage/current/power, total input
power, and cumulative panel-side energy. Energy uses trapezoidal integration
of all snapshots, excluding intervals longer than 0.5 s and reporting omitted
time. Plots display up to ten samples per second without additional smoothing.
Irradiance is not measured; these are electrical responses to changing sunlight.

## Long solar tracking without a sweep

```powershell
uv run --project tools --locked python tools/measure_solar_tracking.py --port COM6 --duration-seconds 1200
```

Runs all five channels in ordinary auto for 20 minutes (the default), without
a sweep, PSU or scope. Disconnect other serial clients first. Ctrl+C stops
early and saves partial data. Existing auto firmware is used unchanged.
STOP is sent on completion, interruption or capture failure; normal auto has
no shutdown acknowledgement, so the script does not claim confirmed shutdown.

`captures/solar_tracking/<timestamp>_solar_tracking` contains `telemetry.csv`,
`serial.bin`, `run.json`, `solar_tracking.png`, `solar_energy.png` and
`energy.json`. Plots show each panel's input voltage/current/power, total input
power, and cumulative panel-side energy. Energy uses trapezoidal integration
of all snapshots, excluding intervals longer than 0.5 s and reporting omitted
time. Plots display up to ten samples per second without additional smoothing.
Irradiance is not measured; these are electrical responses to changing sunlight.

## Channel A shade/unshade recovery

Flash Release first (Ctrl+Shift+B) and disconnect other clients from COM6:

```powershell
uv run --project tools --locked python tools/measure_mpp_recovery.py --port COM6 --sweep-min-v 10 --sweep-seconds 30
```

Only channel A operates; B-E remain disabled. No PSU or scope is used.
Leave the panel unshaded for the initial 30 s I-V sweep and 10 s auto baseline.
When prompted, shade the panel and press Enter. After 30 s, the script prompts
you to unshade and press Enter, records another 30 s, then stops. Recording
continues while waiting for Enter. Each prompt times out after 60 s; firmware
also limits the auto phase to 240 s. Ctrl+C requests shutdown and retains data.
The sweep targets 10 V but may stop earlier at the converter duty limit.

Timestamped folders under `captures/mpp_recovery` contain raw telemetry,
`initial_iv.csv`, `recovery_points.csv`, `events.json`, and run metadata.
`recovery_iv_pv.png` overlays baseline, shaded and recovery operation on the
initial unshaded curves. `recovery_timeseries.png` shows input voltage, current
and power over time. Markers indicate Enter confirmations, not exact physical
shading times; manual-transition intervals remain visible in gray. The initial
unshaded curve is not the shaded panel's I-V curve. PNG only; no SVG generated.

Targeted tests and Debug/Release builds pass; not yet flashed or solar-tested.


## Single-channel output CV test

Captures default to timestamped folders under `captures/cv_test/`.

For a 4 A -> 2 A -> 4 A disturbance test, use `--bump --seconds 60`.
The PSU steps down at 15 s and returns to 4 A at 20 s, holding through the
requested total duration (60 s in this example), with the same CV target
and 35 V compliance. Bump duration must exceed 20 s. Normal completion restores the
4 A setting before PWM and PSU shutdown; raw data and all three verified
source steps are saved in the same capture folder.

`mode_single_channel_mpp_cv` implements output CV with a fixed input-voltage floor on channel A.
The PSU-controlled runner defaults to a 43.3 V reference for the battery test:

```powershell
uv run --project tools --locked python tools/measure_mpp_cv.py --port COM6 --target 43.3 --seconds 120
```

Flash the new firmware first and close other COM6 users. The runner waits for telemetry and target acknowledgement with the PSU off,
then sets/verifies 35 V and an 8 A current limit, enables the PSU and releases
PWM startup. These settings do not force CC if the converter draws less than
8 A; the actual PSU mode is recorded. The PSU is in parallel with the panel.
`--seconds` is the PSU-on hold, including startup (5..570 s). On normal completion
MCU STOP/END is confirmed before PSU OFF; faults, exceptions and Ctrl+C also
request shutdown and attempt verified PSU OFF. The panel remains connected.
`--resource` optionally selects the VISA instrument. `--output` is a parent
directory for timestamped capture folders with MCU and PSU data plus run.json.
The existing PWM frequency is retained. B-E stay stopped. STOP, faults and the
600 s firmware timeout stop PWM and restore normal INA telemetry.

Feedback is channel A's output INA voltage, not the separate bus ADC. Kp=0.004
and Ki=0.60 are four times the original CV gains; control uses fresh fast samples
at most once per ms. Flash the matching firmware before recording a new run.
Fast INA acquisition uses 50 us bus/shunt conversions without averaging and
retains the existing raw MPM1 stream (actual rate is reported in measure.json).
CSV/raw BIN, voltage/current/power/duty plots, and 25 Hz MPD1 diagnostics are
saved together. In this mode MPD1 target/error refer to output voltage;
error = target minus measured output, and decisions counts reference changes.
Input-voltage feed-forward uses the ideal CCM boost estimate
`Dff = clamp(1000*(1 - Vin/Vtarget), 0, 700)`, plus PI correction. The correction
is seeded to cancel Dff at startup, so total duty begins at zero. PI bounds
and actuator tracking apply to the combined duty, through the existing ramp.
This model does not guarantee that the panel has enough power for the target.
An input PI (Kp=0.004, Ki=0.60, error=Vin-25 V) requests a second duty;
the lower request wins. The 25 V reference is a compile-time test assumption
(`MPP_CV_VIN_FLOOR_MV`), not an identified MPP or a hard voltage clamp.
The inactive controller tracks selected/applied duty to prevent windup.
MPD1 bits 5/6 and CSV columns `input_limited`/`current_backoff` identify
input-loop selection and the existing current backoff respectively.
There is no MPPT, charge termination, or MPPT/CV hysteresis yet.

Reference range is 5..50 V; both bus and output trip at 50.4 V. The 70% duty
ceiling requires Vin >= 0.30*target + 0.5 V before starting (14.9 V at 48 V).
Startup also needs Vin >=25.5 V (25 V floor +0.5 V), Vin+0.5 V <= target and two seconds within a
0.2 V input window. PWM starts at zero with the existing 1 duty-unit/ms ramp.
The runner aborts if switching does not begin within 30 s of start acceptance.
The 9.5 A software input-current trip was removed for this CV mode; hardware
OCP remains active. The existing 8.5 A duty backoff, 8 A output-current trip
and -10 A reverse-current trips remain.
A connected battery must approach the reference to demonstrate CV regulation;
this boost stage cannot pull a battery already above 48 V down to 48 V.
These software checks do not establish closed-loop stability on hardware.

Protocol: `mpp_cv` 0x18 has no payload; `mpp_cv_target` 0x19 carries uint16
millivolts, little endian. Existing `measure_start` releases startup. MPM1
non-IV flag 8192 identifies this mode. Target acknowledgement precedes release.

## Combined single-channel MPPT/CV transition test

`mode_single_channel_mppt_cv` is separate from the unchanged `mpp_cv` baseline.
It defaults to48 V output regulation, enters CV at output INA >=48 V,
and resumes MPPT at <=47 V. Targets are limited to
5..50 V. Before CV, the input PI owns duty; the output PI tracks it. In CV,
the lower of output-CV and input-PI duty wins. Transfers track applied duty.
Output PI gains are Kp=.002/Ki=.30; input PI gains remain .004/.60.
Input-voltage feed-forward uses a five-fresh-control-sample moving average.

P&O replaces the baseline's fixed25 V input reference: seed measured Vin,
100 mV perturbations, at most50 Hz, with10 ms blanking and10 ms settled power
averaging (+/-75 mV arrival and100 mV peak-to-peak stability). Input-reference
bounds are max(2 V,0.30*output_target+0.5 V)..30.5 V. P&O pauses when CV or current
backoff curtails duty and during actuator tracking. The CV phase holds the
input reference; phase changes reset the power comparison and averaging window.
CV exit reseeds from measured Vin within the same search bounds.

After flashing the new Release image, close other COM6 users and run:

```powershell
tools/.venv/Scripts/python.exe tools/measure_mppt_cv.py --port COM6 --target 48 --current 4 --seconds 300
```

The runner verifies the48 V reference before enabling the35 V/4 A PSU and
releasing gated startup. `--current` accepts >0..8 A; `--seconds` accepts5..3570 s,
with an independent3600 s firmware timeout. `--after-cv 60` ends the final
source hold60 s after the first raw CV-phase record; `--seconds` is then the
maximum duration. A time-limit exit before completing that hold is incomplete.
`--no-plots` defers large plot generation for long captures. A completed capture need
not contain a transition: the battery may not reach48 V within that duration.
Results go to `captures/mppt_cv_test`. STOP/END precedes PSU OFF on normal exit.
The50.4 V fault ceiling,70% duty ceiling,8.5 A duty backoff and other existing
CV test guards remain. The selected PWM frequency is retained; B-E stay off.

Protocol: `mppt_cv`0x1A, `mppt_cv_target`0x1B (uint16 mV little endian), existing
`measure_start` release. Raw MPM1 bit14 identifies this non-IV mode; bit15 is
CV phase. MPD1 target/error describe output CV, compared_target_mv/input_target_mv
carry the current input reference, decisions counts P&O updates, power is live
input power. Diagnostic bit7=CV phase, bit11=phase transition; bits5/6 retain
input-loop/current limiting. CSV exposes `cv_phase`, `phase_transition`, and
`input_target_mv`; run.json records transition timestamps in MCU and host time.

Verified with native firmware and mocked serial/PSU tests, plus Debug/Release
builds. The corrected handover was bench-tested at46.5 V with a180 s CV hold:
10,297 P&O updates before CV, then a frozen search during CV. That capture
used the former50 mV early-entry margin; exact-target entry is host-tested and
built but has not yet been reflashed or bench-tested. See
`captures/mppt_cv_test/target_46p5V_handover_fixed` and `.agents/workflow.md`.
Earlier45/45.5 V captures had no accepted P&O updates and remain CV evidence
only. Active searching is demonstrated by the new capture; absolute tracking
efficiency still requires an independently measured source curve.

For a CV taper test, add `--stop-current 0.5 --after-cv 1200`: after the first
firmware CV entry, stop normally when output INA current stays below0.5 A for
one second, or1200 s elapse, whichever comes first. The one-second dwell resets
on a sample gap, invalid/non-switching sample, leaving CV, or current >=0.5 A.
`run.json` records `stop_reason`, `cv_stop_condition_met`, and termination settings.
The overall `--seconds` limit and firmware watchdog still apply.
