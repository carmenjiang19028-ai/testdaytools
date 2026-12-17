const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "..");
const origin = "https://testdaytools.com";
let browser;
before(async () => { browser = await chromium.launch({ channel: "chrome", headless: true }); });
after(async () => { await browser?.close(); });

async function checkoutContext(width, options) {
  const context = await browser.newContext({ viewport: { width, height: 800 }, ...options });
  await context.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (/^\/(?:_|content\/|scripts\/|tests\/|project-memory\/)/.test(url.pathname)) {
      return route.fulfill({ status: 404, body: "Not found" });
    }
    const destination = path.resolve(root, "." + (url.pathname === "/" ? "/index.html" : url.pathname));
    if (!destination.startsWith(root + path.sep) || !fs.existsSync(destination)) {
      return route.fulfill({ status: 404, body: "Not found" });
    }
    return route.fulfill({ path: destination });
  });
  return context;
}

for (const width of [320, 1280]) {
  test(`${width}px: canonical links, read-only state questions, and a table-first calculator`, async () => {
    const context = await checkoutContext(width, { javaScriptEnabled: false });
    try {
      const page = await context.newPage();
      await page.goto(origin);
      assert.equal(await page.locator("[data-state-card]").count(), 8);
      await page.locator("[data-state-card]").filter({ hasText: "New York" }).getByRole("link", { name: "Permit practice" }).click();
      assert.equal(new URL(page.url()).pathname, "/new-york-dmv-road-signs-practice.html");
      assert.equal(await page.locator("[data-guide-question=state]").count(), 10);
      assert.equal(await page.locator("[data-guide-question=sign]").count(), 10);
      const sign = page.locator(".state-sign-question").first();
      assert.ok(await sign.locator("img").isVisible());
      await sign.locator("summary").first().click();
      assert.ok(await sign.locator("details").first().getByText("Answer:", { exact: true }).isVisible());
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await page.locator(".site-header").getByRole("link", { name: "Can I miss?" }).click();
      assert.equal(await page.locator("#score-table tbody tr").count(), 7);
      const top = await page.locator("#score-table").boundingBox();
      const calc = await page.locator("#score-calculator").boundingBox();
      assert.ok(top.y < 700 && top.y < calc.y);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    } finally { await context.close(); }
  });
}

test("canonical practice links retain the selected mode on deliberate navigation", async () => {
  const context = await checkoutContext(1100);
  try {
    const page = await context.newPage();
    await page.goto(origin);
    const choice = page.locator('a[data-route-query*="mode=road-signs-starter"]').first();
    assert.equal(await choice.getAttribute("href"), origin + "/road-signs-practice-test.html");
    await choice.click();
    const selected = new URL(page.url());
    assert.equal(selected.pathname, "/road-signs-practice-test.html");
    assert.equal(selected.searchParams.get("mode"), "road-signs-starter");
    assert.equal(selected.hash, "#practice");
  } finally { await context.close(); }
});

test("exact Pennsylvania threshold and New York's separate sign condition still work", async () => {
  const context = await checkoutContext(1100);
  try {
    const page = await context.newPage();
    await page.goto(origin + "/dmv-permit-test-passing-score-calculator.html");
    const states = page.locator("[data-score-state]");
    const total = page.locator("[data-score-input-total]");
    const correct = page.locator("[data-score-input-correct]");
    const result = page.locator("[data-score-status]");
    const submit = page.locator("[data-score-check]");
    await states.selectOption("pennsylvania");
    await total.fill("18");
    await correct.fill("15");
    await submit.click();
    assert.match(await result.textContent(), /meet|pass/i);
    await states.selectOption("new-york");
    await total.fill("20");
    await correct.fill("14");
    await page.locator("[data-score-section-correct]").fill("1");
    await submit.click();
    assert.match(await result.textContent(), /1 more road-sign answer needed/i);
  } finally { await context.close(); }
});

test("the protected printable sheet still opens and scores its focused warning-sign round", async () => {
  const context = await checkoutContext(390);
  try {
    const page = await context.newPage();
    await page.goto(origin + "/dmv-road-signs-cheat-sheet.html");
    const link = page.getByRole("link", { name: "Practice 20 questions: Warning signs", exact: true });
    assert.equal(await link.getAttribute("href"), origin + "/road-signs-practice-test.html");
    await link.click();
    await page.waitForURL(url => url.searchParams.get("focus") === "sheet-warning");
    const quiz = page.locator('[data-mode-panel="road-signs-core"].is-active [data-quiz]');
    assert.equal(await quiz.locator("[data-quiz-filter]").inputValue(), "sheet-warning");
    assert.match(await quiz.locator("[data-quiz-position]").textContent(), /Question 1 of 20/);
    const question = quiz.locator(".question.is-active");
    const expected = await question.getAttribute("data-answer");
    await question.locator(`[data-choice="${expected}"]`).click();
    assert.match(await question.locator(".feedback").textContent(), /Correct/);
  } finally { await context.close(); }
});

test("the protected worksheet still returns from a contrast drill to the chosen answer", async () => {
  const context = await checkoutContext(390);
  try {
    const page = await context.newPage();
    await page.goto(origin + "/dmv-road-signs-cheat-sheet.html#online-worksheet");
    const part = page.locator("#online-worksheet .worksheet-part").nth(1);
    if (!(await part.evaluate(node => node.open))) await part.locator(":scope > summary").press("Enter");
    const answer = part.locator("details").filter({ hasText: "Check decision 1" });
    await answer.locator("summary").press("Enter");
    await answer.getByRole("link", { name: "Compare STOP and YIELD" }).press("Enter");
    await page.waitForURL(url => url.hash === "#lesson-stop-yield");
    await page.locator("#lesson-stop-yield").getByRole("link", { name: "Practice this distinction" }).press("Enter");
    await page.waitForURL(url => url.searchParams.get("concept") === "stop-yield");
    for (let i = 0; i < 3; i++) {
      await page.locator('[data-loop-option="0"]').press("Enter");
      await page.locator("[data-loop-next]").press("Enter");
      await page.locator("[data-loop-next]").press("Enter");
    }
    await page.getByRole("link", { name: "Return to this worksheet answer" }).press("Enter");
    await page.waitForURL(url => url.hash === "#worksheet-decision-1");
    assert.ok(await page.getByText("Check decision 1", { exact: true }).isVisible());
  } finally { await context.close(); }
});

