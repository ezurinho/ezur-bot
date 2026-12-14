/* Dark by default, one toggle, cheap motion.
 *
 * The registry used to follow the OS. The owner wants dark always, with one
 * switch to light that survives a reload. This test reads the shipped files,
 * so a regression to `auto`, a light default or an OS listener is red here
 * even when the page still renders.
 */

'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');

const css = read('app/ui/style.css');
const html = read('app/ui/index.html');
const js = read('app/ui/app.js');

// 1. Dark tokens are the base; light is scoped to the opt-in attribute.
const root = css.match(/:root \{([\s\S]*?)\n\}/);
assert.ok(root, 'the base :root block is missing');
assert.ok(root[1].includes('#08090d'), 'the base theme is not dark');
assert.ok(root[1].includes('--mono'), 'the base theme lost its type tokens');
const light = css.match(/:root\[data-theme="light"\] \{([\s\S]*?)\n\}/);
assert.ok(light, 'the light opt-in block is missing');
assert.ok(light[1].includes('#eaeef4'), 'the light block does not hold the light palette');

// 2. The OS cannot change the theme on its own.
assert.ok(!css.includes('prefers-color-scheme: dark'), 'an OS dark block survived');
assert.ok(!js.includes('matchMedia("(prefers-color-scheme'), 'the theme still listens to the OS');

// 3. The page starts dark before any script runs, and the saved light choice
//    is applied on the first frame.
assert.ok(/<html lang="en" data-theme="dark">/.test(html), 'html does not start dark');
const early = html.indexOf('btcquant.theme');
const sheet = html.indexOf('/style.css');
assert.ok(early > -1 && early < sheet, 'the stored theme is read after the stylesheet');
assert.ok(html.includes('aria-pressed="true"'), 'the toggle does not start pressed');

// 4. One toggle, persisted, dark unless light was chosen.
assert.ok(js.includes('saved === "light" ? "light" : "dark"'), 'the default is not dark');
assert.ok(js.includes('localStorage.setItem(THEME_KEY, next)'), 'the choice is not saved');
assert.ok(js.includes('dataset.theme = dark ? "dark" : "light"'), 'the toggle does not set light');

// 5. Motion is cheap and opt-out.
const motion = css.slice(css.indexOf('/* ----------------------------------------------------------------- motion */'));
assert.ok(motion.includes('prefers-reduced-motion: reduce'), 'no reduced-motion guard');
assert.ok(/transition: transform 160ms ease, opacity 160ms ease/.test(motion), 'motion is not 160ms transform/opacity');
assert.ok(!/transition:[^;]*(color|background)/.test(motion), 'the motion block animates paint');

// 6. Labels stay lowercase.
assert.ok(!css.includes('text-transform: uppercase'), 'an uppercase label survived');

console.log('pass  theme: dark base, one saved toggle, 160ms transform/opacity, reduced motion');
