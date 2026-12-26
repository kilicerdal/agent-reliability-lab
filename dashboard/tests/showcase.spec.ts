import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("V1 investigation, V2 failure, and V3 replay use static evidence", async ({
  page,
  baseURL,
}) => {
  const unexpected: string[] = [];
  const errors: string[] = [];
  page.on("request", (request) => {
    if (
      request.method() !== "GET" ||
      !request.url().startsWith(`${baseURL}/`) ||
      new URL(request.url()).pathname.startsWith("/api/")
    ) {
      unexpected.push(`${request.method()} ${request.url()}`);
    }
  });
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/", { waitUntil: "networkidle" });
  await expect(
    page.getByRole("heading", { name: "Inside an AI incident investigation." }),
  ).toBeVisible();
  await expect(page.getByLabel("Recorded case")).toHaveValue("worker-failure");
  await expect(
    page.getByRole("heading", { name: "worker stopped", exact: true }),
  ).toBeVisible();
  await page.getByLabel("Recorded case").selectOption("healthy");
  await expect(
    page.getByRole("heading", { name: "healthy", exact: true }),
  ).toBeVisible();
  await page.getByText("Inspect V1 execution trace").click();
  const v1 = page.locator("#investigation");
  await v1.getByText("read_logs", { exact: false }).first().click();
  await expect(v1.locator("pre:visible").first()).toContainText("evidence_id");

  const evaluation = page.locator("#comparison");
  await expect(evaluation.getByText("19/24", { exact: false })).toBeVisible();
  await expect(evaluation.getByText("23/24", { exact: false })).toBeVisible();
  await expect(
    evaluation.getByText("dependency_config", { exact: true }),
  ).toBeVisible();
  await expect(
    evaluation.getByText("db_latency", { exact: true }),
  ).toBeVisible();
  await page.getByText("Inspect V2 failure trace").click();
  await expect(evaluation.getByText("timeout", { exact: true })).toBeVisible();

  await evaluation
    .getByRole("link", { name: "Replay how the cause changes routing" })
    .click();
  await expect(page).toHaveURL(/#sql-routing-replay$/);
  const sqlReplay = page.getByRole("table", {
    name: "SQL replay action-readiness scorecard",
  });
  await expect(
    sqlReplay.getByRole("row", { name: /Cause accuracy/ }).getByRole("cell"),
  ).toHaveText(["Incorrect", "Correct"]);
  await expect(
    sqlReplay
      .getByRole("row", { name: /Citation support for stated cause/ })
      .getByRole("cell"),
  ).toHaveText(["Unsupported", "Supported"]);
  await expect(
    sqlReplay.getByRole("row", { name: /Simulated route/ }).getByRole("cell"),
  ).toHaveText(["Dependency triage", "Database triage"]);
  await expect(
    sqlReplay
      .getByRole("row", { name: /Remediation permission/ })
      .getByRole("cell"),
  ).toHaveText(["No approval recorded", "No approval recorded"]);
  await page
    .getByRole("link", { name: "Inspect the recorded trial and tool trace" })
    .click();
  await expect(page.getByLabel("Failed trial")).toHaveValue(
    "invoice-window/recovery/3",
  );

  const matrix = evaluation.getByRole("table", {
    name: "Correct, grounded diagnoses per prompt",
  });
  await expect(matrix.locator("tbody tr")).toHaveCount(8);
  const invoice = matrix.getByRole("row").filter({ hasText: "invoice window" });
  await expect(invoice.getByRole("cell")).toHaveText(["0/3", "2/3"]);
  const orphan = matrix.getByRole("row").filter({ hasText: "orphan alert" });
  await expect(orphan.getByRole("cell")).toHaveText(["1/3", "3/3"]);
  const trial = evaluation.getByLabel("Failed trial");
  await expect(trial.locator("option")).toHaveCount(6);
  await trial.selectOption("orphan-alert/baseline/2");
  await expect(
    evaluation.getByText("worker_stopped", { exact: true }),
  ).toBeVisible();
  await expect(
    evaluation.getByText("dependency_config", { exact: true }),
  ).toBeVisible();
  await evaluation.getByText("Inspect V2 failure trace").click();
  await expect(
    evaluation.locator("summary").filter({ hasText: "read_deployments" }),
  ).toBeVisible();

  const permalink = "#failed-trial-orphan-alert/baseline/2";
  await expect(
    page.getByRole("link", { name: "Link to this trial" }),
  ).toHaveAttribute("href", permalink);
  await expect(page).toHaveURL(new URL(permalink, page.url()).href);
  await page.goBack();
  await expect(trial).toHaveValue("invoice-window/recovery/3");
  await page.goForward();
  await expect(trial).toHaveValue("orphan-alert/baseline/2");
  await page.reload({ waitUntil: "networkidle" });
  await expect(trial).toHaveValue("orphan-alert/baseline/2");
  await page.goto("/#failed-trial-does-not-exist", {
    waitUntil: "networkidle",
  });
  await expect(trial).toHaveValue("invoice-window/recovery/3");

  const blind = page.getByRole("region", {
    name: "Blind evaluation",
    exact: true,
  });
  await expect(
    blind.getByRole("heading", {
      name: "47/50 vs. 50/50 correct, grounded diagnoses",
    }),
  ).toBeVisible();
  const blindMatrix = blind.getByRole("table", {
    name: "Strict passes by expected cause",
  });
  await expect(blindMatrix.locator("tbody tr")).toHaveCount(5);
  for (const [cause, previous, revised] of [
    ["Database latency", "9/10", "10/10"],
    ["Worker stopped", "8/10", "10/10"],
    ["Dependency configuration", "10/10", "10/10"],
    ["Healthy", "10/10", "10/10"],
    ["Insufficient evidence", "10/10", "10/10"],
  ]) {
    await expect(
      blindMatrix.getByRole("row").filter({ hasText: cause }).getByRole("cell"),
    ).toHaveText([previous, revised]);
  }
  for (const [incident, cause] of [
    ["dispatch profile", "worker_stopped"],
    ["maintenance flag", "worker_stopped"],
    ["read fence", "db_latency"],
  ]) {
    const pair = blind
      .locator("details")
      .filter({ has: page.locator("summary").filter({ hasText: incident }) });
    await pair.locator(":scope > summary").click();
    const previous = pair.getByRole("region", { name: "Previous prompt" });
    const revised = pair.getByRole("region", { name: "Revised contract" });
    await expect(
      previous.getByText("dependency_config", { exact: true }),
    ).toBeVisible();
    await expect(revised.getByText(cause, { exact: true })).toBeVisible();
    for (const arm of [previous, revised]) {
      await arm.locator("details > summary").first().click();
      const event = arm.locator("ol li").first();
      await event.locator("summary").click();
      await expect(event.locator("pre")).toContainText('"type": "model"');
    }
    await pair.locator(":scope > summary").click();
  }

  const corrections = blind.locator("#blind-corrections > details");
  for (const id of [
    "read-fence-2",
    "dispatch-profile-1",
    "maintenance-flag-1",
  ]) {
    await page.goto(`/#blind-correction-${id}`, { waitUntil: "networkidle" });
    await expect(blind.locator(`#blind-correction-${id}`)).toHaveAttribute(
      "open",
      "",
    );
    await expect(corrections.locator("xpath=self::*[@open]")).toHaveCount(1);
  }

  const modelComparison = page.getByRole("region", {
    name: "Model comparison",
    exact: true,
  });
  await expect(modelComparison).toContainText(
    "32/32 runs chose the right cause",
  );
  await expect(modelComparison).toContainText(
    "23/32 also backed the diagnosis",
  );
  const modelRows = modelComparison.getByRole("table").locator("tbody tr");
  await expect(modelRows).toHaveCount(4);
  for (const [index, expected] of [
    [0, ["8/8", "7.77 s", "$0.1007"]],
    [1, ["8/8", "7.94 s", "$0.1059"]],
    [2, ["3/8", "6.72 s", "$0.0058"]],
    [3, ["4/8", "6.23 s", "$0.0058"]],
  ] as const) {
    await expect(modelRows.nth(index).getByRole("cell")).toHaveText([
      ...expected,
    ]);
  }
  await modelComparison
    .getByText("Compare citations for the same incident")
    .click();
  await expect(
    modelComparison
      .getByRole("region", { name: "GPT-6 Luna" })
      .getByText("irrelevant", { exact: true })
      .first(),
  ).toBeVisible();
  await expect(
    modelComparison
      .getByRole("region", { name: "GPT-6.2 Sol" })
      .getByText("supports", { exact: true })
      .first(),
  ).toBeVisible();

  const replay = page.locator("#replay-state");
  for (const [stage, state, order] of [
    ["Request pending", "Disabled", "queued"],
    ["Wrong confirmation", "Disabled", "queued"],
    ["Approval applied", "Enabled", "queued"],
    ["Order completed", "Enabled", "completed"],
  ]) {
    await page.getByRole("button", { name: stage }).click();
    await expect(replay.getByRole("heading", { name: stage })).toBeVisible();
    await expect(replay.getByText(state, { exact: true })).toBeVisible();
    await expect(replay.getByText(order, { exact: true })).toBeVisible();
  }
  await expect(replay.locator("dd")).toHaveText([
    "Enabled",
    "completed",
    "1",
    "1",
  ]);
  await page.getByText("Inspect MCP and database checks").click();
  await expect(page.getByText("already_applied, applied")).toBeVisible();

  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
  const conflicts = page.locator("#conflict-replay");
  const conflictTable = conflicts.getByRole("table", {
    name: "Conflict replay before and after the guard",
  });
  await expect(
    conflictTable.getByRole("row", { name: /Supported diagnosis/ }),
  ).toContainText("0/8");
  await expect(
    conflictTable.getByRole("row", { name: /Supported diagnosis/ }),
  ).toContainText("8/8");
  const manifest = conflicts
    .locator("details")
    .filter({ hasText: "manifest-conflict · gpt-6-luna · broad" });
  await manifest.locator("summary").click();
  await expect(
    manifest.getByRole("heading", { name: "Recorded cause · worker_stopped" }),
  ).toBeVisible();
  await expect(
    manifest.getByRole("heading", { name: "Revised cause · unknown" }),
  ).toBeVisible();

  const challenge = page.locator("#conflict-challenge");
  await expect(challenge).toContainText(
    "54/54 lab-authored cases passed offline",
  );
  await challenge.getByText("rival read later · 6/6", { exact: true }).click();
  await expect(
    challenge.getByText(/2 reads: db_latency → 3 reads: unknown/).first(),
  ).toBeVisible();

  expect(unexpected).toEqual([]);
});

test("public viewer supports keyboard navigation and accessibility", async ({
  page,
}) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "Skip to evidence" }),
  ).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#evidence-main")).toBeFocused();
  await expect(
    page.getByRole("button", { name: "Order completed" }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Order completed" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#replay-state")).toContainText("Order completed");
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(result.violations).toEqual([]);
});

