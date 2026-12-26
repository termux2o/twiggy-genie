import { useState } from "react";
import { chat } from "../api";

type Msg = { role: string; content: string };
type Trace = { tool: string; args: any; result: any };

export default function Chat({ onCartChange }: { onCartChange: () => void }) {
  const [history, setHistory] = useState<Msg[]>([
    { role: "assistant", content: "Hi! What would you like to eat?" },
  ]);
  const [input, setInput] = useState("");
  const [trace, setTrace] = useState<Trace[]>([]);
  const [loading, setLoading] = useState(false);

  async function send() {
    if (!input.trim()) return;
    const userMsg: Msg = { role: "user", content: input };
    const newHist = [...history, userMsg];
    setHistory(newHist);
    setInput("");
    setLoading(true);

    try {
      const r = await chat(newHist);
      setHistory([...newHist, { role: "assistant", content: r.reply }]);
      setTrace(r.tool_trace || []);

      if (
        (r.tool_trace || []).some((t: Trace) =>
          ["add_to_cart", "remove_from_cart", "clear_cart", "place_order", "cancel_order"].includes(t.tool)
        )
      ) {
        onCartChange();
      }
    } catch (e: any) {
      setHistory([
        ...newHist,
        { role: "assistant", content: "Error: " + e.message },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="chat-card">
      <div className="chat-header">Twiggy Genie</div>

      <div className="chat-messages">
        {history.map((m, i) => (
          <div
            key={i}
            className={`bubble-row ${m.role === "user" ? "user" : "assistant"}`}
          >
            <span className="bubble">{m.content}</span>
          </div>
        ))}

        {trace.length > 0 && (
          <div className="tool-trace">
            <details>
              <summary>{trace.length} tool call(s)</summary>
              <pre>{JSON.stringify(trace, null, 2)}</pre>
            </details>
          </div>
        )}
      </div>

      <div className="chat-input-row">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Ask Twiggy Genie…"
        />
        <button onClick={send} disabled={loading}>
          {loading ? "…" : "Send"}
        </button>
      </div>
    </div>
  );
}