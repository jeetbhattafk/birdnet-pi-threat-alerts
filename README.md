# BirdNET-Pi Threat Priority and Noise-Aware Alert Extension

This repository contains the custom Raspberry Pi extension developed for the BirdNET-Pi final project. The base BirdNET-Pi installation performs acoustic bird detection. This extension monitors the BirdNET-Pi detection database, applies a rule-based species threat-priority layer, estimates audio reliability using FFmpeg volume analysis, logs each processed detection, and sends email alerts for selected high-priority detections.

## Project features

- Reads recent BirdNET-Pi detections from the local `birds.db` SQLite database.
- Classifies detections into `HIGH`, `MEDIUM`, `LOW`, or `IGNORE` using `priority_rules.json`.
- Estimates whether a detection clip is likely affected by wind/rain/background noise using FFmpeg `volumedetect`.
- Suppresses low-confidence noisy detections while allowing high-confidence noisy detections with a reliability label.
- Writes processed detections to `logs/alerts.csv`.
- Sends email alerts for configured priority levels.
- Keeps all credentials outside source code using template configuration files and environment variables.

## Repository layout

```text
birdnet-pi-threat-alerts/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   ├── monitor_config.template.json
│   ├── priority_rules.json
│   └── email_config.template.json
├── scripts/
│   ├── monitor_detections.py
│   ├── priority_engine.py
│   ├── noise_filter.py
│   ├── notifier.py
│   └── config_loader.py
├── docs/
│   └── setup_rpi.md
├── evidence/
│   └── README.md
├── app/
│   └── README.md
└── logs/
    └── .gitkeep
```

## Quick start on Raspberry Pi

1. Copy the template configuration files:

```bash
cp config/monitor_config.template.json config/monitor_config.json
cp config/email_config.template.json config/email_config.json
```

2. Edit the copied files for your Raspberry Pi paths and email settings:

```bash
nano config/monitor_config.json
nano config/email_config.json
```

3. Run the monitor in dry-run mode first:

```bash
python3 scripts/monitor_detections.py --dry-run --once
```

4. Run continuously after paths and email settings are verified:

```bash
python3 scripts/monitor_detections.py
```

## Security note

Do not commit real email passwords, app passwords, private keys, `birds.db`, MP3 recordings, or personal screenshots. The repository includes only templates and code. Put real credentials in `email_config.json` on the Raspberry Pi or provide them through environment variables.

## Current prototype status

The completed prototype uses an email-based alert pathway. Mobile/web app notification is treated as a future extension and is documented separately in `app/README.md`.