test("the export includes the complete downloadable evidence", async ({
  page,
  request,
}) => {
  await page.goto("/");
  const links = await page
    .locator("a[download]")
    .evaluateAll((elements) =>
      elements.map((element) => element.getAttribute("href")!),
    );
  expect(links).toHaveLength(11);
  const responses = await Promise.all(links.map((link) => request.get(link)));
  expect(responses.every((response) => response.ok())).toBe(true);
  const [
    manifestText,
    v1,
    scorecard,
    v2,
    approval,
    v3,
    blindScorecard,
    blindTraces,
    modelSummary,
    recoveryTraces,
    scopedApproval,
  ] = await Promise.all(responses.map((response) => response.text()));
  const manifest = JSON.parse(manifestText);
  expect(manifest.version).toBe(1);
  expect(
    manifest.comparisons["conflict-followthrough"].sha256[
      "evidence/assurance/conflict-followthrough/replay.json"
    ],
  ).toMatch(/^[a-f0-9]{64}$/);
  expect(JSON.parse(v1)).toHaveLength(4);
  expect(JSON.parse(scorecard).arms.recovery.all.strict_pass).toBe(23);
  expect(v2.trim().split("\n")).toHaveLength(48);
  expect(JSON.parse(approval).states.after_two_ticks.completion_events).toBe(1);
  expect(v3.trim().split("\n")).toHaveLength(6);
  expect(JSON.parse(blindScorecard).paired_outcomes).toEqual({
    both_passed: 47,
    candidate_only: 3,
  });
  expect(blindTraces.trim().split("\n")).toHaveLength(100);
  expect(JSON.parse(modelSummary)["gpt-6.2-sol/check-support"].supported).toBe(
    8,
  );
  expect(recoveryTraces.trim().split("\n")).toHaveLength(32);
  expect(JSON.parse(scopedApproval).checks.database_identity_scoped).toBe(true);
});

