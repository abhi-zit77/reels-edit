// Load the built composition in headless Chrome and report page errors (a runtime error renders an all-black video
// even when `node --check` passes). Usage, from the project folder: node runtime_check.cjs <puppeteer-core dir>
const fs = require("fs"), path = require("path");
const pp = require(process.argv[2]);
const root = process.cwd(), page = path.join(root, ".runtime-check.html");
const s = fs.readFileSync(path.join(root, "compositions/film.html"), "utf8");
const inner = (s.match(/<template[^>]*>([\s\S]*)<\/template>/) || [, s])[1];
const ae = fs.existsSync(path.join(root, "assets/ae-motion.js")) ? '<script src="assets/ae-motion.js"></script>' : "";
const gsapUrl = process.env.REELS_GSAP315 ? require("node:url").pathToFileURL(process.env.REELS_GSAP315).href : "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js";
fs.writeFileSync(page, '<!doctype html><html><head><script src="' + gsapUrl + '"></script>' + ae + '</head><body><div id="root" style="position:relative;width:1080px;height:1920px">' + inner + "</div></body></html>");
const chrome = process.env.CHROME || [process.env.HOME + "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"].find((f) => fs.existsSync(f));
if (!chrome) { console.log("(no Chrome found: runtime check skipped; set CHROME to its path)"); process.exit(0); }
(async () => {
  const errs = [];
  const b = await pp.launch({ executablePath: chrome, headless: "new", args: ["--allow-file-access-from-files"] });
  try {
    const p = await b.newPage();
    p.on("pageerror", (e) => errs.push(e.message));
    p.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errs.push(m.text()); });
    await p.goto(require("node:url").pathToFileURL(page).href, { waitUntil: "load", timeout: 30000 });
    await new Promise((r) => setTimeout(r, 2500));
  } finally { await b.close(); fs.unlinkSync(page); }
  if (errs.length) { console.log("!! runtime errors (the render would be black or broken):\n  " + errs.join("\n  ")); process.exit(1); }
  console.log("composition runtime: OK");
})();
