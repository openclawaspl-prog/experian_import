/**
 * popup.js  —  Experian Credit Report Extractor
 * Chrome Extension popup script
 *
 * Flow:
 *  1. Fetch credentials from portal API
 *  2. Fill + submit Experian login
 *  3. Handle any verification step (security Q, DOB, PIN)
 *  4. Navigate to full printable report
 *  5. Expand all collapsed sections
 *  6. Flatten full DOM (shadow roots included) and POST directly
 *     from the PAGE to localhost:5555/save-html
 *     → Python saves to C:\credit\experian-extension\temp\current_report.html
 *     → No extension messaging boundary → NO size limit at all
 *  7. Popup calls localhost:5555/extract → Python reads saved file → returns JSON
 */

"use strict";

// ═══════════════════════════════════════════════════════════
//  CONSTANTS
// ═══════════════════════════════════════════════════════════

const FETCH_API = "https://portal.canadacreditrepairs.ca/import_api.php?mode=get_experian_user";
const STORE_API = "https://portal.canadacreditrepairs.ca/import_api.php?mode=store_experian_data";
const LOGIN_URL = "https://usa.experian.com/login/index?br=exp";
const REPORT_URL = "https://usa.experian.com/mfe/credit/printable-report/experian/now";
const SAVE_HTML_URL = "http://localhost:5555/save-html";  // page POSTs full HTML here → saved to disk
const EXTRACT_URL = "http://localhost:5555/extract";    // popup calls this → Python reads file & extracts


// ═══════════════════════════════════════════════════════════
//  LOGGING HELPERS
// ═══════════════════════════════════════════════════════════

const statusEl = document.getElementById("status");

function log(msg) {
  statusEl.innerText = msg;
  statusEl.scrollTop = statusEl.scrollHeight;
  console.log(msg);
}

function logA(msg) {
  statusEl.innerText += "\n" + msg;
  statusEl.scrollTop = statusEl.scrollHeight;
  console.log(msg);
}

function sleep(ms) {
  return new Promise(r => setTimeout(r, ms));
}


// ═══════════════════════════════════════════════════════════
//  TAB HELPERS
// ═══════════════════════════════════════════════════════════

async function getTab() {
  const [t] = await chrome.tabs.query({ active: true, currentWindow: true });
  return t;
}

async function getExperianTabId() {
  const tabs = await chrome.tabs.query({ currentWindow: true });
  const t = tabs.find(tab => (tab.url || "").startsWith("https://usa.experian.com/"));
  return t?.id;
}

async function run(func, args = [], world = "MAIN", allFrames = false, tabId = null) {
  const targetTabId = tabId ?? (await getExperianTabId()) ?? (await getTab())?.id;
  if (!targetTabId) throw new Error("No valid active tab to run against");
  const opts = { target: { tabId: targetTabId }, func, args, world };
  if (allFrames) opts.target.allFrames = true;
  const r = await chrome.scripting.executeScript(opts);
  return allFrames ? r.map(f => f.result) : r[0]?.result;
}


// ═══════════════════════════════════════════════════════════
//  UI HELPERS
// ═══════════════════════════════════════════════════════════

function showCred(cred) {
  document.getElementById("cred-card").style.display = "block";
  document.getElementById("ci-id").innerText = cred.automated_data_id || "";
  document.getElementById("ci-user").innerText = cred.username || "";
  document.getElementById("ci-pass").innerText = cred.password || "";
  document.getElementById("ci-ans").innerText = cred.security_answer || "";
  document.getElementById("ci-pin").innerText = cred.security_pin || "";
  document.getElementById("ci-dob").innerText = cred.birth_date || "";
  document.getElementById("ci-ssn").innerText = cred.social_security_number || "";
}

function ppSet(id, state) {
  const el = document.getElementById("pp-" + id);
  if (el) el.className = "pp-dot " + state;
}

function showProgress() {
  document.getElementById("post-progress").style.display = "block";
  ["inprogress", "score", "personal", "inquiries", "collection", "accounts", "complete"]
    .forEach(id => ppSet(id, ""));
}


// ═══════════════════════════════════════════════════════════
//  STEP: FILL LOGIN FIELDS
// ═══════════════════════════════════════════════════════════

