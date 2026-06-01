# Raspberry Pi Setup Notes

These commands document the setup and validation workflow used for the BirdNET-Pi extension. They are intended for Raspberry Pi OS with BirdNET-Pi already installed.

## 1. System health checks

```bash
sudo apt update && sudo apt upgrade -y
hostname
ip addr
vcgencmd measure_temp
free -h
df -h
```

## 2. Audio input checks

List input devices:

```bash
arecord -l
```

Record a short test clip. Replace `[CARD]` and `[DEVICE]` with values from `arecord -l`:

```bash
arecord -D plughw:[CARD],[DEVICE] -f S16_LE -r 48000 -c 1 test.wav
aplay test.wav
```

## 3. BirdNET-Pi service checks

```bash
systemctl status birdnet* --no-pager
ps aux | grep -i birdnet
```

## 4. Install dependencies for this extension

```bash
sudo apt update
sudo apt install -y ffmpeg sqlite3 git
```

## 5. Run the extension

From the repository root:

```bash
cp config/monitor_config.template.json config/monitor_config.json
cp config/email_config.template.json config/email_config.json
nano config/monitor_config.json
nano config/email_config.json
python3 scripts/monitor_detections.py --dry-run --once
python3 scripts/monitor_detections.py
```

## 6. Inspect the BirdNET-Pi database schema

The default SQL query is a template. If your BirdNET-Pi database uses different table or column names, inspect the schema and update `config/monitor_config.json`.

```bash
sqlite3 /home/pi/BirdNET-Pi/scripts/birds.db ".tables"
sqlite3 /home/pi/BirdNET-Pi/scripts/birds.db ".schema detections"
```
