import base64
import os
import io

CANVAS_W = 1920
CANVAS_H = 2950

def get_base64_of_bin_file(bin_file):
    if not os.path.exists(bin_file):
        return ""
    with open(bin_file, 'rb') as f:
        data = f.read()
    return base64.b64encode(data).decode()

def _trim_transparent_png(path, max_size=(450, 450)):
    try:
        from PIL import Image
        img = Image.open(path).convert("RGBA")
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
        # Fix for html2canvas aliasing bug: don't force it to scale 1080p -> 200p
        img.thumbnail(max_size, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return get_base64_of_bin_file(path)

def get_team_logo_b64(team_name):
    import unicodedata
    normalized = unicodedata.normalize('NFKD', team_name.lower()).encode('ascii', 'ignore').decode('utf-8')
    normalized = normalized.replace(" ", "_").replace("-", "_")
    if normalized == "atletico":
        normalized = "atletico_mg"
    for path in [f"assets/teams/{normalized}.png",
                 f"assets/teams/{team_name.lower().replace(' ', '_')}.png"]:
        if os.path.exists(path):
            return _trim_transparent_png(path)
    return ""

# ─────────────────────────────────────────────────────── HTML helpers ──
def _render_result_circles(seq, side):
    """seq: oldest→newest. Arrow on OLDEST (furthest from shield), pointing toward shield."""
    if not seq:
        return '<div class="res-circles-block"></div>'
    if side == "away":
        display_seq = list(reversed(seq))   # newest-left, oldest-right
        arrow_idx   = len(display_seq) - 1  # oldest = rightmost
        arrow_char  = "&#9668;&#9668;"       # ◄◄ pointing left toward away shield
    else:
        display_seq = list(seq)             # oldest-left, newest-right
        arrow_idx   = 0                     # oldest = leftmost
        arrow_char  = "&#9658;&#9658;"       # ►► pointing right toward home shield

    html = '<div class="res-circles-block">'
    for i, item in enumerate(display_seq):
        arrow_vis = "visible" if i == arrow_idx else "hidden"
        html += (
            f'<div class="res-circle-wrap">'
            f'<div class="res-arrow" style="visibility:{arrow_vis}">{arrow_char}</div>'
            f'<div class="res-circle {item["css"]}">{item["code"]}</div>'
            f'</div>'
        )
    html += '</div>'
    return html

def _render_player_cards(players, theme_color):
    if not players:
        return '<div class="player-empty">—</div>'
    cards = ""
    for p in players:
        pos = "".join(
            f'<span class="sb spos">{s} {int(round(v))}</span>'
            for s, v in p["scouts_pos"].items() if v > 0
        )
        neg = "".join(
            f'<span class="sb sneg">{s} {int(round(v))}</span>'
            for s, v in p["scouts_neg"].items() if v > 0
        )
        pts   = f"{p['total_pts']:.1f}".replace('.', ',')
        media = f"{p['media_pts']:.2f}".replace('.', ',')
        bas   = f"{p['media_bas']:.2f}".replace('.', ',')
        cards += (
            f'<div class="player-card">'
            f'<div class="pname">{p["name"]}</div>'
            f'<div class="ppts">{pts}</div>'
            f'<div class="pstats">Média: {media} | Básica: {bas}</div>'
            f'<div class="pscouts">{pos}{neg}</div>'
            f'</div>'
        )
    return cards

def _render_comp_bars(ch, ca, num_matches):
    """Build comparison bar rows with per-metric color logic and gradient bars."""
    def fmti(v): return str(int(round(float(v))))
    def fmtf(v): return f"{float(v):.1f}".replace('.', ',')

    GREEN, RED = "#27ae60", "#c0392b"
    n = max(num_matches, 1)

    # ── metric definitions: (label, h_val, a_val, h_pct, a_pct, h_color, a_color, fmt_fn) ──
    specs = []

    # PONTOS
    max_pts = n * 3
    hp = min(ch["pontos"] / max_pts * 100, 100)
    ap = min(ca["pontos"] / max_pts * 100, 100)
    hc_p = GREEN if ch["pontos"] > max_pts * 0.5 else RED
    ac_p = GREEN if ca["pontos"] > max_pts * 0.5 else RED
    specs.append(("PONTOS", fmti(ch["pontos"]), fmti(ca["pontos"]), hp, ap, hc_p, ac_p))

    # MÉDIA GM
    hp = min(float(ch["media_gm"]) / 2.0 * 100, 100)
    ap = min(float(ca["media_gm"]) / 2.0 * 100, 100)
    hc_gm = GREEN if float(ch["media_gm"]) >= 1.0 else RED
    ac_gm = GREEN if float(ca["media_gm"]) >= 1.0 else RED
    specs.append(("MÉDIA GM", fmtf(ch["media_gm"]), fmtf(ca["media_gm"]), hp, ap, hc_gm, ac_gm))

    # MÉDIA GS (inverse: bigger bar = worse)
    hp = min(float(ch["media_gs"]) / 2.0 * 100, 100)
    ap = min(float(ca["media_gs"]) / 2.0 * 100, 100)
    hc_gs = GREEN if float(ch["media_gs"]) < 1.0 else RED
    ac_gs = GREEN if float(ca["media_gs"]) < 1.0 else RED
    specs.append(("MÉDIA GS", fmtf(ch["media_gs"]), fmtf(ca["media_gs"]), hp, ap, hc_gs, ac_gs))

    # SG
    hp = min(ch["sg"] / n * 100, 100)
    ap = min(ca["sg"] / n * 100, 100)
    hc_sg = GREEN if ch["sg"] > n * 0.5 else RED
    ac_sg = GREEN if ca["sg"] > n * 0.5 else RED
    specs.append(("SG", fmti(ch["sg"]), fmti(ca["sg"]), hp, ap, hc_sg, ac_sg))

    rows = ""
    for label, h_lbl, a_lbl, h_pct, a_pct, hc, ac in specs:
        # gradient: transparent at origin, opaque at tip
        h_grad = f"linear-gradient(to right, {hc}55, {hc})"
        a_grad = f"linear-gradient(to left,  {ac}55, {ac})"
        rows += (
            f'<div class="comp-row">'
            f'<span class="cval-badge" style="background:{hc}22;color:{hc};border:2px solid {hc}">{h_lbl}</span>'
            f'<div class="cbar-home"><div class="cbar" style="width:{h_pct:.0f}%;background:{h_grad}"></div></div>'
            f'<span class="cmetric">{label}</span>'
            f'<div class="cbar-away"><div class="cbar" style="width:{a_pct:.0f}%;background:{a_grad}"></div></div>'
            f'<span class="cval-badge" style="background:{ac}22;color:{ac};border:2px solid {ac}">{a_lbl}</span>'
            f'</div>'
        )
    return rows

# ──────────────────────────────────────────────────── main generator ──
def generate_html(match_info, placar_ref, team_home, team_away, color_theme,
                  data_home, data_away, seq_home, seq_away, is_mando_filter, num_matches,
                  seq_result_home=None, seq_result_away=None,
                  top_home=None, top_away=None,
                  comp_home=None, comp_away=None):

    bg_b64          = get_base64_of_bin_file("input/background_optimized.jpg")
    logo_tcc_b64    = _trim_transparent_png("input/logo_tcc.png", max_size=(400, 400))
    logo_branco_b64 = _trim_transparent_png("input/logo_tcc_branco.png", max_size=(600, 600))
    shield_home_b64 = get_team_logo_b64(team_home)
    shield_away_b64 = get_team_logo_b64(team_away)

    theme_colors = {
        "Verde":    "#2F7C56",
        "Amarelo":  "#C6A123",
        "Vermelho": "#9D2222",
    }
    TBC = theme_colors.get(color_theme, "#2F7C56")   # team box / theme color

    filter_text = "POR MANDO" if is_mando_filter else "GERAL"

    fr_b64 = get_base64_of_bin_file("assets/fonts/Decalotype-Regular.otf")
    fb_b64 = get_base64_of_bin_file("assets/fonts/Decalotype-Bold.otf")
    fk_b64 = get_base64_of_bin_file("assets/fonts/Decalotype-Black.otf")

    # ── seq rows ──────────────────────────────────────────────────────
    def render_seq_rows(seq, primary_team):
        sp = get_team_logo_b64(primary_team)
        out = ""
        for g in seq:
            ob = get_team_logo_b64(g['opponent'])
            rc = g['result']
            
            is_away = str(g.get("mando", "")).lower() in ["visitante", "fora"]
            if is_away:
                h_name, h_logo, h_g = g['opponent'], ob, g['opponent_goals']
                a_name, a_logo, a_g = primary_team, sp, g['team_goals']
            else:
                h_name, h_logo, h_g = primary_team, sp, g['team_goals']
                a_name, a_logo, a_g = g['opponent'], ob, g['opponent_goals']

            out += (
                f'<div class="seq-row">'
                f'<div class="seq-name home">{h_name}</div>'
                f'<div class="seq-shield"><div class="mini-circle"><img src="data:image/png;base64,{h_logo}" alt=""></div></div>'
                f'<div class="seq-score"><div class="result-box {rc}">{h_g}-{a_g}</div></div>'
                f'<div class="seq-shield"><div class="mini-circle"><img src="data:image/png;base64,{a_logo}" alt=""></div></div>'
                f'<div class="seq-name away">{a_name}</div>'
                f'</div>'
            )
        return out

    home_rows = render_seq_rows(seq_home, team_home)
    away_rows = render_seq_rows(seq_away, team_away)
    home_phrases_html = "".join(f"<li>{p}</li>" for p in data_home)
    away_phrases_html = "".join(f"<li>{p}</li>" for p in data_away)

    hcircles = _render_result_circles(seq_result_home or [], "home")
    acircles = _render_result_circles(seq_result_away or [], "away")

    home_cards = _render_player_cards(top_home or [], TBC)
    away_cards = _render_player_cards(top_away or [], TBC)

    _empty = {"pontos": 0, "media_gm": 0, "media_gs": 0, "sg": 0}
    comp_bars = _render_comp_bars(comp_home or _empty, comp_away or _empty, num_matches)

    # ── CSS ───────────────────────────────────────────────────────────
    css = f"""
@font-face {{ font-family:'Dec Regular'; src:url(data:font/opentype;base64,{fr_b64}); }}
@font-face {{ font-family:'Dec Bold';    src:url(data:font/opentype;base64,{fb_b64}); }}
@font-face {{ font-family:'Dec Black';   src:url(data:font/opentype;base64,{fk_b64}); }}

* {{ box-sizing:border-box; margin:0; padding:0; }}

html {{
    width:{CANVAS_W}px; height:{CANVAS_H}px; overflow:hidden;
}}
body {{
    font-family:'Dec Regular',Arial,sans-serif;
    width:{CANVAS_W}px; height:{CANVAS_H}px;
    background-image:url('data:image/jpeg;base64,{bg_b64}');
    background-size:cover; background-position:top center;
    display:flex; flex-direction:column; align-items:center;
    justify-content:space-between;
    padding:44px 40px 44px 40px;
    overflow:hidden;
    position:relative;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    text-rendering: optimizeLegibility;
}}
.border-overlay {{
    position:absolute; top:0; left:0;
    width:{CANVAS_W}px; height:{CANVAS_H}px;
    border:16px solid {TBC};
    box-sizing:border-box;
    pointer-events:none;
    z-index:9999;
}}

/* ── HEADER ── */
.header {{ width:1840px; display:flex; align-items:center; justify-content:center; gap:30px; }}
.header img {{ width:240px; height:auto; }}
.header h1 {{ font-family:'Dec Black',Arial,sans-serif; font-size:68px; color:#111; text-transform:uppercase; white-space:nowrap; }}

/* ── SCORE BOX ── */
.score-box {{
    width:1440px; background-color:{TBC}; border-radius:20px;
    padding:22px 40px 16px; display:flex; flex-direction:column; align-items:center;
}}
.score-main {{ display:flex; align-items:center; justify-content:center; gap:28px; }}
.shield-circle {{
    width:110px; height:110px; border-radius:50%; background:#FFF;
    filter:drop-shadow(0px 3px 8px rgba(0,0,0,0.45));
    display:flex; align-items:center; justify-content:center; flex-shrink:0; overflow:hidden;
}}
.shield-circle img {{ max-width:86%; max-height:86%; width:auto; height:auto; object-fit:contain; }}
.score-num {{ font-family:'Dec Black',Arial,sans-serif; font-size:120px; color:#FFF; line-height:1; }}
.score-label {{ font-family:'Dec Regular',Arial,sans-serif; font-size:25px; color:#FFF; letter-spacing:2px; margin-top:8px; }}

/* Result circles */
.res-circles-block {{ display:flex; align-items:flex-end; gap:10px; }}
.res-circle-wrap {{ display:flex; flex-direction:column; align-items:center; gap:3px; }}
.res-arrow {{ font-size:22px; color:#FFF; font-weight:bold; line-height:1; }}
.res-circle {{
    width:62px; height:62px; border-radius:50%;
    border:3px solid #FFFFFF;
    filter:drop-shadow(0px 2px 5px rgba(0,0,0,0.5));
    display:flex; align-items:center; justify-content:center;
    font-family:'Dec Black',Arial,sans-serif; font-size:26px; color:#FFF;
}}
.res-circle.win  {{ background:#4cd137 !important; }}
.res-circle.draw {{ background:#7f8c8d; }}
.res-circle.loss {{ background:#c0392b; }}

/* ── TEAM BOXES ── */
.main-row {{ width:1840px; display:flex; justify-content:space-between; gap:40px; }}
.team-box {{ flex:1; background-color:{TBC}; border-radius:20px; padding:35px 40px; color:#FFF; overflow:hidden; }}
.team-box-header {{
    display:flex; align-items:center; justify-content:space-between;
    background:#FFF; color:#111; border-radius:10px; padding:12px 24px; margin-bottom:28px;
}}
.team-box-header img {{ max-width:85px; max-height:85px; width:auto; height:auto; object-fit:contain; image-rendering: high-quality; }}
.team-box-header h2 {{ font-family:'Dec Black',Arial,sans-serif; font-size:34px; text-transform:uppercase; text-align:center; flex:1; margin:0 10px; }}
.phrases {{ list-style:none; font-size:30px; line-height:1.5; }}
.phrases li {{ font-family:'Dec Bold',Arial,sans-serif; font-weight:bold; text-transform:uppercase; margin-bottom:10px; text-shadow:1px 1px 3px rgba(0,0,0,0.6); }}

/* ── BOTTOM BAR ── */
.bottom-bar {{
    width:1840px; background:#000; border-radius:20px;
    border:3px solid #FFF; box-shadow:0 0 0 5px #000,0 0 0 8px #FFF;
    padding:28px 36px; display:flex; flex-direction:column; gap:20px;
}}
.bottom-header {{ display:flex; align-items:center; justify-content:center; gap:40px; }}
.bottom-header img {{ width:120px; height:auto; }}
.bottom-title {{ font-family:'Dec Black',Arial,sans-serif; font-size:42px; color:#FFF; text-transform:uppercase; }}
.bottom-content {{ display:flex; align-items:stretch; justify-content:space-between; gap:24px; }}

/* Destaques panel */
.destaques-panel {{ width:280px; display:flex; flex-direction:column; flex-shrink:0; border-radius:10px; overflow:hidden; background:#FFFFFF; padding:0 8px 8px 8px; gap:6px; }}
.destaques-title {{
    font-family:'Dec Black',Arial,sans-serif; font-size:22px; color:#111;
    text-align:center; text-transform:uppercase;
    background:#FFFFFF; padding:14px 12px 10px;
}}
.player-card {{
    padding:14px 16px;
    text-align:center;
    background:#14483a;
    border-radius:8px;
    flex:1;
}}
.player-card:last-child {{ border-radius:8px; }}
.pname {{ font-family:'Dec Black',Arial,sans-serif; font-size:15px; color:#FFF; text-transform:uppercase; }}
.ppts {{ font-family:'Dec Black',Arial,sans-serif; font-size:28px; color:#52c78a; line-height:1.2; }}
.pstats {{ font-family:'Dec Regular',Arial,sans-serif; font-size:13px; color:rgba(255,255,255,0.85); margin-bottom:5px; }}
.pscouts {{ display:flex; flex-wrap:wrap; gap:3px; justify-content:center; }}
.sb {{ font-size:12px; padding:2px 5px; border-radius:3px; font-family:'Dec Bold',Arial,sans-serif; }}
.spos {{ background:rgba(0,0,0,0.3); color:#A8EDBB; }}
.sneg {{ background:rgba(0,0,0,0.3); color:#FFB0B0; }}
.player-empty {{ color:#666; font-size:18px; text-align:center; padding:20px; }}


/* Sequence columns */
.seq-cols {{ flex:1; display:flex; gap:20px; align-items:center; }}
.seq-col {{ flex:1; background:#2F3542; border-radius:10px; border:2px solid #AAA; padding:18px; display:flex; flex-direction:column; justify-content:center; gap:10px; }}
.seq-row {{ display:flex; align-items:center; justify-content:center; font-size:24px; color:#FFF; font-family:'Dec Regular',Arial,sans-serif; border-bottom:1px solid #555; padding-bottom:8px; gap:6px; }}
.seq-row:last-child {{ border-bottom:none; padding-bottom:0; }}
.seq-name {{ flex:1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.seq-name.home {{ text-align:right; }}
.seq-name.away {{ text-align:left; }}
.seq-shield {{ width:50px; flex-shrink:0; display:flex; align-items:center; justify-content:center; }}
.mini-circle {{ width:46px; height:46px; border-radius:50%; background:#FFF; filter:drop-shadow(0px 2px 6px rgba(0,0,0,0.4)); display:flex; align-items:center; justify-content:center; overflow:hidden; }}
.seq-shield img {{ max-width:80%; max-height:80%; width:auto; height:auto; object-fit:contain; }}
.seq-score {{ width:90px; flex-shrink:0; text-align:center; }}
.result-box {{ display:inline-block; width:100%; padding:4px 0; border-radius:6px; font-family:'Dec Bold',Arial,sans-serif; font-size:20px; font-weight:bold; }}
.result-box.win  {{ background:#27ae60; }}
.result-box.draw {{ background:#7f8c8d; }}
.result-box.loss {{ background:#c0392b; }}

/* ── COMPARISON PANEL ── */
.comparison-panel {{
    width:1840px;
    background:transparent;
    border:2px solid #111;
    border-radius:20px;
    padding:40px 60px 50px;
}}
.comp-header {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:40px; }}
.comp-team {{ font-family:'Dec Black',Arial,sans-serif; font-size:54px; text-transform:uppercase; color:#111; }}
.comp-vs {{ font-family:'Dec Regular',Arial,sans-serif; font-size:36px; color:#444; }}
.comp-row {{ display:flex; align-items:center; gap:20px; margin-bottom:30px; }}
.cval {{ font-family:'Dec Black',Arial,sans-serif; font-size:38px; width:110px; flex-shrink:0; }}
.chome {{ color:#27ae60; text-align:right; }}
.caway {{ color:#c0392b; text-align:left; }}
.cbar-home {{ flex:1; height:52px; display:flex; justify-content:flex-end; }}
.cbar-away {{ flex:1; height:52px; display:flex; justify-content:flex-start; }}
.cbar {{ height:100%; border-radius:6px; }}
.cbar-home .cbar {{ border-radius:8px 0 0 8px; }}
.cbar-away .cbar {{ border-radius:0 8px 8px 0; }}
.cmetric {{ font-family:'Dec Bold',Arial,sans-serif; font-size:26px; color:#555; width:200px; flex-shrink:0; text-align:center; white-space:nowrap; }}
.cval-badge {{ font-family:'Dec Black',Arial,sans-serif; font-size:38px; width:110px; flex-shrink:0; text-align:center; border-radius:10px; padding:4px 10px; }}
.comp-legend {{ font-family:'Dec Regular',Arial,sans-serif; font-size:22px; color:#555; text-align:center; margin-top:16px; letter-spacing:1px; }}

/* ── FOOTER ── */
.footer {{
    width:1840px; height:88px; background:#1a5c2d;
    border:3px solid #FFF; border-radius:10px;
    display:flex; align-items:center; justify-content:center; gap:20px; flex-shrink:0;
}}
.footer img {{ height:70px; object-fit:contain; }}
.footer span {{ font-family:'Dec Black',Arial,sans-serif; font-size:40px; font-style:italic; color:#FFF; letter-spacing:1px; }}
"""

    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>{css}</style></head>
<body id="capture">
<div class="border-overlay"></div>

<!-- HEADER -->
<div class="header">
    <img src="data:image/png;base64,{logo_tcc_b64}" alt="TCC">
    <h1>ANÁLISE DO SEMÁFORO PREMIUM – {match_info}</h1>
</div>

<!-- SCORE BOX -->
<div class="score-box">
    <div class="score-main">
        {hcircles}
        <div class="shield-circle"><img src="data:image/png;base64,{shield_home_b64}" alt="{team_home}"></div>
        <div class="score-num">{placar_ref}</div>
        <div class="shield-circle"><img src="data:image/png;base64,{shield_away_b64}" alt="{team_away}"></div>
        {acircles}
    </div>
    <div class="score-label">PLACAR DE REFERÊNCIA</div>
</div>

<!-- TEAM PHRASE BOXES -->
<div class="main-row">
    <div class="team-box">
        <div class="team-box-header">
            <img src="data:image/png;base64,{shield_home_b64}" alt="">
            <h2>ÚLTIMOS {num_matches} JOGOS {filter_text}</h2>
            <img src="data:image/png;base64,{logo_tcc_b64}" alt="">
        </div>
        <ul class="phrases">{home_phrases_html}</ul>
    </div>
    <div class="team-box">
        <div class="team-box-header">
            <img src="data:image/png;base64,{shield_away_b64}" alt="">
            <h2>ÚLTIMOS {num_matches} JOGOS {filter_text}</h2>
            <img src="data:image/png;base64,{logo_tcc_b64}" alt="">
        </div>
        <ul class="phrases">{away_phrases_html}</ul>
    </div>
</div>

<!-- BOTTOM BAR: SEQUENCE + DESTAQUES -->
<div class="bottom-bar">
    <div class="bottom-header">
        <img src="data:image/png;base64,{logo_branco_b64}" alt="">
        <div class="bottom-title">SEQUÊNCIA DOS ÚLTIMOS {num_matches} JOGOS</div>
        <img src="data:image/png;base64,{logo_branco_b64}" alt="">
    </div>
    <div class="bottom-content">
        <div class="destaques-panel">
            <div class="destaques-title">DESTAQUES</div>
            {home_cards}
        </div>
        <div class="seq-cols">
            <div class="seq-col">{home_rows}</div>
            <div class="seq-col">{away_rows}</div>
        </div>
        <div class="destaques-panel">
            <div class="destaques-title">DESTAQUES</div>
            {away_cards}
        </div>
    </div>
</div>

<!-- COMPARISON PANEL -->
<div class="comparison-panel">
    <div class="comp-header">
        <span class="comp-team">{team_home}</span>
        <span class="comp-vs">VS</span>
        <span class="comp-team">{team_away}</span>
    </div>
    {comp_bars}
    <div class="comp-legend">GM – Gols Marcados &nbsp;|&nbsp; GS – Gols Sofridos</div>
</div>

<!-- FOOTER -->
<div class="footer">
    <img src="data:image/png;base64,{logo_branco_b64}" alt="">
    <span>MATERIAL EXCLUSIVO – TREINANDO CAMPEÕES DE CARTOLA</span>
</div>

</body>
</html>"""

    return html
