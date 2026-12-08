const node = (id) => document.getElementById(id);
const country = {US: "United States", UK: "United Kingdom", KE: "Kenya"};
const exampleNames = {
  "us-flight": "US flight cancellation",
  "us-credit": "US credit card billing error",
  "uk-return": "UK distance-sale return",
  "uk-defect": "UK defective goods",
  "ke-payment-complaint": "Kenya payment-service complaint",
  "ke-subscription-follow-up": "Kenya subscription follow-up",
};
const labels = {
  ke_verified_working_day: "Checked working date for the nominal 15th day",
  first_statement_sent: "Date the first statement showing the error was sent",
  payment_service_occurrence: "Date the disputed payment service event occurred",
  goods_received: "Date the goods came into your possession",
  amount_minor: "Ticket price in USD cents",
  ke_payment_service_covered: "Provider and service covered by Kenya’s National Payment System Regulations",
  ke_single_verified_occurrence: "Single occurrence date verified against the payment record",
  qualifying_distance_goods_contract: "Covered distance-sale goods contract",
  no_cancellation_exception: "No cancellation exception applies",
};
const controls = ["rule-checked", "route-checked", "assess", "download", "load", "reset"];
const state = { registry: null, case: null };

function label(key) {
  return labels[key] || key.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}

function element(tag, text = "") {
  const item = document.createElement(tag);
  item.textContent = text;
  return item;
}

function options(select, entries) {
  select.replaceChildren(...entries.map(([value, text]) => new Option(text, value)));
}

function field(container, text, control) {
  const caption = element("label", text);
  caption.append(control);
  container.append(caption);
}

function checkField(container, text, checked, handler) {
  const caption = element("label");
  caption.className = "verify";
  const input = element("input");
  input.type = "checkbox";
  input.checked = checked;
  input.addEventListener("change", () => handler(input.checked));
  caption.append(input, text);
  container.append(caption);
}

function setCase(caseData, checked = false) {
  if (!Object.hasOwn(country, caseData.jurisdiction)
      || !Object.hasOwn(state.registry.disputes, caseData.dispute_type)) {
    throw new Error("Choose a US, UK, or Kenya case in one of the listed dispute types.");
  }
  state.case = caseData;
  node("jurisdiction").value = caseData.jurisdiction;
  node("dispute").value = caseData.dispute_type;
  node("jurisdiction-confirmed").checked = !!caseData.jurisdiction_confirmed;
  node("facts-confirmed").checked = !!caseData.facts_confirmed;
  node("rule-checked").checked = checked;
  node("route-checked").checked = checked;
  node("results").replaceChildren();
  renderFields();
  syncEditor();
}

function ruleDetails() {
  const route = state.registry.jurisdictions[state.case.jurisdiction]?.[state.case.dispute_type];
  return [route, state.registry.rules[route?.rule]];
}

function renderFields() {
  const [route, rule] = ruleDetails();
  const dates = node("dates"), facts = node("facts"), evidence = node("evidence");
  for (const container of [dates, facts, evidence]) container.replaceChildren();
  for (const name of rule?.dates || []) {
    const day = element("input");
    day.type = "date";
    day.value = state.case.dates?.[name] || "";
    day.addEventListener("change", () => {
      state.case.dates ||= {};
      if (day.value) state.case.dates[name] = day.value;
      else delete state.case.dates[name];
      invalidate();
    });
    field(dates, label(name), day);
  }
  if (rule?.calculation === "airfare_refund") {
    const amount = element("input");
    amount.type = "number";
    amount.min = 1;
    amount.step = 1;
    amount.value = state.case.amount?.minor_units || "";
    amount.addEventListener("change", () => {
      if (amount.value) state.case.amount = {currency: "USD", minor_units: Number(amount.value)};
      else delete state.case.amount;
      invalidate();
    });
    field(dates, label("amount_minor"), amount);
  }
  if (rule?.calculation === "ke_payment_complaint") {
    const verifiedDay = element("input");
    verifiedDay.type = "date";
    verifiedDay.value = state.case.ke_verified_working_day || "";
    verifiedDay.addEventListener("change", () => {
      if (verifiedDay.value) state.case.ke_verified_working_day = verifiedDay.value;
      else delete state.case.ke_verified_working_day;
      invalidate();
    });
    field(dates, label("ke_verified_working_day"), verifiedDay);
  }
  for (const name of rule?.facts || []) {
    const selector = element("select");
    options(selector, [["", "Unknown"], ["true", "Yes"], ["false", "No"]]);
    selector.value = String(state.case.facts?.[name] ?? "");
    selector.addEventListener("change", () => {
      state.case.facts ||= {};
      if (selector.value) state.case.facts[name] = selector.value === "true";
      else delete state.case.facts[name];
      invalidate();
    });
    field(facts, label(name), selector);
  }
  evidence.append(element("h3", "Reviewed evidence"));
  const checklist = state.registry.disputes[state.case.dispute_type].evidence;
  for (const kind of checklist) {
    const find = () => (state.case.evidence || []).find((item) => item.kind === kind);
    checkField(evidence, label(kind), find()?.status === "reviewed", (checked) => {
      state.case.evidence ||= [];
      let item = find();
      if (!item) {
        const next = Math.max(0, ...state.case.evidence.map((entry) => Number(entry.id.slice(1)))) + 1;
        item = {id: "E" + next, kind};
        state.case.evidence.push(item);
      }
      item.status = checked ? "reviewed" : "reported";
      invalidate();
    });
    if (kind === "statement" && rule?.calculation === "ke_payment_complaint") {
      checkField(evidence, "Payment record shows the entered occurrence date", !!find()?.observed_dates?.payment_service_occurrence, (checked) => {
        const evidenceItem = find();
        if (!evidenceItem || !state.case.dates?.payment_service_occurrence) {
          renderFields();
          report("Enter the occurrence date and mark the statement reviewed first.", true);
          return;
        }
        evidenceItem.observed_dates ||= {};
        if (checked) evidenceItem.observed_dates.payment_service_occurrence = state.case.dates.payment_service_occurrence;
        else delete evidenceItem.observed_dates.payment_service_occurrence;
        invalidate();
      });
    }
  }
  const sourceLinks = node("source-links");
  sourceLinks.replaceChildren();
  const sources = [rule?.source, ...(rule?.supporting_sources || []), route?.route].filter(Boolean);
  if (sources.length) {
    const list = element("ul");
    for (const source of sources) {
      const item = element("li");
      const anchor = element("a", source.title);
      anchor.href = source.url;
      anchor.target = "_blank";
      anchor.rel = "noreferrer";
      item.append(anchor);
      list.append(item);
    }
    sourceLinks.append(list);
  }
}

