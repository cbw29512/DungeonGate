import React, { useEffect, useState } from "react";
import { dgApiJson } from "../lib/dgApi";

export default function Admin() {
  const [users, setUsers] = useState([]);
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [r, setR] = useState("player");
  const [cn, setCn] = useState("");
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");

  async function refresh() {
    setErr(""); setOk("");
    try {
      const out = await dgApiJson("/auth/users");
      setUsers(out.users || []);
    } catch (ex) {
      setErr(ex?.message || "Failed to load users");
    }
  }

  useEffect(() => { refresh(); }, []);

  async function create(e) {
    e.preventDefault();
    setErr(""); setOk("");
    try {
      await dgApiJson("/auth/users", {
        method: "POST",
        body: { username: u, password: p, role: r, character_name: cn },
      });
      setOk("User created.");
      setU(""); setP(""); setR("player"); setCn("");
      await refresh();
    } catch (ex) {
      setErr(ex?.message || "Create failed");
    }
  }

  return (
    <div style={{ maxWidth: 1000, margin: "20px auto", padding: 16 }}>
      <h2>Admin</h2>
      <p>
        Each person should have their own account so mic + transcript identity stays unique.<br/>
        Players should have a <b>Character Name</b> so tiles show: <b>Player — Character</b>.
      </p>

      <h3>Create user</h3>
      <form onSubmit={create} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}>
        <div>
          <label>Username</label><br />
          <input value={u} onChange={(e) => setU(e.target.value)} style={{ padding: 8, width: 200 }} />
        </div>
        <div>
          <label>Password</label><br />
          <input type="password" value={p} onChange={(e) => setP(e.target.value)} style={{ padding: 8, width: 200 }} />
        </div>
        <div>
          <label>Role</label><br />
          <select value={r} onChange={(e) => setR(e.target.value)} style={{ padding: 8, width: 140 }}>
            <option value="admin">admin</option>
            <option value="dm">dm</option>
            <option value="player">player</option>
          </select>
        </div>
        <div>
          <label>Character Name (players)</label><br />
          <input value={cn} onChange={(e) => setCn(e.target.value)} style={{ padding: 8, width: 260 }} placeholder="e.g., Sir Gromble of Thundertop" />
        </div>
        <button style={{ padding: "9px 14px" }}>Create</button>
        <button type="button" onClick={refresh} style={{ padding: "9px 14px" }}>Refresh</button>
      </form>

      {err ? <div style={{ color: "tomato", marginTop: 10 }}>{err}</div> : null}
      {ok ? <div style={{ color: "lightgreen", marginTop: 10 }}>{ok}</div> : null}

      <h3 style={{ marginTop: 18 }}>Users</h3>
      <div style={{ border: "1px solid #333", borderRadius: 10, overflow: "hidden" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ background: "#111" }}>
              <th style={{ textAlign: "left", padding: 10 }}>ID</th>
              <th style={{ textAlign: "left", padding: 10 }}>Username</th>
              <th style={{ textAlign: "left", padding: 10 }}>Role</th>
              <th style={{ textAlign: "left", padding: 10 }}>Character</th>
            </tr>
          </thead>
          <tbody>
            {users.map((x) => (
              <tr key={x.id} style={{ borderTop: "1px solid #222" }}>
                <td style={{ padding: 10 }}>{x.id}</td>
                <td style={{ padding: 10 }}>{x.username}</td>
                <td style={{ padding: 10 }}>{x.role}</td>
                <td style={{ padding: 10 }}>{x.character_name || ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}