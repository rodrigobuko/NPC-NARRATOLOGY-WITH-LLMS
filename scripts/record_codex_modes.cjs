/* Chromium capture for the three runtime conditions. */
const path = require("node:path");
const prefix = path.resolve(process.env.CODEX_BROWSER_DIR || ".kestelwitz/browser/node_modules");
const { chromium } = require(path.join(prefix, "playwright-core"));
const engine = require(path.join(prefix, "@sparticuz/chromium"));
const base = process.env.CODEX_GAME_URL || "http://127.0.0.1:8121";
const output = process.env.CODEX_VIDEO_DIR || "/tmp/codex-mode-videos";
const utterance = "Posso dormir no salão perto do fogo?";

async function launch() {
  return chromium.launch({ executablePath: await engine.executablePath(), args: engine.args });
}

async function record() {
  for (const mode of (process.env.CODEX_VIDEO_MODES || "tree,qwen,live").split(",")) {
    const browser = await launch();
    try {
      const context = await browser.newContext({
        viewport: { width: 1000, height: 760 },
        recordVideo: { dir: output, size: { width: 1000, height: 760 } },
      });
      try {
        const page = await context.newPage();
        await page.goto(base + "/taverna/");
        await page.locator("#transcript .line").first().waitFor();
        if (!(await page.locator("canvas").count())) throw new Error("WebGL indisponível");
        await page.locator("#mode").selectOption(mode);
        await page.locator("#utterance").fill(utterance);
        await page.locator("#dialogue").evaluate(form => form.requestSubmit());
        await page.locator("#transcript").getByText(utterance, { exact: true }).waitFor({ timeout: 65000 });
        await page.locator("summary").click();
        await page.waitForFunction(mode => {
          const evidence = document.getElementById("evidence").textContent;
          return evidence.includes("Chamadas de geração") && (mode !== "qwen" || evidence.includes("Roteador · qwen"));
        }, mode);
        await page.waitForTimeout(2200);
        const video = page.video();
        await context.close();
        await video.saveAs(path.join(output, mode + ".webm"));
        console.log(mode, "gravado");
      } catch (error) {
        await context.close();
        throw error;
      }
    } finally {
      await browser.close();
    }
  }
  const browser = await launch();
  try {
    const page = await browser.newPage();
    await page.goto(base + "/taverna/arvore.html");
    await page.getByRole("button", { name: "Abrir nó filho" }).first().click();
    await page.getByRole("heading", { name: "inicio/pedido", exact: true }).waitFor();
    console.log("Visualizador: navegação confirmada.");
  } finally {
    await browser.close();
  }
}
record().catch(error => { console.error(error); process.exitCode = 1; });