test("old state and requirements URLs take visitors to the corresponding new page", async () => {
  const context = await checkoutContext(1100);
  try {
    const page = await context.newPage();
    for (const [old, current] of [
      ["new-york-dmv-permit-practice-test", "new-york-dmv-road-signs-practice"],
      ["dmv-permit-test-requirements-by-state", "dmv-permit-test-passing-score-calculator"],
    ]) {
      await page.goto(origin + "/" + old + ".html");
      await page.waitForURL(origin + "/" + current + ".html");
      assert.ok(await page.locator("h1").isVisible());
    }
    for (const retired of [
      "/ap-tools.html", "/sat-tools.html", "/skills-practice.html",
      "/virginia-dmv-road-signs-practice.html", "/_archive/step-1/ap-tools.html",
    ]) {
      assert.equal((await page.goto(origin + retired)).status(), 404);
    }
  } finally { await context.close(); }
});

const signPage = origin + "/road-signs-practice-test.html";
const logPage = origin + "/dmv-permit-test-mistake-log.html";
const planPage = origin + "/dmv-permit-test-study-plan.html";
const reviewPanel = "[data-sign-review]";
const activeQuiz = "[data-mode-panel].is-active [data-quiz]";
const activeQuestion = activeQuiz + " .question.is-active";

async function answerSign(page, correct) {
  const question = page.locator(activeQuestion);
  const answer = await question.getAttribute("data-answer");
  const selector = `[data-choice="${answer}"]`;
  await question.locator(correct ? selector : `[data-choice]:not(${selector})`).first().click();
  assert.match(await question.locator(".feedback").innerText(), correct ? /^Correct/ : /^Not quite/);
}

