"""Look "frasco" (perfume shops): black, white and gold, serif titles and a bottle that fills up.

A black cover with gold and white letters, gold titles, main buttons, stamps and perfume. Two golds: a bright
one over black (``--fr-foil``) and a deep one for letters over white (``--fr-foil-ink``), so titles stay readable.
Goes on top of the shared layout (``theme.css``), so it only says what is different: a framed black
cover, a text selector, round line icons, the stamp card drawn
as a perfume bottle, a vertical list of steps and the prize as a ticket. Native selectors only.
"""

from __future__ import annotations

_BOTTLE_WHITE = (
    "url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0naHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmcnI"
    "HZpZXdCb3g9JzAgMCAyNCAyNCcgZmlsbD0nbm9uZScgc3Ryb2tlPScjRkZGRkZGJyBzdHJva2Utd2lkdGg9J"
    "zEuOScgc3Ryb2tlLWxpbmVqb2luPSdyb3VuZCc+PHJlY3QgeD0nMTAnIHk9JzIuMicgd2lkdGg9JzQnIGhla"
    "WdodD0nMy4yJyByeD0nLjYnLz48cGF0aCBkPSdNOC42IDUuNGg2Ljh2M0g4LjZ6Jy8+PHJlY3QgeD0nNScge"
    "T0nOC40JyB3aWR0aD0nMTQnIGhlaWdodD0nMTMuMicgcng9JzIuNicvPjxwYXRoIGQ9J004LjQgMTNoNy4yT"
    "TguNCAxNi42aDcuMicvPjwvc3ZnPg==')"
)
_BOTTLE_BLACK = (
    "url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0naHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmcnI"
    "HZpZXdCb3g9JzAgMCAyNCAyNCcgZmlsbD0nbm9uZScgc3Ryb2tlPScjMEIwQjBDJyBzdHJva2Utd2lkdGg9J"
    "zEuOScgc3Ryb2tlLWxpbmVqb2luPSdyb3VuZCc+PHJlY3QgeD0nMTAnIHk9JzIuMicgd2lkdGg9JzQnIGhla"
    "WdodD0nMy4yJyByeD0nLjYnLz48cGF0aCBkPSdNOC42IDUuNGg2Ljh2M0g4LjZ6Jy8+PHJlY3QgeD0nNScge"
    "T0nOC40JyB3aWR0aD0nMTQnIGhlaWdodD0nMTMuMicgcng9JzIuNicvPjxwYXRoIGQ9J004LjQgMTNoNy4yT"
    "TguNCAxNi42aDcuMicvPjwvc3ZnPg==')"
)

