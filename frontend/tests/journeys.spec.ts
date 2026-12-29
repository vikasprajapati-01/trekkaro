import { test, expect, type Page } from "@playwright/test";

test.beforeEach(async ({context}) => {
  await context.route("**/*", route => {
    const url = new URL(route.request().url());
    return url.origin === "http://127.0.0.1:18766" ? route.continue() : route.abort();
  });
});

async function login(page: Page) {
  await page.getByLabel("Email", {exact:true}).fill("local@example.test");
  await page.getByLabel("Password", {exact:true}).fill("only-a-fixture");
  await page.getByRole("button", {name:"Login"}).click();
}

test("discover, filter, log in and confirm a mocked payment", async ({page}) => {
  await page.goto("/");
  await page.getByRole("searchbox").fill("Dayara");
  await page.getByRole("button", {name:/Search/}).click();
  await page.getByRole("combobox", {name:"Difficulty"}).selectOption("Moderate");
  await page.getByRole("checkbox", {name:"Open seats only"}).check();
  await page.getByRole("button", {name:"Apply filters"}).click();
  await expect(page).toHaveURL(/difficulty=Moderate.*available=true/);
  await page.getByRole("link",{name:"Dayara Bugyal"}).click();
  await expect(page.getByRole("main").getByText(/4.0 \/ 5/)).toBeVisible();
  await page.getByRole("link",{name:"Book",exact:true}).click();
  await login(page);
  await page.getByLabel("Participant 1").fill("Asha");
  await page.evaluate(() => {
    Object.defineProperty(window, "Razorpay", {value: class {
      constructor(private config: { handler: (payload: object) => void }) {}
      on() {}
      open() { this.config.handler({razorpay_payment_id:"synthetic"}); }
    }});
  });
  await page.getByRole("button",{name:/Pay ₹4200/}).click();
  await expect(page.getByRole("heading",{name:"Booking confirmed"})).toBeVisible();
});

test("recovery and community and admin navigation", async ({page}) => {
  await page.goto("/login");
  await login(page);
  await expect(page.getByText("Welcome, Asha")).toBeVisible();
  await page.getByRole("link",{name:"View",exact:true}).first().click();
  await page.getByText("Check payment or refund").click();
  await expect(page.getByText(/Refund processed/)).toBeVisible();
  await page.getByRole("navigation",{name:"Main",exact:true}).getByText("Community").click();
  await expect(page.getByText("No public plans yet.")).toBeVisible();
  await page.getByText("Admin",{exact:true}).click();
  await page.getByRole("link",{name:"Manage",exact:true}).click();
  await page.getByRole("link",{name:"Edit",exact:true}).click();
  await expect(page.getByPlaceholder("Price (₹)")).toHaveValue("4200");
});

test("a trek question includes the current ID and displays a source", async ({context, page}) => {
  await context.addCookies([{name:"access_token",value:"fixture",url:"http://127.0.0.1:18766"}]);
  await page.goto("/treks/ridge");
  await page.getByLabel("Trek question").fill("How long is this trek?");
  await page.getByRole("button",{name:"Ask",exact:true}).click();
  await expect(page.getByRole("link", {name:"Source · Dayara Bugyal"})).toBeVisible();
});

test("incomplete departures keep the homepage and catalogue usable", async ({page}) => {
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto("/");
  const departures = page.locator("#departures");
  await expect(departures.getByRole("link", {name:"Forest Pass"})).toBeVisible();
  await expect(departures.locator("time")).toHaveAttribute("datetime", "2030-05-01");
  await expect(departures.getByText("From ₹4,200")).toHaveCount(2);
  await expect(departures.getByText("6 seats available")).toHaveCount(2);
  await expect(departures.getByText("Date unavailable")).toHaveCount(2);
  await expect(departures.getByText(/Sold out|Free option/)).toHaveCount(0);

  await page.goto("/treks?q=incomplete");
  const cards = page.locator(".trek-card");
  await expect(cards.getByText("Date unavailable")).toHaveCount(2);
  await expect(cards.locator("time")).toHaveCount(0);
  await expect(cards.first().getByText(/Sold out|Free option/)).toHaveCount(0);
  await expect(cards.last().getByText("Sold out")).toBeVisible();
  await expect(cards.last().getByText("Free option")).toBeVisible();
  expect(errors).toEqual([]);
});

test("no results and failed search have different messages", async ({page}) => {
  await page.goto("/treks?q=empty");
  await expect(page.locator("#content").getByText(/No treks match/)).toBeVisible();
  await page.goto("/treks?q=offline");
  await expect(page.locator("#content").getByRole("alert").filter({hasText:/Unable to load/})).toBeVisible();
  await page.goto("/treks?q=legacy");
  await expect(page.getByText(/Unable to load treks/)).toBeVisible();
  await expect(page.locator(".trek-card")).toHaveCount(0);
});

