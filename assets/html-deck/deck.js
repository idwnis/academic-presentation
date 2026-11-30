/* academic-presentation · slide engine
   A carousel that follows the document direction (<html dir="rtl|ltr">):
   1:1 drag, momentum projection, rubber-banding at the ends, and
   interruptible spring transitions (CSS transitions re-target from the live value).
   Labels come from <html data-label-slide="…" data-label-hint="…">, digits from <html lang>. */
(function () {
  "use strict";

  var W = 1600, H = 900, GAP = 120;
  var root = document.documentElement;
  var rtl = (root.getAttribute("dir") || "ltr").toLowerCase() === "rtl";
  var lang = root.getAttribute("lang") || "en";
  var nf;
  try { nf = new Intl.NumberFormat(lang, { useGrouping: false }); } catch (e) { nf = new Intl.NumberFormat("en", { useGrouping: false }); }
  var num = function (n) { return nf.format(n); };
  var pad = function (n) { return n < 10 ? num(0) + num(n) : num(n); };
  var L = {
    slide: root.dataset.labelSlide || "Slide",
    backup: root.dataset.labelBackup || "Backup",
    backupShort: root.dataset.labelBackupShort || "B",
  };

  var stage = document.getElementById("stage");
  var deck = document.getElementById("deck");
  var slides = Array.prototype.slice.call(deck.querySelectorAll(".slide"));
  var total = slides.length;
  // backup slides ("backup": true, after the closing) are numbered B1, B2… and stay out of the talk's count
  var isBackup = function (i) { return slides[i] && slides[i].classList.contains("backup"); };
  var mainTotal = slides.filter(function (s) { return !s.classList.contains("backup"); }).length || total;
  var lastMain = (function () { for (var k = total - 1; k >= 0; k--) if (!isBackup(k)) return k; return total - 1; })();
  function label(i) {                 // "05 / 15" for the talk, "B1" (پ۱) for a backup slide
    if (isBackup(i)) {
      var b = 0;
      for (var k = 0; k <= i; k++) if (isBackup(k)) b++;
      return L.backupShort + num(b);
    }
    var m = 0;
    for (var j = 0; j <= i; j++) if (!isBackup(j)) m++;
    return pad(m) + " / " + pad(mainTotal);
  }
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // localized digits for anything marked .num (page numbers, step numbers, figures)
  Array.prototype.forEach.call(document.querySelectorAll(".num"), function (el) {
    el.textContent = el.textContent.replace(/\d+/g, function (d) { return num(+d); });
  });

  slides.forEach(function (s, i) {
    if (!s.classList.contains("bare")) {
      var n = document.createElement("span");
      n.className = "pageno";
      n.textContent = label(i);
      s.appendChild(n);
    }
  });

  var EMBED = /[?&]embed\b/.test(location.search);
  if (/[?&]presenter\b/.test(location.search)) { presenter(); return; }

  // ---------- print mode: every slide flat, one per page (index.html?print, ?print&framed) ----------
  if (/[?&]print\b/.test(location.search)) {
    document.body.classList.add("print-mode");
    slides.forEach(function (s) { s.classList.add("in", "shown"); });
    Array.prototype.forEach.call(document.querySelectorAll(".rv"), function (el) { el.classList.add("on"); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-count]"), function (el) { el.textContent = num(+el.dataset.count); });
    if (/[?&]framed\b/.test(location.search)) {
      document.body.classList.add("framed");
      slides.forEach(function (s) {
        var page = document.createElement("div");
        page.className = "page";
        s.parentNode.insertBefore(page, s);
        page.appendChild(s);
      });
      var st = document.createElement("style");
      st.textContent = "@page { size: 1760px 1000px; margin: 0; }";
      document.head.appendChild(st);
    }
    if (/[?&]qa\b/.test(location.search)) runQA();
    return;
  }

  // ---------- QA (index.html?print&qa): measure every slide, write JSON for scripts/check.py ----------
  function runQA() {
    var META = ".kicker, .cite, .pageno, .facts dt, .toc span, .dg-tick, .gloss span, small, figcaption, .inst span, time, th, .dg-yaxis, .dg-xaxis, .refs li, .steps p, .card p, .dg span, .dg-note, .dg-gp, .dg-gunit, .dg-gleg li";

    function rgb(c) {   // rgb()/rgba() in 0–255, color(srgb …) in 0–1
      var m = (c.match(/[\d.]+/g) || []).map(Number);
      if (/^color\(/.test(c)) { m = m.map(function (v, i) { return i < 3 ? v * 255 : v; }); }
      return m.length ? m : [0, 0, 0, 1];
    }
    function lumi(c) { return c.slice(0, 3).map(function (v) { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); })
      .reduce(function (a, v, i) { return a + v * [.2126, .7152, .0722][i]; }, 0); }
    function bgOf(el) {
      // translucent layers (a credit chip over a photo) are composited onto the next solid background
      var layers = [];
      function flat(base) {
        return layers.reduceRight(function (acc, l) {
          return [0, 1, 2].map(function (k) { return l[k] * l[3] + acc[k] * (1 - l[3]); });
        }, base.slice(0, 3));
      }
      for (var e = el; e && e !== document.documentElement; e = e.parentElement) {
        var cs = getComputedStyle(e), c = rgb(cs.backgroundColor);
        if (cs.backgroundImage && cs.backgroundImage !== "none" && !e.classList.contains("mark")) return null;
        if (c.length < 4 || c[3] > .9) return flat(c);
        if (c[3] > .05) layers.push(c);
      }
      return flat([255, 255, 255]);
    }
    function run() {
      var out = [];
      slides.forEach(function (s, i) {
        var sr = s.getBoundingClientRect(), issues = [], seen = new Set(), words = 0;
        s.querySelectorAll("*").forEach(function (el) {
          if (el.closest("aside.notes, svg") && el.tagName.toLowerCase() !== "svg") return;
          var r = el.getBoundingClientRect();
          if (!r.width || !r.height) return;
          if (r.right > sr.right + 2 || r.left < sr.left - 2 || r.bottom > sr.bottom + 2 || r.top < sr.top - 2) {
            if (!seen.has("overflow")) issues.push({ type: "overflow", sev: "error", el: el.className || el.tagName, text: (el.textContent || "").trim().slice(0, 40) });
            seen.add("overflow");
          }
          var cs = getComputedStyle(el);
          if ((cs.overflow === "hidden" || cs.overflowY === "hidden") && el.scrollHeight > el.clientHeight + 3 && el.textContent.trim() && !el.classList.contains("slide")) {
            issues.push({ type: "clipped", sev: "error", el: el.className || el.tagName, text: el.textContent.trim().slice(0, 40) });
          }
          var own = Array.prototype.some.call(el.childNodes, function (n) { return n.nodeType === 3 && n.textContent.trim(); });
          if (!own) return;
          var fs = parseFloat(cs.fontSize), meta = el.matches(META) || !!el.closest(META);
          if (fs < 16 || (!meta && fs < 20)) issues.push({ type: "small-text", sev: fs < 16 ? "error" : "warn", px: fs, text: el.textContent.trim().slice(0, 40) });
          var bg = bgOf(el);
          if (bg) {
            var fg = rgb(cs.color), a = lumi(fg), b = lumi(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
            if (ratio < 4.5 && parseFloat(cs.opacity) > .5) issues.push({ type: "contrast", sev: "error", ratio: Math.round(ratio * 100) / 100, text: el.textContent.trim().slice(0, 40) });
          }
        });
        // the body's text must stay between the title and the source line: an over-full body used to spill up onto
        // the h2 (centred overflow) or down onto the source line, both inside the slide, so the check above missed it
        var body = s.querySelector(".body");
        if (body) {
          var hb = -1e9, cite = s.querySelector(":scope > .cite"), ct = cite ? cite.getBoundingClientRect().top : sr.bottom;
          Array.prototype.forEach.call(s.children, function (h) { if (h !== body && h.matches(".kicker, h2, .sub, .top")) hb = Math.max(hb, h.getBoundingClientRect().bottom); });
          var up = null, down = null;
          body.querySelectorAll("*").forEach(function (t) {
            if (!Array.prototype.some.call(t.childNodes, function (n) { return n.nodeType === 3 && n.textContent.trim(); })) return;
            var r = t.getBoundingClientRect();
            if (!r.height) return;
            if (!up && r.top < hb - 2) up = t;
            if (!down && r.bottom > ct + 2) down = t;
          });
          if (up) issues.push({ type: "header-overlap", sev: "error", text: up.textContent.trim().slice(0, 40) });
          if (down) issues.push({ type: cite ? "cite-overlap" : "body-overflow", sev: "error", text: down.textContent.trim().slice(0, 40) });
        }
        s.querySelectorAll("img").forEach(function (im) { if (!im.hasAttribute("alt")) issues.push({ type: "img-alt", sev: "warn", src: im.getAttribute("src") }); });
        var clone = s.cloneNode(true);
        // the words the audience reads: not the kicker, source line or photo credit (check.py spec counts the same)
        clone.querySelectorAll("aside.notes, .pageno, .kicker, .cite, .credit").forEach(function (n) { n.remove(); });
        var tw = document.createTreeWalker(clone, NodeFilter.SHOW_TEXT), parts = [];
        while (tw.nextNode()) parts.push(tw.currentNode.textContent);    // cells and spans are separate words
        words = (parts.join(" ").match(/\S+/g) || []).length;

        var kinds = ["cover", "toc", "divider", "points", "steps", "versus", "stat", "tbl", "quote", "figure", "diagram", "keys", "qs", "gloss", "refs"]
          .filter(function (k) { return s.classList.contains(k) || s.querySelector("." + k); });
        out.push({ slide: i + 1, title: s.dataset.title || "", layout: kinds[0] || "other", words: words,
                   cite: !!s.querySelector(".cite, figcaption"), issues: issues });
      });
      var pre = document.createElement("script");
      pre.type = "application/json"; pre.id = "qa-result";
      pre.textContent = JSON.stringify(out);
      document.body.appendChild(pre);
    }
    (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(function () { setTimeout(run, 300); });
  }

  // ---------- fit the 1600×900 deck into the viewport, with a margin of room colour ----------
  function fit() {
    var m = EMBED ? 0 : Math.max(32, Math.round(Math.min(window.innerWidth, window.innerHeight) * 0.05));
    var s = Math.min((window.innerWidth - m * 2) / W, (window.innerHeight - (EMBED ? 0 : 72) - m * 2) / H);
    root.style.setProperty("--fit", s);
  }
  if (EMBED) document.body.classList.add("embed-mode");
  fit();
  window.addEventListener("resize", fit);

  // ---------- layout ----------
  // dirSign: +1 in LTR (later slides wait on the right), -1 in RTL (they wait on the left)
  var dirSign = rtl ? -1 : 1;
  var cur = 0, drag = 0;
  var start = parseInt((location.hash.match(/s(\d+)/) || [])[1], 10);
  if (start >= 1 && start <= total) cur = start - 1;

  function place(animated) {
    slides.forEach(function (s, i) {
      var d = i - cur;
      var x = dirSign * d * (W + GAP) + drag;
      var off = Math.min(Math.abs(x) / (W + GAP), 1.5);
      var sc = 1 - Math.min(off, 1) * 0.08;
      s.style.transition = animated ? "" : "none";
      s.style.transform = "translate3d(" + x + "px,0,0) scale(" + sc + ")";
      s.style.opacity = reduce ? (d === 0 ? 1 : 0) : String(1 - Math.min(off, 1) * 0.55);
      s.style.visibility = Math.abs(d) > 2 ? "hidden" : "visible";
      s.setAttribute("aria-hidden", d === 0 ? "false" : "true");
    });
  }

  // ---------- HUD ----------
  var dots = document.getElementById("dots");
  slides.forEach(function (s, i) {
    var b = document.createElement("button");
    b.type = "button";
    b.setAttribute("aria-label", (s.dataset.title || "") + " — " + (isBackup(i) ? L.backup + " " : L.slide + " ") + label(i));
    if (isBackup(i)) b.className = "bk";
    b.addEventListener("click", function () { go(i); });
    dots.appendChild(b);
  });
  var hudTitle = document.getElementById("hudTitle");
  var hudCount = document.getElementById("hudCount");
  var bar = document.getElementById("bar");
  var notes = document.getElementById("notes");

  // ---------- step reveal: slides with .step items show them one per "next" ----------
  function stepsOf(s) { return s.querySelectorAll(".rv"); }
  function setSteps(s, n) {
    var st = stepsOf(s);
    if (EMBED) n = st.length;                    // presenter-view frames show the whole slide
    for (var k = 0; k < st.length; k++) st[k].classList.toggle("on", k < n);
    s.dataset.at = n;
  }
  function advance() {
    var s = slides[cur], st = stepsOf(s), n = +(s.dataset.at || 0);
    if (n < st.length) { setSteps(s, n + 1); sync(); } else go(cur + 1);
  }
  function back() {
    var s = slides[cur], n = +(s.dataset.at || 0);
    if (stepsOf(s).length && n > 0) { setSteps(s, n - 1); sync(); } else go(cur - 1, true);
  }
  function sync() {
    if (presenterWin && !presenterWin.closed) presenterWin.postMessage({ deck: "slide", i: cur, step: +(slides[cur].dataset.at || 0), steps: stepsOf(slides[cur]).length }, "*");
  }

  function go(i, backward) {
    i = Math.max(0, Math.min(total - 1, i));
    var changed = i !== cur;
    if (changed) setSteps(slides[i], backward ? stepsOf(slides[i]).length : 0);   // coming back: the slide is complete
    cur = i; drag = 0;
    place(true);
    var s = slides[cur];
    if (EMBED) setSteps(s, 0);                   // (setSteps shows every step in an embed frame)
    slides.forEach(function (o, k) {
      if (k !== cur && o.classList.contains("in")) { o.classList.remove("in"); o.classList.add("shown"); }
    });
    if (changed || !s.classList.contains("in")) {
      s.classList.remove("in", "shown");
      void s.offsetWidth;
      s.classList.add("in");
      countUps(s);
    }
    for (var k = 0; k < dots.children.length; k++) {
      dots.children[k].classList.toggle("on", k === cur);
      dots.children[k].classList.toggle("seen", k < cur);
    }
    hudTitle.textContent = s.dataset.title || "";
    hudCount.textContent = label(cur);
    bar.style.transform = "scaleX(" + (isBackup(cur) ? 1 : Math.min(1, (cur + 1) / mainTotal)) + ")";
    if (notes) {
      var n = s.querySelector("aside.notes");
      notes.innerHTML = n ? n.innerHTML : "";
    }
    history.replaceState(null, "", "#s" + (cur + 1));
    sync();
  }

  // ---------- presenter link: P opens the presenter view; it drives this window and follows it ----------
  var presenterWin = null;
  window.addEventListener("message", function (e) {
    var d = e.data || {};
    if (d.deck === "go") go(d.i);
    if (d.deck === "step") { if (d.dir > 0) advance(); else back(); }
    if (d.deck === "hello" && e.source) { presenterWin = e.source; sync(); }
  });
  window.addEventListener("hashchange", function () {          // embed frames are moved by #sN
    var n = parseInt((location.hash.match(/s(\d+)/) || [])[1], 10);
    if (n >= 1 && n <= total && n - 1 !== cur) go(n - 1);
  });

  // ---------- count-up figures: <b data-count="42">42</b> ----------
  function countUps(r) {
    Array.prototype.forEach.call(r.querySelectorAll("[data-count]"), function (el) {
      var to = +el.dataset.count, t0 = null, dur = reduce ? 0 : 900;
      if (!dur) { el.textContent = num(to); return; }
      function step(t) {
        if (!t0) t0 = t;
        var p = Math.min((t - t0) / dur, 1), e = 1 - Math.pow(1 - p, 3);
        el.textContent = num(Math.round(to * e));
        if (p < 1) requestAnimationFrame(step);
      }
      el.textContent = num(0);
      setTimeout(function () { requestAnimationFrame(step); }, 450);
    });
  }

  // ---------- keyboard: the arrow that points toward the next slide advances ----------
  var nextKey = rtl ? "ArrowLeft" : "ArrowRight";
  var prevKey = rtl ? "ArrowRight" : "ArrowLeft";
  document.addEventListener("keydown", function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    var k = e.key;
    if (k === nextKey || k === " " || k === "PageDown" || k === "ArrowDown") { e.preventDefault(); advance(); }
    else if (k === prevKey || k === "PageUp" || k === "ArrowUp") { e.preventDefault(); back(); }
    else if (k === "Home") go(0);
    else if (k === "End") go(lastMain);                  // the closing slide, not the last backup
    else if (e.code === "KeyF") {
      if (!document.fullscreenElement) root.requestFullscreen && root.requestFullscreen();
      else document.exitFullscreen && document.exitFullscreen();
    }
    else if (e.code === "KeyN" && notes) notes.classList.toggle("open");
    else if (e.code === "KeyP" && !EMBED) {
      presenterWin = window.open(location.href.split("#")[0].split("?")[0] + "?presenter#s" + (cur + 1), "deck-presenter", "width=1280,height=800");
    }
    hint.classList.add("gone");
  });
  document.getElementById("prev").addEventListener("click", back);
  document.getElementById("next").addEventListener("click", advance);

  // ---------- drag / swipe ----------
  function rubberband(over, dim) { var c = 0.55; return (over * dim * c) / (dim + c * Math.abs(over)); }
  function project(v, d) { d = d || 0.998; return (v / 1000) * d / (1 - d); }

  var pid = null, x0 = 0, y0 = 0, locked = false, hist = [];
  stage.addEventListener("pointerdown", function (e) {
    if (e.button !== 0 || e.target.closest("button, a")) return;
    pid = e.pointerId; x0 = e.clientX; y0 = e.clientY; locked = false; hist = [{ x: e.clientX, t: e.timeStamp }];
  });
  stage.addEventListener("pointermove", function (e) {
    if (e.pointerId !== pid) return;
    var dx = e.clientX - x0, dy = e.clientY - y0;
    if (!locked) {
      if (Math.abs(dx) < 10) return;                      // hysteresis before committing to a drag
      if (Math.abs(dy) > Math.abs(dx)) { pid = null; return; }
      locked = true; stage.setPointerCapture(pid); stage.classList.add("dragging");
    }
    var fitS = parseFloat(getComputedStyle(root).getPropertyValue("--fit")) || 1;
    var px = dx / fitS;                                    // 1:1 with the finger, in deck pixels
    var towardNext = -dirSign * px > 0;                    // LTR: dragging left shows the next slide
    var atEdge = (cur === 0 && !towardNext) || (cur === total - 1 && towardNext);
    drag = atEdge ? rubberband(px, W) : px;
    hist.push({ x: e.clientX, t: e.timeStamp }); if (hist.length > 6) hist.shift();
    place(false);
  });
  function end(e) {
    if (e.pointerId !== pid) return;
    pid = null;
    if (!locked) return;
    stage.classList.remove("dragging");
    var a = hist[0], b = hist[hist.length - 1];
    var fitS = parseFloat(getComputedStyle(root).getPropertyValue("--fit")) || 1;
    var v = b.t > a.t ? ((b.x - a.x) / (b.t - a.t)) * 1000 / fitS : 0;   // deck px/s
    var landing = drag + project(v);
    var step = Math.abs(landing) > (W + GAP) * 0.35 ? (-dirSign * landing > 0 ? 1 : -1) : 0;
    go(cur + step);
  }
  stage.addEventListener("pointerup", end);
  stage.addEventListener("pointercancel", end);

  // ---------- presenter view (index.html?presenter): current + next slide, notes, timer, pace ----------
  function presenter() {
    var base = location.href.split("#")[0].split("?")[0];
    var duration = parseFloat(root.dataset.duration || "0");          // minutes, from slides.json
    var mins = slides.map(function (s) { return s.classList.contains("backup") ? 0 : parseFloat(s.dataset.min || "0"); });
    var planned = mins.reduce(function (a, b) { return a + b; }, 0);
    if (!planned && duration) {                                         // spread the talk evenly
      mins = slides.map(function (s) { return s.classList.contains("backup") ? 0 : s.classList.contains("bare") || s.classList.contains("divider") ? 0.5 : 1; });
      var u = mins.reduce(function (a, b) { return a + b; }, 0);
      mins = mins.map(function (m) { return m * duration / u; });
    }
    var at = 0, t0 = null, timer = null, link = window.opener || null;
    document.body.classList.add("presenter-mode");
    document.body.innerHTML =
      '<div class="pv">' +
      '<div class="pv-now"><iframe id="pvNow" title="current"></iframe></div>' +
      '<div class="pv-side"><div class="pv-next"><span class="pv-label" id="pvNextLabel"></span><iframe id="pvNext" title="next"></iframe></div>' +
      '<div class="pv-clock"><span id="pvWho"></span><b id="pvElapsed">00:00</b><span id="pvPace"></span><span id="pvCount"></span><span id="pvTime"></span></div>' +
      '<div class="pv-notes" id="pvNotes"></div><div class="pv-backup" id="pvBackup"></div></div></div>';
    var now = document.getElementById("pvNow"), nxt = document.getElementById("pvNext");
    // committee Q&A: jump straight to any backup slide (and back to the closing slide)
    var bk = document.getElementById("pvBackup"), bkIdx = [];
    slides.forEach(function (s, i) { if (isBackup(i)) bkIdx.push(i); });
    if (bkIdx.length) {
      var head = document.createElement("span");
      head.className = "pv-label";
      head.textContent = L.backup;
      bk.appendChild(head);
      [lastMain].concat(bkIdx).forEach(function (i) {
        var b = document.createElement("button");
        b.type = "button";
        b.dataset.i = i;
        b.textContent = (i === lastMain ? "↩ " : label(i) + "  ") + (slides[i].dataset.title || "");
        b.addEventListener("click", function () { move(i); });
        bk.appendChild(b);
      });
    } else bk.remove();
    function mmss(sec) { sec = Math.max(0, Math.round(sec)); return pad(Math.floor(sec / 60)) + ":" + pad(sec % 60); }
    function show(i) {
      at = Math.max(0, Math.min(total - 1, i));
      now.src = base + "?embed#s" + (at + 1);
      nxt.src = base + "?embed#s" + Math.min(total, at + 2);
      var who = slides[at].dataset.presenter || "", nextWho = at + 1 < total ? (slides[at + 1].dataset.presenter || "") : "";
      document.getElementById("pvNextLabel").textContent = (at + 1 < total ? (slides[at + 1].dataset.title || "") : "—") +
        (nextWho && nextWho !== who ? "  →  " + nextWho : "");
      document.getElementById("pvWho").textContent = who;
      var n = slides[at].querySelector("aside.notes");
      document.getElementById("pvNotes").innerHTML = n ? n.innerHTML : "";
      document.getElementById("pvCount").textContent = label(at);
      Array.prototype.forEach.call(document.querySelectorAll("#pvBackup button"), function (b) {
        b.classList.toggle("on", +b.dataset.i === at);
      });
      tick();
    }
    function tick() {
      var el = t0 ? (Date.now() - t0) / 1000 : 0;
      document.getElementById("pvElapsed").textContent = mmss(el);          // pad() already localizes digits
      document.getElementById("pvTime").textContent = new Date().toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" });
      var pace = document.getElementById("pvPace");
      if (mins.some(Boolean) && t0) {
        var plan = mins.slice(0, at).reduce(function (a, b) { return a + b; }, 0) * 60;
        var d = Math.round((el - plan) / 60);
        pace.textContent = d === 0 ? "✓" : (d > 0 ? "+" : "−") + num(Math.abs(d)) + "′";
        pace.className = d > 1 ? "late" : (d < -1 ? "early" : "");
      } else pace.textContent = "";
    }
    function send(i) { if (link && !link.closed) link.postMessage({ deck: "go", i: i }, "*"); }
    function move(i) { if (!t0) { t0 = Date.now(); timer = setInterval(tick, 1000); } show(i); send(at); }
    function step(dir) {                          // with the deck open, next/prev also reveal steps there
      if (!t0) { t0 = Date.now(); timer = setInterval(tick, 1000); }
      if (link && !link.closed) link.postMessage({ deck: "step", dir: dir }, "*"); else show(at + dir);
    }
    window.addEventListener("message", function (e) {
      var d = e.data || {};
      if (d.deck === "slide") {
        show(d.i);
        document.getElementById("pvCount").textContent = label(at) + (d.steps ? "  ·  " + num(d.step) + "/" + num(d.steps) : "");
      }
    });
    if (link) link.postMessage({ deck: "hello" }, "*");
    var nextKey = rtl ? "ArrowLeft" : "ArrowRight", prevKey = rtl ? "ArrowRight" : "ArrowLeft";
    document.addEventListener("keydown", function (e) {
      var k = e.key;
      if (k === nextKey || k === " " || k === "PageDown" || k === "ArrowDown") { e.preventDefault(); step(1); }
      else if (k === prevKey || k === "PageUp" || k === "ArrowUp") { e.preventDefault(); step(-1); }
      else if (e.code === "KeyT") { t0 = t0 ? null : Date.now(); if (!timer) timer = setInterval(tick, 1000); tick(); }   // start / reset
      else if (k === "Home") move(0);
      else if (k === "End") move(lastMain);
      else if (/^[1-9]$/.test(k) && bkIdx.length >= +k) move(bkIdx[+k - 1]);     // 1–9: backup slide B1–B9
    });

    var start = parseInt((location.hash.match(/s(\d+)/) || [])[1], 10);
    show(start >= 1 ? start - 1 : 0);
    setInterval(tick, 15000);
  }

  // ---------- go ----------
  var hint = document.getElementById("hint");
  setTimeout(function () { hint.classList.add("gone"); }, 6000);
  place(false);
  requestAnimationFrame(function () { go(cur); });
})();
