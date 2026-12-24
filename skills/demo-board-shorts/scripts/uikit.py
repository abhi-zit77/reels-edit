"""uikit: recreated product UI and the demo board for demo-board-shorts, animated on the reel's GSAP timeline.

Every "how to" line gets what looks like a real demo (a cursor clicking through an app, a phone, a post going live)
instead of a generic card.

    from uikit import UI, Flow, Board
    ui = UI(r)                                   # r is a PaperReel; adds the CSS, fonts and the UIK js helpers
    fl = Flow(r, ui)                             # the board under the speaker's camera
    bd = Board(fl)                               # scenes along a path, with a camera flight between each
    ui.js("UIK.show('#x', 3.2);")                # any timeline js

Everything is positioned in px inside its container. Times are reel seconds. Motion goes through motion-toolkit
(kit.land in, kit.leave out, springs only on payoffs), like the rest of paper-pop-out. __ACC__ is the brand's accent
colour: reelkit fills it in at build time (see long-video-to-reels/reference/brand.md).
"""
import html as _h
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from reel_paths import BURNS  # noqa: E402

CLAUDE_PATH = None
try:
    from reelkit import CLAUDE_PATH  # noqa
except Exception:
    pass

E = _h.escape

FONTS = '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=block" rel="stylesheet">'

CSS = r"""
/* ===== uikit (recreated product UI) ===== */
.ui{position:absolute;font-family:"Inter",sans-serif;color:#1F1E1C;-webkit-font-smoothing:antialiased;letter-spacing:-.01em}
.ui *{box-sizing:border-box}
.uistage{position:absolute;inset:0}
.pzfs.paperst{background:#F2F1ED url(assets/pz/paper.png) center/cover no-repeat}
.uiwin{position:absolute;background:#fff;border-radius:22px;overflow:hidden;
  box-shadow:0 40px 80px -36px rgba(30,26,20,.45),0 0 0 1.5px rgba(30,26,20,.08)}
.uiwin.dk{background:#141416;box-shadow:0 40px 80px -36px rgba(0,0,0,.7),0 0 0 1.5px rgba(255,255,255,.08);color:#F2F1ED}
.uibar{height:52px;display:flex;align-items:center;gap:10px;padding:0 20px;border-bottom:1.5px solid #EEECE6;background:#FBFAF7}
.uiwin.dk .uibar{background:#1B1B1E;border-color:#26262A}
.uibar i{width:14px;height:14px;border-radius:50%;display:block}
.uibar i:nth-child(1){background:#FF5F57}.uibar i:nth-child(2){background:#FEBC2E}.uibar i:nth-child(3){background:#28C840}
.uibar b{flex:1;text-align:center;font-weight:600;font-size:21px;color:#55534C;margin-right:62px}
.uiwin.dk .uibar b{color:#A9A7A0}
.uibody{position:absolute;left:0;right:0;top:52px;bottom:0}
.uicur{position:absolute;left:0;top:0;width:46px;height:46px;z-index:50;pointer-events:none;opacity:0}
.uicur .cs{transform-origin:6px 4px}
.uirip{position:absolute;width:70px;height:70px;margin:-35px 0 0 -35px;border-radius:50%;background:rgba(217,119,87,.35);opacity:0;z-index:49;pointer-events:none}
.uilbl{font-weight:600;font-size:23px;color:#77756D;margin-bottom:8px}
.uifield{height:70px;border-radius:14px;border:1.5px solid #E6E3DB;background:#FCFBF8;display:flex;align-items:center;padding:0 20px;font-weight:500;font-size:29px;color:#1F1E1C}
.uibtn{height:58px;border-radius:14px;background:#1F1E1C;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:600;font-size:26px}
.uibtn.or{background:#D97757}
.uicaret{display:inline-block;width:2.5px;height:28px;background:#D97757;margin-left:2px;vertical-align:middle}
/* claude app */
.cl{position:absolute;inset:0;background:#FAF9F5;display:flex}
.clside{width:236px;background:#F3F1EA;border-right:1.5px solid #E8E5DC;padding:18px 14px;flex:none}
.clbrand{display:flex;align-items:center;gap:10px;font-family:"DM Serif Display",serif;font-size:30px;color:#2B2A26;margin:2px 6px 22px}
.clnav{display:flex;align-items:center;gap:12px;height:48px;padding:0 12px;border-radius:12px;font-weight:500;font-size:23px;color:#3D3B35}
.clnav svg{flex:none}
.clnav.on{background:#E7E3D8;color:#1F1E1C;font-weight:600}
.clrec{font-weight:600;font-size:16px;color:#9A978E;margin:22px 12px 8px}
.clrow{height:40px;padding:0 12px;font-size:19px;color:#5B5951;display:flex;align-items:center;white-space:nowrap;overflow:hidden}
.clmain{flex:1;position:relative;overflow:hidden}
.clchat{position:absolute;left:0;top:0;bottom:0;width:46%;padding:26px 22px}
.clpanel{position:absolute;right:14px;top:14px;bottom:14px;width:52%;background:#fff;border-radius:18px;border:1.5px solid #E8E5DC;overflow:hidden}
.clphead{height:58px;display:flex;align-items:center;gap:12px;padding:0 14px 0 20px;border-bottom:1.5px solid #EFECE4;font-weight:600;font-size:23px}
.clphead .sp{flex:1}
.clpill{height:40px;padding:0 16px;border-radius:10px;border:1.5px solid #E2DED4;display:flex;align-items:center;gap:8px;font-weight:600;font-size:20px;color:#3D3B35;background:#fff}
.clpill.dk{background:#1F1E1C;color:#fff;border-color:#1F1E1C}
.clmsg{border-radius:18px;padding:16px 20px;font-size:24px;line-height:1.35;margin-bottom:16px;opacity:0}
.clmsg.u{background:#EFECE3;margin-left:30px}
.clmsg.a{padding-left:4px}
.clinput{position:absolute;left:22px;right:22px;bottom:22px;height:86px;border-radius:20px;background:#fff;border:1.5px solid #E2DED4;
  padding:16px 20px;font-size:20px;color:#9A978E;box-shadow:0 6px 18px -10px rgba(30,26,20,.25)}
.clcode{position:absolute;inset:58px 0 0 0;background:#1E1D1B;padding:20px 22px;font-family:"JetBrains Mono",monospace;font-size:16px;line-height:1.7;color:#D8D4C8;white-space:pre;overflow:hidden}
.clcode .k{color:#E5A07E}.clcode .s{color:#A7C78B}.clcode .c{color:#7E7A70}
.clprev{position:absolute;inset:58px 0 0 0;background:#fff;opacity:0}
.clmenu{position:absolute;width:330px;background:#fff;border-radius:16px;padding:8px;box-shadow:0 24px 48px -18px rgba(30,26,20,.45),0 0 0 1.5px rgba(30,26,20,.08);opacity:0;z-index:20}
.clmi{height:56px;border-radius:10px;display:flex;align-items:center;gap:14px;padding:0 14px;font-weight:500;font-size:23px;color:#2B2A26}
.clmi.hi{background:#F4EFE9}
.clmi .bd{margin-left:auto;font-size:13px;font-weight:700;color:#B5552F;background:#FBE9DF;border-radius:6px;padding:3px 8px}
/* gallery */
.gal{position:absolute;inset:0;background:#FAF9F5;padding:24px 30px}
.galh{font-family:"DM Serif Display",serif;font-size:34px;color:#2B2A26;margin-bottom:16px}
.galg{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
.galc{border-radius:14px;background:#fff;border:1.5px solid #E8E5DC;overflow:hidden}
.galt{height:170px;position:relative;background:#F6F4EE;overflow:hidden}
.galn{font-weight:600;font-size:21px;padding:12px 12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#2B2A26}
/* desktop */
.desk{position:absolute;inset:0;overflow:hidden;background:linear-gradient(160deg,#C9D6E8 0%,#E9D9CB 52%,#D9B7A2 100%)}
.deskmb{position:absolute;left:0;right:0;top:0;height:34px;background:rgba(255,255,255,.55);display:flex;align-items:center;gap:22px;padding:0 20px;font-weight:600;font-size:16px;color:#2B2A26}
.dock{position:absolute;left:50%;bottom:22px;transform:translateX(-50%);height:96px;padding:10px 14px;border-radius:30px;display:flex;gap:12px;align-items:flex-end;
  background:rgba(255,255,255,.55);box-shadow:0 0 0 1.5px rgba(255,255,255,.6),0 18px 40px -20px rgba(40,30,20,.5)}
.dki{width:76px;height:76px;border-radius:18px;background:#fff;display:flex;align-items:center;justify-content:center;position:relative;flex:none;
  box-shadow:0 6px 14px -8px rgba(30,26,20,.5)}
.dkdot{position:absolute;bottom:-9px;left:50%;width:7px;height:7px;margin-left:-3.5px;border-radius:50%;background:#3D3B35;opacity:0}
.dktip{position:absolute;bottom:96px;left:50%;transform:translateX(-50%);white-space:nowrap;background:rgba(40,38,34,.88);color:#fff;font-weight:600;font-size:17px;padding:6px 12px;border-radius:8px;opacity:0}
/* app icon (installed artifact) */
.appic{border-radius:22%;display:flex;align-items:center;justify-content:center;color:#fff}
/* mock apps */
.qc{position:absolute;inset:0;padding:26px 30px;display:grid;grid-template-columns:1fr 1fr;gap:18px 22px;align-content:start}
.qctot{grid-column:1 / span 2;margin-top:6px;border-radius:18px;background:#FBF4EF;border:1.5px solid #F1DCCD;padding:18px 24px;display:flex;align-items:center;justify-content:space-between}
.qctot .l{font-weight:600;font-size:25px;color:#8A5A42}
.qctot .v{font-family:"DM Serif Display",serif;font-size:74px;color:#B5552F;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.pp{position:absolute;inset:0;padding:20px 22px}
.pph{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;font-weight:700;font-size:29px}
.ppg{display:grid;grid-template-columns:repeat(5,1fr);gap:10px}
.ppd{border-radius:12px;background:#F7F5EF;min-height:330px;padding:10px 8px;display:flex;flex-direction:column;gap:8px}
.ppd .dn{font-weight:600;font-size:19px;color:#8C897F;text-align:center;margin-bottom:2px}
.ppp{border-radius:10px;background:#fff;border:1.5px solid #E8E5DC;padding:8px;opacity:0}
.ppp .th{height:74px;border-radius:7px;margin-bottom:6px}
.ppp .tt{font-weight:600;font-size:17px;line-height:1.25;color:#3D3B35}
.ag{position:absolute;inset:0;display:flex}
.agl{width:260px;border-right:1.5px solid #EFECE4;padding:18px 14px;background:#FBFAF7}
.agi{display:flex;align-items:center;gap:12px;height:72px;padding:0 10px;border-radius:12px;font-weight:600;font-size:21px}
.agi.on{background:#F1EDE4}
.agav{width:40px;height:40px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:18px;color:#fff;flex:none}
.agst{font-weight:500;font-size:16px;color:#3E9A5B;display:block}
.agc{flex:1;padding:20px 22px;position:relative}
.agm{max-width:88%;border-radius:16px;padding:15px 19px;font-size:24px;line-height:1.35;margin-bottom:12px;opacity:0}
.agm.u{background:#1F1E1C;color:#fff;margin-left:auto}
.agm.a{background:#F3F0E8}
.agm .who{display:block;font-weight:700;font-size:17px;color:#B5552F;margin-bottom:4px}
.kd{position:absolute;inset:0;padding:22px 24px}
.kdt{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:16px}
.kdk{border-radius:16px;border:1.5px solid #EDEAE2;padding:16px 18px;background:#FCFBF8}
.kdk .l{font-weight:600;font-size:20px;color:#8C897F}
.kdk .v{font-weight:700;font-size:52px;letter-spacing:-.03em;font-variant-numeric:tabular-nums;margin-top:4px}
.kdk .d{font-weight:600;font-size:18px;color:#3E9A5B}
.kdc{border-radius:16px;border:1.5px solid #EDEAE2;height:250px;position:relative;overflow:hidden;background:#fff}
/* hub */
.hubn{position:absolute;width:138px;height:138px;margin:-69px 0 0 -69px;border-radius:34px;background:#fff;display:flex;align-items:center;justify-content:center;
  box-shadow:0 18px 36px -18px rgba(30,26,20,.45),0 0 0 1.5px rgba(30,26,20,.07);opacity:0}
.hubn .nm{position:absolute;top:150px;left:50%;transform:translateX(-50%);white-space:nowrap;font-weight:600;font-size:21px;color:#55534C}
.hubpk{position:absolute;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%;background:#D97757;opacity:0}
/* phone */
.ph{position:absolute;border-radius:64px;background:#111;padding:14px;box-shadow:0 40px 80px -30px rgba(20,16,10,.6)}
.phs{position:relative;width:100%;height:100%;border-radius:52px;overflow:hidden;background:#000}
.phisl{position:absolute;top:14px;left:50%;width:120px;height:34px;margin-left:-60px;border-radius:20px;background:#000;z-index:5}
/* social */
.sp{position:absolute;background:#fff;border-radius:22px;overflow:hidden;box-shadow:0 30px 60px -30px rgba(30,26,20,.45),0 0 0 1.5px rgba(30,26,20,.07)}
.sph{display:flex;align-items:center;gap:12px;padding:14px 16px;font-weight:700;font-size:19px}
.spav{width:44px;height:44px;border-radius:50%;background:linear-gradient(135deg,#FF8A3D,#B5552F);flex:none}
.sptx{padding:4px 16px 14px;font-size:18px;line-height:1.35;color:#2B2A26}
.spmeta{display:flex;gap:22px;padding:12px 16px 16px;font-weight:600;font-size:17px;color:#55534C;font-variant-numeric:tabular-nums}
"""

