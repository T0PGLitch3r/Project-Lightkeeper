# AMD's driver and its fault

On a Radeon RX 9000 card the game ended in Haven with exit code 49374 (2026-12-28): `amdvlk64.dll` damages its own memory while it builds a pipeline. Nobody outside the
driver can mend that. `loader/src/driver_guard.c` does what helps, and only on AMD cards:

1. It asks the driver for its older shader compiler (`AMD_ENABLE_LLPC=0`, for this process only). `--amd-llpc` leaves the choice to the driver.
2. Pipelines are built one at a time.
3. What an earlier run left in the game's pipeline cache is not given to the driver.
4. A fault while a pipeline is built is caught. Its shaders go to `runtime\driver_crash`, and the game gets one that draws nothing in its place.

`--no-driver-guard` turns all of it off; `--driver-guard` turns 2 to 4 on for other cards. With it the game has run on the card that had the fault.