async function fillLogin(cred, tabId) {
  logA("Filling username...");
  await run((u) => {
    function setVal(el, v) {
      const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
      s.call(el, v);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      el.dispatchEvent(new Event("blur", { bubbles: true }));
    }
    const el = document.querySelector("#username, input[name='username']");
    if (el) { el.focus(); setVal(el, u); }
  }, [cred.username], "MAIN", false, tabId);
  await sleep(1000);

  logA("Filling password...");
  await run((p) => {
    function setVal(el, v) {
      const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
      s.call(el, v);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      el.dispatchEvent(new Event("blur", { bubbles: true }));
    }
    const el = document.querySelector("#password, input[name='password'], input[type='password']");
    if (el) { el.focus(); setVal(el, p); }
  }, [cred.password], "MAIN", false, tabId);
  await sleep(500);
  logA("Fields filled.");
}


// ═══════════════════════════════════════════════════════════
//  STEP: HANDLE POST-LOGIN VERIFICATION
// ═══════════════════════════════════════════════════════════

async function handleVerification(cred, tabId) {
  await sleep(4000);

  for (let i = 0; i < 6; i++) {
    const ps = await run(() => ({
      isIdentity: !!(document.querySelector("h1.w-100.mb-4")?.innerText.includes("Identity Verification")),
      isSecQues: !!document.querySelector("#securityQuestionAnswer, input[name='securityQuestionAnswer'], [data-test-id='security-question-answer']"),
      isDOB: !!document.querySelector("#dob, input[name='dob']"),
      url: window.location.href,
    }), [], "MAIN", false, tabId);

    logA(`Check ${i + 1}: ${ps.url.substring(0, 60)}...`);

    if (!ps.url.includes("/login") && !ps.url.includes("/ato")) {
      logA("Login complete!"); return true;
    }
    if (ps.url.includes("/login/index")) {
      logA("FAILED — still on login page"); return false;
    }

    // ── Identity Verification screen ──
    if (ps.isIdentity && !ps.isSecQues && !ps.isDOB) {
      logA("Identity Verification — clicking security questions link...");
      await run(() => {
        const l = document.querySelector("#link-to-security-questions");
        if (l) l.click();
      }, [], "MAIN", false, tabId);
      await sleep(3000);
      continue;
    }

    // ── Security question + PIN form ──
    if (ps.isSecQues) {
      logA("Security question form detected");
      await sleep(1000);

      logA("Typing security answer...");
      const ansRes = await run(async (answer) => {
        const el = document.querySelector(
          "#securityQuestionAnswer, input[name='securityQuestionAnswer'], [data-test-id='security-question-answer']"
        );
        if (!el) return "ERROR: field not found";
        answer = answer || "";
        el.focus(); el.select();
        document.execCommand("delete", false, null);
        for (const ch of answer) {
          document.execCommand("insertText", false, ch);
          el.dispatchEvent(new Event("input", { bubbles: true }));
          await new Promise(r => setTimeout(r, 60));
        }
        try {
          const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
          s.call(el, answer);
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          el.dispatchEvent(new Event("blur", { bubbles: true }));
        } catch (_) { }
        return "OK:len=" + el.value.length;
      }, [cred.security_answer], "MAIN", false, tabId);
      logA("Answer: " + ansRes);
      await sleep(1000);

      logA("Typing PIN...");
      const pinRes = await run(async (pin) => {
        const el = document.querySelector("#pin, input[name='pin']");
        if (!el) return "ERROR: field not found";
        pin = pin || "";
        el.focus(); el.select();
        document.execCommand("delete", false, null);
        for (const ch of pin) {
          document.execCommand("insertText", false, ch);
          el.dispatchEvent(new Event("input", { bubbles: true }));
          await new Promise(r => setTimeout(r, 60));
        }
        try {
          const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
          s.call(el, pin);
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          el.dispatchEvent(new Event("blur", { bubbles: true }));
        } catch (_) { }
        return "OK:len=" + el.value.length;
      }, [cred.security_pin], "MAIN", false, tabId);
      logA("PIN: " + pinRes);
      await sleep(800);

      const vfy = await run(() => {
        const a = document.querySelector("#securityQuestionAnswer");
        const p = document.querySelector("#pin");
        return { al: a ? a.value.length : -1, pl: p ? p.value.length : -1 };
      }, [], "MAIN", false, tabId);
      logA(`Verify — answer_len=${vfy.al} | pin_len=${vfy.pl}`);

      await run(() => {
        const cb = document.querySelector('input[type="checkbox"].hidden-input');
        if (cb && cb.checked) cb.click();
      }, [], "MAIN", false, tabId);
      await sleep(300);

      logA("Submitting security form...");
      const sub = await run(() => {
        const btn =
          document.querySelector('button[data-ecs-tms="login-ato-submitquestionlogin-login-ato-submitquestion-submitpin"]') ||
          document.querySelector("#button-submit, button[type='submit']");
        if (btn) { btn.click(); return "clicked"; }
        return "ERROR: no submit button";
      }, [], "MAIN", false, tabId);
      logA("Submit: " + sub);
      await sleep(5000);
      continue;
    }

    // ── DOB + SSN form ──
    if (ps.isDOB) {
      logA("DOB form detected — filling...");
      await run((d) => {
        function setVal(el, v) {
          const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
          s.call(el, v);
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          el.dispatchEvent(new Event("blur", { bubbles: true }));
        }
        const el = document.querySelector("#dob");
        if (el) { el.focus(); setVal(el, d); }
      }, [cred.birth_date], "MAIN", false, tabId);
      await sleep(1000);

      logA("Filling SSN...");
      await run((s) => {
        function setVal(el, v) {
          const ns = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
          ns.call(el, v);
          el.dispatchEvent(new Event("input", { bubbles: true }));
          el.dispatchEvent(new Event("change", { bubbles: true }));
          el.dispatchEvent(new Event("blur", { bubbles: true }));
        }
        const el = document.querySelector("#ssn");
        if (el) { el.focus(); setVal(el, s); }
      }, [cred.social_security_number], "MAIN", false, tabId);
      await sleep(1000);

      logA("Submitting DOB form...");
      await run(() => {
        const btn = document.querySelector('button[data-ecs-tms="login-ato-submitdob"], #button-submit');
        if (btn) btn.click();
      }, [], "MAIN", false, tabId);
      await sleep(4000);
      continue;
    }

    logA("Unknown page state — waiting 5s...");
    await sleep(5000);
  }

  return true;
}


