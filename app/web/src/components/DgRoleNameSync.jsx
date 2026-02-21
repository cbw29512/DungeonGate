import { useEffect, useRef } from "react";
import { useRoomContext } from "@livekit/components-react";
import { dgApiJson } from "../lib/dgApi";

function buildDisplayName(role, username, character_name) {
  const cn = (character_name || "").trim();
  if (role === "dm") return `DM — ${username}`;
  if (role === "player") return `Player — ${cn || username}`;
  return `${(role || "user").toUpperCase()} — ${username}`;
}

export default function DgRoleNameSync() {
  const room = useRoomContext();
  const ran = useRef(false);

  useEffect(() => {
    if (!room || ran.current) return;
    ran.current = true;

    (async () => {
      try {
        const me = await dgApiJson("/auth/me");
        const displayName = buildDisplayName(me.role, me.username, me.character_name);
        const meta = JSON.stringify({
          role: me.role,
          username: me.username,
          character_name: me.character_name || "",
        });

        // Try to broadcast a nice label to everyone
        try {
          if (room.localParticipant && typeof room.localParticipant.setName === "function") {
            await room.localParticipant.setName(displayName);
          }
        } catch {}

        // Metadata is a solid backup (and useful later for badges/colors)
        try {
          if (room.localParticipant && typeof room.localParticipant.setMetadata === "function") {
            await room.localParticipant.setMetadata(meta);
          }
        } catch {}
      } catch (e) {
        // If this fails, we don't want to break the room
        // (auth/me might fail if token expired)
        // The RequireRole guard should handle redirects anyway.
      }
    })();
  }, [room]);

  return null;
}