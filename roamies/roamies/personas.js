// Original drawn looks for the assistants: EV (a violet sphere of light points), Friday (an amber
// voice ring), and two extra styles, Comet and Crystal. Same interface as jarvis.js.
(() => {
  const R = window.Roamie, TAU = Math.PI * 2;
  R.people = R.people || {};
  const energy = (st) => st.voice ?? (st.mode === 'talk' ? 0.5 + 0.35 * Math.abs(Math.sin(st.t * 11)) : st.mode === 'listen' ? st.heard ?? 0.45 : st.mode === 'think' ? 0.3 : 0.1);
  const poly = (c, n, r, a = 0) => { c.beginPath(); for (let i = 0; i < n; i++) { const q = a + (i / n) * TAU; i ? c.lineTo(Math.cos(q) * r, Math.sin(q) * r) : c.moveTo(Math.cos(q) * r, Math.sin(q) * r); } c.closePath(); };
  const glow = (c, r, col) => { const g = c.createRadialGradient(0, 0, 0, 0, 0, r); g.addColorStop(0, col + 'cc'); g.addColorStop(1, col + '00'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill(); };
  const stroke = (c, col, w) => { c.strokeStyle = col; c.lineWidth = w; c.stroke(); };
  const star = (c, outer, inner, points, a) => { c.beginPath(); for (let i = 0; i < points * 2; i++) { const q = a + (i / (points * 2)) * TAU, r = i % 2 ? inner : outer * (i % 4 ? 0.66 : 1); i ? c.lineTo(Math.cos(q) * r, Math.sin(q) * r) : c.moveTo(Math.cos(q) * r, Math.sin(q) * r); } c.closePath(); };

  const art = {
    nova(c, r, t, v) {
      glow(c, r * 1.45, '#e45cff');
      for (let i = 0; i < 110; i++) {
        const y = 1 - ((i + 0.5) / 110) * 2, q = Math.sqrt(1 - y * y), a = i * 2.399963 + t * 0.7;
        const z = Math.sin(a) * q, s = 1 + v * 0.22 * Math.sin(y * 7 + t * 6);
        c.globalAlpha = 0.25 + 0.75 * ((z + 1) / 2);
        c.beginPath(); c.arc(Math.cos(a) * q * r * s, y * r * s, r * (0.025 + 0.035 * ((z + 1) / 2)), 0, TAU); c.fillStyle = y < 0 ? '#7ad7ff' : '#f08bff'; c.fill();
      }
      c.globalAlpha = 1; glow(c, r * (0.55 + v * 0.4), '#ffc9f6');
    },
    friday(c, r, t, v) {
      glow(c, r * 1.45, '#ff8a00');
      for (let i = 0; i < 40; i++) {
        const a = (i / 40) * TAU, w = 0.5 + 0.5 * Math.sin(i * 1.3 + t * 6) * Math.sin(i * 0.4 - t * 2), len = r * (0.08 + w * (0.08 + v * 0.34));
        c.beginPath(); c.moveTo(Math.cos(a) * r * 0.68, Math.sin(a) * r * 0.68); c.lineTo(Math.cos(a) * (r * 0.68 + len), Math.sin(a) * (r * 0.68 + len)); stroke(c, '#ffb445', r * 0.055);
      }
      for (const h of [0, Math.PI]) { c.beginPath(); c.arc(0, 0, r * 1.2, t * 0.8 + h, t * 0.8 + h + 1.6); stroke(c, '#ffd9a0', r * 0.06); }
      c.beginPath(); c.arc(0, 0, r * (0.34 + v * 0.1), 0, TAU); c.fillStyle = '#ffc266'; c.fill();
      c.beginPath(); c.arc(0, 0, r * 0.17, 0, TAU); c.fillStyle = '#fff6e6'; c.fill();
    },
    duo(c, r, t, v) {                 // Vision (gold-eyed mind) and Wanda (auburn, red sparks), side by side
      const turn = Math.floor(t * 0.8) % 3 === 2;
      c.save(); c.translate(-r * 0.56, -r * 0.08 + Math.sin(t * 1.3) * r * 0.05);
      const a = r * 0.64, mouth = turn ? 0.05 : v;
      glow(c, a * 1.5, '#ffc21a');
      poly(c, 8, a, Math.PI / 8);
      const g = c.createLinearGradient(-a, -a, a, a); g.addColorStop(0, '#fff6e2'); g.addColorStop(1, '#8a4a2c');
      c.fillStyle = g; c.fill(); stroke(c, '#ffe7a8', a * 0.05);
      for (const s of [-1, 1]) {
        c.fillStyle = '#2a0508'; c.fillRect(s * a * 0.36 - a * 0.2, -a * 0.18, a * 0.4, a * 0.22);
        c.beginPath(); c.arc(s * a * 0.36, -a * 0.07, a * 0.07, 0, TAU); c.fillStyle = '#ffe58a'; c.fill();
      }
      c.fillStyle = '#5c1a14'; c.fillRect(-a * (0.16 + mouth * 0.09), a * 0.38, a * (0.32 + mouth * 0.18), a * (0.06 + mouth * 0.14));
      c.restore();
      c.save(); c.translate(r * 0.6, r * 0.18 + Math.sin(t * 2.3) * r * 0.07);
      const e = r * 0.56, talk = turn ? v : 0.05;
      glow(c, e * 1.55, '#ff2f45');
      for (const [k, col] of [[1.08, '#5a1a10'], [0.96, '#8e2f1a']]) {      // long auburn hair
        const sw = Math.sin(t * 1.7) * e * 0.07 * k;
        c.beginPath(); c.moveTo(0, -e * k);
        c.bezierCurveTo(e * k, -e * k, e * k, -e * 0.1, e * 1.02 * k + sw, e * 0.5);
        c.quadraticCurveTo(e * 0.9 * k + sw, e, e * 1.05 * k + sw, e * 1.4 * k);
        c.quadraticCurveTo(e * 0.4, e * 1.15, 0, e * 0.95);
        c.quadraticCurveTo(-e * 0.4, e * 1.15, -e * 1.05 * k + sw, e * 1.4 * k);
        c.quadraticCurveTo(-e * 0.9 * k + sw, e, -e * 1.02 * k + sw, e * 0.5);
        c.bezierCurveTo(-e * k, -e * 0.1, -e * k, -e * k, 0, -e * k);
        c.fillStyle = col; c.fill();
      }
      c.beginPath(); c.arc(0, e * 0.18, e * 0.74, 0, TAU); c.fillStyle = '#fbdcc4'; c.fill();
      c.beginPath(); c.moveTo(-e * 0.76, e * 0.08); c.bezierCurveTo(-e * 0.8, -e * 0.75, e * 0.35, -e * 0.85, e * 0.76, -e * 0.02);
      c.quadraticCurveTo(e * 0.1, -e * 0.45, -e * 0.3, -e * 0.3); c.quadraticCurveTo(-e * 0.5, -e * 0.1, -e * 0.76, e * 0.08);
      c.fillStyle = '#a33d22'; c.fill();
      for (const s of [-1, 1]) {
        c.beginPath(); c.ellipse(s * e * 0.3, e * 0.12, e * 0.13, e * 0.16, 0, 0, TAU); c.fillStyle = '#24100c'; c.fill();
        c.beginPath(); c.arc(s * e * 0.3, e * 0.16, e * 0.08, 0, TAU); c.fillStyle = '#ff2f45'; c.fill();
        c.beginPath(); c.moveTo(s * e * 0.14, -e * 0.08); c.lineTo(s * e * 0.46, -e * 0.2); stroke(c, '#5a1a10', e * 0.07);
      }
      c.beginPath(); c.moveTo(-e * 0.2, e * 0.5); c.quadraticCurveTo(0, e * (0.62 + talk * 0.3), e * 0.24, e * 0.44); stroke(c, '#7a2b3a', e * 0.07);
      c.restore();
    },
    spidey(c, r, t, v) {              // hood, tousled hair, round goggles and a grin
      glow(c, r * 1.5, '#e62338');
      c.beginPath(); c.ellipse(0, -r * 0.05, r, r * 1.02, 0, 0, TAU); c.fillStyle = '#d01a2b'; c.fill();
      c.beginPath(); c.ellipse(0, r * 0.03, r * 0.82, r * 0.85, 0, 0, TAU); c.fillStyle = '#5c0a12'; c.fill();
      c.beginPath(); c.ellipse(0, r * 0.1, r * 0.7, r * 0.72, 0, 0, TAU); c.fillStyle = '#f0bd96'; c.fill();
      c.beginPath(); c.moveTo(-r * 0.74, 0);
      for (const [x, y] of [[-0.8, -0.62], [-0.48, -0.55], [-0.4, -0.96], [-0.08, -0.66], [0.18, -1], [0.34, -0.64], [0.72, -0.74], [0.66, -0.4], [0.76, 0.02], [0.42, -0.34], [0.16, -0.2], [0, -0.4], [-0.3, -0.18], [-0.46, -0.34]]) c.lineTo(x * r, y * r);
      c.closePath(); c.fillStyle = '#3a2317'; c.fill();
      c.beginPath(); c.moveTo(-r * 0.7, r * 0.05); c.lineTo(r * 0.7, r * 0.05); stroke(c, '#1b1b22', r * 0.07);
      for (const s of [-1, 1]) {
        c.beginPath(); c.arc(s * r * 0.3, r * 0.07, r * 0.235, 0, TAU); c.fillStyle = '#ffc53d'; c.fill(); stroke(c, '#1b1b22', r * 0.07);
        c.beginPath(); c.arc(s * r * 0.3, r * 0.07, r * 0.085, 0, TAU); c.fillStyle = '#24140c'; c.fill();
      }
      c.beginPath(); c.moveTo(-r * 0.24, r * 0.48); c.quadraticCurveTo(0, r * (0.66 + v * 0.3), r * 0.26, r * 0.46); stroke(c, '#7a2b2b', r * 0.06);
    },
    comet(c, r, t, v) {
      glow(c, r * 1.4, '#19c3ff');
      for (let i = 16; i > 0; i--) {
        const a = t * 2.4 - i * 0.17;
        c.globalAlpha = 1 - i / 18;
        c.beginPath(); c.arc(Math.cos(a) * r * 0.8, Math.sin(a) * r * 0.8, r * 0.2 * (1 - i / 20), 0, TAU); c.fillStyle = '#7fe7ff'; c.fill();
      }
      c.globalAlpha = 1; glow(c, r * (0.6 + v * 0.3), '#bff4ff');
      c.beginPath(); c.arc(0, 0, r * (0.26 + v * 0.1), 0, TAU); c.fillStyle = '#f4feff'; c.fill();
    },
    crystal(c, r, t, v) {
      glow(c, r * 1.4, '#22d99a');
      const w = Math.cos(t * 0.9) * r * 0.62, top = -r * (1 + v * 0.08), bot = r * (1 + v * 0.08);
      const face = (x0, x1, col) => { c.beginPath(); c.moveTo(0, top); c.lineTo(x0, 0); c.lineTo(x1, 0); c.closePath(); c.fillStyle = col; c.fill(); c.beginPath(); c.moveTo(0, bot); c.lineTo(x0, 0); c.lineTo(x1, 0); c.closePath(); c.fillStyle = col; c.globalAlpha = 0.7; c.fill(); c.globalAlpha = 1; };
      face(-r * 0.66, w, '#3fe6ac'); face(w, r * 0.66, '#139a70');
      c.beginPath(); c.moveTo(0, top); c.lineTo(r * 0.66, 0); c.lineTo(0, bot); c.lineTo(-r * 0.66, 0); c.closePath(); stroke(c, '#d6fff0', r * 0.05);
      glow(c, r * (0.3 + v * 0.35), '#eafff6');
    },
  };
  const DOT = { nova: 4, friday: 3, duo: 2, spidey: 3, comet: 2, crystal: 3 };
  for (const [name, draw] of Object.entries(art)) {
    const paint = (k, cx, cy, rad, st) => {
      if (k.ctx) {
        const c = k.ctx; c.save(); c.translate(cx, cy); c.lineJoin = 'round';
        draw(c, rad * 0.86, st.reduced ? 0 : st.t, energy(st), st); c.restore(); return;
      }
      for (let y = -rad; y <= rad; y++) for (let x = -rad; x <= rad; x++) {   // grid fallback
        const d = Math.hypot(x, y) / rad;
        if (d < 0.35 || (d > 0.85 && d < 1)) k.put(cx + x, cy + y, d < 0.35 ? k.L : DOT[name]);
      }
    };
    R.people[name] = { body: paint, cursor: (k, cx, cy, hx, hy, st) => paint(k, k.ctx ? cx + 4 : cx, k.ctx ? cy + 4 : cy, k.ctx ? 13 : 5, st) };
  }
})();
