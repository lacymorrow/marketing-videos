// LAC-7696: Profile Kit upload-to-preview. Input photo is SYNTHETIC (AI generated). Stops before checkout.
import { chromium } from '/opt/homebrew/lib/node_modules/@playwright/cli/node_modules/playwright-core/index.mjs';
import fs from 'fs';
const OUT = 'portfolio/profile-kit', TMP = '/tmp/pk/rec', HEAD = `${OUT}/headshot.jpg`;
fs.mkdirSync(TMP, { recursive: true });
for (const aspect of ['16x9', '1x1']) {
  const size = aspect === '1x1' ? { width: 1080, height: 1080 } : { width: 1920, height: 1080 };
  const b = await chromium.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' });
  const ctx = await b.newContext({ viewport: size, recordVideo: { dir: TMP, size }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  await p.goto('https://ai-profile-pic.vercel.app', { waitUntil: 'networkidle' });
  await p.waitForTimeout(2500);
  await p.screenshot({ path: `${OUT}/profile-kit-upload-${aspect}.png` });
  await p.setInputFiles('input[type=file]', HEAD);
  await p.getByText('Background style').waitFor({ timeout: 90000 });
  await p.waitForTimeout(1500);
  await p.screenshot({ path: `${OUT}/profile-kit-preview-${aspect}.png` });
  for (const n of ['Gradient', 'Studio', 'Dark', 'Warm']) { await p.getByRole('button', { name: n }).click(); await p.waitForTimeout(1600); }
  await p.getByRole('button', { name: 'Gradient' }).click(); await p.waitForTimeout(1500);
  await p.screenshot({ path: `${OUT}/profile-kit-preview-gradient-${aspect}.png` });
  await p.waitForTimeout(1000);
  const v = p.video(); await ctx.close(); await b.close();
  fs.copyFileSync(await v.path(), `${TMP}/${aspect}.webm`);
}
