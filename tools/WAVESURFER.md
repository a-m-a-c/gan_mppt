# WaveSurfer capture with the PSU profile

Latest display verification: `captures/20261106-191147-206752_measure_mppt_profile/`.
C3 is higher at 2 V/div, C2 is 500 mV/div, C4 is off, and F1 is a
3-bit ERes filtered C2 copy. Screenshot visually checked; run complete with
55861 MCU samples and 784 diagnostics, PSU OFF and MCU END confirmed.
Firmware 9.6 resets math zoom on new acquisition: the script restores F1's
2 s/div and 500 mV/div after acquisition and waits 10 s for display processing.
Six scope host tests pass.

Verified powered run: `captures/20261106-185736-217517_measure_mppt_profile/`.
The screenshot shows input voltage on C1, current steps on C2 and bus voltage
on C3. MCU recording: 55844 samples, 793 diagnostics, no sequence gaps or
CRC errors. PSU output-off and MCU END were confirmed. Earlier flat traces
were traced to disconnected C1/C2 probes and resolved by the user.

Connect the WS3024 by USBTMC. C2 now uses the user's current probe at
100 mV/A, with x1 scope attenuation, DC 1 Mohm, 500 mV/div (=5 A/div),
and -1.2 V offset. F1 uses 20 mV/div, centered at 0.04 V,
making its filtered steps twenty-five times taller than the raw C2 trace.
20 mV/div is 0.2 A/div at the previously stated 100 mV/A probe sensitivity;
it is 2 A/div if the probe is set to 10 mV/A. The probe setting needs
confirmation before assigning current units.
Display units remain volts;
divide C2 volts by 0.1 to obtain amperes. Zero the current probe before a run
and orient it so forward current reads positive. C1's x1 voltage probe is
configured voltage channel. C1 is set
to DC 1 Mohm, 10 V/div, -20 V offset. C4's differential probe is disabled.
C1 must measure the input voltage that rises from near zero to about 30 V.
C3 measures the output bus using the user's x1 probe: DC 1 Mohm,
2 V/div and -40 V offset, magnifying its transitions near the top of the grid.
C3 is no longer a shunt terminal. C4 is disabled. F1 now applies two
cascaded 3-bit ERes passes: hidden F2 = ERes(C2), F1 = ERes(F2).
The raw C2 trace is retained. The cascade was accepted by the connected scope
and visually checked on the existing stopped record; residual noise remains.
This is not a claim of six additional bits of resolution. ERes reduces bandwidth
and is intended here for the one-second current-step envelope.

From the repository root, with the GUI disconnected from COM6:

```powershell
uv run --project tools --locked python tools/measure_mppt_profile.py --port COM6 --profile tools/profiles/mppt_8_2_1s_5cycles_startup.csv --final-hold 1 --scope
```

Start with 8 A for five seconds to allow the firmware's two-second
input-voltage settling gate to complete. Then five down/up cycles:
2,8,2,8,2,8,2,8,2,8 A, one second each, then output off (15 seconds total).
The 2 A levels are not output-off intervals. The scope option is limited to source
profiles of at most 16 seconds.

The scope uses real-time single acquisition, 2 s/div, 10 Mpoint maximum,
2 seconds before and 18 seconds after a software trigger, and 20 MHz bandwidth
limits. C4 is off and F1 replaces the old C2-C3 subtraction. This is a long control-response
record, not a switching-edge measurement.

Allow about 21 seconds of scope preparation before the PSU starts. WS3024
firmware 9.6 does not implement IsTriggerReady; the script uses INR bit 13
and a full-record preparation delay. It clears old acquisition events,
and requires a new INR bit 0 event plus STOP before saving the screenshot.
After preparation, the runner sends FRTR immediately before starting the
PSU profile. It does not depend on C1 or C2 crossing an edge threshold.
The software-trigger host timestamp is saved in scope.json. A missed acquisition
produces scope.json with an error, not a successful old screenshot.

The existing timestamped capture folder also receives scope.png and
scope.json. The latter records probe scaling, scope configuration and
completion. Scope download happens after supply-off and MCU cleanup.
Scope and MCU clocks are not synchronized. This option saves a screenshot,
not raw scope waveform arrays. A scope error marks the combined run incomplete
while retaining the MCU and PSU files.

C2 is the primary current measurement. C4 current is voltage / 0.003 ohm.
At 8 A the shunt voltage is 24 mV;
the x50 probe outputs only 0.48 mV. Probe noise, offset and common-mode
rejection are not calibrated by this script. Do not infer precision from
the displayed scaling alone.

Live setup check on 2026-11-06: C4 clipped at 50 mV/div. At 500 mV/div,
the scope reported 0.507 V mean, 0.150 V minimum and 1.03 V maximum, all
probe-tip referred, while the agent did not run the PSU. The source of this
large offset/noise is unresolved; inspect probe power, zero adjustment and
connections before treating C4 as current. The wider scale preserves it
visibly rather than hiding it with an assumed zero correction.

Verification: 15 combined-run host tests and five scope tests pass. Live
WS3024 configuration, acquisition-completion detection and PNG transfer
were exercised with a forced scope-only test acquisition. No powered PSU
profile was run during those initial checks.

Powered verification (2026-11-06): the software-trigger revision completed
run 20261106-184928-118674, with 55508 MCU samples, 768 MPPT diagnostics,
confirmed PSU OFF and MCU END, and a fresh scope.png. The waveform descriptor
confirmed a -2 to +18 second record. PSU enable was 0.201 s after the software
trigger, and output-off was 15.140 s after it. However, C1 stayed within
approximately +/-0.33 V while the MCU reported active MPPT. The screenshot
transfer works, but scope signal connections still need checking. One UART
CRC error/sequence gap was reported; no firmware acquisition errors/drops.

## Auto-mode transition comparison

Use the actual auto controller with its normal 40 ms telemetry/PI updates,
100 ms minimum P&O interval and 16-average INA228 configuration:

```powershell
uv run --project tools --locked python tools/measure_auto_profile.py --port COM6 --profile tools/profiles/mppt_8_2_1s_5cycles_startup.csv --final-hold 1 --scope
```

This uses 30 V PSU compliance, five seconds at 8 A, then five 2/8 A cycles
with one-second holds. Auto mode retains the existing switching frequency
(firmware default 300 kHz) and controls all connected channels. No fast
measurement command is sent. Outputs are scope.png, scope.json, profile.csv,
telemetry.csv and run.json in a timestamped auto_profile folder. Telemetry is
host snapshots of the normal stream, not synchronized high-rate measurements.
STOP is sent before source-off on normal completion and in cleanup; source-off
is verified. Auto has no END acknowledgement, so the runner reports STOP sent,
not independently confirmed PWM shutdown. Ctrl+C invokes cleanup.

C3 range correction (2026-11-07): auto capture 20261107-113114-755466
uses C3 at 1 V/div, -49 V offset. The previous -40 V range clipped the bus
while switching. New acquisition reports C3 min48.40/max49.03 V with OK
status. scope_pulse_zoom.png retains the full-record upper grid with C3 and
shows filtered F1 at 200 ms/div, centered6.7 s, in the lower grid. PSU OFF
confirmed. The scope remains stopped on this pulse view.