// ═══════════════════════════════════════════════════════════
//  STEP: EXPAND SECTIONS  +  POST HTML FROM INSIDE THE PAGE
//
//  WHY THIS APPROACH:
//  chrome.scripting.executeScript has an IPC size limit.
//  Returning a large HTML string back to the popup gets
//  silently truncated or dropped on big reports.
//
//  FIX: the injected script builds the full HTML string and
//  calls fetch("localhost:5555/save-html") directly from
//  within the PAGE context. The entire HTML travels
//  page → Python with zero extension messaging involved.
//  Only a tiny status object { ok, sizeKB, saved_path }
//  is returned back through executeScript.
// ═══════════════════════════════════════════════════════════

async function expandAndSaveHTML(tabId) {

  // ── Pass 1 + 2: click all collapsed account sections ───
  logA("Expanding collapsed account sections...");

  const expandResult = await run(async () => {
    const wait = ms => new Promise(r => setTimeout(r, ms));

    function getAllButtonsDeep(root, results = []) {
      root.querySelectorAll("button").forEach(btn => results.push(btn));
      root.querySelectorAll("*").forEach(el => {
        if (el.shadowRoot) getAllButtonsDeep(el.shadowRoot, results);
      });
      return results;
    }

    function getCollapsedButtons() {
      return getAllButtonsDeep(document).filter(
        btn =>
          btn.getAttribute("aria-expanded") === "false" &&
          btn.className.includes("ecs-next-card__expand-button")
      );
    }

    async function clickCollapsed(label) {
      const buttons = getCollapsedButtons();
      console.log(`[Experian] ${label}: ${buttons.length} collapsed`);
      for (const btn of buttons) {
        btn.scrollIntoView({ block: "center", behavior: "smooth" });
        await wait(400);
        btn.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, view: window }));
        await wait(30);
        btn.dispatchEvent(new MouseEvent("mouseup", { bubbles: true, cancelable: true, view: window }));
        await wait(30);
        btn.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, view: window }));
        await wait(1500);
        console.log(`[Experian] Clicked "${btn.textContent?.trim()}" → aria-expanded="${btn.getAttribute("aria-expanded")}"`);
      }
      return buttons.length;
    }

    async function scrollFull() {
      const h = document.body.scrollHeight;
      for (let y = 0; y <= h; y += 300) { window.scrollTo(0, y); await wait(120); }
      await wait(1500);
    }

    await scrollFull();
    const pass1 = await clickCollapsed("Pass 1");
    await scrollFull();
    const pass2 = await clickCollapsed("Pass 2");

    // Final render scroll
    let h = document.body.scrollHeight;
    for (let y = 0; y <= h; y += 200) { window.scrollTo(0, y); await wait(100); }
    await wait(1000);
    window.scrollTo(0, 0);
    await wait(500);

    const allBtns = getAllButtonsDeep(document).filter(b => b.className.includes("ecs-next-card__expand-button"));
    const nowOpen = allBtns.filter(b => b.getAttribute("aria-expanded") === "true").length;
    const stillClosed = allBtns.filter(b => b.getAttribute("aria-expanded") === "false").length;

    return { pass1Clicked: pass1, pass2Clicked: pass2, nowOpen, stillClosed };
  }, [], "MAIN", false, tabId);

  logA(`Expand done — pass1=${expandResult.pass1Clicked} pass2=${expandResult.pass2Clicked} | open=${expandResult.nowOpen} stillClosed=${expandResult.stillClosed}`);
  await sleep(2000);

  // ── Flatten full DOM + POST directly from inside the page ──
  // The URL is passed as an arg so the injected function can
  // reference it (injected functions have no closure access).
  // ──────────────────────────────────────────────────────────
  logA("Capturing full HTML and sending to Python server...");

  const saveResult = await run(async (saveUrl) => {

    // Build full HTML string including all shadow DOM content
    function flatten(node, depth = 0) {
      if (!node || depth > 200) return "";

      // Text node — escape HTML entities
      if (node.nodeType === 3) {
        return (node.textContent || "").replace(
          /[&<>]/g,
          c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])
        );
      }

      if (node.nodeType !== 1) return "";

      const tag = node.tagName.toLowerCase();
      let html = `<${tag}`;
      for (let i = 0; i < node.attributes.length; i++) {
        const { name, value } = node.attributes[i];
        html += ` ${name}="${value.replace(/"/g, "&quot;")}"`;
      }
      html += ">";

      // Inline shadow root content so Python sees everything
      if (node.shadowRoot) {
        for (const child of node.shadowRoot.childNodes) {
          html += flatten(child, depth + 1);
        }
      }
      for (const child of node.childNodes) {
        html += flatten(child, depth + 1);
      }

      return html + `</${tag}>`;
    }

    const fullHtml = flatten(document.documentElement);
    const sizeKB = Math.round(fullHtml.length / 1024);
    console.log(`[Experian] HTML size: ${sizeKB} KB — posting directly to Python...`);

    // POST from inside the page — bypasses executeScript IPC entirely
    try {
      const res = await fetch(saveUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ html: fullHtml }),
      });
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      const json = await res.json();
      return { ok: true, sizeKB, ...json };
    } catch (err) {
      return { ok: false, sizeKB, error: err.message };
    }

  }, [SAVE_HTML_URL], "MAIN", false, tabId);

  // saveResult = { ok, sizeKB, saved_path, file_size_kb }  OR  { ok:false, sizeKB, error }
  return saveResult;
}