FRASCO = """
<style>
[data-testid="stApp"] { --fr-ink: #0B0B0C; --fr-mut: #55555B; --fr-line: #D9D9DE;
  --font-head: Georgia, "Times New Roman", "Noto Serif", serif; background: #fff; }
[data-testid="stApp"] :is(.sava-hero h1, .sava-hero h1 span, .sava-section, .sava-clientbar b, .sava-prize b, .sava-stephead b,
  .sava-codehead b, .sava-h, .sava-nudge b, .sava-kpi b, .sava-banner, .sava-win, .sava-result h3, .sava-result h3 span, .fr-count,
  .fr-intro p, .sava-flow-step b, .sava-flow-step i, .st-key-viewswitch p):not(#fr) { font-family: var(--font-head); }

/* ---------- header: the logo hangs from a black band over a white label ---------- */
.sava-hero { padding: 26px 18px 22px; gap: 14px; border: 1.5px solid var(--fr-ink); border-radius: 26px;
  color: var(--fr-ink); box-shadow: 0 14px 30px rgba(0,0,0,.09); }
.sava-hero::before { content: ""; position: absolute; left: calc(50% - 4px); top: 100px; width: 8px; height: 8px; opacity: 0;
  border-radius: 50%; color: rgba(255,255,255,.75); animation: fr-mist 5s ease-out 1s infinite;
  background: none; box-shadow: -92px -22px 0 0, -112px -44px 0 2px, -128px -10px 0 1px, -146px -34px 0 -1px, -160px -56px 0 1px,
    92px -22px 0 0, 112px -44px 0 2px, 128px -10px 0 1px, 146px -34px 0 -1px, 160px -56px 0 1px; }
.sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { position: relative; width: 176px; height: 176px; border: 5px solid #fff;
  border-radius: 50%; box-shadow: 0 0 0 1.5px var(--fr-ink), 0 14px 30px rgba(0,0,0,.24);
  animation: fr-spin 1.3s cubic-bezier(.22,1,.36,1) both; }
.sava-hero h1 { color: var(--fr-ink); font-size: 2.15rem; letter-spacing: 0; }
.sava-hero p { color: var(--fr-mut); font-weight: 500; }
.sava-hero .sava-eyebrow { display: flex; justify-content: center; padding: 0; margin: 0 0 8px; border: 0; background: none;
  color: var(--fr-ink); font-size: .78rem; letter-spacing: .26em; }
.sava-hero .sava-eyebrow::before, .sava-hero .sava-eyebrow::after { content: ""; width: 34px; height: 1.5px; background: var(--fr-ink); }

/* ---------- staff header: a white strip, logo on the left ---------- */
.sava-clientbar { justify-content: flex-start; padding: 12px 56px 12px 16px; border: 1.5px solid var(--fr-ink);
  background: #fff; box-shadow: none; }
.sava-clientbar img, .sava-clientbar i { width: 60px; height: 60px; border: 1.5px solid var(--fr-ink); }
.sava-clientbar b { color: var(--fr-ink); }
.sava-clientbar span { color: var(--fr-mut); }

/* ---------- selector: three words and a line, not a pill bar ---------- */
.st-key-viewswitch [data-testid="stButtonGroup"] > div { padding: 0; gap: 0; border: 0; border-radius: 0;
  border-bottom: 1.5px solid var(--fr-line); background: none; box-shadow: none; }
.st-key-viewswitch button, .st-key-viewswitch button:hover { border-radius: 0 !important; background: none; box-shadow: none; }
.st-key-viewswitch button p, .st-key-viewswitch button:hover p { color: var(--fr-mut); font-size: 1.02rem; font-weight: 600; }
.st-key-viewswitch button:hover p { color: var(--fr-ink); }
.st-key-viewswitch button[aria-checked="true"] { background: none !important; box-shadow: inset 0 -4px 0 var(--fr-ink); }
.st-key-viewswitch button[aria-checked="true"] p { color: var(--fr-ink) !important; font-weight: 800; }

/* ---------- shortcuts: round line icons with no box around ---------- */
.sava-quick[data-layout="row"] { margin: 6px 0 16px; }
.sava-quick[data-layout="row"] .sava-qa { padding: 4px 2px; gap: 8px; border: 0; background: none; box-shadow: none; }
.sava-quick[data-layout="row"] .sava-qa i, .sava-qa[data-k="whatsapp"] i, .sava-qa[data-in="1"] i { width: 58px; height: 58px;
  border: 1.5px solid var(--fr-ink); border-radius: 50%; background: #fff; color: var(--fr-ink); transition: background .2s, color .2s; }
.sava-quick[data-layout="row"] .sava-qa[data-k="pagar"] i, .sava-quick[data-layout="row"] .sava-qa:is(:hover, :focus-visible, :active) i {
  background: var(--fr-ink); color: #fff; }
.sava-quick[data-layout="row"] .sava-qa svg { width: 24px; height: 24px; }

/* ---------- titles on the left with a line that runs to the edge ---------- */
.sava-section { justify-content: flex-start; gap: 14px; margin: 26px 0 12px; font-size: 1.45rem; font-weight: 800; }
.sava-section::before { display: none; }
.sava-section::after { flex: 1; width: auto; height: 1.5px; border-radius: 0; background: var(--fr-ink); }

/* ---------- boxes, fields and buttons ---------- */
.sava-panel, [data-testid="stForm"], [data-testid="stMetric"], .sava-step, .sava-person, .sava-kpi, .sava-check-item,
.sava-rank-item, .sava-qr, .sava-nudge { border: 1.5px solid var(--fr-ink); border-radius: 22px; background: #fff;
  box-shadow: 0 10px 24px rgba(0,0,0,.07); }
.sava-panel::before, [data-testid="stForm"]::before { display: none; }
[data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"] {
  border: 2px dashed var(--fr-ink) !important; border-radius: 16px; }
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stNumberInputContainer"]:focus-within { border-style: solid !important; }
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-primary"]:hover { border-radius: 16px;
  background: linear-gradient(120deg, #0B0B0C, #3A3A3E 52%, #0B0B0C); box-shadow: 0 10px 22px rgba(0,0,0,.22); }
[data-testid^="stBaseButton-secondary"] { border: 1.5px solid var(--fr-ink); background: #fff; color: var(--fr-ink); }
[data-testid^="stBaseButton-secondary"]:hover { background: var(--fr-ink); color: #fff; }
.st-key-refreshbar [data-testid^="stBaseButton"] { border: 1.5px solid var(--fr-ink); background: #fff; color: var(--fr-ink); }
.sava-chip, .sava-fact, .sava-codehead i { background: #F1F1F3; color: var(--fr-ink); }
.sava-chip { border: 1.5px solid var(--fr-ink); }
.sava-stephead b, .sava-codehead b { font-size: 1.15rem; }
.st-key-codebox { border: 2px dashed var(--fr-ink); }
.sava-code-wrap { border: 2px solid var(--fr-ink); background: #fff; }
.sava-kpi::before { display: none; }
[data-testid="stTabs"] [role="tablist"] { padding: 0; gap: 0; border: 1.5px solid var(--fr-ink); border-radius: 14px; background: #fff;
  overflow: hidden; }
[data-testid="stTab"], [data-testid="stTab"][aria-selected="true"] { border-radius: 0; box-shadow: none; }
[data-testid="stTab"][aria-selected="true"] { background: var(--fr-ink); }
[data-testid="stTab"][aria-selected="true"] p { color: #fff; }

/* ---------- questions: a plain list with lines ---------- */
[data-testid="stExpander"] { border: 0; border-bottom: 1.5px solid var(--fr-line); border-radius: 0; background: none; box-shadow: none; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary > span { justify-content: flex-start; padding-left: 0; }

/* ---------- "Cómo sumo": one step under the other, joined by a line ---------- */
.sava-flow { padding: 0; border: 0; background: none; box-shadow: none; }
.sava-flow-bar { display: none; }
.sava-flow-steps { grid-template-columns: 1fr; gap: 0; }
[data-testid="stMarkdownContainer"] ol.sava-flow-steps li, .sava-flow-step, .sava-flow-step[data-state] { position: relative;
  display: grid; grid-template-columns: 54px 1fr; column-gap: 16px; min-height: 82px; align-content: start; padding: 0; border: 0; border-radius: 0; background: none;
  text-align: left; }
.sava-flow-step:not(:last-child)::before { content: ""; position: absolute; left: 26px; top: 54px; bottom: 0; width: 1.5px;
  background: var(--fr-ink); }
.sava-flow-step i, .sava-flow-step[data-state] i { grid-row: 1 / 3; width: 54px; height: 54px; margin: 0; font-size: 1.5rem;
  border: 1.5px solid var(--fr-ink); background: #fff; color: var(--fr-ink); animation: none; }
.sava-flow-step[data-state="now"] i, .sava-flow-step[data-state="done"] i { background: var(--fr-ink); color: #fff; }
.sava-flow-step b { padding-top: 6px; font-size: 1.12rem; }
.sava-flow-step small { font-size: .94rem; color: var(--fr-mut); }

/* ---------- the prize: a black ticket ---------- */
.sava-prize, .sava-prize[data-ready="1"] { padding: 18px 30px; border: 0; border-radius: 18px; color: #fff; box-shadow: none;
  background: radial-gradient(circle 13px at 0 50%, transparent 98%, var(--fr-ink)) left / 51% 100% no-repeat,
    radial-gradient(circle 13px at 100% 50%, transparent 98%, var(--fr-ink)) right / 51% 100% no-repeat; }
.sava-prize > i { width: 48px; height: 48px; border-radius: 50%; font-size: 0; background: #fff __BLACK__ center / 28px no-repeat; }
.sava-prize b { color: #fff; font-size: 1.12rem; }
.sava-prize small { color: #D9D9DE; }
.sava-prize-bar { background: rgba(255,255,255,.25); }
.sava-prize-bar span, .sava-prize[data-ready="1"] .sava-prize-bar span { background: #fff; }
.sava-prize-status, .sava-prize[data-ready="1"] .sava-prize-status { border-color: #fff; background: #fff; color: var(--fr-ink); }
.sava-nudge-bar span { background: var(--fr-ink); }
.sava-win, .sava-banner { color: #fff; border-radius: 22px; background: var(--fr-ink); box-shadow: 0 14px 30px rgba(0,0,0,.22); }
.sava-win small, .sava-banner small { color: #D9D9DE; }
.sava-confetti i:nth-child(n) { background: #fff; }
.sava-confetti i:nth-child(even) { background: #8A8A91; }

/* ---------- the bottle ---------- */
.fr-bottle { position: relative; flex: none; width: 132px; margin: 0 auto; }
.fr-bottle > span { display: block; margin: 0 auto; }
.fr-cap { width: 40px; height: 26px; border-radius: 6px 6px 2px 2px; background: linear-gradient(90deg, #0B0B0C, #55555B 45%, #0B0B0C); }
.fr-neck { width: 58px; height: 13px; border: 2.5px solid var(--fr-ink); border-bottom: 0; background: #fff; }
.fr-glass { position: relative; overflow: hidden; display: grid; place-items: center; height: 142px; border: 3px solid var(--fr-ink);
  border-radius: 24px; background: linear-gradient(100deg, #F5F5F6, #fff 40%, #EDEDF0); isolation: isolate;
  box-shadow: 0 16px 28px rgba(0,0,0,.16); }
.fr-liquid { position: absolute; left: 0; right: 0; bottom: 0; height: var(--pct); z-index: -1; background: linear-gradient(#3A3A3E, #0B0B0C);
  animation: fr-fill 1.8s cubic-bezier(.22,1,.36,1) .3s both; }
.fr-liquid::before { content: ""; position: absolute; left: -50%; top: -9px; width: 200%; height: 18px; border-radius: 50%;
  background: #3A3A3E; animation: fr-wave 3.6s ease-in-out infinite; }
.fr-glass img { width: 84px; height: 84px; border-radius: 50%; box-shadow: 0 0 0 1.5px var(--fr-ink); }
.fr-puff { position: absolute; left: calc(50% - 3px); top: 10px; width: 6px; height: 6px; border-radius: 50%; opacity: 0; color: #B9B9C0;
  box-shadow: -34px -2px 0 -1px, -48px -12px 0 1px, -58px 6px 0 0, -72px -6px 0 -1px,
    34px -2px 0 -1px, 48px -12px 0 1px, 58px 6px 0 0, 72px -6px 0 -1px; animation: fr-mist 3.6s ease-out 2s infinite; }
.fr-bottle > .fr-puff { margin: 0; }
.fr-intro { display: flex; align-items: center; gap: 22px; margin: 4px 0 16px; padding: 14px 6px; }
.fr-intro p, [data-testid="stMarkdownContainer"] .fr-intro p { flex: 1; margin: 0; font-size: 1.42rem; line-height: 1.3; font-weight: 700;
  color: var(--fr-ink); }
.fr-intro .fr-bottle { margin: 0 0 0 10px; }
.fr-intro .fr-liquid { animation: fr-demo 7s ease-in-out infinite; }
.fr-card { margin: 8px 0 16px; padding: 22px 18px 18px; border: 1.5px solid var(--fr-ink); border-radius: 26px; background: #fff;
  box-shadow: inset 0 0 0 6px #fff, inset 0 0 0 7px var(--fr-line), 0 14px 30px rgba(0,0,0,.09); }
.fr-top { display: flex; align-items: center; justify-content: center; gap: 30px; }
.fr-top .fr-bottle { margin: 0; }
.fr-info { text-align: left; color: var(--fr-ink); }
.fr-info > * { display: block; }
.fr-holder { font-size: .95rem; font-weight: 600; color: var(--fr-mut); }
.fr-count { font-size: 4.2rem; line-height: 1; font-weight: 800; }
.fr-unit { font-size: .82rem; font-weight: 700; letter-spacing: .26em; text-transform: uppercase; }
[data-testid="stMarkdownContainer"] ol.fr-seals, .fr-seals { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px; max-width: calc(var(--cols, 5) * 66px); margin: 20px auto 16px;
  padding: 0; list-style: none; }
[data-testid="stMarkdownContainer"] ol.fr-seals li, .fr-seals li { display: grid; place-items: center; width: 54px; height: 54px; margin: 0;
  padding: 0; border: 2px dashed #8A8A91; border-radius: 50%; font-weight: 800; color: #6B6B72; }
[data-testid="stMarkdownContainer"] ol.fr-seals li[data-state="next"] { border-color: var(--fr-ink); color: var(--fr-ink);
  animation: fr-beat 1.8s ease-in-out infinite; }
[data-testid="stMarkdownContainer"] ol.fr-seals li[data-state="filled"] { border: 2px solid var(--fr-ink); font-size: 0;
  background: var(--fr-ink) __WHITE__ center / 30px no-repeat; }
[data-testid="stMarkdownContainer"] ol.fr-seals li[data-new="1"] { animation: fr-stamp .7s cubic-bezier(.2,1.3,.4,1) .3s both; }
.fr-reward, [data-testid="stMarkdownContainer"] p.fr-reward { margin: 0; padding: 14px 12px 4px; border-top: 1.5px dashed var(--fr-ink);
  text-align: center; font-weight: 700; color: var(--fr-ink); }
.fr-reward span { display: block; margin-bottom: 2px; font-size: .76rem; letter-spacing: .22em; text-transform: uppercase; color: var(--fr-mut); }

/* ---------- gold and depth ---------- */
[data-testid="stApp"] { --fr-gold: #B8892B;
  --fr-foil: linear-gradient(115deg, #8A6A1F, #E9CF86 28%, #B8892B 50%, #F6E7B4 72%, #A67C22);
  --fr-foil-ink: linear-gradient(100deg, #7A5A14, #B0842A 30%, #7A5A14 55%, #A87B1E 80%, #7A5A14);
  --fr-coin: linear-gradient(135deg, #D2A64A, #F8EBC0 38%, #D9B256 62%, #B98C30); --fr-deep: #7A5A14;
  --fr-lift: 0 1px 2px rgba(0,0,0,.08), 0 8px 18px rgba(0,0,0,.08), 0 22px 44px rgba(0,0,0,.09);
  background: radial-gradient(900px 520px at 50% -120px, #EFEDE8, transparent 70%), linear-gradient(#FCFBF9, #F4F3F0); }
.sava-hero { padding: 34px 26px 32px; border: 2px solid transparent; box-shadow: 0 18px 40px rgba(0,0,0,.34);
  background: radial-gradient(330px 250px at 50% 112px, rgba(199,154,59,.34), transparent 72%) padding-box,
    linear-gradient(150deg, #1C1C20, #0B0B0C 46%, #17171A) padding-box, var(--fr-foil) border-box; }
.sava-hero::after { content: ""; position: absolute; inset: 9px; border: 1px solid rgba(233,207,134,.55); border-radius: 18px;
  background: none; pointer-events: none; }
.sava-hero::before { color: #E9CF86; }
.sava-hero p { color: #fff; }
.sava-hero .sava-eyebrow { color: #fff; }
[data-testid="stApp"] :is(.sava-hero h1, .sava-clientbar b, .sava-prize b, .sava-win b, .sava-banner b):not(#fr) {
  background: linear-gradient(100deg, #D2A64A, #F8EBC0 35%, #D2A64A 60%, #F3DFA0 85%, #C79A3B) 0 0 / 200% 100%;
  -webkit-background-clip: text; background-clip: text; color: transparent; }
.sava-hero h1 span { color: inherit; }
.sava-hero h1 { font-size: 2.5rem; filter: drop-shadow(0 2px 6px rgba(0,0,0,.6)); animation: fr-shine 7s ease-in-out infinite; }
[data-testid="stApp"] :is(.sava-section, .sava-stephead b, .sava-codehead b, .sava-h, .sava-nudge b, .sava-kpi b, .sava-flow-step b,
  .fr-count, .fr-intro p):not(#fr) { background: var(--fr-foil-ink) 0 0 / 300px 100%; -webkit-background-clip: text; background-clip: text;
  color: transparent; }
.sava-hero .sava-hero-logo { isolation: isolate; overflow: visible; }
.sava-hero-logo img { border-radius: 50%; }
.sava-hero .sava-hero-logo::before { content: ""; position: absolute; inset: -9px; z-index: -1; border-radius: 50%;
  background: conic-gradient(#8A6A1F, #F6E7B4 12%, #B8892B 25%, #8A6A1F 40%, #F6E7B4 55%, #B8892B 70%, #E9CF86 85%, #8A6A1F);
  animation: fr-turn 14s linear infinite; }
.sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { box-shadow: 0 18px 34px rgba(0,0,0,.34); }
.sava-hero .sava-eyebrow::before, .sava-hero .sava-eyebrow::after { height: 2px; background: var(--fr-foil); }
.sava-clientbar { border: 2px solid transparent; box-shadow: var(--fr-lift);
  background: linear-gradient(120deg, #1C1C20, #0B0B0C) padding-box, var(--fr-foil) border-box; }
.sava-clientbar span { color: #fff; }
.sava-clientbar img, .sava-clientbar i { border: 2px solid #C79A3B; }

.st-key-viewswitch button[aria-checked="true"] { position: relative; box-shadow: none; }
.st-key-viewswitch button[aria-checked="true"]::after { content: ""; position: absolute; left: 12%; right: 12%; bottom: 0; height: 3px;
  border-radius: 3px; background: var(--fr-foil); }
.st-key-viewswitch button[aria-checked="true"] p { color: var(--fr-deep) !important; }
.sava-quick[data-layout="row"] .sava-qa i, .sava-qa[data-k="whatsapp"] i, .sava-qa[data-in="1"] i { border: 2px solid transparent;
  color: #F0D78F; background: linear-gradient(160deg, #3A3A3E, #0B0B0C) padding-box, var(--fr-foil) border-box; box-shadow: 0 8px 16px rgba(0,0,0,.24); }
.sava-quick[data-layout="row"] .sava-qa[data-k="pagar"] i, .sava-quick[data-layout="row"] .sava-qa:is(:hover, :focus-visible, :active) i {
  color: #0B0B0C; background: var(--fr-coin) border-box; }
.sava-section::after { height: 3px; background: linear-gradient(90deg, #C79A3B, #EBD9A8); }

.sava-panel, [data-testid="stForm"], [data-testid="stMetric"], .sava-step, .sava-person, .sava-kpi, .sava-check-item,
.sava-rank-item, .sava-qr, .sava-nudge { border: 1.5px solid #D9BB6C; background: linear-gradient(#fff, #FDFAF2); box-shadow: var(--fr-lift); }
[data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"] { border: 1.5px solid #A67C22 !important;
  box-shadow: inset 0 2px 5px rgba(0,0,0,.07); }
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stNumberInputContainer"]:focus-within {
  border-color: var(--fr-gold) !important; box-shadow: 0 0 0 3px rgba(199,154,59,.22); }
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-primary"]:hover { border: 2px solid transparent;
  background: var(--fr-coin) border-box; box-shadow: inset 0 1px 0 rgba(255,255,255,.6), 0 10px 22px rgba(138,106,31,.38); }
[data-testid^="stBaseButton-primary"] :is(p, span), [data-testid^="stBaseButton-primary"]:hover :is(p, span) { color: #0B0B0C; }
[data-testid^="stBaseButton-primary"]::after { background: linear-gradient(115deg, transparent 34%, rgba(255,255,255,.6) 50%, transparent 66%); }
[data-testid="stFormSubmitButton"] [data-testid^="stBaseButton-primary"] { animation: none; }
[data-testid^="stBaseButton-secondary"] { border: 1.5px solid #C79A3B; box-shadow: 0 4px 10px rgba(0,0,0,.07); }
[data-testid^="stBaseButton-secondary"]:hover { border-color: #C79A3B; }
.st-key-refreshbar [data-testid^="stBaseButton"] { border: 1.5px solid #C79A3B; }
.st-key-codebox { border: 1.5px dashed #C79A3B; background: #fff; box-shadow: var(--fr-lift); }
.sava-chip { border-color: #C79A3B; background: #FBF4E0; }
.sava-code-wrap { border: 2px solid transparent; background: linear-gradient(#fff, #fff) padding-box, var(--fr-foil) border-box; box-shadow: var(--fr-lift); }
[data-testid="stTab"][aria-selected="true"] { box-shadow: inset 0 -3px 0 #C79A3B; }
[data-testid="stTab"][aria-selected="true"] p { color: #F0D78F; }
[data-testid="stTabs"] [role="tablist"] { border-color: #C79A3B; }
[data-testid="stExpander"] { border-bottom-color: #E3CC93; }
[data-testid="stExpander"] summary svg { color: #A67C22; }

.sava-flow-step:not(:last-child)::before { background: linear-gradient(#C79A3B, #EBD9A8); }
.sava-flow-step i, .sava-flow-step[data-state] i { border: 2px solid transparent; color: #F0D78F; box-shadow: 0 8px 16px rgba(0,0,0,.22);
  background: linear-gradient(160deg, #3A3A3E, #0B0B0C) padding-box, var(--fr-foil) border-box; }
.sava-flow-step[data-state="now"] i, .sava-flow-step[data-state="done"] i { color: #0B0B0C;
  background: var(--fr-coin) border-box; }
.sava-prize, .sava-prize[data-ready="1"] { position: relative; filter: drop-shadow(0 12px 18px rgba(0,0,0,.24)); }
.sava-prize > i { background: __BLACK__ center / 28px no-repeat, var(--fr-coin); }
.sava-prize-bar span, .sava-prize[data-ready="1"] .sava-prize-bar span, .sava-prize-status,
.sava-prize[data-ready="1"] .sava-prize-status { border-color: transparent; background: var(--fr-coin); }
.sava-prize::after { content: ""; position: absolute; inset: 7px 20px; border: 1px solid rgba(233,207,134,.75); border-radius: 12px; pointer-events: none; }
.sava-win, .sava-banner { border: 1.5px solid transparent;
  background: radial-gradient(320px 120px at 50% 0, #3A3A3E, #0B0B0C 80%) padding-box, var(--fr-foil) border-box; }
.sava-confetti i:nth-child(even) { background: #E9CF86; }
.sava-win, .sava-banner { color: #F0D78F; }
.sava-win small, .sava-banner small { color: #fff; }
.sava-nudge-bar { box-shadow: inset 0 1px 3px rgba(0,0,0,.18); }
.sava-nudge-bar span { background: linear-gradient(90deg, #8A6A1F, #E9CF86 60%, #C79A3B); }

.fr-cap { position: relative; box-shadow: inset 0 0 0 1px rgba(0,0,0,.35);
  background: linear-gradient(90deg, #7A5C17, #F6E7B4 32%, #C79A3B 55%, #8A6A1F); }
.fr-neck { border-color: #0B0B0C; background: linear-gradient(90deg, #DAD8D2, #fff 40%, #C9C6BE); }
.fr-glass { border: 3px solid #0B0B0C; background: linear-gradient(100deg, #E9E7E2, #fff 38%, #DEDBD4);
  box-shadow: 0 0 0 1.5px #C79A3B, 0 20px 30px rgba(0,0,0,.26), inset 0 -10px 18px rgba(0,0,0,.12); }
.fr-glass::after { content: ""; position: absolute; left: 9px; top: 12px; bottom: 16px; width: 10px; border-radius: 10px;
  background: linear-gradient(rgba(255,255,255,.75), rgba(255,255,255,.12)); }
.fr-liquid { background: linear-gradient(90deg, #A67C22, #E9CF86 38%, #C79A3B 62%, #8A6A1F); }
.fr-liquid::before { background: #EBD08A; box-shadow: 0 -2px 0 #FBF1CF; }
.fr-glass img { box-shadow: 0 0 0 3px #0B0B0C, 0 6px 14px rgba(0,0,0,.35); }
.fr-puff { color: #D9BB6C; }
.fr-card { border: 0; background: linear-gradient(#fff, #FAF9F6); box-shadow: inset 0 0 0 2px #C79A3B, inset 0 0 0 8px #fff, inset 0 0 0 9px #DDBF78, var(--fr-lift); }
[data-testid="stMarkdownContainer"] ol.fr-seals li { box-shadow: inset 0 2px 5px rgba(0,0,0,.08); }
[data-testid="stMarkdownContainer"] ol.fr-seals li[data-state="next"] { border-color: #C79A3B; }
[data-testid="stMarkdownContainer"] ol.fr-seals li[data-state="filled"] { border-color: transparent; box-shadow: 0 6px 12px rgba(0,0,0,.24);
  background: __BLACK__ center / 28px no-repeat, var(--fr-coin) border-box; }
[data-testid="stMarkdownContainer"] ol.fr-seals[data-seal] li { width: 62px; height: 62px; }
[data-testid="stMarkdownContainer"] ol.fr-seals[data-seal] { max-width: calc(var(--cols, 5) * 74px); }
[data-testid="stMarkdownContainer"] ol.fr-seals[data-seal] li[data-state="filled"] { border: 3px solid transparent;
  background: var(--seal) center / cover no-repeat padding-box, var(--fr-coin) border-box; }
.fr-reward, [data-testid="stMarkdownContainer"] p.fr-reward { border-top-color: #C79A3B; }
.fr-reward span { color: var(--fr-deep); }
@keyframes fr-shine { 50% { background-position: 100% 0; } }
@keyframes fr-turn { to { transform: rotate(360deg); } }

@keyframes fr-fill { from { height: 0; } }
@keyframes fr-demo { 0%, 8% { height: 6%; } 22%, 28% { height: 28%; } 42%, 48% { height: 52%; } 62%, 68% { height: 76%; }
  82%, 94% { height: 100%; } 100% { height: 6%; } }
@keyframes fr-wave { 50% { transform: translateX(12%) rotate(1.5deg); } }
@keyframes fr-mist { 0% { opacity: 0; transform: scale(.55); } 18% { opacity: .9; } 55%, 100% { opacity: 0; transform: scale(1.25); } }
@keyframes fr-spin { from { opacity: 0; transform: rotate(-160deg) scale(.6); } }
@keyframes fr-beat { 50% { transform: scale(1.08); } }
@keyframes fr-stamp { from { opacity: 0; transform: scale(2.1) rotate(-28deg); } }

@media (max-width: 640px) {
  .sava-hero { padding: 30px 22px 28px; }
  .sava-hero::before { top: 96px; }
  .sava-hero-logo, .sava-hero-logo:not(.sava-bird-wrap) { width: 152px; height: 152px; }
  .sava-hero h1 { font-size: 2.05rem; line-height: 1.12; }
  .sava-hero p { font-size: 1rem; }
  .st-key-viewswitch button p, .st-key-viewswitch button:hover p { font-size: .96rem; }
  .sava-quick[data-layout="row"] .sava-qa i, .sava-qa[data-k="whatsapp"] i, .sava-qa[data-in="1"] i { width: 54px; height: 54px; }
  .sava-section { margin: 20px 0 10px; font-size: 1.35rem; }
  .fr-intro { gap: 16px; }
  .fr-intro p, [data-testid="stMarkdownContainer"] .fr-intro p { font-size: 1.22rem; }
  .fr-top { gap: 24px; }
}
</style>
""".replace("__BLACK__", _BOTTLE_BLACK).replace("__WHITE__", _BOTTLE_WHITE)
