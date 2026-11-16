"""WaveSurfer 3024 screenshot capture for the short MPPT current-step profile."""

import json
from pathlib import Path
import time

import pyvisa


class WaveSurfer:
    def __init__(self, manager, instrument, identity):
        self.manager, self.instrument, self.identity = manager, instrument, identity
        self.armed_at = None
        self.settings = {}
        self.owns_manager = True
        self.trigger_requested_at = None

    @classmethod
    def open(cls, resource=None, *, manager=None):
        owns_manager = manager is None
        if manager is None:
            manager = pyvisa.ResourceManager()
        instrument = None
        try:
            if resource is None:
                candidates = [r for r in manager.list_resources("USB?*::INSTR")
                              if "::0X05FF::0X1023::" in r.upper()]
                if len(candidates) != 1:
                    raise RuntimeError(f"Expected one WaveSurfer USB scope, found {candidates}")
                resource = candidates[0]
            instrument = manager.open_resource(resource, timeout=10000,
                                               write_termination="\n", read_termination="\n")
            identity = instrument.query("*IDN?").strip()
            if "LECROY,WS3024," not in identity.upper():
                raise RuntimeError(f"Unsupported scope: {identity}")
            scope = cls(manager, instrument, identity)
            scope.owns_manager = owns_manager
            return scope
        except BaseException:
            if instrument is not None:
                instrument.close()
            if owns_manager:
                manager.close()
            raise

    def query(self, command):
        reply = self.instrument.query(command).strip()
        # Accept both CHDR ON and OFF without changing the user's header setting.
        prefix = command.split(" ")[0].rstrip("?")
        return reply[len(prefix):].strip() if reply.startswith(prefix + " ") else reply

    def arm(self, duration_s):
        # 20 s total = 2 s pretrigger + 18 s posttrigger; reserve 2 s after profile.
        if not 0 < duration_s <= 16:
            raise ValueError("Scope option supports source profiles up to 16 seconds")
        self.instrument.write("TRMD STOP")
        self.query("CMR?")
        self.query("EXR?")
        commands = [
            'VBS \'app.Acquisition.Horizontal.SampleMode = "RealTime"\'',
            "TDIV 2S", "MSIZ 10MA", "TRDL -8S",
            # 0.1 V/A: 500 mV/div = 5 A/div; enlarge only the filtered F1 trace.
            "C2:ATTN 1", "C2:CPL D1M", "C2:VDIV 500MV", "C2:OFST -1.2V", "C2:TRA ON",
            # User's x1 voltage probe: 15 V lies between PSU-off and the ~30 V input.
            "C1:ATTN 1", "C1:CPL D1M", "C1:VDIV 10V", "C1:OFST -20V", "C1:TRA ON",
            # User's x1 C3 probe now measures the output bus (up to 50 V).
            "C3:ATTN 1", "C3:CPL D1M", "C3:VDIV 1V", "C3:OFST -49V", "C3:TRA ON",
            "TRSE EDGE,SR,C1,HT,OFF", "C1:TRSL POS", "C1:TRLV 15V", "C1:TRCP DC",
            "C4:TRA OFF",
            "BWL C1,20MHZ,C2,20MHZ,C3,20MHZ,C4,20MHZ",
            'F2:DEF EQN,"ERES(C2)",BITS,3', "F2:TRA OFF",
            'F1:DEF EQN,"ERES(F2)",BITS,3', "F1:TRA ON",
            'VBS "app.Math.F1.Zoom.HorScale = 2"',
            'VBS "app.Math.F1.Zoom.HorCenter = 8"',
            'VBS "app.Math.F1.Zoom.VerScale = 0.02"',
            'VBS "app.Math.F1.Zoom.VerCenter = 0.04"',
        ]
        for command in commands:
            self.instrument.write(command)
        self.settings = {q: self.query(q) for q in [
            "TDIV?", "TRDL?", "MSIZ?", "TRSE?", "C1:TRLV?", "BWL?",
            "C1:ATTN?", "C1:VDIV?", "C1:OFST?", "C1:CPL?",
            "C3:ATTN?", "C3:VDIV?", "C3:OFST?", "C3:CPL?",
            "C2:ATTN?", "C2:VDIV?", "C2:OFST?", "C2:CPL?",
            "F1:DEF?", "F2:DEF?",
            "C4:ATTN?", "C4:VDIV?", "C4:OFST?", "C4:CPL?", "C4:TRA?",
        ]}
        if int(self.query("CMR?")) or int(self.query("EXR?")):
            raise RuntimeError("Scope rejected capture configuration")
        if ("ERES(F2)" not in self.settings["F1:DEF?"]
                or "ERES(C2)" not in self.settings["F2:DEF?"]):
            raise RuntimeError("Filtered C2 math trace did not apply")
        if self.query('VBS? "return=app.Acquisition.Horizontal.SampleMode"') != "RealTime":
            raise RuntimeError("Scope is not in real-time acquisition mode")
        self.query("INR?")  # Clear old completion events before arming this run.
        self.instrument.write("TRMD SINGLE")
        self.armed_at = time.monotonic()
        deadline = self.armed_at + 10
        # WS3024 firmware 9.6 lacks IsTriggerReady. INR bit 13 reports armed;
        # allow a full 20 s record to fill after this indication. On this firmware,
        # an early force trigger at 2.1 s did not yield a completed acquisition.
        while True:
            state = int(self.query("INR?"))
            if state & 1:
                raise RuntimeError("Scope acquired before the PSU profile")
            if state & 8192:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError("Scope did not report armed; PSU profile not started")
            time.sleep(0.1)
        time.sleep(21)
        if int(self.query("INR?")) & 1 or self.query("TRMD?") != "SINGLE":
            raise RuntimeError("Scope triggered before the PSU profile; check C1 voltage trigger")
        # Start a timed record immediately before the runner enables the PSU.
        # Do not depend on the probe signal crossing a hardware trigger threshold.
        self.instrument.write("FRTR")
        self.trigger_requested_at = time.monotonic()

    def save_capture(self, folder):
        folder = Path(folder)
        metadata = {"identity": self.identity, "resource": self.instrument.resource_name,
                    "complete": False, "settings": self.settings,
                    "c4_enabled": False,
                    "c2_current_probe_v_per_a": 0.1,
                    "current_conversion": "C2 volts / 0.1 = amperes",
                    "trigger": "Software force trigger immediately before PSU profile; -2 to +18 s",
                    "trigger_requested_monotonic_s": self.trigger_requested_at,
                    "alignment": "Scope hardware trigger and MCU clock are not synchronized"}
        try:
            if self.armed_at is None:
                raise RuntimeError("Scope was not armed for this run")
            deadline = time.monotonic() + 25
            acquired = False
            while True:
                acquired |= bool(int(self.query("INR?")) & 1)
                if acquired and self.query("TRMD?") == "STOP":
                    break
                if time.monotonic() >= deadline:
                    metadata["timeout_trigger_mode"] = self.query("TRMD?")
                    metadata["new_acquisition_seen"] = acquired
                    raise TimeoutError("No completed new scope acquisition; screenshot not saved")
                time.sleep(0.2)
            # Never force a trigger here: that could substitute a post-run/old trace.
            # Firmware 9.6 rescales F1 when the new record arrives. Set its display
            # after acquisition and allow the 10 Mpoint ERes display to finish.
            for name, value in [("HorScale", 2), ("HorCenter", 8),
                                ("VerScale", 0.02), ("VerCenter", 0.04)]:
                self.instrument.write(f'VBS "app.Math.F1.Zoom.{name} = {value}"')
            time.sleep(10)
            self.instrument.write("HCSU DEV,PNG,DEST,REMOTE,AREA,DSOWINDOW")
            self.instrument.write("SCDP")
            termination = self.instrument.read_termination
            try:
                self.instrument.read_termination = None
                raw = self.instrument.read_raw()
            finally:
                self.instrument.read_termination = termination
            start = raw.find(b"\x89PNG\r\n\x1a\n")
            end = raw.find(b"IEND\xaeB`\x82", start)
            if start < 0 or end < 0:
                raise RuntimeError("Scope returned an incomplete PNG")
            (folder / "scope.png").write_bytes(raw[start:end + 8])
            metadata.update(complete=True, screenshot="scope.png")
            return metadata
        except BaseException as error:
            metadata["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            (folder / "scope.json").write_text(json.dumps(metadata, indent=2) + "\n")

    def close(self):
        try:
            if self.armed_at is not None:
                self.instrument.write("TRMD STOP")
        finally:
            try:
                self.instrument.close()
            finally:
                if self.owns_manager:
                    self.manager.close()

