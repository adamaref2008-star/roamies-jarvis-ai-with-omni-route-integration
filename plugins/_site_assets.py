"""
Shared design system + behaviour for every site the website builder makes.

Why this is a fixed file and not something the model writes each time:
a language model asked for "a whole website" gives you a different, slightly
broken layout system on every run. Asked to fill in sections that use a
design system that is already known to work (responsive, accessible, dark/light
safe), it spends its effort on the part it is good at: copy, structure and art
direction. The model still writes `custom.css` on top of this, so every site
gets its own look; it just never has to reinvent a grid.
"""

# The class vocabulary the model is told it may use. Keep this in step with
# BASE_CSS below: a class listed here that BASE_CSS does not style is a bug.
VOCABULARY = """
LAYOUT      .container  .section  .section--alt  .section--accent  .section--tight
            .grid .grid--2 .grid--3 .grid--4   .split  .split--reverse   .stack  .center
TYPE        .eyebrow (small label above a heading)   .lead (big intro paragraph)
            .section-head (wrap eyebrow + h2 + .lead, centred block)   .prose (long text)
            .muted   .tag (small pill)   .kicker
HERO        .hero  .hero__grid  .hero__copy  .hero__visual  .hero__actions  .badge-row
BUTTONS     .btn  .btn--primary  .btn--ghost  .btn--lg
CARDS       .card  .card--flat  .card--glow  .card__icon  .card__title  .card__meta  .card__link
            .feature-list (ul with check marks)
DATA        .stat-row > .stat > .stat__num[data-count="1200"][data-suffix="+"] + .stat__label
STEPS       .steps > .step > .step__num + h3 + p
SOCIAL      .quote-grid > .quote > blockquote + .quote__who (+ .avatar)   .logo-row > span
PRICING     .pricing > .plan  (.plan--featured)  .plan__price  .plan__list
FAQ         .faq > details > summary + p
TIMELINE    .timeline > .timeline__item > .timeline__when + h3 + p
GALLERY     .gallery > .tile  (a .tile may hold an <img> or an inline <svg>)
MEDIA       .frame (rounded bordered container for an image/svg/mock UI)  .mock (fake app window)
            .mock__bar  .mock__body
CTA         .cta-band (full-width call to action block)
FORMS       form.form[data-demo]  .field > label + input/textarea/select   .form__note
MISC        .divider   .marquee > .marquee__track > span   .reveal (fade/slide in on scroll)
            .reveal-delay-1 .reveal-delay-2 .reveal-delay-3
""".strip()


