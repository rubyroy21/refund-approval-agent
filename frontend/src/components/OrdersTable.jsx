// OrdersTable.jsx - the mock orders table.
import { money } from "../api.js";

export default function OrdersTable({ orders, threshold }) {
  return (
    <>
      <div className="page-head">
        <h1>Orders</h1>
        <p>The sample orders the agent looks up before it decides. Use these order numbers in a new request.</p>
      </div>
      <section className="panel flush">
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Orders table">
          <table>
            <thead>
              <tr><th>Order</th><th>Customer</th><th>Product</th><th>Ordered on</th><th className="num">Paid</th><th>A full refund</th></tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.order_id}>
                  <td><strong>{o.order_id}</strong></td>
                  <td>{o.customer_name}</td>
                  <td>{o.product}</td>
                  <td>{new Date(o.order_date).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</td>
                  <td className="num strong">{money(o.amount_paid)}</td>
                  <td>{o.amount_paid > threshold
                    ? <span className="status marigold">Needs a reviewer</span>
                    : <span className="status leaf">Goes out automatically</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
