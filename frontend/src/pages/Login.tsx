import { useState } from "react";
import { loginReviewer } from "../api";

export default function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [user, setUser] = useState<any>(null);

  const handleLogin = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await loginReviewer(username, password);
      setUser(res);
    } catch (e: any) {
      setError(e?.message || "Login failed");
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = async () => {
    const { logoutReviewer } = await import("../api");
    await logoutReviewer();
    setUser(null);
  };

  if (user) {
    return (
      <div style={{ padding: 16 }}>
        <h2>Authenticated</h2>
        <div>Username: {user.username}</div>
        <div>Role: {user.role}</div>
        <div>Permissions: {user.permissions?.join(", ")}</div>
        <button onClick={handleLogout}>Logout</button>
      </div>
    );
  }

  return (
    <div style={{ padding: 16, maxWidth: 320 }}>
      <h2>Reviewer Login</h2>
      {error && <div style={{ color: "red", marginBottom: 8 }}>{error}</div>}
      <input placeholder="Username" value={username} onChange={e => setUsername(e.target.value)} style={{ width: "100%", marginBottom: 8 }} />
      <input type="password" placeholder="Password" value={password} onChange={e => setPassword(e.target.value)} style={{ width: "100%", marginBottom: 8 }} />
      <button onClick={handleLogin} disabled={loading}>{loading ? "Signing in..." : "Sign In"}</button>
    </div>
  );
}