for (const width of [320, 390, 1280]) {
  test(`${width}px: a missed sheet question changes the plan and can be corrected from the log`, async () => {
    const context = await checkoutContext(width);
    try {
      const page = await context.newPage();
      page.setDefaultTimeout(4500);
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      const panel = page.locator(reviewPanel);
      const fit = async () => assert.ok(await page.evaluate(() =>
        document.documentElement.scrollWidth <= innerWidth + 1 &&
        [...document.querySelectorAll(".sign-review-row, .sign-review-links")].every(node => node.scrollWidth <= node.clientWidth + 1)));
      const plan = planPage + "?state=new-york&days=14&focus=road-signs#study-plan";
      await page.goto(plan);
      const steps = page.locator("[data-study-plan-list]");
      const original = await steps.innerText();
      await page.goto(origin + "/dmv-road-signs-cheat-sheet.html");
      await page.getByRole("link", { name: "Practice 20 questions: Warning signs", exact: true }).click();
      const prompt = await page.locator(activeQuestion).getAttribute("data-prompt");
      await answerSign(page, false);
      await fit();
      await page.locator(activeQuestion).getByText("Mistake log", { exact: true }).click();
      assert.equal(new URL(page.url()).pathname, "/dmv-permit-test-mistake-log.html");
      await panel.locator("li").first().waitFor();
      assert.ok((await panel.innerText()).includes(prompt));
      assert.equal(await panel.locator("img").evaluate(img => img.naturalWidth > 0), true);
      await fit();
      await page.locator("[data-mistake-state]").selectOption("new-york");
      await page.locator("[data-mistake-prompt]").fill("Independent note");
      await page.locator("[data-mistake-fix]").fill("Keep the note after a retry");
      await page.locator("[data-mistake-form] button[type=submit]").click();
      await page.goto(plan);
      assert.notEqual(await steps.innerText(), original);
      assert.match(await steps.innerText(), /warning signs/i);
      await fit();
      await steps.getByText("Open mistake log", { exact: true }).click();
      await page.reload();
      await panel.getByRole("link", { name: /Retry 1 question/ }).click();
      await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
      assert.equal(await page.locator(activeQuiz + " [data-quiz-filter]").inputValue(), "saved");
      assert.equal(await page.locator(activeQuestion).getAttribute("data-prompt"), prompt);
      assert.match(await page.locator(activeQuiz + " [data-quiz-position]").innerText(), /1 of 1/);
      await answerSign(page, false);
      await page.locator(activeQuestion).getByText("Study plan", { exact: true }).click();
      assert.equal(page.url(), plan);
      await steps.getByText("Retry misses in Full signs test", { exact: true }).first().waitFor();
      assert.equal(await page.locator("[data-study-days]").inputValue(), "14");
      await steps.getByText("Retry misses in Full signs test", { exact: true }).first().click();
      await answerSign(page, true);
      await page.locator(activeQuestion).getByText("Mistake log", { exact: true }).click();
      await panel.getByText(/Next recall check/).waitFor();
      assert.equal(await panel.locator(".sign-review-row").count(), 0);
      assert.match(await panel.innerText(), /Next recall check/);
      assert.match(await page.locator("[data-mistake-list]").innerText(), /Independent note/);
      await page.locator("[data-mistake-plan]").click();
      assert.equal(page.url(), plan);
      await panel.getByText(/Next recall check/).waitFor();
      // A corrected miss now moves the plan to delayed recall instead of its initial state.
      assert.match(await steps.innerText(), /Leave a gap/);
      assert.doesNotMatch(await steps.innerText(), /Retry misses/);
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  });
}

test("shared questions count once, clear in both modes, and update an open plan", async () => {
  const context = await checkoutContext(390);
  try {
    context.setDefaultTimeout(4500);
    const plan = await context.newPage();
    await plan.clock.install();
    await plan.goto(planPage + "?state=texas&focus=documents");
    const task = plan.locator("[data-study-plan-list] li").nth(1);
    const original = await task.innerText();
    const page = await context.newPage();
    for (const mode of ["road-signs-starter", "road-signs-core"]) {
      await page.goto(signPage + "?mode=" + mode + "#practice");
      await answerSign(page, false);
    }
    const panel = plan.locator(reviewPanel);
    await panel.getByText(/Some questions appear/).waitFor();
    assert.match(await panel.locator("h3").innerText(), /^1 road sign question/);
    assert.equal(await task.innerText(), original);
    await plan.locator("[data-study-weak]").selectOption("mixed");
    for (const days of ["3", "7", "14", "21"]) {
      await plan.locator("[data-study-days]").selectOption(days);
      assert.match(await task.innerText(), /Start with Stop/);
      assert.equal(await plan.locator("[data-study-plan-list] li").last().locator("[data-study-range]").textContent(), "Day " + days);
    }
    await page.goto(signPage + "?mode=road-signs-starter&focus=saved#practice");
    await answerSign(page, true);
    await panel.getByText(/Next recall check/).waitFor();
    assert.deepEqual(await page.evaluate(() => ["starter", "core"].map(mode =>
      JSON.parse(localStorage.getItem("tdt-mistakes:/road-signs-practice-test.html:road-signs-" + mode)))), [[], []]);
    await plan.clock.fastForward(86400001);
    await plan.reload();
    await panel.getByText("Review due signs").click();
    await plan.locator(activeQuiz + "[data-quiz-ready]").waitFor();
    assert.equal(await plan.locator(activeQuiz + " [data-quiz-filter]").inputValue(), "due");
    assert.match(await plan.locator(activeQuiz + " [data-quiz-position]").innerText(), /1 of 1/);
  } finally { await context.close(); }
});

test("legacy regulatory misses, stale IDs and corrupted banks stay separate from manual notes", async () => {
  const context = await checkoutContext(375);
  try {
    context.setDefaultTimeout(4500);
    const page = await context.newPage();
    await page.goto(origin + "/regulatory-traffic-signs-practice-test.html?mode=regulatory-signs-core#practice");
    await page.locator(activeQuestion).evaluate(question => {
      const key = "tdt-mistakes:/regulatory-traffic-signs-practice-test.html:regulatory-signs-core";
      const { prompt, category } = question.dataset;
      localStorage.setItem(key, JSON.stringify([{ prompt, category }, { prompt, category },
        { prompt: "<img src=x>", category, questionId: "retired" }]));
      localStorage.setItem("tdt-mistakes:/road-signs-practice-test.html:road-signs-core", "bad data");
    });
    await page.goto(logPage);
    const panel = page.locator(reviewPanel);
    assert.equal(await panel.locator("li").count(), 1);
    assert.match(await panel.innerText(), /could not be read/);
    assert.doesNotMatch(await panel.innerText(), /img src/);
    await panel.getByRole("link", { name: /Retry 1 question/ }).click();
    await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
    assert.equal(await page.locator(activeQuiz).getAttribute("data-mode-id"), "regulatory-signs-core");
    assert.match(await page.locator(activeQuiz + " [data-quiz-position]").innerText(), /1 of 1/);
    await answerSign(page, true);
    await page.goto(logPage);
    assert.equal(await panel.locator(".sign-review-row").count(), 0);
    assert.equal(await page.evaluate(() => localStorage.getItem("tdt-dmv-mistake-log")), null);
  } finally { await context.close(); }
});

test("blocked storage leaves a usable quiz, manual notes and a regular plan", async () => {
  const context = await checkoutContext(320);
  try {
    context.setDefaultTimeout(4500);
    await context.addInitScript(() => Object.defineProperty(window, "localStorage", {
      get() { throw new DOMException("Blocked", "SecurityError"); },
    }));
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    await page.goto(signPage);
    await answerSign(page, false);
    assert.match(await page.locator(activeQuestion + " .sign-review-links").innerText(), /unavailable/);
    await page.goto(logPage);
    assert.match(await page.locator(reviewPanel).innerText(), /unavailable/);
    assert.ok(await page.locator("[data-mistake-form]").isVisible());
    await page.goto(planPage + "?days=21&focus=road-signs");
    assert.match(await page.locator("[data-study-plan-list]").innerText(), /Day 21/i);
    assert.deepEqual(errors, []);
  } finally { await context.close(); }
});

test("the review index matches every live sign question in all four modes", async () => {
  const context = await checkoutContext(390);
  try {
    const page = await context.newPage();
    page.setDefaultTimeout(4500);
    const counts = [];
    for (const url of [signPage, origin + "/regulatory-traffic-signs-practice-test.html"]) {
      await page.goto(url);
      counts.push(...await page.locator("[data-quiz]").evaluateAll(quizzes => quizzes.map(quiz => {
        const rows = [...quiz.querySelectorAll(".question")].map(question => {
          const { category, prompt } = question.dataset;
          const image = question.querySelector("[data-quiz-image-key]").dataset.quizImageKey;
          const questionId = JSON.stringify([questionMasteryId(question), category, "image:" + image]);
          return { questionId, prompt, category };
        });
        localStorage.setItem(`tdt-mistakes:${location.pathname}:${quiz.dataset.modeId}`, JSON.stringify(rows));
        return rows.length;
      })));
    }
    await page.goto(logPage);
    const groups = page.locator(reviewPanel + " .sign-review-row");
    const sizes = await groups.evaluateAll(rows => rows.map(row => row.querySelectorAll("li").length));
    assert.deepEqual(sizes.sort((a, b) => a - b), counts.sort((a, b) => a - b));
    assert.match(await page.locator(reviewPanel + " h3").innerText(), /^56 road sign questions/);
  } finally { await context.close(); }
});

for (const width of [320, 1280]) {
  test(`${width}px: resume the baseline, compare full scores and advance only on delayed recall`, async () => {
    const context = await checkoutContext(width);
    try {
      context.setDefaultTimeout(4500);
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      await page.clock.install();
      const plan = planPage + "?state=new-york&days=14&focus=road-signs#study-plan";
      const summary = page.locator("[data-study-baseline]");
      const steps = page.locator("[data-study-plan-list]");
      const focus = page.locator("[data-study-focus-label]");
      const advance = async () => page.locator(activeQuiz + " [data-quiz-forward]").click();
      const backToPlan = async () => {
        await page.locator(activeQuestion).getByText("Study plan", { exact: true }).click();
        await page.waitForURL(plan);
        await page.waitForLoadState("load");
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      };
      await page.goto(plan);
      assert.match(await summary.innerText(), /Ready/);
      await steps.getByText("Start 10 sign questions").click();
      await answerSign(page, true);
      await advance();
      await answerSign(page, false);
      await backToPlan();
      assert.equal(await summary.innerText(), "2 of 10 answered");
      await steps.getByText("Resume 10-sign round").click();
      await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
      assert.match(await page.locator(activeQuiz + " [data-quiz-answered]").innerText(), /2 of 10/);
      for (let i = 2; i < 10; i++) {
        await advance();
        await answerSign(page, true);
      }
      await backToPlan();
      assert.equal(await summary.innerText(), "9/10 correct");
      assert.match(await steps.innerText(), /Baseline complete/);
      await steps.getByText(/Retry misses/).first().click();
      await answerSign(page, true);
      await backToPlan();
      assert.equal(await summary.innerText(), "9/10 correct");
      assert.match(await focus.innerText(), /scheduled/);
      assert.doesNotMatch(await steps.innerText(), /Retry misses/);
      await steps.getByText("Repeat the 10-sign baseline").click();
      for (let i = 0; i < 10; i++) {
        if (i) await advance();
        await answerSign(page, true);
      }
      await backToPlan();
      assert.equal(await summary.innerText(), "10/10 correct");
      assert.match(await page.locator("[data-study-baseline-note]").innerText(), /Previous round: 9\/10/);
      assert.match(await focus.innerText(), /scheduled/);
      await page.clock.fastForward(86401000);
      await steps.getByText("Practice due questions").waitFor();
      assert.match(await focus.innerText(), /due/);
      await steps.getByText("Practice due questions").click();
      await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
      assert.match(await page.locator(activeQuiz + " [data-quiz-position]").innerText(), /1 of 10/);
      for (let i = 0; i < 10; i++) {
        if (i) await advance();
        await answerSign(page, true);
      }
      await backToPlan();
      assert.match(await steps.innerText(), /different situation/);
      assert.match(await page.locator("[data-study-reason]").innerText(), /10 sign questions have reached weekly/);
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  });
}

test("a recurring miss takes priority over new misses and a falling score changes the recheck", async () => {
  const context = await checkoutContext(390);
  try {
    context.setDefaultTimeout(5000);
    const page = await context.newPage();
    const plan = planPage + "?state=texas&days=7&focus=mixed#study-plan";
    const steps = page.locator("[data-study-plan-list]");
    await page.goto(plan);
    for (const misses of [[8], [0, 1, 8]]) {
      await steps.getByText(misses.length === 1 ? "Start 10 sign questions" : "Repeat the 10-sign baseline").click();
      for (let i = 0; i < 10; i++) {
        if (i) await page.locator(activeQuiz + " [data-quiz-forward]").click();
        await answerSign(page, !misses.includes(i));
      }
      await page.locator(activeQuestion).getByText("Study plan", { exact: true }).click();
      await page.waitForURL(plan);
      await page.waitForLoadState("load");
    }
    assert.equal(await page.locator("[data-study-baseline]").innerText(), "7/10 correct");
    assert.match(await page.locator("[data-study-reason]").innerText(), /missed this question twice/);
    assert.match(await steps.innerText(), /Look again at Merge/);
    for (const days of ["3", "7", "14", "21"]) {
      await page.locator("[data-study-days]").selectOption(days);
      assert.match(await steps.innerText(), /9\/10 to 7\/10/);
    }
    await page.locator("[data-study-weak]").selectOption("rules");
    assert.match(await steps.innerText(), /Explain the rule/);
    assert.doesNotMatch(await steps.innerText(), /Look again at Merge/);
    await page.locator("[data-study-weak]").selectOption("mixed");
    await steps.getByText(/Retry misses/).first().click();
    await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
    assert.equal(await page.locator(activeQuestion + " [data-quiz-image-key]").getAttribute("data-quiz-image-key"), "merge");
    await answerSign(page, true);
    await page.locator(activeQuestion).getByText("Study plan", { exact: true }).click();
    await steps.getByText(/Work on regulatory signs first/).waitFor();
    assert.doesNotMatch(await steps.innerText(), /Look again at Merge/);
    assert.equal(await page.locator("[data-study-baseline]").innerText(), "7/10 correct");
  } finally { await context.close(); }
});

test("state self-checks stay separate from the scored baseline across all current guides", async () => {
  const context = await checkoutContext(375);
  try {
    context.setDefaultTimeout(4500);
    const plan = await context.newPage();
    const guide = await context.newPage();
    await plan.goto(planPage);
    const states = await plan.locator("[data-study-state] option").evaluateAll(options => options.map(o => o.value).filter(Boolean));
    assert.equal(states.length, 8);
    for (const state of states) {
      await plan.locator("[data-study-state]").selectOption(state);
      const href = await plan.locator("[data-study-practice]").getAttribute("href");
      assert.ok(href.startsWith(state + "-") && href.endsWith("#practice"));
      await guide.goto(new URL(href, origin).href);
      assert.equal(await guide.locator("#practice [data-guide-question=state]").count(), 10);
      await guide.locator("#practice [data-guide-question=state] summary").first().click();
      assert.equal(await plan.locator("[data-study-baseline]").innerText(), "Ready to start");
      assert.doesNotMatch(await plan.locator("[data-study-plan-list]").innerText(), /mixed score|Open mixed practice/i);
    }
  } finally { await context.close(); }
});

for (const width of [320, 1280]) {
  test(width + "px: eight state guides support paired decisions without JavaScript", async () => {
    const context = await checkoutContext(width, { javaScriptEnabled: false, hasTouch: width === 320 });
    try {
      const page = await context.newPage();
      const guides = JSON.parse(fs.readFileSync(path.join(root, "content/dmv_state_guides.json")));
      const prompts = new Set();
      for (const guide of guides) {
        await page.goto(origin + "/" + guide.slug + ".html");
        const pairs = page.locator(".state-sign-pair");
        assert.equal(await pairs.count(), 3);
        assert.equal(await page.locator("[data-guide-question=state]").count(), 10);
        const signs = page.locator("[data-guide-question=sign]");
        assert.equal(await signs.count(), 10);
        const images = page.locator(".state-sign-question img");
        assert.equal(await images.count(), 7);
        assert.ok(await images.evaluateAll(async nodes => {
          await Promise.all(nodes.map(img => { img.loading = "eager"; return img.decode(); }));
          return nodes.every(img => img.naturalWidth && img.alt);
        }));
        const first = signs.first().locator("summary");
        if (width === 320) await first.tap();
        else await first.press("Enter");
        assert.ok(await pairs.first().locator("a").first().isVisible());
        assert.equal(await pairs.first().locator("details[open]").count(), 1);
        await signs.evaluateAll(nodes => nodes.forEach(node => { node.open = true; }));
        for (const prompt of await signs.locator("summary").allTextContents()) {
          prompts.add(prompt.replace(/^\d+\. /, ""));
        }
        for (const [i, pair] of guide.signPractice.pairs.entries()) {
          assert.deepEqual(await pairs.nth(i).locator("a").evaluateAll(nodes => nodes.map(a => a.href)), [pair.url, pair.url]);
        }
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), guide.state);
      }
      assert.equal(prompts.size, 80);
    } finally { await context.close(); }
  });
}

