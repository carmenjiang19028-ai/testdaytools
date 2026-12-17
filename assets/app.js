function cleanAnalyticsValue(value, fallback = "unknown") {
  const text = String(value ?? "").trim().replace(/\s+/g, " ");
  return (text || fallback).slice(0, 100);
}

function analyticsPathFromHref(href) {
  if (!href) return "";
  try {
    const url = new URL(href, window.location.href);
    return url.origin === window.location.origin ? `${url.pathname}${url.hash || ""}` : url.hostname;
  } catch (error) {
    return String(href).split("?")[0].slice(0, 100);
  }
}

const VALUE_PATH_STORAGE_KEY = "tdt-value-path:v1";
const VALUE_PATH_TIMEOUT_MS = 30 * 60 * 1000;
// A review round is still the picture quiz. A reveal is not a scored answer.
const LEARNING_TOOLS = new Map([
  ["mistake_note_saved", "mistake_log"],
  ["study_plan_adjusted", "study_plan"],
  ["state_answer_revealed", "state_guide"],
  ["lesson_answer_revealed", "sign_lesson"],
  ["lesson_question_checked", "sign_lesson"],
  ["daily_question_checked", "daily_question"],
]);
const VALUE_PATH_EVENTS = new Set([
  ...LEARNING_TOOLS.keys(),
  "quiz_start",
  "resource_download",
  "resource_print",
  "flashcard_mark",
  "study_state_change",
  "study_next_step_click",
  "sat_plan_generated",
  "sat_plan_saved",
  "sat_date_selected",
  "sat_august_plan_generated",
  "sat_august_plan_saved",
  "sat_goal_generated",
  "sat_goal_saved",
  "dmv_score_checked",
  "mastery_review_start",
]);
let pendingValueAction = null;

function meaningfulToolUse(eventName, params) {
  const pagePath = params.page_path || window.location.pathname || "/";
  let tool = LEARNING_TOOLS.get(eventName) || "";
  if (eventName === "quiz_start") tool = "picture_quiz";
  if (eventName === "flashcard_mark") tool = "sign_flashcards";
  if (eventName === "dmv_score_checked") tool = "passing_score_calculator";
  if (["sat_goal_generated", "sat_goal_saved"].includes(eventName)) tool = "sat_goal_planner";
  if (["sat_plan_generated", "sat_plan_saved"].includes(eventName)) tool = "sat_date_planner";
  if (["sat_august_plan_generated", "sat_august_plan_saved"].includes(eventName)) tool = "sat_seasonal_planner";
  if (["resource_download", "resource_print"].includes(eventName)) {
    tool = pagePath === "/sat-test-dates-2026-2027.html" ? "sat_date_planner"
      : pagePath === "/sat-august-22-2026-planning.html" ? "sat_seasonal_planner"
      : "printable_resource";
  }
  if (!tool) return null;
  return { tool, pagePath, action: eventName, resource: params.resource || "" };
}

function readValuePathState() {
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(VALUE_PATH_STORAGE_KEY) || "null");
    if (!saved || !Array.isArray(saved.actions)) return { actions: [], toolUses: [], lastActionAt: 0 };
    if (saved.lastActionAt && Date.now() - saved.lastActionAt > VALUE_PATH_TIMEOUT_MS) {
      return { actions: [], toolUses: [], lastActionAt: 0 };
    }
    return {
      actions: saved.actions.slice(-20),
      toolUses: Array.isArray(saved.toolUses) ? saved.toolUses.filter((use) => use?.tool && use?.pagePath).slice(0, 10) : [],
      secondToolTracked: saved.secondToolTracked === true,
      lastActionAt: Number(saved.lastActionAt) || 0,
    };
  } catch (error) {
    return { actions: [], toolUses: [], lastActionAt: 0 };
  }
}

function writeValuePathState(state) {
  try {
    window.sessionStorage.setItem(VALUE_PATH_STORAGE_KEY, JSON.stringify(state));
  } catch (error) {
    // Analytics remains optional when browser storage is blocked.
  }
}

function queueValuePathAction(eventName, params) {
  if (!VALUE_PATH_EVENTS.has(eventName)) return;
  if (!pendingValueAction) {
    pendingValueAction = {
      events: [],
      toolUses: [],
      pagePath: params.page_path,
      timer: window.setTimeout(flushValuePathAction, 0),
    };
  }
  pendingValueAction.events.push(eventName);
  const use = meaningfulToolUse(eventName, params);
  if (use) pendingValueAction.toolUses.push(use);
}

function flushValuePathAction() {
  const pending = pendingValueAction;
  pendingValueAction = null;
  if (!pending || typeof window.gtag !== "function") return;

  const state = readValuePathState();
  const actionName = [...new Set(pending.events)].join("+");
  state.actions.push({ name: actionName, at: Date.now() });
  state.actions = state.actions.slice(-20);
  state.lastActionAt = Date.now();
  // One gesture is one use; navigation and another mode of the same tool are not new tools.
  const use = pending.toolUses[0];
  if (use && !state.toolUses.some((previous) => previous.tool === use.tool)) state.toolUses.push(use);
  const secondToolReached = state.toolUses.length >= 2 && !state.secondToolTracked;
  if (secondToolReached) state.secondToolTracked = true;
  writeValuePathState(state);

  if (state.actions.length === 2) {
    window.gtag("event", "study_value_milestone", {
      page_path: pending.pagePath || window.location.pathname || "/",
      milestone: "second_tool_action",
      first_action: state.actions[0].name,
      second_action: actionName,
      action_index: 2,
      transport_type: "beacon",
    });
  }
  if (secondToolReached) {
    const first = state.toolUses[0];
    const second = state.toolUses[1];
    window.gtag("event", "study_second_tool_used", {
      page_path: second.pagePath,
      first_tool: first.tool,
      second_tool: second.tool,
      first_page_path: first.pagePath,
      first_action: first.action,
      second_action: second.action,
      first_resource: first.resource,
      tool: second.tool,
      source_section: first.tool,
      target_path: second.pagePath,
      section: first.tool,
      target: first.pagePath,
      measurement_version: "learning_v2",
      activity_window: "browser_tab_30min",
      transport_type: "beacon",
    });
  }
}

window.addEventListener("pagehide", flushValuePathAction);

function trackToolEvent(eventName, params = {}) {
  if (typeof window.gtag !== "function") return;
  const safeParams = {
    page_path: window.location.pathname || "/",
    transport_type: "beacon",
  };

  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    if (typeof value === "number" || typeof value === "boolean") {
      safeParams[key] = value;
      return;
    }
    safeParams[key] = cleanAnalyticsValue(value);
  });

  window.gtag("event", eventName, safeParams);
  queueValuePathAction(eventName, safeParams);
}

function initLearningReveals() {
  document.querySelectorAll("details[data-guide-question], details.contrast-transfer").forEach(item => {
    const summary = item.querySelector("summary");
    const onOpen = event => {
      if (!event.isTrusted || item.open) return;
      // Wait for the native summary action. Ignore automatic expansion and repeat visits.
      window.setTimeout(() => {
        if (!item.open) return;
        summary.removeEventListener("click", onOpen);
        if (item.dataset.guideQuestion) {
          trackToolEvent("state_answer_revealed", { section: item.dataset.guideQuestion });
        } else {
          trackToolEvent("lesson_answer_revealed");
        }
      }, 0);
    };
    summary?.addEventListener("click", onOpen);
  });
}

function reviewSource() {
  if (!document.referrer) return "unknown";
  const from = new URL(document.referrer);
  if (from.origin !== location.origin) return "unknown";
  if (from.pathname === "/dmv-permit-test-mistake-log.html") return "mistake_log";
  if (from.pathname === "/dmv-permit-test-study-plan.html") return "study_plan";
  return "other";
}

function initScoreEntryTracking() {
  document.querySelectorAll('a[href*="dmv-permit-test-passing-score-calculator.html"]').forEach((link) => {
    link.addEventListener("click", () => {
      let source = "internal_link";
      try {
        source = link.dataset.entrySource || new URL(link.href, window.location.href).searchParams.get("source") || source;
      } catch (error) {
        // The destination still works when URL parsing is unavailable.
      }
      trackToolEvent("score_tool_entry_click", {
        source,
        target: analyticsPathFromHref(link.href),
      });
    });
  });

  document.querySelectorAll(".score-entry-grid a").forEach((link) => {
    link.addEventListener("click", () => {
      trackToolEvent("score_direct_answer_click", {
        answer: link.querySelector("span")?.textContent || "score_calculator",
        target: analyticsPathFromHref(link.href),
      });
    });
  });
}

function studyLinkTarget(link) {
  const target = new URL(link.href);
  if (link.dataset.routeQuery) target.search = link.dataset.routeQuery;
  if (link.dataset.routeFragment) target.hash = link.dataset.routeFragment;
  return target;
}

function setStudyLink(link, href) {
  if (!href) return;
  const target = new URL(href, window.location.href);
  delete link.dataset.routeQuery;
  delete link.dataset.routeFragment;
  if (target.origin === window.location.origin && target.pathname.endsWith(".html")) {
    if (target.search) link.dataset.routeQuery = target.search.slice(1);
    if (target.hash && target.pathname !== window.location.pathname) {
      link.dataset.routeFragment = target.hash.slice(1);
      target.hash = "";
    }
    target.search = "";
  }
  link.href = target.href;
}

// State belongs to this route. Reading another guide must not change the saved
// dashboard preference or split the national quiz's shared mastery records.
const studyDestinations = new Set([
  "road-signs-practice-test.html", "regulatory-traffic-signs-practice-test.html",
  "dmv-road-signs-cheat-sheet.html", "dmv-road-sign-flashcards.html",
  "road-sign-shapes-and-colors-finder.html", "road-sign-learning-loop.html",
  "dmv-permit-test-mistake-log.html", "dmv-permit-test-study-plan.html",
  "dmv-permit-test-passing-score-calculator.html", "dmv-test-day-checklist.html",
  "dmv-practice.html", "dmv-permit-test-question-of-the-day.html", "index.html",
]);
const guideState = document.querySelector("[data-guide-state]")?.dataset.guideState;
const stateControls = [
  "[data-study-state]", "[data-mistake-state]", "[data-score-state]", "[data-dmv-checklist-state]",
  "[data-journey-state]", "[data-workbench-state]", "[data-daily-state]",
].join(",");
const stateSlug = /^[a-z]+(-[a-z]+)*$/;
let routeState = guideState || normalizeDmvState(new URLSearchParams(location.search).get("state"));
if (routeState === "all" || !stateSlug.test(routeState)) routeState = "";

function inheritStudyState(link, target) {
  const page = target.pathname.split("/").pop() || "index.html";
  if (!routeState || target.origin !== location.origin || !studyDestinations.has(page) ||
      target.searchParams.has("state") || link.getAttribute("href")?.startsWith("#")) return false;
  target.searchParams.set("state", routeState);
  return true;
}

// An explicit change replaces an incoming state even after reload or Back.
function changeStudyState(value) {
  routeState = value === "all" ? "" : normalizeDmvState(value);
  const url = new URL(location.href);
  if (url.searchParams.has("state")) {
    if (routeState) url.searchParams.set("state", routeState);
    else url.searchParams.delete("state");
    history.replaceState(history.state, "", url);
  }
}

function initStudyNavigation() {
  document.addEventListener("change", event => {
    if (event.target.matches(stateControls)) changeStudyState(event.target.value);
  }, true);
  // Materialize guide links for copy, keyboard navigation and opening a new tab.
  if (guideState) {
    document.querySelectorAll("a[href]").forEach(link => {
      const target = studyLinkTarget(link);
      if (inheritStudyState(link, target)) setPlanDestination(link, target.href);
    });
  }
  document.addEventListener("click", event => {
    const link = event.target instanceof Element && event.target.closest("a[href]");
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey || link.target || link.hasAttribute("download")) return;
    const routed = link.hasAttribute("data-route-query") || link.hasAttribute("data-route-fragment");
    if (!routed && !routeState) return;
    const target = studyLinkTarget(link);
    if (!inheritStudyState(link, target) && !routed) return;
    event.preventDefault();
    window.location.assign(target.href);
  });
}

const DMV_JOURNEY_STORAGE_KEY = "tdt-dmv-journey:v1";
const DMV_MASTERY_STORAGE_KEY = "tdt-dmv-mastery:v1";
const DMV_BASELINE_SIZE = 10;
const DAY_MS = 86400000;
const RECENT_PRACTICE_KEY = "tdt-recent-practice";
const INDEPENDENT_DMV_FOCUSES = ["saved", "due", "baseline"];
const RETIRED_DMV_ITEMS = [
  {
    page: "road-signs-practice-test.html", mode: "road-signs-core",
    prompt: "Why should permit-test practice include both sign meaning and driver action?",
    category: "Test strategy", replacementCategory: "Yielding in traffic", replacementSign: "image:yield", answer: 1,
    choices: [
      "Because signs only matter on highways",
      "Because test questions often ask what to do, not just what the sign is called",
      "Because colors are never tested",
      "Because state manuals do not explain signs",
    ],
  },
  {
    page: "regulatory-traffic-signs-practice-test.html", mode: "regulatory-signs-core",
    prompt: "What is the most useful way to study regulatory traffic signs for a permit test?",
    category: "Permit-test strategy", replacementCategory: "Yield at a separate turn", replacementSign: "image:yield", answer: 1,
    legacyFocus: true, legacyClue: "Yield sign used for permit-test strategy",
    choices: [
      "Memorize color only and ignore driver action",
      "Connect each sign to the action it requires or prohibits",
      "Study only blue service signs",
      "Skip state handbook wording completely",
    ],
  },
  {
    page: "new-york-dmv-permit-practice-test.html", mode: "mock", state: "new-york",
    prompt: "If you are drowsy while driving, the safest choice is to:",
    category: "Driver fitness", replacementCategory: "Passing", answer: 0,
    replacementPrompt: "On a New York road with one travel lane each way, a car ahead is waiting to turn left. There is a solid double yellow center line and a clear paved shoulder. No sign or officer directs you to use the shoulder. What should you do?",
    name: "New York passing",
    choices: ["Pull over safely and rest", "Drink water and keep going no matter what", "Follow another car closely"],
  },
  ...[
    [
      "New York red arrow", "Signals",
      "If a traffic light turns yellow as you approach, the safest general choice is to:",
      "Outside New York City, you want to turn right. The signal for your turn shows a steady red right arrow while through traffic has a green light. The crosswalk is clear and no sign separately prohibits a turn on red. What should you do?",
      ["Stop if you can do so safely", "Accelerate no matter the distance", "Close your eyes through the intersection"],
    ],
    [
      "New York bike-lane door", "Vulnerable road users",
      "When passing a bicyclist, you should:",
      "You are parked at the curb on a New York street. A marked bike lane runs beside your driver's door, and a bicyclist is coming up from behind in that lane. What should you do before getting out?",
      ["Leave safe space and pass only when legal and safe", "Pass as closely as possible", "Drive on the sidewalk"],
    ],
  ].map(([name, category, prompt, replacementPrompt, choices]) => ({
    page: "new-york-dmv-permit-practice-test.html", mode: "mock", state: "new-york",
    name, category, prompt, replacementPrompt, choices, answer: 0, replacementCategory: category,
  })),
  {
    page: "road-signs-practice-test.html", mode: "road-signs-core", name: "highway merge",
    prompt: "When traffic is merging, what creates the safest gap?",
    category: "Traffic flow warning signs", replacementCategory: "Traffic flow warning signs", replacementSign: "image:merge", answer: 0,
    replacementPrompt: "Your on-ramp is about to join the highway. A car is beside you in the lane you need to enter. What should you do?",
    choices: [
      "Matching traffic speed while adjusting space early", "Stopping in the through lane",
      "Blocking the merging lane", "Driving beside another vehicle through the merge point",
    ],
  },
  {
    page: "road-signs-practice-test.html", mode: "road-signs-core", name: "no-passing",
    prompt: "What should you do when a no-passing zone begins before a hill or curve?",
    category: "Passing signs", replacementCategory: "Passing signs", replacementSign: "image:no-passing", answer: 0,
    replacementPrompt: "You are behind a slower car on a two-lane road. The oncoming lane looks empty, but you have reached this sign. What should you do?",
    choices: [
      "Finish any pass only if you can do so without entering the prohibited zone",
      "Start a pass because traffic is slower uphill", "Use the shoulder to pass",
      "Ignore the sign when the center line is visible",
    ],
  },
  ...[
    ["florida-dmv", "florida", "quick", "On a highway outside a Florida municipality, you need to check directions. Your car works normally and a legal pull-off is available. Where should you stop?"],
    ["pennsylvania-dmv", "pennsylvania", "mock", "You parallel park facing the same way as traffic on a two-way Pennsylvania street. The space allows parking, but your right wheels are 17 inches from the right curb. What should you change?"],
    ["new-jersey-mvc", "new-jersey", "mock", "You are choosing a parallel parking space in New Jersey. Measuring from the closest point of your car to a fire hydrant, which distance meets the hydrant rule if the space is otherwise legal?"],
  ].map(([slug, state, mode, replacementPrompt]) => ({
    page: `${slug}-permit-practice-test.html`, state, mode, replacementPrompt, name: "red curb",
    prompt: "What does a red curb usually mean?", answer: 2,
    category: "Parking signs", replacementCategory: "Parking", legacyFocus: true,
    choices: ["Loading zone for passengers only", "Parking allowed for a short time", "No stopping, standing, or parking"],
  })),
  ...[
    ["florida-dmv", "florida", "Passing", "You are behind a slow-moving car on a two-way Florida road. The yellow center line is broken, the oncoming lane looks clear, and a railroad crossing is 60 feet ahead. May you cross the center line to pass now?"],
    ["pennsylvania-dmv", "pennsylvania", "Move Over", "On a Pennsylvania highway posted at 55 mph, a police car with flashing lights is stopped on the right shoulder at a traffic stop. The lane to your left is occupied, so you cannot safely move over. How should you pass?"],
    ["new-jersey-mvc", "new-jersey", "Turns", "In New Jersey you are turning left from a one-way street onto another one-way street with two open lanes. The light is green, the intersection is clear, and no signs or markings direct a different path. Which lane should you enter?"],
  ].map(([slug, state, replacementCategory, replacementPrompt]) => ({
    page: `${slug}-permit-practice-test.html`, state, mode: "mock", replacementPrompt, name: "passing duplicate",
    prompt: "If a vehicle behind you wants to pass on a two-lane road, you should:", answer: 0,
    category: "Passing", replacementCategory,
    choices: ["Keep right and do not increase speed", "Move toward the center line", "Brake suddenly"],
  })),
];
const retiredDmvMasteryIds = new Set(RETIRED_DMV_ITEMS.map(item =>
  `${item.state || "general"}|${masteryToken(item.prompt)}|${masteryToken(item.choices[item.answer])}`));

const currentDmvQuizFocus = (focus) => {
  const page = window.location.pathname.split("/").pop();
  const former = RETIRED_DMV_ITEMS.find(item =>
    item.legacyFocus && item.page === page && item.category.toLowerCase() === focus.toLowerCase());
  return former?.replacementCategory || focus;
};

const recentPracticeStorageKey = (focus) => INDEPENDENT_DMV_FOCUSES.includes(focus)
  ? `${RECENT_PRACTICE_KEY}:${focus}` : RECENT_PRACTICE_KEY;

function createLocalPracticeId() {
  return Array.from(window.crypto.getRandomValues(new Uint32Array(4)),
    (part) => part.toString(16).padStart(8, "0")).join("");
}

function readRecentPractice(key = RECENT_PRACTICE_KEY) {
  try {
    return JSON.parse(window.localStorage.getItem(key) || "null");
  } catch (error) {
    return null;
  }
}

function readUnfinishedPractice(href, key) {
  // Older drafts of review exercises used the original, unsuffixed key.
  for (const candidate of new Set([key, RECENT_PRACTICE_KEY])) {
    const progress = readRecentPractice(candidate);
    if (progress?.href === href && progress.draft) return { key: candidate, progress };
  }
  return null;
}

function livePictureRound(url) {
  const modes = {
    "/road-signs-practice-test.html": ["road-signs-starter", "road-signs-core"],
    "/regulatory-traffic-signs-practice-test.html": ["regulatory-signs-starter", "regulatory-signs-core"],
  };
  const mode = url.searchParams.get("mode");
  return url.origin === location.origin && Object.hasOwn(modes, url.pathname) &&
    (!mode || modes[url.pathname].includes(mode));
}

