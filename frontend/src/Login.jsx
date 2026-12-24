import { useState } from "react";
import { login, signup } from "./api.js";

const DIETS = ["veg", "jain", "eggetarian", "nonveg"];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function Login({ onAuthed }) {
  const [mode, setMode] = useState("signup"); // "signup" | "login"
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState(CITIES[0]);
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState("");
  const [budget, setBudget] = useState(500);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const result =
        mode === "signup"
          ? await signup({
              email,
              password,
              city,
              diet,
              allergens: allergens
                .split(",")
                .map((a) => a.trim())
                .filter(Boolean),
              budget: Number(budget),
            })
          : await login({ email, password });
      onAuthed(result.token);
    } catch (err) {
      setError(err.message || "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-screen">
      <div className="login-card">
        <h1>🧞 Genie</h1>
        <p className="sub">Twiggy's food-ordering assistant</p>

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={submit}>
          <div className="field">
            <label>Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="field">
            <label>Password</label>
            <input type="password" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>

          {mode === "signup" && (
            <>
              <div className="row-2">
                <div className="field">
                  <label>City</label>
                  <select value={city} onChange={(e) => setCity(e.target.value)}>
                    {CITIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label>Diet</label>
                  <select value={diet} onChange={(e) => setDiet(e.target.value)}>
                    {DIETS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="field">
                <label>Allergens (comma-separated, optional)</label>
                <input placeholder="peanut, dairy" value={allergens} onChange={(e) => setAllergens(e.target.value)} />
              </div>
              <div className="field">
                <label>Default budget (₹)</label>
                <input type="number" min={0} value={budget} onChange={(e) => setBudget(e.target.value)} />
              </div>
            </>
          )}

          <button className="submit-btn" type="submit" disabled={loading}>
            {loading ? "Please wait…" : mode === "signup" ? "Create account" : "Log in"}
          </button>
        </form>

        <div className="toggle-mode">
          {mode === "signup" ? (
            <>
              Already have an account? <button onClick={() => setMode("login")}>Log in</button>
            </>
          ) : (
            <>
              New to Twiggy? <button onClick={() => setMode("signup")}>Create an account</button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
