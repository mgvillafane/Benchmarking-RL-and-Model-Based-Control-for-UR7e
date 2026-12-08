/* Shared behaviour: mobile menu, section index highlight, hero video, real-robot traces, charts, and motion.
   Data comes from data.js (window.SITE_DATA), so the pages also work opened straight from disk. */
(function () {
  "use strict";
  var doc = document, D = window.SITE_DATA || {};
  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var NS = "http://www.w3.org/2000/svg";
  var FAMILY = { model: "var(--model)", learned: "var(--learned)", hybrid: "var(--hybrid)" };
  function $(s, r) { return (r || doc).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || doc).querySelectorAll(s)); }
  function el(tag, cls, text) { var n = doc.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function svg(tag, attrs, parent) { var n = doc.createElementNS(NS, tag); for (var k in attrs) n.setAttribute(k, attrs[k]); if (parent) parent.appendChild(n); return n; }

  /* ---------- motion ----------
     Things play once, when they first come into view. Nothing is hidden or moved if the reader asks for less motion. */
  var EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
  function enter(node, run) {
    if (calm || !("IntersectionObserver" in window) || !node.animate) return;
    var first = true; node.classList.add("wait");
    var io = new IntersectionObserver(function (es) {
      var e = es[es.length - 1], past = first && e.boundingClientRect.bottom < 64; first = false;
      // start once a third of it is in, or it fills half the screen, or its top is already above the screen
      var ready = e.isIntersecting && (e.intersectionRatio >= 0.3 || e.intersectionRect.height > window.innerHeight / 2 || e.boundingClientRect.top < 64);
      if (!ready && !past) return;
      io.disconnect(); node.classList.remove("wait"); if (!past) run(node);      // already scrolled past: just show it
    }, { rootMargin: "0px 0px -6% 0px", threshold: [0, 0.1, 0.2, 0.3] });
    io.observe(node);
  }
  function show(nodes, from, step, ms, t0) {
    nodes.forEach(function (n, i) {
      var to = {}; for (var k in from) to[k] = { opacity: 1, translate: "0 0", scale: 1 }[k];
      n.animate([from, to], { delay: (t0 || 0) + (typeof step === "function" ? step(n, i) : i * step), duration: ms, easing: EASE, fill: "backwards" });
    });
  }
  function sweep(g, ms, ease) { g.animate([{ clipPath: "inset(-20px 100% -20px -4px)" }, { clipPath: "inset(-20px -60px -20px -4px)" }], { duration: ms, easing: ease || "ease-in-out", fill: "backwards" }); }

  /* ---------- equations, one term at a time ----------
     \T{n}{...} in the source becomes data-t="n". Words with data-for="n" explain that term and light up with it. */
  var turns = [];                                                      // [block, end time]: blocks on screen together take turns
  function onScreen(n) { var r = n.getBoundingClientRect(); return r.bottom > 64 && r.top < window.innerHeight; }
  var queue = [];                                                      // boxes that come into view together start from the top one
  function enqueue(order, run) {
    queue.push([order, run]); if (queue.length > 1) return;
    setTimeout(function () { var q = queue; queue = []; q.sort(function (a, b) { return a[0] - b[0]; }).forEach(function (x) { x[1](); }); }, 60);
  }
  $$(".alg").forEach(function (alg, nth) {
    var boxes = $$(".math", alg), notes = $$("[data-for]", alg), built = [], css = getComputedStyle(alg), STEP = 380;
    var hue = css.getPropertyValue("--c").trim(), wash = css.getPropertyValue("--w").trim();
    function about(k) { return notes.filter(function (n) { return n.getAttribute("data-for").split(" ").indexOf(k) >= 0; }); }
    function build(box) {
      var terms = $$("[data-t]", box), order = [], now = performance.now(), told = [];
      var t0 = turns.reduce(function (w, p) { return p[0] === alg ? Math.max(w, p[1] - now) : onScreen(p[0]) ? Math.max(w, Math.min(1800, p[1] - now)) : w; }, 0);
      terms.forEach(function (t) { var k = t.getAttribute("data-t"); if (order.indexOf(k) < 0) order.push(k); });
      order.sort(function (a, b) { return a - b; });
      terms.forEach(function (t) {
        var ink = getComputedStyle(box).color;
        t.animate([{ opacity: 0, top: "8px", color: hue, easing: EASE }, { opacity: 1, top: "0px", color: hue, offset: 0.4 }, { opacity: 1, top: "0px", color: hue, offset: 0.65 }, { opacity: 1, top: "0px", color: ink }],
          { delay: t0 + order.indexOf(t.getAttribute("data-t")) * STEP, duration: 1300, fill: "backwards" });
      });
      order.forEach(function (k, i) {
        about(k).forEach(function (n) {
          if (told.indexOf(n) >= 0) return; told.push(n);
          n.animate([{ backgroundColor: "transparent" }, { backgroundColor: wash, offset: 0.2 }, { backgroundColor: wash, offset: 0.6 }, { backgroundColor: "transparent" }], { delay: t0 + i * STEP, duration: 1700 });
        });
      });
      turns.push([alg, now + t0 + order.length * STEP]); built.push(box);
    }
    boxes.forEach(function (b, i) {
      enter(b, function () {
        if (built.indexOf(b) >= 0) return;
        b.classList.add("wait");
        enqueue(10 * nth + i, function () { boxes.slice(0, i + 1).forEach(function (x) { if (built.indexOf(x) < 0) { x.classList.remove("wait"); build(x); } }); });
      });
    });
    if (!calm && boxes[0] && boxes[0].animate) {
      var again = el("button", "replay", "Replay"); again.type = "button"; again.setAttribute("aria-label", "Replay: " + $("h3", alg).textContent);
      again.addEventListener("click", function () {
        $$("[data-t], [data-for]", alg).forEach(function (n) { n.getAnimations().forEach(function (a) { a.cancel(); }); });
        turns = []; boxes.forEach(function (b) { b.classList.remove("wait"); build(b); });
      });
      boxes[0].parentNode.appendChild(again);
    }
    // point at a term, or at the words about it, to see the pair
    function pick(n) {
      var keys = n ? (n.getAttribute("data-t") || n.getAttribute("data-for")).split(" ") : [];
      if (n && !keys.some(function (k) { return about(k).length; })) keys = [];
      alg.classList.toggle("pick", keys.length > 0);
      $$("[data-t]", alg).forEach(function (t) { t.classList.toggle("lit", keys.indexOf(t.getAttribute("data-t")) >= 0); });
      notes.forEach(function (p) { p.classList.toggle("lit", p === n && keys.length > 0 || !!(n && n.hasAttribute("data-t")) && keys.some(function (k) { return about(k).indexOf(p) >= 0; })); });
    }
    function at(e) { return e.target.closest("[data-t], [data-for]"); }
    alg.addEventListener("pointerover", function (e) { if (e.pointerType === "mouse") pick(at(e)); });
    alg.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") pick(null); });
    alg.addEventListener("click", function (e) { if (e.pointerType && e.pointerType !== "mouse") { var n = at(e); pick(n && !n.classList.contains("lit") ? n : null); } });
  });

  /* ---------- diagrams, tables and lists ---------- */
  $$(".flow").forEach(function (f) {
    var parts = $$(".flow-row > *", f), back = $(".flow-back", f);
    enter(f, function () {
      show(parts, { opacity: 0, translate: "-10px 0" }, 150, 500);
      if (back) back.animate([{ clipPath: "inset(-20px -10px -24px 100%)" }, { clipPath: "inset(-20px -10px -24px -12px)" }], { delay: parts.length * 150 + 100, duration: 900, easing: "ease-in-out", fill: "backwards" });
    });
  });
  $$(".arm").forEach(function (a) { enter(a, function () { show($$(".pin", a), { opacity: 0, scale: 0.2 }, 160, 420); show($$("li", a), { opacity: 0 }, 160, 420); }); });
  $$(".heat").forEach(function (t) { enter(t, function () { show($$("td.h", t), { opacity: 0 }, function (c) { return 35 * (c.cellIndex + c.parentNode.rowIndex); }, 420); }); });
  $$(".versus").forEach(function (v) { enter(v, function () { show($$(".what, .big", v), { opacity: 0, translate: "0 10px" }, function (c, i) { return 170 * Math.floor(i / 3) + 60 * (i % 3); }, 600); }); });
  $$(".walk > li").forEach(function (li) { enter(li, function () { show([li], { opacity: 0, translate: "0 12px" }, 0, 550); }); });
  $$(".dots.still").forEach(function (d) { enter(d, function () { show($$(".tick", d), { opacity: 0 }, 60, 300); show($$(".dots-mark", d), { opacity: 0, scale: 0.2 }, 70, 420, 350); }); });
  $$("svg.curve").forEach(function (s) { enter(s, function () { sweep($(".sweep", s), 1500); }); });

  /* ---------- menu ---------- */
  var menu = $(".menu"), nav = $(".nav");
  if (menu && nav) {
    menu.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      menu.setAttribute("aria-expanded", open);
      menu.textContent = open ? "Close" : "Menu";
    });
    doc.addEventListener("keydown", function (e) { if (e.key === "Escape" && nav.classList.contains("open")) { menu.click(); menu.focus(); } });
  }

  /* ---------- section index ---------- */
  var links = $$(".toc a");
  if (links.length && "IntersectionObserver" in window) {
    var byId = {};
    links.forEach(function (a) { byId[a.hash.slice(1)] = a; });
    var seen = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) links.forEach(function (a) { a.classList.toggle("on", a === byId[e.target.id]); }); });
    }, { rootMargin: "-18% 0px -70% 0px" });
    $$(".doc section[id]").forEach(function (s) { seen.observe(s); });
  }

  /* ---------- hero loop ---------- */
  var hv = $(".hero-vid");
  if (hv && calm) { hv.removeAttribute("autoplay"); hv.pause(); }

  /* ---------- tooltip ---------- */
  var tip = el("div", "tip"); tip.setAttribute("role", "status"); doc.body.appendChild(tip);
  function showTip(x, y, head, body) {
    tip.textContent = ""; var b = el("b", "", head); tip.appendChild(b);
    if (body) { tip.appendChild(el("br")); tip.appendChild(doc.createTextNode(body)); }
    tip.style.opacity = 1;
    var r = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(x + 14, window.innerWidth - r.width - 8)) + "px";
    tip.style.top = (y + 18 + r.height > window.innerHeight ? y - r.height - 12 : y + 18) + "px";
  }
  function hideTip() { tip.style.opacity = 0; }

  /* ---------- what the real arm drew ---------- */
  var T = $("[data-trace]");
  if (T && D.trace) {
    var names = ["MPC", "PID+g", "PPO"], full = { "MPC": "MPC", "PID+g": "PID + gravity", "PPO": "PPO" }, fam = { "MPC": "model", "PID+g": "model", "PPO": "learned" };
    var grid = $(".trace-grid", T), range = $("input", T), out = $("output", T), play = $(".trace-play", T), cells = [];
    names.forEach(function (n) {
      var d = D.trace[n], c = el("div", "trace-cell"), h = el("h3");
      h.appendChild(el("span", "key " + fam[n])); h.appendChild(doc.createTextNode(full[n])); c.appendChild(h);
      var s = svg("svg", { viewBox: "-212 -142 424 284", role: "img", "aria-label": full[n] + ": tool path against the target figure-8, RMS error " + d.rmse.toFixed(2) + " mm" });
      // seen from in front of the arm: world x runs right to left
      var ref = d.rx.map(function (x, i) { return (i ? "L" : "M") + (-x).toFixed(1) + " " + (-d.rz[i]).toFixed(1); }).join("");
      svg("path", { d: ref, "class": "t-ref" }, s);
      var act = svg("path", { "class": "t-act", stroke: FAMILY[fam[n]] }, s);
      var dot = svg("circle", { r: 6.5, "class": "t-dot", fill: FAMILY[fam[n]] }, s);
      c.appendChild(s);
      var rd = el("div", "trace-read"), b = el("b", "", d.rmse.toFixed(2) + " mm"), sp = el("span", "", "RMS error, peak " + d.peak.toFixed(1) + " mm");
      rd.appendChild(b); rd.appendChild(sp); c.appendChild(rd); grid.appendChild(c);
      cells.push({ d: d, act: act, dot: dot });
    });
    var mag = 1, k = 0, n = D.trace.MPC.t.length, playing = false, last = 0;
    function pt(d, i) { return [-(d.rx[i] + mag * d.ex[i]), -(d.rz[i] + mag * d.ez[i])]; }
    function draw() {
      cells.forEach(function (c) {
        var s = ""; for (var i = 0; i < n; i++) { var p = pt(c.d, i); s += (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }
        c.act.setAttribute("d", s);
      });
      move(); out.textContent = (mag < 10 ? mag.toFixed(mag % 1 ? 1 : 0) : Math.round(mag)) + "×"; 
    }
    function move() { cells.forEach(function (c) { var p = pt(c.d, Math.floor(k) % n); c.dot.setAttribute("cx", p[0]); c.dot.setAttribute("cy", p[1]); }); }
    function tick(ts) {
      if (!playing) return;
      if (last) { k = (k + (ts - last) / 1000 * 4 / 0.08) % n; move(); }   // 4x real time, samples every 0.08 s
      last = ts; requestAnimationFrame(tick);
    }
    function setPlay(on) { playing = on; last = 0; play.textContent = on ? "Pause" : "Play"; if (on) requestAnimationFrame(tick); }
    play.addEventListener("click", function () { setPlay(!playing); });
    var touched = false;
    range.addEventListener("input", function () { touched = true; mag = +range.value; draw(); });
    draw();
    function reveal() {           // start at true scale, then open the error up to 20x once
      if (calm) { mag = 20; range.value = 20; draw(); return; }
      setPlay(true);
      var t0 = 0;
      setTimeout(function () {
        requestAnimationFrame(function step(ts) {
          if (touched) return;
          t0 = t0 || ts; var u = Math.min(1, (ts - t0) / 1800), e = 1 - Math.pow(1 - u, 3);
          mag = 1 + 19 * e; range.value = mag; draw();
          if (u < 1) requestAnimationFrame(step); else { mag = 20; range.value = 20; draw(); }
        });
      }, 900);
    }
    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { io.disconnect(); reveal(); } }, { threshold: 0.35 });
      io.observe(T);
    } else reveal();
  }

  /* ---------- benchmark dot plot ---------- */
  var B = $("[data-bench]");
  if (B && D.bench) {
    var plot = $(".dots", B), LO = Math.log10(0.08), HI = Math.log10(60), FAIL_X = 100;
    var rowsEl = {}, title = $("[data-bench-title]", B);
    var g = el("div", "dots-grid"); plot.appendChild(g);
    function X(v) { return (Math.log10(v) - LO) / (HI - LO) * 84; }         // per cent of the track; failures sit at the right edge
    [0.1, 0.3, 1, 3, 10, 30].forEach(function (v) { var i = el("i"), e = el("em", "", v + " mm"); i.style.left = e.style.left = X(v) + "%"; g.appendChild(i); g.appendChild(e); });
    D.bench.controllers.forEach(function (c) {
      var r = el("div", "dots-row"), nm = el("div", "dots-name"), tr = el("div", "dots-track");
      nm.appendChild(el("span", "key " + c.family)); nm.appendChild(doc.createTextNode(c.label));
      var m = el("span", "dots-mark"), v = el("span", "dots-val"); m.style.background = FAMILY[c.family];
      tr.appendChild(m); tr.appendChild(v); r.appendChild(nm); r.appendChild(tr); plot.appendChild(r);
      rowsEl[c.id] = { r: r, m: m, v: v, c: c };
      r.addEventListener("pointermove", function (e) { showTip(e.clientX, e.clientY, c.label + ": " + v.textContent, c.note); });
      r.addEventListener("pointerleave", hideTip);
    });
    function val(name) { return $("input[name=" + name + "]:checked", B).value; }
    function render() {
      var key = val("task") + "|" + val("load"), si = +val("speed"), set = D.bench.values[key];
      var H = window.matchMedia("(max-width: 860px)").matches ? 46 : 38;
      var list = D.bench.controllers.map(function (c) { return { id: c.id, v: set[c.id] ? set[c.id][si] : null }; });
      list.sort(function (a, b) { return (a.v == null ? 1e6 : a.v) - (b.v == null ? 1e6 : b.v); });
      plot.style.height = list.length * H + 34 + "px";
      list.forEach(function (o, i) {
        var R = rowsEl[o.id], bad = o.v == null, x = bad ? 90 : X(o.v);
        R.i = i; R.r.style.transform = "translateY(" + i * H + "px)"; R.r.classList.toggle("fail", bad);
        R.m.style.left = R.v.style.left = x + "%"; R.v.textContent = bad ? "Failed" : o.v.toFixed(2);
      });
      if (title) title.textContent = (val("task") === "figure8" ? "Figure-8" : "Near-singular wrist sweep") + " at " + ["0.25", "0.5", "0.75", "1"][si] + "× speed, " + (val("load") === "held" ? "held-out robots" : "2 kg of unexpected payload");
    }
    B.addEventListener("change", render); window.addEventListener("resize", render); render();
    enter(plot, function () {          // the dots run out from zero, best controller first
      function lag(on) { for (var id in rowsEl) { var R = rowsEl[id]; R.m.style.transitionDelay = R.v.style.transitionDelay = on ? R.i * 55 + "ms" : ""; } }
      lag(true); setTimeout(lag, 1400, false);
    });
  }

  /* ---------- small line plots (step tests, aborted runs) ---------- */
  function linePlot(box, o) {
    var W = o.w || 340, H = o.h || 210, L = 46, R = o.right || 12, Tp = 12, Bt = 34, s = svg("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": o.label }, box);
    function px(x) { return L + (x - o.x[0]) / (o.x[1] - o.x[0]) * (W - L - R); }
    function py(y) { return H - Bt - (y - o.y[0]) / (o.y[1] - o.y[0]) * (H - Tp - Bt); }
    o.yt.forEach(function (v) { svg("line", { x1: L, x2: W - R, y1: py(v), y2: py(v), "class": v === 0 ? "ax" : "gr" }, s); var t = svg("text", { x: L - 8, y: py(v) + 4, "text-anchor": "end" }, s); t.textContent = v; });
    o.xt.forEach(function (v) { var t = svg("text", { x: px(v), y: H - Bt + 18, "text-anchor": "middle" }, s); t.textContent = v + (v === o.xt[o.xt.length - 1] ? " s" : ""); });
    var lines = svg("g", { "class": "sweep" }, s);
    o.lines.forEach(function (l) {
      var d = ""; l.x.forEach(function (x, i) { d += (i ? (l.step ? "H" + px(x).toFixed(1) + "V" : "L" + px(x).toFixed(1) + " ") : "M" + px(x).toFixed(1) + " ") + py(l.y[i]).toFixed(1); });
      svg("path", { d: d, fill: "none", stroke: l.color, "stroke-width": l.w || 2, "stroke-linejoin": "round" }, lines);
      if (l.end) {
        var i = l.x.length - 1; svg("circle", { cx: px(l.x[i]), cy: py(l.y[i]), r: 4.5, fill: l.color, stroke: "#fff", "stroke-width": 2 }, lines);
        var t = svg("text", { x: px(l.x[i]) + 9, y: py(l.y[i]) + 4 + (l.dy || 0) }, lines); t.textContent = l.end;
      }
    });
    if (o.guard) { svg("line", { x1: L, x2: W - R, y1: py(o.guard.y), y2: py(o.guard.y), stroke: "var(--ink)", "stroke-width": 1.5 }, s); var t = svg("text", { x: W - R, y: py(o.guard.y) - 7, "text-anchor": "end", style: "fill:var(--ink);font-weight:600" }, s); t.textContent = o.guard.text; }
    var hair = svg("line", { y1: Tp, y2: H - Bt, stroke: "var(--ink-3)", "stroke-width": 1, opacity: 0 }, s);
    s.addEventListener("pointermove", function (e) {
      var r = s.getBoundingClientRect(), x = o.x[0] + ((e.clientX - r.left) / r.width * W - L) / (W - L - R) * (o.x[1] - o.x[0]);
      if (x < o.x[0] || x > o.x[1]) { hair.setAttribute("opacity", 0); hideTip(); return; }
      hair.setAttribute("x1", px(x)); hair.setAttribute("x2", px(x)); hair.setAttribute("opacity", 1);
      showTip(e.clientX, e.clientY, x.toFixed(2) + " s", o.lines.map(function (l) {
        if (x > l.x[l.x.length - 1]) return null; var j = 0; while (j < l.x.length - 1 && l.x[j + 1] <= x) j++; return l.name + " " + l.y[j].toFixed(3) + " " + o.unit;
      }).filter(Boolean).join(", "));
    });
    s.addEventListener("pointerleave", function () { hair.setAttribute("opacity", 0); hideTip(); });
    enter(s, function () { sweep(lines, o.ms || 1600, "linear"); });         // drawn in time, left to right
  }
  var S = $("[data-steps]");
  if (S && D.steps) D.steps.forEach(function (q) {
    var c = el("div", "plot"); c.appendChild(el("h4", "", "Slider at " + Math.round(q.slider * 100) + " %")); S.appendChild(c);
    linePlot(c, { label: "Commanded and measured base-joint speed with the slider at " + Math.round(q.slider * 100) + " per cent", x: [0, 4], y: [-0.12, 0.12], xt: [0, 1, 2, 3, 4], yt: [-0.1, 0, 0.1], unit: "rad/s",
      lines: [{ name: "commanded", x: q.t, y: q.cmd, color: "#a3aab7", w: 2, step: true }, { name: "measured", x: q.t, y: q.qd, color: "var(--model)", w: 2 }] });
  });
  var A = $("[data-aborts]");
  if (A && D.aborts) linePlot(A, { ms: 3000, w: 900, h: 300, right: 66, label: "Largest joint error over time for three runs on December 3, each stopped by the 0.15 rad guard", x: [0, 10], y: [0, 0.17], xt: [0, 2, 4, 6, 8, 10], yt: [0, 0.05, 0.1, 0.15], unit: "rad", guard: { y: 0.15, text: "" },
    lines: D.aborts.map(function (q, i) { return { name: "run " + (i + 1), x: q.t, y: q.e, color: "var(--model)", w: 2, end: "Run " + (i + 1), dy: 16 }; }) });

  /* ---------- one run, message by message ----------
     Each phase is a script in seconds on screen: messages that travel along an edge, boxes that light up, and a strip with the real time scale.
     Everything is drawn from (phase, controller, time), so pausing and switching always show a consistent picture. */
  var Q = $("[data-comm]");
  if (Q && D.comm) (function () {
    var SLOW = 0.45;                                                     // Track: seconds on screen per millisecond
    var NAME = { MPC: ["MPC", "MPC"], PID: ["PID + gravity", "PID + g"], PPO: ["PPO", "PPO"] };
    var SEEN = ["js1", "jsb", "js2", "read", "bot"], ZERO = ["cmd", "fvc", "out"];
    var USES = {
      move: SEEN.concat("run", "act", "jtc", "drv"), "switch": SEEN.concat("run", "srv", "cm", "cm1", "cm2", "jtc", "fvc"),
      track: SEEN.concat(ZERO, "in1", "ctrl", "in2", "safe", "run"), stop: SEEN.concat(ZERO, "in1", "ctrl", "in2", "safe", "run", "zero", "srv", "cm", "cm1", "cm2", "jtc"), stall: SEEN.concat(ZERO, "in1", "ctrl", "in2", "safe", "wdog", "wd")
    };
    var maps = $$(".comm-map", Q), btn = $(".trace-play", Q), box = $(".comm-strip", Q), body = $(".comm-vals tbody", Q);
    var phase = "track", who = "MPC", t = 0, lap = 0, on = false, tour = true, last = 0, near = false, script, map, P, E, pool, layer, strip = {}, shown = [];

    /* the table of values */
    var rows = [0, 1, 2].map(function () { var r = el("tr"), h = el("th"); h.scope = "row"; r.appendChild(h); for (var i = 0; i < 6; i++) r.appendChild(el("td")); body.appendChild(r); return r; });
    function label(i, long, short) { var h = rows[i].firstChild; h.textContent = ""; h.appendChild(el("span", "lg", long)); h.appendChild(el("span", "sh", short)); }
    function put(i, key, v) {
      if (shown[i] === key) return; var fresh = shown[i] !== undefined && on && !calm; shown[i] = key;
      $$("td", rows[i]).forEach(function (c, j) {
        c.textContent = v ? (Math.abs(v[j]) < 0.0005 ? "0.000" : v[j].toFixed(3).replace("-", "−")) : "–";
        if (fresh && v && c.animate) c.animate([{ backgroundColor: i ? "var(--w)" : "#e3e7ee" }, { backgroundColor: "transparent" }], { duration: 700 });
      });
    }

    /* ---------- the scripts ---------- */
    function write() {
      var d = D.comm[who], S = { len: 8, msg: [], lit: [], jtc: function () { return false; }, fvc: function () { return true; }, bars: [] };
      function go(e, a, b, k, back) { S.msg.push({ e: e, a: a, b: b, k: k, back: back }); }
      function lit(p, a, b) { S.lit.push([p, a, b]); }
      function readings(step, len) { for (var T = 0; T < len + 0.9; T += step) { go("js1", T - 0.9, T - 0.62, "r"); go("js2", T - 0.55, T, "r"); if (step > 0.5) lit("read", T, T + 0.25); } }
      function sample(n) { return { read: d.read[(n + 8) % 8], asked: d.asked[(n + 8) % 8], sent: d.sent[(n + 8) % 8] }; }
      if (phase === "move") {
        S.len = 7.4; S.range = [-0.45, 3.45]; S.ticks = [0, 1, 2, 3]; S.unit = " s"; S.at = function (s) { return (s - 1.5) / 3.6 * 3; };
        S.jtc = function () { return true; }; S.fvc = function () { return false; }; readings(0.35, S.len);
        lit("run", 0.1, 0.7); go("act", 0.4, 1.5, "q"); lit("jtc", 1.5, 5.1); for (var u = 1.7; u < 5; u += 0.35) go("drv", u, u + 0.28, "g"); go("act", 5.2, 6.3, "q", true); lit("run", 6.3, 7);
        S.swing = function (s) { var x = Math.max(0, Math.min(1, (s - 1.7) / 3.4)); return 1 - x * x * (3 - 2 * x); };
        S.bars = [[0, -0.45, 3.45, "flat", "500 readings a second"], [2, 0, null, "q", "Goal"], [2, 3, null, "q", "Done"], [3, 0, 3, "ink", "Trajectory controller moves the arm"]];
        S.vals = function () { return ["goal", d.goal, "", null, "", null]; };
      } else if (phase === "switch") {
        S.len = 5.6; S.range = [0, 4.6]; S.ticks = []; S.unit = ""; S.at = function (s) { return s; };
        S.jtc = function (s) { return s < 2.3; }; S.fvc = function (s) { return s >= 2.3; }; readings(0.35, S.len);
        lit("run", 0.1, 0.7); go("srv", 0.4, 1.5, "q"); lit("cm", 1.5, 2.7); go("cm1", 1.8, 2.3, "q"); go("cm2", 1.8, 2.3, "q"); lit("jtc", 2.3, 2.7); lit("fvc", 2.3, 2.9); go("srv", 2.8, 3.9, "q", true); lit("run", 3.9, 4.6);
        S.bars = [[0, 0, 4.6, "flat", "500 readings a second"], [2, 0.4, null, "q", "Request"], [2, 3.9, null, "q", "Done"], [3, 0, 2.28, "ink", "Trajectory controller"], [3, 2.32, 4.6, "fam", "Velocity controller"]];
        S.vals = function () { return ["first", d.first, "", null, "", null]; };
      } else if (phase === "track") {
        S.len = 20 * SLOW; S.range = [0, 20]; S.ticks = [0, 5, 10, 15, 20]; S.unit = " ms"; S.at = function (s) { return s / SLOW; }; readings(2 * SLOW, S.len);
        for (var j = 0; j <= 10; j++) { go("out", (2 * j + 1) * SLOW, (2 * j + 1) * SLOW + 0.28, "c"); S.bars.push([0, 2 * j, null, "r"]); }
        var n0 = 2 * lap, steps = [0, 1].map(function (k) {
          var ms = d.ms[(n0 + k) % 8], s = 10 * k * SLOW, c = ms * SLOW;
          if (ms) { go("in1", s - 0.1, s + 0.12, "r"); lit("ctrl", s, s + Math.max(c, 0.22)); go("in2", s + c, s + c + 0.2, "c"); S.bars.push([1, 10 * k, 10 * k + ms, "fam", ms.toFixed(1) + " ms", true]); }
          else S.bars.push([1, 10 * k, null, "note", "Holds its last answer", "Holds"]);
          lit("safe", s + c + 0.1, s + c + 0.45); go("cmd", s + c + 0.25, s + c + 1.05, "c"); lit("fvc", s + c + 1.05, s + c + 1.35);
          S.bars.push([2, 10 * k + ms, null, "c"], [3, 10 * k + ms + 0.06, 10 * (k + 1) + (k ? 10 : d.ms[(n0 + 1) % 8]) - 0.06, k ? "fam" : "fam2", "Command " + (k + 1)]);
          return [s, s + c, s + c + 0.25];
        });
        S.bars.push([3, 0, d.ms[n0 % 8] - 0.06, "fam", ""]);
        S.vals = function (s) { var r = []; ["read", "asked", "sent"].forEach(function (q, i) { var n = n0 - 1 + (s >= steps[0][i]) + (s >= steps[1][i]); r.push(q + n % 8 + (n < 0), sample(n)[q]); }); return r; };
      } else {
        var stop = phase === "stop", K = stop ? 0.05 : 0.09, x0 = stop ? -22 : -14, x1 = stop ? 104 : 78, at = function (x) { return (x - x0) * K; }, c = Math.max.apply(null, d.ms), cut = stop ? 0 : 50, x;
        S.range = [x0, x1]; S.ticks = stop ? [0, 40, 80] : [0, 25, 50, 75]; S.unit = " ms"; S.at = function (s) { return x0 + s / K; }; S.len = stop ? 10 : 9.8;
        readings(2 * K, S.len); for (x = x0 + (x0 % 2 ? 1 : 0); x <= x1; x += 2) S.bars.push([0, x, null, "r"]);
        var off = at(cut) + 0.7; for (var v = 0; v < (stop ? 7.2 : S.len); v += 0.2) go("out", v, v + 0.28, v >= off ? "z" : "c");
        [-20, -10, 0].forEach(function (x) { if (x < x0 || (stop && x === 0)) return; go("cmd", at(x), at(x) + 0.7, "c"); lit("ctrl", at(x - c), at(x)); lit("safe", at(x), at(x) + 0.3); S.bars.push([1, Math.max(x0, x - c), x, "fam", ""], [2, x, null, "c"]); });
        S.bars.push([3, x0, cut - 0.3, "fam", stop ? "Last command" : "Last command, still applied"], [3, cut + 0.3, x1, "zero", "Zero speed"]);
        if (stop) {
          [0, 20, 40, 60, 80].forEach(function (x) { go("zero", at(x) - 0.25, at(x) + 0.7, "z"); lit("run", at(x) - 0.25, at(x) + 0.15); S.bars.push([2, x, null, "z"]); });
          lit("run", 6.1, 6.7); go("srv", 6.3, 7.1, "q"); lit("cm", 7.1, 7.9); go("cm1", 7.2, 7.5, "q"); go("cm2", 7.2, 7.5, "q"); lit("jtc", 7.5, 8.1); go("srv", 7.9, 8.7, "q", true); lit("run", 8.7, 9.3);
          S.jtc = function (s) { return s >= 7.5; }; S.fvc = function (s) { return s < 7.5; };
        } else {
          S.stuck = at(10 - c); S.bars.push([1, 10 - c, x1, "stuck", "No answer"], [2, 50, null, "z", "Zeros from the watchdog", "Zeros"]); lit("wdog", at(49), S.len); go("wd", at(50), at(50) + 0.7, "z");
        }
        S.vals = function (s) { var y = sample(3), z = s >= at(cut); return ["read3", y.read, z && stop ? "" : "asked3", z && stop ? null : y.asked, z ? "zero" : "sent3", z ? [0, 0, 0, 0, 0, 0] : y.sent]; };
      }
      script = S; shown.length = 3;
      label(0, phase === "move" ? "Goal, rad" : "Joint reading, rad", phase === "move" ? "Goal" : "Read"); label(1, "Controller asks for, rad/s", "Asked"); label(2, "Node sends, rad/s", "Sent");
    }

    /* ---------- the strip: what happens when ---------- */
    function drawStrip() {
      var W = Math.max(230, box.clientWidth), small = W < 560, L = small ? 78 : 128, R = 10, H = 30, S = script, r0 = S.range[0], r1 = S.range[1], top = 6, bot = top + 4 * H;
      function X(x) { return L + (Math.max(r0, Math.min(r1, x)) - r0) / (r1 - r0) * (W - L - R); }
      box.textContent = ""; var s = svg("svg", { viewBox: "0 0 " + W + " " + (bot + 24), "aria-hidden": "true" }, box);
      (small ? ["Readings", "Controller", "Messages", "Arm follows"] : ["Readings in", "Controller", "Messages out", "Arm follows"]).forEach(function (n, i) {
        var y = top + i * H + H / 2; svg("text", { x: 0, y: y + 4 }, s).textContent = n; svg("line", { x1: L, x2: W - R, y1: y, y2: y, "class": "gr" }, s);
      });
      S.ticks.forEach(function (v, i) {
        var end = i === S.ticks.length - 1, x = svg("text", { x: X(v), y: bot + 17, "text-anchor": "middle", "class": "ax" }, s); x.textContent = v + (end ? S.unit : ""); svg("line", { x1: X(v), x2: X(v), y1: top, y2: bot, "class": "gr" }, s);
        if (X(v) + x.getComputedTextLength() / 2 > W) { x.setAttribute("x", W); x.setAttribute("text-anchor", "end"); }
      });
      if (!S.ticks.length) svg("text", { x: L, y: bot + 17, "class": "ax" }, s).textContent = "Order only, not to scale";
      S.bars.forEach(function (b) {
        var y = top + b[0] * H + H / 2, x = X(b[1]), k = b[3], w, tx;
        if (b[2] != null) {
          w = Math.max(1.5, X(b[2]) - x); svg("rect", { x: x, y: y - 9, width: w, height: 18, rx: Math.min(3, w / 3), "class": "b-" + k }, s);
          if (b[4]) { tx = svg("text", b[5] ? { x: x + w + 6, y: y + 4 } : { x: x + 8, y: y + 4, "class": "in-" + k }, s); tx.textContent = b[4]; if (!b[5] && tx.getComputedTextLength() > w - 12) tx.textContent = phase === "move" || phase === "switch" ? (w > 80 ? b[4].split(" ")[0] : "") : w > 100 ? "Last command" : ""; }
        } else {
          if (k !== "note") mark(svg("path", {}, s), k, k === "r" ? (W / (r1 - r0) > 14 ? 4 : small ? 1.4 : 2.4) : 5.5).setAttribute("transform", "translate(" + x + " " + y + ")");
          if (b[4]) { tx = svg("text", { x: x + (k === "note" ? 0 : 11), y: y + 4 }, s); tx.textContent = b[4]; if (x + 11 + tx.getComputedTextLength() > W) { if (b[5]) tx.textContent = b[5]; else { tx.setAttribute("x", x - 10); tx.setAttribute("text-anchor", "end"); } } }
        }
      });
      strip.X = X; strip.end = W - R + 6;
      strip.veil = svg("rect", { y: top, height: bot - top, "class": "veil" }, s); strip.hair = svg("line", { y1: top - 4, y2: bot + 3, "class": "hair" }, s);
    }
    function mark(n, k, r) {
      if (n.kind === k + r) return n; n.kind = k + r;
      n.setAttribute("class", "mk mk-" + k);
      n.setAttribute("d", k === "q" ? "M" + -r + " " + -r + "h" + 2 * r + "v" + 2 * r + "h" + -2 * r + "Z" : "M" + -r + " 0a" + r + " " + r + " 0 1 0 " + 2 * r + " 0a" + r + " " + r + " 0 1 0 " + -2 * r + " 0"); return n;
    }

    /* ---------- one frame ---------- */
    function choose() {                                                  // the wide or the stacked drawing, whichever is on show
      var m = maps.filter(function (x) { return x.getBoundingClientRect().width > 0; })[0] || maps[0]; if (m === map) return;
      map = m; P = {}; E = {}; pool = []; layer = $(".dots-layer", m); layer.textContent = "";
      $$("[data-p]", m).forEach(function (n) { P[n.getAttribute("data-p")] = n; });
      $$("[data-e]", m).forEach(function (n) { var id = n.getAttribute("data-e"), go = $("[data-go=" + id + "]", m) || n; E[id] = { n: n, go: go, len: go.getTotalLength() }; });
    }
    function dress() {                                                   // what changes with the phase, not with time
      var uses = USES[phase], i = { move: 0, "switch": 1, track: 2, stop: 3, stall: 2 }[phase];
      Q.setAttribute("data-fam", who === "PPO" ? "learned" : "model");
      for (var p in P) P[p].classList.toggle("off", uses.indexOf(p) < 0);
      for (var e in E) E[e].n.classList.toggle("off", uses.indexOf(e) < 0);
      $$("[data-l]", map).forEach(function (n) { n.classList.toggle("off", uses.indexOf(n.getAttribute("data-l")) < 0); });
      $$("[data-step]", map).forEach(function (n) { n.classList.toggle("now", +n.getAttribute("data-step") === i); });
      $("[data-name]", map).textContent = NAME[who][map.classList.contains("t") ? 1 : 0];
      $$(".comm-say li", Q).forEach(function (n) { n.classList.toggle("on", n.getAttribute("data-ph") === phase); });
      $$("[data-who]", Q).forEach(function (n) { n.classList.toggle("on", n.getAttribute("data-who") === who); });
      $$("input[name=ph]", Q).forEach(function (n) { n.checked = n.value === phase; });
    }
    function swap(id, isOn) { var g = $("[data-s=" + id + "]", map); if (g && g.classList.contains("on") !== isOn) { g.classList.toggle("on", isOn); $("text", g).textContent = isOn ? "on" : "off"; } }
    var sub0 = maps.map(function (m) { return $("[data-sub]", m).textContent; });
    function frame(still) {
      var S = script, used = 0, hot = {};
      S.msg.forEach(function (m) {
        var e = E[m.e]; if (!e || t < m.a || t >= m.b) return;
        var u = (t - m.a) / (m.b - m.a); u = m.k === "q" ? u * u * (3 - 2 * u) : u; var p = e.go.getPointAtLength(e.len * (m.back ? 1 - u : u)), n = pool[used] || (pool[used] = svg("path", {}, layer)); used++;
        mark(n, m.k, m.e === "js1" || m.e === "out" || m.e === "drv" || m.e === "in1" || m.e === "in2" ? 3.6 : m.k === "r" && phase !== "track" ? 3.6 : 5.5); n.setAttribute("transform", "translate(" + p.x.toFixed(1) + " " + p.y.toFixed(1) + ")"); n.style.display = "";
      });
      for (var i = used; i < pool.length; i++) pool[i].style.display = "none";
      S.lit.forEach(function (l) { if (t >= l[1] && t < l[2]) hot[l[0]] = 1; });
      for (var p in P) P[p].classList.toggle("lit", !!hot[p] && !still);
      var stuck = S.stuck != null && (t >= S.stuck || still); P.ctrl.classList.toggle("stuck", stuck); var sub = $("[data-sub]", map), say = stuck ? "No answer" : sub0[maps.indexOf(map)]; if (sub.textContent !== say) sub.textContent = say;
      swap("jtc", S.jtc(still ? 1e3 : t)); swap("fvc", S.fvc(still ? 1e3 : t));
      var a = S.swing && !still ? S.swing(t) : 0; $("[data-arm='1']", map).setAttribute("transform", "rotate(" + -22 * a + " 0 -14)"); $("[data-arm='2']", map).setAttribute("transform", "rotate(" + 58 * a + " 0 -92)");
      var h = strip.X(S.at(t)); strip.veil.setAttribute("x", h); strip.veil.setAttribute("width", still ? 0 : Math.max(0, strip.end - h)); strip.hair.setAttribute("x1", h); strip.hair.setAttribute("x2", h); strip.hair.style.display = still ? "none" : "";
      var v = S.vals(still ? 1e3 : t); put(0, phase + who + v[0], v[1]); put(1, phase + who + v[2], v[3]); put(2, phase + who + v[4], v[5]);
    }
    var idle = calm;                                                     // less motion asked for: a still picture until Play is pressed
    function stage(ph) { phase = ph || phase; t = 0; lap = 0; write(); choose(); dress(); drawStrip(); frame(idle); }
    function tickComm(ts) {
      if (!on || !near) { last = 0; return; }
      if (last) t += Math.min(0.1, (ts - last) / 1000); last = ts;
      if (t >= script.len) {
        if (tour && phase === "move") stage("switch"); else if (tour && phase === "switch") stage("track");
        else { t = phase === "track" ? t - script.len : 0; lap = (lap + 1) % 4; if (phase === "track") { write(); drawStrip(); } }
      }
      frame(); requestAnimationFrame(tickComm);
    }
    function run(yes) { var was = on && near; on = yes; btn.textContent = on ? "Pause" : "Play"; if (on) idle = false; if (on && near && !was) { last = 0; requestAnimationFrame(tickComm); } }
    btn.addEventListener("click", function () { run(!on); });
    Q.addEventListener("change", function (e) {
      tour = false; if (e.target.name === "who") { who = e.target.value; stage(phase === "track" || phase === "stall" || phase === "stop" ? phase : "track"); } else stage(e.target.value);
      if (!calm) run(true);
    });
    var wide = box.clientWidth; function refit() { if (box.clientWidth === wide) return; wide = box.clientWidth; choose(); dress(); drawStrip(); frame(idle); }
    if ("ResizeObserver" in window) new ResizeObserver(refit).observe(box); else window.addEventListener("resize", refit);
    if (calm) { stage("track"); run(false); near = true; return; }
    stage("move"); run(true);
    if (!("IntersectionObserver" in window)) { near = true; requestAnimationFrame(tickComm); return; }
    new IntersectionObserver(function (es) { var was = near; near = es[es.length - 1].isIntersecting; if (near && !was && on) { last = 0; requestAnimationFrame(tickComm); } }, { threshold: 0.12 }).observe($(".comm-fig", Q));
  })();
})();
