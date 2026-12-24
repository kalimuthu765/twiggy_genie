import { useEffect, useState } from "react";
import Login from "./Login.jsx";
import Chat from "./Chat.jsx";
import CartPanel from "./CartPanel.jsx";
import { getCart, getMe, streamChat } from "./api.js";

let nextId = 1;

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("twiggy_token") || "");
  const [profile, setProfile] = useState(null);
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);
  const [cart, setCart] = useState({ items: [], subtotal: 0 });
  const [order, setOrder] = useState(null);

  useEffect(() => {
    if (!token) return;
    getMe(token)
      .then(setProfile)
      .catch(() => {
        localStorage.removeItem("twiggy_token");
        setToken("");
      });
    getCart(token).then(setCart).catch(() => {});
  }, [token]);

  function onAuthed(newToken) {
    localStorage.setItem("twiggy_token", newToken);
    setToken(newToken);
  }

  function logout() {
    localStorage.removeItem("twiggy_token");
    setToken("");
    setProfile(null);
    setMessages([]);
    setCart({ items: [], subtotal: 0 });
    setOrder(null);
  }

  function updateLastAssistant(updater) {
    setMessages((prev) => {
      const next = [...prev];
      const lastIndex = next.length - 1;
      next[lastIndex] = updater(next[lastIndex]);
      return next;
    });
  }

  async function onSend(text) {
    const history = messages.map((m) => ({ role: m.role, content: m.content })).filter((m) => m.content);
    const userMsg = { id: nextId++, role: "user", content: text };
    const assistantMsg = { id: nextId++, role: "assistant", content: "", trace: [], pending: true };
    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setSending(true);

    try {
      await streamChat(token, [...history, { role: "user", content: text }], (event) => {
        if (event.type === "tool_call" || event.type === "tool_result" || event.type === "error") {
          updateLastAssistant((m) => ({ ...m, pending: false, trace: [...(m.trace || []), event] }));

          if (event.type === "tool_result" && !event.result?.error) {
            const r = event.result;
            if (event.name === "add_to_cart" || event.name === "view_cart") {
              setCart(r);
            } else if (event.name === "place_order") {
              setOrder(r);
              setCart({ items: [], subtotal: 0 });
            } else if (event.name === "track_order" || event.name === "cancel_order") {
              setOrder(r);
            }
          }
        } else if (event.type === "token") {
          updateLastAssistant((m) => ({ ...m, pending: false, content: (m.content || "") + event.text }));
        } else if (event.type === "message") {
          updateLastAssistant((m) => ({ ...m, pending: false, content: event.content }));
        }
      });
    } catch (err) {
      updateLastAssistant((m) => ({
        ...m,
        pending: false,
        content: m.content || `Something went wrong: ${err.message}`,
      }));
    } finally {
      setSending(false);
    }
  }

  if (!token) {
    return <Login onAuthed={onAuthed} />;
  }

  return (
    <div className="app">
      <div className="topbar">
        <h1>
          <span className="brand-dot" /> Genie
        </h1>
        {profile && (
          <span className="profile-chip">
            {profile.city} · {profile.diet}
            {profile.allergens?.length ? ` · avoiding ${profile.allergens.join(", ")}` : ""} · budget ₹{profile.budget}
          </span>
        )}
        <button className="logout-btn" onClick={logout}>
          Log out
        </button>
      </div>
      <div className="layout">
        <Chat messages={messages} onSend={onSend} sending={sending} />
        <CartPanel cart={cart} order={order} />
      </div>
    </div>
  );
}