function recentPracticeHref(progress) {
  if (typeof progress?.href !== "string" || !/^[a-z0-9-]+\.html(?:\?[^#]*)?#practice$/.test(progress.href)) return "";
  const href = new URL(progress.href, window.location.href);
  if (!livePictureRound(href)) return "";
  if (!progress.draft) return progress.href;
  href.searchParams.set("resume", "1");
  return href.pathname.split("/").pop() + href.search + href.hash;
}

function normalizeDmvState(value) {
  return String(value || "")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, "-");
}

function annotateDmvStateLink(link, option, path) {
  if (!link || !option) return;
  link.dataset.dmvStateLink = "true";
  link.dataset.dmvState = option.dataset.state || option.value || option.textContent.trim();
  link.dataset.dmvPath = path;
}

function localDayStamp(timestamp = Date.now()) {
  const date = new Date(timestamp);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function readDmvMastery() {
  try {
    const saved = JSON.parse(window.localStorage.getItem(DMV_MASTERY_STORAGE_KEY) || "null");
    if (saved && typeof saved === "object") {
      return {
        items: saved.items && typeof saved.items === "object" ? saved.items : {},
        updatedAt: Number(saved.updatedAt) || 0,
      };
    }
  } catch (error) {
    // Quizzes still work without a persistent review queue.
  }
  return { items: {}, updatedAt: 0 };
}

function saveDmvMastery(mastery) {
  const recentItems = Object.entries(mastery.items || {})
    .sort(([, a], [, b]) => Number(b?.updatedAt) - Number(a?.updatedAt))
    .slice(0, 400);
  mastery.items = Object.fromEntries(recentItems);
  mastery.updatedAt = Date.now();
  try {
    window.localStorage.setItem(DMV_MASTERY_STORAGE_KEY, JSON.stringify(mastery));
  } catch (error) {
    return;
  }
  document.dispatchEvent(new CustomEvent("tdt:dmv-mastery", { detail: mastery }));
}

function masteryToken(value) {
  return String(value || "")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ")
    .slice(0, 220);
}

function questionMasteryId(question, state = "") {
  const prompt = question.dataset.prompt || question.querySelector("h3")?.textContent || "question";
  const answer = question.querySelector(`[data-choice="${question.dataset.answer}"]`)?.textContent || "answer";
  return masteryId(state, prompt, answer);
}

function masteryId(state, prompt, answer) {
  return `${normalizeDmvState(state) || "general"}|${masteryToken(prompt)}|${masteryToken(answer)}`;
}

function compareDueSigns(a, b) {
  return b.record.misses - a.record.misses || a.record.dueAt - b.record.dueAt;
}

function isDmvReviewDue(record, now) {
  const dueAt = Number(record?.dueAt);
  return Number.isFinite(dueAt) && dueAt > 0 && dueAt <= now;
}

function getDmvMasterySummary(state = "", mastery = readDmvMastery()) {
  const selectedState = normalizeDmvState(state);
  const now = Date.now();
  const records = Object.entries(mastery.items).filter(([id, item]) => {
    if (retiredDmvMasteryIds.has(id)) return false;
    if (item?.href && !recentPracticeHref(item)) return false;
    const itemState = normalizeDmvState(item?.state);
    return !selectedState || itemState === selectedState || itemState === "general";
  });
  const items = records.map(([, item]) => item);
  // The same prompt and correct answer can appear in shared and state practice.
  const distinct = new Set(records.map(([id]) => id.slice(id.indexOf("|") + 1)));
  const learning = items.filter((item) => !Number(item.reliableAt));
  const dueItems = items
    .filter((item) => isDmvReviewDue(item, now))
    .sort((a, b) => Number(a.dueAt) - Number(b.dueAt) || Number(a.updatedAt) - Number(b.updatedAt));
  return {
    attempted: distinct.size,
    learning: learning.length,
    reliable: items.length - learning.length,
    due: dueItems.length,
    dueItem: dueItems[0] || null,
  };
}

function recordQuestionMastery({ question, correct, state, label, mode }) {
  const mastery = readDmvMastery();
  const id = questionMasteryId(question, state);
  const now = Date.now();
  const previous = mastery.items[id] || {};
  const priorCorrect = Number(previous.correctStreak) || 0;
  const priorDue = Number(previous.dueAt);
  // Immediate retries are practice, not a separate recall at the scheduled time.
  const scheduledRecall = priorCorrect > 0 && isDmvReviewDue(previous, now);
  const correctStreak = correct ? Math.max(1, priorCorrect + Number(scheduledRecall)) : 0;
  const dueAt = !correct ? now
    : priorCorrect > 0 && Number.isFinite(priorDue) && priorDue > now ? priorDue
    : now + (correctStreak >= 2 ? 7 : 1) * DAY_MS;
  const becameReliable = correctStreak >= 2 && !Number(previous.reliableAt);
  const pageName = window.location.pathname.split("/").pop() || "dmv-practice.html";
  mastery.items[id] = {
    state: normalizeDmvState(state) || "general",
    prompt: cleanAnalyticsValue(question.dataset.prompt || question.querySelector("h3")?.textContent, "Practice question"),
    category: cleanAnalyticsValue(question.dataset.category, "Review topic"),
    label: cleanAnalyticsValue(label, "DMV practice"),
    href: `${pageName}?mode=${encodeURIComponent(mode || "default")}&focus=due#practice`,
    attempts: (Number(previous.attempts) || 0) + 1,
    misses: (Number(previous.misses) || 0) + (correct ? 0 : 1),
    correctStreak,
    dueAt,
    reliableAt: correctStreak >= 2 ? Number(previous.reliableAt) || now : 0,
    updatedAt: now,
  };
  saveDmvMastery(mastery);
  return { record: mastery.items[id], becameReliable };
}

function readDmvJourney() {
  try {
    const saved = JSON.parse(window.localStorage.getItem(DMV_JOURNEY_STORAGE_KEY) || "null");
    if (saved && typeof saved === "object") {
      return {
        state: normalizeDmvState(saved.state),
        days: saved.days && typeof saved.days === "object" ? saved.days : {},
        sessions: Array.isArray(saved.sessions) ? saved.sessions : [],
        weak: saved.weak && typeof saved.weak === "object" ? saved.weak : {},
        updatedAt: Number(saved.updatedAt) || 0,
      };
    }
  } catch (error) {
    // The study path still works as a one-visit tool when storage is blocked.
  }
  return { state: "", days: {}, sessions: [], weak: {}, updatedAt: 0 };
}

function saveDmvJourney(journey) {
  const recentDays = Object.entries(journey.days || {})
    .sort(([a], [b]) => b.localeCompare(a))
    .slice(0, 30);
  journey.days = Object.fromEntries(recentDays);
  journey.sessions = (journey.sessions || []).slice(0, 20);
  journey.updatedAt = Date.now();
  try {
    window.localStorage.setItem(DMV_JOURNEY_STORAGE_KEY, JSON.stringify(journey));
  } catch (error) {
    return;
  }
  document.dispatchEvent(new CustomEvent("tdt:dmv-progress", { detail: journey }));
}

function setDmvJourneyState(value, { checklistAvailable = true } = {}) {
  const state = normalizeDmvState(value);
  if (!state) return;
  const journey = readDmvJourney();
  if (journey.state === state) return;
  journey.state = state;
  if (checklistAvailable) {
    try {
      window.localStorage.setItem("tdt-dmv-test-day:last-state", state);
    } catch (error) {
      // State still changes for this visit when storage is blocked.
    }
  }
  saveDmvJourney(journey);
  document.dispatchEvent(new CustomEvent("tdt:dmv-state", { detail: { state } }));
}

function recordDmvAnswer({ correct, category, state }) {
  const journey = readDmvJourney();
  const selectedState = normalizeDmvState(state || journey.state);
  if (selectedState) journey.state = selectedState;
  const stamp = localDayStamp();
  const day = journey.days[stamp] || { answered: 0, correct: 0, sessions: 0 };
  day.answered = (Number(day.answered) || 0) + 1;
  day.correct = (Number(day.correct) || 0) + (correct ? 1 : 0);
  journey.days[stamp] = day;
  if (!correct && category) {
    journey.weak[category] = (Number(journey.weak[category]) || 0) + 1;
  }
  saveDmvJourney(journey);
}

function recordDmvSession({ roundId, label, href, total, correct, missed, weak, state, mode, fullRound, practiceTargetMet }) {
  const journey = readDmvJourney();
  const previousIndex = journey.sessions.findIndex((session) => session.roundId === roundId);
  const previous = journey.sessions[previousIndex];
  if (previous && (previous.fullRound || !fullRound)) return;
  const selectedState = normalizeDmvState(state || journey.state);
  if (selectedState) journey.state = selectedState;
  const completedAt = Date.now();
  const stamp = localDayStamp(completedAt);
  const previousStamp = previous ? localDayStamp(previous.completedAt) : "";
  if (previous) {
    journey.sessions.splice(previousIndex, 1);
    if (previousStamp !== stamp && journey.days[previousStamp]) {
      const day = journey.days[previousStamp];
      day.sessions = Math.max(0, (Number(day.sessions) || 0) - 1);
    }
  }
  if (previousStamp !== stamp) {
    const day = journey.days[stamp] || { answered: 0, correct: 0, sessions: 0 };
    day.sessions = (Number(day.sessions) || 0) + 1;
    journey.days[stamp] = day;
  }
  const percent = total ? Math.round((correct / total) * 100) : 0;
  journey.sessions.unshift({
    roundId,
    label,
    href,
    total,
    correct,
    missed,
    percent,
    weak: Array.isArray(weak) ? weak.slice(0, 3) : [],
    state: normalizeDmvState(state || routeState || selectedState),
    mode,
    fullRound,
    practiceTargetMet,
    completedAt,
  });
  saveDmvJourney(journey);
}

function closestAnalyticsSection(element) {
  const section = element.closest(
    ".pocket-tabs, .home-quick-links, .pocket-tool-list, .home-state-preview-actions, .home-bottom-nav, .home-tool-roles, .home-start, .home-popular, .state-card-actions"
  );
  if (!section) return "home";
  if (section.classList.contains("pocket-tabs")) return "hero_tabs";
  if (section.classList.contains("home-quick-links")) return "hero_quick_links";
  if (section.classList.contains("pocket-tool-list")) return "diagnostic_tool_list";
  if (section.classList.contains("home-state-preview-actions")) return "state_preview";
  if (section.classList.contains("home-bottom-nav")) return "mobile_bottom_nav";
  if (section.classList.contains("home-tool-roles")) return "tool_roles";
  if (section.classList.contains("home-start")) return "start_cards";
  if (section.classList.contains("home-popular")) return "popular_tools";
  if (section.classList.contains("state-card-actions")) return "state_cards";
  return "home";
}

function isOfficialSourceLink(link) {
  const text = cleanAnalyticsValue(link.textContent || link.getAttribute("aria-label") || "", "");
  const href = link.getAttribute("href") || "";
  if (link.matches("[data-workbench-source], [data-study-source], [data-requirements-source], [data-score-source], [data-dmv-manual-link], [data-dmv-pack-official]")) {
    return true;
  }
  if (/official|source|manual|handbook/i.test(text)) return /^https?:\/\//i.test(href);
  try {
    const url = new URL(href, window.location.href);
    if (url.origin === window.location.origin) return false;
    return /dmv|dps|mvc|flhsmv|penndot|ilsos|ny\.gov|ca\.gov|tx|pa\.gov|nj\.gov|collegeboard/i.test(url.hostname);
  } catch (error) {
    return false;
  }
}

function initAnalyticsEvents() {
  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[href]");
    if (!link) return;

    if (document.body.classList.contains("home-page") && link.closest(".pocket-tabs, .home-quick-links, .pocket-tool-list, .home-state-preview-actions, .home-bottom-nav, .home-tool-roles, .home-start, .home-popular, .state-card-actions")) {
      const target = analyticsPathFromHref(link.getAttribute("href"));
      trackToolEvent("home_tool_click", {
        section: closestAnalyticsSection(link),
        target,
        link_text: link.textContent,
      });
      if (target.startsWith("/road-signs-practice-test.html") || ["/new-york-dmv-road-signs-practice.html", "/sat-august-22-2026-planning.html"].includes(target)) {
        const priorityPath = target.includes("road-signs-practice-test")
          ? "road_signs_picture_test"
          : target.includes("new-york")
            ? "new_york_road_signs"
            : "august_sat_2026";
        trackToolEvent("home_priority_path_click", {
          path: priorityPath,
          section: closestAnalyticsSection(link),
          target,
        });
      }
    }

    if (link.matches("[data-resource-download]")) {
      trackToolEvent("resource_download", {
        resource: link.dataset.resourceDownload,
        target: analyticsPathFromHref(link.getAttribute("href")),
      });
    }

    if (link.matches("[data-dmv-state-link]")) {
      trackToolEvent("dmv_state_path_click", {
        state: link.dataset.dmvState,
        path: link.dataset.dmvPath,
        target: analyticsPathFromHref(link.getAttribute("href")),
      });
    }

    if (isOfficialSourceLink(link)) {
      trackToolEvent("official_source_click", {
        target: analyticsPathFromHref(link.href),
        link_text: link.textContent,
        section: closestAnalyticsSection(link),
      });
    }
  });
}

function initPrintableResources() {
  if (typeof window.print !== "function") return;
  document.querySelectorAll("[data-print-page]").forEach((button) => {
    button.addEventListener("click", () => {
      trackToolEvent("resource_print", {
        resource: "dmv_road_signs_cheat_sheet",
      });
      window.print();
    });
    button.hidden = false;
  });
}

function initCountdowns() {
  document.querySelectorAll("[data-countdown]").forEach((box) => {
    const target = new Date(box.dataset.countdown).getTime();
    const value = box.querySelector("[data-countdown-value]");
    if (!value || Number.isNaN(target)) return;

    const render = () => {
      const diff = target - Date.now();
      if (diff <= 0) {
        value.textContent = "Available now";
        return;
      }
      const days = Math.floor(diff / 86400000);
      const hours = Math.floor((diff % 86400000) / 3600000);
      value.textContent = `${days} days ${hours} hours`;
    };

    render();
    window.setInterval(render, 60000);
  });
}

function shuffleChoiceButtons(group) {
  if (!group) return;
  const choices = Array.from(group.children);
  for (let index = choices.length - 1; index > 0; index -= 1) {
    const swap = Math.floor(Math.random() * (index + 1));
    [choices[index], choices[swap]] = [choices[swap], choices[index]];
  }
  group.append(...choices);
}

const MISSED_SIGN_CARDS_KEY = "tdt-missed-sign-cards";
const DMV_PERMIT_PROCESS_TOPICS = new Set(["Exam readiness", "Florida licensing", "MVC process", "Learner license rules"]);
const PICTURE_PRACTICE_PAGE = "road-signs-practice-test.html";
const PICTURE_REVIEW_MODE = "road-signs-core";
const PICTURE_REVIEW_LESSONS = [
  { page: "dmv-road-signs-cheat-sheet.html", anchor: "advance-control",
    images: ["stop-ahead", "signal-ahead"], label: "Compare advance warnings and STOP" },
  { page: "dmv-road-signs-cheat-sheet.html", anchor: "traction-check",
    images: ["slippery"], label: "Compare skid marks and bends" },
  { page: "road-sign-shapes-and-colors-finder.html", anchor: "divided-highway-check",
    images: ["divided-highway"], label: "Compare median signs" },
  { page: "dmv-road-signs-cheat-sheet.html", anchor: "curve-warning-check",
    images: ["curve", "winding-road"], label: "Compare curve warnings" },
  { page: "road-sign-shapes-and-colors-finder.html", anchor: "railroad-crossing-check",
    images: ["railroad"], label: "Compare railroad warnings" },
  { page: "road-sign-shapes-and-colors-finder.html", anchor: "crossing-shape-check",
    images: ["school-crossing", "pedestrian-crossing"], label: "Compare school and pedestrian signs" },
  { page: "road-sign-shapes-and-colors-finder.html", anchor: "intersection-warning-check",
    images: ["crossroad", "side-road", "t-intersection"], label: "Compare intersection warnings" },
];
const quizMistakesKey = (pathname, mode) => `tdt-mistakes:${pathname}:${mode}`;

function initQuizzes() {
  const siteHeader = document.querySelector(".site-header");
  document.querySelectorAll("[data-quiz]").forEach((quiz) => {
    const questions = Array.from(quiz.querySelectorAll(".question"));
    const score = quiz.querySelector(".quiz-score");
    const result = quiz.querySelector("[data-quiz-result]");
    const next = quiz.querySelector("[data-quiz-next]");
    const meter = quiz.querySelector("[data-quiz-meter]");
    const breakdown = quiz.querySelector("[data-quiz-breakdown]");
    const position = quiz.querySelector("[data-quiz-position]");
    const answeredLabel = quiz.querySelector("[data-quiz-answered]");
    const correctLabels = Array.from(quiz.querySelectorAll("[data-quiz-correct]"));
    const missedLabels = Array.from(quiz.querySelectorAll("[data-quiz-missed]"));
    const leftLabels = Array.from(quiz.querySelectorAll("[data-quiz-left]"));
    const mistakesBox = quiz.querySelector("[data-quiz-mistakes]");
    const clearMistakesButton = quiz.querySelector("[data-quiz-clear-mistakes]");
    const prevButton = quiz.querySelector("[data-quiz-prev]");
    const forwardButton = quiz.querySelector("[data-quiz-forward]");
    const resetButton = quiz.querySelector("[data-quiz-reset]");
    const filterSelect = quiz.querySelector("[data-quiz-filter]");
    const shuffleButton = quiz.querySelector("[data-quiz-shuffle]");
    const reviewMistakesButton = quiz.querySelector("[data-quiz-review-mistakes]");
    const timerButton = quiz.querySelector("[data-quiz-timer]");
    const timerLabel = quiz.querySelector("[data-quiz-timer-label]");
    const timerAnnouncement = quiz.querySelector("[data-quiz-timer-announcement]");
    const jumpList = quiz.querySelector("[data-quiz-jump-list]");
    const nextPlanTitle = quiz.querySelector("[data-quiz-next-title]");
    const nextPlanCopy = quiz.querySelector("[data-quiz-next-copy]");
    const nextPlanAction = quiz.querySelector("[data-quiz-next-action]");
    const missedCardsAction = quiz.querySelector("[data-quiz-missed-cards]");
    const masteryDue = quiz.querySelector("[data-quiz-mastery-due]");
    const masteryLearning = quiz.querySelector("[data-quiz-mastery-learning]");
    const masteryReliable = quiz.querySelector("[data-quiz-mastery-reliable]");
    const passScore = Number(quiz.dataset.passScore) || questions.length;
    const quizLabel = quiz.dataset.quizLabel || "practice round";
    const isDmvQuiz = quiz.dataset.domain === "dmv";
    const shuffleChoices = () => questions.forEach(question => shuffleChoiceButtons(question.querySelector(".choices")));
    if (isDmvQuiz) shuffleChoices();
    const sheetFocuses = new Map(
      questions.filter((question) => question.dataset.sheetFocus)
        .map((question) => [question.dataset.sheetFocus, question.dataset.sheetLabel]),
    );
    const answered = new Set();
    const correctAnswers = new Set();
    const wrongAnswers = new Set();
    const pickedAnswers = new Map();
    const storageKey = quizMistakesKey(window.location.pathname, quiz.dataset.modeId || quizLabel);
    const signRound = /^(road|regulatory)-signs-(starter|core)$/.test(quiz.dataset.modeId);
    let draftSignature;
    let savedMistakes = [];
    let mistakeStorageAvailable = true;
    let activeSequence = questions.map((_, index) => index);
    let fullSequence = activeSequence;
    let activePosition = 0;
    let toolMessage = "";
    const timerLength = 10 * 60 * 1000;
    let timerId = 0;
    const untimedClock = () => ({ state: "idle", remaining: timerLength, deadline: 0, indexes: [] });
    let roundClock = untimedClock();
    let quizStartedTracked = false;
    let quizHalfwayTracked = false;
    let quizCompletedTracked = false;
    let savedRound = null;
    let ownedDraftSnapshot = "";
    let ownedDraftKey = RECENT_PRACTICE_KEY;
    let keepFullProgress = false;
    let tenQuestionsTracked = false;
    let nextRoundFocus = "";
    let missedCardIds = [];
    let activePracticeFocus = "all";
    let suspendedRound = null;
    const independentDmvRound = (focus) => isDmvQuiz && INDEPENDENT_DMV_FOCUSES.includes(focus);

    const escapeHtml = (value) =>
      String(value).replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;",
      })[char]);

    const questionPrompt = (question) =>
      question.dataset.prompt || question.querySelector("h3")?.textContent || "Practice question";

    const questionSign = (question) => question.querySelector(".question-visual .sign-art");
    const signIdentifiers = (question) => {
      const sign = questionSign(question);
      if (!sign) return [];
      const label = sign.getAttribute("aria-label");
      const key = sign.dataset.quizImageKey;
      // Older saves may contain either the original label or the revised reading cue.
      return key ? [`image:${key}`, label, sign.dataset.quizLegacyLabel, sign.dataset.quizPreviousCue] : [label];
    };
    const mistakeId = (question, sign = signIdentifiers(question)[0] || "") => JSON.stringify([
      questionMasteryId(question, quiz.dataset.state),
      question.dataset.category || "Review topic",
      sign,
    ]);
    const oldMistakeIds = new Map();
    const questionsByMistakeId = new Map();
    questions.forEach(question => {
      const id = mistakeId(question);
      questionsByMistakeId.set(id, question);
      for (const label of signIdentifiers(question).slice(1).filter(Boolean)) {
        const oldId = mistakeId(question, label);
        const previous = oldMistakeIds.get(oldId);
        oldMistakeIds.set(oldId, previous === undefined || previous === id ? id : null);
      }
    });

    const getActiveQuestionIndex = () => activeSequence[activePosition];

    const focusQuizContent = (target, start = target) => {
      if (!target || !start) return;
      target.tabIndex = -1;
      target.focus({ preventScroll: true });
      const headerBottom = Math.max(0, siteHeader?.getBoundingClientRect().bottom ?? 0);
      const targetRect = target.getBoundingClientRect();
      const startTop = start.getBoundingClientRect().top;
      const top = targetRect.bottom - startTop + 24 > window.innerHeight - headerBottom ? targetRect.top : startTop;
      const bottom = targetRect.bottom;
      if (top < headerBottom + 8 || bottom > window.innerHeight - 8) {
        window.scrollBy(0, top - headerBottom - 12);
      }
    };

    const focusActiveQuestion = () => {
      const question = questions[getActiveQuestionIndex()];
      focusQuizContent(question?.querySelector("h3"), question);
    };

    const pageName = window.location.pathname.split("/").pop() || "index.html";
    const mode = quiz.closest("[data-mode-panel]")?.dataset.modePanel;
    const supportsBaseline = isDmvQuiz && pageName === PICTURE_PRACTICE_PAGE && mode === PICTURE_REVIEW_MODE;
    const retiredItems = isDmvQuiz ? RETIRED_DMV_ITEMS.filter(item => item.page === pageName && item.mode === mode) : [];
    const pictureLessonFor = (question) => supportsBaseline && mistakeStorageAvailable && question
      ? PICTURE_REVIEW_LESSONS.find(lesson => lesson.images.includes(question.dataset.flashcardKey))
      : undefined;
    const pictureLessonHref = (lesson) => `${lesson.page}?${new URLSearchParams({ review_mode: mode })}#${lesson.anchor}`;

    const roundHref = (focus = "all") => {
      const params = new URLSearchParams();
      if (mode) params.set("mode", mode);
      if (focus !== "all") params.set("focus", focus);
      return `${pageName}${params.size ? `?${params}` : ""}#practice`;
    };

    const comparisonHref = (concept) => {
      const params = new URLSearchParams({ concept, return: pageName });
      if (mode) params.set("return_mode", mode);
      return `road-sign-learning-loop.html?${params}#learning-loop`;
    };

    const roundSignature = () => draftSignature ??= JSON.stringify(questions.map((question) => [
      questionPrompt(question), question.dataset.answer, question.dataset.explanation,
      question.dataset.category, question.dataset.sheetFocus,
      signIdentifiers(question)[0],
      // Drafts use authored choice IDs, not the current display order.
      ...Array.from(question.querySelectorAll("[data-choice]"))
        .sort((left, right) => Number(left.dataset.choice) - Number(right.dataset.choice))
        .map(button => button.textContent),
    ]));

    const changedRoundQuestions = (saved, version) => {
      const current = roundSignature();
      if (saved === current) return new Map();
      if (typeof saved !== "string") return null;
      try {
        const previous = JSON.parse(saved);
        const rows = JSON.parse(current);
        if (!Array.isArray(previous) || previous.length !== rows.length) return null;
        const changed = new Map();
        for (const [index, row] of previous.entries()) {
          if (!Array.isArray(row) || row.length !== rows[index].length) return null;
          // v1 drafts may lack an image clue; explanations need not match to restore answers.
          const sameSign = row[5] === rows[index][5] || (version === 1 && row[5] === null)
            || signIdentifiers(questions[index]).includes(row[5]);
          if (row.every((value, field) => field === 2 || (field === 5 ? sameSign : value === rows[index][field]))) continue;
          // Carry over only explicitly recognized retired items. Their old answers are never regraded.
          const retired = retiredItems.find(item => (sameSign || row[5] === item.legacyClue)
            && rows[index][5] === (item.replacementSign ?? null)
            && rows[index][3] === item.replacementCategory && row[4] === rows[index][4]
            && (!item.replacementPrompt || rows[index][0] === item.replacementPrompt)
            && row[0] === item.prompt && row[1] === String(item.answer) && row[3] === item.category
            && item.choices.every((choice, i) => row[i + 6] === choice));
          if (!retired) return null;
          changed.set(index, retired);
        }
        return changed;
      } catch (error) {
        return null;
      }
    };

    const showCheckedAnswer = (index, button) => {
      const question = questions[index];
      const picked = Number(button.dataset.choice);
      const isCorrect = picked === Number(question.dataset.answer);
      pickedAnswers.set(index, picked);
      answered.add(index);
      (isCorrect ? correctAnswers : wrongAnswers).add(index);
      button.classList.add(isCorrect ? "is-correct" : "is-wrong");
      question.querySelector(`[data-choice="${question.dataset.answer}"]`)?.classList.add("is-correct");
      question.querySelectorAll("[data-choice]").forEach(choice => { choice.disabled = true; });
      const feedback = question.querySelector(".feedback");
      if (feedback) feedback.textContent = `${isCorrect ? "Correct." : "Not quite."} ${question.dataset.explanation}`;
      question.querySelector("[data-quiz-source]")?.removeAttribute("hidden");
      return { isCorrect, feedback };
    };

    const masteryRecords = () => {
      if (!isDmvQuiz) return [];
      const items = readDmvMastery().items;
      return questions.map((question) => items[questionMasteryId(question, quiz.dataset.state)] || null);
    };

    const dueQuestionIndexes = () => {
      const now = Date.now();
      const due = masteryRecords()
        .map((record, index) => ({ index, record }))
        .filter(({ record }) => isDmvReviewDue(record, now));
      if (signRound && new URLSearchParams(location.search).has("planFocus")) {
        due.sort(compareDueSigns);
      }
      return due.map(({ index }) => index);
    };

    const renderMasteryStats = () => {
      if (!isDmvQuiz) return;
      const currentRecords = masteryRecords();
      const now = Date.now();
      const records = currentRecords.filter(Boolean);
      const dueCount = records.filter((record) => isDmvReviewDue(record, now)).length;
      const reliableCount = records.filter((record) => Number(record.reliableAt)).length;
      const learningCount = records.length - reliableCount;
      if (masteryDue) masteryDue.textContent = String(dueCount);
      if (masteryLearning) masteryLearning.textContent = String(learningCount);
      if (masteryReliable) masteryReliable.textContent = String(reliableCount);
      if (reviewMistakesButton) reviewMistakesButton.disabled = dueCount === 0;
    };

    const loadMistakes = () => {
      if (!mistakeStorageAvailable) return;
      let stored;
      try {
        stored = window.localStorage.getItem(storageKey);
      } catch (error) {
        mistakeStorageAvailable = false;
        return;
      }
      try {
        const parsed = stored ? JSON.parse(stored) : [];
        const entries = Array.isArray(parsed) ? parsed : [];
        const seen = new Set();
        savedMistakes = entries.filter(item => typeof item?.prompt === "string").map((item) => {
          if (typeof item.questionId === "string" && item.questionId) {
            const id = oldMistakeIds.get(item.questionId);
            return id ? { ...item, questionId: id } : item;
          }
          // Older entries know only the prompt and category; do not guess when they match more than one item.
          const matching = questions.filter(question => questionPrompt(question) === item.prompt &&
            (question.dataset.category || "Review topic") === item.category);
          return matching.length === 1 ? { ...item, questionId: mistakeId(matching[0]) } : item;
        }).filter(({ questionId }) => {
          if (!questionId) return true;
          if (seen.has(questionId)) return false;
          seen.add(questionId);
          return true;
        });
      } catch (error) {
        savedMistakes = [];
      }
      return stored;
    };

    const saveMistakes = () => {
      savedMistakes = savedMistakes.slice(0, Math.max(12, questions.length));
      if (!mistakeStorageAvailable) return;
      try {
        window.localStorage.setItem(storageKey, JSON.stringify(savedMistakes));
      } catch (error) {
        mistakeStorageAvailable = false;
      }
    };

    const renderMistakes = () => {
      if (!mistakesBox) return;
      if (!savedMistakes.length) {
        mistakesBox.innerHTML = "<span>No saved mistakes yet.</span>";
        if (clearMistakesButton) clearMistakesButton.disabled = true;
        return;
      }
      if (clearMistakesButton) clearMistakesButton.disabled = false;
      const previewCount = 5;
      const preview = savedMistakes
        .slice(0, previewCount)
        .map((item) => {
          const lesson = !item.conceptId && pictureLessonFor(questionsByMistakeId.get(item.questionId));
          const compareLink = item.conceptId
            ? `<a href="${escapeHtml(comparisonHref(item.conceptId))}">Compare this distinction</a>`
            : lesson ? `<a href="${escapeHtml(pictureLessonHref(lesson))}">${escapeHtml(lesson.label)}</a>` : "";
          return `<article><strong>${escapeHtml(item.category)}</strong><span>${escapeHtml(item.prompt)}</span>${compareLink}</article>`;
        })
        .join("");
      mistakesBox.innerHTML = preview + (savedMistakes.length > previewCount
        ? `<span>Showing ${previewCount} of ${savedMistakes.length} saved entries. Choose Saved mistakes to retry questions still in this round.</span>`
        : "");
    };

    const rememberMistake = (question) => {
      loadMistakes();
      const prompt = questionPrompt(question);
      const category = question.dataset.category || "Review topic";
      const questionId = mistakeId(question);
      savedMistakes = savedMistakes.filter((item) => item.questionId !== questionId);
      savedMistakes.unshift({ questionId, prompt, category, conceptId: question.dataset.conceptId || "", savedAt: Date.now() });
      saveMistakes();
      renderMistakes();
    };

    const resolveMistake = (question) => {
      loadMistakes();
      const questionId = mistakeId(question);
      const nextMistakes = savedMistakes.filter((item) => item.questionId !== questionId);
      if (nextMistakes.length === savedMistakes.length) return;
      savedMistakes = nextMistakes;
      saveMistakes();
      renderMistakes();
    };

    // The same question can appear in the starter and full rounds on this page.
    if (signRound) document.addEventListener("tdt:sign-correct", event => {
      const match = questionsByMistakeId.get(event.detail);
      if (match) resolveMistake(match);
    });

    const renderQuestionNavigator = () => {
      if (!jumpList) return;
      if (!activeSequence.length) {
        jumpList.innerHTML = '<span>No questions in this focus area yet.</span>';
        return;
      }

      jumpList.innerHTML = activeSequence
        .map((questionIndex, positionIndex) => {
          const statusClass = correctAnswers.has(questionIndex)
            ? " is-correct"
            : wrongAnswers.has(questionIndex)
            ? " is-wrong"
            : answered.has(questionIndex)
            ? " is-answered"
            : "";
          const activeClass = positionIndex === activePosition ? " is-active" : "";
          return `<button type="button" class="question-jump${statusClass}${activeClass}" data-quiz-jump="${positionIndex}" aria-label="Go to question ${positionIndex + 1}">${positionIndex + 1}</button>`;
        })
        .join("");

      jumpList.querySelectorAll("[data-quiz-jump]").forEach((button) => {
        button.addEventListener("click", () => {
          activePosition = Number(button.dataset.quizJump) || 0;
          renderActiveQuestion();
          focusActiveQuestion();
          saveMovedCursor();
        });
      });
    };

    const setActiveSequence = (indexes, message = "") => {
      activeSequence = indexes;
      if (indexes.length === questions.length) fullSequence = indexes;
      activePosition = 0;
      toolMessage = message;
      renderScore();
      renderActiveQuestion();
    };

    const renderActiveQuestion = () => {
      renderTimer();
      const activeQuestionIndex = getActiveQuestionIndex();
      questions.forEach((question, index) => {
        const isActive = index === activeQuestionIndex;
        question.classList.toggle("is-active", isActive);
        question.setAttribute("aria-hidden", isActive ? "false" : "true");
      });

      if (!activeSequence.length) {
        if (position) position.textContent = "No questions in this focus area";
        if (prevButton) prevButton.disabled = true;
        if (forwardButton) {
          forwardButton.disabled = true;
          forwardButton.textContent = "Choose another focus";
        }
        renderQuestionNavigator();
        return;
      }

      // Filters and shuffled retries change the visible order, never the stored ID.
      const activeQuestion = questions[activeQuestionIndex];
      const heading = activeQuestion.querySelector("h3");
      if (isDmvQuiz && heading && activeQuestion.dataset.prompt) {
        heading.textContent = `${activePosition + 1}. ${activeQuestion.dataset.prompt}`;
      }
      if (position) position.textContent = `Question ${activePosition + 1} of ${activeSequence.length}`;
      if (prevButton) prevButton.disabled = activePosition === 0;
      if (forwardButton) {
        const activeAnswered = answered.has(activeQuestionIndex);
        forwardButton.disabled = !activeAnswered;
        if (activePosition === activeSequence.length - 1) {
          forwardButton.textContent = activeAnswered ? "Review result" : "Answer to finish";
        } else {
          forwardButton.textContent = activeAnswered ? "Next question" : "Answer to continue";
        }
      }
      renderQuestionNavigator();
    };

    const renderScore = ({ restoring = false } = {}) => {
      const activeTotal = activeSequence.length;
      const answeredCount = activeSequence.filter((index) => answered.has(index)).length;
      const correctCount = activeSequence.filter((index) => correctAnswers.has(index)).length;
      const missedIndexes = activeSequence.filter((index) => wrongAnswers.has(index));
      const missedCount = missedIndexes.length;
      const leftCount = Math.max(activeTotal - answeredCount, 0);
      const percent = answeredCount ? Math.round((correctCount / answeredCount) * 100) : 0;
      const complete = activeTotal > 0 && answeredCount === activeTotal;
      if (missedCardsAction) {
        missedCardIds = complete
          ? [...new Set(missedIndexes.map(index => questions[index].dataset.flashcardKey).filter(Boolean))]
          : [];
        missedCardsAction.hidden = !missedCardIds.length;
        if (missedCardIds.length) {
          missedCardsAction.textContent = `Review ${missedCardIds.length} missed sign card${missedCardIds.length === 1 ? "" : "s"}`;
        }
      }
      const halfwayReached = activeTotal > 1 && answeredCount >= Math.ceil(activeTotal / 2);
      const focus = filterSelect?.value || "all";
      const focusedDmv = isDmvQuiz && focus !== "all";
      const baseline = supportsBaseline && focus === "baseline";
      const effectivePassScore = isDmvQuiz ? passScore : Math.min(passScore, Math.max(activeTotal - 1, 1));
      const practiceTargetMet = !focusedDmv && correctCount >= effectivePassScore;
      nextRoundFocus = complete && focusedDmv && !baseline && !missedCount
        ? suspendedRound?.focus || "all" : "";
      const resultText = !activeTotal
        ? "No questions selected"
        : complete
        ? `${correctCount} of ${activeTotal} correct · ${percent}%`
        : answeredCount
        ? `Score: ${correctCount} of ${answeredCount} answered · ${percent}% correct`
        : "Score: 0 of 0 answered";

      if (!restoring && answeredCount >= 10 && !tenQuestionsTracked) {
        tenQuestionsTracked = true;
        const milestoneParams = {
          milestone: "ten_questions_attempted",
          tool: quizLabel,
          mode: quiz.dataset.modeId || "default",
          total: activeTotal,
          answered: answeredCount,
        };
        trackToolEvent("study_value_milestone", milestoneParams);
        trackToolEvent("study_ten_questions_attempted", milestoneParams);
      }

      if (!restoring && halfwayReached && !quizHalfwayTracked) {
        quizHalfwayTracked = true;
        trackToolEvent("quiz_halfway", {
          tool: quizLabel,
          mode: quiz.dataset.modeId || "default",
          focus: filterSelect?.value || "all",
          total: activeTotal,
          answered: answeredCount,
          correct: correctCount,
          missed: missedCount,
        });
      }

      const justCompleted = !restoring && complete && !quizCompletedTracked;
      if (justCompleted) {
        quizCompletedTracked = true;
        trackToolEvent("quiz_complete", {
          tool: quizLabel,
          mode: quiz.dataset.modeId || "default",
          focus: filterSelect?.value || "all",
          total: activeTotal,
          answered: answeredCount,
          correct: correctCount,
          missed: missedCount,
          passed: practiceTargetMet,
        });
      }

      if (score) score.textContent = resultText;
      if (result) result.textContent = resultText;
      if (meter) meter.style.width = `${activeTotal ? Math.round((answeredCount / activeTotal) * 100) : 0}%`;
      if (answeredLabel) answeredLabel.textContent = activeTotal ? `${answeredCount} of ${activeTotal} answered` : "0 answered";
      correctLabels.forEach((label) => {
        label.textContent = String(correctCount);
      });
      missedLabels.forEach((label) => {
        label.textContent = String(missedCount);
      });
      leftLabels.forEach((label) => {
        label.textContent = String(leftCount);
      });
      quiz.classList.toggle("is-complete", complete);

      const missedCategories = new Map();
      missedIndexes.forEach((index) => {
        const category = questions[index].dataset.category || "Review topic";
        missedCategories.set(category, (missedCategories.get(category) || 0) + 1);
      });
      const missed = [...missedCategories]
        .sort((a, b) => b[1] - a[1])
        .map(([category]) => category)
        .slice(0, 3);

      if (!restoring && isDmvQuiz && complete && (!savedRound || (!focusedDmv && !savedRound.fullRound))) {
        // Keep one local record if a learner expands a finished focus set to the full round.
        const id = savedRound?.id || createLocalPracticeId();
        savedRound = { id, fullRound: !focusedDmv };
        recordDmvSession({
          roundId: id,
          label: focusedDmv ? `${quizLabel} (${filterSelect.selectedOptions[0].textContent})` : quizLabel,
          href: roundHref(focus),
          total: activeTotal,
          correct: correctCount,
          missed: missedCount,
          weak: missed,
          state: quiz.dataset.state,
          mode: quiz.dataset.modeId,
          fullRound: !focusedDmv,
          practiceTargetMet,
        });
      }

      if (breakdown) {
        if (!answeredCount) {
          breakdown.innerHTML = '<span class="breakdown-note">Weak areas will appear here after missed answers.</span>';
        } else if (!missed.length) {
          breakdown.innerHTML = '<span class="breakdown-chip is-clear">No missed categories yet</span>';
        } else {
          breakdown.innerHTML = missed
            .map((category) => `<span class="breakdown-chip">${escapeHtml(category)}</span>`)
            .join("");
        }
      }

      if (!next) return;
      if (toolMessage) {
        next.textContent = toolMessage;
      } else if (!activeTotal) {
        next.textContent = "Choose all categories or answer questions first, then review saved mistakes.";
      } else if (!answeredCount) {
        next.textContent = `Answer ${quizLabel} questions first, then review weak areas.`;
      } else if (complete && focusedDmv) {
        next.textContent = missedCount
          ? `Focused review: revisit ${missed.join(", ")}. This is not a full-round score.`
          : "Focused review: no misses in this set. Try all questions before judging your overall readiness.";
      } else if (complete && isDmvQuiz) {
        next.textContent = practiceTargetMet
          ? `Practice target met: ${passScore} of ${activeTotal} required for this round. This is not an official exam result.`
          : `Practice target: ${passScore} of ${activeTotal} for this round. Review ${missed.join(", ") || "the questions you missed"} before trying again.`;
      } else if (complete && practiceTargetMet) {
        next.textContent = `Practice pass for this mode. Review explanations, then confirm rules in the official manual.`;
      } else if (complete && correctCount >= Math.max(effectivePassScore - 3, 1)) {
        next.textContent = missed.length
          ? `Close result. Review next: ${missed.join(", ")}.`
          : "Close result. Reread explanations once before test day.";
      } else if (complete) {
        next.textContent = missed.length
          ? `Use this as a diagnostic. Review these categories first: ${missed.join(", ")}.`
          : "Use this as a diagnostic, then retake after reading the manual.";
      } else if (missed.length) {
        next.textContent = `Keep going. Saved mistakes now point to: ${missed.join(", ")}.`;
      } else {
        next.textContent = "So far, no weak area. Keep going.";
      }

      if (nextPlanTitle && nextPlanCopy && nextPlanAction && isDmvQuiz) {
        const state = normalizeDmvState(quiz.dataset.state || routeState || readDmvJourney().state);
        const missedQuestions = missedIndexes.map(index => questions[index]);
        const imageMisses = missedQuestions.filter(questionSign);
        if (suspendedRound && (!complete || nextRoundFocus)) {
          nextRoundFocus = suspendedRound.focus;
          nextPlanTitle.textContent = "Original round on hold";
          nextPlanCopy.textContent = "Your original answers and score are unchanged.";
          nextPlanAction.href = roundHref(nextRoundFocus);
          nextPlanAction.textContent = "Return to original round";
        } else if (baseline && (!activeTotal || (complete && !missedCount))) {
          nextPlanTitle.textContent = "Continue your study path";
          nextPlanCopy.textContent = "Use your baseline to choose your next practice step.";
          nextPlanAction.href = "dmv-practice.html#dmv-journey-title";
          nextPlanAction.textContent = "Open your study path";
        } else if (!complete) {
          nextPlanTitle.textContent = answeredCount ? "Finish the current evidence" : "Create a real baseline";
          nextPlanCopy.textContent = answeredCount
            ? `${leftCount} questions remain. Finish before switching tools so the weak-area result is reliable.`
            : "Answer this round before choosing another tool. The next action will use your real misses.";
          nextPlanAction.href = "#practice";
          nextPlanAction.textContent = answeredCount ? "Continue this round" : "Start this round";
        } else if (imageMisses.length) {
          const allVisual = imageMisses.length === missedCount;
          const concept = imageMisses[0].dataset.conceptId;
          const lesson = allVisual && pictureLessonFor(imageMisses[0]);
          if (allVisual && concept && imageMisses.every(question => question.dataset.conceptId === concept)) {
            nextPlanTitle.textContent = "Compare the sign distinction you missed";
            nextPlanCopy.textContent = "Work through the sign comparison and its action questions, then come back to retry the saved mistakes from this round.";
            nextPlanAction.href = comparisonHref(concept);
            nextPlanAction.textContent = "Open targeted comparison";
          } else if (lesson && imageMisses.every(question => !question.dataset.conceptId && pictureLessonFor(question) === lesson)) {
            nextPlanTitle.textContent = "Study the warning you missed";
            nextPlanCopy.textContent = "Compare the pictures and their driver actions, then retry your saved questions from this round.";
            nextPlanAction.href = pictureLessonHref(lesson);
            nextPlanAction.textContent = lesson.label;
          } else {
            nextRoundFocus = "saved";
            nextPlanTitle.textContent = allVisual ? "Retry the signs you missed" : "Review both sign and rule mistakes";
            nextPlanCopy.textContent = allVisual
              ? "Re-answer the saved picture questions in this round. Before choosing, name the clue you see and what it tells you to do."
              : "Retry the saved questions in this mode. Use the explanations to separate sign recognition from driving rules.";
            nextPlanAction.href = roundHref("saved");
            nextPlanAction.textContent = "Retry saved questions";
          }
        } else if (state && missedCount && document.getElementById("official-details") &&
          missedQuestions.every((question) => DMV_PERMIT_PROCESS_TOPICS.has(question.dataset.category))) {
          nextPlanTitle.textContent = "Review the official test and permit requirements";
          nextPlanCopy.textContent = "These misses were about the test or permit process, not driving decisions. Check the state guidance before planning your visit.";
          nextPlanAction.href = "#official-details";
          nextPlanAction.textContent = "Read the state test details";
        } else if (missedCount) {
          nextPlanTitle.textContent = `Repair ${missed[0] || "the weak rule area"}`;
          nextPlanCopy.textContent = "Turn the missed category into a short state-aware plan before taking another full round.";
          nextPlanAction.href = `dmv-permit-test-study-plan.html?${new URLSearchParams(state ? { state, focus: "rules" } : { focus: "rules" })}#study-plan`;
          nextPlanAction.textContent = "Build a focused plan";
        } else if (nextRoundFocus) {
          nextPlanTitle.textContent = "Practice all questions";
          nextPlanCopy.textContent = "A clean focus set is useful, but it does not cover all of the topics in this practice round.";
          nextPlanAction.href = roundHref(nextRoundFocus);
          nextPlanAction.textContent = "Start full practice round";
        } else if (pageName === "new-york-dmv-road-signs-practice.html" &&
          ["ny-four-sign-checkpoint", "ny-four-sign-retest"].includes(mode)) {
          const firstCheck = mode === "ny-four-sign-checkpoint";
          nextPlanTitle.textContent = firstCheck ? "Check a different set of signs" : "Check the rest of the New York chart";
          nextPlanCopy.textContent = firstCheck
            ? "Try four different pictures on your next study session. Repeating these same four only checks recall of this set."
            : "Two short sign checks still cover only part of the chart. Review the full sign set before mixed permit practice.";
          nextPlanAction.href = `${pageName}?mode=${firstCheck ? "ny-four-sign-retest" : "signs"}#practice`;
          nextPlanAction.textContent = firstCheck ? "Try four different signs" : "Continue to all 25 signs";
        } else if (state) {
          nextPlanTitle.textContent = "Move from score to test-day readiness";
          nextPlanCopy.textContent = "A clean round is useful evidence. Now confirm official rules, documents, and visit logistics for your state.";
          nextPlanAction.href = `dmv-test-day-checklist.html?state=${encodeURIComponent(state)}#dmv-checklist`;
          nextPlanAction.textContent = "Open state checklist";
        } else {
          nextPlanTitle.textContent = "Apply the result to your state";
          nextPlanCopy.textContent = "Choose a state path for official-source context, state questions, and final checklist planning.";
          nextPlanAction.href = "dmv-practice.html#state-paths";
          nextPlanAction.textContent = "Choose your state";
        }
      } else if (nextPlanTitle && nextPlanCopy && nextPlanAction) {
        if (!complete) {
          nextPlanTitle.textContent = answeredCount ? "Finish this round" : "Create a baseline";
          nextPlanCopy.textContent = answeredCount
            ? `${leftCount} questions remain before the result is useful.`
            : "Complete the current round before choosing another study block.";
          nextPlanAction.href = "#practice";
          nextPlanAction.textContent = answeredCount ? "Continue this round" : "Start this round";
        } else if (missedCount) {
          nextPlanTitle.textContent = `Review ${missed[0] || "missed questions"}`;
          nextPlanCopy.textContent = "Use the saved-mistake filter and reread the explanation before adding new practice.";
          nextPlanAction.href = "#practice";
          nextPlanAction.textContent = "Review this result";
        } else {
          nextPlanTitle.textContent = "Protect the clean result";
          nextPlanCopy.textContent = "Use a later timed round to confirm the score instead of repeating immediately.";
          nextPlanAction.href = "#practice";
          nextPlanAction.textContent = "Plan another round";
        }
      }
    };

    const saveRecentPractice = (keyOverride) => {
      try {
        const selectedFocus = filterSelect?.value || "all";
        const defaultKey = recentPracticeStorageKey(independentDmvRound(selectedFocus) ? selectedFocus : "");
        const ownsLegacyDraft = defaultKey !== RECENT_PRACTICE_KEY && ownedDraftKey === RECENT_PRACTICE_KEY &&
          ownedDraftSnapshot && ownedDraftSnapshot === JSON.stringify(readRecentPractice());
        const storeKey = keyOverride || (ownsLegacyDraft ? RECENT_PRACTICE_KEY : defaultKey);
        const visiblePicks = activeSequence.filter(index => pickedAnswers.has(index));
        // A category view must not replace a full-round draft or drop answers in other categories.
        if (isDmvQuiz && pickedAnswers.size && (selectedFocus === "all" || visiblePicks.length < pickedAnswers.size)) {
          keepFullProgress = true;
        }
        const focus = keepFullProgress ? "all" : selectedFocus;
        const sequence = focus === selectedFocus ? activeSequence : fullSequence;
        const activeTotal = sequence.length;
        const picks = sequence.filter(index => pickedAnswers.has(index)).map(index => [index, pickedAnswers.get(index)]);
        const answeredCount = picks.length;
        const correctCount = sequence.filter((index) => correctAnswers.has(index)).length;
        const missedCount = sequence.filter((index) => wrongAnswers.has(index)).length;
        const label = focus === "all" ? quizLabel : `${quizLabel} · ${filterSelect.selectedOptions[0].textContent}`;
        const draft = isDmvQuiz && answeredCount > 0 && answeredCount < activeTotal ? {
          version: 2,
          revision: createLocalPracticeId(),
          scope: roundHref(),
          signature: roundSignature(),
          sequence,
          position: Math.max(0, sequence.indexOf(getActiveQuestionIndex())),
          picks,
          halfway: quizHalfwayTracked,
          ten: tenQuestionsTracked,
          completed: quizCompletedTracked,
          focusedRoundId: savedRound?.fullRound === false ? savedRound.id : undefined,
        } : undefined;

        const snapshot = JSON.stringify({
          label,
          href: roundHref(focus),
          state: quiz.dataset.state || routeState,
          answered: answeredCount,
          total: activeTotal,
          correct: correctCount,
          missed: missedCount,
          draft,
          updatedAt: Date.now(),
        });
        window.localStorage.setItem(storeKey, snapshot);
        ownedDraftSnapshot = draft ? snapshot : "";
        ownedDraftKey = storeKey;
      } catch (error) {
        // Practice still works when browser storage is blocked.
      }
    };

    const saveMovedCursor = () => {
      if (isDmvQuiz && activeSequence.some(index => pickedAnswers.has(index))) saveRecentPractice();
    };

    const restoreRecentPractice = () => {
      if (!isDmvQuiz) return;
      const requested = new URLSearchParams(window.location.search);
      const mode = quiz.closest("[data-mode-panel]")?.dataset.modePanel || null;
      if (requested.get("resume") !== "1" || requested.get("mode") !== mode) return;
      const focus = filterSelect?.value || "all";
      const stored = readUnfinishedPractice(roundHref(focus), recentPracticeStorageKey(focus));
      const draft = stored?.progress.draft;
      const changed = [1, 2].includes(draft?.version) && draft.scope === roundHref()
        ? changedRoundQuestions(draft.signature, draft.version) : null;
      if (changed && Array.isArray(draft.sequence) && Array.isArray(draft.picks)) {
        const sequence = new Set(draft.sequence);
        const picks = new Map();
        if (sequence.size === draft.sequence.length && draft.picks.length > 0 && draft.picks.length < sequence.size &&
            Number.isInteger(draft.position) && draft.position >= 0 && draft.position < sequence.size &&
            draft.sequence.every(index => Number.isInteger(index) && questions[index])) {
          for (const pick of draft.picks) {
            if (!Array.isArray(pick)) break;
            const [index, value] = pick;
            if (!sequence.has(index) || !Number.isInteger(value) || picks.has(index)) break;
            const button = questions[index].querySelector(`[data-choice="${value}"]`);
            if (!button) break;
            picks.set(index, button);
          }
          if (picks.size === draft.picks.length) {
            const recheck = draft.sequence.map(index => changed.get(index)).filter(Boolean);
            changed.forEach((_, index) => picks.delete(index));
            // A retired item does not put its replacement into an existing due or missed-only set.
            const restoredSequence = ["due", "saved"].includes(focus)
              ? draft.sequence.filter(index => !changed.has(index)) : draft.sequence;
            if (restoredSequence.length && picks.size < restoredSequence.length) {
              ownedDraftSnapshot = JSON.stringify(stored.progress);
              ownedDraftKey = stored.key;
              activeSequence = restoredSequence;
              if (activeSequence.length === questions.length) fullSequence = activeSequence;
              const restoredPosition = activeSequence.indexOf(draft.sequence[draft.position]);
              activePosition = restoredPosition < 0 ? activeSequence.findIndex(index => !picks.has(index)) : restoredPosition;
              keepFullProgress = focus === "all";
              // Restore the saved display without replaying answered-question side effects.
              picks.forEach((button, index) => showCheckedAnswer(index, button));
              quizStartedTracked = true;
              quizHalfwayTracked = draft.halfway === true || picks.size >= Math.ceil(activeSequence.length / 2);
              tenQuestionsTracked = draft.ten === true || picks.size >= 10;
              quizCompletedTracked = draft.completed === true;
              if (typeof draft.focusedRoundId === "string" && /^[a-f0-9]{32}$/.test(draft.focusedRoundId)) {
                savedRound = { id: draft.focusedRoundId, fullRound: false };
              }
              toolMessage = "Unfinished round restored from this browser.";
              if (recheck.length) {
                const label = recheck[0].name || "YIELD";
                if (["due", "saved"].includes(focus)) {
                  toolMessage = recheck.length === 1
                    ? `Unfinished review restored. The retired ${label} item was left out.`
                    : `Unfinished review restored. ${recheck.length} retired questions were left out.`;
                } else {
                  toolMessage = recheck.length === 1
                    ? `Unfinished round restored. The updated ${label} question needs a fresh answer.`
                    : `Unfinished round restored. ${recheck.length} updated questions need fresh answers.`;
                }
              }
              renderScore({ restoring: true });
              renderActiveQuestion();
              return;
            }
          }
        }
      }
      toolMessage = "This saved round is no longer available. You can start a fresh round here.";
      renderScore();
    };

    const resetQuiz = () => {
      answered.clear();
      correctAnswers.clear();
      wrongAnswers.clear();
      pickedAnswers.clear();
      activePosition = 0;
      toolMessage = "";
      quizStartedTracked = false;
      quizHalfwayTracked = false;
      quizCompletedTracked = false;
      savedRound = null;
      ownedDraftSnapshot = "";
      keepFullProgress = false;
      tenQuestionsTracked = false;
      questions.forEach((question) => {
        question.querySelectorAll("button").forEach((button) => {
          button.disabled = false;
          button.classList.remove("is-correct", "is-wrong");
        });
        const feedback = question.querySelector(".feedback");
        if (feedback) feedback.textContent = "";
        question.querySelector(".sign-review-links")?.remove();
        question.querySelector("[data-quiz-source]")?.setAttribute("hidden", "");
      });
      showRoundTimer();
      renderScore();
      renderActiveQuestion();
    };

    const allQuestionIndexes = () => questions.map((_, index) => index);

    const populateFilterOptions = () => {
      if (!filterSelect) return;
      const categories = [...new Set(questions.map((question) => question.dataset.category || "Permit basics"))].sort();
      filterSelect.replaceChildren();
      [
        ["all", "All categories"],
        ...(supportsBaseline ? [["baseline", "Finish baseline with new questions"]] : []),
        ...(isDmvQuiz ? [["due", "Review due"]] : []),
        ["saved", "Saved mistakes"],
        ...Array.from(sheetFocuses, ([value, label]) => [value, `Study sheet: ${label}`]),
        ...categories.map((category) => [category, category]),
      ].forEach(([value, label]) => {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = label;
        filterSelect.append(option);
      });
    };

    const ordinaryIndexes = (value) => value === "all"
      ? allQuestionIndexes()
      : sheetFocuses.has(value)
      ? allQuestionIndexes().filter((index) => questions[index].dataset.sheetFocus === value)
      : allQuestionIndexes().filter((index) => (questions[index].dataset.category || "Permit basics") === value);

    const applyFocusFilter = (value) => {
      toolMessage = "";
      const previous = activePracticeFocus;
      const wasIndependent = independentDmvRound(previous);
      const isIndependent = independentDmvRound(value);
      activePracticeFocus = value;
      if (isIndependent && !wasIndependent && (pickedAnswers.size || roundClock.state !== "idle") &&
          pickedAnswers.size < questions.length) {
        const clock = readRoundTimer();
        suspendedRound = {
          focus: previous, activeSequence, fullSequence, activePosition, picks: [...pickedAnswers], clock,
          savedRound, ownedDraftSnapshot, ownedDraftKey, keepFullProgress, quizStartedTracked, quizHalfwayTracked,
          quizCompletedTracked, tenQuestionsTracked,
        };
      }
      if (wasIndependent && !isIndependent) {
        resetQuiz();
        const round = suspendedRound;
        suspendedRound = null;
        showRoundTimer(round?.clock);
        if (round) {
          fullSequence = round.fullSequence;
          activeSequence = value === round.focus ? round.activeSequence
            : value === "all" ? fullSequence : ordinaryIndexes(value);
          activePosition = Math.max(0, activeSequence.indexOf(round.activeSequence[round.activePosition]));
          savedRound = round.savedRound;
          ownedDraftSnapshot = round.ownedDraftSnapshot;
          ownedDraftKey = round.ownedDraftKey;
          keepFullProgress = round.keepFullProgress;
          quizStartedTracked = round.quizStartedTracked;
          quizHalfwayTracked = round.quizHalfwayTracked;
          quizCompletedTracked = round.quizCompletedTracked;
          tenQuestionsTracked = round.tenQuestionsTracked;
          round.picks.forEach(([index, choice]) => {
            showCheckedAnswer(index, questions[index].querySelector(`[data-choice="${choice}"]`));
          });
          toolMessage = "Original round restored.";
          renderScore({ restoring: true });
          renderActiveQuestion();
          return true;
        }
      }
      if (value === "baseline" && supportsBaseline) {
        const mastery = readDmvMastery();
        const state = readDmvJourney().state;
        const remaining = Math.max(DMV_BASELINE_SIZE - getDmvMasterySummary(state, mastery).attempted, 0);
        const seen = new Set();
        const newIndexes = allQuestionIndexes().filter((index) => {
          const question = questions[index];
          const generalId = questionMasteryId(question);
          if (seen.has(generalId) || mastery.items[generalId] ||
              (state && mastery.items[questionMasteryId(question, state)])) return false;
          seen.add(generalId);
          return true;
        }).slice(0, remaining);
        resetQuiz();
        setActiveSequence(newIndexes, newIndexes.length
          ? "Only questions you have not answered in this study path are included."
          : "Your baseline is already complete. Open your study path or choose All categories.");
        return;
      }
      if (value === "due" && isDmvQuiz) {
        const dueIndexes = dueQuestionIndexes();
        resetQuiz();
        setActiveSequence(
          dueIndexes,
          dueIndexes.length
            ? "Due questions loaded, including any scheduled weekly checks."
            : "No questions are due in this mode. Continue with a focused round or return when the next review opens."
        );
        return;
      }
      if (value === "saved") {
        const ids = new Set(savedMistakes.map(item => item.questionId));
        const savedIndexes = allQuestionIndexes().filter(index => ids.has(mistakeId(questions[index])));
        if (signRound && new URLSearchParams(location.search).has("planFocus")) {
          const records = masteryRecords();
          savedIndexes.sort((a, b) => (records[b]?.misses || 1) - (records[a]?.misses || 1));
        }
        resetQuiz();
        setActiveSequence(
          savedIndexes,
          savedIndexes.length
            ? "Saved mistakes loaded. Answer a question correctly to remove it from your saved list."
            : "No saved mistakes for this mode yet. Answer questions first or switch back to all categories."
        );
        return;
      }
      setActiveSequence(ordinaryIndexes(value));
    };

    const applyInitialFocus = () => {
      if (!filterSelect) return;
      let initialFocus = "";
      try {
        initialFocus = (new URLSearchParams(window.location.search).get("focus") || "").trim();
      } catch (error) {
        initialFocus = "";
      }
      if (!initialFocus) return;
      initialFocus = currentDmvQuizFocus(initialFocus);
      const match = Array.from(filterSelect.options).find(
        (option) => option.value.toLowerCase() === initialFocus.toLowerCase()
      );
      if (!match) return;
      filterSelect.value = match.value;
      applyFocusFilter(match.value);
    };

    const shuffleActiveSequence = () => {
      const shuffled = [...activeSequence];
      for (let index = shuffled.length - 1; index > 0; index -= 1) {
        const swapIndex = Math.floor(Math.random() * (index + 1));
        [shuffled[index], shuffled[swapIndex]] = [shuffled[swapIndex], shuffled[index]];
      }
      setActiveSequence(shuffled, shuffled.length ? "Question order shuffled for this focus area." : "");
      saveMovedCursor();
    };

    const formatTimer = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
    const timerTimeUp = "Time is up. You can keep practicing.";
    const timedSetResult = () => roundClock.remaining
      ? `Timed set complete. ${formatTimer(Math.floor((timerLength - roundClock.remaining) / 1000))} of active time.`
      : "Timed set complete. The timer ran out.";

    const renderTimer = () => {
      if (!timerButton || !timerLabel) return;
      const { state, remaining } = roundClock;
      const isTracking = state === "running" || state === "paused";
      const time = formatTimer(Math.ceil(remaining / 1000));
      const unavailable = !isTracking && !activeSequence.some(index => !answered.has(index));
      const buttonLabel = unavailable ? state === "finished" ? "Timer complete" : "Timer unavailable"
        : state === "running" ? "Pause timer"
        : state === "paused" ? "Resume timer" : state === "expired" ? "Restart timer" : "Start 10-min timer";
      const status = state === "finished" ? timedSetResult()
        : state === "expired" ? timerTimeUp
        : state === "running" ? `${time} left in this round`
        : state === "paused" ? `Paused at ${time}` : "Untimed practice";
      timerButton.disabled = unavailable;
      if (timerButton.textContent !== buttonLabel) timerButton.textContent = buttonLabel;
      if (timerLabel.textContent !== status) timerLabel.textContent = status;
    };

    const announceTimer = (message) => {
      if (timerAnnouncement) timerAnnouncement.textContent = message;
    };

    const stopTimer = () => {
      window.clearInterval(timerId);
      timerId = 0;
    };

    const remainingTimerTime = () => roundClock.state === "running"
      ? Math.max(roundClock.deadline - Date.now(), 0) : roundClock.remaining;

    const readRoundTimer = () => {
      const remaining = remainingTimerTime();
      const state = roundClock.state === "running" ? remaining > 0 ? "paused" : "expired" : roundClock.state;
      return { ...roundClock, remaining, state, deadline: 0 };
    };

    const showRoundTimer = (clock = untimedClock()) => {
      if (!timerButton) return;
      stopTimer();
      roundClock = clock;
      renderTimer();
      announceTimer("");
    };

    const tickTimer = () => {
      roundClock.remaining = remainingTimerTime();
      if (!roundClock.remaining) {
        stopTimer();
        roundClock.state = "expired";
        announceTimer(timerTimeUp);
      }
      renderTimer();
    };

    const finishTimedSet = (index) => {
      // Changing a category is a view change, not an answer in the set the learner timed.
      if (roundClock.state === "finished" || !roundClock.indexes.includes(index) ||
          !roundClock.indexes.every(questionIndex => answered.has(questionIndex))) return;
      roundClock.remaining = remainingTimerTime();
      roundClock.state = "finished";
      stopTimer();
      renderTimer();
      announceTimer(timedSetResult());
    };

    const toggleTimer = () => {
      if (!timerButton || timerButton.disabled) return;
      if (roundClock.state === "running") {
        roundClock = readRoundTimer();
        stopTimer();
        renderTimer();
        announceTimer(roundClock.state === "expired" ? timerTimeUp : "Timer paused.");
        return;
      }
      const resuming = roundClock.state === "paused";
      if (!resuming) {
        const indexes = activeSequence.filter(index => !answered.has(index));
        if (!indexes.length) return;
        roundClock = { ...untimedClock(), indexes };
      }
      roundClock.state = "running";
      roundClock.deadline = Date.now() + roundClock.remaining;
      timerId = window.setInterval(tickTimer, 1000);
      renderTimer();
      announceTimer(resuming ? "Timer resumed." : "10-minute timer started.");
    };

    if (questions.length) {
      quiz.classList.add("is-enhanced");
      renderActiveQuestion();
    }
    renderScore();

    if (prevButton) {
      prevButton.addEventListener("click", () => {
        activePosition = Math.max(0, activePosition - 1);
        renderActiveQuestion();
        focusActiveQuestion();
        saveMovedCursor();
      });
    }

    if (forwardButton) {
      forwardButton.addEventListener("click", () => {
        if (activePosition < activeSequence.length - 1) {
          activePosition += 1;
          renderActiveQuestion();
          focusActiveQuestion();
          saveMovedCursor();
          return;
        }
        focusQuizContent(result);
      });
    }

    if (resetButton) {
      resetButton.addEventListener("click", () => {
        const draftToDiscard = ownedDraftSnapshot;
        const draftKey = ownedDraftKey;
        if (isDmvQuiz) shuffleChoices();
        if (supportsBaseline && filterSelect?.value === "baseline") {
          applyFocusFilter("baseline");
        } else {
          resetQuiz();
        }
        // A fresh or stale tab must not discard a draft another tab last saved.
        if (draftToDiscard && draftToDiscard === JSON.stringify(readRecentPractice(draftKey))) saveRecentPractice(draftKey);
      });
    }

    if (clearMistakesButton) {
      clearMistakesButton.addEventListener("click", () => {
        const before = loadMistakes();
        renderMistakes();
        if (!savedMistakes.length || !window.confirm("Clear this round's saved mistakes? Your answers and scheduled review will stay unchanged.")) return;
        if (loadMistakes() !== before) {
          renderMistakes();
          toolMessage = "Saved mistakes changed while you were confirming. Nothing was cleared.";
          renderScore();
          return;
        }
        savedMistakes = [];
        saveMistakes();
        renderMistakes();
        if (filterSelect?.value === "saved") applyFocusFilter("saved");
      });
    }

    if (mistakesBox) {
      window.addEventListener("storage", (event) => {
        if (event.key !== storageKey && event.key !== null) return;
        loadMistakes();
        renderMistakes();
      });
    }

    if (filterSelect) {
      filterSelect.addEventListener("change", () => {
        if (filterSelect.value === "saved") {
          loadMistakes();
          renderMistakes();
        }
        if (!applyFocusFilter(filterSelect.value)) saveMovedCursor();
      });
    }

    if (shuffleButton) {
      shuffleButton.addEventListener("click", shuffleActiveSequence);
    }

    if (reviewMistakesButton) {
      reviewMistakesButton.addEventListener("click", () => {
        const target = isDmvQuiz ? "due" : "saved";
        if (filterSelect) filterSelect.value = target;
        applyFocusFilter(target);
        if (isDmvQuiz) {
          trackToolEvent("mastery_review_start", {
            tool: quizLabel,
            state: quiz.dataset.state || "general",
            due: dueQuestionIndexes().length,
          });
        }
      });
    }

    if (timerButton) {
      timerButton.addEventListener("click", toggleTimer);
    }

    if (nextPlanAction) {
      nextPlanAction.addEventListener("click", (event) => {
        trackToolEvent("study_next_step_click", {
          surface: "quiz_next_plan",
          tool: quizLabel,
          mode: quiz.dataset.modeId || "default",
          state: quiz.dataset.state || "",
          complete: quiz.classList.contains("is-complete"),
          target: analyticsPathFromHref(nextPlanAction.href),
        });
        if (nextRoundFocus && filterSelect && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
          event.preventDefault();
          const focus = nextRoundFocus;
          filterSelect.value = focus;
          if (focus === "all" && !independentDmvRound(activePracticeFocus)) resetQuiz();
          applyFocusFilter(focus);
          focusActiveQuestion();
        }
      });
    }

    missedCardsAction?.addEventListener("click", () => {
      if (!missedCardIds.length) return;
      try {
        // Keep the missed sign IDs in this tab, not in the URL or analytics.
        window.sessionStorage.setItem(MISSED_SIGN_CARDS_KEY, JSON.stringify({ mode, signIds: missedCardIds }));
      } catch (error) {
        // The deck still opens normally when this browser blocks storage.
      }
    });

    questions.forEach((question, index) => {
      question.querySelectorAll("button").forEach((button) => {
        button.addEventListener("click", () => {
          if (answered.has(index)) return;
          if (!quizStartedTracked) {
            quizStartedTracked = true;
            if (signRound && ["saved", "due"].includes(filterSelect?.value)) {
              trackToolEvent("sign_review_started", { focus: filterSelect.value, source_section: reviewSource() });
            }
            trackToolEvent("quiz_start", {
              tool: quizLabel,
              mode: quiz.dataset.modeId || "default",
              focus: filterSelect?.value || "all",
              total: activeSequence.length || questions.length,
            });
          }
          toolMessage = "";

          const { isCorrect, feedback } = showCheckedAnswer(index, button);
          finishTimedSet(index);
          if (!isCorrect) rememberMistake(question);
          else if (signRound) document.dispatchEvent(new CustomEvent("tdt:sign-correct", { detail: mistakeId(question) }));
          else resolveMistake(question);

          const finishedSignRound = signRound && activeSequence.every(i => answered.has(i));
          if (signRound && (finishedSignRound || !isCorrect || ["saved", "due"].includes(filterSelect?.value))) {
            const links = document.createElement("div");
            links.className = "sign-review-links";
            const params = new URLSearchParams(window.location.search);
            if (mistakeStorageAvailable) {
              signReviewLinks(links, { state: params.get("state"), days: params.get("days"), focus: params.get("planFocus") });
            } else {
              links.textContent = "Changes are only available in this tab. Browser storage is unavailable.";
            }
            feedback.after(links);
          }
          if (isDmvQuiz) {
            recordDmvAnswer({
              correct: isCorrect,
              category: question.dataset.category || "Review topic",
              state: quiz.dataset.state,
            });
            const masteryResult = recordQuestionMastery({
              question,
              correct: isCorrect,
              state: quiz.dataset.state,
              label: quizLabel,
              mode: quiz.dataset.modeId,
            });
            if (masteryResult.becameReliable) {
              trackToolEvent("question_mastered", {
                tool: quizLabel,
                state: quiz.dataset.state || "general",
                category: question.dataset.category || "Review topic",
              });
            }
            renderMasteryStats();
          }

          renderScore();
          renderActiveQuestion();
          focusQuizContent(feedback);
          saveRecentPractice();
        });
      });
    });
    loadMistakes();
    populateFilterOptions();
    applyInitialFocus();
    restoreRecentPractice();
    renderMistakes();
    renderMasteryStats();
    renderTimer();
    quiz.dataset.quizReady = "";
  });
}

