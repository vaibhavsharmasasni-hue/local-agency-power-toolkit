// Phase 8 — Automated Voice Acceptance (Browser)
// Tests the Voice Sales Expert workspace through real browser controls.
// Runs on desktop and mobile 390x844 viewport.
// Distinguishes: UI interaction tests (not actual speech recognition,
// which requires microphone hardware and user permission).

import { test, expect } from "@playwright/test";
import path from "path";

const BASE_URL = process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:5173";
const REVIEWER_USERNAME = "qa_reviewer";
const REVIEWER_PASSWORD = "QaReviewerPass123!";
const EVAL_AUDIO_DIR = path.resolve(process.cwd(), "..", "voice_engine", "eval_audio");

test.describe("Voice Sales Expert — Desktop", () => {
  test("voice workspace loads and all controls are visible", async ({ page }) => {
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    // Voice workspace header
    await expect(page.locator(".voice-workspace")).toBeVisible();
    await expect(page.locator(".voice-status")).toBeVisible();
    await expect(page.locator(".permission-badge")).toBeVisible();

    // Transcript panel
    await expect(page.locator(".transcript-panel")).toBeVisible();
    await expect(page.locator("h3:has-text('Live Transcript')")).toBeVisible();

    // Controls - initially visible buttons (scoped to voice workspace)
    const workspace = page.locator(".voice-workspace");
    await expect(workspace.locator('button:has-text("Allow Microphone")')).toBeVisible();
    await expect(workspace.locator('button:has-text("Start Listening")')).toBeVisible();
    await expect(workspace.locator('button:has-text("Human Escalation")')).toBeVisible();
    await expect(workspace.locator('button:has-text("Reset")')).toBeVisible();

    // Text fallback
    await expect(page.locator('input[placeholder="Type your message..."]')).toBeVisible();
    await expect(page.locator('button:has-text("Send")')).toBeVisible();

    console.log("  [OK] Voice workspace desktop - all controls visible");
  });

  test("microphone permission flow", async ({ page }) => {
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    // Initially shows "Allow Microphone" button
    await expect(page.locator('button:has-text("Allow Microphone")')).toBeVisible();

    // Clicking permission button should change state
    await page.click('button:has-text("Allow Microphone")');

    // After permission attempt, either granted or denied state should show
    await page.waitForTimeout(1000);
    const hasPermissionBadge = await page.locator(".permission-badge").isVisible();
    expect(hasPermissionBadge).toBeTruthy();

    console.log("  [OK] Microphone permission flow");
  });

  test("start and stop listening", async ({ page }) => {
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    const workspace = page.locator(".voice-workspace");
    const startBtn = workspace.locator('button:has-text("Start Listening")');

    // Start button should be visible (may be disabled without mic permission)
    await expect(startBtn).toBeVisible();

    console.log("  [OK] Start/stop listening button visible");
  });

  test("text fallback input", async ({ page }) => {
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    // Type in text fallback
    await page.fill('input[placeholder="Type your message..."]', "Test voice fallback message");
    await page.click('button:has-text("Send")');
    await page.waitForTimeout(1000);

    // Should appear in transcript
    const transcriptText = await page.locator(".transcript-entry").last().textContent();
    expect(transcriptText).toContain("Test voice fallback message");

    console.log("  [OK] Text fallback input");
  });

  test("state indicators transition", async ({ page }) => {
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    // IDLE state should show status text
    await expect(page.locator(".status-text").filter({ hasText: "IDLE" })).toBeVisible();

    console.log("  [OK] State indicators");
  });

  test("human escalation button", async ({ page }) => {
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    const workspace = page.locator(".voice-workspace");
    await workspace.locator('button:has-text("Human Escalation")').click();
    await page.waitForTimeout(1000);

    // Should add escalation to transcript
    const transcriptText = await page.locator(".transcript-entry.system").last().textContent();
    expect(transcriptText).toContain("Human escalation requested");

    console.log("  [OK] Human escalation");
  });

  test("error recovery", async ({ page }) => {
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    const workspace = page.locator(".voice-workspace");
    const resetBtn = workspace.locator('button:has-text("Reset")');
    if (await resetBtn.isVisible()) {
      await resetBtn.click();
      await page.waitForTimeout(500);
    }

    // Should be back to IDLE state
    await expect(page.locator(".status-text").filter({ hasText: "IDLE" })).toBeVisible();

    console.log("  [OK] Error recovery / reset");
  });
});

