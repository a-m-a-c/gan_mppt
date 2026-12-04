# GaN MPPT GUI

Requires Python 3.11+ and uv. Run from the repository root:

```powershell
uv sync --project tools --locked
uv run --project tools --locked python tools/gui/server.py --open
```

Open http://127.0.0.1:8000, select a serial port, and connect.
The GUI provides live telemetry, channel plots, commands, manual duty control,
and recording. Captures and exported plots go into the ignored `captures/` folder.
Pausing a plot freezes its display; recording and live acquisition continue.

Replay a capture without connecting hardware:

```powershell
uv run --project tools --locked python tools/gui/server.py --replay <csv> --speed 4 --open
```

`gui/` contains the application, serial protocol (`console.py`), plot export
(`iv_curve.py`), and browser assets. Dependencies are pinned in `uv.lock`.