// ═══════════════════════════════════════════════════════════
//  STEP: TRIGGER EXTRACTION  (Python reads the saved file)
// ═══════════════════════════════════════════════════════════

async function runExtraction(recordId = "12316") {
  logA("Asking Python to extract from saved file...");

  const res = await fetch(EXTRACT_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ record_id: recordId }),
    // Note: no html in body — Python reads current_report.html from disk
  });

  if (!res.ok) throw new Error(`Extract server responded: ${res.status}`);

  const data = await res.json();

  if (data._errors) {
    logA("⚠ Partial extraction errors: " + JSON.stringify(data._errors));
  }

  return data;
}


// ═══════════════════════════════════════════════════════════
//  SUMMARY LOGGER
// ═══════════════════════════════════════════════════════════

function logFullSummary(data, title) {
  if (!data) return;

  const name = data?.personal_information?.identification?.[0]?.Name || "N/A";
  const contactInfo = data?.personal_information?.contact_information || [];
  const score = data?.credit_score?.credit_score || "N/A";
  const usage = data?.credit_score?.credit_usage || "no usage info";
  const openAccs = data?.accounts?.open_accounts || [];
  const closedAccs = data?.accounts?.closed_accounts || [];
  const inqs = data?.inquiries?.hard_inquires || [];
  const cols = data?.collection?.collection_details || [];

  log(`\n>>> ${title} <<<`);
  logA(`SCORE: ${score}  (Usage: ${usage})`);
  logA(`NAME:  ${name}`);

  if (contactInfo.length > 0) {
    logA("\n--- CONTACT INFO ---");
    contactInfo.forEach(c => {
      if (c.Address) logA(`  Address: ${c.Address}`);
      if (c.phone) logA(`  Phone:   ${c.phone}`);
    });
  }

  if (inqs.length > 0) {
    logA(`\n--- INQUIRIES (${inqs.length}) ---`);
    inqs.forEach(iq => logA(`  ${iq.company}  (${iq.date})`));
  }

  if (cols.length > 0) {
    logA(`\n--- COLLECTIONS (${cols.length}) ---`);
    cols.forEach(cl => logA(`  ${cl.company}  (${cl.date})`));
  }

  if (openAccs.length > 0) {
    logA(`\n--- OPEN ACCOUNTS (${openAccs.length}) ---`);
    openAccs.forEach(a => logA(`  ${a.account_name}: ${a.balance}  [${a.account_status}]  opened: ${a.date_opened}`));
  }

  if (closedAccs.length > 0) {
    logA(`\n--- CLOSED ACCOUNTS (${closedAccs.length}) ---`);
    closedAccs.forEach(a => logA(`  ${a.account_name}: ${a.balance}  [${a.account_status}]  opened: ${a.date_opened}`));
  }
}


