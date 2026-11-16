from pathlib import Path
p=Path('firmware/Src/app/modes/mode_solar_five.c');s=p.read_text(encoding='utf-8-sig').replace('sys.vbus_mv >= 50000U','sys.vbus_mv >= 50400U').replace('t->vout_v >= 50 ||','t->vout_v >= 50.4f ||');p.write_text(s)
p=Path('firmware/Src/app/modes/mode_auto.c');s=p.read_text().replace('#define CV_THRESHOLD 50.0f','#define CV_THRESHOLD 50.4f').replace('#define ABS_THRESHOLD 50.0f','#define ABS_THRESHOLD 50.4f');p.write_text(s)
p=Path('tools/tests/solar_five_harness.c');s=p.read_text(encoding='utf-8-sig').replace('  puts("Solar sequence checks passed");','''  setup();sys.vbus_mv=50399;assert(step(40)==MODE_STATE_RUNNING);
  sys.vbus_mv=50400;assert(step(40)==MODE_STATE_FAULTED);
  setup();channels[2].telem.vout_v=50.39f;assert(step(40)==MODE_STATE_RUNNING);
  channels[2].telem.vout_v=50.4f;assert(step(40)==MODE_STATE_FAULTED);
  puts("Solar sequence checks passed");''');p.write_text(s)
p=Path('tools/README.md');s=p.read_text().replace('35 <= bus <50 V','35 <= bus <50.4 V').replace('input <35 V, output <50 V','input <35 V, output <50.4 V');p.write_text(s)