BASE_CSS = r"""
/* ---- reset ---------------------------------------------------------------- */
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth;scroll-padding-top:84px}
body{margin:0;background:var(--bg);color:var(--text);font-family:var(--font-body);font-size:1.0625rem;line-height:1.65;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;overflow-x:hidden}
img,svg,video{max-width:100%;height:auto;display:block}
a{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:3px}
a:hover{text-decoration-thickness:2px}
h1,h2,h3,h4{font-family:var(--font-display);line-height:1.12;margin:0 0 .5em;letter-spacing:-.02em;font-weight:700;text-wrap:balance}
h1{font-size:clamp(2.5rem,6vw,4.6rem);letter-spacing:-.035em;line-height:1.02}
h2{font-size:clamp(1.9rem,3.8vw,3rem);letter-spacing:-.028em}
h3{font-size:clamp(1.2rem,1.8vw,1.45rem)}
p{margin:0 0 1em;text-wrap:pretty}
ul,ol{margin:0 0 1em;padding-left:1.2em}
:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-radius:6px}
::selection{background:var(--accent);color:var(--on-accent)}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.skip{position:absolute;left:-999px;top:8px;background:var(--accent);color:var(--on-accent);padding:.6rem 1rem;border-radius:8px;z-index:100}
.skip:focus{left:8px}

/* ---- layout --------------------------------------------------------------- */
.container{width:min(100% - 2.5rem,var(--maxw));margin-inline:auto}
.section{padding:clamp(4rem,9vw,7.5rem) 0;position:relative}
.section--tight{padding:clamp(2.5rem,5vw,4rem) 0}
.section--alt{background:var(--soft)}
.section--accent{background:var(--accent);color:var(--on-accent)}
.section--accent a{color:inherit}
.section--accent .muted,.section--accent .lead{color:inherit;opacity:.85}
.grid{display:grid;gap:clamp(1rem,2.2vw,1.75rem)}
.grid--2{grid-template-columns:repeat(2,1fr)}
.grid--3{grid-template-columns:repeat(3,1fr)}
.grid--4{grid-template-columns:repeat(4,1fr)}
.split{display:grid;grid-template-columns:1.05fr .95fr;gap:clamp(2rem,5vw,4.5rem);align-items:center}
.split--reverse>:first-child{order:2}
.stack>*+*{margin-top:1rem}
.center{text-align:center}
.divider{height:1px;background:var(--line);border:0;margin:2.5rem 0}
@media (max-width:980px){.grid--4{grid-template-columns:repeat(2,1fr)}.grid--3{grid-template-columns:repeat(2,1fr)}}
@media (max-width:820px){.split,.grid--2{grid-template-columns:1fr}.split--reverse>:first-child{order:0}}
@media (max-width:620px){.grid--3,.grid--4{grid-template-columns:1fr}}

/* ---- type helpers --------------------------------------------------------- */
.eyebrow{display:inline-block;font-size:.78rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);margin-bottom:1rem}
.kicker{font-family:var(--font-display);font-weight:600;color:var(--muted)}
.lead{font-size:clamp(1.12rem,1.6vw,1.35rem);color:var(--muted);line-height:1.6;max-width:62ch}
.center .lead,.section-head .lead{margin-inline:auto}
.section-head{max-width:720px;margin:0 auto clamp(2.2rem,5vw,3.8rem);text-align:center}
.muted{color:var(--muted)}
.tag{display:inline-flex;align-items:center;gap:.4rem;padding:.28rem .75rem;border-radius:999px;font-size:.8rem;font-weight:600;background:color-mix(in srgb,var(--accent) 12%,transparent);color:var(--accent);border:1px solid color-mix(in srgb,var(--accent) 25%,transparent)}
.prose{max-width:70ch}
.prose h2{margin-top:2.2em}.prose h3{margin-top:1.8em}

/* ---- header / nav --------------------------------------------------------- */
.site-header{position:sticky;top:0;z-index:50;background:color-mix(in srgb,var(--bg) 84%,transparent);-webkit-backdrop-filter:saturate(1.6) blur(14px);backdrop-filter:saturate(1.6) blur(14px);border-bottom:1px solid transparent;transition:border-color .25s,box-shadow .25s}
.site-header.is-scrolled{border-color:var(--line);box-shadow:0 8px 30px -18px rgba(0,0,0,.35)}
.nav{display:flex;align-items:center;justify-content:space-between;gap:1.5rem;min-height:68px}
.brand{display:inline-flex;align-items:center;gap:.65rem;font-family:var(--font-display);font-weight:800;font-size:1.25rem;letter-spacing:-.03em;color:var(--text);text-decoration:none}
.brand__mark{width:34px;height:34px;border-radius:10px;background:linear-gradient(135deg,var(--accent),var(--accent-2));display:grid;place-items:center;color:var(--on-accent);font-size:1rem;font-weight:800}
.nav__links{display:flex;align-items:center;gap:.35rem;list-style:none;margin:0;padding:0}
.nav__links a{display:block;padding:.5rem .85rem;border-radius:999px;color:var(--muted);text-decoration:none;font-weight:500;font-size:.97rem;transition:color .2s,background .2s}
.nav__links a:hover,.nav__links a[aria-current="page"]{color:var(--text);background:var(--soft)}
.nav__cta{margin-left:.5rem}
.nav__links a.btn{color:var(--on-accent);padding:.6rem 1.1rem}
.nav__links a.btn:hover{background:var(--accent);color:var(--on-accent)}
.nav-toggle{display:none;background:none;border:1px solid var(--line);color:var(--text);width:44px;height:44px;border-radius:12px;cursor:pointer}
.nav-toggle span{display:block;width:18px;height:2px;background:currentColor;margin:4px auto;transition:transform .25s,opacity .25s}
@media (max-width:860px){
  .nav-toggle{display:block}
  .nav__links{position:absolute;left:0;right:0;top:100%;flex-direction:column;align-items:stretch;gap:.2rem;padding:1rem 1.25rem 1.5rem;background:var(--bg);border-bottom:1px solid var(--line);display:none}
  .nav__links.is-open{display:flex}
  .nav__links a{padding:.8rem 1rem}
  .nav__cta{margin:.5rem 0 0}
}

/* ---- buttons -------------------------------------------------------------- */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:.55rem;padding:.8rem 1.4rem;border-radius:calc(var(--radius) * .75);font-weight:650;font-size:1rem;text-decoration:none;border:1px solid transparent;cursor:pointer;font-family:inherit;transition:transform .2s,box-shadow .2s,background .2s,border-color .2s;line-height:1.2}
.btn:hover{transform:translateY(-2px);text-decoration:none}
.btn--primary{background:var(--accent);color:var(--on-accent);box-shadow:0 10px 28px -10px color-mix(in srgb,var(--accent) 80%,transparent)}
.btn--primary:hover{box-shadow:0 16px 34px -10px color-mix(in srgb,var(--accent) 90%,transparent)}
.btn--ghost{background:transparent;color:var(--text);border-color:var(--line)}
.btn--ghost:hover{border-color:var(--text);background:var(--soft)}
.btn--lg{padding:1rem 1.8rem;font-size:1.08rem}
.section--accent .btn--primary{background:var(--on-accent);color:var(--accent);box-shadow:none}
.section--accent .btn--ghost{color:inherit;border-color:color-mix(in srgb,currentColor 40%,transparent)}

/* ---- hero ----------------------------------------------------------------- */
.hero{position:relative;padding:clamp(3.5rem,8vw,7rem) 0 clamp(3rem,7vw,6rem);overflow:clip;isolation:isolate}
.hero::before{content:"";position:absolute;inset:-20% -10% auto -10%;height:90%;z-index:-1;
  background:radial-gradient(60% 60% at 18% 20%,color-mix(in srgb,var(--accent) 24%,transparent),transparent 70%),
             radial-gradient(50% 55% at 85% 10%,color-mix(in srgb,var(--accent-2) 22%,transparent),transparent 70%)}
.hero__grid{display:grid;grid-template-columns:1.1fr .9fr;gap:clamp(2rem,5vw,4rem);align-items:center}
.hero__copy .lead{margin:1.1rem 0 0}
.hero__actions{display:flex;flex-wrap:wrap;gap:.8rem;margin-top:2rem}
.badge-row{display:flex;flex-wrap:wrap;gap:.6rem 1.4rem;margin-top:2rem;color:var(--muted);font-size:.92rem}
.badge-row span::before{content:"✓";color:var(--accent);font-weight:800;margin-right:.45rem}
.hero__visual{position:relative}
@media (max-width:900px){.hero__grid{grid-template-columns:1fr}}

/* ---- cards ---------------------------------------------------------------- */
.card{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:clamp(1.3rem,2.4vw,2rem);transition:transform .3s,box-shadow .3s,border-color .3s;overflow:hidden}
.card:hover{transform:translateY(-4px);border-color:color-mix(in srgb,var(--accent) 45%,var(--line));box-shadow:0 22px 44px -26px rgba(0,0,0,.45)}
.card::after{content:"";position:absolute;inset:0;background:radial-gradient(260px circle at var(--mx,50%) var(--my,0%),color-mix(in srgb,var(--accent) 12%,transparent),transparent 70%);opacity:0;transition:opacity .3s;pointer-events:none}
.card:hover::after{opacity:1}
.card--flat{background:transparent}
.card--glow{border-color:color-mix(in srgb,var(--accent) 50%,var(--line));box-shadow:0 0 0 1px color-mix(in srgb,var(--accent) 30%,transparent),0 30px 60px -34px var(--accent)}
.card__icon{width:48px;height:48px;border-radius:14px;display:grid;place-items:center;margin-bottom:1.1rem;background:color-mix(in srgb,var(--accent) 14%,transparent);color:var(--accent)}
.card__icon svg{width:24px;height:24px}
.card__title{font-family:var(--font-display);font-size:1.25rem;font-weight:700;margin:0 0 .45rem;letter-spacing:-.02em}
.card__meta{font-size:.85rem;color:var(--muted);margin-bottom:.6rem}
.card p:last-child{margin-bottom:0}
.card__link{display:inline-flex;gap:.4rem;align-items:center;font-weight:650;text-decoration:none;margin-top:.8rem}
.card__link::after{content:"→";transition:transform .2s}
.card__link:hover::after{transform:translateX(4px)}
.feature-list{list-style:none;padding:0;margin:0 0 1.2rem}
.feature-list li{position:relative;padding-left:1.8rem;margin:.55rem 0}
.feature-list li::before{content:"";position:absolute;left:0;top:.35em;width:1.1rem;height:1.1rem;border-radius:50%;background:color-mix(in srgb,var(--accent) 16%,transparent) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23888' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M5 12l5 5L20 7'/%3E%3C/svg%3E") center/70% no-repeat}

/* ---- stats / steps -------------------------------------------------------- */
.stat-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1.5rem;text-align:center}
.stat__num{display:block;font-family:var(--font-display);font-weight:800;font-size:clamp(2.2rem,4.5vw,3.6rem);letter-spacing:-.04em;line-height:1;background:linear-gradient(135deg,var(--accent),var(--accent-2));-webkit-background-clip:text;background-clip:text;color:transparent}
.stat__label{display:block;margin-top:.55rem;color:var(--muted);font-size:.95rem}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:1.5rem;counter-reset:s}
.step{position:relative;padding-top:1rem}
.step__num{display:inline-grid;place-items:center;width:44px;height:44px;border-radius:50%;font-family:var(--font-display);font-weight:800;background:var(--accent);color:var(--on-accent);margin-bottom:1rem}
.step p{color:var(--muted)}

/* ---- social proof --------------------------------------------------------- */
.quote-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:1.5rem}
.quote{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:1.8rem}
.quote blockquote{margin:0 0 1.3rem;font-size:1.08rem;line-height:1.6}
.quote blockquote::before{content:"“";display:block;font-family:var(--font-display);font-size:3.2rem;line-height:.6;color:var(--accent);margin-bottom:.6rem}
.quote__who{display:flex;align-items:center;gap:.8rem;font-size:.93rem;color:var(--muted)}
.quote__who strong{display:block;color:var(--text)}
.avatar{width:42px;height:42px;border-radius:50%;background:linear-gradient(135deg,var(--accent),var(--accent-2));flex:none;display:grid;place-items:center;color:var(--on-accent);font-weight:700;font-size:.95rem}
.logo-row{display:flex;flex-wrap:wrap;justify-content:center;gap:1rem 3rem;color:var(--muted);font-family:var(--font-display);font-weight:700;font-size:1.15rem;opacity:.8}

/* ---- pricing -------------------------------------------------------------- */
.pricing{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1.5rem;align-items:stretch}
.plan{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:2rem;display:flex;flex-direction:column}
.plan--featured{border-color:var(--accent);box-shadow:0 30px 60px -34px var(--accent);transform:translateY(-8px);background:linear-gradient(180deg,color-mix(in srgb,var(--accent) 8%,var(--surface)),var(--surface))}
.plan .tag{align-self:flex-start;margin-bottom:.6rem}
.plan__price{font-family:var(--font-display);font-size:3rem;font-weight:800;letter-spacing:-.04em;margin:.4rem 0 1rem}
.plan__price small{font-size:1rem;font-weight:500;color:var(--muted);letter-spacing:0}
.plan__list{list-style:none;padding:0;margin:0 0 1.6rem;flex:1}
.plan__list li{padding:.5rem 0;border-bottom:1px solid var(--line)}
@media (max-width:620px){.plan--featured{transform:none}}

/* ---- faq / timeline ------------------------------------------------------- */
.faq{max-width:820px;margin-inline:auto}
.faq details{border-bottom:1px solid var(--line);padding:1.15rem 0}
.faq summary{cursor:pointer;font-family:var(--font-display);font-weight:650;font-size:1.15rem;list-style:none;display:flex;justify-content:space-between;gap:1rem;align-items:center}
.faq summary::-webkit-details-marker{display:none}
.faq summary::after{content:"+";font-size:1.7rem;line-height:1;color:var(--accent);transition:transform .25s}
.faq details[open] summary::after{transform:rotate(45deg)}
.faq details p{margin:.8rem 0 0;color:var(--muted)}
.timeline{position:relative;max-width:760px;margin-inline:auto;padding-left:2rem;border-left:2px solid var(--line)}
.timeline__item{position:relative;padding:0 0 2.2rem 1rem}
.timeline__item::before{content:"";position:absolute;left:calc(-2rem - 7px);top:.35rem;width:12px;height:12px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 5px color-mix(in srgb,var(--accent) 20%,transparent)}
.timeline__when{font-size:.85rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--accent)}

/* ---- gallery / media ------------------------------------------------------ */
.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:1rem}
.tile{border-radius:var(--radius);overflow:hidden;background:var(--soft);border:1px solid var(--line);aspect-ratio:4/3;position:relative;transition:transform .3s}
.tile:hover{transform:scale(1.02)}
.tile img,.tile svg{width:100%;height:100%;object-fit:cover}
.frame{border-radius:calc(var(--radius) * 1.2);overflow:hidden;border:1px solid var(--line);background:var(--surface);box-shadow:0 40px 80px -40px rgba(0,0,0,.5)}
.frame img,.frame svg{width:100%;height:auto}
.mock{border-radius:calc(var(--radius) * 1.1);border:1px solid var(--line);background:var(--surface);box-shadow:0 40px 80px -40px rgba(0,0,0,.55);overflow:hidden}
.mock__bar{display:flex;gap:6px;padding:.8rem 1rem;border-bottom:1px solid var(--line);background:var(--soft)}
.mock__bar::before,.mock__bar::after{content:"";width:11px;height:11px;border-radius:50%;background:#ff5f57}
.mock__bar::after{background:#28c840;box-shadow:17px 0 0 #febc2e;margin-left:0;order:3}
.mock__body{padding:1.4rem}

/* ---- cta / marquee -------------------------------------------------------- */
.cta-band{text-align:center;padding:clamp(3rem,7vw,5.5rem) clamp(1.5rem,5vw,4rem);border-radius:calc(var(--radius) * 1.6);background:linear-gradient(135deg,var(--accent),var(--accent-2));color:var(--on-accent);position:relative;overflow:hidden}
.cta-band h2{color:inherit}
.cta-band p{max-width:56ch;margin-inline:auto;opacity:.92}
.cta-band .btn--primary{background:var(--on-accent);color:var(--accent);box-shadow:none}
.cta-band .btn--ghost{color:inherit;border-color:color-mix(in srgb,currentColor 45%,transparent)}
.marquee{overflow:hidden;border-block:1px solid var(--line);padding:1.1rem 0;-webkit-mask:linear-gradient(90deg,transparent,#000 12%,#000 88%,transparent);mask:linear-gradient(90deg,transparent,#000 12%,#000 88%,transparent)}
.marquee__track{display:flex;gap:3rem;width:max-content;animation:marq 32s linear infinite;font-family:var(--font-display);font-weight:700;font-size:1.3rem;color:var(--muted)}
@keyframes marq{to{transform:translateX(-50%)}}

/* ---- forms ---------------------------------------------------------------- */
.form{display:grid;gap:1.1rem;background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:clamp(1.4rem,3vw,2.2rem)}
.field{display:grid;gap:.4rem}
.field label{font-weight:600;font-size:.93rem}
.field input,.field textarea,.field select{width:100%;padding:.85rem 1rem;border-radius:calc(var(--radius) * .6);border:1px solid var(--line);background:var(--bg);color:var(--text);font:inherit;transition:border-color .2s,box-shadow .2s}
.field input:focus,.field textarea:focus,.field select:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 4px color-mix(in srgb,var(--accent) 18%,transparent)}
.field textarea{min-height:140px;resize:vertical}
.form__note{font-size:.88rem;color:var(--muted);margin:0}
.form__ok{display:none;padding:1rem 1.2rem;border-radius:12px;background:color-mix(in srgb,var(--accent) 14%,transparent);border:1px solid color-mix(in srgb,var(--accent) 40%,transparent);font-weight:600}
.form.is-sent .form__ok{display:block}

/* ---- footer --------------------------------------------------------------- */
.site-footer{border-top:1px solid var(--line);padding:clamp(3rem,6vw,4.5rem) 0 2rem;background:var(--soft);margin-top:0}
.footer__grid{display:grid;grid-template-columns:1.5fr repeat(2,1fr);gap:2.5rem}
.footer__grid h4{font-size:.8rem;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-bottom:1rem}
.footer__grid ul{list-style:none;padding:0;margin:0}
.footer__grid li{margin:.5rem 0}
.footer__grid a{color:var(--text);text-decoration:none;opacity:.85}
.footer__grid a:hover{opacity:1;color:var(--accent)}
.footer__base{display:flex;flex-wrap:wrap;justify-content:space-between;gap:1rem;margin-top:3rem;padding-top:1.5rem;border-top:1px solid var(--line);color:var(--muted);font-size:.9rem}
@media (max-width:760px){.footer__grid{grid-template-columns:1fr 1fr}.footer__grid>:first-child{grid-column:1/-1}}

/* ---- motion --------------------------------------------------------------- */
.js .reveal{opacity:0;transform:translateY(22px);transition:opacity .8s cubic-bezier(.2,.7,.2,1),transform .8s cubic-bezier(.2,.7,.2,1)}
.js .reveal.in{opacity:1;transform:none}
.reveal-delay-1{transition-delay:.08s!important}.reveal-delay-2{transition-delay:.16s!important}.reveal-delay-3{transition-delay:.24s!important}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}.js .reveal{opacity:1;transform:none;transition:none}.marquee__track{animation:none}*{transition-duration:.01ms!important}}
"""