function initPracticeAvailability() {
  document.querySelectorAll("[data-practice-controls]").forEach((controls) => {
    const quizzes = Array.from(controls.querySelectorAll("[data-quiz]"));
    const fallback = controls.parentElement.querySelector("[data-practice-fallback]");
    if (fallback && quizzes.length && quizzes.every(quiz => quiz.hasAttribute("data-quiz-ready"))) {
      controls.hidden = false;
      fallback.hidden = true;
    }
  });
}

function initModeTools() {
  document.querySelectorAll("[data-mode-tool]").forEach((tool) => {
    const buttons = Array.from(tool.querySelectorAll("[data-mode-button]"));
    const panels = Array.from(tool.querySelectorAll("[data-mode-panel]"));
    const tabList = tool.querySelector('[role="tablist"]');
    const setTabStop = (chosen) => {
      buttons.forEach((button) => {
        if (button.getAttribute("role") === "tab") button.tabIndex = button === chosen ? 0 : -1;
      });
    };
    const activate = (mode) => {
      buttons.forEach((button) => {
        const active = button.dataset.modeButton === mode;
        button.classList.toggle("is-active", active);
        button.setAttribute("aria-selected", active ? "true" : "false");
      });
      panels.forEach((panel) => {
        const active = panel.dataset.modePanel === mode;
        panel.classList.toggle("is-active", active);
        if (panel.getAttribute("role") === "tabpanel") panel.hidden = !active;
        else panel.setAttribute("aria-hidden", active ? "false" : "true");
      });
      setTabStop(buttons.find((button) => button.dataset.modeButton === mode));
    };

    buttons.forEach((button) => {
      button.addEventListener("click", () => {
        activate(button.dataset.modeButton);
        trackToolEvent("practice_mode_select", {
          mode: button.dataset.modeButton,
          label: button.textContent,
        });
      });
    });

    tabList?.addEventListener("keydown", (event) => {
      const index = buttons.indexOf(event.target);
      if (index < 0 || event.target.getAttribute("role") !== "tab" || event.altKey || event.metaKey || event.ctrlKey) return;
      let target;
      if (event.key === "ArrowLeft") target = buttons[(index - 1 + buttons.length) % buttons.length];
      if (event.key === "ArrowRight") target = buttons[(index + 1) % buttons.length];
      if (event.key === "Home") target = buttons[0];
      if (event.key === "End") target = buttons[buttons.length - 1];
      if (!target) return;
      event.preventDefault();
      setTabStop(target);
      target.focus();
    });
    tabList?.addEventListener("focusout", (event) => {
      if (!tabList.contains(event.relatedTarget)) {
        setTabStop(buttons.find((button) => button.getAttribute("aria-selected") === "true"));
      }
    });

    let params;
    try {
      params = new URLSearchParams(window.location.search);
    } catch (error) {
      return;
    }
    const requestedMode = params.get("mode");
    if (requestedMode && buttons.some((button) => button.dataset.modeButton === requestedMode)) {
      activate(requestedMode);
      return;
    }
    const focus = currentDmvQuizFocus((params.get("focus") || "").trim()).toLowerCase();
    if (!focus || ["all", "saved", "due"].includes(focus)) return;
    // Quiz filters are populated before modes initialize, including study-sheet groups.
    const matchingPanel = panels.find((panel) => !panel.hasAttribute("data-mode-explicit-only") &&
      Array.from(panel.querySelectorAll("[data-quiz-filter] option")).some((option) => option.value.toLowerCase() === focus)
    );
    if (matchingPanel) {
      activate(matchingPanel.dataset.modePanel);
    }
  });
}

function initStateFilters() {
  document.querySelectorAll("[data-state-filter]").forEach((input) => {
    const scope = input.closest("[data-state-filter-scope]");
    if (!scope) return;

    const cards = Array.from(scope.querySelectorAll("[data-state-card], [data-requirements-row], [data-score-row]"));
    const empty = scope.querySelector("[data-state-empty]");

    const filterCards = () => {
      const query = input.value.trim().toLowerCase();
      let visibleCount = 0;

      cards.forEach((card) => {
        const label = (card.dataset.stateName || card.textContent || "").toLowerCase();
        const visible = !query || label.includes(query);
        card.hidden = !visible;
        card.classList.toggle("is-hidden-by-filter", !visible);
        if (visible) visibleCount += 1;
      });

      if (empty) empty.hidden = visibleCount !== 0;
    };

    input.addEventListener("input", filterCards);
    filterCards();
  });
}

function initPracticeWorkbenches() {
  document.querySelectorAll("[data-practice-workbench]").forEach((workbench) => {
    const stateSelect = workbench.querySelector("[data-workbench-state]");
    const primary = workbench.querySelector("[data-workbench-primary]");
    const secondary = workbench.querySelector("[data-workbench-secondary]");
    const checklist = workbench.querySelector("[data-workbench-checklist]");
    const source = workbench.querySelector("[data-workbench-source]");
    const agency = workbench.querySelector("[data-workbench-agency]");
    const planTitle = workbench.querySelector("[data-workbench-plan-title]");
    const planCopy = workbench.querySelector("[data-workbench-plan-copy]");

    const selectSavedState = () => {
      if (!stateSelect) return;
      const savedState = routeState || readDmvJourney().state;
      if (!savedState) return;
      const match = Array.from(stateSelect.options).find(
        (option) => normalizeDmvState(option.value || option.textContent) === savedState,
      );
      if (match) stateSelect.value = match.value;
    };

    const updateStateLinks = () => {
      const selected = stateSelect?.selectedOptions?.[0];
      if (!selected) return;
      const stateName = selected.textContent.trim();
      if (primary) {
        primary.href = selected.dataset.practiceUrl;
        if (selected.dataset.practiceLabel) primary.textContent = selected.dataset.practiceLabel;
        annotateDmvStateLink(primary, selected, "practice");
      }
      if (secondary) {
        secondary.href = selected.dataset.signUrl;
        if (selected.dataset.signLabel) secondary.textContent = selected.dataset.signLabel;
        annotateDmvStateLink(secondary, selected, "road_signs");
      }
      if (checklist) {
        setPlanDestination(checklist, selected.dataset.checklistUrl);
        if (selected.dataset.checklistLabel) checklist.textContent = selected.dataset.checklistLabel;
        annotateDmvStateLink(checklist, selected, "checklist");
      }
      if (source) {
        const sourceUrl = selected.dataset.sourceUrl || "#official-sources";
        const local = sourceUrl.startsWith("#");
        source.href = sourceUrl;
        source.textContent = local ? "Source finder" : "Official source";
        source.target = local ? "_self" : "_blank";
      }
      if (agency) agency.textContent = selected.dataset.agency || "State agency";
      if (planTitle) planTitle.textContent = `${stateName} permit-test path`;
      if (planCopy && selected.dataset.planCopy) planCopy.textContent = selected.dataset.planCopy;
    };

    stateSelect?.addEventListener("change", () => {
      updateStateLinks();
      setDmvJourneyState(stateSelect.value, {
        checklistAvailable: stateSelect.selectedOptions[0]?.dataset.checklistAvailable !== "false",
      });
      trackToolEvent("study_state_change", { state: normalizeDmvState(stateSelect.value) });
    });
    document.addEventListener("tdt:dmv-state", (event) => {
      const requested = normalizeDmvState(event.detail?.state);
      const match = Array.from(stateSelect?.options || []).find(
        (option) => normalizeDmvState(option.value || option.textContent) === requested,
      );
      if (match && stateSelect.value !== match.value) {
        stateSelect.value = match.value;
        updateStateLinks();
      }
    });
    selectSavedState();
    updateStateLinks();
    if (stateSelect) stateSelect.disabled = false;
  });
}

