import { useEffect, useRef, useState } from "react";

const TOOL_LABEL = {
  search_restaurants: "Searching restaurants",
  get_menu: "Reading menu",
  add_to_cart: "Updating cart",
  view_cart: "Checking cart",
  preview_order: "Previewing order",
  place_order: "Placing order",
  track_order: "Tracking order",
  cancel_order: "Cancelling order",
};

function formatArgs(args) {
  const entries = Object.entries(args || {}).filter(([, v]) => v !== null && v !== undefined && v !== "");
  if (!entries.length) return "";
  return entries.map(([k, v]) => `${k}=${Array.isArray(v) ? v.join("/") : v}`).join(", ");
}

function TraceLine({ event }) {
  if (event.type === "tool_call") {
    return (
      <div className="trace-item">
        🔧 <span className="tag">{TOOL_LABEL[event.name] || event.name}</span>
        {event.args && Object.keys(event.args).length > 0 && <span className="args">({formatArgs(event.args)})</span>}
      </div>
    );
  }
  if (event.type === "tool_result") {
    const r = event.result || {};
    if (r.error) {
      return (
        <div className="trace-item error">
          ⚠️ <span className="tag">{event.name}</span> <span className="args">{r.error}: {r.message}</span>
        </div>
      );
    }
    let summary = "done";
    if (Array.isArray(r.result)) summary = `${r.result.length} result(s)`;
    else if (r.subtotal !== undefined) summary = `₹${r.subtotal} subtotal`;
    else if (r.total !== undefined) summary = `₹${r.total}, ETA ${r.eta_minutes}min`;
    else if (r.status) summary = r.status;
    return (
      <div className="trace-item">
        ✓ <span className="tag">{event.name}</span> <span className="args">{summary}</span>
      </div>
    );
  }
  if (event.type === "error") {
    return (
      <div className="trace-item error">
        ⚠️ <span className="args">{event.message}</span>
      </div>
    );
  }
  return null;
}

export default function Chat({ messages, onSend, sending }) {
  const [input, setInput] = useState("");
  const scrollRef = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  function submit(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    setInput("");
    onSend(text);
  }

  return (
    <div className="chat-col">
      <div className="messages" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="msg-row assistant">
            <div className="bubble">
              Hi, I'm Genie 🧞 — tell me what you're in the mood for (e.g. "something spicy under ₹300 that
              arrives in 30 minutes") and I'll find it, add it to your cart, and confirm with you before
              placing the order.
            </div>
          </div>
        )}
        {messages.map((m) => (
          <div className={`msg-row ${m.role}`} key={m.id}>
            {m.trace && m.trace.length > 0 && (
              <div className="trace">
                {m.trace.map((ev, i) => (
                  <TraceLine event={ev} key={i} />
                ))}
              </div>
            )}
            {(m.content || m.role === "user" || !m.trace?.length) && (
              <div className="bubble">
                {m.content || (m.pending ? (
                  <>
                    <span className="typing-dot" /><span className="typing-dot" /><span className="typing-dot" />
                  </>
                ) : "")}
              </div>
            )}
          </div>
        ))}
      </div>
      <form className="composer" onSubmit={submit}>
        <input
          placeholder="Ask Genie to order something…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
        />
        <button type="submit" disabled={sending || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
