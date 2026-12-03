# CGNIX add-on profiles

Add-on profiles describe hardware attached to a base board through a connector, cable, bus or expansion interface. They do not own base-board GPIO numbers. The composed target binds add-on signals to board connector nets and then to SoC resources.

Each add-on profile should describe:
- manufacturer, exact part/module, revision and source documents;
- device identity and supported interfaces;
- required signals, direction, electrical levels and power;
- optional signals and operating modes;
- timing, geometry, protocol and configuration requirements;
- driver/binding identity, if a CGNIX implementation exists;
- evidence maturity and known quirks.

A profile may describe useful hardware before CGNIX has a driver. The build report must distinguish profile availability from driver implementation and build inclusion.

Board-integrated devices (such as the YD-ESP32-23 onboard RGB LED and USB bridge) belong in the board profile, not here.