function initMiniSignDrills() {
  document.querySelectorAll("[data-mini-sign-drill]").forEach((drill) => {
    const questions = Array.from(drill.querySelectorAll("[data-mini-question]"));
    if (!questions.length) return;
    const scoreLabel = drill.querySelector("[data-mini-drill-score]");
    const feedback = drill.querySelector("[data-mini-drill-feedback]");
    const nextButton = drill.querySelector("[data-mini-drill-next]");
    const focusLink = drill.querySelector("[data-mini-drill-focus-link]");
    const speedLink = drill.querySelector("[data-mini-drill-speed-link]");
    const missedFocus = new Set();
    let activeIndex = 0;
    let correct = 0;
    let answered = 0;

    const updateReviewLinks = () => {
      const missedRegulatory = missedFocus.has("Regulatory signs");
      const missedSpeed = missedFocus.has("Speed signs");
      if (focusLink) {
        focusLink.hidden = missedSpeed && !missedRegulatory;
        const params = new URLSearchParams({ mode: "road-signs-core" });
        if (missedRegulatory) params.set("focus", "Regulatory signs");
        focusLink.href = `road-signs-practice-test.html?${params}#practice`;
        focusLink.textContent = missedRegulatory ? "Practice regulatory signs" : "Full road signs test";
      }
      if (speedLink) speedLink.hidden = !missedSpeed;
    };

    const updateNextButton = () => {
      if (!nextButton) return;
      nextButton.disabled = questions[activeIndex].dataset.answered !== "true";
      nextButton.textContent = answered === questions.length ? "Restart drill" : "Next sign";
    };

    const showQuestion = ({ focus = false } = {}) => {
      questions.forEach((question, index) => {
        const active = index === activeIndex;
        question.classList.toggle("is-active", active);
        question.setAttribute("aria-hidden", active ? "false" : "true");
      });
      if (feedback) feedback.textContent = "Choose the driver's action.";
      updateNextButton();
      if (focus) questions[activeIndex].querySelector("[data-mini-prompt]")?.focus({ preventScroll: true });
    };

    const updateScore = () => {
      if (scoreLabel) scoreLabel.textContent = `${correct}/${questions.length}`;
    };

    questions.forEach((question) => {
      question.querySelectorAll("[data-mini-choice]").forEach((button) => {
        button.addEventListener("click", () => {
          if (question.dataset.answered === "true") return;
          question.dataset.answered = "true";
          answered += 1;
          const isCorrect = Number(button.dataset.miniChoice) === Number(question.dataset.miniAnswer);
          if (isCorrect) correct += 1;
          if (!isCorrect && question.dataset.miniFocus) {
            missedFocus.add(question.dataset.miniFocus);
          }
          trackToolEvent("mini_diagnostic_answer", {
            tool: "road_sign_mini_diagnostic",
            question_index: questions.indexOf(question) + 1,
            focus: question.dataset.miniFocus || "road_signs",
            correct: isCorrect,
            answered,
            total: questions.length,
          });
          button.classList.add(isCorrect ? "is-correct" : "is-wrong");
          const correctButton = question.querySelector(`[data-mini-choice="${question.dataset.miniAnswer}"]`);
          correctButton?.classList.add("is-correct");
          question.querySelectorAll("[data-mini-choice]").forEach((choice) => {
            choice.disabled = true;
          });
          if (feedback) {
            const result = answered === questions.length ? ` Round complete: ${correct} correct out of ${questions.length}.` : "";
            feedback.textContent = `${isCorrect ? "Correct." : "Not quite."} ${question.dataset.miniExplanation}${result}`;
          }
          updateScore();
          updateReviewLinks();
          updateNextButton();
          nextButton?.focus({ preventScroll: true });
        });
      });
    });

    nextButton?.addEventListener("click", () => {
      if (questions[activeIndex].dataset.answered !== "true") return;
      if (answered < questions.length) {
        activeIndex += 1;
      } else {
        activeIndex = 0;
        correct = 0;
        answered = 0;
        missedFocus.clear();
        questions.forEach((question) => {
          delete question.dataset.answered;
          question.querySelectorAll("[data-mini-choice]").forEach((choice) => {
            choice.disabled = false;
            choice.classList.remove("is-correct", "is-wrong");
          });
        });
        updateScore();
        updateReviewLinks();
      }
      showQuestion({ focus: true });
    });

    updateScore();
    updateReviewLinks();
    showQuestion();
  });
}

function signSearchWords(value) {
  return value.normalize("NFKC").toLowerCase().replace(/\buturn\b/g, "u turn").match(/[a-z0-9]+/g) || [];
}

function matchesSignSearch(words, terms) {
  return terms.every((term) => words.some((word) =>
    word === term || ((term.length > 1 || terms.length === 1) && word.startsWith(term))));
}

function initSignLookups() {
  document.querySelectorAll("[data-sign-lookup]").forEach((lookup) => {
    const search = lookup.querySelector("[data-sign-search]");
    const filterButtons = Array.from(lookup.querySelectorAll("[data-sign-filter]"));
    const cards = Array.from(lookup.querySelectorAll("[data-sign-card]"));
    const searchable = cards.map((card) => signSearchWords(card.dataset.signQuery || ""));
    const count = lookup.querySelector("[data-sign-count]");
    const empty = lookup.querySelector("[data-sign-empty]");
    const countLabel = lookup.dataset.signCountLabel || "sign";
    let activeFilter = "all";

    const render = () => {
      const terms = signSearchWords(search?.value || "");
      let shown = 0;
      cards.forEach((card, index) => {
        const matchesFilter = activeFilter === "all" || card.dataset.signFilterKey === activeFilter;
        const visible = matchesFilter && matchesSignSearch(searchable[index], terms);
        card.hidden = !visible;
        if (visible) shown += 1;
      });
      if (count) count.textContent = `${shown} ${countLabel}${shown === 1 ? "" : "s"} shown`;
      if (empty) empty.hidden = shown !== 0;
      filterButtons.forEach((button) => {
        const active = button.dataset.signFilter === activeFilter;
        button.classList.toggle("is-active", active);
        button.setAttribute("aria-pressed", String(active));
      });
    };

    search?.addEventListener("input", render);
    filterButtons.forEach((button) => {
      button.addEventListener("click", () => {
        activeFilter = button.dataset.signFilter || "all";
        render();
      });
    });
    render();
  });
}

const ROAD_SIGN_SHEET_KEY = "tdt-road-sign-sheet-selection:v1";

function readRoadSignSheetSelection() {
  let raw;
  try {
    raw = window.localStorage.getItem(ROAD_SIGN_SHEET_KEY);
  } catch {
    return null;
  }
  try {
    const values = JSON.parse(raw);
    return new Set(Array.isArray(values) ? values.filter(id => typeof id === "string") : []);
  } catch {
    return new Set();
  }
}

function initRoadSignSheetSelection() {
  const panel = document.querySelector("[data-sheet-selection]");
  if (!panel) return;
  let selected = readRoadSignSheetSelection();
  if (!selected) return;
  const pickers = Array.from(document.querySelectorAll("[data-sheet-sign]"));
  const names = new Map(pickers.map(input => [input.value, input.closest(".cheat-sign-card").querySelector("strong").textContent]));
  const counter = panel.querySelector("[data-sheet-sign-count]");
  const list = panel.querySelector("[data-sheet-sign-names]");
  const openDeck = panel.querySelector("[data-sheet-flashcards]");
  const clear = panel.querySelector("[data-sheet-clear]");
  const render = (error = "") => {
    selected = new Set([...selected].filter(id => names.has(id)));
    pickers.forEach(input => { input.checked = selected.has(input.value); });
    const count = selected.size;
    counter.textContent = error || (count ? `${count} ${count === 1 ? "sign" : "signs"} selected` : "No signs selected");
    list.textContent = pickers.filter(input => input.checked).map(input => names.get(input.value)).join(", ");
    list.hidden = count === 0;
    openDeck.hidden = clear.hidden = count === 0;
  };
  const save = next => {
    try {
      if (next.size) window.localStorage.setItem(ROAD_SIGN_SHEET_KEY, JSON.stringify([...next]));
      else window.localStorage.removeItem(ROAD_SIGN_SHEET_KEY);
      selected = next;
      render();
      return true;
    } catch {
      render("Could not save your selection in this browser.");
      return false;
    }
  };
  pickers.forEach(input => input.addEventListener("change", () => {
    const next = readRoadSignSheetSelection() || new Set(selected);
    if (input.checked) next.add(input.value);
    else next.delete(input.value);
    save(new Set([...next].filter(id => names.has(id))));
  }));
  clear.addEventListener("click", () => {
    if (save(new Set())) panel.querySelector("h2").focus({ preventScroll: true });
  });
  const reload = () => {
    selected = readRoadSignSheetSelection() || selected;
    render();
  };
  window.addEventListener("storage", event => {
    if (event.key === ROAD_SIGN_SHEET_KEY || event.key === null) reload();
  });
  window.addEventListener("pageshow", reload);
  render();
  panel.hidden = false;
  document.querySelectorAll("[data-sheet-sign-picker]").forEach(control => { control.hidden = false; });
}

function initRoadSignFlashcards() {
  document.querySelectorAll("[data-road-sign-flashcards]").forEach((deck) => {
    const cards = Array.from(deck.querySelectorAll("[data-flashcard]"));
    const searchable = cards.map((card) => signSearchWords(card.dataset.cardQuery || ""));
    const filterSelect = deck.querySelector("[data-flashcard-filter]");
    const searchInput = deck.querySelector("[data-flashcard-search]");
    const resetButton = deck.querySelector("[data-flashcard-reset]");
    const resetDialog = deck.querySelector("[data-flashcard-reset-dialog]");
    const prevButton = deck.querySelector("[data-flashcard-prev]");
    const nextButton = deck.querySelector("[data-flashcard-next]");
    const knownButton = deck.querySelector("[data-flashcard-known-button]");
    const reviewButton = deck.querySelector("[data-flashcard-review-button]");
    const position = deck.querySelector("[data-flashcard-position]");
    const knownCount = deck.querySelector("[data-flashcard-known]");
    const reviewCount = deck.querySelector("[data-flashcard-review]");
    const visibleCount = deck.querySelector("[data-flashcard-visible]");
    const message = deck.querySelector("[data-flashcard-message]");
    const empty = deck.querySelector("[data-flashcard-empty]");
    const missedSummary = deck.querySelector("[data-flashcard-missed-summary]");
    const missedNote = deck.querySelector("[data-flashcard-missed-note]");
    const missedReturn = deck.querySelector("[data-flashcard-missed-return]");
    const sheetSummary = deck.querySelector("[data-flashcard-sheet-summary]");
    const sheetNote = deck.querySelector("[data-flashcard-sheet-note]");
    const announcement = deck.querySelector("[data-flashcard-announcement]");
    const storageKey = "tdt-road-sign-flashcards";
    let known = new Set();
    let review = new Set();
    let useSavedMarks = true;
    let activeIndexes = cards.map((_, index) => index);
    let activePosition = 0;

    const load = () => {
      if (!useSavedMarks) return;
      try {
        const saved = JSON.parse(window.localStorage.getItem(storageKey) || "null");
        known = new Set(Array.isArray(saved?.known) ? saved.known : []);
        review = new Set(Array.isArray(saved?.review) ? saved.review : []);
      } catch (error) {
        // Keep the current session's marks if saved data cannot be read.
      }
    };

    const save = () => {
      if (!useSavedMarks) return false;
      try {
        window.localStorage.setItem(storageKey, JSON.stringify({
          known: Array.from(known),
          review: Array.from(review),
          updatedAt: Date.now(),
        }));
        return true;
      } catch (error) {
        useSavedMarks = false;
        return false;
      }
    };

    const cardId = (card) => card?.dataset.cardId || "";
    const supportedIds = new Set(cards.map(cardId));
    const fromMissedQuiz = window.location.hash === "#missed-sign-cards";
    const missedCardIds = new Set();
    if (fromMissedQuiz) {
      try {
        const selection = JSON.parse(window.sessionStorage.getItem(MISSED_SIGN_CARDS_KEY) || "null");
        if (["road-signs-starter", "road-signs-core"].includes(selection?.mode) && Array.isArray(selection.signIds)) {
          selection.signIds.filter(id => supportedIds.has(id)).forEach(id => missedCardIds.add(id));
          if (missedCardIds.size && filterSelect) {
            const option = new Option("Missed in this round", "missed");
            filterSelect.append(option);
            filterSelect.value = option.value;
          }
          if (missedCardIds.size && missedReturn) {
            const query = new URLSearchParams({ mode: selection.mode, focus: "saved" });
            missedReturn.href = `road-signs-practice-test.html?${query}#practice`;
          }
        }
      } catch (error) {
        // An absent or invalid handoff must not stop regular flashcard practice.
      }
    }
    const fromSheet = window.location.hash === "#sheet-selection-cards" && Boolean(sheetSummary && filterSelect);
    const sheetOption = fromSheet ? new Option("Selected on the sheet", "sheet") : null;
    let sheetCardIds = new Set();
    const reloadSheet = () => {
      if (!sheetOption) return;
      sheetCardIds = new Set([...(readRoadSignSheetSelection() || [])].filter(id => supportedIds.has(id)));
      if (sheetCardIds.size && !sheetOption.parentNode) filterSelect.append(sheetOption);
      if (!sheetCardIds.size) sheetOption.remove();
    };
    reloadSheet();
    if (sheetCardIds.size) filterSelect.value = "sheet";
    const activeCard = () => cards[activeIndexes[activePosition]];
    const answerToggle = (card) => card?.querySelector("[data-flashcard-flip]");
    const isRevealed = (card) => answerToggle(card)?.getAttribute("aria-expanded") === "true";
    const setRevealed = (card, open) => {
      const toggle = answerToggle(card);
      const front = card?.querySelector(".flashcard-front");
      const back = card?.querySelector(".flashcard-back");
      if (!toggle || !front || !back) return;
      front.hidden = open;
      back.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      toggle.textContent = open ? "Show picture" : "Reveal answer";
      if (announcement && card === activeCard()) {
        announcement.textContent = open ? back.innerText.trim() : "";
      }
    };
    const focusDeckControl = (control) => {
      if (!control) return;
      control.focus({ preventScroll: true });
      const { top, bottom } = control.getBoundingClientRect();
      const headerBottom = Math.max(0, document.querySelector(".site-header")?.getBoundingClientRect().bottom ?? 0);
      if (top < headerBottom + 8 || bottom > window.innerHeight - 8) {
        control.scrollIntoView({ block: "center", behavior: "instant" });
      }
    };
    const focusCard = () => focusDeckControl(answerToggle(activeCard()) || filterSelect);

    const render = () => {
      cards.forEach((card, index) => {
        const active = activeIndexes[activePosition] === index;
        const id = cardId(card);
        card.hidden = !active;
        card.classList.toggle("is-active", active);
        card.classList.toggle("is-known", known.has(id));
        card.classList.toggle("is-review", review.has(id));
        card.setAttribute("aria-hidden", active ? "false" : "true");
      });

      const current = activeCard();
      const total = activeIndexes.length;
      if (position) position.textContent = total ? `${activePosition + 1} of ${total}` : "0 of 0";
      if (knownCount) knownCount.textContent = String(known.size);
      if (reviewCount) reviewCount.textContent = String(review.size);
      if (resetButton) resetButton.disabled = !known.size && !review.size;
      if (visibleCount) visibleCount.textContent = String(total);
      if (fromMissedQuiz && missedSummary && missedNote) {
        const showMissed = filterSelect?.value === "missed";
        missedSummary.hidden = Boolean(missedCardIds.size) && !showMissed;
        const note = showMissed
          ? total ? `Missed sign card ${activePosition + 1} of ${total}. Your quiz score is unchanged.` : "No missed sign cards match this search."
          : "No matching cards from a quiz are available in this tab. The regular deck is shown.";
        if (missedNote.textContent !== note) missedNote.textContent = note;
        if (missedReturn) missedReturn.hidden = !showMissed;
      }
      if (fromSheet && sheetNote) {
        const filtered = filterSelect.value === "sheet";
        sheetSummary.hidden = sheetCardIds.size > 0 && !filtered;
        sheetNote.textContent = filtered
          ? `${sheetCardIds.size} ${sheetCardIds.size === 1 ? "sign" : "signs"} selected on the study sheet`
          : "No signs are selected on the study sheet. The regular deck is shown.";
      }
      if (empty) {
        empty.hidden = total !== 0;
        empty.textContent = filterSelect?.value === "review" && !review.size
          ? "No saved review cards."
          : "No cards match this filter.";
      }
      if (prevButton) prevButton.disabled = activePosition === 0 || total === 0;
      if (nextButton) nextButton.disabled = activePosition >= total - 1 || total === 0;
      if (knownButton) knownButton.disabled = !isRevealed(current);
      if (reviewButton) reviewButton.disabled = !isRevealed(current);
      if (message) {
        const id = cardId(current);
        const status = known.has(id) ? "Marked as known."
          : review.has(id) ? useSavedMarks ? "Saved for review." : "Marked for review." : "";
        message.textContent = useSavedMarks ? status
          : `${status} Browser storage is unavailable. New marks stay in this session.`.trim();
      }
    };

    const applyFilters = (start = 0, retainCard = false) => {
      const previousIndex = retainCard ? activeIndexes[activePosition] : undefined;
      const filter = filterSelect?.value || "all";
      const terms = signSearchWords(searchInput?.value || "");
      activeIndexes = cards
        .map((card, index) => ({ card, index }))
        .filter(({ card, index }) => {
          const matchesFilter = filter === "review" ? review.has(cardId(card))
            : filter === "missed" ? missedCardIds.has(cardId(card))
            : filter === "sheet" ? sheetCardIds.has(cardId(card))
            : filter === "all" || card.dataset.cardFilter === filter;
          return matchesFilter && matchesSignSearch(searchable[index], terms);
        })
        .map(({ index }) => index);
      const matchedPosition = activeIndexes.indexOf(previousIndex);
      activePosition = matchedPosition < 0
        ? Math.min(start, Math.max(activeIndexes.length - 1, 0)) : matchedPosition;
      if (matchedPosition < 0) {
        cards.forEach((card) => setRevealed(card, false));
        if (announcement) announcement.textContent = "";
      }
      render();
    };

    cards.forEach((card) => {
      answerToggle(card)?.addEventListener("click", () => {
        setRevealed(card, !isRevealed(card));
        render();
      });
    });

    const markActive = (status) => {
      const current = activeCard();
      if (!isRevealed(current)) return;
      const id = cardId(current);
      load();
      if (status === "known") {
        known.add(id);
        review.delete(id);
      } else {
        review.add(id);
        known.delete(id);
      }
      save();
      trackToolEvent("flashcard_mark", {
        tool: "road_sign_flashcards",
        status,
        filter: filterSelect?.value || "all",
        visible_cards: activeIndexes.length,
      });
      if (filterSelect?.value === "review") {
        applyFilters(activePosition, status !== "known");
        if (status === "known") focusCard();
      } else {
        render();
      }
    };

    knownButton?.addEventListener("click", () => markActive("known"));
    reviewButton?.addEventListener("click", () => markActive("review"));
    const moveCard = (offset) => {
      setRevealed(activeCard(), false);
      activePosition = Math.max(0, Math.min(activePosition + offset, activeIndexes.length - 1));
      render();
      focusCard();
    };
    prevButton?.addEventListener("click", () => moveCard(-1));
    nextButton?.addEventListener("click", () => moveCard(1));
    const clearMarks = () => {
      known = new Set();
      review = new Set();
      const persisted = save();
      applyFilters(activePosition, true);
      if (message) message.textContent = persisted ? "Saved marks cleared."
        : "Marks cleared for this session only. Browser storage could not be updated.";
      focusDeckControl(filterSelect);
    };
    resetButton?.addEventListener("click", () => {
      if (typeof resetDialog?.showModal === "function") {
        resetDialog.returnValue = "";
        resetDialog.showModal();
      } else if (window.confirm("Clear all Known and Review marks saved in this browser?")) {
        clearMarks();
      }
    });
    resetDialog?.addEventListener("close", () => {
      if (resetDialog.returnValue === "clear") clearMarks();
    });
    filterSelect?.addEventListener("change", () => applyFilters());
    searchInput?.addEventListener("input", () => applyFilters());
    window.addEventListener("storage", (event) => {
      const marksChanged = useSavedMarks && (event.key === storageKey || event.key === null);
      const sheetChanged = fromSheet && (event.key === ROAD_SIGN_SHEET_KEY || event.key === null);
      if (!marksChanged && !sheetChanged) return;
      const previous = activeCard();
      const focused = document.activeElement;
      const restoreFocus = previous?.contains(focused)
        || [knownButton, reviewButton, prevButton, nextButton, resetButton].includes(focused);
      if (marksChanged) load();
      if (sheetChanged) reloadSheet();
      applyFilters(activePosition, true);
      if (restoreFocus && (previous !== activeCard() || focused.disabled)) focusCard();
    });

    load();
    applyFilters();
    deck.querySelector("[data-flashcard-controls]")?.removeAttribute("hidden");
    if (fromSheet) sheetSummary.scrollIntoView();
  });
}

function initWorksheetReturns() {
  const answer = new URLSearchParams(window.location.search).get("return");
  if (!answer) return;
  document.querySelectorAll("[data-worksheet-return]").forEach((container) => {
    if (!container.dataset.worksheetReturn.split(" ").includes(answer)) return;
    const link = container.querySelector("a");
    if (!link) return;
    const destination = new URL(link.href);
    destination.hash = answer;
    setStudyLink(link, destination.href);
    container.hidden = false;
  });
}

function initPictureReviewReturn() {
  const mode = new URLSearchParams(window.location.search).get("review_mode");
  if (mode !== PICTURE_REVIEW_MODE) return;
  const page = window.location.pathname.split("/").pop();
  const lesson = PICTURE_REVIEW_LESSONS.find(item => item.page === page && `#${item.anchor}` === window.location.hash);
  if (!lesson) return;
  const container = document.getElementById(lesson.anchor)?.querySelector("[data-picture-review-return]");
  const link = container?.querySelector("a");
  if (!link) return;
  try {
    const practice = new URL(PICTURE_PRACTICE_PAGE, window.location.href);
    const saved = JSON.parse(window.localStorage.getItem(quizMistakesKey(practice.pathname, mode)));
    if (!Array.isArray(saved) || !saved.some(item => typeof item?.prompt === "string")) return;
  } catch {
    return;
  }
  const params = new URLSearchParams({ mode, focus: "saved" });
  setStudyLink(link, `${PICTURE_PRACTICE_PAGE}?${params}#practice`);
  container.hidden = false;
}

function initRecentPracticeCards() {
  document.querySelectorAll("[data-recent-practice]").forEach((card) => {
    const title = card.querySelector("[data-recent-practice-title]");
    const meta = card.querySelector("[data-recent-practice-meta]");
    const link = card.querySelector("[data-recent-practice-link]");
    const original = readRecentPractice();
    const hrefFocus = recentPracticeHref(original) &&
      new URL(original.href, window.location.href).searchParams.get("focus");
    const newest = () => [original, ...INDEPENDENT_DMV_FOCUSES.map((focus) =>
      readRecentPractice(recentPracticeStorageKey(focus)))]
      .filter(item => item?.draft && recentPracticeHref(item))
      .sort((a, b) => (Number(b.updatedAt) || 0) - (Number(a.updatedAt) || 0))[0];
    const progress = original?.draft && hrefFocus !== "" && !INDEPENDENT_DMV_FOCUSES.includes(hrefFocus)
      ? original : newest();
    const href = recentPracticeHref(progress);
    if (!href || !progress.draft) return;
    card.hidden = false;

    const answered = Number(progress.answered) || 0;
    const total = Number(progress.total) || 0;
    const correct = Number(progress.correct) || 0;
    const missed = Number(progress.missed) || 0;

    if (title) title.textContent = progress.label || "Recent practice";
    if (meta) {
      const counts = total
        ? `${answered} of ${total} answered · ${correct} correct · ${missed} missed`
        : `${correct} correct · ${missed} missed`;
      meta.textContent = `${counts} · Saved in this browser`;
    }
    if (link) {
      const destination = new URL(href, location.href);
      if (!routeState && stateSlug.test(progress.state || "") && progress.state !== "general") {
        destination.searchParams.set("state", progress.state);
      }
      setPlanDestination(link, destination.href);
      link.textContent = "Resume unfinished round";
    }
  });
}

function initDmvJourneyDashboards() {
  document.querySelectorAll("[data-dmv-journey]").forEach((dashboard) => {
    const stateSelect = dashboard.querySelector("[data-journey-state]");
    const kicker = dashboard.querySelector("[data-journey-kicker]");
    const title = dashboard.querySelector("[data-journey-title]");
    const copy = dashboard.querySelector("[data-journey-copy]");
    const primary = dashboard.querySelector("[data-journey-primary]");
    const source = dashboard.querySelector("[data-journey-source]");
    const answered = dashboard.querySelector("[data-journey-answered]");
    const accuracy = dashboard.querySelector("[data-journey-accuracy]");
    const sessions = dashboard.querySelector("[data-journey-sessions]");
    const streak = dashboard.querySelector("[data-journey-streak]");
    const due = dashboard.querySelector("[data-journey-due]");
    const reliable = dashboard.querySelector("[data-journey-reliable]");
    const recentBox = dashboard.querySelector("[data-journey-recent]");
    const recentTitle = dashboard.querySelector("[data-journey-recent-title]");
    const recentMeta = dashboard.querySelector("[data-journey-recent-meta]");
    const recentLink = dashboard.querySelector("[data-journey-recent-link]");
    const reviewBox = dashboard.querySelector("[data-journey-review]");
    const reviewTitle = dashboard.querySelector("[data-journey-review-title]");
    const reviewCopy = dashboard.querySelector("[data-journey-review-copy]");
    const reviewLink = dashboard.querySelector("[data-journey-review-link]");
    const homeShortcuts = Array.from(document.querySelectorAll("[data-home-state-shortcut]"), (link) => ({
      link, destination: studyLinkTarget(link).href, label: link.textContent,
    }));
    const readyTitle = dashboard.querySelector("[data-journey-ready-title]");
    let selectedHere = false;
    const steps = Object.fromEntries(
      Array.from(dashboard.querySelectorAll("[data-journey-step]")).map((step) => [step.dataset.journeyStep, step]),
    );
    const checkIds = (dashboard.dataset.journeyCheckIds || "").split(" ").filter(Boolean);

    const setStep = (name, status, complete = false, active = false) => {
      const step = steps[name];
      if (!step) return;
      const label = step.querySelector("[data-journey-step-status]");
      if (label) label.textContent = status;
      step.classList.toggle("is-complete", complete);
      step.classList.toggle("is-active", active);
    };

    const checklistCount = (state) => {
      try {
        const saved = JSON.parse(window.localStorage.getItem(`tdt-dmv-test-day:${state}`) || "null");
        const checked = new Set(Array.isArray(saved?.checked) ? saved.checked : []);
        return checkIds.filter(id => checked.has(id)).length;
      } catch (error) {
        return 0;
      }
    };

    const countStreak = (days) => {
      let count = 0;
      const cursor = new Date();
      if (!Number(days[localDayStamp(cursor.getTime())]?.answered)) {
        cursor.setDate(cursor.getDate() - 1);
      }
      while (count < 30) {
        const stamp = localDayStamp(cursor.getTime());
        if (!Number(days[stamp]?.answered)) break;
        count += 1;
        cursor.setDate(cursor.getDate() - 1);
      }
      return count;
    };

    const selectState = (state) => {
      const requested = normalizeDmvState(state);
      const match = Array.from(stateSelect?.options || []).find((option) => option.value === requested);
      if (match) stateSelect.value = match.value;
    };

    const render = () => {
      const journey = readDmvJourney();
      selectState(routeState || journey.state);
      const option = stateSelect?.selectedOptions?.[0];
      if (!option) return;
      const state = option.value;
      const stateLabel = option.dataset.label || option.textContent.trim();
      const checklistAvailable = option.dataset.checklistAvailable !== "false";
      const scoreAvailable = option.dataset.scoreAvailable !== "false";
      homeShortcuts.forEach(({ link, destination, label }) => {
        link.hidden = false;
        if (!selectedHere && (routeState || journey.state) !== state) {
          setStudyLink(link, destination);
          link.textContent = label;
          return;
        }
        const target = new URL(destination, window.location.href);
        const isScore = target.hash === "#score-calculator";
        if (isScore && !scoreAvailable) {
          link.hidden = true;
          setStudyLink(link, option.dataset.checklistUrl);
          return;
        }
        if (!isScore && !checklistAvailable) {
          setStudyLink(link, option.dataset.checklistUrl);
          link.textContent = label === "Checklist" ? "Permit steps" : "Permit";
          return;
        }
        target.searchParams.set("state", state);
        setStudyLink(link, target.href);
        link.textContent = label;
      });
      const today = journey.days[localDayStamp()] || { answered: 0, correct: 0, sessions: 0 };
      const answeredToday = Number(today.answered) || 0;
      const correctToday = Number(today.correct) || 0;
      const missedToday = Math.max(answeredToday - correctToday, 0);
      const accuracyToday = answeredToday ? Math.round((correctToday / answeredToday) * 100) : 0;
      const stateSessions = journey.sessions.filter(session =>
        (!session?.state || session.state === state) && recentPracticeHref(session));
      const recent = stateSessions[0];
      const mastery = getDmvMasterySummary(state);
      const baselineCount = Math.min(mastery.attempted, DMV_BASELINE_SIZE);
      const baselineComplete = baselineCount === DMV_BASELINE_SIZE;
      const readyCount = checklistAvailable ? checklistCount(state) : 0;
      const checklistMarked = checklistAvailable && checkIds.length > 0 && readyCount === checkIds.length;
      const weak = recent?.weak?.[0];

      if (source) source.href = option.dataset.sourceUrl || source.href;
      if (answered) answered.textContent = `${answeredToday} ${answeredToday === 1 ? "question" : "questions"}`;
      if (accuracy) accuracy.textContent = answeredToday ? `${accuracyToday}% today` : "No baseline";
      if (sessions) sessions.textContent = `${stateSessions.length} ${stateSessions.length === 1 ? "round" : "rounds"}`;
      const streakCount = countStreak(journey.days);
      if (streak) streak.textContent = `${streakCount} ${streakCount === 1 ? "day" : "days"}`;
      if (due) due.textContent = `${mastery.due} ${mastery.due === 1 ? "question" : "questions"}`;
      if (reliable) reliable.textContent = `${mastery.reliable} ${mastery.reliable === 1 ? "question" : "questions"}`;

      setStep("warmup", baselineComplete ? "Complete" : `${baselineCount} of ${DMV_BASELINE_SIZE}`, baselineComplete, !baselineComplete);
      if (mastery.due) {
        setStep("review", `${mastery.due} due`, false, baselineComplete);
      } else if (baselineComplete) {
        setStep("review", "Queue clear", true, false);
      } else if (weak) {
        setStep("review", `Review ${weak}`, false, false);
      } else {
        setStep("review", "Waiting", false, false);
      }
      const checklistNext = baselineComplete && !mastery.due;
      setPlanDestination(dashboard.querySelector("[data-journey-rules]"), option.dataset.practiceUrl + "#practice");
      if (readyTitle) readyTitle.textContent = checklistAvailable ? "Mark the test-day checklist" : "Confirm your permit steps";
      const readyStatus = !checklistAvailable ? "Not tracked here"
        : checkIds.length ? `${readyCount} of ${checkIds.length}` : "Check visit list";
      setStep("ready", readyStatus, checklistMarked, checklistNext && !checklistMarked);

      if (recent && recentBox) {
        recentBox.hidden = false;
        if (recentTitle) recentTitle.textContent = recent.label || "Completed practice round";
        if (recentMeta) {
          const weakText = recent.weak?.length ? ` · review ${recent.weak.join(", ")}` : " · no missed categories";
          recentMeta.textContent = `${recent.correct} of ${recent.total} correct · ${recent.percent}%${weakText}`;
        }
        setPlanDestination(recentLink, recent.href);
      } else if (recentBox) {
        recentBox.hidden = true;
      }

      if (mastery.dueItem && reviewBox) {
        reviewBox.hidden = false;
        if (reviewTitle) reviewTitle.textContent = `${mastery.due} ${mastery.due === 1 ? "question needs" : "questions need"} another round`;
        if (reviewCopy) {
          reviewCopy.textContent = `${mastery.dueItem.category || "Review topic"}: ${mastery.dueItem.prompt || "Return to the saved practice question."}`;
        }
        setPlanDestination(reviewLink, mastery.dueItem.href || "road-signs-practice-test.html?focus=due#practice");
      } else if (reviewBox) {
        reviewBox.hidden = true;
      }

      if (mastery.due && mastery.dueItem) {
        const dueHref = mastery.dueItem.href || option.dataset.practiceUrl || "dmv-practice.html";
        const dueDraft = readUnfinishedPractice(dueHref, recentPracticeStorageKey("due"));
        kicker.textContent = "Review queue ready";
        title.textContent = `Review ${mastery.due} due ${mastery.due === 1 ? "question" : "questions"}`;
        copy.textContent = "Retry misses now. For a question you answered correctly, return when its next check is due rather than repeating it immediately.";
        setStudyLink(primary, recentPracticeHref(dueDraft?.progress) || dueHref);
        primary.textContent = dueDraft ? "Resume due review" : "Start due review";
      } else if (!mastery.attempted) {
        kicker.textContent = `Start ${stateLabel} prep today`;
        title.textContent = "Take the 10-question road-sign diagnostic";
        copy.textContent = "A short first round creates a baseline and reveals which sign family or rule deserves the next ten minutes.";
        setStudyLink(primary, "road-signs-practice-test.html?mode=road-signs-starter#practice");
        primary.textContent = "Start 10 questions";
      } else if (!baselineComplete) {
        const baselineHref = "road-signs-practice-test.html?mode=road-signs-core&focus=baseline#practice";
        const baselineDraft = readUnfinishedPractice(baselineHref, recentPracticeStorageKey("baseline"));
        kicker.textContent = "Finish the baseline";
        title.textContent = `${DMV_BASELINE_SIZE - baselineCount} new ${baselineCount === DMV_BASELINE_SIZE - 1 ? "question" : "questions"} to finish your baseline`;
        copy.textContent = "Repeating a question you have already answered does not advance the baseline.";
        setStudyLink(primary, recentPracticeHref(baselineDraft?.progress) || baselineHref);
        primary.textContent = baselineDraft ? "Resume unfinished round" : "Practice new questions";
      } else if (missedToday && weak) {
        kicker.textContent = "Best next study block";
        title.textContent = `Repair ${weak}`;
        copy.textContent = "Try the missed category again and explain the decision before choosing an answer.";
        const drill = new URL(recent.href, location.href);
        drill.searchParams.set("focus", weak);
        drill.searchParams.set("state", state);
        setStudyLink(primary, drill.href);
        primary.textContent = `Practice ${weak}`;
      } else if (!checklistMarked) {
        kicker.textContent = "Use your state handbook";
        title.textContent = `Confirm ${stateLabel} exam requirements`;
        copy.textContent = "Check the official handbook and confirm the documents, appointment, and rules for your test.";
        setStudyLink(primary, option.dataset.checklistUrl || "dmv-test-day-checklist.html");
        primary.textContent = checklistAvailable ? "Open test-day checklist" : "Open permit steps";
      } else {
        kicker.textContent = "Checklist marked";
        title.textContent = "Use one short final review";
        copy.textContent = "You marked the visit checklist. Use the official handbook for rules; reviewing signs alone does not establish full exam readiness.";
        setStudyLink(primary, option.dataset.signUrl);
        primary.textContent = "Review road signs";
      }
    };

    stateSelect?.addEventListener("change", () => {
      selectedHere = true;
      setDmvJourneyState(stateSelect.value, {
        checklistAvailable: stateSelect.selectedOptions[0]?.dataset.checklistAvailable !== "false",
      });
      render();
      trackToolEvent("study_state_change", { state: stateSelect.value, surface: "journey_dashboard" });
    });
    primary?.addEventListener("click", () => {
      trackToolEvent("study_next_step_click", {
        state: stateSelect?.value || "unknown",
        target: analyticsPathFromHref(primary.href),
      });
    });
    reviewLink?.addEventListener("click", () => {
      trackToolEvent("mastery_review_start", {
        state: stateSelect?.value || "unknown",
        surface: "journey_dashboard",
        target: analyticsPathFromHref(reviewLink.href),
      });
    });
    document.addEventListener("tdt:dmv-progress", render);
    document.addEventListener("tdt:dmv-mastery", render);
    document.addEventListener("tdt:dmv-state", (event) => {
      selectState(event.detail?.state);
      render();
    });
    window.addEventListener("storage", event => {
      if (event.key === null || event.key === `tdt-dmv-test-day:${stateSelect?.value}`) render();
    });
    window.addEventListener("pageshow", event => {
      if (event.persisted) render();
    });
    render();
    if (stateSelect) stateSelect.disabled = false;
  });
}

