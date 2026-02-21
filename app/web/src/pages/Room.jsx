import React, { useEffect, useMemo, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api, getToken } from '../api.js'

import { LiveKitRoom, AudioConference, ControlBar } from '@livekit/components-react'
import DgRoleNameSync from "../components/DgRoleNameSync.jsx";

export default function Room() {
  const nav = useNavigate()
  const { sessionId, participantId } = useParams()

  const livekitUrl = import.meta.env.VITE_LIVEKIT_URL || 'ws://localhost:7880'

  const [err, setErr] = useState('')
  const [info, setInfo] = useState(null) // { token, room_name, display_name, ... }
  const [parts, setParts] = useState([])
  const [muting, setMuting] = useState({}) // pid -> bool

  const isLoggedIn = useMemo(() => !!getToken(), [])

  async function loadParticipants() {
    const list = await api(/sessions//participants)
    setParts(list || [])
  }

  async function loadToken() {
    const r = await api('/voice/token', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, participant_id: participantId })
    })
    setInfo(r)
  }

  useEffect(() => {
    (async () => {
      try {
        if (!isLoggedIn) throw new Error('Not logged in. Go back and log in first.')
        await loadToken()
        await loadParticipants()
      } catch (e) {
        setErr(e.message)
      }
    })()
  }, [sessionId, participantId])

  async function toggleMute(pid, muted) {
    try {
      setMuting(m => ({ ...m, [pid]: true }))
      await api('/voice/mute', {
        method: 'POST',
        body: JSON.stringify({ session_id: sessionId, target_participant_id: pid, muted })
      })
    } catch (e) {
      alert('Mute failed: ' + e.message)
    } finally {
      setMuting(m => ({ ...m, [pid]: false }))
    }
  }

  if (err) {
    return (
      <div className="card">
        <div className="cardTitle">Room</div>
        <div className="error">{err}</div>
        <button onClick={() => nav('/')}>Back</button>
      </div>
    )
  }

  if (!info) {
    return <div className="muted">Loading roomÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¦</div>
  }

  const myRole = (parts.find(p => p.id === participantId)?.role) || 'player'
  const canModerate = (myRole === 'dm')

  return (
    <div className="roomGrid">
      <div className="roomLeft">
        <div className="card">
          <div className="cardTitle">Voice Room</div>
          <div className="cardDesc">
            Session: <b>{sessionId}</b><br/>
            Room: <b>{info.room_name}</b><br/>
            You: <b>{info.display_name}</b>
          </div>

          <div className="livekit">
            <LiveKitRoom
              token={info.token}
              serverUrl={livekitUrl}
              connect={true}
              audio={true}
              video={false}
              data-lk-theme="default"
            >
              <DgRoleNameSync />
              <AudioConference />
              <ControlBar
                variation="minimal"
                controls={{
                  camera: false,
                  screenShare: false
                }}
              />
            </LiveKitRoom>
          </div>
        </div>
      </div>

      <div className="roomRight">
        <div className="card">
          <div className="cardTitle">Participants</div>
          <div className="cardDesc">DM can mute/unmute players.</div>

          <button onClick={loadParticipants}>Refresh</button>

          <div className="list">
            {parts.map(p => (
              <div className="listItem" key={p.id}>
                <div>
                  <div className="liTitle">{p.display_name} {p.id === participantId ? '(you)' : ''}</div>
                  <div className="liSub">{p.role}</div>
                </div>

                {canModerate && p.role === 'player' ? (
                  <div className="btnRow">
                    <button disabled={!!muting[p.id]} onClick={() => toggleMute(p.id, true)}>Mute</button>
                    <button disabled={!!muting[p.id]} onClick={() => toggleMute(p.id, false)}>Unmute</button>
                  </div>
                ) : null}
              </div>
            ))}
          </div>

          <hr className="sep" />

          <button className="ghost" onClick={() => nav('/')}>Leave Room</button>
        </div>
      </div>
    </div>
  )
}