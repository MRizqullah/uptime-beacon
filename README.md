# uptime-beacon

External liveness beacon for the home laptop (the Hermes gateway host).

- The laptop's systemd user timer pushes a heartbeat to the `hb` branch every
  2 minutes (`heartbeat_push.sh` on the laptop, repository `~/.hermes/state`).
- This repo's GitHub Actions workflow (`beacon-check`, every 5 minutes) reads
  `hb.txt` on `hb`; when the last beat is older than 15 minutes it messages the
  owner on Telegram (one alert per hour while down, one recovery message).

Used because the Oracle Cloud free-tier VM that hosted Uptime Kuma (the
previous external vantage point) is terminated and its relaunch is stuck on
`Out of host capacity`. No secrets live in the repo; the Telegram bot token and
chat id are Actions secrets.
