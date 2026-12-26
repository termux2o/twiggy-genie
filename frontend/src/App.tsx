import { useEffect, useState } from "react";
import { login, signup, setToken, getToken, clearToken } from "./api";
import Chat from "./components/Chat";
import CartPanel from "./components/CartPanel";
import "./App.css";

export default function App() {
  const [token, setTok] = useState(getToken());
  const [refreshKey, setRefreshKey] = useState(0);
  const [email, setEmail] = useState("demo@twiggy.test");
  const [pw, setPw] = useState("demo1234");

  useEffect(() => {
    const handler = () => {
      clearToken();
      setTok("");
    };
    window.addEventListener("auth:expired", handler);
    return () => window.removeEventListener("auth:expired", handler);
  }, []);

  async function doSignup() {
    const r = await signup({
      email,
      password: pw,
      name: "Demo",
      city: "Bengaluru",
      diet: "veg",
      allergens: ["peanut"],
      budget: 500,
    });
    setToken(r.token);
    setTok(r.token);
  }

  async function doLogin() {
    try {
      const r = await login({ email, password: pw });
      setToken(r.token);
      setTok(r.token);
    } catch {
      await doSignup();
    }
  }

  function doLogout() {
    clearToken();
    setTok("");
  }

  if (!token) {
    return (
      <div className="auth-wrap">
        <div className="auth-card">
          <h2>Twiggy Genie</h2>
          <input
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email"
          />
          <input
            type="password"
            value={pw}
            onChange={(e) => setPw(e.target.value)}
            placeholder="Password"
          />
          <div className="row">
            <button onClick={doLogin}>Login</button>
            <button
              onClick={doSignup}
              style={{ background: "#e2e8f0", color: "#1e293b" }}
            >
              Sign up
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="topbar">
        <span className="brand">Twiggy Genie</span>
        <button className="logout-btn" onClick={doLogout}>
          Logout
        </button>
      </div>
      <div className="app-shell">
        <Chat onCartChange={() => setRefreshKey((k) => k + 1)} />
        <CartPanel refreshKey={refreshKey} />
      </div>
    </>
  );
}