// AgentFlow.jsx - the five graph steps, explained (these really are a sequence, so they're numbered).
import { money } from "../api.js";

const STEPS = [
  ["intake", "Reads the request and finds the order. Works out how much can still be refunded."],
  ["assess", "The AI drafts a decision (full, partial or no refund), an amount and a short reason."],
  ["gate", "Small refunds carry on. Larger ones pause here until a person decides."],
  ["execute", "Records the refund in the payments table."],
  ["notify", "Writes the message the customer will receive."],
];

export default function AgentFlow({ threshold }) {
  return (
    <>
      <div className="page-head">
        <h1>How it works</h1>
        <p>Every request goes through the same five steps. Each step is recorded in the audit log.</p>
      </div>

      <ol className="steps">
        {STEPS.map(([name, what], i) => (
          <li key={name} className={name === "gate" ? "gate" : ""}>
            <span className="step-no">{i + 1}</span>
            <div>
              <h2><code>{name}</code></h2>
              <p>{what}</p>
              {name === "gate" && (
                <div className="gate-paths">
                  <p><span className="status leaf">Up to {money(threshold)}</span> goes straight to execute.</p>
                  <p><span className="status marigold">Over {money(threshold)}</span> waits in the review queue for Approve, Edit or Reject.</p>
                </div>
              )}
            </div>
          </li>
        ))}
      </ol>

      <section className="panel note">
        <h2>How the pause works</h2>
        <ul>
          <li><code>interrupt()</code> stops the graph at the gate and saves the whole run to a database.</li>
          <li>Nothing keeps running while it waits, so a reviewer can take minutes or days.</li>
          <li><code>Command(resume=...)</code> loads the saved run and continues it with the reviewer's decision.</li>
          <li>A normal function call keeps its progress only in memory, so a restart would lose it.</li>
        </ul>
      </section>

      <section className="panel note">
        <h2>Safety rules</h2>
        <ul>
          <li>The AI can never refund more than the customer paid, minus earlier refunds.</li>
          <li>If the customer asked for more than {money(threshold)}, a person reviews it, even when the AI says no.</li>
          <li>A paused refund is saved to disk, so it is still waiting after the server restarts.</li>
          <li>Every decision records the reviewer's name.</li>
        </ul>
      </section>
    </>
  );
}
