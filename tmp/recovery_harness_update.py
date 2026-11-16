from pathlib import Path
p=Path('tools/tests/solar_five_harness.c');s=p.read_text().replace('  puts("Solar sequence checks passed");','''  setup();mode_solar_five_end();
  assert(mode_solar_five_configure_channels(10000,30,1,1));
  channels[4].telem.valid=false;
  assert(mode_solar_five_begin()==MODE_INIT_OK);step(2000);
  assert(channels[0].pwm.op_state==PWM_STATE_RUNNING);
  for(unsigned i=1;i<5;i++)assert(channels[i].pwm.op_state==PWM_STATE_STOPPED);
  step(30200);step(2000);assert(auto_started==1);
  mode_solar_five_service(true);
  assert(!mode_solar_five_configure_channels(10000,30,1,0));
  assert(!mode_solar_five_configure_channels(10000,30,1,32));
  puts("Solar sequence checks passed");''');p.write_text(s)
