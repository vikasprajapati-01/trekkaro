import { createServer } from "node:http";

const trek = { id: "ridge", name: "Dayara Bugyal", region: "Uttarakhand", difficulty: "Moderate",
  duration_days: 4, altitude: null, season: "Spring", description: "Synthetic catalogue example.",
  next_departure: "2030-05-01", from_price: 4200, available_seats: 6 };
const batch = { id: "may", trek_id: trek.id, start_date: trek.next_departure, end_date: "2030-05-04",
  price: 4200, seats_total: 12, seats_available: 6, approved_free: false };
const booking = { id: "pending", trek_name: trek.name, ...{start_date: batch.start_date, end_date: batch.end_date},
  participants: ["Asha"], participant_count: 1, amount_paid: 0, refund_amount: 0, status: "pending", payment_status: "unpaid" };
const paid = { ...booking, id: "confirmed", status: "booked", amount_paid: 4200, payment_status: "paid" };

createServer((req, res) => {
  const {pathname, searchParams} = new URL(req.url, "http://127.0.0.1");
  const path = pathname.replace(/^\/api\/v1/, "").replace(/\/$/, "");
  const send = (value, status = 200) => {
    if (path === "/treks" && Array.isArray(value) && searchParams.get("q") !== "legacy") {
      res.setHeader("X-Total-Count", String(value.length));
    }
    res.writeHead(status, {"Content-Type": "application/json"});
    res.end(JSON.stringify(value));
  };
  if (path === "/health") return send({});
  if (path === "/treks") {
    if (searchParams.get("q") === "offline") return send({}, 503);
    if (searchParams.get("sort") === "departure" && searchParams.get("limit") === "3") {
      // Older catalogue responses only included the basic trek fields.
      return send([trek, {id:"pass", name:"Forest Pass", region:trek.region, difficulty:"Easy", duration_days:2},
        {...trek, id:"lake", name:"High Lake", next_departure:"not-a-date"}]);
    }
    if (searchParams.get("q") === "incomplete") return send([
      {...trek, next_departure:null, available_seats:null, from_price:null},
      {...trek, id:"valley", name:"Green Valley", next_departure:"2030-02-30", available_seats:0, from_price:0},
    ]);
    return send(searchParams.get("q") === "empty" ? [] : [trek]);
  }
  if (path === "/treks/slow-reviews") return send({...trek, id:"slow-reviews", batches:[batch]});
  if (path === "/treks/mixed") return send({...trek, id:"mixed", batches:[
    {...batch, id:"departed", start_date:"2020-11-01"},
    {...batch, id:"full", seats_available:0},
    {...batch, id:"unpriced", price:0},
    {...batch, id:"open"},
  ]});
  if (path === "/reviews/slow-reviews") return setTimeout(() =>
    send([{id:"late", rating:4, text:"A delayed review", created_at:"2025-02-02"}]), 500);
  if (path === "/treks/ridge") return send({ ...trek, batches: [batch] });
  if (path === "/reviews/ridge") return send([{id:"review", rating:4, created_at:"2025-02-02"}]);
  if (path === "/planned-treks/public") return send([]);
  if (path === "/auth/login") return send({access_token:"fixture", refresh_token:"fixture-refresh"});
  if (req.headers.authorization !== "Bearer fixture") return send({detail:"Log in"}, 401);
  if (path === "/auth/me") return send({ id: "1", role:"admin", email:"local@example.test", name:"Asha" });
  if (path === "/chat") {
    let body = "";
    req.on("data", part => { body += part; });
    req.on("end", () => JSON.parse(body).trek_id === trek.id
      ? send({answer:"4 days on this route", sources:[trek], status:"answered"})
      : send({},422));
    return;
  }
  if (path === "/treks/recommended" || path === "/admin/treks") return send([trek]);
  if (path === "/admin/treks/ridge/batches") return send([batch]);
  if (path === "/planned-treks/my" || path === "/wishlist" || path === "/admin/planned-treks") return send([]);
  if (path === "/wishlist/status/ridge" || path === "/wishlist/status/slow-reviews") return send({wishlisted:false});
  if (path === "/reviews/ridge/can-review" || path === "/reviews/slow-reviews/can-review") return send({can_review:false});
  if (path === "/bookings" && req.method === "POST") return send({
    booking_id:"confirmed", razorpay_key_id:"fixture", razorpay_order_id:"fixture-order", amount_paise:420000, currency:"INR",
  });
  if (path === "/bookings/confirmed/verify-payment" || path === "/bookings/confirmed") return send(paid);
  if (path === "/bookings/pending") return send(booking);
  if (path === "/bookings/pending/reconcile") return send({...booking, status:"cancelled", payment_status:"refunded", refund_amount:4200});
  if (path === "/bookings" || path === "/admin/bookings") return send([booking]);
  send({detail:"Unknown fixture"},404);
}).listen(18765,"127.0.0.1");