function syncEditor() {
  node("case-json").value = JSON.stringify(state.case, null, 2);
}

function invalidate() {
  node("rule-checked").checked = false;
  node("route-checked").checked = false;
  node("results").replaceChildren();
  syncEditor();
}

function report(message, error = false) {
  const target = node("results");
  target.className = error ? "error" : "";
  target.replaceChildren(element("p", message));
}

function showAssessment(result) {
  const target = node("results");
  target.className = "";
  const statuses = {verified_rule_match: "Reviewed rule matches", uncertain: "More verification needed", unsupported: "Outside automated calculation coverage"};
  target.replaceChildren(element("h3", statuses[result.status]));
  if (result.calculation?.deadline) target.append(element("p", "Calculated date: " + result.calculation.deadline));
  const refund = result.calculation?.potential_refund;
  if (refund) target.append(element("p", "Potential ticket refund: " + new Intl.NumberFormat("en", {style: "currency", currency: refund.currency}).format(refund.minor_units / 100)));
  const messages = [...result.reasons];
  if (result.escalation) messages.push(result.escalation.route_note);
  if (result.evidence.not_reviewed.length) messages.push("Evidence still to review: " + result.evidence.not_reviewed.map(label).join(", ") + ".");
  if (result.follow_up) {
    messages.push(result.follow_up.next_action);
    if (result.follow_up.promised_reply) {
      messages.push("Business’s promised reply date: " + result.follow_up.promised_reply.date + ".");
    }
  }
  const items = element("ul");
  items.append(...messages.map((message) => element("li", message)));
  target.append(items);
}

async function fetchJSON(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error("Could not load ClaimKit data.");
  return response.json();
}

function blankCase() {
  return {
    schema_version: 1, case_id: "CK-0001",
    jurisdiction: node("jurisdiction").value || "US",
    dispute_type: node("dispute").value || "refunds_returns",
  };
}

async function evaluate(download) {
  if (node("case-json").value !== JSON.stringify(state.case, null, 2)) {
    report("Apply the pending JSON edits before assessing or exporting.", true);
    return;
  }
  controls.forEach((id) => { node(id).disabled = true; });
  try {
    const body = {
      case: state.case,
      rule_source_checked: node("rule-checked").checked,
      route_source_checked: node("route-checked").checked,
    };
    const response = await fetch(download ? "/api/package" : "/api/assessment", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error((await response.json()).error);
    if (download) {
      const url = URL.createObjectURL(await response.blob());
      const anchor = element("a");
      anchor.href = url;
      anchor.download = body.case.case_id + ".zip";
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      report("Package downloaded. Review the drafts before sharing.");
    } else {
      showAssessment(await response.json());
    }
  } catch (error) {
    report(error.message || "Case processing failed.", true);
  } finally {
    controls.forEach((id) => { node(id).disabled = false; });
  }
}

async function start() {
  try {
    const catalog = await fetchJSON("/api/catalog");
    state.registry = catalog.registry;
    options(node("jurisdiction"), Object.entries(country));
    options(node("dispute"), Object.entries(state.registry.disputes).map(([key, item]) => [key, item.label]));
    options(node("sample"), catalog.examples.map((key) => [key, exampleNames[key]]));
    setCase(blankCase());
    for (const id of ["jurisdiction", "dispute", "reset"]) {
      node(id).addEventListener(id === "reset" ? "click" : "change", () => setCase(blankCase()));
    }
    for (const [id, property] of [["jurisdiction-confirmed", "jurisdiction_confirmed"], ["facts-confirmed", "facts_confirmed"]]) {
      node(id).addEventListener("change", () => {
        state.case[property] = node(id).checked;
        invalidate();
      });
    }
    node("load").addEventListener("click", async () => {
      try {
        const path = "/api/examples/" + encodeURIComponent(node("sample").value);
        setCase(await fetchJSON(path), true);
        report("Synthetic example loaded using the dated source snapshot.");
      } catch (error) {
        report(error.message, true);
      }
    });
    node("apply-json").addEventListener("click", async () => {
      try {
        const value = JSON.parse(node("case-json").value);
        const response = await fetch("/api/assessment", {
          method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({case: value}),
        });
        if (!response.ok) throw new Error((await response.json()).error);
        setCase(value);
        report("Case JSON applied. Recheck the official sources before exporting.");
      } catch (error) {
        report(error instanceof SyntaxError ? "Enter valid case JSON." : error.message, true);
      }
    });
    node("assess").addEventListener("click", () => evaluate(false));
    node("download").addEventListener("click", () => evaluate(true));
  } catch (error) {
    report(error.message, true);
  }
}

start();
