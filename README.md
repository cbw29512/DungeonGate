# Dungeon Gate (Portable)

Single-folder, self-hosted, voice-only (Discord-style) tabletop session app with built-in AI transcription.

## Folder rules
- Everything lives under this folder.
- Runtime state lives in .\data\
- Secrets live in .\config\ (not committed)
- Backups must include .\config\ + .\data\

## Next steps
1) We wire Auth (Admin sets DM + Player shared credentials).
2) We wire Voice (LiveKit + TURN) for LAN + Internet.
3) We wire Transcription worker (local faster-whisper) and recap generation.