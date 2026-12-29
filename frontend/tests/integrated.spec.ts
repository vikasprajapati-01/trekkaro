import { test, expect, type Page } from "@playwright/test";

async function signIn(page: Page, admin = false) {
  await expect(page.getByRole("heading", {name:"Login", exact:true})).toBeVisible();
  await page.getByLabel("Email", {exact: true}).fill(admin ? "admin@example.com" : "customer@example.com");
  await page.getByLabel("Password", {exact: true}).fill(admin ? "Synthetic-Admin-Only" : "Synthetic-Test-Only");
  await page.getByRole("button", {name: "Login"}).click();
  await expect(page.getByRole("heading", {name: /Welcome/})).toBeVisible();
}

async function checkout(page: Page, missingCallback: boolean) {
  await page.getByRole("link", {name: "Book", exact:true}).click();
  await page.getByLabel("Participant 1").fill("Hiker");
  await page.evaluate((dismiss) => {
    type Options = {order_id: string; handler: (response: object) => void; modal: {ondismiss: () => void}};
    Object.defineProperty(window, "Razorpay", {configurable:true, value: class {
      constructor(private options: Options) {}
      on() {}
      open() {
        if (dismiss) return this.options.modal.ondismiss();
        this.options.handler({razorpay_order_id:this.options.order_id,
          razorpay_payment_id:this.options.order_id.replace("order_", "pay_"), razorpay_signature:"synthetic"});
      }
    }});
  }, missingCallback);
  await expect(page.getByRole("main").getByText("Total: ₹4200")).toBeVisible();
  await page.getByRole("button", {name:"Pay ₹4200"}).click();
}