function initDmvDailyQuestions() {
  document.querySelectorAll("[data-dmv-daily-question]").forEach((widget) => {
    const cards = Array.from(widget.querySelectorAll("[data-daily-card]"));
    const stateSelect = widget.querySelector("[data-daily-state]");
    const dateLabel = widget.querySelector("[data-daily-date]");
    const title = widget.querySelector("[data-daily-title]");
    const note = widget.querySelector("[data-daily-note]");
    const nextButton = widget.querySelector("[data-daily-next]");
    const today = new Date();
    const dayNumber = Math.floor(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()) / DAY_MS);
    const dateText = today.toLocaleDateString("en-US", { month: "short", day: "numeric" });
    let offset = 0;

    if (stateSelect) {
      const requested = new URLSearchParams(window.location.search).get("state");
      const preferred = normalizeDmvState(requested ?? readDmvJourney().state);
      if (Array.from(stateSelect.options).some(option => option.value === preferred)) stateSelect.value = preferred;
    }
    const visibleCards = () => cards.filter(card => card.dataset.state === (stateSelect?.value || "all"));

    const render = () => {
      const matches = visibleCards();
      if (!matches.length) return;
      const active = matches[(dayNumber + offset) % matches.length];
      cards.forEach((card) => {
        const isActive = card === active;
        card.hidden = !isActive;
        card.classList.toggle("is-active", isActive);
        card.setAttribute("aria-hidden", isActive ? "false" : "true");
      });

      const stateName = active.dataset.stateLabel || stateSelect?.selectedOptions?.[0]?.textContent?.trim() || "DMV";
      const category = active.dataset.category || "Permit basics";
      if (dateLabel) dateLabel.textContent = offset ? `${dateText} · Extra practice` : `${dateText} · Today's question`;
      if (title) title.textContent = `${stateName}: ${category}`;
      if (note) note.textContent = `Prompt ${offset + 1} of ${matches.length}`;
      return active;
    };

    cards.forEach((card) => {
      shuffleChoiceButtons(card.querySelector(".daily-choice-grid"));
      card.querySelectorAll("[data-daily-choice]").forEach((button) => {
        button.addEventListener("click", () => {
          if (card.dataset.answered === "true") return;
          card.dataset.answered = "true";
          trackToolEvent("daily_question_checked");
          const answer = Number(card.dataset.answer);
          const choice = Number(button.dataset.dailyChoice);
          const correct = answer === choice;
          button.classList.add(correct ? "is-correct" : "is-wrong");
          const correctButton = card.querySelector(`[data-daily-choice="${answer}"]`);
          correctButton?.classList.add("is-correct");
          card.querySelectorAll("[data-daily-choice]").forEach((choiceButton) => {
            choiceButton.disabled = true;
          });
          const feedback = card.querySelector("[data-daily-feedback]");
          const explanation = card.querySelector("[data-daily-explanation]");
          if (explanation) explanation.hidden = false;
          card.querySelector("[data-daily-source]")?.removeAttribute("hidden");
          if (feedback) {
            feedback.textContent = correct
              ? "Correct."
              : "Not quite. Review the explanation below.";
            feedback.tabIndex = -1;
            feedback.focus();
          }
        });
      });
    });

    stateSelect?.addEventListener("change", () => {
      offset = 0;
      render();
    });
    nextButton?.addEventListener("click", () => {
      const count = visibleCards().length;
      if (count < 2) return;
      offset = (offset + 1) % count;
      const heading = render()?.querySelector("h3");
      if (heading) {
        heading.tabIndex = -1;
        heading.focus();
      }
    });
    if (render()) {
      widget.querySelectorAll("[data-daily-interactive]").forEach(element => { element.hidden = false; });
      const selfCheck = widget.querySelector("[data-daily-self-check]");
      if (selfCheck) selfCheck.hidden = true;
    }
  });
}

const DMV_STUDY_DAYS = ["3", "7", "14", "21"];
const DMV_STUDY_FOCUS = new Map([
  ["mixed", "Choose from your misses"],
  ["road-signs", "Road-sign recognition"],
  ["rules", "Rules and right-of-way"],
  ["score", "Passing-score confidence"],
  ["documents", "Documents and logistics"],
]);

// Read only current quiz banks. Never trust saved strings as markup or destinations.
function readSignReview(index) {
  const groups = [];
  const unique = new Map();
  const mastery = readDmvMastery().items;
  const progress = new Map();
  let followUp = null;
  let unavailable = false;
  for (const round of index.rounds) {
    const storageKey = quizMistakesKey(new URL(round.page, location.href).pathname, round.mode);
    let entries = [];
    try {
      const stored = JSON.parse(localStorage.getItem(storageKey) || "[]");
      if (Array.isArray(stored)) entries = stored;
      else unavailable = true;
    } catch {
      unavailable = true;
    }
    const items = [];
    for (const n of round.indexes) {
      const [prompt, answer, category, key, legacy] = index.questions[n];
      const sign = index.signs[key];
      const id = masteryId("", prompt, answer);
      const record = mastery[id];
      if (!progress.has(id) && record?.state === "general" &&
          Number.isSafeInteger(record.attempts) && record.attempts > 0 &&
          Number.isSafeInteger(record.misses) && record.misses >= 0 && record.misses <= record.attempts &&
          Number.isSafeInteger(record.correctStreak) && record.correctStreak >= 0 &&
          Number.isFinite(record.dueAt) && record.dueAt > 0 && record.dueAt < 8640000000000000) {
        progress.set(id, { record, round, sign });
      }
      if (progress.has(id) && record.misses > 0 && record.correctStreak > 0
          && (!followUp || record.dueAt < followUp.dueAt)) {
        followUp = { ...round, dueAt: record.dueAt };
      }
      const ids = [`image:${key}`, sign.cue, legacy, sign.previous].filter(Boolean)
        .map(cue => JSON.stringify([id, category, cue]));
      const match = entries.some(entry => {
        if (typeof entry?.prompt !== "string") return false;
        if (entry.questionId) return ids.includes(entry.questionId);
        // A legacy prompt without an ID is usable only when unambiguous within this round.
        return entry.prompt === prompt && entry.category === category &&
          round.indexes.filter(i => index.questions[i][0] === prompt && index.questions[i][2] === category).length === 1;
      });
      if (!match) continue;
      // Keep each mode's retry count exact, but count a shared question only once in the plan.
      if (!unique.has(ids[0])) unique.set(ids[0], {
        prompt, category, sign, errors: progress.get(id)?.record.misses || 1,
      });
      items.push(unique.get(ids[0]));
    }
    if (items.length) groups.push({ ...round, items });
  }
  groups.sort((a, b) => b.items.length - a.items.length);
  return { groups, questions: [...unique.values()], progress: [...progress.values()], followUp, unavailable };
}

function signReviewHref(round, context, focus = "saved") {
  const params = new URLSearchParams({ mode: round.mode, focus });
  if (context.state) params.set("state", context.state);
  if (DMV_STUDY_DAYS.includes(context.days)) params.set("days", context.days);
  if (DMV_STUDY_FOCUS.has(context.focus)) params.set("planFocus", context.focus);
  return `${round.page}?${params}#practice`;
}

function signReviewLinks(container, context) {
  const params = new URLSearchParams();
  if (/^[a-z-]+$/.test(context.state || "")) params.set("state", context.state);
  if (DMV_STUDY_DAYS.includes(context.days)) params.set("days", context.days);
  params.set("focus", DMV_STUDY_FOCUS.has(context.focus) ? context.focus : "road-signs");
  for (const [slug, label] of [["mistake-log", "Mistake log"], ["study-plan", "Study plan"]]) {
    const link = document.createElement("a");
    link.href = `dmv-permit-test-${slug}.html?${params}#${slug}`;
    link.textContent = label;
    container.append(link);
  }
}

function initSignReview(tool, refresh) {
  const panel = tool.querySelector("[data-sign-review]");
  const source = tool.querySelector("[data-sign-review-index]");
  if (!panel || !source) return () => ({});
  const index = JSON.parse(source.textContent);
  const isPlan = tool.hasAttribute("data-dmv-study-plan");
  let nextCheck;
  let timer;
  const refreshWhenDue = () => {
    if (nextCheck && Date.now() >= nextCheck) refresh();
  };
  if (isPlan) document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refreshWhenDue();
  });
  window.addEventListener("storage", event => {
    if (!event.key || event.key.startsWith("tdt-mistakes:") || event.key === DMV_MASTERY_STORAGE_KEY ||
        (isPlan && [DMV_JOURNEY_STORAGE_KEY, RECENT_PRACTICE_KEY].includes(event.key))) refresh();
  });
  window.addEventListener("pageshow", event => { if (event.persisted) refresh(); });
  return context => {
    const { groups, questions, unavailable, followUp, progress } = readSignReview(index);
    if (isPlan) {
      clearTimeout(timer);
      const now = Date.now();
      nextCheck = Math.min(...progress.map(item => item.record.dueAt).filter(time => time > now));
      if (nextCheck - now <= 7 * DAY_MS) timer = setTimeout(refreshWhenDue, nextCheck - now + 50);
    }
    const count = questions.length;
    const add = (parent, tag, text) => {
      const node = document.createElement(tag);
      if (text) node.textContent = text;
      parent.append(node);
      return node;
    };
    panel.replaceChildren();
    panel.hidden = isPlan && !count && !followUp && !unavailable;
    if (panel.hidden) return { progress };
    const title = count ? `${count} road sign ${count === 1 ? "question" : "questions"} to retry`
      : unavailable ? "Saved questions unavailable"
      : followUp && followUp.dueAt <= Date.now() ? "Time to check recall"
      : "No road sign mistakes waiting";
    add(panel, "h3", title);
    if (unavailable) add(panel, "p", "Some saved questions could not be read in this browser. You can still practice.");
    if (!count) {
      if (followUp) {
        const due = followUp.dueAt <= Date.now();
        const when = new Date(followUp.dueAt).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
        add(panel, "p", due ? "Answer without notes. This round includes the questions due in this set."
          : `Next recall check for a corrected question: ${when} (local time).`);
        if (due) add(add(panel, "div"), "a", "Review due signs").href = signReviewHref(followUp, context, "due");
      } else if (!unavailable) {
        add(panel, "a", "Try the road sign quiz").href = "road-signs-practice-test.html#practice";
      }
      return { progress };
    }
    add(panel, "p", "These questions apply across states. Say what you would do before choosing an answer. A correct answer removes that question from this list.");
    if (count < groups.reduce((sum, group) => sum + group.items.length, 0)) {
      add(panel, "p", "Some questions appear in two rounds. Answer once correctly to clear both copies.");
    }
    const topics = new Map();
    for (const { category } of questions) topics.set(category, (topics.get(category) || 0) + 1);
    for (const group of groups) {
      const row = add(panel, "div");
      row.className = "sign-review-row";
      const details = add(row, "details");
      add(details, "summary", `${group.label} (${group.items.length})`);
      const list = add(details, "ul");
      for (const { prompt, sign } of group.items) {
        const item = add(list, "li");
        if (sign.image) {
          const img = add(item, "img");
          img.src = sign.image;
          img.alt = sign.cue;
          img.width = 66;
          img.height = 48;
        } else add(item, "span", sign.cue);
        const copy = add(item, "span", prompt);
        if (sign.lesson) {
          const [href, label] = sign.lesson;
          const link = add(copy, "a", label);
          link.className = "review-lesson";
          const target = new URL(href, location.href);
          if (group.mode === PICTURE_REVIEW_MODE && PICTURE_REVIEW_LESSONS.some(lesson =>
            href === lesson.page + "#" + lesson.anchor)) target.searchParams.set("review_mode", group.mode);
          setStudyLink(link, target.href);
        }
      }
      details.open = !isPlan && count <= 3;
      const retry = add(row, "a", `Retry ${group.items.length} ${group.items.length === 1 ? "question" : "questions"}`);
      retry.setAttribute("aria-label", `${retry.textContent} from ${group.label}`);
      retry.href = signReviewHref(group, context);
    }
    // Repeated errors take precedence over a larger set of one-off misses.
    const repeated = questions.filter(item => item.errors > 1).sort((a, b) => b.errors - a.errors)[0];
    const topic = repeated?.category || [...topics].sort((a, b) => b[1] - a[1])[0][0];
    const first = groups.find(group => repeated ? group.items.includes(repeated)
      : group.items.some(item => item.category === topic));
    const names = [...new Set(first.items.filter(item => item.category === topic).map(item => item.sign.title))];
    return { progress, review: {
      count, topic, misses: topics.get(topic), names, repeated,
      href: signReviewHref(first, context), label: first.label,
    } };
  };
}

// Dynamic destinations replace the entire static fallback, including its default state.
function setPlanDestination(link, href) {
  if (!link || !href) return;
  delete link.dataset.routeQuery;
  delete link.dataset.routeFragment;
  link.href = href;
}

function initDmvMistakeLogs() {
  document.querySelectorAll("[data-dmv-mistake-log]").forEach((tool) => {
    const form = tool.querySelector("[data-mistake-form]");
    const stateSelect = tool.querySelector("[data-mistake-state]");
    const topicSelect = tool.querySelector("[data-mistake-topic]");
    const promptInput = tool.querySelector("[data-mistake-prompt]");
    const fixInput = tool.querySelector("[data-mistake-fix]");
    const list = tool.querySelector("[data-mistake-list]");
    const total = tool.querySelector("[data-mistake-total]");
    const totalLabel = tool.querySelector("[data-mistake-total-label]");
    const topLabel = tool.querySelector("[data-mistake-top-label]");
    const topTopic = tool.querySelector("[data-mistake-top-topic]");
    const next = tool.querySelector("[data-mistake-next]");
    const stateLabel = tool.querySelector("[data-mistake-state-label]");
    const rule = tool.querySelector("[data-mistake-rule]");
    const source = tool.querySelector("[data-mistake-source]");
    const practice = tool.querySelector("[data-mistake-practice]");
    const signs = tool.querySelector("[data-mistake-signs]");
    const plan = tool.querySelector("[data-mistake-plan]");
    const checklist = tool.querySelector("[data-mistake-checklist]");
    const copyButton = tool.querySelector("[data-mistake-copy]");
    const saveStatus = tool.querySelector("[data-mistake-save-status]");
    const storageKey = "tdt-dmv-mistake-log";
    const params = new URLSearchParams(window.location.search);
    const stateAvailable = prepareDmvStateComparison(tool, stateSelect);
    let entries = [];
    let storageAvailable = true;

    const escapeHtml = (value) =>
      String(value).replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;",
      })[char]);

    const selectedState = () => stateSelect?.value ? stateSelect.selectedOptions[0] : null;
    const selectedTopicLabel = () => topicSelect?.selectedOptions?.[0]?.textContent?.trim() || "Review topic";

    const load = () => {
      if (!storageAvailable) return;
      let raw;
      try {
        raw = window.localStorage.getItem(storageKey);
      } catch (error) {
        storageAvailable = false;
        return;
      }
      try {
        const saved = JSON.parse(raw || "[]");
        entries = Array.isArray(saved) ? saved.filter(entry => entry && typeof entry.prompt === "string") : [];
      } catch (error) {
        entries = [];
      }
    };

    const save = () => {
      if (!storageAvailable) return;
      try {
        window.localStorage.setItem(storageKey, JSON.stringify(entries.slice(0, 30)));
      } catch (error) {
        storageAvailable = false;
      }
    };

    const reviewFor = (entry) => {
      const drill = Array.from(topicSelect?.options || []).find(option => option.value === entry.topic)?.dataset;
      if (drill?.reviewHref) {
        const target = new URL(drill.reviewHref, location.href);
        if (stateSlug.test(entry.state || "")) target.searchParams.set("state", entry.state);
        return [target.href, drill.reviewLabel];
      }
      const state = Array.from(stateSelect?.options || []).find(option => option.value === entry.state)?.dataset;
      if (!state) return ["dmv-practice.html", "Open DMV practice"];
      const label = state.stateLabel;
      const reading = state.studySourcesUrl
        ? [state.studySourcesUrl, `Find ${label} manuals and study sources`]
        : [state.sourceUrl, `Read the ${label} handbook`];
      if (entry.topic === "right-of-way") {
        if (state.rightOfWayCase) return [state.rightOfWayCase, `Review the ${label} right-of-way case`];
        return reading;
      }
      if (entry.topic === "score") {
        return state.scoreUrl
          ? [state.scoreUrl, `Check the ${label} score rule`]
          : [state.checklistUrl, `Check the ${label} applicant path`];
      }
      if (entry.topic === "road-signs" || entry.topic === "regulatory-signs") {
        return [state.signsUrl, `Open ${label} sign practice`];
      }
      if (entry.topic === "documents" || entry.topic === "documents-appointment" || entry.topic === "course-exam-permit") {
        if (entry.state === "florida") {
          return entry.topic === "course-exam-permit"
            ? ["florida-class-e-knowledge-exam-tlsae.html#florida-course-path", "Check Florida course steps"]
            : ["florida-dmv-permit-documents-checklist.html#florida-document-route", "Check Florida documents"];
        }
        return [state.checklistUrl, state.checklistAvailable === "true"
          ? `Open the ${label} checklist`
          : `Check ${label} permit steps`];
      }
      if (!entry.topic) return [state.practiceUrl, `Review ${label} rules`];
      return reading;
    };

    const renderLinks = () => {
      const option = selectedState();
      if (!option) return;
      if (stateLabel) stateLabel.textContent = option.dataset.stateLabel || option.textContent.trim();
      if (rule) rule.textContent = option.dataset.rule || "Confirm with official source.";
      if (source) source.href = option.dataset.sourceUrl || "#";
      if (practice) {
        const [href, label] = reviewFor({ state: option.value });
        setPlanDestination(practice, href);
        practice.textContent = label;
      }
      setPlanDestination(signs, option.dataset.signsUrl);
      if (plan) {
        const planParams = new URLSearchParams({ state: option.value });
        const days = params.get("days");
        const focus = params.get("focus");
        if (DMV_STUDY_DAYS.includes(days)) planParams.set("days", days);
        if (DMV_STUDY_FOCUS.has(focus)) planParams.set("focus", focus);
        setPlanDestination(plan, `dmv-permit-test-study-plan.html?${planParams}#study-plan`);
      }
      if (checklist) {
        setPlanDestination(checklist, option.dataset.checklistUrl);
        checklist.textContent = option.dataset.checklistLabel;
      }
    };

    const renderReview = initSignReview(tool, () => render());
    const render = () => {
      const { review } = renderReview({ state: stateSelect.value, days: params.get("days"), focus: params.get("focus") });
      if (stateAvailable()) renderLinks();
      if (saveStatus) saveStatus.hidden = storageAvailable;
      if (totalLabel) totalLabel.textContent = storageAvailable ? "Personal notes" : "Notes in this tab";
      if (total) total.textContent = String(entries.length);
      const option = selectedState();
      if (topLabel && option) topLabel.textContent = `Top ${option.dataset.stateLabel} weak area`;
      const counts = new Map();
      for (const entry of entries) {
        if (entry.state === option?.value) counts.set(entry.topicLabel, (counts.get(entry.topicLabel) || 0) + 1);
      }
      const strongest = [...counts].sort((a, b) => b[1] - a[1])[0];
      if (topTopic) topTopic.textContent = strongest ? strongest[0] : "None yet";
      if (next) {
        next.textContent = strongest
          ? `Review ${strongest[0]} before your next practice session.`
          : review ? "Review the saved sign questions above. Add a note for any state rule you want to remember."
          : "Add a note about a rule you missed in this state.";
      }

      if (!list) return;
      if (!entries.length) {
        list.innerHTML = "<p>No personal notes yet. Add a note above to remember a rule.</p>";
        return;
      }

      list.innerHTML = entries
        .map((entry, index) => {
          const [href, label] = reviewFor(entry);
          return `<article>
            <div>
              <span>${escapeHtml(entry.stateLabel || "Selected state")} · ${escapeHtml(entry.topicLabel || "Review topic")}</span>
              <strong>${escapeHtml(entry.prompt)}</strong>
              <p>${escapeHtml(entry.fix || "Add the correct rule before your next review round.")}</p>
            </div>
            <div class="mistake-log-entry-actions">
              <a href="${escapeHtml(href)}">${escapeHtml(label)}</a>
              <button type="button" data-mistake-remove="${index}">Remove</button>
            </div>
          </article>`;
        })
        .join("");

      list.querySelectorAll("[data-mistake-remove]").forEach((button) => {
        const record = JSON.stringify(entries[Number(button.dataset.mistakeRemove)]);
        button.addEventListener("click", () => {
          load();
          // The row index can change in another tab; delete only the note shown on this row.
          const currentIndex = entries.findIndex(entry => JSON.stringify(entry) === record);
          if (currentIndex !== -1) {
            entries.splice(currentIndex, 1);
            save();
          }
          render();
        });
      });
    };

    form?.addEventListener("submit", (event) => {
      event.preventDefault();
      const option = selectedState();
      if (!option) return;
      const prompt = promptInput?.value.trim() || `${selectedTopicLabel()} review`;
      const fix = fixInput?.value.trim() || "";
      load();
      entries.unshift({
        state: option.value,
        stateLabel: option.dataset.stateLabel || option.textContent.trim(),
        topic: topicSelect?.value || "other",
        topicLabel: selectedTopicLabel(),
        prompt,
        fix,
        practiceUrl: option.dataset.practiceUrl || "dmv-practice.html",
        signsUrl: option.dataset.signsUrl || "road-signs-practice-test.html",
        checklistUrl: option.dataset.checklistUrl || "dmv-test-day-checklist.html",
        savedAt: Date.now(),
      });
      entries = entries.slice(0, 30);
      if (promptInput) promptInput.value = "";
      if (fixInput) fixInput.value = "";
      save();
      if (storageAvailable) trackToolEvent("mistake_note_saved");
      render();
    });

    copyButton?.addEventListener("click", async () => {
      load();
      render();
      const lines = entries.length
        ? entries.map((entry, index) => `${index + 1}. ${entry.stateLabel} - ${entry.topicLabel}: ${entry.prompt}${entry.fix ? ` | Fix: ${entry.fix}` : ""}`)
        : ["No DMV mistakes saved yet."];
      const text = `DMV mistake review plan\n${lines.join("\n")}`;
      try {
        await navigator.clipboard.writeText(text);
        copyButton.textContent = "Copied";
        window.setTimeout(() => {
          copyButton.textContent = "Copy review plan";
        }, 1400);
      } catch (error) {
        copyButton.textContent = "Copy unavailable";
        window.setTimeout(() => {
          copyButton.textContent = "Copy review plan";
        }, 1400);
      }
    });

    stateSelect?.addEventListener("change", () => {
      setDmvJourneyState(stateSelect.value, { checklistAvailable: selectedState()?.dataset.checklistAvailable === "true" });
      render();
    });
    window.addEventListener("storage", (event) => {
      if (event.key !== storageKey && event.key !== null) return;
      load();
      render();
    });
    load();
    render();
  });
}

// Only completed, unfiltered attempts at the same 10 questions are comparable.
function signBaselineResults(href) {
  const [latest, previous] = readDmvJourney().sessions.filter(row =>
    row?.fullRound === true && row.mode === "road-signs-starter" && row.href === href &&
    row.total === 10 && Number.isInteger(row.correct) && row.correct >= 0 && row.correct <= 10);
  const draft = readUnfinishedPractice(href, RECENT_PRACTICE_KEY)?.progress;
  const partial = draft?.total === 10 && Number.isInteger(draft.answered) &&
    draft.answered > 0 && draft.answered < 10 && draft.draft.scope === href &&
    draft.draft.picks?.length === draft.answered;
  const summary = partial ? `${draft.answered} of 10 answered` : latest ? `${latest.correct}/10 correct` : "Ready to start";
  let note = "Compare the same 10 questions over time. This is a practice score.";
  if (partial) note = latest ? `Last completed round: ${latest.correct}/10. Finish to compare.` : "Finish the round to see your score.";
  else if (previous) note = `Previous round: ${previous.correct}/10 on the same questions.`;
  return { summary, note, latest, previous, resume: partial ? recentPracticeHref(draft) : "" };
}

function adaptSignPlan(steps, results, review, progress, context, stateGuide) {
  const { latest, previous, resume } = results;
  const [dayOne, practice] = steps;
  const spacedReview = steps.length > 4 ? steps[2] : null;
  const [checklist] = dayOne[4];
  if (resume) {
    dayOne.splice(2, 3, "Finish your 10-sign round",
      `${results.summary}. Continue where you left off, then check your appointment and documents.`,
      [[resume, "Resume 10-sign round"], checklist]);
  } else if (latest) {
    dayOne.splice(2, 3, "Baseline complete",
      `You answered ${latest.correct} of 10 correctly. ${results.note} Check your appointment and documents.`, [checklist]);
  }

  if (latest && previous && latest.correct < previous.correct) {
    const recheck = steps.length === 3 ? steps.at(-1) : steps.at(-2);
    recheck[2] = "Check what changed before retesting";
    recheck[3] = `Your last two complete rounds went from ${previous.correct}/10 to ${latest.correct}/10. Explain a missed sign without looking at the choices. ${recheck[3]}`;
  }
  if (review) {
    const repeated = review.repeated;
    if (!repeated) return null;
    const name = repeated.sign.title;
    practice[2] = `Look again at ${name}`;
    practice[3] = `Start with ${name}. Describe the shape and symbol before choosing an answer. Explain why the closest alternative would lead to a different action.`;
    return { focus: name, reason: `You missed this question ${repeated.errors === 2 ? "twice" : `${repeated.errors} times`}. Start there on your next try.` };
  }

  const now = Date.now();
  const due = progress.filter(item => isDmvReviewDue(item.record, now))
    .sort(compareDueSigns);
  const waiting = progress.filter(item => item.record.correctStreak === 1)
    .sort((a, b) => a.record.dueAt - b.record.dueAt);
  const weekly = progress.filter(item => item.record.correctStreak >= 2).length;
  if (spacedReview && progress.length) {
    spacedReview[4] = [stateGuide, ...spacedReview[4]];
    spacedReview[3] = "Revisit the plan on two different days. Take the recall check when it opens. If nothing is due, explain a state rule from memory and verify it in the manual.";
  }
  if (due.length) {
    const first = due[0];
    const action = [signReviewHref(first.round, context, "due"), "Practice due questions"];
    practice.splice(2, 3, "Check recall before adding questions",
      `Try ${first.sign.title} without notes. Finish the due questions in this round, then return here for the next set.`, [action]);
    return { focus: "Recall check due", reason: `${due.length} sign ${due.length === 1 ? "question is" : "questions are"} due across your practice sets.` };
  }

  if (waiting.length) {
    const { sign, record } = waiting[0];
    const when = new Date(record.dueAt).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
    practice.splice(2, 3, "Leave a gap before the next recall check",
      `Give ${sign.title} a break. Work on a state rule now, then return after ${when} (local time). An immediate repeat does not count as delayed recall.`,
      [stateGuide]);
    return { focus: "Recall check scheduled", reason: `${waiting.length} awaiting a later check · ${weekly} on weekly review` };
  }

  if (weekly) {
    const improved = previous && latest.correct > previous.correct;
    practice.splice(2, 3, "Apply the rule in a different situation",
      `${improved ? "Your score rose on the same questions. " : ""}Choose one sign you recalled. Change the road layout or traffic conditions and explain whether your action would change. Verify your reasoning in the state guide.`,
      [stateGuide]);
    return { focus: "Apply what you recalled", reason: `${weekly} sign ${weekly === 1 ? "question has" : "questions have"} reached weekly review.` };
  }
  return null;
}

