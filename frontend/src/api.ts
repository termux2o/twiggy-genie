const API = ""; // same-origin via Vite proxy

export function getToken() { return localStorage.getItem("token") || ""; }
export function setToken(t: string) { localStorage.setItem("token", t); }
export function clearToken() { localStorage.removeItem("token"); }

async function req(path: string, opts: RequestInit = {}) {
  const res = await fetch(API + path, {
    ...opts,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${getToken()}`,
      ...(opts.headers || {}),
    },
  });

  if (res.status === 401) {
    clearToken();
    // force the app to re-render back to login
    window.location.reload();
    throw new Error("Session expired — please sign in again");
  }

  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export const signup = (body: any) =>
  req("/api/auth/signup", { method: "POST", body: JSON.stringify(body) });
export const login = (body: any) =>
  req("/api/auth/login", { method: "POST", body: JSON.stringify(body) });
export const chat = (history: any[]) =>
  req("/api/chat", { method: "POST", body: JSON.stringify({ history }) });
export const viewCart = () => req("/api/commerce/cart");
export const previewOrder = (force = false) =>
  req(`/api/commerce/preview?force=${force}`, { method: "POST" });
export const placeOrder = (cid: string) =>
  req(`/api/commerce/order?confirmation_id=${cid}`, { method: "POST" });