CURSOR_SVG = ('<svg class="cs" width="46" height="46" viewBox="0 0 28 28"><path d="M5 3 L5 21 L9.6 16.8 L12.6 23.6 L15.6 22.3 '
              'L12.7 15.6 L19 15.6 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>')

JS = r"""
const UIK = (() => {
  const land = AE.ease("kit.land"), leave = AE.ease("kit.leave"), heavy = AE.ease("kit.heavy"), drift = AE.ease("kit.drift");
  const hide = (sel) => tl.set(sel, { opacity: 0 }, 0);
  // travel in on kit.land, opacity snaps on in ~3 frames (no fades, no blur-ins)
  // UIK.cine(true): softer ins and outs. Things rise in out of
  // a soft focus (blur 10 px -> 0, a slower fade, a little more scale) and leave the same way, instead of the snap
  let CINE = false;
  function cine(on = true) { CINE = on; }
  function show(sel, t, o = {}) {
    if (CINE && !o.snap) {
      const dx = o.x ?? 0, dy = o.y ?? 34, s = o.s ?? .94, d = o.d ?? Math.max(.5, AE.dur(Math.hypot(dx, dy) + 60) * 1.3);
      tl.set(sel, { opacity: 0 }, 0);
      tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: .22, ease: "power1.out", immediateRender: false }, t);
      tl.fromTo(sel, { x: dx, y: dy, scale: s, filter: "blur(10px)" }, { x: 0, y: 0, scale: 1, filter: "blur(0px)", duration: d, ease: land, immediateRender: false }, t);
      tl.set(sel, { filter: "none" }, t + d + .02);
      return;
    }
    const dx = o.x ?? 0, dy = o.y ?? 26, s = o.s ?? .97, d = o.d ?? AE.dur(Math.hypot(dx, dy) + 60);
    tl.set(sel, { opacity: 0 }, 0);
    tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: .07, ease: "none", immediateRender: false }, t);
    tl.fromTo(sel, { x: dx, y: dy, scale: s }, { x: 0, y: 0, scale: 1, duration: d, ease: land, immediateRender: false }, t);
  }
  function off(sel, t) {
    if (CINE) { tl.to(sel, { opacity: 0, scale: .95, filter: "blur(8px)", duration: .32, ease: leave }, t); return; }
    tl.to(sel, { opacity: 0, duration: .06, ease: "none" }, t);
  }
  // a payoff: the one spring (damping .8)
  function pop(sel, t, s0 = .7) {
    const sp = AE.spring({ response: .42, damping: .8 });
    tl.set(sel, { opacity: 0 }, 0);
    tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: .05, ease: "none", immediateRender: false }, t);
    tl.fromTo(sel, { scale: s0 }, { scale: 1, duration: sp.duration, ease: sp.ease, immediateRender: false }, t);
  }
  // the centre of an element in its positioned ancestor `box` (layout offsets, so camera transforms don't matter
  // as long as the cursor lives inside the same transformed wrapper)
  function center(sel, box, dx = 0, dy = 0) {
    let el = q(sel), x = 0, y = 0; if (!el) return [0, 0];
    const w = el.offsetWidth, h = el.offsetHeight;
    while (el && el !== box) { x += el.offsetLeft; y += el.offsetTop; el = el.offsetParent; }
    return [x + w / 2 + dx, y + h / 2 + dy];
  }
  // cursor: pts = [[t, x, y], [t, "#target", "click"], [t, "#target", [dx, dy]], ...]; it arrives at each point at t
  // (duration from distance). The arrow's tip lands on the point.
  function cursor(sel, pts, rip) {
    const box = q(sel).offsetParent;
    pts = pts.map(p => {
      if (typeof p[1] === "string") {
        const off = Array.isArray(p[2]) ? p[2] : [0, 0], c = Array.isArray(p[2]) ? p[3] : p[2];
        const [x, y] = center(p[1], box, off[0], off[1]);
        return [p[0], x - 8, y - 5, c];
      }
      return [p[0], p[1] - 8, p[2] - 5, p[3]];
    });
    const [t0, x0, y0] = pts[0];
    tl.set(sel, { x: x0, y: y0, opacity: 0 }, 0);
    tl.set(sel, { opacity: 1 }, t0);
    for (let i = 1; i < pts.length; i++) {
      const [t, x, y, c] = pts[i], [pt, px, py] = pts[i - 1];
      const d = Math.max(.16, Math.min(AE.dur(Math.hypot(x - px, y - py) + 40, .9), t - pt - .02));
      tl.fromTo(sel, { x: px, y: py }, { x, y, duration: d, ease: heavy, immediateRender: false }, t - d);
      if (c) {
        tl.fromTo(sel + " .cs", { scale: 1 }, { scale: .8, duration: .07, ease: "none", immediateRender: false }, t);
        tl.fromTo(sel + " .cs", { scale: .8 }, { scale: 1, duration: .18, ease: land, immediateRender: false }, t + .07);
        if (rip) {
          tl.set(rip, { left: x + 8, top: y + 5 }, t);
          tl.fromTo(rip, { opacity: .9, scale: .2 }, { opacity: 0, scale: 1.3, duration: .42, ease: land, immediateRender: false }, t);
        }
      }
    }
  }
  // typing: characters appear on a natural rhythm between t0 and t1, with a caret while typing
  function type(sel, text, t0, t1, caret = true) {
    const el = q(sel); if (!el) return;
    const n = text.length;
    driver(t0, t1 + .001, t => {
      const u = Math.max(0, Math.min(1, (t - t0) / Math.max(.05, t1 - t0)));
      const k = Math.round(n * u);
      el.innerHTML = text.slice(0, k).replace(/&/g, "&amp;").replace(/</g, "&lt;") + (caret && u < 1 ? '<span class="uicaret"></span>' : "");
    });
    tl.set(sel, { innerHTML: "" }, 0);
  }
  // a number rolling to its value (eased, lands on t1); fmt: "$", ",", "%", "k"
  function count(sel, from, to, t0, t1, o = {}) {
    const el = q(sel); if (!el) return;
    const E = bez(.45, 0, .2, 1), pre = o.pre ?? "", suf = o.suf ?? "", dec = o.dec ?? 0;
    const f = v => pre + Number(v).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + suf;
    driver(Math.min(t0, t1 - .05), t1 + .001, t => { const u = Math.max(0, Math.min(1, (t - t0) / Math.max(.05, t1 - t0))); el.textContent = f(from + (to - from) * E(u)); });
  }
  // a camera on a stage: keys = [[t, scale, x, y, d?], ...] (first key is the start), moves on kit.heavy
  function cam(sel, keys) {
    const [t0, s0, x0, y0] = keys[0];
    tl.set(sel, { scale: s0, x: x0, y: y0 }, 0);
    for (let i = 1; i < keys.length; i++) {
      const [t, s, x, y, d] = keys[i], [, ps, px, py] = keys[i - 1];
      tl.fromTo(sel, { scale: ps, x: px, y: py }, { scale: s, x, y, duration: d ?? .55, ease: heavy, immediateRender: false }, t);
    }
  }
  // a line/bar growing in (scaleX or scaleY from 0)
  function grow(sel, t, d = .5, axis = "x") {
    const p = axis === "x" ? "scaleX" : "scaleY";
    tl.set(sel, { [p]: 0 }, 0);
    tl.fromTo(sel, { [p]: 0 }, { [p]: 1, duration: d, ease: land, immediateRender: false }, t);
  }
  // an svg stroke drawing itself (pathLength=1 on the element)
  function draw(sel, t, d = .8) {
    tl.set(sel, { strokeDasharray: "1 1", strokeDashoffset: 1 }, 0);
    tl.fromTo(sel, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: d, ease: heavy, immediateRender: false }, t);
  }
  // a packet riding a straight line from (x0,y0) to (x1,y1)
  function packet(sel, t, x0, y0, x1, y1, d = .55) {
    tl.set(sel, { opacity: 0 }, 0);
    tl.set(sel, { left: x0, top: y0 }, 0);
    tl.fromTo(sel, { x: 0, y: 0, opacity: 1 }, { x: x1 - x0, y: y1 - y0, opacity: 1, duration: d, ease: heavy, immediateRender: false }, t);
    tl.set(sel, { opacity: 0 }, t + d);
  }
  // a state change at t that seeks cleanly both ways (background colour, a class-like look)
  function setAt(sel, t, to, from) { tl.set(sel, from, 0); tl.set(sel, to, t); }
  return { cine, show, off, pop, cursor, center, type, count, cam, grow, draw, packet, hide, setAt, land, leave, heavy, drift };
})();
"""

