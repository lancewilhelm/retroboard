# Roadmap

**The goal:** a Pi with a 64x32 panel starts into a rotation of useful apps, is controlled from a phone at home, and survives restarts and network outages. Anyone can write an app on a normal computer, with a simulated panel. The first version is for personal use.

| Step | State |
|---|---|
| Simulated panel that shows the same frames as the real one | Done |
| App platform: declared settings, background data, reload on save, error reports | Done |
| Clock, weather, ticker, message and stars | Done |
| First run on a real Pi and panel ([instructions](PI.md)) | **Next** |
| Keep the last data over a restart, so that the apps have something to show offline | Planned |
| Release: license, tests on GitHub, version number | Planned |

**Not planned for the first version:** an app store, several boards, accounts, Docker, and running each app in its own process. Because of the last one, an app whose `draw` never returns stops the board until a restart.
