import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { Brand, Icon } from "./Icons";
import "./styles.css";

function Illustration() {
  return <div className="illustration" aria-hidden="true">
    <svg className="orbit-lines" viewBox="0 0 360 230" fill="none">
      <ellipse cx="180" cy="115" rx="142" ry="75" stroke="currentColor" strokeDasharray="4 6" />
      <ellipse cx="180" cy="115" rx="92" ry="105" stroke="currentColor" />
      <path d="M39 115h282M180 10v210" stroke="currentColor" strokeDasharray="3 7" />
    </svg>
    <span className="orbit-node orbit-center"><Icon name="bell" size={32} /></span>
    <span className="orbit-node orbit-mail"><Icon name="mail" size={21} /></span>
    <span className="orbit-node orbit-chat"><Icon name="chat" size={21} /></span>
    <span className="orbit-node orbit-push"><Icon name="monitor" size={21} /></span>
  </div>;
}

function AuthScreen({ onLogin }) {
  const [register, setRegister] = useState(false);
  const [form, setForm] = useState({ username: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  function switchMode() {
    setRegister(!register);
    setError("");
    setNotice("");
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (register) {
        await api("/auth/register/", { method: "POST", body: form });
        setRegister(false);
        setForm({ ...form, password: "" });
        setNotice("Account created. You can sign in now.");
      } else {
        const result = await api("/auth/login/", {
          method: "POST", body: { username: form.username, password: form.password },
        });
        onLogin(result.token, { username: result.username, is_staff: result.is_staff });
      }
    } catch (err) {
      setError(err.message === "Failed to fetch" ? "Cannot reach the server. Please try again." : err.message);
    } finally {
      setBusy(false);
    }
  }

  function change(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  return <div className="auth-page">
    <header className="auth-header"><Brand /><span className="workspace-tag"><span className="status-dot" /> Workspace access</span></header>
    <main className="auth-main">
      <div className="auth-card">
        <section className="auth-visual">
          <div className="visual-grid" />
          <div className="visual-content">
            <span className="eyebrow light-eyebrow"><span className="tiny-line" /> NOTIFICATION CONSOLE</span>
            <Illustration />
            <h1>Every message,<br />in one place.</h1>
            <p>Manage triggers and deliver notifications across WhatsApp, email, and web push.</p>
            <div className="channel-pills">
              <span><Icon name="chat" size={15} /> WhatsApp</span>
              <span><Icon name="mail" size={15} /> Email</span>
              <span><Icon name="monitor" size={15} /> Web push</span>
            </div>
          </div>
        </section>
        <section className="auth-form-panel">
          <div className="form-inner">
            <span className="form-icon"><Icon name={register ? "user" : "lock"} size={22} /></span>
            <div className="form-heading">
              <span className="eyebrow">ACCOUNT ACCESS</span>
              <h2>{register ? "Create an account" : "Welcome back"}</h2>
              <p>{register ? "Create a user account to try website events." : "Sign in to your notification workspace."}</p>
            </div>
            <form onSubmit={submit}>
              <label htmlFor="username">Username</label>
              <input id="username" name="username" autoComplete="username" required
                placeholder="Enter your username" value={form.username} onChange={change} />
              {register && <>
                <label htmlFor="email">Email address</label>
                <input id="email" name="email" type="email" autoComplete="email" required
                  placeholder="you@example.com" value={form.email} onChange={change} />
              </>}
              <label htmlFor="password">Password</label>
              <div className="password-field">
                <input id="password" name="password" type={showPassword ? "text" : "password"}
                  autoComplete={register ? "new-password" : "current-password"} required
                  placeholder="Enter your password" value={form.password} onChange={change} />
                <button type="button" className="eye-button" onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? "Hide password" : "Show password"}><Icon name="eye" size={19} /></button>
              </div>
              {error && <div className="message error" role="alert">{error}</div>}
              {notice && <div className="message success" role="status">{notice}</div>}
              <button className="primary-button" disabled={busy} type="submit">
                {busy ? "Please wait…" : register ? "Create account" : "Sign in"} <Icon name="arrow" size={19} />
              </button>
            </form>
            <p className="switch-mode">{register ? "Already have an account?" : "Need a test user account?"}{" "}
              <button type="button" onClick={switchMode}>{register ? "Sign in" : "Register"}</button>
            </p>
          </div>
        </section>
      </div>
    </main>
    <footer className="auth-footer"><span>SignalDesk console</span><span>Notification workspace</span></footer>
  </div>;
}

const channels = [
  { key: "whatsapp", name: "WhatsApp", icon: "chat" },
  { key: "email", name: "Email", icon: "mail" },
  { key: "web_push", name: "Web Push", icon: "monitor" },
];

function Workspace({ user, token, onLogout }) {
  const [page, setPage] = useState("overview");
  const [triggers, setTriggers] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!user.is_staff) return;
    let active = true;
    Promise.all([api("/triggers/", { token }), api("/templates/", { token })])
      .then(([rows, cells]) => { if (active) { setTriggers(rows); setTemplates(cells); } })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [token, user.is_staff]);

  async function logout() {
    setBusy(true);
    setError("");
    try {
      await api("/auth/logout/", { token, method: "POST" });
      onLogout();
    } catch (err) {
      if (err.status === 401) onLogout();
      else setError("Sign out failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="workspace">
    <aside className="sidebar">
      <Brand light />
      <div className="nav-label">WORKSPACE</div>
      <nav>
        <button className={page === "overview" ? "nav-active" : ""} onClick={() => setPage("overview")}>
          <Icon name="grid" /> Overview
        </button>
        {user.is_staff && <button className={page === "settings" ? "nav-active" : ""} onClick={() => setPage("settings")}>
          <Icon name="bell" /> Notification settings
        </button>}
      </nav>
      <div className="sidebar-user"><span className="avatar">{user.username[0]?.toUpperCase()}</span>
        <div><strong>{user.username}</strong><small>{user.is_staff ? "Administrator" : "Member"}</small></div>
      </div>
    </aside>
    <main className="workspace-main">
      <header className="workspace-header"><span>Workspace / {page === "overview" ? "Overview" : "Notification settings"}</span>
        <button className="secondary-button" onClick={logout} disabled={busy}><Icon name="logout" size={17} /> Sign out</button>
      </header>
      <div className="workspace-content">
        {error && <div className="message error" role="alert">{error}</div>}
        {page === "overview" ? <>
          <span className="eyebrow">WORKSPACE OVERVIEW</span>
          <h1>Welcome, {user.username}</h1>
          <p className="lead">{user.is_staff ? "Your notification workspace at a glance." : "You are signed in to the notification website."}</p>
          {user.is_staff && <>
            <div className="stat-grid">
              {[
                ["Triggers", triggers.length, "bolt"],
                ["Templates", templates.length, "layers"],
                ["Enabled", templates.filter((t) => t.enabled).length, "bell"],
              ].map(([label, count, icon]) => <div className="stat-card" key={label}>
                <span className="stat-icon"><Icon name={icon} /></span><span>{label}</span><strong>{count}</strong>
              </div>)}
            </div>
            <section className="panel"><h2>Notification settings</h2>
              <p>Review the trigger and channel matrix for this workspace.</p>
              <button className="primary-button compact" onClick={() => setPage("settings")}>View settings <Icon name="arrow" size={18} /></button>
            </section>
          </>}
        </> : <>
          <span className="eyebrow">ADMINISTRATION</span>
          <h1>Notification settings</h1>
          <p className="lead">Review templates by trigger and channel.</p>
          <div className="panel table-wrap"><table>
            <thead><tr><th>Trigger</th>{channels.map((c) => <th key={c.key}>{c.name}</th>)}</tr></thead>
            <tbody>{triggers.map((trigger) => <tr key={trigger.id}>
              <th>{trigger.name}</th>
              {channels.map((channel) => {
                const template = templates.find((t) => t.trigger === trigger.id && t.channel === channel.key);
                return <td key={channel.key}><span className={`badge ${template?.enabled ? "badge-on" : ""}`}>
                  {template ? template.enabled ? "Enabled" : "Disabled" : "Not created"}
                </span></td>;
              })}
            </tr>)}</tbody>
          </table></div>
        </>}
      </div>
    </main>
  </div>;
}

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("signaldesk_token"));
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(token));

  useEffect(() => {
    if (!token || user) return;
    let active = true;
    api("/auth/me/", { token }).then((data) => { if (active) setUser(data); })
      .catch(() => { if (active) { sessionStorage.removeItem("signaldesk_token"); setToken(null); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [token, user]);

  function login(nextToken, nextUser) {
    sessionStorage.setItem("signaldesk_token", nextToken);
    setUser(nextUser);
    setToken(nextToken);
    setLoading(false);
  }

  function logout() {
    sessionStorage.removeItem("signaldesk_token");
    setToken(null);
    setUser(null);
  }

  if (loading) return <div className="loading-screen"><Brand /><p>Loading workspace…</p></div>;
  return token && user ? <Workspace user={user} token={token} onLogout={logout} /> : <AuthScreen onLogin={login} />;
}

createRoot(document.getElementById("root")).render(<App />);
