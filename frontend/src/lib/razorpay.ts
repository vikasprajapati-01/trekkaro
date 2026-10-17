export interface RazorpaySuccess {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

interface RazorpayOptions {
  key: string;
  amount: number;
  currency: string;
  order_id: string;
  name: string;
  description?: string;
  prefill?: { name?: string; email?: string };
  theme?: { color: string };
  handler: (response: RazorpaySuccess) => void;
  modal?: { ondismiss?: () => void };
}

interface RazorpayInstance {
  open(): void;
  on(event: "payment.failed", cb: (resp: { error: { description: string } }) => void): void;
}

declare global {
  interface Window {
    Razorpay?: new (options: RazorpayOptions) => RazorpayInstance;
  }
}

function loadScript(): Promise<boolean> {
  return new Promise((resolve) => {
    if (window.Razorpay) return resolve(true);
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

interface CheckoutArgs {
  key: string;
  amount: number;
  currency: string;
  order_id: string;
  name: string;
  description?: string;
  prefill?: { name?: string; email?: string };
  onSuccess: (response: RazorpaySuccess) => void;
  onDismiss: () => void;
  onFailure: (message: string) => void;
}

export async function openCheckout(args: CheckoutArgs) {
  const loaded = await loadScript();
  if (!loaded || !window.Razorpay) {
    throw new Error("Could not load the payment window. Check your connection and try again.");
  }

  const rzp = new window.Razorpay({
    key: args.key,
    amount: args.amount,
    currency: args.currency,
    order_id: args.order_id,
    name: args.name,
    description: args.description,
    prefill: args.prefill,
    theme: { color: "#111827" },
    handler: args.onSuccess,
    modal: { ondismiss: args.onDismiss },
  });
  rzp.on("payment.failed", (resp) => args.onFailure(resp.error.description));
  rzp.open();
}