# Ar1thm3tic — Ubuntu FPS Optimizer

Native PyQt5 desktop app styled like Heroic Games Launcher. Applies real kernel, GPU, CPU, memory, I/O, and network optimizations to maximize FPS on Linux.

## Features

- **Game Library** — auto-detects games from Steam, Lutris, Heroic, and Flatpak
- **Game Booster** — one-click kernel optimizations (swappiness, THP, dirty pages, I/O scheduler, etc.)
- **System Monitor** — live CPU, RAM, temperature gauges and process management
- **JVM Flags** — optimal Minecraft Java 21 ZGC flags generator
- **FPS Presets** — Ultra Low → Overkill presets with 100+ optimizations
- **Game Deals** — curated deals from Steam, GOG, Epic

## Install

```bash
sudo dpkg -i ar1thm3tic_4.1.0_amd64.deb
sudo apt-get install -f   # install any missing dependencies
```

## Run

```bash
ar1thm3tic
```

## Dependencies

- Python 3.10+
- PyQt5
- psutil

## Running Tests

```bash
pip install pytest pytest-cov psutil
python -m pytest tests/ -v
python -m pytest tests/ --cov=src --cov-report=term-missing
```

## License

MIT