test("stale batch responses cannot expose ineligible booking links or checkout", async ({page, context}) => {
  await context.addCookies([{name:"access_token", value:"fixture", url:"http://127.0.0.1:18766"}]);
  await page.goto("/treks/mixed");
  const departures = page.locator("#departures");
  await expect(departures.getByText(/2020-11-01/)).toHaveCount(0);
  await expect(departures.getByText("Sold out")).toBeVisible();
  await expect(departures.getByText("Unavailable", {exact:true})).toBeVisible();
  await expect(departures.getByRole("link", {name:"Book"})).toHaveAttribute("href", "/treks/mixed/book/open");
  for (const batch of ["departed", "full", "unpriced"]) {
    await page.goto(`/treks/mixed/book/${batch}`);
    await expect(page.getByText("This batch is no longer available.")).toBeVisible();
    await expect(page.getByRole("button", {name:/Pay|Confirm free/})).toHaveCount(0);
  }
});

test("open detail and checkout pages expire at 06:00 India time", async ({page, context}) => {
  await context.addCookies([{name:"access_token", value:"fixture", url:"http://127.0.0.1:18766"}]);
  await page.clock.install({time: new Date("2030-05-01T00:28:00Z")});
  await page.clock.pauseAt(new Date("2030-05-01T00:29:59Z"));
  await page.goto("/treks/ridge");
  const book = page.getByRole("link", {name:"Book", exact:true});
  await expect(book).toBeVisible();
  const checkout = await context.newPage();
  await checkout.goto("/treks/ridge/book/may");
  await expect(checkout.getByRole("button", {name:"Pay ₹4200"})).toBeVisible();
  await page.clock.fastForward(1000);
  await expect(page.getByText("No upcoming batches.")).toBeVisible();
  await expect(book).toHaveCount(0);
  await expect(checkout.getByText("This batch is no longer available.")).toBeVisible();
});

test("representative routes fit small and large screens", async ({page,context}) => {
  test.setTimeout(120000);
  await context.addCookies([{name:"access_token",value:"fixture",url:"http://127.0.0.1:18766"}]);
  for (const path of ["/", "/treks", "/treks/ridge", "/treks/ridge/book/may", "/dashboard",
    "/planned-treks/new", "/admin/bookings", "/admin", "/login", "/register", "/forgot-password",
    "/verify-otp", "/bookings/pending", "/planned-treks", "/admin/planned-treks"]) {
    await page.goto(path);
    await expect(page.locator("main h1").first()).toBeVisible();
    for (const width of [320,375,390,768,1024,1440,1920]) {
      await page.setViewportSize({width,height:850});
      if (path === "/" && width === 320) {
        await page.getByRole("button",{name:"Open menu"}).click();
        await expect(page.getByRole("navigation", {name:"Main"}).getByRole("link").first()).toBeFocused();
        await page.keyboard.press("Escape");
        await expect(page.getByRole("button",{name:"Open menu"})).toBeFocused();
      }
      if (path === "/" && [375,1440].includes(width)) {
        await page.getByRole("img", {name:/A hiker/}).evaluate(img => (img as HTMLImageElement).decode());
        await page.mouse.move(0,0);
        await page.screenshot({animations:"disabled",path:`.test-build/home-${width}.png`});
      }
      if (width === 375 && ["/treks/ridge", "/treks/ridge/book/may", "/dashboard"].includes(path)) {
        await page.screenshot({animations:"disabled", fullPage:true, path:`.test-build/${path.split("/").at(-1)}.png`});
      }
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect.soft(overflow, path + " at " + width).toBe(0);
    }
  }
});

test("a password reset fragment reaches the form without entering the request URL", async ({ page }) => {
  const requested: string[] = [];
  page.on("request", req => requested.push(req.url()));
  await page.goto("/reset-password#token=fixture-reset");
  await expect(page.getByRole("heading", {name:"Reset password"})).toBeVisible();
  expect(requested.some(url => url.includes("fixture-reset"))).toBe(false);
  await page.goto("/reset-password?token=old-link");
  await expect(page.getByRole("heading", {name:"Reset password"})).toBeVisible();
});

test("reduced motion and unavailable WebGL keep the hero searchable", async ({page}) => {
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.goto("/");
  const scene = page.locator(".scene");
  await scene.locator("img").evaluate(img => (img as HTMLImageElement).decode());
  await expect(scene.locator("canvas")).not.toHaveClass(/ready/);
  await page.emulateMedia({reducedMotion:"no-preference"});
  await page.addInitScript(() => {
    Object.defineProperty(HTMLCanvasElement.prototype,"getContext",{value:()=>null});
  });
  await page.reload();
  await expect(page.getByRole("searchbox")).toBeVisible();
  await expect(scene.locator("canvas")).not.toHaveClass(/ready/);
  await page.getByRole("searchbox").fill("Dayara");
  await page.getByRole("button",{name:"Search", exact:true}).click();
  await expect(page).toHaveURL(/q=Dayara/);
});