// ═══════════════════════════════════════════════════════════
//  BUTTON: FETCH CREDENTIALS
// ═══════════════════════════════════════════════════════════

document.getElementById("btn-fetch").addEventListener("click", async () => {
  log("Fetching credentials...");
  try {
    const resp = await fetch(FETCH_API);
    const cred = await resp.json();
    if (!cred.status) { log("No pending user found."); return; }
    await chrome.storage.local.set({ cred });
    showCred(cred);
    log(`Credentials OK\nID:   ${cred.automated_data_id}\nUser: ${cred.username}`);
  } catch (e) {
    log("Error fetching credentials: " + e.message);
  }
});


// ═══════════════════════════════════════════════════════════
//  BUTTON: FILL LOGIN
// ═══════════════════════════════════════════════════════════

document.getElementById("btn-fill-login").addEventListener("click", async () => {
  const { cred } = await chrome.storage.local.get("cred");
  if (!cred) { log("Fetch credentials first!"); return; }
  await fillLogin(cred, null);
});


// ═══════════════════════════════════════════════════════════
//  BUTTON: SUBMIT LOGIN
// ═══════════════════════════════════════════════════════════

document.getElementById("btn-submit-login").addEventListener("click", async () => {
  log("Submitting login...");
  await run(() => {
    const btn = document.querySelector("#button-submit, button[type='submit']");
    if (btn) btn.click();
  });
  logA("Submitted.");
});


// ═══════════════════════════════════════════════════════════
//  BUTTON: NAVIGATE TO REPORT
// ═══════════════════════════════════════════════════════════

document.getElementById("btn-go-report").addEventListener("click", async () => {
  const t = await getTab();
  await chrome.tabs.update(t.id, { url: REPORT_URL });
  log("Navigated to full credit report.\nWaiting for content to load...");
});


// ═══════════════════════════════════════════════════════════
//  BUTTON: EXTRACT REPORT
//
//  Step 1: Page expands all sections, flattens full DOM HTML,
//          POSTs it directly to /save-html →
//          Python writes C:\credit\experian-extension\temp\current_report.html
//          (always overwrites — no accumulation)
//
//  Step 2: Popup calls /extract →
//          Python reads current_report.html from disk,
//          runs all 5 extractors, returns structured JSON
// ═══════════════════════════════════════════════════════════

document.getElementById("btn-extract-report").addEventListener("click", async () => {
  log(">>> STARTING EXTRACTION <<<");

  const t = await getTab();
  if (!t.url.includes("report/experian")) {
    log("ERROR: Wrong page.\nPlease click 'Go to Full Credit Report' first.");
    return;
  }

  const tabId = t.id;
  const { cred } = await chrome.storage.local.get("cred");
  const recordId = cred?.automated_data_id || "12316";

  // ── Step 1: expand + POST HTML from inside the page ────
  const saveResult = await expandAndSaveHTML(tabId);

  if (!saveResult?.ok) {
    log(`ERROR: Failed to save HTML.\n${saveResult?.error || "Unknown error"}\nMake sure extractor_server.py is running on port 5555.`);
    return;
  }

  logA(`✓ HTML saved  (${saveResult.sizeKB} KB → ${saveResult.saved_path})`);

  if (saveResult.sizeKB < 300) {
    logA("WARNING: HTML seems small — Angular may not have fully rendered yet.");
  }

  // ── Step 2: tell Python to read the file and extract ───
  let data;
  try {
    data = await runExtraction(recordId);
  } catch (err) {
    log(`ERROR: Extraction failed.\n${err.message}`);
    return;
  }

  await chrome.storage.local.set({ extracted: data });

  logFullSummary(data, "EXTRACTION COMPLETE");
  logA("\n>>> Done. Click 'Post to API' to send data. <<<");
});

