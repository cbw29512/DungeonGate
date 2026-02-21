import React from 'react'
import { Routes, Route, Link, useNavigate } from 'react-router-dom'
import Home from './pages/Home.jsx'
import Room from './pages/Room.jsx'
import { setToken } from './api.js'
import Index from "./pages/Index.jsx";
import RequireRole from "./components/RequireRole.jsx";
import "./styles/dg-livekit.css";
import Admin from "./pages/Admin.jsx";

export default function App() {
  const nav = useNavigate()

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="logo">DG</div>
          <div>
            <div className="title">DungeonGate</div>
            <div className="sub">Voice-only tabletop rooms + transcription</div>
          </div>
        </div>

        <nav className="nav">
          <Link to="/">Home</Link>
          <button
            className="ghost"
            onClick={() => {
              setToken('')
              nav('/')
            }}
          >
            Logout
          </button>
        </nav>
      </header>

      <main className="main">
        <Routes>
          <Route path="/login" element={<Home />} />
          <Route path="/admin" element={<RequireRole allow={["admin"]}><Home /></RequireRole>} />
          <Route path="/dm" element={<RequireRole allow={["dm"]}><Home /></RequireRole>} />
          <Route path="/player" element={<RequireRole allow={["player"]}><Home /></RequireRole>} />
          <Route path="/room/:room" element={<RequireRole allow={["dm","player"]}><Room /></RequireRole>} />
          <Route path="/" element={<Index />} />
          <Route path="/room/:sessionId/:participantId" element={<Room />} />
        </Routes>
      </main>

      <footer className="footer">
        <span>Single-folder portable build ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¢ LAN or Internet</span>
      </footer>
    </div>
  )
}