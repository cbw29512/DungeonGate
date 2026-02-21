# DungeonGate ports (dev)

- Web UI: http://localhost:3000
- API:    http://localhost:8000
- LiveKit WS: ws://localhost:7880
- LiveKit RTC:
  - TCP: 7881
  - UDP: 7882
  - UDP range: 50000-50100

For Internet play you'll need port-forwarding (or a tunnel) for:
- 3000/tcp (web)
- 8000/tcp (api)
- 7880/tcp (livekit signaling)
- 7881/tcp (optional)
- 7882/udp and 50000-50100/udp (media)