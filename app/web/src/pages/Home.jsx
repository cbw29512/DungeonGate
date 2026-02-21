import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, setToken, getToken } from '../api.js'

function Card({ title, desc, children }) {
  return (
    <div className="card">
      <div className="cardTitle">{title}</div>
      <div className="cardDesc">{desc}</div>
      <div className="cardBody">{children}</div>
    </div>
  )
}

export default function Home() {
  const nav = useNavigate()

  const [err, setErr] = useState('')
  const [mode, setMode] = useState('player') // admin|dm|player

  const [adminPw, setAdminPw] = useState('')
  const [dmPw, setDmPw] = useState('')
  const [playerPw, setPlayerPw] = useState('')

  const [sessName, setSessName] = useState('Friday Night D&D')
  const [campaign, setCampaign] = useState('Curse of Strahd')
  const [expected, setExpected] = useState(6)
  const [dmName, setDmName] = useState('DM')

  const [playerName, setPlayerName] = useState('Player')
  const [sessions, setSessions] = useState([])

  async function refreshSessions() {
    try {
      const s = await api('/sessions/open')
      setSessions(s || [])
    } catch {
      setSessions([])
    }
  }

  useEffect(() => {
    // If already logged in, try showing sessions
    if (getToken()) refreshSessions()
  }, [])

  async function bootstrapAdmin() {
    setErr('')
    try {
      await api('/auth/bootstrap', {
        method: 'POST',
        body: JSON.stringify({ admin_password: adminPw })
      })
      alert('Admin initialized. Username is admin.')
    } catch (e) {
      setErr(e.message)
    }
  }

  async function login(username, password) {
    setErr('')
    const r = await api('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password })
    })
    setToken(r.token)
    await refreshSessions()
    return r
  }

  async function setCreds() {
    setErr('')
    try {
      await api('/admin/set-credentials', {
        method: 'POST',
        body: JSON.stringify({ dm_password: dmPw, player_password: playerPw })
      })
      alert('DM + Player passwords updated (usernames: dm, player).')
    } catch (e) {
      setErr(e.message)
    }
  }

  async function createSession() {
    setErr('')
    try {
      await login('dm', dmPw)

      const r = await api('/sessions/create', {
        method: 'POST',
        body: JSON.stringify({
          session_name: sessName,
          campaign,
          expected_players: Number(expected),
          dm_display_name: dmName
        })
      })

      nav(`/room/${created.room_name}`)
    } catch (e) {
      setErr(e.message)
    }
  }

  async function joinSession(sessionId) {
    setErr('')
    try {
      await login('player', playerPw)
      const r = await api('/sessions/join', {
        method: 'POST',
        body: JSON.stringify({
          session_id: sessionId,
          player_display_name: playerName
        })
      })
      nav(`/room/${created.room_name}`)
    } catch (e) {
      setErr(e.message)
    }
  }

  return (
    <div className="grid">
      <div className="left">
        <div className="switcher">
          <button className={mode==='admin'?'active':''} onClick={() => setMode('admin')}>Admin</button>
          <button className={mode==='dm'?'active':''} onClick={() => setMode('dm')}>DM</button>
          <button className={mode==='player'?'active':''} onClick={() => setMode('player')}>Player</button>
        </div>

        {err ? <div className="error">{err}</div> : null}

        {mode === 'admin' && (
          <Card
            title="Admin Setup"
            desc="Initialize admin once, then set DM + Player passwords (usernames: admin / dm / player)."
          >
            <div className="row">
              <label>Admin password</label>
              <input type="password" value={adminPw} onChange={e=>setAdminPw(e.target.value)} placeholder="min 8 chars" />
              <button onClick={bootstrapAdmin}>Initialize Admin</button>
            </div>

            <hr className="sep" />

            <div className="row">
              <label>DM password</label>
              <input type="password" value={dmPw} onChange={e=>setDmPw(e.target.value)} placeholder="min 8 chars" />
            </div>
            <div className="row">
              <label>Player shared password</label>
              <input type="password" value={playerPw} onChange={e=>setPlayerPw(e.target.value)} placeholder="min 8 chars" />
            </div>
            <button onClick={async()=>{ await login('admin', adminPw); await setCreds(); }}>Login as Admin + Save</button>
          </Card>
        )}

        {mode === 'dm' && (
          <Card
            title="Dungeon Master"
            desc="Log in as 'dm' (password set by Admin), create a session, then start voice."
          >
            <div className="row">
              <label>DM password</label>
              <input type="password" value={dmPw} onChange={e=>setDmPw(e.target.value)} />
            </div>

            <div className="row">
              <label>DM display name</label>
              <input value={dmName} onChange={e=>setDmName(e.target.value)} />
            </div>

            <div className="row">
              <label>Session name</label>
              <input value={sessName} onChange={e=>setSessName(e.target.value)} />
            </div>

            <div className="row">
              <label>Campaign</label>
              <input value={campaign} onChange={e=>setCampaign(e.target.value)} />
            </div>

            <div className="row">
              <label>Expected players (1-8)</label>
              <input type="number" min="1" max="8" value={expected} onChange={e=>setExpected(e.target.value)} />
            </div>

            <button onClick={createSession}>Create + Join Voice Room</button>
          </Card>
        )}

        {mode === 'player' && (
          <Card
            title="Player"
            desc="Log in as 'player' (shared password), pick a session, then join voice."
          >
            <div className="row">
              <label>Player shared password</label>
              <input type="password" value={playerPw} onChange={e=>setPlayerPw(e.target.value)} />
            </div>

            <div className="row">
              <label>Your display name</label>
              <input value={playerName} onChange={e=>setPlayerName(e.target.value)} />
            </div>

            <button onClick={async()=>{ await login('player', playerPw); await refreshSessions(); }}>
              Login + Refresh Sessions
            </button>

            <div className="list">
              {sessions.length === 0 ? <div className="muted">No open sessions yet.</div> : null}
              {sessions.map(s => (
                <div className="listItem" key={s.session_id}>
                  <div>
                    <div className="liTitle">{s.session_name}</div>
                    <div className="liSub">{s.campaign || 'â€”'} â€¢ expected {s.expected_players}</div>
                  </div>
                  <button onClick={() => joinSession(s.session_id)}>Join</button>
                </div>
              ))}
            </div>
          </Card>
        )}
      </div>

      <div className="right">
        <div className="panel">
          <div className="panelTitle">Notes</div>
          <ul>
            <li>Usernames are fixed: <b>admin</b>, <b>dm</b>, <b>player</b>. Admin sets passwords.</li>
            <li>Voice-only: publishing is restricted to <b>microphone</b> (no camera/screenshare).</li>
            <li>DM can mute/unmute participants from the Room screen.</li>
          </ul>
        </div>
      </div>
    </div>
  )
}