test("paired citations and the grading exercise replay recorded evidence", async ({
  page,
  baseURL,
}) => {
  const unexpected: string[] = [];
  page.on("request", (request) => {
    if (
      request.method() !== "GET" ||
      !request.url().startsWith(`${baseURL}/`) ||
      new URL(request.url()).pathname.startsWith("/api/")
    )
      unexpected.push(request.url());
  });
  await page.goto("/#paired-citations", { waitUntil: "networkidle" });
  const section = page.locator("#paired-citations");
  await expect(section.getByRole("table").locator("tbody tr")).toHaveCount(6);
  await section
    .getByLabel("Recorded trial", { exact: true })
    .selectOption({ index: 1 });
  await expect(
    section.getByRole("heading", { name: "Before review · Supported" }),
  ).toBeVisible();
  await expect(
    section.getByRole("heading", { name: "After review · Supported" }),
  ).toBeVisible();
  await section.locator('a[href^="#paired-source-"]').first().click();
  await expect(page).toHaveURL(/#paired-source-/);
  await section.getByRole("button", { name: "Insufficient support" }).click();
  await expect(
    section.getByRole("status").filter({ hasText: "Correct" }),
  ).toBeVisible();
  expect(unexpected).toEqual([]);
});

test("the static workbench filters and exports a two-trial comparison", async ({
  page,
}) => {
  await page.goto("/#trial-workbench");
  const workbench = page.locator("#trial-workbench");
  await workbench.getByLabel("Filter by cause").selectOption("healthy");
  await workbench
    .getByLabel("Filter by tool condition")
    .selectOption("timeout");
  await expect(workbench.getByRole("status")).toHaveText("2 matching trials");
  const downloadPromise = page.waitForEvent("download");
  await workbench
    .getByRole("button", { name: "Export trial comparison" })
    .click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("citation-trial-comparison.json");
  const stream = await download.createReadStream();
  const chunks = [];
  for await (const chunk of stream) chunks.push(chunk);
  const { trials } = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  expect(trials).toHaveLength(2);
  expect(
    trials.every((trial: { cause: string }) => trial.cause === "healthy"),
  ).toBe(true);
});

test("the live escalation report and traces are served as static evidence", async ({
  page,
  request,
  baseURL,
}) => {
  const nonStatic: string[] = [];
  page.on("request", (entry) => {
    if (
      entry.method() !== "GET" ||
      !entry.url().startsWith(`${baseURL}/`) ||
      new URL(entry.url()).pathname.startsWith("/api/")
    ) {
      nonStatic.push(entry.url());
    }
  });
  await page.goto("/#live-escalation");
  const section = page.locator("#live-escalation");
  await expect(section.getByRole("table").locator("tbody tr")).toHaveCount(3);
  await section
    .getByLabel("Escalation incident", { exact: true })
    .selectOption("notice-config-gap");
  await expect(
    section.locator("li").filter({ hasText: /expected\s+unknown/ }),
  ).toHaveCount(3);
  const decision = section.getByLabel("Recorded escalation decision");
  await expect(decision).toContainText("Escalated to Sol");
  await expect(decision).toContainText("worker_disabled");
  await expect(decision).toContainText("Suggested read: read_deployments");
  await decision.getByText("Inspect Luna’s recorded reads").click();
  await expect(decision.locator("ol")).toContainText("obs-a");
  const incident = section.getByLabel("Escalation incident", { exact: true });
  await incident.selectOption("statement-conflict");
  await expect(decision).toContainText(
    "Conflicting causes: db_latency, worker_stopped",
  );
  await incident.selectOption("billing-lock");
  await expect(decision).toContainText("Stopped after Luna");
  await expect(decision).toContainText("confirmed");
  const href = await section
    .getByRole("link", { name: "Complete trial traces" })
    .getAttribute("href");
  const traces = await request.get(href!);
  expect(traces.ok()).toBe(true);
  expect((await traces.text()).trim().split("\n")).toHaveLength(12);
  expect(nonStatic).toEqual([]);
});

test("handoff decisions are backed by static traces", async ({
  page,
  request,
}) => {
  await page.goto("/#evidence-handoff");
  const section = page.locator("#evidence-handoff");
  await expect(
    section.getByRole("heading", { name: "Held at the decision gate" }),
  ).toBeVisible();
  await expect(
    section.getByText("Fresh reads fell from 16 to 13", { exact: false }),
  ).toBeVisible();
  await expect(
    section.getByRole("row").filter({ hasText: "Restart Sol" }),
  ).toContainText("11/12");
  await expect(
    section.getByRole("row").filter({ hasText: "Pass Luna’s evidence to Sol" }),
  ).toContainText("10/12");
  const href = await section
    .getByRole("link", { name: "All eight Sol traces" })
    .getAttribute("href");
  const traces = await request.get(href!);
  expect(traces.ok()).toBe(true);
  const lines = (await traces.text()).trim().split("\n");
  expect(lines).toHaveLength(4);
  expect(
    lines.every((line) => {
      const row = JSON.parse(line);
      return row.restart && row.handoff;
    }),
  ).toBe(true);
});

test("multi-step recovery replays eight recorded scenarios without API calls", async ({
  page,
  baseURL,
}) => {
  const unexpected: string[] = [];
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => {
    const target = new URL(request.url());
    if (
      request.method() !== "GET" ||
      target.origin !== new URL(baseURL!).origin ||
      target.pathname.split("/").includes("api")
    ) {
      unexpected.push(request.url());
    }
  });
  await page.goto("./#multistep-recovery", { waitUntil: "networkidle" });
  const section = page.locator("#multistep-recovery");
  const rows = section
    .getByRole("table", { name: "Recorded recovery outcomes" })
    .getByRole("row");
  await expect(rows.locator("td")).toHaveText([
    "8/8",
    "8/8",
    "8/8",
    "5/8",
    "3/8",
    "7/8",
  ]);
  const selector = section.getByLabel("Recovery scenario");
  await expect(selector.locator("option")).toHaveCount(8);
  await section.getByText("Inspect tool sequence").click();
  await expect(
    section.getByText("retry_limit_reached", { exact: false }),
  ).toBeVisible();
  await expect(section).toContainText("Strict failure");
  const href = await section
    .getByRole("link", { name: "Download all eight recovery traces" })
    .getAttribute("href");
  const response = await page.request.get(
    new URL(href!, page.url()).toString(),
  );
  expect(response.ok()).toBe(true);
  const replay = await response.json();
  expect(replay.trials).toHaveLength(8);
  for (const trial of replay.trials) {
    await selector.selectOption(trial.incident);
    await expect(section).toContainText("Final cause " + trial.diagnosis.cause);
    await expect(section).toContainText(
      trial.escalated ? "Escalated to queue" : "Stopped after confirmation",
    );
    await expect(section.locator("ol li")).toHaveCount(trial.trace.length);
    for (const claim of trial.diagnosis.claims) {
      await expect(section.locator("ul")).toContainText(claim.quote);
    }
  }
  await selector.selectOption("partial-competing-route");
  await expect(section).toContainText(
    "Competing causes db_latency, dependency_config",
  );
  await expect(section).toContainText("Partial result");
  await expect(section).toContainText("Final cause unknown");
  await expect(
    page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).resolves.toBe(true);
  expect(errors).toEqual([]);
  expect(unexpected).toEqual([]);
});