function initDmvStudyPlanners() {
  document.querySelectorAll("[data-dmv-study-plan]").forEach((planner) => {
    const stateSelect = planner.querySelector("[data-study-state]");
    const daysSelect = planner.querySelector("[data-study-days]");
    const weakSelect = planner.querySelector("[data-study-weak]");
    const agency = planner.querySelector("[data-study-agency]");
    const rule = planner.querySelector("[data-study-rule]");
    const focus = planner.querySelector("[data-study-focus-label]");
    const checkpoint = planner.querySelector("[data-study-checkpoint]");
    const source = planner.querySelector("[data-study-source]");
    const practice = planner.querySelector("[data-study-practice]");
    const signs = planner.querySelector("[data-study-signs]");
    const checklist = planner.querySelector("[data-study-checklist]");
    const score = planner.querySelector("[data-study-score]");
    const planList = planner.querySelector("[data-study-plan-list]");

    const baselineHref = planner.dataset.studyBaselineHref;
    const baseline = planner.querySelector("[data-study-baseline]");
    const baselineNote = planner.querySelector("[data-study-baseline-note]");
    const reason = planner.querySelector("[data-study-reason]");
    const defaultReason = reason?.textContent;
    const stateAvailable = prepareDmvStateComparison(planner, stateSelect);

    const buildSteps = (days, weak, state, data, review) => {
      const logParams = new URLSearchParams({ state, days, focus: weak });
      const logHref = `dmv-permit-test-mistake-log.html?${logParams}#mistake-log`;
      const repeatLink = [baselineHref, "Repeat the 10-sign baseline"];
      const checkLink = data.scoreUrl
        ? [data.scoreUrl, "Compare with state rule"]
        : [data.checklistUrl, "Check your applicant path"];
      const checklistLink = [data.checklistUrl, data.checklistAvailable === "true"
        ? "Open test-day checklist" : `Open ${data.checklistLabel.toLowerCase()}`];
      const readingLink = data.studySourcesUrl
        ? [data.studySourcesUrl, "Find the official study material"]
        : [data.practiceUrl, "Check a state rule"];
      const recheckStart = days === 3 ? 3 : days - 2;
      const focusEnd = days >= 14 ? 5 : recheckStart - 1;
      const signCheck = data.signTotal
        ? ` For an exam-format result, verify the sign condition: ${data.signCorrect} of ${data.signTotal} sign questions are required${data.signIncluded === "true" ? ", and those answers count in the overall score." : " in the separate sign section."}`
        : "";
      const assignments = {
        mixed: ["Pick one repeated mistake", "If you missed a sign, name it and state the action. If you missed a rule, write the situation and what you should do. Re-answer that item before starting a new set.", logHref, "Record a missed item"],
        "road-signs": ["Recall signs before reading labels", "Name each slow sign and say the driver action before revealing the explanation. Group two similar signs, then explain the difference without looking.", PICTURE_PRACTICE_PAGE + "#practice", "Practice road signs"],
        rules: ["Explain the rule you missed", "Write one missed rule as a situation and an action, then check it in the state source. Change one detail and decide whether your action stays the same.", logHref, "Record a missed rule"],
        score: ["Compare like with like", "Write down correct answers and question count. Compare only practice rounds of the same length and scope. A sign-only score is not a full knowledge-test result.", ...checkLink],
        documents: ["Resolve one missing item", "For any missing ID, residency proof or other requirement, check which substitutes the agency accepts and who must attend. Resolve it before the last day.", ...(data.checklistAvailable === "true" ? [data.sourceUrl, "Open official source"] : checklistLink)],
      };
      const [title, body, href, cta] = assignments[weak] || assignments.mixed;
      const retry = review ? [review.href, `Retry misses in ${review.label}`] : null;
      const focusTask = review ? [
        `Work on ${review.topic.toLowerCase()} first`,
        `Start with ${review.names.slice(0, 2).join(" and ")}. Cover the choices, name the visual clue and say what you would do. Then retry the questions you missed.`,
        [retry, [logHref, "View mistake log"]],
      ] : [title, body, [[href, cta]]];
      const steps = [
        [1, 1, "Check logistics and take a baseline", "Check the appointment and required documents first. Then take the 10-question sign baseline and write down one mistake you can explain after reading the feedback.", [checklistLink, [baselineHref, "Start 10 sign questions"]]],
        [2, focusEnd, ...focusTask],
      ];
      if (focusEnd + 1 < recheckStart) {
        steps.push([focusEnd + 1, recheckStart - 1, "Recall again after a break", "On two separate study days, re-answer saved mistakes without notes. Keep any item you still miss or cannot explain on your short review list.", [...(retry ? [retry] : []), [logHref, "Open mistake log"]]]);
      }
      if (days > 3) {
        steps.push([recheckStart, days - 1, "Recheck rules and signs separately",
          `Repeat the same 10 signs to check recall. Explain a state rule before revealing the answer in the guide. Keep the guide self-check separate from your quiz score.${signCheck}`,
          [repeatLink, readingLink, ...(data.scoreUrl ? [checkLink] : [])]]);
      }
      const finalReview = days === 3
        ? `Repeat the same 10 signs from day one to check recall. Check the official rule separately.${signCheck} Then confirm documents, appointment and arrival details.`
        : "Review only the items you still miss. Confirm documents, appointment and arrival details instead of starting another long session.";
      const finalLinks = days === 3
        ? [repeatLink, ...(data.scoreUrl ? [checkLink] : [[data.sourceUrl, "Check the official state source"]]), checklistLink]
        : [checklistLink];
      steps.push([days, days, "Close the remaining gaps", finalReview, finalLinks]);
      return steps;
    };

    const renderReview = initSignReview(planner, () => render());
    const render = () => {
      const context = { state: stateSelect.value, days: daysSelect.value, focus: weakSelect.value };
      const { review, progress = [] } = renderReview(context);
      if (!stateAvailable()) return;
      const selected = stateSelect?.selectedOptions?.[0];
      if (!selected || !planList) return;
      const days = Math.max(Number(daysSelect?.value) || 7, 1);
      const weak = weakSelect?.value || "mixed";
      if (agency) agency.textContent = selected.dataset.agency || "State agency";
      if (rule) rule.textContent = selected.dataset.rule || "Confirm with official source";
      if (focus) focus.textContent = DMV_STUDY_FOCUS.get(weak) || DMV_STUDY_FOCUS.get("mixed");
      if (checkpoint) checkpoint.textContent = `Day ${days}: ${selected.dataset.checklistAvailable === "true"
        ? "final checklist" : selected.dataset.checklistLabel.toLowerCase()}`;

      setPlanDestination(source, selected.dataset.sourceUrl);
      // The consolidated guides offer self-checks, not a scored mixed exam.
      const statePractice = [selected.dataset.practiceUrl, "Study state rules"];
      setPlanDestination(practice, statePractice[0]);
      setPlanDestination(signs, PICTURE_PRACTICE_PAGE + "#practice");
      setPlanDestination(checklist, selected.dataset.checklistUrl);
      if (checklist) checklist.textContent = selected.dataset.checklistLabel;
      if (score) {
        score.hidden = !selected.dataset.scoreUrl;
        if (score.hidden) score.removeAttribute("href");
        else setPlanDestination(score, selected.dataset.scoreUrl);
      }
      annotateDmvStateLink(practice, selected, "practice");
      annotateDmvStateLink(signs, selected, "road_signs");
      annotateDmvStateLink(checklist, selected, selected.dataset.checklistAvailable === "true" ? "checklist" : "permit_steps");
      annotateDmvStateLink(score, selected, "score");

      const adapt = ["mixed", "road-signs"].includes(weak);
      const priority = adapt ? review : null;
      if (priority && focus) focus.textContent = `${priority.topic} (${priority.misses} of ${priority.count} missed)`;
      const steps = buildSteps(days, weak, selected.value, selected.dataset, priority);
      const results = signBaselineResults(baselineHref);
      if (baseline) baseline.textContent = results.summary;
      if (baselineNote) baselineNote.textContent = results.note;
      if (reason) reason.textContent = priority
        ? `Start with ${priority.names.slice(0, 2).join(" and ")}. Recheck the signs you miss before moving on.`
        : defaultReason;
      if (adapt) {
        const assignment = adaptSignPlan(steps, results, priority, progress, context,
          statePractice);
        if (assignment) {
          if (focus) focus.textContent = assignment.focus;
          if (reason) reason.textContent = assignment.reason;
        }
      }
      planList.replaceChildren();
      steps.forEach(([start, end, stepTitle, stepBody, actions]) => {
        const item = document.createElement("li");
        const range = document.createElement("span");
        range.className = "eyebrow";
        range.setAttribute("data-study-range", "");
        range.textContent = start === end ? `Day ${start}` : `Days ${start}-${end}`;
        const title = document.createElement("strong");
        const body = document.createElement("span");
        const links = document.createElement("div");
        links.className = "study-plan-actions";
        title.textContent = stepTitle;
        body.textContent = stepBody;
        actions.forEach(([href, cta]) => {
          const link = document.createElement("a");
          link.href = href;
          if (href === baselineHref || href === results.resume) {
            const target = new URL(link.href);
            target.searchParams.set("state", selected.value);
            target.searchParams.set("days", String(days));
            target.searchParams.set("planFocus", weak);
            link.href = target.href;
          }
          link.textContent = cta;
          links.append(link);
        });
        item.append(range, title, body, links);
        planList.append(item);
      });
    };

    try {
      const params = new URLSearchParams(window.location.search);
      const requestedDays = params.get("days");
      if (daysSelect && DMV_STUDY_DAYS.includes(requestedDays)) daysSelect.value = requestedDays;
      const requestedFocus = params.get("focus");
      if (weakSelect && DMV_STUDY_FOCUS.has(requestedFocus)) {
        weakSelect.value = requestedFocus;
      }
    } catch (error) {
      // Use the default planner state if URL parsing is unavailable.
    }
    stateSelect?.addEventListener("change", () => {
      setDmvJourneyState(stateSelect.value, {
        checklistAvailable: stateSelect.selectedOptions[0]?.dataset.checklistAvailable === "true",
      });
      render();
    });
    [daysSelect, weakSelect].forEach(input => input?.addEventListener("change", () => {
      render();
      trackToolEvent("study_plan_adjusted", { section: input === daysSelect ? "days" : "focus" });
    }));
    render();
  });
}

function prepareDmvStateComparison(widget, stateSelect) {
  const alternative = widget.querySelector("[data-dmv-state-alternative]");
  if (!stateSelect || !alternative) return () => true;
  const details = widget.querySelectorAll("[data-dmv-state-details]");
  const explicit = normalizeDmvState(new URLSearchParams(window.location.search).get("state"));
  const requested = explicit || normalizeDmvState(readDmvJourney().state);
  if (requested) {
    const option = Array.from(stateSelect.options).find(item => item.value === requested);
    stateSelect.value = option?.value || "";
    if (!option) {
      const guide = Array.from(alternative.querySelectorAll("[data-dmv-state-guide]"))
        .find(item => item.dataset.dmvStateGuide === requested);
      if (guide) {
        const label = guide.dataset.label;
        const link = alternative.querySelector("[data-dmv-state-guide-link]");
        alternative.querySelector("h3").textContent = `${label} permit steps`;
        setPlanDestination(link, guide.dataset.permitStepsUrl);
        link.textContent = `Open ${label} permit steps`;
      }
    }
  }
  return () => {
    const available = Boolean(stateSelect.value);
    details.forEach(panel => { panel.hidden = !available; });
    alternative.hidden = available;
    return available;
  };
}

function initDmvRequirementsFinders() {
  document.querySelectorAll("[data-dmv-requirements]").forEach((widget) => {
    const stateSelect = widget.querySelector("[data-requirements-state]");
    const agency = widget.querySelector("[data-requirements-agency]");
    const stateTitle = widget.querySelector("[data-requirements-state-title]");
    const focus = widget.querySelector("[data-requirements-focus]");
    const format = widget.querySelector("[data-requirements-format]");
    const formatNote = widget.querySelector("[data-requirements-format-note]");
    const pass = widget.querySelector("[data-requirements-pass]");
    const passNote = widget.querySelector("[data-requirements-pass-note]");
    const target = widget.querySelector("[data-requirements-target]");
    const documents = widget.querySelector("[data-requirements-documents]");
    const source = widget.querySelector("[data-requirements-source]");
    const practice = widget.querySelector("[data-requirements-practice]");
    const signs = widget.querySelector("[data-requirements-signs]");
    const checklist = widget.querySelector("[data-requirements-checklist]");
    const score = widget.querySelector("[data-requirements-score]");

    const stateAvailable = prepareDmvStateComparison(widget, stateSelect);

    const render = () => {
      if (!stateAvailable()) return;
      const option = stateSelect?.selectedOptions?.[0];
      if (!option) return;
      const stateName = option.textContent.trim();
      if (agency) agency.textContent = option.dataset.agency || "State agency";
      if (stateTitle) stateTitle.textContent = `${stateName} permit-test requirements`;
      if (focus) focus.textContent = option.dataset.focus || "Use the official source for the final test-day details.";
      if (format) format.textContent = option.dataset.format || "Confirm with official source";
      if (formatNote) formatNote.textContent = option.dataset.formatText || (option.dataset.source ? `Source context: ${option.dataset.source}` : "");
      if (pass) pass.textContent = option.dataset.pass || "Confirm with official source";
      if (passNote) passNote.textContent = option.dataset.passText || "Passing rules can change. Open the official source before test day.";
      if (target) target.textContent = option.dataset.mixedPracticeUrl
        ? option.dataset.practiceTarget || "See the target on the practice page"
        : "No full mixed practice set here";
      if (documents) documents.textContent = option.dataset.documents || "Confirm accepted documents with the official source.";
      if (source) {
        source.href = option.dataset.sourceUrl || "#";
        source.textContent = option.dataset.sourceLabel || "Official source";
      }
      if (practice) {
        practice.hidden = !option.dataset.mixedPracticeUrl;
        if (option.dataset.mixedPracticeUrl) {
          practice.href = option.dataset.mixedPracticeUrl;
          annotateDmvStateLink(practice, option, "practice");
        }
      }
      if (signs) {
        signs.href = option.dataset.signUrl || signs.href;
        annotateDmvStateLink(signs, option, "road_signs");
      }
      if (checklist) {
        checklist.href = option.dataset.checklistUrl || checklist.href;
        annotateDmvStateLink(checklist, option, "checklist");
      }
      if (score) {
        score.href = option.dataset.scoreUrl || score.href;
        annotateDmvStateLink(score, option, "score");
      }
    };

    stateSelect?.addEventListener("change", render);
    render();
    if (!stateSelect) return;
    widget.querySelectorAll("[data-requirements-interactive]").forEach(panel => { panel.hidden = false; });
    const fallback = widget.querySelector("[data-requirements-fallback]");
    if (fallback) fallback.hidden = true;
  });
}

function initDmvScoreCalculators() {
  const formatPercent = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 2 });
  document.querySelectorAll("[data-dmv-score-calculator]").forEach((widget) => {
    const stateSelect = widget.querySelector("[data-score-state]");
    const agency = widget.querySelector("[data-score-agency]");
    const rule = widget.querySelector("[data-score-rule]");
    const note = widget.querySelector("[data-score-note]");
    const source = widget.querySelector("[data-score-source]");
    const practice = widget.querySelector("[data-score-practice]");
    const testDayLink = widget.querySelector("[data-score-checklist]");
    const questions = widget.querySelector("[data-score-questions]");
    const correctNeeded = widget.querySelector("[data-score-correct]");
    const miss = widget.querySelector("[data-score-miss]");
    const correctInput = widget.querySelector("[data-score-input-correct]");
    const totalInput = widget.querySelector("[data-score-input-total]");
    const correctLabel = widget.querySelector("[data-score-correct-label]");
    const totalLabel = widget.querySelector("[data-score-total-label]");
    const lengthLabel = widget.querySelector("[data-score-length-label]");
    const lengthNote = widget.querySelector("[data-score-length-note]");
    const sectionBox = widget.querySelector("[data-score-section]");
    const sectionInput = widget.querySelector("[data-score-section-correct]");
    const sectionLabel = widget.querySelector("[data-score-section-label]");
    const sectionNote = widget.querySelector("[data-score-section-note]");
    const useOfficial = widget.querySelector("[data-score-use-official]");
    const scoreForm = widget.querySelector("form.score-panel");
    const countAnswer = widget.querySelector("[data-score-count-answer]");
    const percent = widget.querySelector("[data-score-percent]");
    const status = widget.querySelector("[data-score-status]");
    const message = widget.querySelector("[data-score-message]");
    const nextStep = widget.querySelector("[data-score-next]");
    const nextTitle = widget.querySelector("[data-score-next-title]");
    const nextCopy = widget.querySelector("[data-score-next-copy]");
    const nextLink = widget.querySelector("[data-score-next-link]");
    let scoreChecked = false;

    const currentOption = () => stateSelect?.value ? stateSelect.selectedOptions[0] : undefined;
    const stateAvailable = prepareDmvStateComparison(widget, stateSelect);

    const thresholdFor = (option, total) => {
      const officialQuestions = Number(option?.dataset.questions) || 0;
      const officialCorrect = Number(option?.dataset.correct) || 0;
      const requiredPercent = Number(option?.dataset.percent) || 0;
      if (officialQuestions && officialCorrect && total === officialQuestions) return officialCorrect;
      if (officialQuestions && officialCorrect) return Math.ceil((total * officialCorrect) / officialQuestions);
      if (requiredPercent) return Math.ceil((total * requiredPercent) / 100);
      if (officialCorrect) return officialCorrect;
      return total;
    };

    const renderScore = () => {
      const option = currentOption();
      if (!option) return;
      const total = Number(totalInput?.value);
      const correct = Number(correctInput?.value);
      const validTotal = totalInput?.value.trim() !== "" && Number.isInteger(total) && total >= 1 && total <= 100;
      const validCorrect = correctInput?.value.trim() !== "" && Number.isInteger(correct) && correct >= 0 && correct <= total;
      const sectionQuestions = Number(option.dataset.sectionQuestions) || 0;
      const sectionNeeded = Number(option.dataset.sectionCorrect) || 0;
      const separateRule = sectionQuestions > 0;
      const signsIncluded = option.dataset.sectionIncluded === "true";
      const variableSections = separateRule && !signsIncluded && !option.dataset.questions;
      const primaryTopic = option.dataset.primaryTopic;
      const minimum = Number(option.dataset.minimumQuestions) || 0;
      const belowMinimum = validTotal && total < minimum;
      const minimumNote = belowMinimum
        ? `This is below the ${minimum}-question minimum and is practice math only.`
        : `${minimum} is the minimum, not a fixed length. Use the count shown for your actual exam.`;
      const fixedLength = minimum ? 0 : Number(option.dataset.questions);
      const officialLength = validTotal && fixedLength > 0 && total === fixedLength;
      const scaledLength = validTotal && fixedLength > 0 && !officialLength;
      const needed = validTotal ? thresholdFor(option, total) : 0;
      if (countAnswer) {
        const missed = total - needed;
        const topic = primaryTopic ? ` on ${primaryTopic}` : "";
        const scope = separateRule
          ? " The road-sign requirement still applies; this only calculates the main score."
          : "";
        const estimate = minimum ? ` ${minimumNote}`
          : scaledLength
          ? " This is scaled practice math, not the official test format."
          : !option.dataset.questions ? " Confirm your current test length with the state." : "";
        countAnswer.hidden = !validTotal;
        countAnswer.textContent = validTotal
          ? `For ${total} ${total === 1 ? "question" : "questions"}${topic}: need ${needed} correct; can miss up to ${missed}.${scope}${estimate}`
          : "";
      }
      const checkSection = separateRule && (officialLength || variableSections);
      const sectionValue = sectionInput?.value.trim() || "";
      const sectionCorrect = Number(sectionValue);
      const sectionKnown = checkSection && sectionValue !== "";
      const noTotal = totalInput?.value.trim() === "" && !totalInput.validity.badInput;
      const signOnly = sectionKnown && !signsIncluded && correctInput?.value.trim() === ""
        && !correctInput.validity.badInput && (validTotal || variableSections && noTotal);
      if (sectionBox) sectionBox.hidden = !checkSection;
      if (sectionInput) sectionInput.max = String(sectionQuestions);
      if (sectionLabel) sectionLabel.textContent = `Road signs correct (out of ${sectionQuestions})`;
      if (sectionNote) {
        sectionNote.textContent = signsIncluded
          ? `Need at least ${sectionNeeded} of ${sectionQuestions} signs correct, included in the total above.`
          : `Need at least ${sectionNeeded} of ${sectionQuestions} signs correct in the separate section. ${variableSections
            ? "Leave both knowledge fields blank if you only took signs."
            : `Leave the ${primaryTopic} score blank if you only took signs.`}`;
      }

      totalInput?.setAttribute("aria-invalid", String(scoreChecked && !validTotal && !signOnly));
      correctInput?.setAttribute("aria-invalid", String(scoreChecked && !validCorrect && !signOnly));
      sectionInput?.setAttribute("aria-invalid", "false");
      const invalidScore = (text) => {
        if (percent) percent.textContent = "--";
        if (status) status.textContent = "Check the question counts";
        if (message) message.textContent = text;
        if (nextStep) nextStep.hidden = true;
        return null;
      };
      if ((!validTotal || !validCorrect) && !signOnly) {
        if (scoreChecked) {
          return invalidScore("Enter a whole-number total from 1 to 100 and a correct-answer count from 0 to that total.");
        }
        if (percent) percent.textContent = "--";
        if (status) status.textContent = "Enter your practice score.";
        if (message) message.textContent = "";
        if (nextStep) nextStep.hidden = true;
        return null;
      }
      if (checkSection && (sectionInput?.validity.badInput ||
          (sectionKnown && (!Number.isInteger(sectionCorrect) || sectionCorrect < 0 || sectionCorrect > sectionQuestions)))) {
        sectionInput?.setAttribute("aria-invalid", "true");
        return invalidScore(`Enter a whole-number road-sign score from 0 to ${sectionQuestions}.`);
      }
      // New York's sign answers are part of, not additional to, the overall score.
      if (sectionKnown && signsIncluded
          && (sectionCorrect > correct || correct - sectionCorrect > total - sectionQuestions)) {
        sectionInput?.setAttribute("aria-invalid", "true");
        return invalidScore("The road-sign score and overall score do not match. Include the sign answers in the total correct count.");
      }

      const pct = formatPercent.format(signOnly ? sectionCorrect / sectionQuestions : correct / total);
      const gap = signOnly ? 0 : Math.max(0, needed - correct);
      const sectionGap = sectionKnown ? Math.max(0, sectionNeeded - sectionCorrect) : 0;
      const incomplete = separateRule && (!checkSection || !sectionKnown);
      const outcome = gap || sectionGap ? "below_target" : incomplete ? "section_unverified" : "target_met";
      const scoreLabel = signOnly ? " on signs" : primaryTopic ? ` on ${primaryTopic}` : separateRule ? " overall" : "";
      if (percent) percent.textContent = `${pct}${scoreLabel}`;
      if (status) {
        const cushion = correct - needed;
        const target = belowMinimum || scaledLength ? "the scaled practice target" : "the selected state target";
        status.textContent = gap
          ? `${gap} more correct answer${gap === 1 ? "" : "s"} needed`
          : sectionGap
            ? `${sectionGap} more road-sign answer${sectionGap === 1 ? "" : "s"} needed`
          : signOnly
            ? "Road-sign target met; one section not checked"
            : incomplete
              ? scaledLength ? "Scaled practice target met; road-sign rule not checked" : "Score target met; road-sign rule not checked"
              : variableSections ? "Practice scores meet both thresholds"
                : cushion > 0 ? `Above ${target}` : `Meets ${target}`;
      }
      if (message) {
        const stateName = option.dataset.state || option.textContent.trim();
        const ruleText = option.dataset.rule || "the official passing rule";
        if (gap) {
          message.textContent = `${stateName} target: ${ruleText}. For a ${total}-question practice round, aim for at least ${needed} correct.`;
        } else {
          const cushion = correct - needed;
          message.textContent = `${stateName} target met for this practice length. Cushion: ${cushion} question${cushion === 1 ? "" : "s"} above the target.`;
        }
        if (separateRule) {
          const sectionMessage = !checkSection
            ? "This custom-length round only checks the practice percentage. Use the official section length and enter the road-sign score to check both conditions."
            : !sectionKnown
              ? "Enter the road-sign score before treating the full practice result as meeting both conditions."
              : `Road signs: ${sectionCorrect} of ${sectionQuestions} correct; at least ${sectionNeeded} required.`;
          const primary = signOnly ? `No ${primaryTopic} score entered.` :
            `${primaryTopic ? primaryTopic[0].toUpperCase() + primaryTopic.slice(1) : "Overall"}: ${correct} of ${total} correct; ${needed} needed.`;
          const lengthContext = variableSections && !signOnly
            ? " The knowledge comparison uses the count you entered, not a verified official length."
            : "";
          message.textContent = `${stateName}. ${primary} ${sectionMessage}${lengthContext}`;
        } else if (minimum) {
          message.textContent += ` ${minimumNote}`;
        } else if (!officialLength && option.dataset.questions) {
          message.textContent += " This is scaled to your practice length, not an official-format score.";
        }
      }
      if (nextStep) nextStep.hidden = !scoreChecked;
      if (nextTitle && nextCopy && nextLink) {
        const stateName = option.dataset.state || option.textContent.trim();
        const needsPractice = belowMinimum || outcome !== "target_met";
        const hasPermitGuide = option.dataset.testDayIsPermitGuide === "true";
        let nextPath = needsPractice ? "practice" : "checklist";
        nextTitle.textContent = needsPractice
          ? `Review ${stateName} rules and signs separately`
          : hasPermitGuide ? `Review the ${stateName} permit steps` : "Turn this result into a final readiness check";
        nextCopy.textContent = needsPractice
          ? "Use the sign self-check for visual decisions and the official handbook for the rest of the exam."
          : hasPermitGuide ? "A practice result is not an official pass or a permit. Check the required steps before your visit."
            : "Review the official source and test-day details before relying on one practice score.";
        delete nextLink.dataset.routeFragment;
        delete nextLink.dataset.routeQuery;
        nextLink.href = needsPractice
          ? option.dataset.practiceUrl || nextLink.href
          : option.dataset.checklistUrl || nextLink.href;
        nextLink.textContent = needsPractice
          ? "Open road-sign practice"
          : hasPermitGuide && option.dataset.testDayLabel ? option.dataset.testDayLabel : "Open test-day checklist";
        if (belowMinimum) {
          nextTitle.textContent = `Try a longer ${stateName} practice round`;
          nextCopy.textContent = `A round below ${minimum} questions is not a full knowledge test. Use a longer set before comparing your preparation with the written test.`;
          if (option.dataset.officialPracticeUrl) {
            nextCopy.textContent = `A round below ${minimum} questions is not a full knowledge test. Use the official study questions to cover road rules and signs.`;
            nextLink.href = option.dataset.officialPracticeUrl;
            nextLink.textContent = `Open ${stateName} study questions`;
          }
        } else if (gap && officialLength && !separateRule && option.dataset.officialPracticeUrl) {
          nextTitle.textContent = `Practice ${stateName} rules and signs next`;
          nextCopy.textContent = "Use the agency's sample to review driving rules and road signs. This is study practice, not an official retake.";
          nextLink.href = option.dataset.officialPracticeUrl;
          nextLink.textContent = `Open ${option.dataset.agency} sample practice`;
        } else if (scaledLength) {
          nextTitle.textContent = primaryTopic ? `Practice ${primaryTopic} in the state format` : "Compare with the state test format";
          const sample = option.dataset.officialPracticeUrl;
          nextCopy.textContent = primaryTopic
            ? `Review ${primaryTopic} with the state material. This round cannot check the separate road-sign requirement.`
            : `This round does not match the ${fixedLength}-question format. Check the state guidance before treating it as evidence of readiness.`;
          nextLink.href = sample || option.dataset.sourceUrl;
          nextLink.textContent = sample ? `Open ${option.dataset.agency} sample practice` : `Check ${stateName} test information`;
          nextPath = "practice";
        }
        if (checkSection && sectionGap > 0) {
          nextTitle.textContent = "Review the road signs you missed";
          nextCopy.textContent = gap
            ? `The ${primaryTopic || "overall"} score also needs work. Raising it will not replace the separate sign requirement.`
            : "Use sign practice to learn the images and their meanings. This drill is not the official scoring section.";
          nextLink.href = option.dataset.signUrl;
          nextLink.textContent = `Open ${stateName} road-sign practice`;
          nextPath = "road_signs";
        } else if (checkSection && option.dataset.officialPracticeUrl && (gap || signOnly)) {
          nextTitle.textContent = gap ? `Review ${primaryTopic}` : `Practice ${primaryTopic} next`;
          nextCopy.textContent = sectionKnown
            ? "The sign target is met. Use official sample material for the other section; one section cannot make up for the other."
            : "Review the section that is below target. Enter your sign score when you have it to check the other requirement.";
          nextLink.href = option.dataset.officialPracticeUrl;
          nextLink.textContent = `Open ${option.dataset.agency} sample practice`;
          nextPath = "practice";
        } else if (checkSection && !sectionKnown && !gap) {
          nextTitle.textContent = "Check the missing road-sign score";
          nextCopy.textContent = "The score above reaches its target, but there is not enough information to check the road-sign rule.";
          nextLink.href = "#score-section-correct";
          nextLink.textContent = "Enter the road-sign score";
          nextPath = "";
        }
        if (nextPath) {
          annotateDmvStateLink(nextLink, option, nextPath);
        } else {
          delete nextLink.dataset.dmvStateLink;
          delete nextLink.dataset.dmvState;
          delete nextLink.dataset.dmvPath;
        }
      }
      // A sign-only comparison has no whole-round count to send as dmv_score_checked.
      return signOnly ? null : { outcome, sectionCorrect: sectionKnown ? sectionCorrect : null };
    };

    const renderState = () => {
      if (!stateAvailable()) return;
      const option = currentOption();
      if (!option) return;
      const officialQuestions = option.dataset.questions || "";
      const officialCorrect = option.dataset.correct || "";
      const minimum = option.dataset.minimumQuestions;
      if (correctLabel) correctLabel.textContent = option.dataset.primaryScoreLabel || "Practice correct";
      if (totalLabel) totalLabel.textContent = option.dataset.primaryTotalLabel || "Practice total";
      const separateSections = Number(option.dataset.sectionQuestions) > 0 && option.dataset.sectionIncluded !== "true";
      if (lengthLabel) lengthLabel.textContent = minimum ? "Minimum written-test length"
        : separateSections ? option.dataset.primaryTotalLabel : "Official length";
      if (lengthNote) lengthNote.textContent = separateSections
        ? officialQuestions ? "Length of this section only. The road-sign section has its own passing requirement."
          : "Enter your actual knowledge question count. Road signs have a separate requirement."
        : minimum ? "The actual test length may be longer."
          : "Questions on the state knowledge test when the source gives a fixed number.";
      if (sectionInput) sectionInput.value = "";
      if (agency) agency.textContent = option.dataset.agency || "State agency";
      if (rule) rule.textContent = option.dataset.rule || "Confirm with official source";
      if (note) note.textContent = option.dataset.note || "Use the official source for the final passing rule.";
      if (questions) questions.textContent = minimum ? `${minimum}+` : officialQuestions || "Use source";
      if (correctNeeded) correctNeeded.textContent = minimum ? `${option.dataset.percent}%`
        : officialCorrect || (option.dataset.rule || "Use source");
      if (miss) miss.textContent = option.dataset.miss || "Confirm with official source";
      if (source) {
        source.href = option.dataset.sourceUrl || "#";
        source.textContent = option.dataset.sourceLabel || "Official source";
      }
      if (practice) {
        setPlanDestination(practice, option.dataset.practiceUrl);
        practice.textContent = "Road-sign practice";
        annotateDmvStateLink(practice, option, "practice");
      }
      if (testDayLink) {
        setPlanDestination(testDayLink, option.dataset.checklistUrl);
        testDayLink.textContent = option.dataset.testDayLabel || "Test-day checklist";
        annotateDmvStateLink(testDayLink, option, "checklist");
      }
      if (totalInput) totalInput.value = "";
      if (correctInput) correctInput.value = "";
      if (useOfficial) {
        useOfficial.disabled = !officialQuestions;
        useOfficial.textContent = minimum ? `Example: ${minimum} questions`
          : officialQuestions ? `Fill ${officialQuestions} questions` : "Enter your own total";
      }
      renderScore();
    };

    stateSelect?.addEventListener("change", () => {
      scoreChecked = false;
      renderState();
      trackToolEvent("study_state_change", {
        state: stateSelect.value,
        surface: "dmv_score_calculator",
      });
    });
    const editScore = () => {
      scoreChecked = false;
      renderScore();
    };
    correctInput?.addEventListener("input", editScore);
    totalInput?.addEventListener("input", editScore);
    sectionInput?.addEventListener("input", editScore);
    useOfficial?.addEventListener("click", () => {
      const option = currentOption();
      const officialQuestions = Number(option?.dataset.questions) || 0;
      if (officialQuestions && totalInput) totalInput.value = String(officialQuestions);
      editScore();
    });
    scoreForm?.addEventListener("submit", (event) => {
      event.preventDefault();
      scoreChecked = true;
      const result = renderScore();
      if (!result) return;
      const option = currentOption();
      trackToolEvent("dmv_score_checked", {
        state: option?.value || "unknown",
        practice_correct: Number(correctInput?.value) || 0,
        practice_total: Number(totalInput?.value) || 0,
        result: result.outcome,
        road_sign_correct: result.sectionCorrect,
      });
    });
    nextLink?.addEventListener("click", () => {
      trackToolEvent("study_next_step_click", {
        state: currentOption()?.value || "unknown",
        surface: "dmv_score_calculator",
        target: analyticsPathFromHref(nextLink.href),
      });
    });
    renderState();
    if (!stateSelect || !scoreForm || !totalInput || !correctInput) return;
    widget.querySelectorAll("[data-score-interactive]").forEach((controls) => { controls.hidden = false; });
    const fallback = widget.querySelector("[data-score-fallback]");
    if (fallback) fallback.hidden = true;
  });
}

