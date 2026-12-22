"""Semáforo Premium — mesma identidade visual do Semáforo do Instagram (papel, verde-escuro, dourado,
Protest Strike + Barlow Condensed, escudos em círculo branco). Mesmos blocos e mesmos dados de antes.
Assinatura de generate_html igual à do renderer antigo: o app.py não precisa mudar."""
import base64
import io
import os
import re
import html as _html
import unicodedata

CANVAS_W = 1920
CANVAS_H = 2950

_AQUI = os.path.dirname(os.path.abspath(__file__))


def _p(*partes):
    return os.path.join(_AQUI, *partes)


def get_base64_of_bin_file(bin_file):
    caminho = bin_file if os.path.isabs(bin_file) else _p(bin_file)
    if not os.path.exists(caminho):
        return ""
    with open(caminho, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _slug(nome):
    s = unicodedata.normalize("NFKD", str(nome).lower()).encode("ascii", "ignore").decode()
    s = s.replace(" ", "_").replace("-", "_")
    return {"atletico": "atletico_mg", "athletico": "athletico_pr", "bragantino": "red_bull_bragantino"}.get(s, s)


def _arquivo_escudo(time):
    s = _slug(time)
    for pasta in ("teams_iguais", "teams"):
        for nome in (s, str(time).lower().replace(" ", "_")):
            c = _p("assets", pasta, f"{nome}.png")
            if os.path.exists(c):
                return c
    return None


# ajuste fino por escudo (escala, desloc. x, desloc. y) — igual ao Semáforo do Instagram
AJUSTE_ESCUDO = {"athletico_pr": (1.05, 0.0, 0.0)}
_CACHE = {}


def escudo(time, lado=360):
    """Escudo pronto para o círculo branco: centrado pelo próprio desenho, com a mesma folga na borda."""
    chave = (time, lado)
    if chave in _CACHE:
        return _CACHE[chave]
    p = _arquivo_escudo(time)
    if not p:
        return ""
    try:
        import numpy as np
        from PIL import Image
        im = Image.open(p).convert("RGBA")
        a = np.asarray(im)[..., 3]
        ys, xs = np.where(a > 30)
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        cx = (x0 + x1) / 2.0
        # contorno do escudo (pontos mais à esquerda/direita de cada linha) — sem depender do OpenCV
        borda = []
        for yy in range(int(y0), int(y1) + 1, max(1, (int(y1) - int(y0)) // 300)):
            lin = np.where(a[yy] > 30)[0]
            if len(lin):
                borda += [(lin[0], yy), (lin[-1], yy)]
        hc = np.array(borda, dtype=np.float64)
        # altura do centro: a que deixa a mesma folga em volta (escudos com bico descem um pouco)
        cands = np.linspace(y0, y1, 121)
        dist = [np.max(np.hypot(hc[:, 0] - cx, hc[:, 1] - c)) for c in cands]
        cy = float(cands[int(np.argmin(dist))])
        r_env = float(min(dist))
        esc = min(0.74 * lado / np.sqrt(float(len(xs))), 0.415 * lado / r_env, 0.88 * lado / max(x1 - x0, y1 - y0))
        k, dx, dy = AJUSTE_ESCUDO.get(os.path.splitext(os.path.basename(p))[0], (1.0, 0.0, 0.0))
        esc *= k
        cx -= dx * lado / esc
        cy -= dy * lado / esc
        peq = im.resize((max(1, round(im.width * esc)), max(1, round(im.height * esc))), Image.LANCZOS)
        tela = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
        tela.alpha_composite(peq, (round(lado / 2 - cx * esc), round(lado / 2 - cy * esc)))
        buf = io.BytesIO()
        tela.save(buf, format="PNG")
        out = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        out = "data:image/png;base64," + get_base64_of_bin_file(p)
    _CACHE[chave] = out
    return out


def get_team_logo_b64(team_name):
    """Compatibilidade com o código antigo (retorna só o base64)."""
    e = escudo(team_name)
    return e.split(",", 1)[1] if e else ""


def _logo(path, alt=600):
    try:
        from PIL import Image
        im = Image.open(_p(path)).convert("RGBA")
        bb = im.getbbox()
        if bb:
            im = im.crop(bb)
        im.thumbnail((alt, alt), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ""


def _fonte(nome, arquivo, fmt):
    b = get_base64_of_bin_file(os.path.join("assets", "fonts", arquivo))
    return f"@font-face {{ font-family:'{nome}'; src:url(data:font/{fmt};base64,{b}); }}" if b else ""


def _num(v, casas=1):
    try:
        f = float(v)
    except Exception:
        return str(v)
    if abs(f - round(f)) < 1e-9:
        return str(int(round(f)))
    return f"{f:.{casas}f}".replace(".", ",")


def _circulos(seq, lado):
    """V/E/D do mais antigo para o mais recente; a seta fica no mais antigo e aponta para o escudo."""
    if not seq:
        return ""
    itens = list(seq) if lado == "home" else list(reversed(seq))
    seta_i = 0 if lado == "home" else len(itens) - 1
    seta = "&#9658;" if lado == "home" else "&#9668;"
    out = '<div class="ved">'
    for i, it in enumerate(itens):
        vis = "visible" if i == seta_i else "hidden"
        out += (f'<div class="ved-it"><span class="ved-seta" style="visibility:{vis}">{seta}</span>'
                f'<span class="ved-c {it.get("css", "")}">{_html.escape(str(it.get("code", "")))}</span></div>')
    return out + "</div>"


def _seq(seq, time):
    if not seq:
        return '<div class="vazio">Sem jogos no filtro</div>'
    out = ""
    for g in seq:
        fora = str(g.get("mando", "")).lower() in ("visitante", "fora")
        if fora:
            hn, hg, an, ag = g["opponent"], g["opponent_goals"], time, g["team_goals"]
        else:
            hn, hg, an, ag = time, g["team_goals"], g["opponent"], g["opponent_goals"]
        out += (f'<div class="sq-row">'
                f'<div class="sq-dt">{_html.escape(str(g.get("date", "")))}</div>'
                f'<div class="sq-n h">{_html.escape(hn)}</div>'
                f'<div class="mini"><img src="{escudo(hn, 120)}"></div>'
                f'<div class="sq-pl {g.get("result", "")}">{hg}-{ag}</div>'
                f'<div class="mini"><img src="{escudo(an, 120)}"></div>'
                f'<div class="sq-n a">{_html.escape(an)}</div>'
                f'</div>')
    return out


def _jogadores(lista):
    if not lista:
        return '<div class="vazio">Sem dados</div>'
    out = ""
    for i, p in enumerate(lista, 1):
        pos = "".join(f'<span class="tk pos">{s} {int(round(v))}</span>' for s, v in p.get("scouts_pos", {}).items() if v > 0)
        neg = "".join(f'<span class="tk neg">{s} {int(round(v))}</span>' for s, v in p.get("scouts_neg", {}).items() if v > 0)
        pts = f'{float(p["total_pts"]):.1f}'.replace(".", ",")
        med = f'{float(p["media_pts"]):.2f}'.replace(".", ",")
        bas = f'{float(p["media_bas"]):.2f}'.replace(".", ",")
        out += (f'<div class="jg">'
                f'<div class="jg-ord pt">{i}</div>'
                f'<div class="jg-meio"><div class="jg-nome">{_html.escape(p["name"])}</div>'
                f'<div class="jg-meta">Média {med} · Básica {bas}</div>'
                f'<div class="jg-sc">{pos}{neg}</div></div>'
                f'<div class="jg-pts pt">{pts}</div>'
                f'</div>')
    return out


def _barras(ch, ca, n):
    n = max(int(n or 1), 1)
    VERDE, VERM = "31,130,72", "192,62,52"
    specs = []
    mp = n * 3
    specs.append(("PONTOS", ch["pontos"], ca["pontos"], mp, lambda v: v > mp * 0.5, 0))
    specs.append(("MÉDIA GM", ch["media_gm"], ca["media_gm"], 2.0, lambda v: float(v) >= 1.0, 1))
    specs.append(("MÉDIA GS", ch["media_gs"], ca["media_gs"], 2.0, lambda v: float(v) < 1.0, 1))
    specs.append(("SG", ch["sg"], ca["sg"], n, lambda v: v > n * 0.5, 0))
    out = ""
    for nome, hv, av, mx, bom, cas in specs:
        def barra(v, lado):
            pct = max(4.0, min(float(v) / mx * 100, 100)) if mx else 4.0
            c = VERDE if bom(v) else VERM
            grad = f"linear-gradient(to {'left' if lado == 'h' else 'right'}, rgba({c},.95), rgba({c},.35))"
            txt = _num(v, cas)
            v_html = f'<span class="cb-v pt" style="color:rgb({c})">{txt}</span>'
            f_html = f'<div class="cb-fill" style="width:{pct * 0.82:.0f}%;background:{grad}"></div>'
            return f'<div class="cb {lado}">' + (v_html + f_html if lado == "h" else f_html + v_html) + '</div>'
        out += (f'<div class="cmp-row">{barra(hv, "h")}<div class="cmp-lab">{nome}</div>{barra(av, "a")}</div>')
    return out


def generate_html(match_info, placar_ref, team_home, team_away, color_theme,
                  data_home, data_away, seq_home, seq_away, is_mando_filter, num_matches,
                  seq_result_home=None, seq_result_away=None,
                  top_home=None, top_away=None,
                  comp_home=None, comp_away=None, cabecalho="C"):
    paper = get_base64_of_bin_file(os.path.join("input", "papel-amassado.jpg"))
    logo = _logo(os.path.join("input", "logo_tcc.png"), 500)
    logo_b = _logo(os.path.join("input", "logo_tcc_branco.png"), 400)
    sinal = {"Verde": "green", "Amarelo": "yellow", "Vermelho": "red"}.get(color_theme, "green")
    luz = {"green": "#2FB463", "yellow": "#F2BE2E", "red": "#E0402F"}[sinal]
    wash = {"green": "rgba(47,180,99,.20)", "yellow": "rgba(242,190,46,.24)", "red": "rgba(224,64,47,.18)"}[sinal]
    filtro = "POR MANDO" if is_mando_filter else "GERAIS"
    n = num_matches
    m = re.match(r"\s*(\d+)\s*[xX×-]\s*(\d+)\s*$", placar_ref or "")
    placar = (f'<span>{m.group(1)}</span><span class="px">x</span><span>{m.group(2)}</span>' if m
              else _html.escape(placar_ref or ""))
    rodada = re.sub(r"\s*\(.*\)", "", str(match_info)).strip().upper()
    luz_esc1, luz_esc2 = {"green": ("#1F6B45", "#124A2F"), "yellow": ("#C9A126", "#A58015"), "red": ("#B0302A", "#86201C")}[sinal]
    vazio = {"pontos": 0, "media_gm": 0, "media_gs": 0, "sg": 0}

    def frases(lst):
        # só as frases de resultado e gols (sem chutes, finalizações e ambas marcam)
        fora = ("chute", "finaliza", "ambas marcam")
        ok = [f for f in (lst or []) if not any(x in str(f).lower() for x in fora)]
        def realce(t):
            return re.sub(r"(\d+(?:,\d+)?)", r'<b class="pt">\1</b>', _html.escape(str(t)), count=1)
        return "".join(f"<li>{realce(f)}</li>" for f in ok)

    css = _fonte("PS", "Decalotype-Black.otf", "opentype") + _fonte("BC", "Decalotype-Bold.otf", "opentype") + \
        _fonte("BS", "Decalotype-SemiBold.otf", "opentype") + _fonte("BM", "Decalotype-Medium.otf", "opentype") + f"""
* {{ box-sizing:border-box; margin:0; padding:0; }}
html, body {{ width:{CANVAS_W}px; height:{CANVAS_H}px; overflow:hidden; }}
body {{ position:relative; font-family:'BM',Arial,sans-serif; color:#14201B; -webkit-font-smoothing:antialiased;
  background:#F1EEE6 url('data:image/jpeg;base64,{paper}') center/cover; }}
.pt {{ font-family:'PS',Impact,sans-serif; font-weight:400; text-transform:uppercase; letter-spacing:.012em; }}
.lab {{ font-family:'BC',Arial,sans-serif; text-transform:uppercase; letter-spacing:.1em; }}
.f1 {{ position:absolute; inset:34px; border:5px solid #0F3D28; border-radius:10px; }}
.f2 {{ position:absolute; inset:50px; border:2px solid #C8952A; border-radius:5px; }}
#capture {{ position:absolute; inset:84px 90px 76px; display:flex; flex-direction:column; justify-content:space-between; }}

.header {{ display:flex; align-items:center; justify-content:space-between; padding-bottom:20px; border-bottom:2px solid rgba(200,149,42,.6); }}
.brand {{ display:flex; align-items:center; gap:30px; }}
.brand img {{ height:132px; }}
.eyebrow {{ font-size:27px; color:#C8952A; margin-bottom:6px; }}
.title {{ font-size:100px; line-height:.95; white-space:nowrap; color:#0F3D28; }}
.hside {{ display:flex; align-items:center; gap:26px; }}
.chip {{ font-size:40px; color:#0F3D28; padding:14px 24px; white-space:nowrap; text-align:center; line-height:1.05; border:4px solid #0F3D28; line-height:1; }}
.lights {{ display:flex; flex-direction:column; gap:9px; padding:12px 11px; border:4px solid #0F3D28; border-radius:32px; }}
.dot {{ width:36px; height:36px; border-radius:50%; border:3px solid rgba(15,61,40,.35); }}
.dot.on {{ border:none; }}
.dot.on.red {{ background:radial-gradient(circle at 38% 34%,#FF9A88,#E0402F 55%,#A9241A); box-shadow:0 0 28px 6px rgba(224,64,47,.55); }}
.dot.on.yellow {{ background:radial-gradient(circle at 38% 34%,#FFE59A,#F2BE2E 55%,#B9850F); box-shadow:0 0 28px 6px rgba(242,190,46,.55); }}
.dot.on.green {{ background:radial-gradient(circle at 38% 34%,#9CF0BC,#2FB463 55%,#1A7A40); box-shadow:0 0 28px 6px rgba(47,180,99,.55); }}

.hero {{ position:relative; display:grid; grid-template-columns:1fr auto 1fr; align-items:center; padding:30px 40px 26px;
  background:radial-gradient(1000px 380px at 50% 0%, {wash}, transparent 72%), rgba(255,255,255,.4);
  border:2px solid #D8CFB6; box-shadow:0 10px 0 rgba(20,32,27,.05); }}
.hero:before {{ content:''; position:absolute; left:0; right:0; top:0; height:10px; background:{luz}; }}
.tb {{ display:flex; flex-direction:column; align-items:center; gap:12px; }}
.shield {{ width:190px; height:190px; border-radius:50%; background:#FFFDF6; border:5px solid #0F3D28;
  box-shadow:0 14px 30px rgba(0,0,0,.12); overflow:hidden; }}
.shield img {{ width:100%; height:100%; display:block; }}
.tn {{ font-size:58px; line-height:1; color:#0F3D28; white-space:nowrap; }}
.ved {{ display:flex; gap:12px; }}
.ved-it {{ display:flex; flex-direction:column; align-items:center; }}
.ved-seta {{ font-size:22px; color:#C8952A; line-height:1; height:24px; }}
.ved-c {{ width:58px; height:58px; border-radius:50%; display:flex; align-items:center; justify-content:center;
  font-family:'PS',Impact,sans-serif; font-size:30px; color:#fff; box-shadow:0 4px 0 rgba(0,0,0,.12); }}
.ved-c.win {{ background:#2E8F57; }} .ved-c.draw {{ background:#8A958F; }} .ved-c.loss {{ background:#C9372C; }}
.hc {{ display:flex; flex-direction:column; align-items:center; gap:8px; min-width:420px; }}
.score {{ display:flex; align-items:center; gap:36px; font-size:200px; line-height:.88; color:#0F3D28; }}
.px {{ font-family:'BC',Arial,sans-serif; font-size:80px; color:#8A958F; text-transform:lowercase; }}
.slab {{ font-size:27px; color:#5A6B62; }}

.st {{ display:flex; align-items:center; gap:28px; font-size:32px; color:#C8952A; margin:20px 0 16px; white-space:nowrap; }}
.st:before, .st:after {{ content:''; flex:1; height:2px; background:linear-gradient(90deg, transparent, rgba(200,149,42,.75)); }}
.st:after {{ background:linear-gradient(90deg, rgba(200,149,42,.75), transparent); }}
.dois {{ display:grid; grid-template-columns:1fr 1fr; gap:28px; }}
.fb {{ background:rgba(255,255,255,.42); border:2px solid #D8CFB6; border-top:9px solid #0F3D28; padding:20px 32px 22px; }}
.fbh {{ display:flex; align-items:center; gap:18px; margin-bottom:18px; }}
.fbh .bol {{ width:78px; height:78px; border-radius:50%; background:#FFFDF6; border:3px solid #0F3D28; overflow:hidden; flex-shrink:0; }}
.fbh .bol img {{ width:100%; height:100%; display:block; }}
.fbh h3 {{ font-size:50px; line-height:1; color:#0F3D28; }}
.fbh .sub {{ font-size:24px; color:#C8952A; margin-top:4px; }}
.fl {{ list-style:none; display:flex; flex-direction:column; }}
.fl li b {{ font-weight:400; font-size:42px; color:#0F3D28; display:inline-block; min-width:0; padding:0 3px; line-height:1; vertical-align:-3px; }}
.fl li {{ padding-top:8px !important; padding-bottom:8px !important; border-bottom:2px dashed rgba(200,149,42,.35); }}
.fl li:last-child {{ border-bottom:none; }}
.fl li {{ font-family:'BC',Arial,sans-serif; text-transform:uppercase; font-size:32px; line-height:1.15; padding-left:34px; position:relative; }}
.fl li:before {{ content:''; position:absolute; left:4px; top:24px; width:14px; height:14px; background:#C8952A; transform:rotate(45deg); }}

.pan {{ background:linear-gradient(160deg,#164A31,#0F3D28); color:#F4EFE1; padding:18px 30px; box-shadow:0 9px 0 rgba(0,0,0,.14); }}
.pan.esc {{ background:linear-gradient(160deg,#26292D,#141618); box-shadow:0 9px 0 rgba(0,0,0,.18); }}
.panh {{ display:flex; align-items:center; gap:14px; padding-bottom:12px; margin-bottom:4px; border-bottom:2px solid rgba(232,190,85,.45); }}
.panh .bol {{ width:56px; height:56px; border-radius:50%; background:#FFFDF6; overflow:hidden; }}
.panh .bol img {{ width:100%; height:100%; display:block; }}
.panh span {{ font-size:30px; color:#E8BE55; }}
.sq-row {{ display:grid; grid-template-columns:78px minmax(0,1fr) 56px 120px 56px minmax(0,1fr); align-items:center; gap:14px;
  padding:12px 0; border-bottom:1px solid rgba(244,239,225,.14); }}
.sq-row:last-child {{ border-bottom:none; }}
.sq-dt {{ font-family:'BC',Arial,sans-serif; font-size:24px; color:rgba(244,239,225,.55); }}
.sq-n {{ font-family:'BC',Arial,sans-serif; font-size:31px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.sq-n.h {{ text-align:right; }}
.mini {{ width:56px; height:56px; border-radius:50%; background:#FFFDF6; overflow:hidden; }}
.mini img {{ width:100%; height:100%; display:block; }}
.sq-pl {{ text-align:center; padding:8px 0; font-family:'PS',Impact,sans-serif; font-size:38px; color:#fff; }}
.sq-pl.win {{ background:#2E8F57; }} .sq-pl.draw {{ background:#8A958F; }} .sq-pl.loss {{ background:#C9372C; }}

.jg {{ display:grid; grid-template-columns:56px 1fr auto; align-items:center; gap:18px; padding:11px 0;
  border-bottom:1px solid rgba(244,239,225,.14); }}
.jg:last-child {{ border-bottom:none; }}
.jg-ord {{ width:52px; height:52px; border-radius:50%; border:3px solid #E8BE55; color:#E8BE55; font-size:28px;
  display:flex; align-items:center; justify-content:center; }}
.jg-nome {{ font-family:'BC',Arial,sans-serif; font-size:40px; line-height:1; text-transform:uppercase; }}
.jg-meta {{ font-family:'BC',Arial,sans-serif; font-size:23px; letter-spacing:.06em; text-transform:uppercase; color:rgba(244,239,225,.62); margin:4px 0 4px; }}
.jg-sc {{ display:flex; flex-wrap:wrap; gap:4px 16px; }}
.tk {{ font-family:'BC',Arial,sans-serif; font-size:26px; }}
.tk.pos {{ color:#7BE0A3; }} .tk.neg {{ color:#FF8A7A; }}
.jg-pts {{ font-size:62px; color:#E8BE55; line-height:1; }}
.vazio {{ font-family:'BC',Arial,sans-serif; font-size:30px; color:rgba(244,239,225,.7); text-align:center; padding:24px; }}

.cmp {{ background:rgba(255,255,255,.42); border:2px solid #D8CFB6; padding:22px 36px 22px; }}
.cmp-top {{ display:grid; grid-template-columns:1fr 380px 1fr; align-items:center; margin-bottom:8px; }}
.cmp-top .t {{ display:flex; align-items:center; gap:16px; font-size:50px; color:#0F3D28; }}
.cmp-top .t.a {{ justify-content:flex-end; }}
.cmp-top .t .bol {{ width:72px; height:72px; border-radius:50%; background:#FFFDF6; border:3px solid #0F3D28; overflow:hidden; }}
.cmp-top .t .bol img {{ width:100%; height:100%; display:block; }}
.cmp-top .vs {{ text-align:center; font-size:30px; color:#C8952A; }}
.cmp-row {{ display:grid; grid-template-columns:1fr 380px 1fr; align-items:center; margin:11px 0; }}
.cb {{ position:relative; height:56px; display:flex; align-items:center; }}
.cb.h {{ justify-content:flex-end; }}
.cb-fill {{ height:100%; }}
.cb-v {{ font-size:48px; line-height:1; padding:0 16px; }}
.cmp-lab {{ font-family:'BC',Arial,sans-serif; font-size:30px; color:#0F3D28; text-align:center; letter-spacing:.05em; line-height:1.05; padding:0 18px; }}

.cmp-leg {{ font-family:'BM',Arial,sans-serif; font-size:24px; color:#5A6B62; text-align:center; margin-top:10px; }}
/* B: painel verde-escuro, escudos com aro dourado */
.cabB {{ background:radial-gradient(900px 380px at 50% 0%, {wash}, transparent 70%), linear-gradient(160deg,#1A5639,#0F3D28); border:none; box-shadow:0 12px 0 rgba(0,0,0,.14); }}
.cabB .shield {{ border:7px solid #C8952A; box-shadow:0 0 0 5px #FFFDF6, 0 18px 36px rgba(0,0,0,.35); }}
.cabB .tn, .cabB .score {{ color:#F4EFE1; }} .cabB .slab {{ color:#E8BE55; }} .cabB .px {{ color:#E8BE55; }}

.cabB .ved-c, .cabC .ved-c {{ box-shadow:0 0 0 4px #FFFDF6; }}
/* C: painel na cor do jogo, como o Premium antigo */
.cabC {{ background:linear-gradient(160deg, {luz_esc1}, {luz_esc2}); border:none; box-shadow:0 12px 0 rgba(0,0,0,.14); }}
.cabC:before {{ background:#C8952A; }}
.cabC .shield {{ border:7px solid #FFFDF6; box-shadow:0 0 0 4px #C8952A, 0 18px 36px rgba(0,0,0,.3); }}
.cabC .tn, .cabC .score {{ color:#fff; text-shadow:0 4px 12px rgba(0,0,0,.25); }} .cabC .slab, .cabC .px {{ color:rgba(255,255,255,.85); }}
.cabC .ved-seta {{ color:#fff; }}
/* D: duelo — escudos gigantes apagados ao fundo, placar numa placa verde */
.cabD {{ overflow:hidden; }}
.cabD .fantasma {{ position:absolute; top:-60px; width:620px; height:620px; opacity:.09; }}
.cabD .fantasma.h {{ left:-120px; }} .cabD .fantasma.a {{ right:-120px; }}
.cabD .shield {{ border:7px solid {luz}; box-shadow:0 0 0 4px #FFFDF6, 0 16px 32px rgba(0,0,0,.18); position:relative; }}
.cabD .hc {{ background:linear-gradient(160deg,#1A5639,#0F3D28); padding:26px 50px 20px; border-radius:24px; position:relative; box-shadow:0 10px 0 rgba(0,0,0,.14); }}
.cabD .score {{ color:#F4EFE1; }} .cabD .slab, .cabD .px {{ color:#E8BE55; }}
.cabD .tb {{ position:relative; }}
.footer {{ display:flex; align-items:center; justify-content:center; gap:26px; background:linear-gradient(160deg,#164A31,#0F3D28);
  padding:16px 0; border-top:5px solid #C8952A; }}
.footer img {{ height:70px; }}
.footer span {{ font-size:42px; color:#F4EFE1; }}
.footer b {{ color:#E8BE55; font-weight:400; }}
"""

    fant = (f'<img class="fantasma h" src="{escudo(team_home)}"><img class="fantasma a" src="{escudo(team_away)}">'
            if cabecalho == "D" else "")

    def bol(t, lado=160):
        return f'<div class="bol"><img src="{escudo(t, lado)}"></div>'

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>{css}</style></head>
<body>
<div class="f1"></div><div class="f2"></div>
<div id="capture">
  <div class="header">
    <div class="brand"><img src="{logo}">
      <div class="title pt">Análise do Semáforo</div></div>
    <div class="hside"><div class="chip pt">Premium<br>{_html.escape(rodada)}</div>
      <div class="lights"><span class="dot {'on red' if sinal == 'red' else ''}"></span>
      <span class="dot {'on yellow' if sinal == 'yellow' else ''}"></span>
      <span class="dot {'on green' if sinal == 'green' else ''}"></span></div></div>
  </div>

  <div class="hero cab{cabecalho}">
    {fant}<div class="tb"><div class="shield"><img src="{escudo(team_home)}"></div>
      <div class="tn pt">{_html.escape(team_home)}</div>{_circulos(seq_result_home, 'home')}</div>
    <div class="hc"><div class="score pt">{placar}</div><div class="slab lab">Placar de referência</div></div>
    <div class="tb"><div class="shield"><img src="{escudo(team_away)}"></div>
      <div class="tn pt">{_html.escape(team_away)}</div>{_circulos(seq_result_away, 'away')}</div>
  </div>

  <div class="dois">
    <div class="fb"><div class="fbh">{bol(team_home)}<div><h3 class="pt">{_html.escape(team_home)}</h3>
      <div class="sub lab">Últimos {n} jogos {filtro}</div></div></div><ul class="fl">{frases(data_home)}</ul></div>
    <div class="fb"><div class="fbh">{bol(team_away)}<div><h3 class="pt">{_html.escape(team_away)}</h3>
      <div class="sub lab">Últimos {n} jogos {filtro}</div></div></div><ul class="fl">{frases(data_away)}</ul></div>
  </div>

  <div><div class="st lab">Sequência dos últimos {n} jogos {filtro.lower()}</div>
  <div class="dois">
    <div class="pan esc">{_seq(seq_home, team_home)}</div>
    <div class="pan esc">{_seq(seq_away, team_away)}</div>
  </div></div>

  <div><div class="st lab">Destaques · quem mais pontuou nos últimos {n} jogos {filtro.lower()}</div>
  <div class="dois">
    <div class="pan"><div class="panh">{bol(team_home, 120)}<span class="lab">{_html.escape(team_home)}</span></div>{_jogadores(top_home)}</div>
    <div class="pan"><div class="panh">{bol(team_away, 120)}<span class="lab">{_html.escape(team_away)}</span></div>{_jogadores(top_away)}</div>
  </div></div>

  <div class="cmp">
    <div class="cmp-top"><div class="t pt">{bol(team_home, 160)}{_html.escape(team_home)}</div>
      <div class="vs lab">Frente a frente</div>
      <div class="t a pt">{_html.escape(team_away)}{bol(team_away, 160)}</div></div>
    {_barras(comp_home or vazio, comp_away or vazio, n)}
    <div class="cmp-leg">GM — Gols Marcados &nbsp;|&nbsp; GS — Gols Sofridos &nbsp;|&nbsp; SG — Jogos sem sofrer gol</div>
  </div>

  <div class="footer"><img src="{logo_b}"><span class="pt">Material exclusivo · <b>Treinando Campeões de Cartola</b></span></div>
</div>
</body></html>"""