# simple line icons for the Claude sidebar and menus (24 px grid)
IC = {
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "chat": '<path d="M4 6h16v10H8l-4 4z"/>',
    "folder": '<path d="M3 7h6l2 2h10v9H3z"/>',
    "box": '<path d="M4 7l8-4 8 4v10l-8 4-8-4z"/><path d="M4 7l8 4 8-4M12 11v10"/>',
    "code": '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4"/>',
    "link": '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1"/><path d="M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
    "app": '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8v8M8 12h8"/>',
    "down": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "share": '<path d="M12 3v12M7 8l5-5 5 5M5 14v6h14v-6"/>',
    "calc": '<rect x="5" y="3" width="14" height="18" rx="3"/><path d="M8 7h8M8 12h2M14 12h2M8 16h2M14 16h2"/>',
    "cal": '<rect x="4" y="5" width="16" height="15" rx="3"/><path d="M4 10h16M9 3v4M15 3v4"/>',
    "bot": '<rect x="5" y="8" width="14" height="11" rx="4"/><path d="M12 4v4M9 13h.01M15 13h.01"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "check": '<path d="M5 12l5 5 9-10"/>',
    "phone": '<rect x="7" y="2" width="10" height="20" rx="3"/><path d="M11 18h2"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M3 7l9 6 9-6"/>',
    "form": '<rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 8h8M8 12h8M8 16h5"/>',
    "dm": '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 10h8"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/>',
    "play": '<path d="M8 5l11 7-11 7z"/>',
    "heart": '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
    "msg": '<path d="M4 5h16v11H9l-5 4z"/>',
    "send": '<path d="M4 12l16-8-6 16-2-7z"/>',
    "repeat": '<path d="M4 9h13l-3-3M20 15H7l3 3"/>',
    "bookmark": '<path d="M7 4h10v17l-5-4-5 4z"/>',
}


def ico(name, size=24, color="currentColor", sw=1.9, fill="none"):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="{fill}" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round">{IC[name]}</svg>')


def claude_mark(size=28):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24">{CLAUDE_PATH}</svg>' if CLAUDE_PATH else ""


def app_icon(kind, size=76, bg="#D97757"):
    """an installed artifact's icon: a soft coloured tile with a white glyph"""
    return (f'<div class="appic" style="width:{size}px;height:{size}px;background:{bg}">'
            f'{ico(kind, int(size * .56), "#fff", 2.2)}</div>')


# a light leak that sweeps (UI.leak): a warm flare travels along (u_x, u_y) as progress runs 0 -> 1, with a soft streak
# and an exposure wash that peaks mid-way, where the cut is
LEAK_FRAG = """
void main() {
  vec2 p = fragPx(); vec2 fs = frameSize(); vec2 uv = p / fs;
  float pr = clamp(u_progress, 0.0, 1.0);
  float env = smoothstep(0.0, 0.45, pr) * (1.0 - smoothstep(0.55, 1.0, pr));
  vec2 dir = normalize(vec2(u_x, u_y) + vec2(1e-4, 0.0));
  vec2 q = (uv - 0.5) * vec2(1.0, fs.y / fs.x);
  float along = dot(q, dir), across = dot(q, vec2(-dir.y, dir.x));
  float pos = mix(-1.15, 1.15, pr);
  float core = exp(-pow((along - pos) / 0.34, 2.0) - pow(across / 0.8, 2.0));
  float streak = exp(-pow((along - pos * 0.82) / 0.1, 2.0)) * 0.55;
  float n = 0.55 + 0.9 * fbm(q * 2.2 + vec2(u_seed * 3.1, pr * 0.9));
  float I = clamp(((core + streak) * n + 0.25 * env) * env * u_amount, 0.0, 1.0);
  vec3 col = mix(u_c0.rgb, u_c1.rgb, clamp(core * 1.3 + streak, 0.0, 1.0));
  gl_FragColor = vec4(col, I);
}"""

# a film burn made of light (UI.burn): a soft red-orange fringe, amber, then white-hot, blooming in from one edge along
# (u_x, u_y) as progress runs 0 -> 1 and blowing the frame out near 0.8. Screen blend. (motion-toolkit's 'burn' look paints an
# opaque cream with hard cloud edges and grey fringes: it read as a cartoon, not film.)
BURN_FRAG = """
void main() {
  vec2 p = fragPx(); vec2 fs = frameSize(); vec2 uv = p / fs;
  float pr = clamp(u_progress, 0.0, 1.0);
  vec2 q = (uv - 0.5) * vec2(1.0, fs.y / fs.x);
  vec2 dir = normalize(vec2(u_x, u_y) + vec2(1e-4, 0.0));
  float along = dot(q, dir);
  float n = fbm(q * 1.5 + vec2(u_seed * 2.3, pr * 0.7));
  float n2 = fbm(q * 4.2 - vec2(pr * 0.9, u_seed * 1.7));
  float front = mix(-1.45, 2.45, pr);
  float d = front + along + (n - 0.5) * 0.6 + (n2 - 0.5) * 0.2;
  float heat = smoothstep(-0.4, 0.3, d);
  vec3 col = mix(u_c0.rgb, u_c1.rgb, smoothstep(-0.1, 0.55, d));
  col = mix(col, vec3(1.0, 0.97, 0.9), smoothstep(0.35, 0.95, d));
  gl_FragColor = vec4(col, heat * step(0.0005, pr));
}"""

# a film burn drawn frame by frame (UI.film): full-frame warm washes that change almost every frame (deep red -> orange
# -> yellow -> white), a blurry hot blob and arc, a white blowout on the cut and a soft gate rectangle sliding across.
# Python keys every param frame by frame (UI.film), so the flicker is choreographed, not a smooth sweep.
# amount = strength, progress = heat (0 deep red .. 1 orange-yellow .. 1.8 white), x/y = hot blob (0..1), scale = blob
# size, mix = white blowout, speed = gate centre x (-1.5 = off), clear = gate brightness.
FILM_FRAG = """
void main() {
  vec2 p = fragPx(); vec2 fs = frameSize(); vec2 uv = p / fs;
  vec2 asp = vec2(1.0, fs.y / fs.x);
  vec2 q = (uv - 0.5) * asp;
  vec2 c = (vec2(u_x, u_y) - 0.5) * asp;
  float n = fbm(q * 1.7 + vec2(u_seed * 3.7, u_time * 0.8));
  float n2 = fbm(q * 4.5 - vec2(u_time * 1.6, u_seed * 1.3));
  vec2 d = q - c;
  float sc = max(u_scale, 0.05);
  float blob = exp(-dot(d, d) / (0.06 * sc * sc));
  float ang = atan(d.y, d.x);
  float rr = length(d * vec2(1.0, 0.75)) + (n2 - 0.5) * 0.22 + 0.05 * sin(ang * 3.0 + u_seed);
  float arc = exp(-pow((rr - 0.3 * sc) / 0.075, 2.0)) * smoothstep(-0.2, 0.9, sin(ang + u_seed * 2.0 + u_time * 2.0)) * (0.25 + 0.75 * n2);
  float wash = 0.5 + 0.5 * n;
  float h = clamp(u_progress, 0.0, 2.2) * (0.55 + 0.45 * wash) + blob * 0.8 + arc * 0.35;
  vec3 col = mix(vec3(0.42, 0.03, 0.0), vec3(0.98, 0.26, 0.03), smoothstep(0.0, 0.65, h));
  col = mix(col, vec3(1.0, 0.7, 0.16), smoothstep(0.65, 1.25, h));
  col = mix(col, vec3(1.0, 0.96, 0.88), smoothstep(1.3, 2.0, h));
  float a = u_amount * (0.55 + 0.45 * wash + 0.5 * blob + 0.22 * arc);
  a *= mix(0.7, 1.0, smoothstep(0.85, 0.25, length(q * vec2(1.0, 0.6))));
  float gx = abs(q.x - u_speed);
  float gate = smoothstep(0.36, 0.26, gx) * smoothstep(0.98, 0.8, abs(q.y)) * u_clear;
  float fringe = (smoothstep(0.46, 0.37, gx) - smoothstep(0.37, 0.28, gx)) * u_clear;
  float wht = max(clamp(u_mix, 0.0, 1.0), gate);
  col = mix(col, vec3(1.0, 0.97, 0.92), wht);
  col = mix(col, vec3(1.0, 0.38, 0.12), clamp(fringe, 0.0, 1.0) * 0.55);
  col += grain(p) * 0.06;
  gl_FragColor = vec4(col, clamp(max(a, wht) + fringe * 0.6, 0.0, 1.0));
}"""