function initDmvChecklists() {
  document.querySelectorAll("[data-dmv-checklist]").forEach((widget) => {
    const stateSelect = widget.querySelector("[data-dmv-checklist-state]");
    const manualLabel = widget.querySelector("[data-dmv-manual-label]");
    const examFormat = widget.querySelector("[data-dmv-exam-format]");
    const focusArea = widget.querySelector("[data-dmv-focus-area]");
    const agencyName = widget.querySelector("[data-dmv-agency-name]");
    const documentHint = widget.querySelector("[data-dmv-document-hint]");
    const appointmentHint = widget.querySelector("[data-dmv-appointment-hint]");
    const retakeHint = widget.querySelector("[data-dmv-retake-hint]");
    const manualLink = widget.querySelector("[data-dmv-manual-link]");
    const permitLink = widget.querySelector("[data-dmv-permit-link]");
    const signLink = widget.querySelector("[data-dmv-sign-link]");
    const scoreLink = document.querySelector("[data-checklist-score-link]");
    const score = widget.querySelector("[data-dmv-ready-score]");
    const message = widget.querySelector("[data-dmv-ready-message]");
    const nextStep = widget.querySelector("[data-dmv-next-step]");
    const resetButton = widget.querySelector("[data-dmv-checklist-reset]");
    const copyButton = widget.querySelector("[data-dmv-copy-checklist]");
    const printButton = widget.querySelector("[data-dmv-print-checklist]");
    const printPlan = widget.nextElementSibling?.matches("[data-dmv-print-plan]") ? widget.nextElementSibling : null;
    const checks = Array.from(widget.querySelectorAll("[data-dmv-check]"));
    const packType = widget.querySelector("[data-dmv-pack-type]");
    const packAgency = widget.querySelector("[data-dmv-pack-agency]");
    const packTitle = widget.querySelector("[data-dmv-pack-title]");
    const packSummary = widget.querySelector("[data-dmv-pack-summary]");
    const packOfficial = widget.querySelector("[data-dmv-pack-official]");
    const packNext = widget.querySelector("[data-dmv-pack-next]");
    const copyPackButton = widget.querySelector("[data-dmv-copy-pack]");
    const resetPackButton = widget.querySelector("[data-dmv-reset-pack]");
    const packRows = Array.from(widget.querySelectorAll("[data-dmv-pack-row]"));
    const packItems = Array.from(widget.querySelectorAll("[data-dmv-pack-item]"));
    const controls = Array.from(widget.querySelectorAll("[data-dmv-checklist-controls]"));
    const fallbacks = widget.querySelectorAll("[data-dmv-checklist-fallback]");
    const alternative = widget.querySelector("[data-dmv-checklist-alternative]");
    const lastStateKey = "tdt-dmv-test-day:last-state";
    const unsavedMarks = new Map();

    const storageKey = () => `tdt-dmv-test-day:${stateSelect?.value || "default"}`;
    const documentPackStorageKey = () => `tdt-dmv-document-pack:${stateSelect?.value || "default"}:${packType?.value || "default"}`;

    const readMarks = (key) => {
      if (unsavedMarks.has(key)) return new Set(unsavedMarks.get(key));
      try {
        const saved = JSON.parse(window.localStorage.getItem(key) || "null");
        return new Set(Array.isArray(saved?.checked) ? saved.checked.filter(value => typeof value === "string") : []);
      } catch {
        return new Set();
      }
    };
    const applyMarks = (items, marks) => {
      items.forEach(item => { item.checked = marks.has(item.value); });
    };
    const writeMarks = (key, items, marks) => {
      try {
        window.localStorage.setItem(key, JSON.stringify({ checked: [...marks], updatedAt: Date.now() }));
        unsavedMarks.delete(key);
      } catch {
        unsavedMarks.set(key, marks);
      }
      applyMarks(items, marks);
    };
    const rememberChecklistState = () => {
      try {
        window.localStorage.setItem(lastStateKey, stateSelect.value);
      } catch {
        // The current route works without storage.
      }
    };
    const changeMark = (key, items, item) => {
      rememberChecklistState();
      const marks = readMarks(key);
      if (item.checked) marks.add(item.value);
      else marks.delete(item.value);
      writeMarks(key, items, marks);
    };

    const selectedOption = () => stateSelect?.selectedOptions?.[0];
    const selectedPackType = () => packType?.selectedOptions?.[0];
    const visiblePackItems = () => packItems.filter((item) => !item.closest("[data-dmv-pack-row]")?.hidden);
    const isFirstPermit = () => ["first-permit", "minor"].includes(packType?.value);
    const packDetail = (option, applicant) => isFirstPermit() && option?.dataset.firstPermitSourceUrl
      ? option.dataset.firstPermitDetail || "Use the official first-permit steps to confirm what to bring to the licensing center."
      : applicant?.dataset.packDetail;
    const documentSource = (option = selectedOption()) => {
      if (packType?.value === "real-id" && option?.dataset.realIdUrl) {
        return { url: option.dataset.realIdUrl, label: "official REAL ID document requirements" };
      }
      if (isFirstPermit() && option?.dataset.firstPermitSourceUrl) {
        return { url: option.dataset.firstPermitSourceUrl, label: "official first-permit steps" };
      }
      return { url: option?.dataset.manualUrl || "", label: option?.dataset.manualLabel || "official source" };
    };
    const itemLabel = (item) => item.closest("label")?.querySelector("strong")?.textContent || item.value;
    const packSummaryLines = () => {
      const visible = visiblePackItems();
      const ready = visible.filter((item) => item.checked);
      const open = visible.filter((item) => !item.checked);
      return [
        "Ready:",
        ...(ready.length ? ready.map((item) => `- ${itemLabel(item)}`) : ["- Nothing marked ready yet"]),
        "",
        "Still to confirm:",
        ...(open.length ? open.map((item) => `- ${itemLabel(item)}`) : ["- All visible document checks are marked ready"]),
      ];
    };

    const preparePrintPlan = () => {
      const option = selectedOption();
      if (!printPlan || !option || !controls.some(panel => !panel.hidden)) return;
      refreshMarks();
      const field = (name) => printPlan.querySelector(`[data-dmv-print-${name}]`);
      const setText = (name, value) => {
        const target = field(name);
        if (target) target.textContent = value || "";
      };
      const setItems = (name, countName, items) => {
        const list = field(name);
        if (!list) return;
        list.replaceChildren(...items.map((item) => {
          const row = document.createElement("li");
          const box = document.createElement("span");
          box.className = "dmv-print-box";
          box.setAttribute("aria-hidden", "true");
          box.textContent = item.checked ? "X" : "";
          row.append(box, itemLabel(item));
          return row;
        }));
        const ready = items.filter((item) => item.checked).length;
        setText(countName, `${ready} of ${items.length} marked ready`);
      };
      const applicant = selectedPackType();
      const permitPath = !applicant || isFirstPermit();
      setText("title", `${option.textContent.trim()} DMV test-day plan`);
      setText("format", permitPath ? option.dataset.format
        : "Use the permit-test checks only if your state requires a knowledge test for this visit.");
      const official = field("source");
      if (official) {
        const { url, label } = documentSource(option);
        official.href = url || "#";
        official.textContent = url || label;
      }
      setItems("checks", "check-count", checks);
      const documents = visiblePackItems();
      const pack = field("pack");
      if (pack) pack.hidden = !documents.length;
      setText("pack-title", applicant?.textContent.trim() || "Document pack");
      setText("pack-detail", packDetail(option, applicant));
      setItems("pack-items", "pack-count", documents);
      const notes = field("notes");
      if (notes) notes.hidden = !permitPath;
      setText("documents", option.dataset.documents);
      setText("appointment", option.dataset.appointment);
      setText("retake", option.dataset.retake);
      document.body.classList.add("dmv-checklist-print-ready");
    };

    const setStateIfAvailable = (rawValue) => {
      if (!stateSelect || !rawValue) return false;
      const requested = String(rawValue).trim().toLowerCase().replace(/\s+/g, "-");
      const match = Array.from(stateSelect.options).find((option) => {
        const optionLabel = option.textContent.trim().toLowerCase().replace(/\s+/g, "-");
        return option.value === requested || optionLabel === requested;
      });
      if (!match) return false;
      stateSelect.value = match.value;
      return true;
    };

    const render = () => {
      const checkedCount = checks.filter((check) => check.checked).length;
      const total = checks.length || 1;
      const percent = Math.round((checkedCount / total) * 100);
      const firstOpen = checks.find((check) => !check.checked);
      const firstLabel = firstOpen?.closest("label")?.querySelector("strong")?.textContent || "";

      if (score) score.textContent = `${percent}%`;
      if (message) {
        if (percent === 100) {
          message.textContent = "Main checklist marked. Check your document pack and verify eligibility with the state.";
        } else if (percent >= 70) {
          message.textContent = "Close to ready. Finish the remaining logistics and weak-area checks before test day.";
        } else if (percent >= 35) {
          message.textContent = "Partly ready. Use the state practice and sign review links before relying on this score.";
        } else {
          message.textContent = "Start with the official source, then complete one practice round before test day.";
        }
      }
      if (nextStep) {
        nextStep.textContent = firstLabel ? `Next: ${firstLabel}` : "All checklist items are marked ready.";
      }
    };

    const loadDocumentPack = () => applyMarks(packItems, readMarks(documentPackStorageKey()));

    const renderDocumentPack = () => {
      if (!packItems.length) return;
      const option = selectedOption();
      const typeOption = selectedPackType();
      const type = packType?.value || "default";

      const inScope = (row) => !(row.dataset.excludedStates || "").split(" ").includes(option?.value)
        && (row.dataset.scopes || "all").split(/\s+/).some((scope) => scope === "all" || scope === type);
      const applicableStateRows = new Set(packRows.filter((row) =>
        row.dataset.state && row.dataset.state === option?.value && inScope(row)));
      const replaced = new Set(Array.from(applicableStateRows, (row) => row.dataset.replaces).filter(Boolean));
      packRows.forEach((row) => {
        row.hidden = row.dataset.state ? !applicableStateRows.has(row) : !inScope(row) || replaced.has(row.dataset.itemId);
      });

      const visible = visiblePackItems();
      const stateName = option?.textContent?.trim() || "selected state";
      const agency = option?.dataset.agency || "State agency";
      const typeLabel = typeOption?.textContent?.trim() || "selected path";
      const typeDetail = packDetail(option, typeOption) || "Confirm the exact accepted documents with the official source.";

      if (packAgency) packAgency.textContent = agency;
      if (packTitle) packTitle.textContent = `${stateName} ${typeLabel}`;
      if (packSummary) {
        packSummary.textContent = `${visible.length} document checks for this path. ${typeDetail}`;
      }
      if (packOfficial) {
        const { url, label } = documentSource(option);
        packOfficial.href = url || "#";
        packOfficial.textContent = `Open ${label}`;
      }
      if (packNext) {
        const firstOpen = visible.find((item) => !item.checked);
        const label = firstOpen?.closest("label")?.querySelector("strong")?.textContent || "";
        packNext.textContent = label
          ? `Next document check: ${label}`
          : "All visible document checks are marked ready for this path.";
      }
    };

    const updateState = () => {
      const option = selectedOption();
      if (!option) return;
      if (manualLabel) manualLabel.textContent = option.dataset.manualLabel || "Official state source";
      if (examFormat) examFormat.textContent = option.dataset.format || "";
      if (focusArea) focusArea.textContent = option.dataset.focus ? `Review focus: ${option.dataset.focus}` : "";
      if (agencyName) agencyName.textContent = option.dataset.agency || "State agency";
      if (documentHint) documentHint.textContent = option.dataset.documents || "Confirm ID, residency, forms, and fees with the official source.";
      if (appointmentHint) appointmentHint.textContent = option.dataset.appointment || "Check appointment, payment, and arrival instructions before you leave.";
      if (retakeHint) retakeHint.textContent = option.dataset.retake || "Know what happens if you need another attempt.";
      if (manualLink) manualLink.href = option.dataset.manualUrl || "#";
      if (scoreLink) {
        const target = studyLinkTarget(scoreLink);
        target.searchParams.set("state", option.value);
        setPlanDestination(scoreLink, target.href);
      }
      if (permitLink) {
        permitLink.hidden = !option.dataset.practiceUrl;
        if (option.dataset.practiceUrl) {
          setPlanDestination(permitLink, option.dataset.practiceUrl);
          annotateDmvStateLink(permitLink, option, "practice");
        }
      }
      if (signLink) {
        setPlanDestination(signLink, option.dataset.signUrl);
        annotateDmvStateLink(signLink, option, "road_signs");
      }
      refreshMarks();
    };

    const refreshMarks = () => {
      applyMarks(checks, readMarks(storageKey()));
      render();
      loadDocumentPack();
      renderDocumentPack();
    };
    window.addEventListener("storage", event => {
      if (event.key === null || event.key === storageKey() || event.key === documentPackStorageKey()) refreshMarks();
    });
    window.addEventListener("pageshow", event => {
      if (event.persisted) refreshMarks();
    });

    stateSelect?.addEventListener("change", () => {
      rememberChecklistState();
      updateState();
    });
    checks.forEach((check) => {
      check.addEventListener("change", () => {
        changeMark(storageKey(), checks, check);
        render();
        trackToolEvent("checklist_item_toggle", {
          tool: "dmv_test_day_checklist",
          state: stateSelect?.value || "default",
          checked: check.checked,
          checked_count: checks.filter((item) => item.checked).length,
          total: checks.length,
        });
      });
    });
    resetButton?.addEventListener("click", () => {
      writeMarks(storageKey(), checks, new Set());
      render();
    });
    copyButton?.addEventListener("click", async () => {
      refreshMarks();
      const option = selectedOption();
      const checked = checks.filter((check) => check.checked);
      const open = checks.filter((check) => !check.checked);
      const lines = [
        `DMV test-day plan: ${option?.textContent?.trim() || "selected state"}`,
        `Official source: ${documentSource(option).url}`,
        "",
        "Ready:",
        ...(checked.length ? checked.map((check) => `- ${itemLabel(check)}`) : ["- Nothing marked ready yet"]),
        "",
        "Still to confirm:",
        ...(open.length ? open.map((check) => `- ${itemLabel(check)}`) : ["- All checklist items are marked ready"]),
      ];
      if (visiblePackItems().length) {
        lines.push("", `Document pack: ${selectedPackType()?.textContent.trim() || "Selected path"}`, ...packSummaryLines());
      }
      try {
        await navigator.clipboard.writeText(lines.join("\n"));
        copyButton.textContent = "Copied";
        window.setTimeout(() => {
          copyButton.textContent = "Copy plan";
        }, 1800);
      } catch (error) {
        copyButton.textContent = "Copy unavailable";
        window.setTimeout(() => {
          copyButton.textContent = "Copy plan";
        }, 1800);
      }
    });
    printButton?.addEventListener("click", () => {
      preparePrintPlan();
      window.print();
    });
    if (printPlan) window.addEventListener("beforeprint", preparePrintPlan);
    packType?.addEventListener("change", () => {
      loadDocumentPack();
      renderDocumentPack();
    });
    packItems.forEach((item) => {
      item.addEventListener("change", () => {
        changeMark(documentPackStorageKey(), packItems, item);
        renderDocumentPack();
        trackToolEvent("checklist_item_toggle", {
          tool: "dmv_document_pack",
          state: stateSelect?.value || "default",
          pack_type: packType?.value || "default",
          checked: item.checked,
          checked_count: visiblePackItems().filter((packItem) => packItem.checked).length,
          total: visiblePackItems().length,
        });
      });
    });
    resetPackButton?.addEventListener("click", () => {
      writeMarks(documentPackStorageKey(), packItems, new Set());
      renderDocumentPack();
    });
    copyPackButton?.addEventListener("click", async () => {
      refreshMarks();
      const option = selectedOption();
      const typeLabel = selectedPackType()?.textContent?.trim() || "selected path";
      const lines = [
        `DMV document pack: ${option?.textContent?.trim() || "selected state"} - ${typeLabel}`,
        `Official source: ${documentSource(option).url}`,
        "",
        ...packSummaryLines(),
      ];
      try {
        await navigator.clipboard.writeText(lines.join("\n"));
        copyPackButton.textContent = "Copied";
        window.setTimeout(() => {
          copyPackButton.textContent = "Copy document pack";
        }, 1800);
      } catch (error) {
        copyPackButton.textContent = "Copy unavailable";
        window.setTimeout(() => {
          copyPackButton.textContent = "Copy document pack";
        }, 1800);
      }
    });

    const requested = normalizeDmvState(new URLSearchParams(window.location.search).get("state"));
    const hasUrlState = setStateIfAvailable(requested);
    let hasSavedState = false;
    try {
      const lastState = window.localStorage.getItem(lastStateKey) || readDmvJourney().state;
      if (!hasUrlState) {
        hasSavedState = setStateIfAvailable(lastState);
      }
    } catch (error) {
      // Ignore storage issues and use the default state.
    }

    if (!selectedOption() || !checks.length) return;
    const openSavedChecklist = () => {
      if (alternative) alternative.hidden = true;
      updateState();
      controls.forEach(panel => { panel.hidden = false; });
      fallbacks.forEach(panel => { panel.hidden = true; });
    };
    const guideState = requested || normalizeDmvState(readDmvJourney().state);
    const guide = Array.from(alternative?.querySelectorAll("[data-dmv-checklist-guide-state]") || [])
      .find(item => item.dataset.dmvChecklistGuideState === guideState);
    if (alternative && !hasUrlState && (requested || guide)) {
      if (guide) {
        const label = guide.dataset.label;
        alternative.querySelector("h3").textContent = `${label} permit steps`;
        const link = alternative.querySelector("[data-dmv-checklist-guide-link]");
        setPlanDestination(link, guide.dataset.permitStepsUrl);
        link.textContent = `Open ${label} permit steps`;
      }
      fallbacks.forEach(panel => { panel.hidden = true; });
      alternative.hidden = false;
      const previous = selectedOption();
      stateSelect.selectedIndex = -1;
      const openSaved = alternative.querySelector("[data-dmv-checklist-open-saved]");
      if (!openSaved) return;
      openSaved.hidden = !hasSavedState;
      if (!hasSavedState) return;
      openSaved.textContent = `Open saved ${previous.textContent.trim()} checklist`;
      openSaved.addEventListener("click", () => {
        stateSelect.value = previous.value;
        changeStudyState(previous.value);
        openSavedChecklist();
        stateSelect.focus();
      }, { once: true });
      return;
    }
    openSavedChecklist();
  });
}

function initSatReviewRecords() {
  document.querySelectorAll("[data-sat-review-record]").forEach((widget) => {
    const record = widget.querySelector("textarea");
    const copy = widget.querySelector("[data-sat-review-copy]");
    const status = widget.querySelector("[data-sat-review-copy-status]");
    if (!record || !copy || !status) return;
    copy.hidden = false;
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(record.value);
        status.textContent = "Blank record copied.";
      } catch {
        record.focus();
        record.select();
        status.textContent = "Automatic copy is unavailable. Copy the selected text.";
      }
    });
  });
}

function initSatScoreCalculators() {
  document.querySelectorAll("[data-sat-score-calculator]").forEach((widget) => {
    const form = widget.querySelector("form");
    const inputs = [...form.querySelectorAll("input")];
    const total = widget.querySelector("[data-sat-total]");
    const gap = widget.querySelector("[data-sat-gap]");
    const rwNeeded = widget.querySelector("[data-sat-rw-needed]");
    const mathNeeded = widget.querySelector("[data-sat-math-needed]");
    const status = widget.querySelector("[data-sat-score-status]");
    const sectionMax = 800;
    const formatNeeded = (score) => score > sectionMax ? `${score} (over ${sectionMax})` : String(score);

    const render = (submitted = false) => {
      const invalid = inputs.filter((input) => !input.validity.valid);
      inputs.forEach((input) => {
        const showError = !input.validity.valid &&
          (submitted || input.value !== "" || input.validity.badInput);
        if (showError) input.setAttribute("aria-invalid", "true");
        else input.removeAttribute("aria-invalid");
      });
      if (invalid.length) {
        [total, gap, rwNeeded, mathNeeded].forEach((output) => { output.textContent = "--"; });
        status.textContent = submitted || invalid.some((input) => input.hasAttribute("aria-invalid"))
          ? "Use 200 to 800 for each section and 400 to 1600 for the target, in steps of 10."
          : "Enter both practice section scores and your target.";
        if (submitted) invalid[0].focus();
        return;
      }

      const [rw, math, target] = inputs.map((input) => input.valueAsNumber);
      const practiceTotal = rw + math;
      const difference = target - practiceTotal;
      const rwWithSameMath = target - math;
      const mathWithSameRw = target - rw;
      total.textContent = String(practiceTotal);
      gap.textContent = `${Math.max(difference, 0)} points`;
      rwNeeded.textContent = difference > 0 ? formatNeeded(rwWithSameMath) : "No increase";
      mathNeeded.textContent = difference > 0 ? formatNeeded(mathWithSameRw) : "No increase";
      if (rwWithSameMath > sectionMax && mathWithSameRw > sectionMax) {
        const minimum = target - sectionMax;
        const exampleRw = Math.floor(target / 2 / 10) * 10;
        const exampleMath = target - exampleRw;
        status.textContent = minimum === sectionMax
          ? `Both sections must reach ${sectionMax} for a total of ${target}. This is score arithmetic, not a prediction.`
          : `Both sections must improve. Each needs at least ${minimum}; the two scores still have to add up to ${target}. For example, ${exampleRw} in Reading and Writing plus ${exampleMath} in Math. This is a score split, not a prediction.`;
        return;
      }
      status.textContent = difference === 0
        ? "This practice total matches your target."
        : difference < 0
          ? `This practice total is ${-difference} points above your target.`
          : "Each section target assumes the other score stays the same.";
    };

    form.addEventListener("input", () => render());
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      render(true);
    });
    render();
  });
}

function initSatSuperscoreComparisons() {
  document.querySelectorAll("[data-sat-superscore]").forEach((widget) => {
    const form = widget.querySelector("form");
    const result = widget.querySelector(".sat-superscore-result");
    const sittings = Array.from(form.querySelectorAll("[data-superscore-sitting]"), (row, index) => ({
      label: `Sitting ${index + 1}`,
      inputs: Array.from(row.querySelectorAll("input")),
    }));
    const policy = form.querySelector("[data-superscore-policy]");
    const output = (name) => widget.querySelector(`[data-superscore-${name}]`);
    const single = output("single");
    const combined = output("combined");
    const singleSource = output("single-source");
    const combinedSource = output("combined-source");
    const status = output("status");
    const guidance = output("guidance");
    const format = (score) => score.toLocaleString("en-US");
    const labels = (records) => records.map(record => record.label).join(" / ");

    const render = (submitted = false) => {
      let firstError;
      const records = [];
      for (const [index, sitting] of sittings.entries()) {
        const active = index === 0 || sitting.inputs.some(input => input.value !== "" || input.validity.badInput);
        const invalid = input => active && (input.value === "" || !input.validity.valid);
        for (const input of sitting.inputs) {
          const error = invalid(input);
          if (error && (submitted || input.value !== "" || input.validity.badInput)) input.setAttribute("aria-invalid", "true");
          else input.removeAttribute("aria-invalid");
          if (error && !firstError) firstError = { input, label: sitting.label };
        }
        if (!active || sitting.inputs.some(invalid)) continue;
        const [rw, math] = sitting.inputs.map(input => input.valueAsNumber);
        records.push({ label: sitting.label, rw, math, total: rw + math });
      }
      if (firstError) {
        single.textContent = "--";
        combined.textContent = "--";
        singleSource.textContent = "";
        combinedSource.textContent = "";
        guidance.textContent = "";
        status.textContent = submitted || sittings.some(sitting => sitting.inputs.some(input => input.value !== "" || input.validity.badInput))
          ? `${firstError.label}: enter both scores, 200 to 800 in steps of 10, or leave an optional sitting blank.`
          : "Enter the two scores from sitting 1 to begin.";
        if (submitted) firstError.input.focus();
        return false;
      }

      const best = Math.max(...records.map(record => record.total));
      const rw = Math.max(...records.map(record => record.rw));
      const math = Math.max(...records.map(record => record.math));
      const gain = rw + math - best;
      const repeatedBest = records.filter(record => record.rw === rw && record.math === math);
      single.textContent = format(best);
      singleSource.textContent = labels(records.filter(record => record.total === best));
      combined.textContent = format(rw + math);
      combinedSource.textContent = `${rw} Reading and Writing (${labels(records.filter(record => record.rw === rw))}) + ${math} Math (${labels(records.filter(record => record.math === math))})`;
      status.textContent = records.length === 1 ? "One sitting entered. Add another to compare test dates."
        : gain === 0 ? "Combining the highest sections does not increase the best single-date total."
        : `Combining the sections is ${gain} points higher than your best single-date total.`;

      if (policy.value === "single") {
        guidance.textContent = "Use the single-date total for this comparison. Confirm which complete reports the college requires.";
      } else if (policy.value === "combined") {
        guidance.textContent = repeatedBest.length
          ? `One date can supply both highs: ${labels(repeatedBest)}. Confirm whether the college also requires other dates.`
          : "The highs come from different dates. If official reports are required, use complete reports that include both highs. Check whether the college also requires other dates.";
      } else {
        guidance.textContent = "Verify the college's evaluation and reporting policies before using the combined number or ordering reports.";
      }
      return true;
    };

    form.addEventListener("input", () => render());
    form.addEventListener("submit", event => {
      event.preventDefault();
      if (render(true)) result.focus();
    });
    form.addEventListener("reset", event => {
      event.preventDefault();
      sittings.forEach(sitting => sitting.inputs.forEach(input => { input.value = ""; }));
      policy.value = "unknown";
      render();
    });
    render();
  });
}

function initSatGoalPlanners() {
  document.querySelectorAll("[data-sat-goal-planner]").forEach((widget) => {
    const inputs = ["current", "target", "weeks", "hours"].map((name) => [name, widget.querySelector(`[data-goal-${name}]`)]);
    const headline = widget.querySelector("[data-goal-headline]");
    const gap = widget.querySelector("[data-goal-gap]");
    const weekly = widget.querySelector("[data-goal-weekly]");
    const totalHours = widget.querySelector("[data-goal-total-hours]");
    const nextStep = widget.querySelector("[data-goal-next-step]");
    const plan = widget.querySelector("[data-goal-plan]");
    const button = widget.querySelector("[data-goal-button]");
    const saveButton = widget.querySelector("[data-goal-save]");
    const savedStatus = widget.querySelector("[data-goal-saved-status]");
    const storageKey = "testdaytools_sat_goal_plan_v1";

    const readPlan = () => inputs.every(([, input]) => input.validity.valid)
      ? Object.fromEntries(inputs.map(([name, input]) => [name, input.valueAsNumber]))
      : null;

    const render = (track = false) => {
      const values = readPlan();
      inputs.forEach(([, input]) => {
        if (input.validity.valid) input.removeAttribute("aria-invalid");
        else input.setAttribute("aria-invalid", "true");
      });
      if (button) button.disabled = !values;
      if (saveButton) saveButton.disabled = !values;
      if (!values) {
        if (headline) headline.textContent = "Enter valid scores, weeks, and study hours.";
        if (nextStep) nextStep.textContent = "Use scores in steps of 10 and whole numbers for weeks and hours, within the ranges shown.";
        [gap, weekly, totalHours].forEach((output) => { if (output) output.textContent = "--"; });
        plan?.replaceChildren();
        if (savedStatus) savedStatus.hidden = true;
        return;
      }
      const { current, target, weeks, hours } = values;
      const scoreGap = Math.max(target - current, 0);
      const perWeek = Math.ceil(scoreGap / weeks / 10) * 10;
      const total = weeks * hours;

      if (headline) {
        headline.textContent = scoreGap ? `${scoreGap} points over ${weeks} ${weeks === 1 ? "week" : "weeks"}` : "Target already reached";
      }
      if (gap) gap.textContent = scoreGap ? `${scoreGap} points` : "0 points";
      if (weekly) weekly.textContent = scoreGap ? `${perWeek} points` : "Maintain";
      if (totalHours) totalHours.textContent = `${total} hours`;
      if (nextStep) {
        nextStep.textContent = scoreGap
          ? "The weekly gap is the score gap divided by weeks, rounded up to a multiple of 10. It is a planning reference, not a score prediction. Recheck with timed practice."
          : "Your entered score already meets your target. Use timed practice to check that it holds.";
      }
      if (plan) {
        const review = "Use your last timed practice to find one repeatable error. Include correct guesses and slow answers, not just misses.";
        const drill = scoreGap
          ? "Practice that skill. Work untimed if the rule or setup is unclear; use a short timed set if you can already explain the method."
          : "Maintain both sections with mixed questions. Use part of the block to practice any one weakness you actually find.";
        const check = "Try new questions without notes. Record whether you could explain each answer and whether the same error returned.";
        plan.innerHTML = `<li><strong>Review<br>${hours * 15} min</strong><span>${review}</span></li><li><strong>${scoreGap ? "Drill" : "Maintain"}<br>${hours * 30} min</strong><span>${drill}</span></li><li><strong>Recheck<br>${hours * 15} min</strong><span>${check}</span></li>`;
      }
      if (track) {
        trackToolEvent("sat_goal_generated", {
          score_gap: scoreGap,
          weeks,
          weekly_hours: hours,
          points_per_week: perWeek,
        });
      }
    };

    inputs.forEach(([, input]) => input.addEventListener("input", () => {
      if (savedStatus) savedStatus.hidden = true;
      render();
    }));
    button?.addEventListener("click", () => render(true));
    saveButton?.addEventListener("click", () => {
      const values = readPlan();
      if (!values) return;
      try {
        localStorage.setItem(storageKey, JSON.stringify(values));
        if (savedStatus) {
          savedStatus.hidden = false;
          savedStatus.textContent = "Saved in this browser. Return here to update the same plan after your next timed practice test.";
        }
        trackToolEvent("sat_goal_saved", {
          score_gap: Math.max(values.target - values.current, 0),
          weeks: values.weeks,
          weekly_hours: values.hours,
        });
      } catch (error) {
        if (savedStatus) {
          savedStatus.hidden = false;
          savedStatus.textContent = "This browser blocked local saving. Your plan is still visible on this page.";
        }
      }
    });
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) || "null");
      if (saved && inputs.every(([name]) => Number.isFinite(saved[name]))) {
        const defaults = inputs.map(([, input]) => input.value);
        inputs.forEach(([name, input]) => { input.value = saved[name]; });
        if (!readPlan()) {
          inputs.forEach(([, input], index) => { input.value = defaults[index]; });
        } else if (savedStatus) {
          savedStatus.hidden = false;
          savedStatus.textContent = "Saved plan loaded from this browser.";
        }
      }
    } catch (error) {
      // Ignore unavailable or malformed browser-local state.
    }
    render();
    const controls = widget.querySelector("[data-goal-controls]");
    if (controls) controls.hidden = false;
  });
}