for (const width of [320, 1280]) {
  test(width + "px: compare warning signs, explain a mistake and retry the original question", async () => {
    const context = await checkoutContext(width, { hasTouch: width === 320 });
    try {
      const page = await context.newPage();
      page.setDefaultTimeout(4500);
      const activate = node => width === 320 ? node.tap() : node.press("Enter");
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      for (const [image, anchor, correct] of [["stop-ahead", "advance-control", 1], ["slippery", "traction-check", 2], ["divided-highway", "divided-highway-check", null]]) {
        await page.goto(signPage + "?mode=road-signs-core#practice");
        const prompt = await page.locator(activeQuiz).evaluate((quiz, image) => {
          const q = quiz.querySelector('[data-quiz-image-key="' + image + '"]').closest(".question");
          const { prompt, category } = q.dataset;
          const questionId = JSON.stringify([questionMasteryId(q), category, "image:" + image]);
          localStorage.setItem("tdt-mistakes:" + location.pathname + ":road-signs-core", JSON.stringify([{ questionId, prompt, category }]));
          return prompt;
        }, image);
        await page.goto(logPage + "?state=illinois");
        await activate(page.locator(reviewPanel + " .review-lesson"));
        await page.waitForURL(url => url.hash === "#" + anchor);
        assert.equal(new URL(page.url()).searchParams.get("state"), "illinois");
        const drill = page.locator("#" + anchor);
        if (correct !== null) {
          const options = drill.locator(".decision-options details");
          assert.equal(await options.count(), 3);
          for (const i of [0, 1, 2]) {
            await activate(options.nth(i).locator("summary"));
            assert.equal(await options.nth(i).locator("strong").innerText(), i === correct ? "Correct." : "Try again.");
            assert.equal(await drill.locator(".decision-options details[open]").count(), 1);
          }
        }
        await activate(drill.locator(".contrast-transfer summary").last());
        assert.ok(await drill.locator(".contrast-transfer[open] p").first().isVisible());
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
        await activate(drill.locator("[data-picture-review-return] a"));
        await page.waitForURL(url => url.searchParams.get("focus") === "saved");
        assert.equal(new URL(page.url()).searchParams.get("state"), "illinois");
        assert.equal(await page.locator(activeQuestion).getAttribute("data-prompt"), prompt);
        await answerSign(page, true);
        await page.goto(logPage);
        assert.equal(await page.locator(reviewPanel + " .sign-review-row").count(), 0);
      }
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  });

  test(width + "px: local card lessons work without scripts and stay off the printed sheet", async () => {
    const context = await checkoutContext(width, { javaScriptEnabled: false });
    try {
      const page = await context.newPage();
      page.setDefaultTimeout(4000);
      await page.goto(origin + "/dmv-road-signs-cheat-sheet.html");
      assert.equal(await page.locator(".cheat-sign-card").count(), 31);
      for (const id of ["advance-control", "traction-check"]) {
        await page.locator('.sheet-lesson[href="#' + id + '"]').first().click();
        assert.equal(new URL(page.url()).hash, "#" + id);
        const block = page.locator("#" + id);
        await block.locator("summary").first().press("Enter");
        assert.ok(await block.locator("details[open] p").isVisible());
      }
      await page.emulateMedia({ media: "print" });
      assert.equal(await page.locator(".sheet-lesson:visible, .decision-check:visible").count(), 0);
      assert.equal(await page.locator(".cheat-sign-card:visible").count(), 31);
    } finally { await context.close(); }
  });
}

for (const width of [375, 1280]) {
  test(width + "px: each guide keeps its state through mistakes, plan, score and checklist", async () => {
    const touch = width < 600;
    const context = await checkoutContext(width, { hasTouch: touch, isMobile: touch });
    try {
      context.setDefaultTimeout(5000);
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", error => errors.push(error.message));
      const guides = JSON.parse(fs.readFileSync(path.join(root, "content/dmv_state_guides.json")));
      assert.equal(guides.length, 8);
      const travel = async (link, file, state) => {
        if (touch) await link.tap();
        else await link.click();
        await page.waitForURL(url => url.pathname === "/" + file);
        assert.equal(new URL(page.url()).searchParams.get("state"), state, page.url());
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      };
      const header = name => page.locator(".site-header").getByRole("link", { name, exact: true });
      const scoreFile = "dmv-permit-test-passing-score-calculator.html";
      const checklistFile = "dmv-test-day-checklist.html";
      for (const guide of guides) {
        const state = guide.state.toLowerCase().replaceAll(" ", "-");
        const guideURL = origin + "/" + guide.slug + ".html";
        // Another tab's saved preference must not override or be changed by this visit.
        const saved = state === "texas" ? "florida" : "texas";
        await page.goto(guideURL);
        await page.evaluate(preference => {
          localStorage.clear();
          localStorage.setItem("tdt-dmv-journey:v1", JSON.stringify({ state: preference }));
          localStorage.setItem("tdt-dmv-test-day:last-state", preference);
        }, saved);
        await page.reload();
        await travel(page.getByText("Take the picture quiz", { exact: true }), "road-signs-practice-test.html", state);
        await answerSign(page, false);
        await travel(page.locator(activeQuestion).getByText("Mistake log"), "dmv-permit-test-mistake-log.html", state);
        assert.equal(await page.locator("[data-mistake-state]").inputValue(), state);
        assert.equal(await page.locator(".sign-review-row li").count(), 1);
        await travel(page.locator("[data-mistake-plan]"), "dmv-permit-test-study-plan.html", state);
        assert.equal(await page.locator("[data-study-state]").inputValue(), state);
        assert.equal(await page.locator(".sign-review-row li").count(), 1);
        const unsupported = state === "michigan";
        const score = page.locator("[data-study-score]");
        assert.equal(await score.isVisible(), !unsupported);
        await travel(unsupported ? header("Can I miss?") : score, scoreFile, state);
        const scoreState = page.locator("[data-score-state]");
        assert.equal(await scoreState.inputValue(), unsupported ? "" : state);
        if (unsupported) {
          const alternative = page.locator("[data-dmv-state-alternative]");
          assert.ok(await alternative.isVisible());
          assert.match(await alternative.innerText(), /Michigan/);
          assert.match(await alternative.locator("a").getAttribute("href"), /^https:\/\/www\.michigan\.gov\/[^#]+$/);
          assert.equal(await page.locator("[data-score-checklist]").isVisible(), false);
        }
        await travel(unsupported ? header("Checklist") : page.locator("[data-score-checklist]"), checklistFile, state);
        const selector = page.locator("[data-dmv-checklist-state]");
        assert.equal(await selector.isVisible(), !unsupported);
        if (unsupported) {
          assert.equal(await selector.inputValue(), "");
          const alternative = page.locator("[data-dmv-checklist-alternative]");
          assert.ok(await alternative.isVisible());
          assert.match(await alternative.innerText(), /Michigan/);
          assert.match(await alternative.locator("a").getAttribute("href"), /^https:\/\/www\.michigan\.gov\/[^#]+$/);
        } else {
          assert.equal(await selector.inputValue(), state);
          await travel(page.locator("[data-checklist-score-link]"), scoreFile, state);
          assert.equal(await scoreState.inputValue(), state);
        }
        assert.deepEqual(await page.evaluate(() => [
          JSON.parse(localStorage.getItem("tdt-dmv-journey:v1")).state,
          localStorage.getItem("tdt-dmv-test-day:last-state"),
        ]), [saved, saved]);
        await page.goto(guideURL);
        await travel(header("Checklist"), checklistFile, state);
        await page.goto(guideURL);
        await travel(header("Can I miss?"), scoreFile, state);
        assert.equal(await scoreState.inputValue(), unsupported ? "" : state);
      }
      assert.deepEqual(errors, []);
    } finally { await context.close(); }
  });
}

test("changing state replaces the incoming route without changing another tab or a specific state link", async () => {
  const context = await checkoutContext(320, { hasTouch: true });
  try {
    context.setDefaultTimeout(4500);
    const page = await context.newPage();
    const other = await context.newPage();
    await other.goto(origin + "/texas-dmv-road-signs-practice.html");
    await page.goto(origin + "/dmv-permit-test-passing-score-calculator.html?state=new-york#score-calculator");
    await page.locator("[data-score-state]").selectOption("illinois");
    await page.reload();
    assert.equal(await page.locator("[data-score-state]").inputValue(), "illinois");
    await page.locator("[data-score-checklist]").tap();
    await page.waitForURL(/state=illinois#dmv-checklist$/);
    const select = page.locator("[data-dmv-checklist-state]");
    assert.equal(await select.inputValue(), "illinois");
    await page.locator('[data-dmv-check][value="identity"]').check();
    await select.selectOption("pennsylvania");
    assert.equal(await page.locator('[data-dmv-check][value="identity"]').isChecked(), false);
    await page.locator("[data-checklist-score-link]").tap();
    await page.waitForURL(/state=pennsylvania#score-calculator$/);
    assert.equal(await page.locator("[data-score-state]").inputValue(), "pennsylvania");
    await page.goBack();
    assert.equal(await select.inputValue(), "pennsylvania");
    await other.locator(".site-header").getByText("Checklist").tap();
    await other.waitForURL(url => url.searchParams.get("state") === "texas");
    assert.equal(await other.locator("[data-dmv-checklist-state]").inputValue(), "texas");
    await page.goto(planPage + "?state=texas");
    await page.locator("tr").filter({hasText:"Florida"}).getByRole("link", {name:"Checklist"}).tap();
    await page.waitForURL(/state=florida#dmv-checklist$/);
    assert.equal(await select.inputValue(), "florida");
  } finally { await context.close(); }
});

test("a guide, study sheet, quiz and score tool share state even when storage is blocked", async () => {
  const context = await checkoutContext(375, {isMobile:true, hasTouch:true});
  try {
    context.setDefaultTimeout(4500);
    await context.addInitScript(() => Object.defineProperty(window, "localStorage", {
      get() { throw new DOMException("Blocked", "SecurityError"); },
    }));
    const page = await context.newPage();
    await page.goto(origin + "/new-jersey-mvc-road-signs-practice.html?state=california");
    await page.getByText("Full printable road sign reference", {exact:true}).tap();
    await page.waitForURL(/cheat-sheet.html\?state=new-jersey/);
    await page.getByRole("link", {name:"Practice 20 questions: Warning signs",exact:true}).tap();
    await page.waitForURL(url => url.searchParams.get("focus") === "sheet-warning");
    assert.equal(new URL(page.url()).searchParams.get("state"), "new-jersey");
    await page.locator(".site-header").getByText("Can I miss?").tap();
    await page.waitForURL(/calculator.html\?state=new-jersey/);
    assert.equal(await page.locator("[data-score-state]").inputValue(), "new-jersey");
    await page.locator("[data-score-checklist]").tap();
    await page.waitForURL(/state=new-jersey#dmv-checklist$/);
    assert.equal(await page.locator("[data-dmv-checklist-state]").inputValue(), "new-jersey");
  } finally { await context.close(); }
});

test("Michigan never offers a default checklist as a saved choice", async () => {
  const context = await checkoutContext(320);
  try {
    context.setDefaultTimeout(4000);
    const page = await context.newPage();
    const url = origin + "/dmv-test-day-checklist.html?state=michigan#dmv-checklist";
    await page.goto(url);
    const restore = page.locator("[data-dmv-checklist-open-saved]");
    assert.equal(await restore.isVisible(), false);
    await page.evaluate(() => localStorage.setItem("tdt-dmv-test-day:last-state", "new-york"));
    await page.reload();
    assert.match(await restore.innerText(), /New York/);
    assert.equal(await page.locator("[data-dmv-checklist-state]").inputValue(), "");
    await restore.click();
    assert.equal(await page.locator("[data-dmv-checklist-state]").inputValue(), "new-york");
    await page.locator("[data-checklist-score-link]").click();
    await page.waitForURL(/state=new-york#score-calculator$/);
    assert.equal(await page.locator("[data-score-state]").inputValue(), "new-york");
  } finally { await context.close(); }
});

for (const width of [375, 1280]) {
  test(`${width}px: rule and sign links reach separate self-checks in all eight guides`, async () => {
    const context = await checkoutContext(width, { isMobile: width < 600, hasTouch: width < 600 });
    try {
      const page = await context.newPage();
      page.setDefaultTimeout(6000);
      const guides = require("../content/dmv_state_guides.json");
      const visit = async (link, guide, fragment) => {
        if (width < 600) await link.tap();
        else await link.click();
        await page.waitForURL(origin + "/" + guide.slug + ".html#" + fragment);
        assert.ok(await page.locator("#" + fragment).isVisible());
        const kind = fragment === "practice" ? "state" : "sign";
        const questions = page.locator(`[data-guide-question="${kind}"]`);
        assert.equal(await questions.count(), 10);
        await questions.first().locator("summary").click();
        assert.ok(await questions.first().getByText("Answer:", { exact: true }).isVisible());
      };
      for (const guide of guides) {
        const state = guide.state.toLowerCase().replaceAll(" ", "-");
        for (const [label, fragment] of [["Review rules", "practice"], ["Review signs", "sign-check"]]) {
          await page.goto(planPage + "?state=" + state);
          const row = page.locator("tr[data-score-row]").filter({ hasText: guide.state });
          await visit(row.getByRole("link", { name: label }), guide, fragment);
        }
        const check = async (selector, fragment) => {
          const link = page.locator(selector);
          assert.ok(await link.isVisible(), selector);
          const dest = await link.evaluate(a => [a.href, a.dataset.routeFragment]);
          assert.equal(dest[0], origin + "/" + guide.slug + ".html#" + fragment);
          assert.equal(dest[1], undefined);
        };
        await page.goto(origin + "/dmv-permit-test-mistake-log.html?state=" + state);
        await check("[data-mistake-practice]", "practice");
        await check("[data-mistake-signs]", "sign-check");
        if (state === "michigan") continue;
        await page.goto(origin + "/dmv-test-day-checklist.html?state=" + state);
        await check("[data-dmv-permit-link]", "practice");
        await check("[data-dmv-sign-link]", "sign-check");
        await page.goto(origin + "/dmv-permit-test-passing-score-calculator.html?state=" + state);
        await check("[data-score-practice]", "sign-check");
      }
    } finally { await context.close(); }
  });
}

test("retired local rounds cannot replace a live drill or erase stored history", async () => {
  const context = await checkoutContext(375);
  try {
    const page = await context.newPage();
    await page.goto(origin);
    await page.evaluate(() => {
      const old = { state: "florida", label: "Old exam", href: "florida-dmv-permit-practice-test.html?mode=mock#practice" };
      localStorage.setItem("tdt-recent-practice", JSON.stringify(old));
      localStorage.setItem("tdt-dmv-journey:v1", JSON.stringify({ state: old.state, sessions: [old] }));
      localStorage.setItem("tdt-dmv-mastery:v1", JSON.stringify({ items: { old: { ...old, dueAt: 1 } } }));
    });
    await page.goto(origin + "/dmv-practice.html");
    assert.doesNotMatch(await page.locator("main").innerText(), /Old exam|Full Mock Exam|mixed practice/i);
    await page.getByRole("link", { name: "My study path", exact: true }).click();
    assert.equal(await page.locator("[data-journey-recent]").isVisible(), false);
    assert.equal(await page.locator("[data-journey-review]").isVisible(), false);
    assert.doesNotMatch(await page.locator("main").innerText(), /Old exam|Full Mock Exam|mixed practice/i);
    assert.match(await page.locator("[data-journey-primary]").innerText(), /10 questions/);
    assert.match(await page.evaluate(() => localStorage.getItem("tdt-recent-practice")), /Old exam/);
    await page.locator("[data-journey-state]").selectOption("texas");
    await page.locator("[data-journey-rules]").click();
    await page.waitForURL(origin + "/texas-dmv-road-signs-practice.html#practice");
  } finally { await context.close(); }
});

for (const width of [320, 1280]) {
  test(width + "px: distinct study destinations and private learning events", async () => {
    const context = await checkoutContext(width);
    try {
      const page = await context.newPage();
      page.setDefaultTimeout(5500);
      const events = [];
      await page.exposeFunction("captureStudy", (name, params) => events.push({ name, params }));
      await page.addInitScript(() => {
        window.dataLayer = { push([type, name, params]) {
          if (type === "event") window.captureStudy(name, params);
        } };
      });
      const count = name => events.filter(e => e.name === name).length;
      await page.goto(origin);
      assert.equal(await page.locator("[data-dmv-journey]").count(), 1);
      assert.equal(await page.locator("[data-recent-practice]").isVisible(), false);
      await page.locator("#state-paths a").last().click();
      assert.equal(await page.locator("[data-dmv-journey]").count(), 0);
      assert.equal(await page.locator("[data-state-card]").count(), 8);
      await page.locator("[data-state-filter]").fill("Texas");
      await page.locator("[data-state-card]:visible").getByText("Permit practice", { exact: true }).click();
      await page.locator('a[href="#sign-check"]').first().click();
      assert.equal(new URL(page.url()).hash, "#sign-check");
      assert.equal(count("state_answer_revealed"), 0);
      const summary = page.locator("[data-guide-question=sign] summary").first();
      for (let i = 0; i < 3; i++) await summary.click();
      await page.locator("[data-guide-question=state] summary").first().press("Enter");
      await page.waitForFunction(() => JSON.parse(sessionStorage.getItem("tdt-value-path:v1"))?.actions.length >= 2);
      await page.goto(planPage + "?state=texas&days=7");
      assert.equal(count("state_answer_revealed"), 2);
      assert.equal(count("study_plan_adjusted"), 0);
      assert.equal(count("study_second_tool_used"), 0);
      await page.locator("[data-study-days]").selectOption("14");
      await page.locator("[data-study-weak]").selectOption("documents");
      await page.goto(logPage + "?state=texas");
      assert.equal(count("study_plan_adjusted"), 2);
      assert.equal(count("study_second_tool_used"), 1);
      const second = events.find(e => e.name === "study_second_tool_used").params;
      assert.equal(second.first_tool, "state_guide");
      assert.equal(second.second_tool, "study_plan");
      await page.locator("[data-mistake-prompt]").fill("private-note-123");
      await page.locator("[data-mistake-fix]").fill("private-fix-456");
      await page.locator("[data-mistake-form] button[type=submit]").click();
      await page.goto(signPage + "?mode=road-signs-starter#practice");
      assert.equal(count("mistake_note_saved"), 1);
      await answerSign(page, false);
      await page.locator(activeQuestion).getByText("Mistake log", { exact: true }).click();
      await page.locator(reviewPanel).getByRole("link", { name: /Retry 1 question/ }).click();
      await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
      assert.equal(count("sign_review_started"), 0);
      await answerSign(page, true);
      await page.goto(origin + "/dmv-permit-test-question-of-the-day.html");
      assert.equal(count("sign_review_started"), 1);
      assert.equal(events.find(e => e.name === "sign_review_started").params.source_section, "mistake_log");
      await page.locator("[data-daily-choice]:visible").first().click();
      await page.goto(origin + "/road-sign-learning-loop.html");
      assert.equal(count("daily_question_checked"), 1);
      const lesson = page.locator("details.contrast-transfer summary:visible").first();
      await lesson.click();
      await lesson.click();
      await lesson.click();
      await page.locator('[data-loop-option="0"]').click();
      assert.equal(count("lesson_question_checked"), 0);
      await page.locator("[data-loop-next]").click();
      await page.reload();
      assert.equal(count("lesson_question_checked"), 1);
      assert.equal(count("lesson_answer_revealed"), 1);
      assert.equal(count("study_second_tool_used"), 1);
      assert.doesNotMatch(JSON.stringify(events), /private-note-123|private-fix-456/);
    } finally { await context.close(); }
  });
}

for (const width of [375, 1280]) {
  test(width + "px: hub state selection and home resume preserve the unfinished round", async () => {
    const context = await checkoutContext(width);
    try {
      const page = await context.newPage();
      page.setDefaultTimeout(5000);
      await page.goto(origin + "/dmv-practice.html");
      await page.locator("[data-workbench-state]").selectOption("New York");
      await page.getByRole("link", { name: "My study path", exact: true }).click();
      await page.locator("[data-journey-state]:enabled").waitFor();
      assert.equal(await page.locator("[data-journey-state]").inputValue(), "new-york");
      await page.locator(".home-hero .lede a").first().click();
      await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
      assert.equal(new URL(page.url()).searchParams.get("state"), "new-york");
      assert.match(await page.locator(activeQuiz + " [data-quiz-position]").innerText(), /1 of 10/);
      await answerSign(page, true);
      await page.goto(origin);
      await page.locator("[data-recent-practice-link]").click();
      assert.equal(new URL(page.url()).searchParams.get("resume"), "1");
      assert.equal(new URL(page.url()).searchParams.get("state"), "new-york");
      await page.locator(activeQuiz + "[data-quiz-ready]").waitFor();
      assert.equal(await page.locator(activeQuiz + " .question .is-correct").count(), 1);
    } finally { await context.close(); }
  });
}
