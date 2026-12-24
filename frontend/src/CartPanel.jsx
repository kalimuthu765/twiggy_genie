const STATUS_LABEL = {
  PLACED: "Placed",
  ACCEPTED: "Accepted",
  PREPARING: "Preparing",
  OUT_FOR_DELIVERY: "Out for delivery",
  DELIVERED: "Delivered",
  CANCELLED: "Cancelled",
};

export default function CartPanel({ cart, order }) {
  const items = cart?.items || [];

  return (
    <div className="cart-col">
      <h2>Cart</h2>
      {items.length === 0 ? (
        <div className="cart-empty">Nothing in the cart yet — ask Genie to find you something.</div>
      ) : (
        <>
          {items.map((item) => (
            <div className="cart-item" key={item.id}>
              <span className="name">{item.dish.name}</span>
              <span className="qty">×{item.quantity}</span>
              <span>₹{item.line_total}</span>
            </div>
          ))}
          <div className="cart-subtotal">
            <span>Subtotal</span>
            <span>₹{cart.subtotal}</span>
          </div>
        </>
      )}

      {order && (
        <div className="order-card">
          <div>Order #{order.id.slice(0, 8)}</div>
          <div>₹{order.total} · ETA {order.eta_minutes} min</div>
          <span className="status">{STATUS_LABEL[order.status] || order.status}</span>
        </div>
      )}
    </div>
  );
}
