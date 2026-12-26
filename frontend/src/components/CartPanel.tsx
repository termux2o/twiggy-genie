import { useEffect, useState } from "react";
import { viewCart, previewOrder, placeOrder } from "../api";

export default function CartPanel({ refreshKey }: { refreshKey: number }) {
  const [cart, setCart] = useState<any>({ items: [], total: 0 });
  const [conf, setConf] = useState<any>(null);
  const [msg, setMsg] = useState("");

  async function load() {
    try {
      const c = await viewCart();
      setCart(c);
    } catch (e: any) {
      // Ignore auth errors — App.tsx handles logout via auth:expired event
      if (e.message?.includes("Session expired")) return;
    }
  }

  useEffect(() => {
    load();
  }, [refreshKey]);

  async function onPreview() {
    const c = await previewOrder();
    if (c.error) {
      setMsg(c.error);
      setConf(null);
      return;
    }
    setConf(c);
    setMsg(`Confirm order of ₹${c.total}?`);
  }

  async function onPlace() {
    if (!conf) return;
    const r = await placeOrder(conf.confirmation_id);
    setMsg(r.error ? r.error : `Order #${r.order_id} — ${r.status}`);
    setConf(null);
    load();
  }

  return (
    <div className="cart-card">
      <h3>Cart</h3>
      {cart.items.length === 0 ? (
        <p className="cart-empty">Empty</p>
      ) : (
        cart.items.map((i: any) => (
          <div key={i.dish_id} className="cart-item">
            <span>{i.name} × {i.qty}</span>
            <span>₹{i.line_total}</span>
          </div>
        ))
      )}
      <div className="cart-total">Total: ₹{cart.total}</div>
      <div className="cart-actions">
        <button onClick={onPreview}>Preview order</button>
        {conf && <button className="secondary" onClick={onPlace}>Place order</button>}
      </div>
      {msg && <div className="cart-msg">{msg}</div>}
    </div>
  );
}