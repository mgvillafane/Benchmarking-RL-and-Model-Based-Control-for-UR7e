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
})();