test("price bounds can be corrected without losing the current results", async ({page}) => {
  await page.goto("/treks?available=false");
  const filters = page.locator("form.filters");
  await expect(page.getByRole("button", {name:/Remove Open seats/})).toHaveCount(0);
  await filters.getByLabel("Min ₹").fill("4200");
  await filters.getByLabel("Max ₹").fill("2000");
  await filters.getByText("Apply filters").click();
  await expect(filters.getByRole("alert")).toContainText("Maximum price");
  await expect(filters.getByLabel("Max ₹")).toBeFocused();
  await expect(page.getByRole("link",{name:"Dayara Bugyal"})).toBeVisible();
  await filters.getByLabel("Max ₹").fill("4200");
  await filters.getByText("Apply filters").click();
  await expect(page).toHaveURL(/min_price=4200&max_price=4200/);
  await expect(filters.getByRole("alert")).toHaveCount(0);
});

test("mobile filters close on Escape, survive history and can be removed", async ({page}) => {
  await page.setViewportSize({width:375,height:800});
  await page.goto("/treks");
  const trigger=page.getByRole("button",{name:"Filters",exact:true});
  await trigger.click();
  const dialog=page.getByRole("dialog");
  await dialog.getByLabel("Region",{exact:true}).fill("Goa");
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
  await trigger.click();
  await expect(dialog.getByLabel("Region",{exact:true})).toHaveValue("");
  await dialog.getByLabel("Difficulty").selectOption("Moderate");
  await dialog.getByRole("button",{name:"Apply filters"}).click();
  const chip=page.getByRole("button",{name:"Remove Difficulty Moderate"});
  await expect(chip).toBeVisible();
  await chip.click();
  await expect(chip).toHaveCount(0);
  await page.goBack();
  await expect(chip).toBeVisible();
  await page.goForward();
  await expect(chip).toHaveCount(0);
});

test("booking information stays usable through slow and failed secondary requests", async ({context,page})=>{
  await context.addCookies([{name:"access_token",value:"fixture",url:"http://127.0.0.1:18766"}]);
  let release!:()=>void;
  const pause=new Promise<void>(resolve=>{release=resolve;});
  await page.route("**/api/proxy/treks/recommended",async route=>{
    await pause;
    await route.fulfill({json:[]});
  });
  await page.route("**/api/proxy/wishlist",r=>r.fulfill({status:503,json:{}}),{times:1});
  await page.goto("/dashboard");
  await expect(page.getByText("Needs attention")).toBeVisible();
  await expect(page.getByText("Loading Recommended for you…")).toBeAttached();
  await page.getByRole("button",{name:"Retry"}).click();
  await expect(page.getByText(/Save a trek with/)).toBeVisible();
  release();
  await expect(page.getByText(/Book or save a trek/)).toBeVisible();
});

test("long booking lists and names fit on narrow screens", async ({context,page})=>{
  await context.addCookies([{name:"access_token",value:"fixture",url:"http://127.0.0.1:18766"}]);
  await page.setViewportSize({width:320,height:800});
  await page.route("**/api/proxy/bookings",r=>r.fulfill({json:Array.from({length:80},(_,i)=>({
    id:String(i),trek_name:"Ridgeline".repeat(15),participant_count:2,start_date:"2035-02-01",
    end_date:"2035-02-04",payment_status:i?"paid":"refund_processing",status:i?"booked":"cancelled",
  }))}));
  await page.goto("/dashboard");
  await expect(page.locator(".history-row")).toHaveCount(80);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(320);
  await page.getByLabel("Filter bookings").selectOption("Refunds");
  await expect(page.locator(".history-row")).toHaveCount(1);
});

test("repeated wishlist activation sends a single request and waits for acknowledgement",async ({page,context})=>{
  await context.addCookies([{name:"access_token",value:"fixture",url:"http://127.0.0.1:18766"}]);
  let calls=0;
  let release!:()=>void;
  const pause=new Promise<void>(resolve=>{release=resolve;});
  await page.route("**/api/proxy/wishlist/ridge",async r=>{
    calls++;
    await pause;
    await r.fulfill({json:{}});
  });
  await page.goto("/treks");
  const save=page.locator(".heart");
  await expect(save).toHaveAttribute("aria-pressed","false");
  await save.dblclick();
  await expect(save).toBeDisabled();
  await expect(save).toHaveAttribute("aria-pressed","false");
  release();
  await expect(save).toHaveAttribute("aria-pressed","true");
  expect(calls).toBe(1);
});

test("streamed reviews hydrate after the administrator session resolves", async ({page,context})=>{
  const errors:string[]=[];
  page.on("pageerror", error=>errors.push(error.message));
  await context.addCookies([{name:"access_token",value:"fixture",url:"http://127.0.0.1:18766"}]);
  await page.goto("/treks/slow-reviews");
  await expect(page.getByText("A delayed review")).toBeVisible();
  await expect(page.getByRole("button",{name:"Remove review"})).toBeVisible();
  expect(errors).toEqual([]);
});