APP_JS = r"""
(function () {
  'use strict';
  var d = document, root = d.documentElement;
  root.classList.add('js');

  // header shadow + mobile nav
  var header = d.querySelector('.site-header');
  function onScroll() { if (header) header.classList.toggle('is-scrolled', window.scrollY > 8); }
  onScroll(); window.addEventListener('scroll', onScroll, { passive: true });
  var toggle = d.querySelector('.nav-toggle'), links = d.querySelector('.nav__links');
  if (toggle && links) {
    toggle.addEventListener('click', function () {
      var open = links.classList.toggle('is-open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    links.addEventListener('click', function (e) {
      if (e.target.tagName === 'A') { links.classList.remove('is-open'); toggle.setAttribute('aria-expanded', 'false'); }
    });
  }

  // scroll reveal (with a safety net so content can never stay hidden)
  var items = [].slice.call(d.querySelectorAll('.reveal'));
  function showAll() { items.forEach(function (el) { el.classList.add('in'); }); }
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
    }, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
    items.forEach(function (el) { io.observe(el); });
    setTimeout(showAll, 4000);
  } else { showAll(); }

  // count-up numbers
  var nums = [].slice.call(d.querySelectorAll('[data-count]'));
  function runCount(el) {
    var end = parseFloat(el.getAttribute('data-count')) || 0, suf = el.getAttribute('data-suffix') || '',
        pre = el.getAttribute('data-prefix') || '', dec = (String(end).split('.')[1] || '').length, t0 = null;
    function step(t) {
      if (t0 === null) t0 = t;
      var p = Math.min((t - t0) / 1400, 1), e = 1 - Math.pow(1 - p, 3);
      el.textContent = pre + (end * e).toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec }) + suf;
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }
  if ('IntersectionObserver' in window && nums.length) {
    var io2 = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { runCount(en.target); io2.unobserve(en.target); } });
    }, { threshold: 0.6 });
    nums.forEach(function (n) { io2.observe(n); });
  }

  // card spotlight follows the pointer
  d.addEventListener('pointermove', function (e) {
    var c = e.target.closest && e.target.closest('.card');
    if (!c) return;
    var r = c.getBoundingClientRect();
    c.style.setProperty('--mx', (e.clientX - r.left) + 'px');
    c.style.setProperty('--my', (e.clientY - r.top) + 'px');
  }, { passive: true });

  // demo forms never leave the page
  [].forEach.call(d.querySelectorAll('form[data-demo]'), function (f) {
    f.addEventListener('submit', function (e) { e.preventDefault(); f.classList.add('is-sent'); });
  });

  // marquee: duplicate its content once so the loop is seamless
  [].forEach.call(d.querySelectorAll('.marquee__track'), function (t) { t.innerHTML += t.innerHTML; });

  // footer year
  [].forEach.call(d.querySelectorAll('[data-year]'), function (el) { el.textContent = new Date().getFullYear(); });
})();
"""
