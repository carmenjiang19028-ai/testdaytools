const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const path = require("node:path");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "..");
const origin = "https://testdaytools.com";
const daily = origin + "/dmv-permit-test-question-of-the-day.html";
const current = page => page.locator("[data-daily-card].is-active");
const stateSelect = page => page.locator("[data-daily-state]");
const activeQuiz = page => page.locator("[data-mode-panel].is-active [data-quiz], [data-quiz]:not([data-mode-panel] [data-quiz])");
const next = page => page.locator("[data-daily-next]").click();
let browser;
before(async () => { browser = await chromium.launch({ channel: "chrome", headless: true }); });
after(async () => { await browser?.close(); });

async function withSite(width, run, javaScriptEnabled = true) {
  const context = await browser.newContext({ viewport: { width, height: 800 }, isMobile: width < 600, hasTouch: width < 600, timezoneId: "America/Los_Angeles", javaScriptEnabled });
  try {
    await context.route(/^https?:/, route => route.abort());
    await context.route(origin + "/**", route => {
      const name = new URL(route.request().url()).pathname.slice(1);
      return route.fulfill({ path: path.join(root, name) });
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.clock.setFixedTime(new Date("2026-11-20T16:30:00Z"));
    await run(page);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
}

for (const width of [390, 1280]) {
  test(`${width}px: Texas and Illinois deep links override a saved state without changing it`, () =>
    withSite(width, async page => {
      await page.addInitScript(() => localStorage.setItem("tdt-dmv-journey:v1", JSON.stringify({ state: "florida" })));
      for (const state of ["texas", "illinois"]) {
        await page.goto(daily + "?state=" + state);
        assert.equal(await stateSelect(page).inputValue(), state);
        assert.equal(await current(page).getAttribute("data-state"), state);
      }
      await page.goto(daily);
      assert.equal(await stateSelect(page).inputValue(), "florida");
      await page.goto(daily + "?state=unsupported");
      assert.equal(await stateSelect(page).inputValue(), "all");
      assert.equal(await current(page).getAttribute("data-state"), "all");
    }));

  test(`${width}px: Texas rotates through three distinct rule decisions and a sign`, () =>
    withSite(width, async page => {
      await page.goto(daily + "?state=texas");
      const card = current(page);
      const cases = new Map([
        ["Learner license rules", [/at least one year of driving experience/, /licensed for that type of vehicle.*awake, sober/s, /TN\.521\.htm$/]],
        ["Night driving", [/Switch to low beams now/, /300-foot.*500 feet/s, /TN\.547\.htm$/]],
        ["Parking", [/left wheels within 18 inches/, /allows either curb.*local restrictions/s, /TN\.545\.htm$/]],
      ]);
      const start = await card.locator("h3").textContent();
      const prompts = new Set();
      for (let i = 0; i < 4; i++) {
        prompts.add(await card.locator("h3").textContent());
        const category = await card.getAttribute("data-category");
        const lesson = cases.get(category);
        if (lesson) {
          const [answer, explanation, href] = lesson;
          const source = card.locator("[data-daily-practice]");
          await card.getByRole("button", { name: answer }).press("Enter");
          const feedback = card.locator("[data-daily-feedback]");
          assert.equal(await feedback.textContent(), "Correct.");
          assert.match(await card.locator("[data-daily-explanation]").innerText(), explanation);
          await feedback.press("Tab");
          assert.equal(await source.evaluate(node => node === document.activeElement), true);
          assert.match(await source.getAttribute("href"), href);
          cases.delete(category);
        } else {
          assert.equal(await card.locator(".sign-art").count(), 1);
        }
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true);
        await next(page);
      }
      assert.equal(cases.size, 0);
      assert.equal(prompts.size, 4);
      assert.equal(await card.locator("h3").textContent(), start);
      assert.match(await page.locator("[data-daily-note]").textContent(), /Prompt 1 of 4/);
    }));

  test(`${width}px: the three sourced decks rotate without erasing feedback and link to the original source`, () =>
    withSite(width, async page => {
      for (const [state, total, focus] of [["florida", 6, "Passing"], ["pennsylvania", 7, "Move Over"], ["new-jersey", 7, "Turns"]]) {
        await page.goto(daily + "?state=" + state);
        const question = current(page);
        const prompts = new Set();
        let focusedCase;
        for (let i = 0; i < total; i++) {
          const prompt = await question.locator("h3").textContent();
          prompts.add(prompt);
          const source = question.locator("[data-daily-practice]");
          const bank = require("../content/site_data.json").quizzes[state.replace("-", "") + "Mock"];
          const item = bank.find(q => q.q === prompt && q.source && !q.condition);
          if (item) {
            const feedback = question.locator("[data-daily-feedback]");
            assert.equal(await source.getAttribute("href"), item.source.url);
            assert.equal(await source.textContent(), item.source.label);
            const correct = await question.getAttribute("data-answer");
            await question.locator(`[data-daily-choice]:not([data-daily-choice="${correct}"])`).first().click();
            assert.match(await feedback.textContent(), /^Not quite\./);
            assert.equal(await question.locator("[data-daily-explanation]").isVisible(), true);
            assert.equal(await source.isVisible(), true);
            await feedback.press("Tab");
            assert.equal(await source.evaluate(link => link === document.activeElement), true);
            if (item.category === focus) focusedCase = { prompt, correct, source: item.source.url };
          }
          await next(page);
        }
        assert.equal(prompts.size, total);
        assert.equal(await page.locator("[data-daily-note]").textContent(), `Prompt 1 of ${total}`);
        assert.ok(focusedCase);
        for (let i = 0; i < total && await question.locator("h3").textContent() !== focusedCase.prompt; i++) await next(page);
        assert.equal(await question.locator("h3").textContent(), focusedCase.prompt);
        assert.match(await question.locator("[data-daily-feedback]").textContent(), /^Not quite\./);
        assert.equal(await question.locator("[data-daily-choice]:enabled").count(), 0);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true);
        assert.equal(await question.getAttribute("data-answer"), focusedCase.correct);
        assert.equal(await question.locator("[data-daily-practice]").getAttribute("href"), focusedCase.source);
      }
    }));
}

test("the daily New Jersey Move Over item uses the same current source and answer as its source bank", () =>
  withSite(390, async page => {
    await page.goto(daily + "?state=new-jersey");
    const card = current(page);
    for (let i = 0; i < 7 && await card.getAttribute("data-category") !== "Move Over"; i++) await next(page);
    assert.equal(await card.getAttribute("data-category"), "Move Over");
    const label = "Reduce to a safe speed below the posted limit and be ready to stop";
    await card.getByRole("button", { name: label, exact: true }).press("Enter");
    assert.match(await card.locator("[data-daily-feedback]").textContent(), /^Correct/);
    const answer = await card.locator("[data-daily-explanation]").innerText();
    assert.match(answer, /does not set one fixed reduction/);
    const source = await card.locator("[data-daily-practice]").getAttribute("href");
    assert.equal(source, "https://pub.njleg.state.nj.us/Bills/2024/AL25/248_.PDF");
    const prompt = await card.locator("h3").textContent();
    const item = require("../content/site_data.json").quizzes.newjerseyMock.find(q => q.q === prompt);
    assert.equal(item.explanation, answer);
    assert.equal(item.source.url, source);
  }));

test("national visitors get only common signs and the daily prompt changes at local midnight", () =>
  withSite(390, async page => {
    await page.clock.setFixedTime(new Date("2026-11-21T07:59:00Z"));
    await page.goto(daily);
    assert.equal(await stateSelect(page).inputValue(), "all");
    assert.equal(await page.locator("[data-daily-card]").count(), 34);
    const prompts = new Set();
    for (let i = 0; i < 4; i++) {
      assert.equal(await current(page).getAttribute("data-state"), "all");
      prompts.add(await current(page).locator("h3").textContent());
      await next(page);
    }
    assert.equal(prompts.size, 4);
    const previous = await current(page).locator("h3").textContent();
    assert.match(await page.locator("[data-daily-date]").textContent(), /Nov 20.*Today's question/);
    await page.clock.setFixedTime(new Date("2026-11-21T08:01:00Z"));
    await page.reload();
    assert.match(await page.locator("[data-daily-date]").textContent(), /Nov 21.*Today's question/);
    assert.notEqual(await current(page).locator("h3").textContent(), previous);
  }));

for (const [width, blocking] of [[320, "disabled"], [1280, "failed"]]) {
  test(`${width}px: the initial warm-up can be answered without scripts (${blocking})`, () =>
    withSite(width, async page => {
      if (blocking === "failed") await page.route(origin + "/assets/app.js", route => route.abort());
      await page.goto(daily);
      const card = current(page);
      assert.equal(await card.getAttribute("data-state"), "all");
      assert.equal(await stateSelect(page).isVisible(), false);
      assert.equal(await card.locator("[data-daily-choice]:visible").count(), 0);
      const fallback = card.locator("[data-daily-self-check]");
      assert.ok(await fallback.isVisible());
      assert.equal(await fallback.getByRole("listitem").count(), 4);
      assert.ok(await card.getByRole("img", { name: /Red octagon.*STOP/ }).isVisible());
      assert.equal(await fallback.locator("details p").isVisible(), false);
      await fallback.getByText("Check the answer", { exact: true }).press("Enter");
      assert.match(await fallback.locator("details p").innerText(), /Come to a complete stop/);
      assert.ok(await card.locator("[data-daily-practice]").isVisible());
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    }, blocking !== "disabled"));
}

test("the focused image prompt exposes its graphic clue before the answer choices", () =>
  withSite(390, async page => {
    await page.goto(daily + "?state=all");
    assert.ok(await stateSelect(page).isVisible());
    assert.equal(await page.locator("[data-daily-self-check]:visible").count(), 0);
    await page.locator("[data-daily-next]").press("Enter");
    const question = current(page);
    const heading = question.getByRole("heading");
    const clue = question.getByRole("img");
    assert.equal(await heading.getAttribute("aria-describedby"), await clue.getAttribute("id"));
    assert.ok(await heading.evaluate(el => el === document.activeElement));
    const inspector = await page.context().newCDPSession(page);
    try {
      const { root } = await inspector.send("DOM.getDocument");
      const { nodeId } = await inspector.send("DOM.querySelector", { nodeId: root.nodeId, selector: ":focus" });
      const { nodes } = await inspector.send("Accessibility.getPartialAXTree", { nodeId, fetchRelatives: false });
      assert.ok(nodes[0].description?.value);
      assert.equal(nodes[0].description.value, await clue.getAttribute("aria-label"));
    } finally { await inspector.detach(); }
    await page.keyboard.press("Tab");
    assert.ok(await question.locator("[data-daily-choice]").first().evaluate(el => el === document.activeElement));
  }));

for (const width of [375, 1280]) {
  test(`${width}px: answer all daily cards and follow each local action into its real topic`, () =>
    withSite(width, async page => {
      await page.goto(daily);
      const cards = await page.locator("[data-daily-card]").evaluateAll(nodes => nodes.map(n => ({
        state: n.dataset.state, prompt: n.querySelector("h3").textContent,
        clue: n.querySelector(".sign-art")?.getAttribute("aria-label"),
      })));
      assert.equal(cards.length, 34);
      let drills = 0, references = 0;
      for (const { state, prompt, clue } of cards) {
        await page.goto(daily + "?state=" + state);
        const card = current(page);
        for (let n = 0; n < 7 && await card.locator("h3").textContent() !== prompt; n++) await next(page);
        assert.equal(await card.locator("h3").textContent(), prompt);
        const answer = await card.getAttribute("data-answer");
        await card.locator(`[data-daily-choice]:not([data-daily-choice="${answer}"])`).first().click();
        assert.ok(await card.locator("[data-daily-explanation]").isVisible());
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
        const link = card.locator("[data-daily-practice]");
        const target = new URL(await link.getAttribute("href"));
        if (target.origin !== origin) {
          assert.match(target.hostname, /(?:\.gov|^pub\.njleg\.state\.nj\.us)$/);
          assert.equal(await link.getAttribute("target"), "_blank");
          assert.ok(!clue);
          references++;
          continue;
        }
        const label = await link.innerText();
        if (width < 600) await link.tap();
        else await link.click();
        await page.waitForURL(url => url.pathname === target.pathname);
        const url = new URL(page.url());
        if (url.hash === "#practice") {
          drills++;
          assert.equal(url.searchParams.get("state"), state === "all" ? null : state);
          const quiz = activeQuiz(page);
          const focus = await quiz.locator("[data-quiz-filter]").inputValue();
          assert.equal(focus, url.searchParams.get("focus"));
          assert.ok(label.toLowerCase().includes(focus.toLowerCase()));
          const group = quiz.locator(`.question[data-category="${focus}"]`);
          assert.ok(await group.count());
          assert.match(await quiz.locator("[data-quiz-position]").textContent(), new RegExp("of " + await group.count() + "$"));
          assert.match(await quiz.locator(".question.is-active h3").innerText(), /^1\. /);
          const images = await group.locator("[data-quiz-image-key]").evaluateAll(nodes => nodes.map(n => n.ariaLabel));
          assert.ok(clue ? images.includes(clue) : images.some(text => text.includes("STOP")), prompt);
          await quiz.locator(".question.is-active [data-choice]").first().click();
          assert.ok(await quiz.locator(".question.is-active .feedback").innerText());
        } else if (url.hash === "#score-calculator") {
          assert.equal(await page.locator("[data-score-state]").inputValue(), state);
        } else {
          assert.equal(state, "florida");
          assert.match(await page.locator("main h1").textContent(), /Florida Class E/);
        }
      }
      assert.equal(drills, 12);
      assert.equal(references, 19);
    }));
}