function satEasternDate(now) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const datePart = (type) => parts.find((part) => part.type === type).value;
  return `${datePart("year")}-${datePart("month")}-${datePart("day")}`;
}

function satRegistrationStatus(event, now = new Date()) {
  const easternDate = satEasternDate(now);
  if (easternDate > event.lateDate) return "closed";
  if (easternDate > event.registrationDate) return "late";
  return "regular";
}

function initSatAnticipatedFall() {
  document.querySelectorAll("[data-sat-fall-dates]").forEach((section) => {
    const controls = section.querySelector("[data-sat-fall-controls]");
    const deadline = section.querySelector("[data-sat-fall-deadline]");
    const status = section.querySelector("[data-sat-fall-status]");
    if (!controls || !deadline || !status) return;
    const dates = Array.from(section.querySelectorAll("[data-sat-fall-gap]"), (result) => {
      const testDate = result.closest("tr").querySelector("time").dateTime;
      return { testDay: Date.parse(`${testDate}T00:00:00Z`), result };
    });
    const render = () => {
      const deadlineDay = deadline.valueAsNumber;
      const hasDeadline = Number.isFinite(deadlineDay);
      for (const { testDay, result } of dates) {
        // The date control supplies UTC midnight, so DST and display time zone do not affect gaps.
        const gap = (deadlineDay - testDay) / DAY_MS;
        result.textContent = !hasDeadline ? "--"
          : gap < 0 ? "After deadline"
          : gap === 0 ? "Same calendar day"
          : `${gap} ${gap === 1 ? "day" : "days"} before`;
      }
      status.textContent = hasDeadline ? "Calendar-day gaps updated." : "";
    };
    deadline.addEventListener("input", render);
    controls.hidden = false;
    render();
  });
}

function initSatDatePlanners() {
  document.querySelectorAll("[data-sat-date-planner]").forEach((widget) => {
    const controls = widget.querySelector("[data-sat-date-controls]");
    const fallback = widget.querySelector("[data-sat-date-fallback]");
    const dataNode = widget.querySelector("[data-sat-date-data]");
    const stageSelect = widget.querySelector("[data-sat-stage]");
    const deadlineSelect = widget.querySelector("[data-sat-deadline]");
    const readinessSelect = widget.querySelector("[data-sat-readiness]");
    const retakeInput = widget.querySelector("[data-sat-retake]");
    const waitForScoreInput = widget.querySelector("[data-sat-wait-for-score]");
    const deviceLoanInput = widget.querySelector("[data-sat-device-loan]");
    const buildButton = widget.querySelector("[data-sat-plan-button]");
    const headline = widget.querySelector("[data-sat-plan-headline]");
    const reason = widget.querySelector("[data-sat-plan-reason]");
    const picks = widget.querySelector("[data-sat-plan-picks]");
    const primaryDate = widget.querySelector("[data-sat-primary-date]");
    const primaryDeadline = widget.querySelector("[data-sat-primary-deadline]");
    const primaryDevice = widget.querySelector("[data-sat-primary-device]");
    const primaryAccommodations = widget.querySelector("[data-sat-primary-accommodations]");
    const primaryScore = widget.querySelector("[data-sat-primary-score]");
    const backupDate = widget.querySelector("[data-sat-backup-date]");
    const backupDeadline = widget.querySelector("[data-sat-backup-deadline]");
    const backupDevice = widget.querySelector("[data-sat-backup-device]");
    const backupAccommodations = widget.querySelector("[data-sat-backup-accommodations]");
    const backupScore = widget.querySelector("[data-sat-backup-score]");
    const accommodationsBackupNote = widget.querySelector("[data-sat-accommodations-backup-note]");
    const retakeWindowNote = widget.querySelector("[data-sat-retake-window]");
    const saveButton = widget.querySelector("[data-sat-plan-save]");
    const calendarButton = widget.querySelector("[data-sat-date-calendar]");
    const registerLink = widget.querySelector("[data-sat-register-link]");
    const savedStatus = widget.querySelector("[data-sat-saved-status]");
    const storageKey = "tdt-sat-date-plan:v1";
    let events = [];
    let currentPlan = null;

    try {
      events = JSON.parse(dataNode?.textContent || "[]");
    } catch (error) {
      events = [];
    }
    const isDay = (value) => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
      && Number.isFinite(Date.parse(`${value}T00:00:00Z`));
    if (!buildButton || !Array.isArray(events) || !events.length ||
        !events.every((event) => event && typeof event.label === "string" &&
          [event.date, event.registrationDate, event.lateDate].every(isDay))) return;

    // SAT dates are calendar days, not local instants or elapsed hours across DST.
    const calendarDay = (value) => Date.parse(`${value}T00:00:00Z`);
    const dateLabel = (value) => new Date(calendarDay(value)).toLocaleDateString("en-US", {
      timeZone: "UTC",
      month: "long",
      day: "numeric",
      year: "numeric",
    });
    const monthKey = (event) => `${event.date.slice(0, 4)}-${event.date.slice(5, 7)}`;
    const readinessDays = { ready: 14, focused: 42, starting: 70 };
    const deviceLoanDays = 30;
    const deviceDeadline = (event) => new Date(calendarDay(event.date) - deviceLoanDays * DAY_MS).toISOString().slice(0, 10);
    const deviceText = (event) => `Register and finish the College Board device request by ${dateLabel(deviceDeadline(event))}. Device approval is not guaranteed.`;
    const showDeviceDeadline = (node, event, needsDevice) => {
      if (!node) return;
      node.hidden = !event || !needsDevice;
      node.textContent = node.hidden ? "" : deviceText(event);
    };
    const showScoreRelease = (node, event) => {
      if (!node) return;
      node.hidden = !event?.scoreReleaseDate;
      node.textContent = node.hidden ? "" : `Scheduled student score release: ${dateLabel(event.scoreReleaseDate)}.`;
    };
    const showAccommodationsDeadline = (node, event) => {
      if (!node) return;
      node.hidden = !event?.accommodationsDate;
      node.textContent = node.hidden ? ""
        : `New or changed accommodations: request and documents due ${dateLabel(event.accommodationsDate)}.`;
    };
    const backupWindow = (primary, backup, needsDevice) => {
      const release = primary.scoreReleaseDate;
      const loanCutoff = needsDevice ? deviceDeadline(backup) : "";
      const usesLoanCutoff = loanCutoff && loanCutoff <= backup.lateDate;
      const cutoff = usesLoanCutoff ? loanCutoff : backup.lateDate;
      const action = usesLoanCutoff ? "device request" : "late registration";
      if (!release) return { canWait: false, note: "A scheduled student score release is not listed for the primary date." };
      // Same-day score availability cannot be relied on to meet a cutoff.
      if (release === cutoff) {
        return { canWait: false, note: `The backup's ${action} cutoff and scheduled first score release both fall on ${dateLabel(cutoff)}. Do not rely on seeing the score before that cutoff.` };
      }
      if (release > cutoff) {
        return { canWait: false, note: `The backup's ${action} cutoff is ${dateLabel(cutoff)}, before the scheduled first score release on ${dateLabel(release)}.` };
      }
      if (usesLoanCutoff) {
        return { canWait: true, note: `If the first score posts as scheduled, it will be before the backup's device request cutoff on ${dateLabel(cutoff)}. Confirm seats and device availability.` };
      }
      if (release >= backup.registrationDate) {
        return { canWait: true, note: `Do not count on regular registration if you wait for the first score. Check seats and fees for late registration by ${dateLabel(cutoff)}.` };
      }
      return { canWait: true, note: `The first score is scheduled before the backup's regular registration cutoff on ${dateLabel(backup.registrationDate)}. Check actual score and seat availability.` };
    };
    const preferredKeys = (stage, deadline) => {
      if (stage === "junior_first") return ["2027-03", "2027-05", "2027-06"];
      if (stage === "junior_retake") return ["2027-05", "2027-06", "2027-03"];
      if (stage === "rising_senior" || stage === "senior") {
        if (deadline === "early") return ["2026-08", "2026-09", "2026-10", "2026-11"];
        if (deadline === "regular") return ["2026-10", "2026-11", "2026-12"];
        return ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"];
      }
      return events.map(monthKey);
    };
    const registrationText = (event, now) => {
      if (satRegistrationStatus(event, now) === "late") {
        return `Regular deadline passed; late deadline ${dateLabel(event.lateDate)} at 11:59 p.m. ET`;
      }
      return `Register by ${dateLabel(event.registrationDate)}; late deadline ${dateLabel(event.lateDate)} (both 11:59 p.m. ET)`;
    };
    const stageReason = (stage, deadline) => {
      if (stage === "junior_first" || stage === "junior_retake") return "Use the preparation time to review practice results before committing to this test.";
      if (deadline === "early") return "This date meets your study runway, but may be too late for early applications. Confirm each college's final accepted test date and score-send deadline.";
      if (deadline === "regular") return "This date meets your study runway. Confirm that its score-release and score-send timing meet each college's regular-decision policy.";
      return "This is the earliest listed date that fits the preparation runway you selected.";
    };

    const clearPlan = (message, detail) => {
      currentPlan = null;
      if (headline) headline.textContent = message;
      if (reason) reason.textContent = detail;
      if (picks) picks.hidden = true;
      if (retakeWindowNote) {
        retakeWindowNote.hidden = true;
        retakeWindowNote.textContent = "";
      }
      if (accommodationsBackupNote) {
        accommodationsBackupNote.hidden = true;
        accommodationsBackupNote.textContent = "";
      }
      if (saveButton) {
        saveButton.disabled = true;
        saveButton.textContent = "Save this plan";
      }
      if (calendarButton) calendarButton.disabled = true;
      if (savedStatus) savedStatus.hidden = true;
    };

    const buildPlan = ({ track = true } = {}) => {
      const now = new Date();
      const today = calendarDay(satEasternDate(now));
      const daysUntil = (value) => (calendarDay(value) - today) / DAY_MS;
      const stage = stageSelect?.value || "other";
      const deadline = deadlineSelect?.value || "unsure";
      const readiness = readinessSelect?.value || "focused";
      const wantsRetake = Boolean(retakeInput?.checked);
      const waitForScore = wantsRetake && Boolean(waitForScoreInput?.checked);
      const needsDevice = Boolean(deviceLoanInput?.checked);
      const minimumDays = readinessDays[readiness] || readinessDays.focused;
      const eligibleForRegistration = events
        .filter((event) => satRegistrationStatus(event, now) !== "closed" && daysUntil(event.date) >= minimumDays)
        .sort((a, b) => a.date.localeCompare(b.date));
      const valid = needsDevice
        ? eligibleForRegistration.filter((event) => daysUntil(event.date) >= deviceLoanDays)
        : eligibleForRegistration;
      const priorities = preferredKeys(stage, deadline);
      const preferred = priorities
        .map((key) => valid.find((event) => monthKey(event) === key))
        .filter(Boolean);
      const primary = preferred[0] || valid[0] || null;

      if (!primary) {
        if (needsDevice && eligibleForRegistration.length) {
          clearPlan("No listed date still fits the device request deadline", "Check College Board for a later date, or ask your school, family or a friend about a Bluebook-compatible device. There is no guarantee of a device from College Board.");
        } else {
          clearPlan("No listed date fits that runway", "Check College Board for later dates, or choose a shorter runway only if it fits your preparation.");
        }
        return;
      }

      const backups = wantsRetake ? valid.filter((event) => event.date > primary.date)
        .map((event) => ({ event, ...backupWindow(primary, event, needsDevice) })) : [];
      const firstBackup = backups[0];
      const choice = waitForScore ? backups.find((entry) => entry.canWait) : firstBackup;
      const backup = choice?.event || null;
      currentPlan = { stage, deadline, readiness, wantsRetake, waitForScore, needsDevice, primary, backup, createdAt: Date.now() };
      if (headline) headline.textContent = `${primary.label} matches your study runway`;
      if (reason) {
        reason.textContent = `${stageReason(stage, deadline)} It is ${daysUntil(primary.date)} calendar days away (U.S. Eastern time), meeting the ${minimumDays}-day minimum you chose.`;
      }
      if (primaryDate) primaryDate.textContent = primary.label;
      if (primaryDeadline) primaryDeadline.textContent = registrationText(primary, now);
      showDeviceDeadline(primaryDevice, primary, needsDevice);
      showAccommodationsDeadline(primaryAccommodations, primary);
      showScoreRelease(primaryScore, primary);
      const noAfterScore = waitForScore && firstBackup && !choice;
      if (backupDate) {
        backupDate.textContent = backup?.label || (noAfterScore ? "No listed date fits after scores"
          : wantsRetake ? "No later listed date" : "Not requested");
      }
      if (backupDeadline) {
        backupDeadline.textContent = backup ? registrationText(backup, now)
          : noAfterScore ? "Check later official dates or consider an earlier primary date if you are prepared."
          : "You can rebuild the plan whenever your timeline changes.";
      }
      showDeviceDeadline(backupDevice, backup, needsDevice);
      showAccommodationsDeadline(backupAccommodations, backup);
      showScoreRelease(backupScore, backup);
      if (retakeWindowNote) {
        const skipped = firstBackup && firstBackup !== choice
          ? `Skipped ${firstBackup.event.label}: ${firstBackup.note} ` : "";
        const result = choice ? choice.note + (choice.canWait ? "" : " Reserve before the cutoff or choose a later date.") : "";
        retakeWindowNote.hidden = !firstBackup;
        retakeWindowNote.textContent = (skipped + result).trim();
      }
      if (accommodationsBackupNote) {
        const due = backup?.accommodationsDate;
        const release = primary.scoreReleaseDate;
        accommodationsBackupNote.hidden = !(due && release && due <= release);
        accommodationsBackupNote.textContent = accommodationsBackupNote.hidden ? "" :
          `If you need new or different accommodations for your backup, the published request date is ${dateLabel(due)}, ${due === release ? "the same date as" : "before"} your scheduled first score release. Do not wait for that score to start the request.`;
      }
      if (picks) picks.hidden = false;
      if (saveButton) saveButton.disabled = false;
      if (calendarButton) calendarButton.disabled = false;
      if (savedStatus) savedStatus.hidden = true;

      if (track) {
        trackToolEvent("sat_plan_generated", {
          stage,
          deadline,
          readiness,
          primary_date: primary.date,
          backup_date: backup?.date || "none",
        });
      }
    };

    const updateRetakePreference = () => {
      if (waitForScoreInput) waitForScoreInput.disabled = !retakeInput?.checked;
    };
    const focusPlanResult = () => {
      headline?.focus({ preventScroll: true });
      headline?.scrollIntoView({ block: "start", behavior: "instant" });
    };
    const checkPlanBeforeAction = () => {
      if (!currentPlan) return false;
      const now = new Date();
      const today = satEasternDate(now);
      const { primary, backup, needsDevice } = currentPlan;
      for (const event of [primary, backup].filter(Boolean)) {
        const lateClosed = satRegistrationStatus(event, now) === "closed";
        const loanClosed = needsDevice && today > deviceDeadline(event);
        if (lateClosed || loanClosed) {
          const cutoff = lateClosed
            ? `The late registration deadline on ${dateLabel(event.lateDate)} has passed.`
            : `The College Board device request cutoff on ${dateLabel(deviceDeadline(event))} has passed.`;
          clearPlan(`${event.label} no longer fits this plan`,
            `${cutoff} Build a new plan for current dates. Any previously saved plan is unchanged.`);
          focusPlanResult();
          return false;
        }
      }
      if (primaryDeadline) primaryDeadline.textContent = registrationText(primary, now);
      if (backup && backupDeadline) backupDeadline.textContent = registrationText(backup, now);
      return true;
    };
    [stageSelect, deadlineSelect, readinessSelect, retakeInput, waitForScoreInput, deviceLoanInput].forEach((input) => {
      input?.addEventListener("change", () => {
        updateRetakePreference();
        clearPlan("Build a plan for these choices", "Build again before saving or downloading a date.");
      });
    });
    buildButton?.addEventListener("click", () => {
      buildPlan();
      focusPlanResult();
    });
    saveButton?.addEventListener("click", () => {
      if (!checkPlanBeforeAction()) return;
      try {
        window.localStorage.setItem(storageKey, JSON.stringify(currentPlan));
        if (savedStatus) {
          savedStatus.textContent = `Saved in this browser: ${currentPlan.primary.label}${currentPlan.backup ? ` with ${currentPlan.backup.label} as backup` : ""}.`;
          savedStatus.hidden = false;
        }
        saveButton.textContent = "Plan saved";
        window.setTimeout(() => {
          saveButton.textContent = "Save this plan";
        }, 1800);
        trackToolEvent("sat_plan_saved", {
          primary_date: currentPlan.primary.date,
          backup_date: currentPlan.backup?.date || "none",
        });
        trackToolEvent("study_state_change", { state: "sat_date_plan_saved" });
      } catch (error) {
        if (savedStatus) {
          savedStatus.textContent = "This browser blocked saving. The date plan still works for this visit.";
          savedStatus.hidden = false;
        }
      }
    });
    calendarButton?.addEventListener("click", () => {
      if (!checkPlanBeforeAction()) return;
      const event = currentPlan.primary;
      const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
      const nextDay = new Date(calendarDay(event.date) + DAY_MS).toISOString().slice(0, 10).replace(/-/g, "");
      const startDay = event.date.replace(/-/g, "");
      const escapeIcs = (value) => String(value).replace(/\\/g, "\\\\").replace(/,/g, "\\,").replace(/;/g, "\\;").replace(/\n/g, "\\n");
      const entry = (uid, timing, title, description, url, transparent = false) => [
        "BEGIN:VEVENT",
        `UID:${uid}`,
        `DTSTAMP:${stamp}`,
        ...timing,
        `SUMMARY:${escapeIcs(title)}`,
        `DESCRIPTION:${escapeIcs(description)}`,
        `URL:${url}`,
        ...(transparent ? ["TRANSP:TRANSPARENT"] : []),
        "END:VEVENT",
      ];
      const scheduleUrl = "https://satsuite.collegeboard.org/sat/dates-deadlines";
      const lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TestDayTools//SAT Date Planner//EN",
        "CALSCALE:GREGORIAN",
        // Use the season calendar's existing UID for the same exam day.
        ...entry(`sat-${startDay}@testdaytools.com`, [`DTSTART;VALUE=DATE:${startDay}`, `DTEND;VALUE=DATE:${nextDay}`],
          `SAT - ${event.label}`, event.description, scheduleUrl),
        ...(event.calendarDeadlines || []).flatMap(deadline => entry(
          deadline.uid, [`DTSTART:${deadline.utc}`],
          deadline.title, deadline.description, deadline.url, true)),
      ];
      if (currentPlan.needsDevice) {
        const deviceDay = deviceDeadline(event);
        const deviceEnd = new Date(calendarDay(deviceDay) + DAY_MS).toISOString().slice(0, 10);
        lines.push(...entry(`sat-${startDay}-device-request@testdaytools.com`,
          [`DTSTART;VALUE=DATE:${deviceDay.replace(/-/g, "")}`, `DTEND;VALUE=DATE:${deviceEnd.replace(/-/g, "")}`],
          `SAT device request cutoff - ${event.label}`, deviceText(event),
          "https://satsuite.collegeboard.org/sat/device-lending", true));
      }
      lines.push("END:VCALENDAR", "");
      const encoder = new TextEncoder();
      const fold = (line) => {
        let result = "", size = 0;
        for (const char of line) {
          const bytes = encoder.encode(char).length;
          if (size + bytes > 75) {
            result += "\r\n ";
            size = 1;
          }
          result += char;
          size += bytes;
        }
        return result;
      };
      const ics = lines.map(fold).join("\r\n");
      const url = URL.createObjectURL(new Blob([ics], { type: "text/calendar;charset=utf-8" }));
      const download = document.createElement("a");
      download.href = url;
      download.download = `sat-${event.date}.ics`;
      document.body.appendChild(download);
      download.click();
      download.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      trackToolEvent("sat_date_selected", { action: "calendar_download", primary_date: event.date });
      trackToolEvent("resource_download", { resource: "sat_primary_date_calendar", target: download.download });
    });
    registerLink?.addEventListener("click", () => {
      trackToolEvent("study_next_step_click", {
        action: "official_sat_registration",
        primary_date: currentPlan?.primary?.date || "not_generated",
      });
      if (currentPlan) {
        trackToolEvent("sat_date_selected", { action: "official_registration", primary_date: currentPlan.primary.date });
      }
    });

    try {
      const saved = JSON.parse(window.localStorage.getItem(storageKey) || "null");
      if (saved?.primary?.date && events.some((event) => event.date === saved.primary.date)) {
        if (stageSelect && saved.stage) stageSelect.value = saved.stage;
        if (deadlineSelect && saved.deadline) deadlineSelect.value = saved.deadline;
        if (readinessSelect && saved.readiness) readinessSelect.value = saved.readiness;
        if (retakeInput) retakeInput.checked = Boolean(saved.wantsRetake);
        if (waitForScoreInput) waitForScoreInput.checked = saved.waitForScore === true;
        if (deviceLoanInput) deviceLoanInput.checked = saved.needsDevice === true;
        buildPlan({ track: false });
        if (savedStatus && currentPlan) {
          const datesUnchanged = currentPlan.primary.date === saved.primary.date && currentPlan.backup?.date === saved.backup?.date;
          savedStatus.textContent = datesUnchanged
            ? `Saved in this browser: ${currentPlan.primary.label}${currentPlan.backup ? ` with ${currentPlan.backup.label} as backup` : ""}.`
            : "A new date suggestion replaced the old result on screen. This suggestion is not saved yet.";
          savedStatus.hidden = false;
        }
      }
    } catch (error) {
      // A fresh plan remains available when saved browser data cannot be read.
    }
    updateRetakePreference();
    if (controls) controls.hidden = false;
    if (fallback) fallback.hidden = true;
  });
}

function initSatAugustReadiness() {
  document.querySelectorAll("[data-sat-august-readiness]").forEach((tool) => {
    const registration = tool.querySelector("[data-august-registration]");
    const device = tool.querySelector("[data-august-device]");
    const id = tool.querySelector("[data-august-id]");
    const route = tool.querySelector("[data-august-route]");
    const buildButton = tool.querySelector("[data-august-plan-button]");
    const saveButton = tool.querySelector("[data-august-plan-save]");
    const calendarLink = tool.querySelector("[data-august-calendar]");
    const registerLink = tool.querySelector("[data-august-register]");
    const statusLabel = tool.querySelector("[data-august-status-label]");
    const statusHeadline = tool.querySelector("[data-august-status-headline]");
    const statusDetail = tool.querySelector("[data-august-status-detail]");
    const planHeadline = tool.querySelector("[data-august-plan-headline]");
    const planReason = tool.querySelector("[data-august-plan-reason]");
    const planSteps = tool.querySelector("[data-august-plan-steps]");
    const savedStatus = tool.querySelector("[data-august-saved-status]");
    const storageKey = "tdt-sat-august-2026:v1";

    const dates = {
      regular: new Date(tool.dataset.regularDeadline).getTime(),
      late: new Date(tool.dataset.lateDeadline).getTime(),
      setup: new Date(tool.dataset.setupStart).getTime(),
      test: new Date(tool.dataset.testStart).getTime(),
      testEnd: new Date(tool.dataset.testEnd).getTime(),
      score: new Date(tool.dataset.scoreDate).getTime(),
    };
    if (Object.values(dates).some(Number.isNaN)) return;

    let currentPlan = null;

    const currentWindow = (now = Date.now()) => {
      if (now <= dates.regular) return "regular_registration";
      if (now <= dates.late) return "late_registration";
      if (now < dates.setup) return "registered_preparation";
      if (now < dates.test) return "exam_setup";
      if (now < dates.testEnd) return "test_day";
      if (now < dates.score) return "score_wait";
      return "scores_available";
    };

    const renderStatus = () => {
      const now = Date.now();
      const windowName = currentWindow(now);
      const hoursLeft = Math.max(0, Math.ceil((dates.late - now) / 3600000));
      const daysLeft = Math.floor(hoursLeft / 24);
      const remainingHours = hoursLeft % 24;
      const status = {
        regular_registration: [
          "Registration window",
          "Regular registration is still open",
          "College Board lists August 7 at 11:59 p.m. ET as the regular deadline and August 11 as the late deadline.",
        ],
        late_registration: [
          "Late-registration window",
          "Late registration and changes are open",
          `${daysLeft ? `${daysLeft} day${daysLeft === 1 ? "" : "s"} ` : ""}${remainingHours} hour${remainingHours === 1 ? "" : "s"} remain until August 11 at 11:59 p.m. ET. Seat availability can still vary.`,
        ],
        registered_preparation: [
          "Preparation window",
          "August registration has closed",
          "Registered students should resolve device, physical ID, and route issues before Bluebook exam setup opens on August 17.",
        ],
        exam_setup: [
          "Exam-setup window",
          "Complete Bluebook exam setup now",
          "Generate the admission ticket, confirm the center address and arrival time, and save an accessible copy before August 22.",
        ],
        test_day: [
          "Test day",
          "Follow the admission ticket's arrival time",
          "Bring the charged testing device, physical photo ID, ticket, and required supplies. Check for center changes before leaving.",
        ],
        score_wait: [
          "Score window",
          "The August SAT is complete",
          "College Board lists September 4 as the scheduled score release. Use the wait to compare college deadlines and backup dates.",
        ],
        scores_available: [
          "Next decision",
          "Review the August score and deadline fit",
          "Compare the score with your target and each college's policy before paying for another administration.",
        ],
      }[windowName];
      if (statusLabel) statusLabel.textContent = status[0];
      if (statusHeadline) statusHeadline.textContent = status[1];
      if (statusDetail) statusDetail.textContent = status[2];
      return windowName;
    };

    const buildPlan = ({ track = true } = {}) => {
      if (!registration || !device || !id || !route || !planHeadline || !planReason || !planSteps) return;
      const windowName = renderStatus();
      const registrationValue = registration.value;
      const deviceValue = device.value;
      const idValue = id.value;
      const routeValue = route.value;
      const steps = [];
      let gapCount = 0;

      if (registrationValue !== "registered") {
        gapCount += 1;
        if (["regular_registration", "late_registration"].includes(windowName)) {
          steps.push({
            title: registrationValue === "unsure" ? "Confirm your registration today" : "Check late registration now",
            text: "Open the official College Board registration flow before August 11 at 11:59 p.m. ET and verify whether a test-center seat is available.",
          });
        } else {
          steps.push({
            title: "Use September 12 as the first backup",
            text: "August registration has closed. College Board lists August 28 as the regular deadline and September 1 as the late deadline for September 12.",
          });
        }
      }

      if (deviceValue === "not_ready") {
        gapCount += 1;
        steps.push({ title: "Resolve Bluebook before the final week", text: "Install or update Bluebook, sign in on the testing device, and fix password or compatibility issues before exam setup." });
      } else if (deviceValue === "installed") {
        gapCount += 1;
        steps.push({ title: "Finish the device check", text: "Confirm Bluebook opens, the device can stay charged for roughly three hours, and you can unlock it without another device." });
      } else if (deviceValue === "borrowed") {
        steps.push({ title: "Follow the loaned-device arrival instructions", text: "College Board's sample schedule asks students with an approved loaned device to arrive 30 minutes earlier. Your admission ticket is the final instruction." });
      }

      if (idValue !== "ready") {
        gapCount += 1;
        steps.push({
          title: idValue === "missing" ? "Get an acceptable physical photo ID" : "Verify the current ID rules",
          text: "The ID must be an original physical document with a recognizable photo and the same full legal name shown on the admission ticket.",
        });
      }

      if (routeValue !== "ready") {
        gapCount += 1;
        steps.push({ title: "Confirm the center and ride", text: "Use the admission ticket for the exact address and arrival time, then plan a backup ride and enough travel buffer." });
      }

      if (registrationValue === "registered") {
        if (Date.now() < dates.setup) {
          steps.push({ title: "Set an August 17 exam-setup reminder", text: "Between August 17 and 21, open Bluebook, complete exam setup, and print or email the admission ticket." });
        } else if (Date.now() < dates.test) {
          steps.push({ title: "Complete exam setup now", text: "Generate the admission ticket in Bluebook and confirm the center address and arrival time before test day." });
        }
      }

      if (Date.now() < dates.test) {
        steps.push({ title: "Protect the final night", text: "Charge the device, pack the power cord, physical ID, ticket, pens or pencils, calculator if desired, water, and a snack." });
        steps.push({ title: "Check for a center change", text: "Review Bluebook, email, My SAT, and the test-center website before leaving on August 22." });
      } else {
        steps.push({ title: "Use September 4 as the score checkpoint", text: "Compare the released score with your target and application deadlines before deciding on a retake." });
      }

      const headline = registrationValue !== "registered" && !["regular_registration", "late_registration"].includes(windowName)
        ? "Pivot from August registration to the next useful date"
        : gapCount
          ? `${gapCount} readiness item${gapCount === 1 ? "" : "s"} need attention`
          : "Core logistics are confirmed";
      planHeadline.textContent = headline;
      planReason.textContent = gapCount
        ? "Work from the first item downward. Deadline and admission risks come before extra practice."
        : "Keep the setup window, ticket, final-night pack, and center-change check on the calendar.";
      planSteps.replaceChildren(...steps.map((step) => {
        const item = document.createElement("li");
        const title = document.createElement("strong");
        const text = document.createElement("span");
        title.textContent = step.title;
        text.textContent = step.text;
        item.append(title, text);
        return item;
      }));
      planSteps.hidden = false;
      if (saveButton) saveButton.disabled = false;
      currentPlan = {
        registration: registrationValue,
        device: deviceValue,
        id: idValue,
        route: routeValue,
        window: windowName,
        headline,
        steps,
        updatedAt: Date.now(),
      };
      if (savedStatus) savedStatus.hidden = true;

      if (track) {
        trackToolEvent("sat_august_plan_generated", {
          registration: registrationValue,
          device: deviceValue,
          id_status: idValue,
          route: routeValue,
          timeline_window: windowName,
          readiness_gaps: gapCount,
        });
      }
    };

    buildButton?.addEventListener("click", () => buildPlan());
    saveButton?.addEventListener("click", () => {
      if (!currentPlan) return;
      try {
        window.localStorage.setItem(storageKey, JSON.stringify(currentPlan));
        if (savedStatus) {
          savedStatus.textContent = "Plan saved in this browser. Reopen this page to review the same readiness choices.";
          savedStatus.hidden = false;
        }
        saveButton.textContent = "Plan saved";
        window.setTimeout(() => { saveButton.textContent = "Save this plan"; }, 1800);
        trackToolEvent("sat_august_plan_saved", { timeline_window: currentPlan.window, step_count: currentPlan.steps.length });
        trackToolEvent("study_state_change", { state: "sat_august_plan_saved" });
      } catch (error) {
        if (savedStatus) {
          savedStatus.textContent = "This browser blocked saving. The plan still works for this visit.";
          savedStatus.hidden = false;
        }
      }
    });
    calendarLink?.addEventListener("click", () => {
      trackToolEvent("study_next_step_click", { action: "download_august_sat_timeline", timeline_window: currentPlan?.window || currentWindow() });
    });
    registerLink?.addEventListener("click", () => {
      trackToolEvent("study_next_step_click", { action: "official_august_sat_time", timeline_window: currentPlan?.window || currentWindow() });
    });

    renderStatus();
    try {
      const saved = JSON.parse(window.localStorage.getItem(storageKey) || "null");
      if (saved && typeof saved === "object") {
        if (registration && saved.registration) registration.value = saved.registration;
        if (device && saved.device) device.value = saved.device;
        if (id && saved.id) id.value = saved.id;
        if (route && saved.route) route.value = saved.route;
        buildPlan({ track: false });
        if (savedStatus) {
          savedStatus.textContent = "Saved plan restored from this browser.";
          savedStatus.hidden = false;
        }
      }
    } catch (error) {
      // A fresh plan remains available when local storage is blocked.
    }
  });
}

initStudyNavigation();
initAnalyticsEvents();
initPrintableResources();
initCountdowns();
initQuizzes();
initModeTools();
initPracticeAvailability();
initStateFilters();
initPracticeWorkbenches();
initMiniSignDrills();
initSignLookups();
initRoadSignSheetSelection();
initRoadSignFlashcards();
initWorksheetReturns();
initPictureReviewReturn();
initDmvDailyQuestions();
initDmvMistakeLogs();
initDmvStudyPlanners();
initRecentPracticeCards();
initDmvJourneyDashboards();
initDmvRequirementsFinders();
initDmvScoreCalculators();
initLearningReveals();
initScoreEntryTracking();
initDmvChecklists();
initSatReviewRecords();
initSatScoreCalculators();
initSatSuperscoreComparisons();
initSatGoalPlanners();
initSatDatePlanners();
initSatAnticipatedFall();
initSatAugustReadiness();