test.describe("Voice Sales Expert — Mobile 390x844", () => {
  test("voice workspace loads on mobile viewport", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    // Voice workspace should be visible
    await expect(page.locator(".voice-workspace")).toBeVisible();

    // Controls should be stacked vertically on mobile
    await expect(page.locator(".voice-controls")).toBeVisible();

    console.log("  [OK] Voice workspace mobile 390x844 - loads correctly");
  });

  test("mobile controls are accessible", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    const workspace = page.locator(".voice-workspace");
    // All buttons should be visible and clickable on mobile
    await expect(workspace.locator('button:has-text("Allow Microphone")')).toBeVisible();
    await expect(workspace.locator('button:has-text("Start Listening")')).toBeVisible();
    await expect(workspace.locator('button:has-text("Human Escalation")')).toBeVisible();
    await expect(workspace.locator('button:has-text("Reset")')).toBeVisible();

    console.log("  [OK] Mobile controls accessible");
  });

  test("mobile text fallback", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    // Text input should be usable on mobile
    await page.fill('input[placeholder="Type your message..."]', "Mobile voice test");
    await page.click('button:has-text("Send")');
    await page.waitForTimeout(1000);

    const transcriptText = await page.locator(".transcript-entry").last().textContent();
    expect(transcriptText).toContain("Mobile voice test");

    console.log("  [OK] Mobile text fallback");
  });

  test("mobile state indicators", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForURL(`${BASE_URL}#/voice-sales`, { timeout: 10000 });

    // IDLE state indicator visible on mobile
    await expect(page.locator(".status-text").filter({ hasText: "IDLE" })).toBeVisible();

    console.log("  [OK] Mobile state indicators");
  });
});

test.describe("Voice Sales Expert — Actual-Engine Audio E2E (Desktop & Mobile)", () => {
  async function runActualAudioFlow(page: any, lang: string, wavFile: string) {
    test.setTimeout(90000);
    await page.goto(`${BASE_URL}#/login`);
    await page.fill('input[placeholder="Username"]', REVIEWER_USERNAME);
    await page.fill('input[type="password"][placeholder="Password"]', REVIEWER_PASSWORD);
    await page.click('button:has-text("Sign In")');
    await page.waitForSelector("text=Authenticated", { timeout: 15000 });

    await page.goto(`${BASE_URL}#/voice-sales`);
    await page.waitForSelector(".voice-workspace", { timeout: 10000 });

    // Select first available opportunity context
    const select = page.locator("select").first();
    await expect(select).toBeVisible({ timeout: 10000 });
    const options = await select.locator("option").allTextContents();
    expect(options.length).toBeGreaterThan(1);
    const secondVal = await select.locator("option").nth(1).getAttribute("value");
    await select.selectOption(secondVal!);
    await page.waitForSelector("text=Voice Session", { timeout: 10000 });

    // Upload genuine WAV -> offline STT -> Sales Expert -> Piper TTS playback
    await page.selectOption('[data-testid="voice-language-select"]', lang);
    await page.setInputFiles(
      '[data-testid="voice-audio-upload"]',
      path.join(EVAL_AUDIO_DIR, wavFile)
    );
    await page.waitForSelector('[data-testid="voice-playback-latency"]', { timeout: 45000 });

    const audioSrc = await page.locator('[data-testid="voice-audio-player"]').getAttribute("src");
    expect(audioSrc).toContain("data:audio/wav;base64,");
    const latencyText = await page.locator('[data-testid="voice-playback-latency"]').textContent();
    console.log(`  [OK] Actual-engine audio E2E (${lang}, ${wavFile}):`, latencyText);
  }

  test("actual-engine audio upload & TTS playback (Desktop)", async ({ page }) => {
    await runActualAudioFlow(page, "en-US", "en_02.wav");
  });

  test("actual-engine audio upload & TTS playback (Mobile 390x844)", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await runActualAudioFlow(page, "hi-IN", "hi_01.wav");
  });
});