class UI:
    def __init__(self, r):
        self.r = r
        r.css.append(CSS)
        r.css.append(CSS2)
        r.head.append(FONTS)
        r.js.append(JS)
        self.k = 0

    def nid(self, p="u"):
        self.k += 1
        return f"{p}{self.k}"

    def js(self, s):
        self.r.js.append(s)

    # ---------- containers ----------
    def fs(self, t0, t1, inner, stage="light", caps_y=1300, caps_dark=None, sfx=True, serif=True):
        """a full-screen demo card. stage: light | dark | paper. The spoken words run under it as serif caps (or set
        serif=False to keep the plain caption look at caps_y)."""
        r = self.r
        fid = r._nid("u")
        cls = {"light": " lt", "dark": " dkst", "paper": " paperst", "plasma": " dkst"}[stage]
        if stage == "plasma":                     # white type on a moving plasma ground
            inner = self.plasma(t0 - 0.8, t1 + 0.8) + f'<div style="position:absolute;inset:0;z-index:1">{inner}</div>'
        r.fs_html.append(f'<div class="pzfs{cls}" id="{fid}"><div class="ui uistage" id="{fid}_s">{inner}</div></div>')
        r._fs_in(fid, t0, t1, ("tick", -38) if sfx else None)
        dark = caps_dark if caps_dark is not None else stage not in ("dark", "plasma")
        if serif:
            r.cap_style(t0, t1, "pz-serif" + (" pz-dark" if dark else ""), caps_y)
        else:
            r.cap_style(t0, t1, "pz-ink" if dark else "pz-full", caps_y)
        return fid

    def film(self, t, kind="burn", seed=0, side=1, sprockets=None):
        """a drawn film burn transition centred on the cut at t. burn_clip() is the usual choice. kind "burn" (~1.1 s, for section changes):
        red builds to orange and yellow, blows out to white on the cut, a gate rectangle slides off, the film edge with
        its sprocket holes races past, then it cools through orange to a deep red tail. Over the captions too.
        kind "flash" (~0.65 s, for the small cuts): a red-orange flicker with a warm half-flash on the cut, under the
        captions. side: 1 or -1 (which way the hot blob crosses and which edge the sprockets run on). Every param is
        keyed frame by frame with a seeded flicker, so no two burns are the same."""
        import random
        R = random.Random(seed * 7919 + 13)
        f = 1001 / 30000
        burn = kind == "burn"
        a, b = (t - 0.5, t + 0.62) if burn else (t - 0.3, t + 0.36)
        fid = self.nid("fb")
        z = ' style="z-index:31"' if burn else ""
        self.r.over.append(f'<div class="uilk" id="{fid}"{z}></div>')
        K = {k: [] for k in ("amount", "progress", "x", "y", "scale", "mix", "speed", "clear")}
        x0, x1 = (0.12, 0.85) if side > 0 else (0.88, 0.15)
        y0, y1 = R.uniform(0.3, 0.55), R.uniform(0.45, 0.75)
        n = int(round((b - a) / f))
        jit = [(R.uniform(0.72, 1.12), R.uniform(-0.14, 0.14), R.uniform(-0.04, 0.04)) for _ in range(n // 2 + 2)]
        for i in range(n + 1):
            tt = a + i * f
            u = tt - t
            gx, gb, mix = -1.5, 0.0, 0.0
            if burn:
                if u < -0.25:
                    s = (u + 0.5) / 0.25; amt, heat = 0.6 * s, 0.12 + 0.55 * s
                elif u < -0.06:
                    s = (u + 0.25) / 0.19; amt, heat = 0.6 + 0.4 * s, 0.67 + 0.85 * s
                elif u < 0.09:
                    amt, heat = 1.0, 1.6
                elif u < 0.3:
                    s = (u - 0.09) / 0.21; amt, heat = 0.95, 1.25 - 0.45 * s
                else:
                    s = min(1.0, (u - 0.3) / (b - t - 0.3)); amt, heat = 0.95 * (1 - s) ** 1.6, 0.8 - 0.68 * s
                mix = max(0.0, min(1.0, 1 - (abs(u) - 0.04) / 0.05))
                if 0.05 <= u <= 0.22:                      # the gate slides off after the blowout
                    g = (u - 0.05) / 0.17; gx, gb = (-0.1 + 1.0 * g) * side, 1.0 - 0.6 * g
            else:
                if u < -0.05:
                    s = (u + 0.3) / 0.25; amt, heat = 0.72 * s, 0.25 + 0.8 * s
                elif u < 0.06:
                    amt, heat = 0.85, 1.2
                    mix = 0.5 * (1 - abs(u) / 0.06)
                else:
                    s = min(1.0, (u - 0.06) / (b - t - 0.06)); amt, heat = 0.85 * (1 - s) ** 1.6, 1.0 - 0.82 * s
            j = jit[i // 2]
            if abs(u) > 0.05: amt *= j[0]
            heat = max(0.0, heat + j[1])
            w = (tt - a) / (b - a)
            vals = dict(amount=round(max(0.0, amt), 3), progress=round(heat, 3), x=round(x0 + (x1 - x0) * w + j[2], 3),
                        y=round(y0 + (y1 - y0) * w, 3), scale=round(0.8 + 1.6 * min(1.0, amt), 3), mix=round(mix, 3),
                        speed=round(gx, 3), clear=round(gb, 3))
            for k, v in vals.items():
                K[k].append([round(tt, 3), v] if i == 0 else [round(tt, 3), v, "linear"])
        params = ", ".join(f"{k}: {json.dumps(v)}" for k, v in K.items())
        self.js(f'tl.set("#{fid}", {{autoAlpha: 0}}, 0); tl.set("#{fid}", {{autoAlpha: 1}}, {a:.3f}); tl.set("#{fid}", {{autoAlpha: 0}}, {b + 0.02:.3f});'
                f'AE.shader(tl, "#{fid}", {{frag: {json.dumps(FILM_FRAG)}, colors: ["#000000"], {params}, seed: {seed}, at: {a:.3f}, until: {b + 0.02:.3f}, res: .5}});')
        if (sprockets if sprockets is not None else burn):
            self._sprockets(t + (0.05 if burn else 0.02), 0.27 if burn else 0.18, side, R, burn)
        return fid

    def _sprockets(self, t0, d, side, R, top):
        """the film's edge racing through the gate: a blurred strip of sprocket holes, edge lettering and a cyan fringe"""
        sid = self.nid("sp")
        holes = "".join(f'<i style="top:{60 + k * 190}px"></i>' for k in range(16))
        x = "right:-40px" if side > 0 else "left:-40px"
        st = f' style="{x}{";z-index:32" if top else ""}"'
        self.r.over.append(f'<div class="uifs" id="{sid}"{st}><div class="uifsb"></div>{holes}'
                           f'<b>SAFETY FILM &#9656; 17 &#9656; 18 SAFETY FILM &#9656; 19</b><u></u></div>')
        f = 1001 / 30000
        n = max(2, int(round(d / f)))
        op = [[round(t0, 3), 0]] + [[round(t0 + (k + 1) * f, 3), round(R.uniform(0.55, 1.0) * (1 if k < n - 2 else 0.4), 3), "linear"] for k in range(n)] \
             + [[round(t0 + (n + 1) * f, 3), 0, "linear"]]
        self.js(f'tl.set("#{sid}", {{autoAlpha: 0{", scaleX: -1" if side < 0 else ""}}}, 0);'
                f'tl.set("#{sid}", {{visibility: "inherit"}}, {t0:.3f}); tl.set("#{sid}", {{autoAlpha: 0}}, {t0 + (n + 1) * f + 0.01:.3f});'
                f'AE.keys(tl, "#{sid}", {{ opacity: {json.dumps(op)}, y: [[{t0:.3f}, {R.choice([700, 900])}], [{t0 + d:.3f}, {R.choice([-900, -1100])}, "linear"]] }});')

    _burns = None

    def burn_clip(self, t, name, top=False, opacity=1.0):
        """a film burn clip, screen blended so its black drops out, with its brightest frame on the cut at t. This is
        the default film burn. name: "burn-02", -20, -33, -37, -40, -43 or -44 from reels-shared/kit/burns/v (made in
        code by reels-shared/tools/make_burns.py, free to use). To use your own footage, set REELS_BURNS to a folder
        with the same layout: v/<name>.mp4 at 1080x1920, 29.97 fps, black background, and v/burns.json giving each
        clip's frames and peak_frame. The burn sits under the captions: over them, its white peak wipes out the words
        being said. top=True only where no word is spoken across the peak. Returns (start, end)."""
        if UI._burns is None:
            UI._burns = json.load(open(f"{BURNS}/v/burns.json"))
        name = name if name.endswith(".mp4") else name + ".mp4"
        m = UI._burns[name]
        f = 1001 / 30000
        t0, dur = t - m["peak_frame"] * f, m["frames"] * f
        vid = self.r._media(f"{BURNS}/v/{name}", t0, t0 + dur, fit="fill", media_start=max(0.0, -t0))
        op = f";opacity:{opacity}" if opacity < 1 else ""
        self.r.over.append(f'<div class="uibc" style="z-index:{31 if top else 26}{op}">{vid}</div>')
        return t0, t0 + dur

    def cine(self, on=True):
        """cinematic ins and outs for UIK.show / UIK.off (soft focus rise and fall). Call before the scenes."""
        self.js(f"UIK.cine({'true' if on else 'false'});")

    def leak(self, t, d=0.8, side=(1, 0), amount=1.0, colors=None, seed=0):
        """a light leak transition centred on t: a warm flare sweeps across the frame along `side` (a direction, e.g. (1, 0) left to right, (-0.5, -1)
        up and to the left) and washes the frame at the cut. Screen blend, over the picture, under the captions."""
        lid = self.nid("lk")
        a, b = t - d * 0.5, t + d * 0.5
        cols = colors or ["#FF5A1F", "#FFD9A6"]
        self.r.over.append(f'<div class="uilk" id="{lid}"></div>')
        self.js(f'tl.set("#{lid}", {{autoAlpha: 0}}, 0); tl.set("#{lid}", {{autoAlpha: 1}}, {a:.3f}); tl.set("#{lid}", {{autoAlpha: 0}}, {b + 0.02:.3f});'
                f'AE.shader(tl, "#{lid}", {{frag: {json.dumps(LEAK_FRAG)}, colors: {cols!r}, progress: [[{a:.3f}, 0], [{b:.3f}, 1, "linear"]], '
                f'x: {side[0]}, y: {side[1]}, amount: {amount}, seed: {seed}, at: {a:.3f}, until: {b + 0.02:.3f}, res: .5}});')
        return lid

    def burn(self, t, d_in=0.45, d_out=0.4, side=(0, 1), seed=0, glow=True, flip=None):
        """a film burn transition: warm light burns in from the edge `side` points at ((0, 1) bottom, (0, -1) top,
        (1, 0) right, (-1, 0) left, or a diagonal) and blows the frame out at t (put the cut there), then fades
        off the new shot with a light leak glowing after it. Over the captions too: the whole picture burns.
        It takes ~13 frames to cover: at 0.3 s on an ease-in it fills the frame in 4 and reads as a flash."""
        if flip is not None:
            side = (0, -1) if flip else (0, 1)
        bid = self.nid("lb")
        a, b = t - d_in, t + d_out
        self.r.over.append(f'<div class="uilk uiburn" id="{bid}"></div>')
        self.js(f'tl.set("#{bid}", {{autoAlpha: 0}}, 0); tl.set("#{bid}", {{autoAlpha: 1}}, {a:.3f});'
                f'AE.shader(tl, "#{bid}", {{frag: {json.dumps(BURN_FRAG)}, colors: ["#E2381A", "#FFAE5A"], '
                f'progress: [[{a:.3f}, 0], [{t:.3f}, 0.8, "easings.inSine"], [{b:.3f}, 1, "linear"]], x: {side[0]}, y: {side[1]}, '
                f'seed: {seed}, at: {a:.3f}, until: {b + 0.02:.3f}, res: .5}});'
                f'tl.fromTo("#{bid}", {{opacity: 1}}, {{opacity: 0, duration: {d_out:.3f}, ease: AE.ease("easings.outQuad"), immediateRender: false}}, {t + 0.03:.3f});'
                f'tl.set("#{bid}", {{autoAlpha: 0}}, {b + 0.02:.3f});')
        if glow:
            self.leak(t + 0.3, d=0.9, side=(-side[0] - 0.3, -side[1] - 0.2), amount=0.8, seed=seed + 7)
        return bid

    def plasma(self, at, until, colors=None, **params):
        """a plasma background (motion-toolkit AE.shader look 'plasma') filling its container, drawn from `at` to `until`.
        Default colours are navy, violet and the accent; pass colors= for your own. Put white type over it."""
        pid = self.nid("pl")
        cols = colors or ["#0B1020", "#7B4FE0", "__ACC__"]
        extra = "".join(f", {k}: {v}" for k, v in params.items())
        self.js(f'AE.shader(tl, "#{pid}", {{look: "plasma", colors: {cols!r}, at: {max(0.0, at):.3f}, until: {until:.3f}{extra}}});')
        return f'<div id="{pid}" style="position:absolute;left:0;top:0;width:100%;height:100%;z-index:0"></div>'

    def paper(self, t0, t1, inner, dark=False, sfx=True):
        """the rounded 16:9 card on the paper (864 x 486) holding recreated UI"""
        return self.r.card(None, t0, t1, inner=f'<div class="ui" style="inset:0">{inner}</div>', dark=dark, sfx=sfx)

    # ---------- pieces ----------
    def cursor(self, p, rip=True):
        return (f'<div class="uicur" id="{p}_cur">{CURSOR_SVG}</div>' + (f'<div class="uirip" id="{p}_rip"></div>' if rip else ""))

    def move(self, p, pts):
        """the cursor `p` through pts = [(t, x, y[, "click"]), ...] (px inside its container)"""
        import json
        self.js(f'UIK.cursor("#{p}_cur", {json.dumps([list(x) for x in pts])}, "#{p}_rip");')

    def win(self, x, y, w, h, title, body, wid="", dark=False, extra=""):
        return (f'<div class="uiwin{" dk" if dark else ""}" id="{wid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{extra}">'
                f'<div class="uibar"><i></i><i></i><i></i><b>{E(title)}</b></div><div class="uibody">{body}</div></div>')

    def claude(self, p, active="Chats", recents=(), chat="", panel="", title="Claude"):
        """the Claude desktop app: sidebar (New chat, Chats, Projects, Artifacts, Code), a chat column and an artifact
        panel. Sub-ids: {p}_nav_<name>, {p}_chat, {p}_panel"""
        navs = [("New chat", "plus"), ("Chats", "chat"), ("Projects", "folder"), ("Artifacts", "box"), ("Code", "code")]
        nav = "".join(f'<div class="clnav{" on" if n == active else ""}" id="{p}_nav_{n.split()[0].lower()}">{ico(i, 24, "#55534C")}{E(n)}</div>'
                      for n, i in navs)
        rec = "".join(f'<div class="clrow">{E(x)}</div>' for x in recents)
        return (f'<div class="cl"><div class="clside"><div class="clbrand">{claude_mark(30)}Claude</div>{nav}'
                f'{"<div class=clrec>Recents</div>" + rec if recents else ""}</div>'
                f'<div class="clmain"><div class="clchat" id="{p}_chat">{chat}</div>'
                f'{panel}</div></div>')

    def claude_panel(self, p, name, body, code=True):
        """the artifact panel: header with the artifact's name, Copy and Share buttons, the code view then the preview"""
        code_html = (f'<div class="clcode" id="{p}_code"></div>' if code else "")
        return (f'<div class="clpanel" id="{p}_panel"><div class="clphead">{ico("app", 22, "#D97757")}<span>{E(name)}</span>'
                f'<span class="sp"></span><div class="clpill">Copy</div><div class="clpill dk" id="{p}_share">{ico("share", 18, "#fff", 2.2)}Share</div></div>'
                f'{code_html}<div class="clprev" id="{p}_prev" style="{"" if code else "opacity:1"}">{body}</div></div>')

    def share_menu(self, p, x, y, items=None):
        """a share menu. items: [(label, icon), ...], default Claude's artifact menu; ids {p}_mi<k>"""
        items = items or [("Copy link", "link"), ("Publish artifact", "globe"), ("Install as app", "app"), ("Download", "down")]
        rows = "".join(f'<div class="clmi" id="{p}_mi{k}">{ico(i, 22, "#55534C")}{E(n)}'
                       f'{"<span class=bd>NEW</span>" if n == "Install as app" else ""}</div>' for k, (n, i) in enumerate(items))
        return f'<div class="clmenu" id="{p}_menu" style="left:{x}px;top:{y}px">{rows}</div>'

    def code_typing(self, p, t0, t1, lines):
        """code lines appearing in the artifact panel's code view"""
        import json
        self.js(f'(() => {{ const el = q("#{p}_code"), L = {json.dumps(lines)}; driver({t0:.3f}, {t1:.3f}, t => {{ '
                f'const u = Math.max(0, Math.min(1, (t - {t0:.3f}) / {max(.1, t1 - t0):.3f})); const n = Math.floor(L.length * u); '
                f'el.innerHTML = L.slice(0, n).join("\\n"); }}); }})();')

    def dock(self, p, icons, x=None, extra=""):
        """a macOS dock. icons: list of html (logo imgs or app_icon()); ids {p}_d<k>"""
        cells = "".join(f'<div class="dki" id="{p}_d{k}">{h}<div class="dkdot" id="{p}_dd{k}"></div></div>' for k, h in enumerate(icons))
        return f'<div class="dock" id="{p}_dock" style="{extra}">{cells}</div>'

    # The profile shown by follow CTAs and DM cards. Set it per reel: ui.IG_PROFILE = dict(ui.IG_PROFILE, user=...).
    # avatar: an image path, or None for a circle with the name's initials. No follower counts: they go out of date.
    IG_PROFILE = dict(user="yourhandle", name="Your Name", bio="What you make, and who it helps",
                      line="New videos every week", link="example.com", avatar=None)

    def avatar(self, size, style="", cls=""):
        """the profile's picture, or its initials on the accent colour"""
        g = self.IG_PROFILE
        base = f"width:{size}px;height:{size}px;border-radius:50%;flex:none;{style}"
        if g.get("avatar"):
            return f'<img class="{cls}" src="{self.r._asset(os.path.expanduser(g["avatar"]))}" style="object-fit:cover;{base}">'
        ini = "".join(w[0] for w in g["name"].split()[:2]).upper()
        return (f'<div class="{cls}" style="{base};background:__ACC__;color:#fff;display:flex;align-items:center;justify-content:center;'
                f'font-weight:700;font-size:{size * .38:.0f}px;letter-spacing:-.02em">{E(ini)}</div>')

    def ig_follow(self, p="igf"):
        """the Instagram profile header (IG_PROFILE) as an 864x486 card body: bd.card(t0, ui.ig_follow("s9"), bg="#0F1115"), then
        ui.ig_follow_tap("s9", t0, t_follow). Ids {p}_fb (Follow), {p}_fd (Following), cursor {p}_cur"""
        g = self.IG_PROFILE
        return (f'<div style="position:absolute;inset:0;background:#0F1115;color:#F5F5F5">'
                f'{self.avatar(206, "position:absolute;left:46px;top:52px")}'
                f'<div style="position:absolute;left:292px;right:40px;top:50px">'
                f'<div style="font-weight:700;font-size:40px;letter-spacing:-.02em;color:#fff">{g["user"]}</div>'
                f'<div style="font-size:25px;margin-top:8px">{g["name"]}</div>'
                f'<div style="font-size:22px;line-height:1.38;margin-top:18px">{g["bio"]}</div>'
                f'<div style="font-size:22px;margin-top:8px">{g["line"]}</div>'
                f'<div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:22px;margin-top:8px;color:#fff">{ico("link", 24, "#fff", 2)}{g["link"]}</div></div>'
                f'<div style="position:absolute;left:46px;right:46px;top:378px;height:70px;display:flex;gap:12px">'
                f'<div id="{p}_fb" style="flex:1;position:relative;border-radius:14px;background:#0095F6;color:#fff;display:flex;align-items:center;justify-content:center;'
                f'font-weight:700;font-size:25px;overflow:hidden">Follow'
                f'<div id="{p}_fd" style="position:absolute;inset:0;background:#25292E;color:#F5F5F5;display:flex;align-items:center;justify-content:center;gap:10px;opacity:0">'
                f'Following<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#F5F5F5" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></div></div>'
                f'<div style="flex:1;border-radius:14px;background:#25292E;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:25px">Message</div></div>'
                f'{self.cursor(p)}</div>')

    def ig_follow_tap(self, p, t0, t):
        """the cursor glides to Follow and taps it on the word "follow" (t); the button turns to Following"""
        self.move(p, [(t0 + 0.25, 700, 300), (t - 0.55, f"#{p}_fb", [80, 14]), (t, f"#{p}_fb", [30, 6], "click")])
        self.js(f'UIK.setAt("#{p}_fd", {t + 0.04:.3f}, {{opacity: 1}}, {{opacity: 0}});')
        self.r.sfx(t, "tick", -37)
        self.r.sfx(t + 0.05, "pop", -35)

    def logo(self, name, size):
        return self.r.logo_svg(name, size)


# ---------------- mock apps (bodies that sit in a window) ----------------
def quote_calc(p):
    """a cake quote calculator: four fields and a total ({p}_sq types, {p}_tot counts)"""
    f = lambda lab, val, vid="": (f'<div><div class="uilbl">{E(lab)}</div><div class="uifield"{f" id={vid}" if vid else ""}>{val}</div></div>')
    return (f'<div class="qc">{f("Cake", "Two-tier birthday")}{f("Servings", "", p + "_sq")}'
            f'{f("Flavor", "Lemon and berry")}{f("Delivery", "Yes, Saturday")}'
            f'<div class="qctot"><span class="l">Estimated price</span><span class="v" id="{p}_tot">$0</span></div>'
            f'<div class="uibtn or" style="grid-column:1 / span 2">Send quote to customer</div></div>')


def planner(p, logo):
    """a content planner week: five days, post cards ({p}_c<k>) with real platform logos"""
    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    posts = [(0, "instagram", "#F3D9C9", "Sunrise in the bakery"), (1, "tiktok", "#D9E3EF", "3 sourdough myths"),
             (1, "linkedin", "#DCD8F3", "We hired 2 bakers"), (2, "youtube", "#F2E1D3", "How we laminate dough"),
             (3, "facebook", "#D3E9DF", "Customer favorite"), (4, "instagram", "#E8DAEF", "Friday kitchen tour"),
             (4, "tiktok", "#F2D9D6", "How we price a cake")]
    cols = {d: [] for d in range(5)}
    for k, (d, lg, col, tt) in enumerate(posts):
        cols[d].append(f'<div class="ppp" id="{p}_c{k}"><div class="th" style="background:{col};display:flex;align-items:flex-end;padding:6px">'
                       f'{logo(lg, 26)}</div><div class="tt">{E(tt)}</div></div>')
    grid = "".join(f'<div class="ppd"><div class="dn">{d}</div>{"".join(cols[i])}</div>' for i, d in enumerate(days))
    return (f'<div class="pp"><div class="pph"><span>December, week 2</span><span style="font-size:18px;color:#8C897F;font-weight:600">7 posts scheduled</span></div>'
            f'<div class="ppg">{grid}</div></div>'), len(posts)


def agents(p):
    """an agent hub: three agents on the left, a chat on the right ({p}_m1 user, {p}_m2 reply)"""
    av = lambda c, l: f'<div class="agav" style="background:{c}">{l}</div>'
    lst = (f'<div class="agi on">{av("#D97757", "O")}<div>Orders agent<span class="agst">Online</span></div></div>'
           f'<div class="agi">{av("#4C8DFF", "C")}<div>Support agent<span class="agst">Online</span></div></div>'
           f'<div class="agi">{av("#3E9A5B", "K")}<div>Kitchen agent<span class="agst">Online</span></div></div>')
    return (f'<div class="ag"><div class="agl"><div class="uilbl" style="margin:4px 10px 12px">Your agents</div>{lst}</div>'
            f'<div class="agc"><div class="agm u" id="{p}_m1"><span id="{p}_m1t"></span></div>'
            f'<div class="agm a" id="{p}_m2"><span class="who">Orders agent</span>Done. 14 replies sent, 3 orders booked for Thursday.</div>'
            f'<div class="agm a" id="{p}_m3"><span class="who">Kitchen agent</span>Bake schedule updated.</div></div></div>')


def dashboard(p):
    """a KPI dashboard: three tiles ({p}_k0..2 values) and a line chart ({p}_ln path, {p}_ar area)"""
    tiles = [("Revenue this month", f'<span id="{p}_k0">$0</span>', "+12% vs last month"),
             ("New orders", f'<span id="{p}_k1">0</span>', "+41 this week"),
             ("Repeat orders", f'<span id="{p}_k2">0%</span>', "+6 points")]
    t = "".join(f'<div class="kdk"><div class="l">{a}</div><div class="v">{b}</div><div class="d">{c}</div></div>' for a, b, c in tiles)
    pts = [(0, 200), (80, 186), (160, 192), (240, 160), (320, 150), (400, 118), (480, 124), (560, 86), (640, 70), (720, 40), (800, 30)]
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    chart = (f'<svg viewBox="0 0 800 240" preserveAspectRatio="none" style="position:absolute;left:20px;right:20px;top:20px;bottom:10px;width:calc(100% - 40px);height:220px">'
             f'<path id="{p}_ar" d="{d} L800,240 L0,240 Z" fill="rgba(217,119,87,.12)" stroke="none"/>'
             f'<path id="{p}_ln" d="{d}" pathLength="1" fill="none" stroke="#D97757" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    return f'<div class="kd"><div class="kdt">{t}</div><div class="kdc">{chart}</div></div>'


# ---------------- phones, notifications, chats, websites ----------------
CSS2 = r"""
.lock{position:absolute;inset:0;background:linear-gradient(170deg,#2B3A55 0%,#6E5A73 50%,#D88C6A 100%)}
.locktime{position:absolute;left:0;right:0;top:120px;text-align:center;color:#fff;font-weight:600;font-size:118px;letter-spacing:-.04em;font-family:"Inter"}
.lockdate{position:absolute;left:0;right:0;top:96px;text-align:center;color:rgba(255,255,255,.85);font-weight:600;font-size:26px}
.ntfs{position:absolute;left:18px;right:18px;top:320px;display:flex;flex-direction:column;gap:12px}
.ios{display:flex;gap:14px;align-items:center;padding:16px 18px;border-radius:26px;background:rgba(245,242,238,.86);opacity:0;color:#1F1E1C}
.ios .ic{width:56px;height:56px;border-radius:14px;flex:none;display:flex;align-items:center;justify-content:center;background:#fff;overflow:hidden}
.ios .tx{flex:1;min-width:0}.ios .ap{display:flex;justify-content:space-between;font-weight:600;font-size:17px;color:#55534C}
.ios .tt{font-weight:700;font-size:21px;margin-top:2px}.ios .bd{font-weight:500;font-size:19px;color:#3D3B35;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chat{position:absolute;inset:0;background:#fff;padding:110px 22px 22px;display:flex;flex-direction:column;gap:12px}
.chath{position:absolute;left:0;right:0;top:0;height:96px;border-bottom:1.5px solid #EEE;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;padding-bottom:10px;font-weight:600;font-size:19px;background:#F8F8F8}
.chath .av{width:44px;height:44px;border-radius:50%;background:#B9B4AA;margin-bottom:4px;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700}
.bub{max-width:78%;border-radius:24px;padding:13px 18px;font-size:23px;line-height:1.3;opacity:0}
.bub.l{background:#E9E9EB;color:#111;align-self:flex-start}.bub.r{background:#0A84FF;color:#fff;align-self:flex-end}
.bub.att{background:#fff;border:1.5px solid #E2E2E2;color:#111;align-self:flex-end;display:flex;gap:12px;align-items:center}
.site{position:absolute;inset:0;background:#fff;overflow:hidden}
.sitenav{height:76px;display:flex;align-items:center;gap:26px;padding:0 30px;border-bottom:1.5px solid #EEE;font-weight:600;font-size:20px;color:#3D3B35}
.sitelogo{font-weight:800;font-size:26px;color:#1F3A5F;letter-spacing:-.03em;margin-right:auto;display:flex;align-items:center;gap:10px}
.sitecall{height:50px;padding:0 20px;border-radius:12px;background:#1F3A5F;color:#fff;display:flex;align-items:center;gap:10px;font-weight:700;font-size:19px}
.sitehero{position:relative;height:100%;padding:44px 30px;background:linear-gradient(180deg,#F3F6FA,#fff 70%)}
.siteh1{font-weight:800;font-size:46px;line-height:1.05;letter-spacing:-.035em;color:#13253D;max-width:440px}
.sitep{font-weight:500;font-size:21px;color:#55606E;margin-top:14px;max-width:420px;line-height:1.35}
.siteform{position:absolute;right:30px;top:40px;width:330px;background:#fff;border-radius:18px;padding:20px;box-shadow:0 20px 40px -20px rgba(19,37,61,.35),0 0 0 1.5px #E7ECF2}
.siteform .ft{font-weight:800;font-size:23px;color:#13253D;margin-bottom:12px}
.sitein{height:48px;border-radius:10px;border:1.5px solid #E1E6ED;margin-bottom:10px;padding:0 14px;display:flex;align-items:center;font-size:18px;color:#8A94A3}
.sitebtn{height:52px;border-radius:12px;background:__ACC__;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:20px}
.ring{position:absolute;inset:-10px;border-radius:inherit;border:5px solid #FF8A3D;opacity:0;pointer-events:none}
"""


def phone(x, y, w, h, inner, pid=""):
    return (f'<div class="ph" id="{pid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><div class="phs">'
            f'<div class="phisl"></div>{inner}</div></div>')


def lock(inner="", time="9:41", date="Thursday, June 12"):
    return f'<div class="lock"><div class="lockdate">{E(date)}</div><div class="locktime">{E(time)}</div>{inner}</div>'


def ios(nid, icon_html, app, title, body, when="now"):
    return (f'<div class="ios" id="{nid}"><div class="ic">{icon_html}</div><div class="tx"><div class="ap"><span>{E(app)}</span><span>{E(when)}</span></div>'
            f'<div class="tt">{E(title)}</div><div class="bd">{E(body)}</div></div></div>')


def chat(cid, name, bubbles, initial="J"):
    """an iMessage-style thread. bubbles: [(side 'l'|'r'|'att', html)], ids {cid}_b<k>"""
    b = "".join(f'<div class="bub {s}" id="{cid}_b{k}">{h}</div>' for k, (s, h) in enumerate(bubbles))
    return f'<div class="chat"><div class="chath"><div class="av">{E(initial)}</div>{E(name)}</div>{b}</div>'


def site(sid, name="Corner Bakery Co.", phone_no="Call the shop", title="Fresh cakes, ready by Friday",
         text="Order online or call. We reply within the hour.", form="Order a cake", fields=("Name", "Phone", "Pickup day"),
         button="Send my order"):
    """a small-business website: nav with a Call button ({sid}_call), hero, and an order form ({sid}_form)"""
    return (f'<div class="site"><div class="sitenav"><div class="sitelogo">{ico("check", 26, "__ACC__", 3)}{E(name)}</div>'
            f'<span>Services</span><span>Reviews</span><div class="sitecall" id="{sid}_call">{ico("phone", 20, "#fff", 2.2)}{E(phone_no)}<div class="ring" id="{sid}_callr"></div></div></div>'
            f'<div class="sitehero"><div class="siteh1">{E(title)}</div>'
            f'<div class="sitep">{E(text)}</div>'
            f'<div class="siteform" id="{sid}_form"><div class="ft">{E(form)}</div>{"".join(f"<div class=sitein>{E(x)}</div>" for x in fields)}'
            f'<div class="sitebtn">{E(button)}</div><div class="ring" id="{sid}_formr"></div></div></div></div>')


# ---------------- Flow: one board behind the speaker, a camera that flies across it ----------------
# No full-screen cards sliding in and out: every demo is a scene on one big board UNDER the speaker's camera. The
# board's camera flies between scenes (motion blur from its real speed) and connector lines run from one scene into the
# next, so the reel reads as one piece of motion. The speaker is on screen most of the time:
#   full   = the full shot (the board is hidden behind it)
#   split  = the board above, the speaker in the band below (the engine's split layout)
#   canvas = the band slides down out of frame and the board fills the screen (only for short stretches)
# Every jump cut sits inside a state change (full <-> split camera morph, or the band sliding), so no jump cut shows.

FLOW_CSS = r"""
#flw{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden;pointer-events:none}
#flwc{position:absolute;left:0;top:0;width:8000px;height:6000px;transform-origin:0 0}
.flws{position:absolute;width:1080px;height:1200px}
.uilk{position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:26;pointer-events:none;mix-blend-mode:screen;visibility:hidden}
.uilk.uiburn{z-index:31}
.uibc{position:absolute;left:0;top:0;width:1080px;height:1920px;pointer-events:none;mix-blend-mode:screen}
.uifs{position:absolute;top:-500px;width:380px;height:3000px;z-index:27;pointer-events:none;mix-blend-mode:screen;visibility:hidden;filter:blur(6px)}
.uifs .uifsb{position:absolute;inset:0;background:linear-gradient(90deg,rgba(60,25,10,0),rgba(160,85,30,.6) 28%,rgba(130,62,22,.55) 72%,rgba(60,25,10,0))}
.uifs i{position:absolute;left:205px;width:130px;height:94px;border-radius:18px;background:#FFF2DC;box-shadow:0 0 34px 8px rgba(255,180,110,.6)}
.uifs b{position:absolute;left:52px;top:0;writing-mode:vertical-rl;transform:scaleX(-1);font:800 78px/1 "Inter",sans-serif;letter-spacing:.08em;color:#FFB04A;opacity:.85;white-space:nowrap}
.uifs u{position:absolute;left:0;top:0;bottom:0;width:12px;background:#5FF3E4;opacity:.75}
#flwfade{position:absolute;left:0;top:0;width:1080px;height:1920px;pointer-events:none;
  background:linear-gradient(180deg,rgba(242,241,237,0) 0px,#F2F1ED 46px) no-repeat;}
.flwcard{position:absolute;background:#fff;border-radius:34px;overflow:hidden;
  box-shadow:0 34px 70px -28px rgba(30,26,20,.42),0 2px 8px rgba(30,26,20,.10)}
.flwlink{fill:none;stroke:__ACC__;stroke-width:4;stroke-linecap:round;stroke-linejoin:round;opacity:.7}
"""


# Motion blur on every camera move, transition and zoom. The blur is a gaussian sigma, so a little goes a long way:
# much more than this blurs the face out in the middle of a move.
SMEAR_K, SMEAR_MAX = 0.2, 18                                    # sigma per px of travel per frame, cap in screen px
SMEAR_BAND = "{ shutter: 180, max: 20, strength: .45 }"
MORPH_SMEAR = """(() => { const f = 1001 / 30000, cv = q("#camv"), pv = q("#pzpopv");
  const geo = t => { const m = layAt(t), [zs, zx] = zoomAt(t), L = BX * m, T = BY * m, Wd = 1080 + (BW - 1080) * m, Ht = 1920 + (BH - 1920) * m;
    const vh = (1920 + (BH * C.bz - 1920) * m) * zs, vw = vh * (C.ar || 16 / 9), fy = C.fyf + (C.fyb - C.fyf) * m;
    let lx = Wd * (.5 + zx) - vw * C.face[0], ty = Ht * fy - vh * C.face[1];
    lx = Math.min(0, Math.max(Wd - vw, lx)); ty = Math.min(0, Math.max(Ht - vh, ty));
    return [L + lx + vw / 2, T + ty + vh / 2, vh]; };
  AE.smear(tl, [cv, pv].filter(Boolean), 0, C.D, t => { const a = geo(t), b = geo(t - f), z = Math.abs(a[2] - b[2]) * .5;
    return [Math.min(%(mx)s, (Math.abs(a[0] - b[0]) + z * .6) * %(k)s), Math.min(%(mx)s, (Math.abs(a[1] - b[1]) + z) * %(k)s)]; });
})();""" % {"mx": 8, "k": 0.15}


class Flow:
    VIEW = {"split": (100, 280, 880, 540), "canvas": (100, 280, 880, 955)}   # where a framed rect lands on screen (the phone safe area)
    FADE = {"split": 838, "canvas": 1262, "full": 838}
    BAND_OUT = 900                                                       # band slides this far down in canvas
    T = 0.5                                                              # every state change (== paperkit MORPH)

    def __init__(self, r, ui, breakout=None):
        """breakout: the speaker's head breaks out of the band onto the board. The band's top edge sits at eye level
        and the head, cut out of base.mp4 frame by frame, rises over it onto the paper. Pass a dict (all optional):
        seam (band top y, 1060), zoom (band video scale for a 4K source, 0.8; other sizes are scaled to match), crop
        (x, y, w, h in base.mp4 px around the head, cut out only there), cap (split caption line y, 705), cap_full (the
        full shot's caption line, 340), pop (px the cut-out reaches over the seam, 390). The reel must be
        PaperReel(pop=True, face=(eyes x, eyes y as fractions of the source frame))."""
        self.r, self.ui = r, ui
        r.css.append(FLOW_CSS)
        self.parts, self.states, self.looks, self.links = [], [], [], []
        self.k = 0
        self.drift = 0.0          # e.g. 0.025: the board camera keeps pushing in slowly (up to 2.5%) while it holds
        self.breakout = breakout
        if breakout is not None:
            # cap 705: the top of the head rises to about y 770 when the speaker leans in, so the line sits above that
            # (paperkit also raises any single line the head would still touch). cap_full 340: on the full shot the
            # captions go above the head, not on the chest. zoom 0.8 / pop 390: at zoom 1.0 the band is a tight shot of
            # the face and a lean cuts the hair flat; at 0.8 the hair tops out ~315 px over the seam, inside 390.
            b = {**dict(seam=1060, zoom=0.8, crop=None, cap=705, cap_full=340, pop=390, kind="lift"), **breakout}
            seam, bh = b["seam"], 900
            r.band = [0, seam, 1080, bh, 0]                       # full width, straight seam, bottom runs off frame
            r.fyb = 0.0                                           # the eyes (r.face) sit on the seam
            r.band_zoom = 2160 * b["zoom"] / bh                   # a 4K source shown at `zoom` scale in the band
            r.cap_y["split"] = b["cap"]                           # captions on the paper just over the head
            r.cap_y["full"] = b["cap_full"]                       # and over the wall above the head on the full shot
            r.pop_h, r.pop_crop = b["pop"], b["crop"]
            r.pop_kind = b["kind"] if b["crop"] else "person"     # "lift": a crisp subject mask, needs the crop
            # board content stays clear of the head and the caption line
            self.VIEW = dict(Flow.VIEW, split=(100, 270, 880, b["cap"] - 335))
            self.FADE = dict(Flow.FADE, split=b["cap"] - 70)
            self.BAND_OUT = 900 + b["pop"] + 40                   # in canvas the head must leave the frame too

    # ----- the board -----
    def add(self, html, x, y, w=1080, h=1200, sid=None):
        """a scene at board coordinates (x, y); its html is positioned inside a w x h box"""
        idattr = f' id="{sid}"' if sid else ""
        self.parts.append(f'<div class="flws ui"{idattr} style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{html}</div>')

    def card(self, html, x, y, w=864, h=486, cid=None, dark=False):
        """a rounded card on the board (the paper-split card, now part of the canvas)"""
        cid = cid or f"fc{len(self.parts)}"
        self.parts.append(f'<div class="flwcard ui" id="{cid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
                          f'{"background:#0E0E10;" if dark else ""}"><div class="ui" style="inset:0">{html}</div></div>')
        return cid

    def link(self, pts, t, dur=0.6, lid=None):
        """an accent-coloured connector between scenes, drawn at t (board coordinates, list of (x, y))"""
        lid = lid or f"fl{len(self.links)}"
        d = "M" + " L".join(f"{x:.0f},{y:.0f}" for x, y in pts)
        self.links.append(f'<path class="flwlink" id="{lid}" d="{d}" pathLength="1"/>')
        self.ui.js(f'tl.set("#{lid}", {{strokeDasharray: "0 1", strokeDashoffset: 0}}, 0); '
                   f'tl.fromTo("#{lid}", {{strokeDasharray: "0 1"}}, {{strokeDasharray: "1 0", duration: {dur:.3f}, ease: UIK.heavy, immediateRender: false}}, {t:.3f});')
        return lid

    # ----- the timeline -----
    def state(self, t, s):
        """switch to full | split | canvas starting at t (the move takes T seconds)"""
        self.states.append((round(t, 3), s))

    def cut(self, c, s):
        """switch state so the jump cut at c lands in the middle of the move"""
        self.state(c - self.T / 2, s)

    def look(self, t, rect, d=0.7):
        """fly the board camera so rect (x, y, w, h in board px) fills the view, starting at t, arriving at t + d"""
        self.looks.append((round(t, 3), rect, d))

    def state_at(self, t):
        cur = "split"
        for tt, s in sorted(self.states):
            if tt <= t + 1e-6: cur = s
        return cur

    def _target(self, rect, state):
        vx, vy, vw, vh = self.VIEW["canvas" if state == "canvas" else "split"]
        x, y, w, h = rect
        s = min(vw / w, vh / h)
        cx, cy = x + w / 2, y + h / 2
        return [round(vx + vw / 2 - s * cx, 1), round(vy + vh / 2 - s * cy, 1), round(s, 4)]

    def build(self, check=True):
        import json
        r = self.r
        st = sorted(self.states)
        # 1) layouts for the engine: split and canvas are both its "split" (canvas adds the band slide)
        prev = None
        for t, s in st:
            lay = "full" if s == "full" else "split"
            if lay != prev:
                r.layout(max(0.0, t), lay)
                prev = lay
        # 1b) breakout: no head cut-out is needed while the band is off screen
        if self.breakout is not None:
            r.pop_skip = [(max(0.0, t) + self.T + 0.05, st[i + 1][0] - 0.05) for i, (t, s) in enumerate(st)
                          if s == "canvas" and i + 1 < len(st) and st[i + 1][0] - 0.05 > max(0.0, t) + self.T + 0.05]
        # 2) the band (and anything riding with it) slides down for canvas, the paper fade follows the view
        band, fade = [], []
        last = None
        for t, s in st:
            y = self.BAND_OUT if s == "canvas" else 0
            f = self.FADE[s]
            if last is None:
                band.append([0, y]); fade.append([0, f])
            else:
                band += [[max(0.0, t), last[0]], [max(0.0, t) + self.T, y, [.55, 0, .25, 1]]]
                fade += [[max(0.0, t), last[1]], [max(0.0, t) + self.T, f, [.55, 0, .25, 1]]]
            last = (y, f)
        # the head cut-out (#pzpop) rides the band down and up with it
        self.ui.js(f'AE.keys(tl, "#cam{",#pzpop" if self.breakout is not None else ""}", {{ y: {json.dumps(band)} }}, {{ smear: {SMEAR_BAND} }});')
        self.ui.js(f'AE.keys(tl, "#flwfade", {{ y: {json.dumps(fade)} }});')
        # 3) the board camera
        keys = {"x": [], "y": [], "scale": []}
        prevT = None
        vx_, vy_, vw_, vh_ = self.VIEW["split"]
        dcx, dcy = vx_ + vw_ / 2, vy_ + vh_ / 2

        def drifted(T, hold):
            # a hold of `hold` s ends pushed in by up to self.drift around the view's centre
            k = 1 + self.drift * min(1.0, hold / 3.0)
            return [round(dcx - (dcx - T[0]) * k, 1), round(dcy - (dcy - T[1]) * k, 1), round(T[2] * k, 4)]
        prev_end = None
        for t, rect, d in sorted(self.looks, key=lambda z: z[0]):
            tgt = self._target(rect, self.state_at(t + d))
            if prevT is None:
                for k, v in zip(("x", "y", "scale"), tgt): keys[k].append([0, v])
            elif self.drift and prev_end is not None and t - prev_end > 0.8:
                start = drifted(prevT, t - prev_end)
                for k, a, b in zip(("x", "y", "scale"), start, tgt):
                    keys[k] += [[t, a, "kit.drift"], [t + d, b, [.45, 0, .2, 1]]]
            else:
                for k, a, b in zip(("x", "y", "scale"), prevT, tgt):
                    keys[k] += [[t, a], [t + d, b, [.45, 0, .2, 1]]]
            prevT, prev_end = tgt, t + d
        if prevT is not None and self.drift and r.D - prev_end > 0.8:
            for k, v in zip(("x", "y", "scale"), drifted(prevT, r.D - prev_end)):
                keys[k].append([round(r.D, 3), v, "kit.drift"])
        if prevT is not None:
            # blur from what the viewer sees move: the board point under the view's centre (pan) plus the zoom's spread
            # (edges move r * ds / s). The raw x/y keys change by hundreds of px in a push-in even when the picture barely
            # pans, so blurring from those makes every zoom unreadable for ~0.35 s.
            vx, vy, vw, vh = self.VIEW["split"]
            cx, cy = vx + vw / 2, vy + vh / 2
            self.ui.js(f'''(() => {{ const K = AE.keys(tl, "#flwc", {json.dumps(keys)}), f = 1001 / 30000, k = {SMEAR_K};
  AE.smear(tl, "#flwc", K.start, K.end + 2 * f, t => {{ const s = K.value("scale", t) || 1, s0 = K.value("scale", t - f) || 1;
    const x = K.value("x", t), x0 = K.value("x", t - f), y = K.value("y", t), y0 = K.value("y", t - f);
    const z = Math.abs(s - s0) / s0 * 480;
    const dx = Math.abs(x - x0 + (s - s0) * ({cx:.0f} - x0) / s0), dy = Math.abs(y - y0 + (s - s0) * ({cy:.0f} - y0) / s0);
    return [Math.min({SMEAR_MAX}, (dx + z) * k) / s, Math.min({SMEAR_MAX}, (dy + z) * k) / s]; }});
}})();''')
        # the engine's full <-> split morph moves the video too: smear it (and the head cut-out) by its real velocity
        self.ui.js(MORPH_SMEAR)
        # 4) captions over the full board read as serif caps under it
        for i, (t, s) in enumerate(st):
            if s != "canvas": continue
            t1 = st[i + 1][0] if i + 1 < len(st) else r.D
            r.cap_style(max(0.0, t) + 0.2, t1 + 0.25, "pz-serif pz-dark", 1380)
        # 5) every jump cut must sit inside a state change
        if check:
            moves = [(max(0.0, t), max(0.0, t) + self.T) for t, _ in st if t > 0]
            bad = [c for c in r.cuts if not any(a + 0.08 <= c <= b - 0.08 for a, b in moves)]
            print("board: every jump cut is inside a move" if not bad else f"board: JUMP CUTS SHOWING at {[round(c, 2) for c in bad]}")
            vis = sum((st[i + 1][0] if i + 1 < len(st) else r.D) - max(0, t) for i, (t, s) in enumerate(st) if s != "canvas")
            print(f"board: speaker on screen {vis / r.D * 100:.0f}% of the reel")
        svg = f'<svg style="position:absolute;left:0;top:0;width:8000px;height:6000px;overflow:visible">{"".join(self.links)}</svg>'
        r.under.append(f'<div id="flw"><div id="flwc">{svg}{"".join(self.parts)}</div></div><div id="flwfade"></div>')


class Board:
    """Scenes laid out along a snake on the Flow board (5 per row, 1350 x 1450 px apart). place() adds the next scene,
    draws a line from the last one and flies the camera to it, so consecutive scenes always read as one path.

        bd = Board(fl)
        i = bd.card(t0, inner_html)                    # a rounded 864x486 card 
        i = bd.image(t0, "/path/capture.png")          # a news receipt or capture, 960x540
        i = bd.scene(t0, html)                         # any full scene html (window, phone, list); framing is picked
        bd.zoom(t, i, (x, y, w, h))                    # push the camera in on part of scene i (scene-local px)
    Scene html uses scene-local px in a 1080 x 1200 box (content usually y 230-1150)."""
    CARD = (108, 298, 864, 486)

    def __init__(self, fl, cols=5, dx=1350, dy=1450, cine=False):
        """cine: softer transitions. As the camera flies to a scene, the one
        it leaves sinks back out of focus (blur, dim, shrink) and the new one pulls into focus as it lands"""
        self.fl, self.cols, self.dx, self.dy = fl, cols, dx, dy
        self.n = 0
        self.cine = cine

    def pos(self, i):
        row, col = divmod(i, self.cols)
        col = col if row % 2 == 0 else self.cols - 1 - col
        return 100 + col * self.dx, 100 + row * self.dy

    def rect(self, i, x, y, w, h):
        X, Y = self.pos(i)
        return (X + x, Y + y, w, h)

    def link(self, i, j, t, dur=0.6):
        (X1, Y1), (X2, Y2) = self.pos(i), self.pos(j)
        if abs(Y1 - Y2) < 1:
            p, q = ((X1 + 1040, Y1 + 600), (X2 + 40, Y2 + 600)) if X2 > X1 else ((X1 + 40, Y1 + 600), (X2 + 1040, Y2 + 600))
        else:
            p, q = (X1 + 540, Y1 + 1060), (X2 + 540, Y2 + 220)
        self.fl.link([p, q], t, dur)

    def place(self, html, rect, t0, d=0.75):
        i = self.n
        self.n += 1
        self.last = (i, rect, None)
        if self.cine:
            # outer box: the focus-in; inner box: the focus-out (separate elements so the two never fight over scale)
            ox, oy = rect[0] + rect[2] / 2, rect[1] + rect[3] / 2
            html = f'<div class="bdin" id="bds{i}i" style="position:absolute;left:0;top:0;width:100%;height:100%;transform-origin:{ox:.0f}px {oy:.0f}px">{html}</div>'
            self.fl.add(html, *self.pos(i), sid=f"bds{i}")
            self.fl.ui.js(f'tl.set("#bds{i}", {{transformOrigin: "{ox:.0f}px {oy:.0f}px"}}, 0);')
            if i and t0 > 0.05:
                a = max(0.0, t0 - 0.3)
                self.fl.ui.js(
                    f'tl.fromTo("#bds{i}", {{scale: 1.07, filter: "blur(16px) brightness(1.12)"}}, {{scale: 1, filter: "blur(0px) brightness(1)", '
                    f'duration: {d:.3f}, ease: AE.ease([.45, 0, .2, 1]), immediateRender: false}}, {a:.3f});'   # same start, length and curve as the camera flight
                    f'tl.set("#bds{i}", {{filter: "none"}}, {a + d + 0.06:.3f});'
                    f'tl.fromTo("#bds{i - 1}i", {{scale: 1, opacity: 1, filter: "blur(0px) brightness(1)"}}, {{scale: .94, opacity: .45, '
                    f'filter: "blur(14px) brightness(.9)", duration: .5, ease: AE.ease("kit.leave"), immediateRender: false}}, {a:.3f});'
                    f'tl.set("#bds{i - 1}i", {{scale: 1, opacity: 1, filter: "none"}}, {a + d + 0.35:.3f});')
        else:
            self.fl.add(html, *self.pos(i))
        if i:
            self.link(i - 1, i, max(0.0, t0 - 0.45))
        self.fl.look(max(0.0, t0 - 0.3) if t0 > 0.05 else 0, self.rect(i, *rect), d if t0 > 0.05 else 0.1)
        return i

    def _bg(self, bg, t0, until):
        """a card background: a colour, or "plasma" (a moving plasma ground; put white type on it)"""
        if bg == "plasma":
            return "background:#0B1020", self.fl.ui.plasma(t0 - 1.0, until if until is not None else t0 + 12)
        return f"background:{bg}", ""

    def card(self, t0, inner, bg="#fff", until=None):
        """the rounded 864x486 card. bg: a colour or "plasma" (until: when the plasma stops drawing, default t0 + 12)"""
        x, y, w, h = self.CARD
        cid = f"bdc{self.n}"
        st, ground = self._bg(bg, t0, until)
        i = self.place(f'<div class="flwcard" id="{cid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{st}">{ground}'
                       f'<div class="ui" style="inset:0;z-index:1">{inner}</div></div>', (88, 278, 904, 526), t0)
        self.last = (i, (88, 278, 904, 526), (cid, x, y, w, h))
        return i

    def image(self, t0, src_rel, pos="0% 0%"):
        """src_rel: a project-relative asset path (r._asset(path))"""
        cid = f"bdc{self.n}"
        i = self.place(f'<div class="flwcard" id="{cid}" style="left:60px;top:250px;width:960px;height:540px"><img src="{src_rel}" '
                       f'style="width:100%;height:100%;object-fit:cover;object-position:{pos}"></div>', (60, 250, 960, 540), t0)
        self.last = (i, (60, 250, 960, 540), (cid, 60, 250, 960, 540))
        return i

    def stack(self, t0, inner, bg="#fff", d=0.7, until=None):
        """Stack (motion-toolkit tx.stack): the next card rides up
        over the last card() or image() in the same spot while that one sinks back, shrinks and darkens. No camera
        flight and no new line: use it when the new card is the next step of the same thing (a report, then its
        number). The camera re-frames only if the state changes. Same box as the card under it; bg as card()."""
        if not getattr(self, "last", None) or not self.last[2]:
            raise ValueError("stack() needs a card() or image() before it")
        i, rect, (pid, x, y, w, h) = self.last
        cid = self.fl.ui.nid("stk")
        st, ground = self._bg(bg, t0, until)
        ov = self.fl.ui.nid("stko")
        X, Y = self.pos(i)
        self.fl.add(f'<div id="{ov}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:34px;background:#0E0E10;opacity:0"></div>'
                    f'<div class="flwcard" id="{cid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{st}">{ground}'
                    f'<div class="ui" style="inset:0;z-index:1">{inner}</div></div>', X, Y)
        a = max(0.0, t0 - 0.3)
        b = a + d
        E = "[.45, 0, .2, 1]"
        self.fl.ui.js(f'tl.set("#{cid}", {{autoAlpha: 0}}, 0); tl.set("#{cid}", {{autoAlpha: 1}}, {a:.3f});'
                      f'AE.keys(tl, "#{cid}", {{ y: [[{a:.3f}, {h * 1.12:.0f}], [{b:.3f}, 0, {E}]], scale: [[{a:.3f}, 1.04], [{b:.3f}, 1, {E}]] }}, {{ smear: {SMEAR_BAND} }});'
                      f'AE.keys(tl, "#{pid}", {{ y: [[{a:.3f}, 0], [{b:.3f}, -26, {E}]], scale: [[{a:.3f}, 1], [{b:.3f}, .93, {E}]] }});'
                      f'AE.keys(tl, "#{ov}", {{ y: [[{a:.3f}, 0], [{b:.3f}, -26, {E}]], scale: [[{a:.3f}, 1], [{b:.3f}, .93, {E}]], opacity: [[{a:.3f}, 0], [{b:.3f}, .42, {E}]] }});')
        self.fl.look(a, self.rect(i, *rect), d)
        self.last = (i, rect, (cid, x, y, w, h))
        return i

    def deck(self, t0, cards, beats, size=(860, 400), gap=700, until=None, dof=9, end=None):
        """A 3D deck (motion-toolkit camera3d): cards stand at
        increasing depth in one scene and a real 3D camera flies from one to the next on the spoken words, with depth of
        field, so the cards behind and passed go soft. cards: inner html per card (or (html, w, h, bg)); beats: the
        reel time each card should be landed on (one per card; the move starts 0.35 s before). end: an optional time
        to pull back to a tilted view of the whole deck (a recap, e.g. on "competitors"). Use it in canvas state."""
        ui = self.fl.ui
        k0 = ui.nid("dk")
        vp, wd = k0 + "vp", k0 + "w"
        boxes, cent = [], []
        for j, c in enumerate(cards):
            html_, w, h, bg = (c if isinstance(c, tuple) else (c, size[0], size[1], "#fff"))
            m = j - (len(cards) - 1) / 2                       # a diagonal staircase: deeper cards sit lower right,
            cx, cy = 540 + m * 150, 600 + m * 110              # so the pull-back shows every card's edge
            boxes.append(f'<div class="flwcard" id="{k0}c{j}" data-z="{j * gap}" data-dof style="left:{cx - w / 2:.0f}px;top:{cy - h / 2:.0f}px;'
                         f'width:{w}px;height:{h}px;background:{bg}"><div class="ui" style="inset:0">{html_}</div></div>')
            cent.append((cx, cy, j * gap, w))
        html = (f'<div id="{vp}" style="position:absolute;left:0;top:0;width:1080px;height:1200px;overflow:visible">'
                f'<div id="{wd}" style="position:absolute;left:0;top:0;width:1080px;height:1200px">{"".join(boxes)}</div></div>')
        i = self.place(html, (60, 140, 960, 920), t0)
        a = max(0.0, t0 - 0.3)
        keys = []
        cx, cy, z, w = cent[0]
        mx, my, mz = (sum(c[0] for c in cent) / len(cent), sum(c[1] for c in cent) / len(cent), sum(c[2] for c in cent) / len(cent))
        keys.append(dict(t=round(a, 3), target=[round(mx), round(my), round(mz)], fw=round(w * 2.3), rx=16, ry=-20))   # the whole deck, tilted
        keys.append(dict(t=round(max(a + 0.6, beats[0] + 0.35), 3), target=[cx, cy, z], fw=round(w + 180), rx=3, ry=-3, stop=True))
        for j in range(1, len(cent)):
            cx, cy, z, w = cent[j]
            pc = cent[j - 1]
            keys.append(dict(t=round(beats[j] - 0.35, 3), target=[pc[0], pc[1], pc[2]], fw=round(pc[3] + 180), rx=3, ry=(-3 if (j - 1) % 2 == 0 else 3), stop=True))
            keys.append(dict(t=round(beats[j] + 0.35, 3), target=[cx, cy, z], fw=round(w + 180), rx=3, ry=(3 if j % 2 else -3), stop=True))
        if end is not None:
            last = cent[-1]
            keys.append(dict(t=round(end - 0.1, 3), target=[last[0], last[1], last[2]], fw=round(last[3] + 180), rx=3, ry=3, stop=True))
            keys.append(dict(t=round(end + 0.8, 3), target=[round(mx), round(my), round(mz)], fw=round(last[3] * 2.1), rx=14, ry=-18, stop=True))
        ts = [k["t"] for k in keys]
        if any(b <= a for a, b in zip(ts, ts[1:])):
            raise ValueError(f"deck: beats too close (each move takes 0.7 s): keys at {ts}")
        # a card the camera has passed fades out (it would fill the lens), and comes back for the end pull-back
        for j in range(len(cent) - 1):
            ok = [[round(beats[j + 1] - 0.35, 3), 1], [round(beats[j + 1] + 0.15, 3), 0]]
            if end is not None:
                ok += [[round(end - 0.1, 3), 0], [round(end + 0.6, 3), 1]]
            ui.js(f'AE.keys(tl, "#{k0}c{j}", {{ opacity: {ok} }});')
        u = until if until is not None else (max(beats[-1], end or 0) + 3.0)
        import json as _j
        ui.js(f'AE.camera3d(tl, {{ viewport: "#{vp}", world: "#{wd}", perspective: 2000, from: {a:.3f}, until: {u:.3f}, mode: "segments", '
              f'ease: "kit.glide", keys: {_j.dumps(keys)}, handheld: {{ amp: 2 }}, dof: {{ strength: {dof} }} }});')
        self.last = (i, (60, 140, 960, 920), None)
        return i

    def scene(self, t0, html, rect=None):
        """framing: a phone over the band shows its top (big enough to read), a phone on the full board shows whole,
        a window frames the window, anything else frames the middle of the scene"""
        if rect is None:
            phone = 'class="ph"' in html
            split = self.fl.state_at(t0 + 0.4) != "canvas"
            if phone and split: rect = (240, 180, 600, 600)
            elif phone: rect = (230, 190, 620, 1080)
            elif "uiwin" in html: rect = (30, 250, 1020, 660)
            else: rect = (90, 230, 900, 900)
        return self.place(html, rect, t0)

    def zoom(self, t, i, rect, d=0.55):
        self.fl.look(t, self.rect(i, *rect), d)