test("customer and organizer journeys through Next, FastAPI, PostgreSQL and Redis", async ({page, context}) => {
  test.setTimeout(120000);
  const errors: string[] = [];
  // Next can stream a hidden copy before revealing the active page.
  const main = page.getByRole("main");
  page.on("pageerror", err => errors.push(err.name));
  page.on("response", response => {
    const { pathname } = new URL(response.url());
    const status = response.status();
    if (status < 400 || (status === 503 && pathname === "/api/proxy/chat")) return;
    errors.push(`${status} ${pathname}`);
  });
  page.on("console", msg => {
    if (msg.type() === "error" && !msg.text().startsWith("Failed to load resource:")) errors.push(msg.type());
  });
  await context.route("**/*", route => new URL(route.request().url()).origin === "http://127.0.0.1:18766"
    ? route.continue() : route.abort());

  await test.step("1. Public discovery and login requirement", async () => {
    await page.goto("/");
    const card = main.locator(".trek-card").filter({hasText:"Coorg Trails"});
    await expect(main.getByRole("link", {name:"Everest Base Camp"})).toBeVisible();
    await expect(card.getByText("From ₹8,000")).toBeVisible();
    await expect(card.getByText("3 seats available")).toBeVisible();
    const date = await card.locator("time").getAttribute("datetime");
    expect(date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    await page.getByRole("searchbox").fill("Coorg");
    await page.getByRole("button", {name:/Search/}).click();
    await expect(main.getByText("1 trek found")).toBeVisible();
    await expect(main.getByRole("link", {name:"Everest Base Camp"})).toHaveCount(0);
    await expect(card.locator("time")).toHaveAttribute("datetime", date!);
    await expect(card.getByText("From ₹8,000")).toBeVisible();
    await expect(card.getByText("3 seats available")).toBeVisible();
    await page.getByRole("searchbox").fill("Dayara");
    await main.getByRole("combobox", {name:"Difficulty"}).selectOption("Moderate");
    await main.getByRole("checkbox", {name:"Open seats only"}).check();
    await page.getByRole("button", {name:"Apply filters"}).click();
    await expect(page).toHaveURL(/available=true/);
    await expect(main.getByText("1 trek found")).toBeVisible();
    await expect(card).toHaveCount(0);
    await page.getByRole("link", {name:"Dayara Bugyal"}).click();
    await expect(main.getByText(/6 of 6 seats/)).toBeVisible();
    await page.getByRole("link", {name:"Book",exact:true}).click();
    await expect(page).toHaveURL(/login\?redirect/);
  });

  await test.step("2. Registration, email verification and sign-in", async () => {
    await page.getByRole("link",{name:"Create an account"}).click();
    await page.getByLabel("Name", {exact:true}).fill("Hiker");
    await page.getByLabel("Email", {exact:true}).fill("customer@example.com");
    await page.getByLabel("Password", {exact:true}).fill("Synthetic-Test-Only");
    await page.getByLabel("Confirm password").fill("Synthetic-Test-Only");
    await page.getByRole("button",{name:"Register"}).click();
    await expect(page).toHaveURL(/\/verify-otp\?sent=1$/);
    await expect(page.getByLabel("Email", {exact: true})).toHaveValue("customer@example.com");
    await page.getByLabel("Verification code").fill("123456");
    await page.getByRole("button",{name:"Verify",exact:true}).click();
    await signIn(page);
  });

  await test.step("8. Recommendations, context, sources, abstention and AI outage", async () => {
    await expect(main.getByText("Dayara Bugyal")).toBeVisible();
    await main.locator("li").filter({hasText:"Dayara Bugyal"}).getByRole("link", {name:"View", exact:true}).click();
    const ask = async (question: string) => {
      await page.getByLabel("Trek question").fill(question);
      await page.getByRole("button", {name:"Ask",exact:true}).click();
    };
    await ask("How long is this trek?");
    await expect(page.getByRole("link", {name:/Source .*Dayara/})).toBeVisible();
    await expect(main.getByText(/Dayara Bugyal — 4 days/)).toBeVisible();
    await ask("Do I need a permit?");
    await expect(main.getByText(/enough catalogue information/)).toBeVisible();
    await ask("Describe this trail");
    await expect(main.getByText(/Assistant unavailable/)).toBeVisible();
    await page.getByRole("button", {name:/Add to wishlist/}).click();
    await expect(page.getByRole("button", {name:/Remove from wishlist/})).toBeVisible();
    await page.reload();
    await expect(page.getByRole("button", {name:/Remove from wishlist/})).toBeVisible();
  });

  const trail = page.url();
  await test.step("3. Checkout, verification, booking history", async () => {
    await checkout(page, false);
    await expect(page.getByRole("heading", {name:"Booking confirmed"})).toBeVisible();
    await page.getByRole("link", {name:"Go to dashboard"}).click();
    await expect(main.getByText(/booked .*paid/i)).toBeVisible();
    await page.goto(trail);
    await expect(main.getByText(/5 of 6 seats/)).toBeVisible();
  });

  await test.step("4. Missing callback and server reconciliation", async () => {
    await checkout(page, true);
    await page.getByRole("link", {name:"Check booking status"}).click();
    await expect(main.getByText(/Payment status .*unpaid/i)).toBeVisible();
    await page.getByRole("button", {name:"Check payment or refund"}).click();
    await expect(main.getByText(/Payment status .*paid/i)).toBeVisible();
    await expect(page.getByRole("button", {name:"Cancel booking"})).toBeVisible();
    const recovered = page.url();
    await page.goto(trail);
    await expect(main.getByText(/4 of 6 seats/)).toBeVisible();
    await page.goto(recovered);
  });

  await test.step("5. Cancellation, amount and inventory restoration", async () => {
    await page.getByRole("button", {name:"Cancel booking"}).click();
    await expect(main.getByText(/90%/).first()).toBeVisible();
    await page.getByRole("button", {name:"Yes, cancel booking"}).click();
    await expect(main.getByText(/Refund processed .*3,780/)).toBeVisible();
    await page.goto(trail);
    await expect(main.getByText(/5 of 6 seats/)).toBeVisible();
  });

  await test.step("6. Group plan, itinerary and submission", async () => {
    await page.goto("/planned-treks/new");
    const fields = {name:"Test Valley", description:"Synthetic community trail", region:"Goa",
      start_point:"Trailhead", end_point:"Ridge", planned_start_date:"2035-10-01",
      planned_end_date:"2035-10-02", expected_cost:"0", participant_count:"2", participant_names:"Hiker\nFriend"};
    for (const [name,value] of Object.entries(fields)) await page.locator(`form [name="${name}"]`).fill(value);
    await page.getByRole("button", {name:"Create draft"}).click();
    await page.getByLabel("Location").fill("Rest point");
    await page.getByRole("button", {name:"Add stop"}).click();
    await page.getByRole("button", {name:"Edit",exact:true}).click();
    await page.getByLabel("Location").fill("Upper ridge");
    await page.getByRole("button", {name:"Update stop"}).click();
    await expect(main.getByText(/1\. Upper ridge/)).toBeVisible();
    await page.getByRole("link", {name:"Back to my plans"}).click();
    await page.getByRole("button", {name:"Submit",exact:true}).click();
    await expect(main.getByText("submitted", {exact:true})).toBeVisible();
    await page.goto("/admin");
    await expect(page.getByRole("alert").filter({hasText:"Administrator access required."})).toBeVisible();
    await page.goto("/dashboard");
    await page.getByRole("button", {name:"Logout"}).click();
    await expect(page).toHaveURL(/login/);
  });

  await test.step("7. Admin approvals, catalogue, batches, booking filters and moderation", async () => {
    await signIn(page,true);
    page.on("dialog", dialog => dialog.accept());
    await page.getByRole("link",{name:"Review submissions"}).click();
    await expect(main.getByText("1 itinerary stop", {exact:true})).toBeVisible();
    await page.getByRole("button",{name:"Approve as free trek"}).click();
    await expect(main.getByText(/No plans awaiting review/)).toBeVisible();
    await page.goto("/treks?q=Test+Valley");
    await page.getByRole("link",{name:"Test Valley"}).click();
    await expect(main.getByText(/Free community trek/)).toBeVisible();
    await page.goto("/admin");
    await page.locator("li").filter({hasText:"Dayara Bugyal"}).getByText("Manage").click();
    await page.getByRole("link",{name:"Edit",exact:true}).click();
    await page.getByLabel("Total seats").fill("8");
    await page.getByRole("button", {name:"Save batch"}).click();
    await expect(main.getByText(/7\/8 seats left/)).toBeVisible();
    await page.goto("/admin/bookings");
    await page.getByLabel("Booking status").selectOption("cancelled");
    await expect(main.getByText(/partially_refunded/)).toBeVisible();
    await page.goto(trail);
    await expect(main.getByText(/7 of 8 seats/)).toBeVisible();
    await page.getByRole("button",{name:"Remove review"}).click();
    await expect(main.getByText("No reviews yet.")).toBeVisible();
  });
  expect(errors).toEqual([]);
});