// test
// ═══════════════════════════════════════════════════════════
//  BUTTON: POST TO API
// ═══════════════════════════════════════════════════════════

document.getElementById("btn-post-api").addEventListener("click", async () => {
  const { cred, extracted } = await chrome.storage.local.get(["cred", "extracted"]);
  if (!cred) { log("No credentials — fetch first."); return; }
  if (!extracted) { log("No data — extract report first."); return; }

  logFullSummary(extracted, "SUMMARY — API POSTING IS DISABLED");
  logA("\n>>> Store API calls are currently disabled. <<<");
  logA("Data extracted successfully and stored locally.");
  logA("Re-enable posting when ready.");

  // ── To re-enable, uncomment: ──
  // try {
  //   const res = await fetch(STORE_API, {
  //     method:  "POST",
  //     headers: { "Content-Type": "application/json" },
  //     body:    JSON.stringify({ cred, data: extracted }),
  //   });
  //   const json = await res.json();
  //   logA("Store API response: " + JSON.stringify(json));
  // } catch (e) {
  //   logA("Store API error: " + e.message);
  // }
});


// ═══════════════════════════════════════════════════════════
//  BUTTON: FULL AUTO RUN
// ═══════════════════════════════════════════════════════════

document.getElementById("btn-full-auto").addEventListener("click", async () => {
  log("Full auto run starting...");
  try {
    // 1. Fetch creds
    const resp = await fetch(FETCH_API);
    const cred = await resp.json();
    if (!cred.status) { log("No pending user found."); return; }
    await chrome.storage.local.set({ cred, extracted: {} });
    showCred(cred);
    logA(`Got credentials | id=${cred.automated_data_id}`);

    // 2. Open login page
    const tab = await getTab();
    const tabId = tab.id;
    await chrome.tabs.update(tabId, { url: LOGIN_URL });
    logA("Opened login page — waiting 12s...");
    await sleep(12000);

    // 3. Fill + submit login
    await fillLogin(cred, tabId);
    await sleep(1000);
    logA("Submitting login...");
    await run(() => {
      const btn = document.querySelector("#button-submit, button[type='submit']");
      if (btn) btn.click();
    }, [], "MAIN", false, tabId);
    await sleep(5000);

    // 4. Handle verification
    logA("Handling verification...");
    const ok = await handleVerification(cred, tabId);
    if (!ok) { logA("Login failed — stopping."); return; }

    // 5. Go to full report
    logA("Navigating to full credit report...");
    await chrome.tabs.update(tabId, { url: REPORT_URL });
    logA("Waiting 35s for report to fully render...");
    await sleep(35000);

    // 6. Expand + POST HTML from inside the page
    const saveResult = await expandAndSaveHTML(tabId);
    if (!saveResult?.ok) {
      logA("ERROR: Failed to save HTML — " + (saveResult?.error || "unknown"));
      return;
    }
    logA(`✓ HTML saved  (${saveResult.sizeKB} KB → ${saveResult.saved_path})`);

    // 7. Extract
    let data;
    try {
      data = await runExtraction(cred.automated_data_id);
    } catch (err) {
      logA("ERROR: Extraction failed — " + err.message);
      return;
    }
    await chrome.storage.local.set({ extracted: data });

    // 8. Post
    document.getElementById("btn-post-api").click();

  } catch (e) {
    logA("Error: " + e.message);
    console.error(e);
  }
});


// ═══════════════════════════════════════════════════════════
//  RUNTIME MESSAGE LISTENER
// ═══════════════════════════════════════════════════════════

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type === "STATUS") log(msg.text);
  if (msg.type === "EXTRACTED") {
    chrome.storage.local.set({ extracted: msg.data });
    logFullSummary(msg.data, "EXTRACTION COMPLETE");
    logA("\n>>> SCROLL UP TO REVIEW EVERYTHING <<<");
  }
});