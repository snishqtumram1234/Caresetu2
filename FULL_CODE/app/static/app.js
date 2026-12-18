// CareSetu 2.0 — small shared script. Every form still works as a plain HTML form without it:
// this only adds filtering, counters, hints, spinners and scroll-to-source. The server decides everything.
(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));

  // PIN fields: show / hide
  $$("[data-pin-toggle]").forEach(function (b) {
    b.addEventListener("click", function () {
      const inp = b.parentElement.querySelector("input");
      const show = inp.type === "password";
      inp.type = show ? "text" : "password";
      b.textContent = show ? "🙈 Hide" : "👁 Show";
      b.setAttribute("aria-pressed", show ? "true" : "false");
    });
  });

  // Home: summary id suggestions, filtered as you type (from the datalist the server sent)
  const sid = $("#sid"), sug = $("#idsuggest");
  if (sid && sug) {
    const opts = $$("#ids option").map((o) => ({ id: o.value, split: o.textContent }));
    const draw = function () {
      const q = sid.value.trim().toUpperCase();
      sug.innerHTML = "";
      opts.filter((o) => !q || o.id.toUpperCase().includes(q)).slice(0, 6).forEach(function (o) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "idchip";
        b.innerHTML = "<span></span><span class=t></span>";
        b.firstChild.textContent = o.id;
        b.lastChild.textContent = o.split;
        b.addEventListener("click", function () { sid.value = o.id; sid.form.requestSubmit(); });
        sug.appendChild(b);
      });
    };
    sid.addEventListener("input", draw);
    draw();
  }

  // Character counter + the 50,000 limit (the server refuses longer text anyway)
  $$("textarea[data-limit]").forEach(function (ta) {
    const limit = Number(ta.dataset.limit), box = $("#" + ta.dataset.counter);
    const upd = function () {
      const n = ta.value.length;
      if (!box) { return; }
      box.querySelector("b").textContent = n.toLocaleString("en-IN") + " characters";
      box.classList.toggle("near", n > limit * 0.9 && n <= limit);
      box.classList.toggle("over", n > limit);
    };
    ta.addEventListener("input", upd);
    upd();
    ta.form.addEventListener("submit", function (e) {
      const n = ta.value.length, err = $("#" + ta.dataset.error);
      if (n > limit && err) {
        e.preventDefault();
        e.stopImmediatePropagation();
        err.textContent = "✖ The summary is too long (" + n.toLocaleString("en-US") + " characters; at most " + limit.toLocaleString("en-US") + ").";
        err.hidden = false;
      }
    });
  });

  // Submit buttons show a spinner and a "working" note (buttons are not disabled: a disabled
  // submit button would drop its own name=value, e.g. engine=cloud|offline)
  $$("form[data-busy]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      if (e.defaultPrevented) { return; }
      const b = e.submitter || f.querySelector("[type=submit]");
      if (b) { b.classList.add("busy"); }
      const w = f.dataset.busy ? document.getElementById(f.dataset.busy) : null;
      if (w) { w.hidden = false; }
    });
  });

  // Review: "3 of 5 checked" meter (and the phone's bottom bar)
  const af = $("#approvalform");
  if (af) {
    const items = $$("input[data-item]", af), plan = $("input[name=plan]", af);
    const upd = function () {
      const n = items.filter((i) => i.checked).length + (plan && plan.checked ? 1 : 0);
      const total = items.length + 1;
      $$("[data-count]").forEach((el) => { el.textContent = n + " of " + total + " checked"; });
      const fb = $("#finalstate");
      if (fb) { fb.textContent = plan && plan.checked ? "final box: ticked ✔" : "final box: not ticked"; }
      const fill = $("#meterfill");
      if (fill) { fill.style.width = Math.round((100 * n) / total) + "%"; }
    };
    af.addEventListener("change", upd);
    upd();
  }

  // Review: live number check under each typed Hindi line (a hint only; the server checks again)
  const digits = function (s) {
    s = s.replace(/[\u0966-\u096F]/g, (d) => String(d.charCodeAt(0) - 0x0966));
    return (s.match(/\d+(?:[.,]\d+)?/g) || []).map((x) => x.replace(",", ".")).sort().join(" ");
  };
  $$("input[data-en]").forEach(function (inp) {
    const out = inp.parentElement.querySelector(".numhint");
    if (!out) { return; }
    const want = digits(inp.dataset.en);
    const upd = function () {
      if (!inp.value.trim()) {
        out.className = "numhint";
        out.textContent = want ? "Keep the numbers: " + want : "Type the Hindi. Numbers are checked here as a hint; the server checks again.";
        return;
      }
      const ok = digits(inp.value) === want;
      out.className = "numhint " + (ok ? "good" : "bad");
      out.textContent = ok ? "✔ Numbers match the English" : "✖ Numbers differ from the English (" + (want || "none") + ")";
    };
    inp.addEventListener("input", upd);
    upd();
  });

  // Review: "source: line N" scrolls the source pane to that line and highlights it
  $$("[data-line]").forEach(function (b) {
    const go = function (e) {
      const ln = document.getElementById("ln" + b.dataset.line);
      if (!ln) { return; }
      if (e) { e.preventDefault(); }
      const pane = ln.closest("pre");
      if (pane) { pane.scrollTo({ top: ln.offsetTop - pane.clientHeight / 2, behavior: "smooth" }); }
      ln.scrollIntoView({ block: "nearest", behavior: "smooth" });
      $$(".ln.hit").forEach((x) => x.classList.remove("hit"));
      ln.classList.add("hit");
      setTimeout(() => ln.classList.remove("hit"), 2600);
    };
    b.addEventListener("click", go);
    const row = b.closest("tr");
    if (row) {
      row.addEventListener("mouseenter", function () {
        const ln = document.getElementById("ln" + b.dataset.line);
        if (ln) { ln.classList.add("hit"); }
      });
      row.addEventListener("mouseleave", function () {
        const ln = document.getElementById("ln" + b.dataset.line);
        if (ln) { ln.classList.remove("hit"); }
      });
    }
  });
})();
