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

test("no results and failed search have different messages", async ({page}) => {
  await page.goto("/treks?q=empty");
  await expect(page.locator("#content").getByText(/No treks match/)).toBeVisible();
  await page.goto("/treks?q=offline");
  await expect(page.locator("#content").getByRole("alert").filter({hasText:/Unable to load/})).toBeVisible();
});

test("representative routes fit small and large screens", async ({page,context}) => {
  test.setTimeout(120000);
  await context.addCookies([{name:"access_token",value:"fixture",url:"http://127.0.0.1:18766"}]);
  for (const path of ["/", "/treks", "/treks/ridge", "/treks/ridge/book/may", "/dashboard",
    "/planned-treks/new", "/admin/bookings", "/admin", "/login", "/register", "/forgot-password",
    "/verify-otp", "/bookings/pending", "/planned-treks", "/admin/planned-treks"]) {
    await page.goto(path);
    await expect(page.locator("main h1").first()).toBeVisible();
    for (const width of [320,375,390,768,1024,1440]) {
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
