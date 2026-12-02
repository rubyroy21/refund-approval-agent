// AppPreview.jsx - a small, static picture of the review queue inside a tablet frame.
// Used only as decoration on the sign-in page (it is hidden from screen readers).
// The numbers are made-up examples, written in plain HTML so they stay sharp at any size.
import { money } from "../api.js";
import Icon from "./Icon.jsx";

const NAV = [
  { icon: "inbox", label: "Review queue", active: true },
  { icon: "plus", label: "New request" },
  { icon: "list", label: "All refunds" },
  { icon: "shield", label: "Audit log" },
  { icon: "bag", label: "Orders" },
];

const WAITING = [
  { item: "Laptop", who: "Arjun Nair", asked: 54990, agent: 54990 },
  { item: "Denim jacket", who: "Meera Iyer", asked: 2999, agent: 1499.5 },
  { item: "Running shoes", who: "Kabir Shah", asked: 4499, agent: 4499 },
];

export default function AppPreview() {
  return (
    <div className="tablet">
      <div className="tablet-screen">
        <div className="mini-sidebar">
          <div className="mini-brand"><span className="brand-mark">₹</span> Refund Desk</div>
          {NAV.map((n) => (
            <div key={n.label} className={"mini-nav" + (n.active ? " active" : "")}>
              <Icon name={n.icon} size={12} /> {n.label}
            </div>
          ))}
        </div>
        <div className="mini-main">
          <div className="mini-title">Review queue</div>
          <div className="mini-kpis">
            <div><span>Waiting</span><b>3</b></div>
            <div><span>Refunds paid</span><b>12</b></div>
            <div><span>Total refunded</span><b>{money(18450)}</b></div>
          </div>
          <div className="mini-list">
            {WAITING.map((w) => (
              <div className="mini-row" key={w.item}>
                <div>
                  <b>{w.item}</b>
                  <span>{w.who}</span>
                </div>
                <span className="status marigold">Needs review</span>
                <b className="mini-amount">{money(w.asked)}</b>
                <span className="mini-approve">Approve {money(w.agent)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
