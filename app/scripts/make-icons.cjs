// Renders public/icon.svg to the PNG icons the manifest and iOS use.
// Run from app/: node scripts/make-icons.cjs (needs Playwright's Chromium).
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const svg = fs.readFileSync(path.join(__dirname, "../public/icon.svg"), "utf8");
const out = [
  ["icon-192.png", 192],
  ["icon-512.png", 512],
  ["icon-maskable-512.png", 512], // the disc sits inside the 80% safe zone
  ["apple-touch-icon.png", 180],
];

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  for (const [name, size] of out) {
    await page.setViewportSize({ width: size, height: size });
    await page.setContent(
      `<html><body style="margin:0">${svg.replace("<svg ", `<svg width="${size}" height="${size}" `)}</body></html>`,
    );
    await page.screenshot({ path: path.join(__dirname, "../public", name), omitBackground: false });
    console.log("wrote", name);
  }
  await browser.close();
})();
