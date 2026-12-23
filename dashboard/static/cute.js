// The little mascot, sparkles and per-assistant colours. Purely decoration: nothing here talks to the PC.
(() => {
  const BLOB = `<svg class="blob" viewBox="0 0 100 100" aria-hidden="true">
    <path class="stem" d="M50 24 Q46 12 56 9"/><circle class="bulb" cx="59" cy="9" r="6"/>
    <path class="body" d="M50 20C77 20 93 40 93 62C93 84 76 95 50 95S7 84 7 62C7 40 23 20 50 20Z"/>
    <ellipse cx="33" cy="38" rx="11" ry="7" fill="#fff" opacity=".35" transform="rotate(-30 33 38)"/>
    <g class="eye"><ellipse cx="35" cy="57" rx="6.5" ry="8.5" fill="#1d1030"/><circle cx="37.5" cy="53.5" r="2.6" fill="#fff"/></g>
    <g class="eye"><ellipse cx="65" cy="57" rx="6.5" ry="8.5" fill="#1d1030"/><circle cx="67.5" cy="53.5" r="2.6" fill="#fff"/></g>
    <ellipse cx="22" cy="69" rx="7" ry="4" fill="#ff4f8b" opacity=".55"/><ellipse cx="78" cy="69" rx="7" ry="4" fill="#ff4f8b" opacity=".55"/>
    <path class="smile" d="M43 70 Q50 78 57 70" stroke="#1d1030" stroke-width="3.5" fill="none" stroke-linecap="round"/>
    <ellipse class="o" cx="50" cy="73" rx="4" ry="5" fill="#1d1030"/></svg>`;

  function sparkle(x, y, marks = ["✨", "💖", "⭐"]) {
    for (let i = 0; i < 9; i++) {
      const s = document.createElement("span"), a = i / 9 * Math.PI * 2;
      s.className = "spark"; s.textContent = marks[i % marks.length];
      s.style.left = x - 8 + "px"; s.style.top = y - 8 + "px";
      s.style.setProperty("--dx", Math.cos(a) * 60 + "px"); s.style.setProperty("--dy", Math.sin(a) * 60 + "px");
      document.body.appendChild(s); setTimeout(() => s.remove(), 850);
    }
  }

  for (const home of document.querySelectorAll(".orb, #face")) {
    home.innerHTML = BLOB; home.classList.add("has-blob");
    home.onclick = () => {
      const b = home.querySelector(".blob"), r = home.getBoundingClientRect();
      if (b) { b.classList.remove("poked"); void b.getBoundingClientRect(); b.classList.add("poked"); setTimeout(() => b.classList.remove("poked"), 650); }
      sparkle(r.left + r.width / 2, r.top + r.height / 2, ["💖", "💕", "✨"]);
    };
  }

  // the mini page shows your own Roamie picture when there is one: then the blob steps aside
  const face = document.getElementById("face");
  if (face) new MutationObserver(() => {
    if (face.style.background.includes("url(")) { face.innerHTML = ""; face.classList.remove("has-blob"); }
  }).observe(face, {attributes: true, attributeFilter: ["style"]});

  // colours follow whoever is on
  const persona = document.getElementById("persona");
  if (persona) {
    const wear = () => { const n = persona.textContent.trim().toLowerCase();
      document.body.dataset.who = n === "nova" || n === "e.v" ? "ev" : n; };
    new MutationObserver(wear).observe(persona, {childList: true, characterData: true, subtree: true}); wear();
  }

  // the blob looks busy while an answer is being written
  const msgs = document.getElementById("msgs");
  if (msgs) new MutationObserver(() => document.body.classList.toggle("busy", !!document.getElementById("typing")))
    .observe(msgs, {childList: true});

  document.addEventListener("click", e => {
    const b = e.target.closest('.bar button.primary, footer button.go');
    if (b) { const r = b.getBoundingClientRect(); sparkle(r.left + r.width / 2, r.top + r.height / 2); }
  });
})();
