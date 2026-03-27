import pandas as pd
import numpy as np
import datetime

def load_data(file):
    df = pd.read_excel(file, sheet_name="Por jogo")
    
    # Padronizar colunas que vieram com nomes diferentes (Case Sensitive etc)
    rename_map = {
        "Data": "DATA", "Time": "TIME", "Adversário": "ADVERSÁRIO",
        "PosReal": "POSREAL", "Mand": "MANDO"
    }
    df = df.rename(columns=rename_map)
    
    # Padronização de nomes de clubes (divergências entre Planilha e as Rodadas)
    team_name_map = {
        "Atlético-MG": "Atlético",
    }
    if "TIME" in df.columns:
        df["TIME"] = df["TIME"].replace(team_name_map)
    if "ADVERSÁRIO" in df.columns:
        df["ADVERSÁRIO"] = df["ADVERSÁRIO"].replace(team_name_map)
    
    # A REGRA DE OURO: Ordenar por Data cronologicamente
    df["DATA"] = pd.to_datetime(df["DATA"], errors="coerce")
    df = df.dropna(subset=["DATA"]).sort_values(by="DATA", ascending=False)
    
    return df

def get_team_matches(df, team, is_home=None, limit=5):
    """
    Retorna uma lista (ou dataframe) das últimas `limit` partidas distintas do time.
    Se is_home=True, filtra apenas jogos onde MANDO == 'Mandante' ou 'Casa'.
    Se is_home=False, filtra apenas jogos onde MANDO == 'Visitante' ou 'Fora'.
    """
    team_df = df[df["TIME"] == team].copy()

    if is_home is not None:
        if is_home:
            mask = team_df["MANDO"].str.lower().isin(["mandante", "casa"])
        else:
            mask = team_df["MANDO"].str.lower().isin(["visitante", "fora"])
        team_df = team_df[mask]

    # Obtém as combinações únicas de (DATA, ADVERSÁRIO) do ponto de vista deste time
    matches = team_df[["DATA", "ADVERSÁRIO", "MANDO"]].drop_duplicates().sort_values(by="DATA", ascending=False)
    return matches.head(limit)

def extract_match_score(df, match_date, team_1, team_2):
    """
    GF = G_time1 + GC_time2
    GA = G_time2 + GC_time1
    """
    df_day = df[df["DATA"] == match_date]
    
    t1_players = df_day[df_day["TIME"] == team_1]
    t2_players = df_day[df_day["TIME"] == team_2]
    
    g_1 = t1_players["G"].sum() if "G" in t1_players.columns else 0
    gc_1 = t1_players["GC"].sum() if "GC" in t1_players.columns else 0
    
    g_2 = t2_players["G"].sum() if "G" in t2_players.columns else 0
    gc_2 = t2_players["GC"].sum() if "GC" in t2_players.columns else 0
    
    team_1_gf = g_1 + gc_2
    team_2_gf = g_2 + gc_1
    
    return team_1_gf, team_2_gf

def extract_team_shots(df_players):
    """
    Chutes = FF + FT + FD + G
    Chutes a Gol = FD + G
    """
    cols = ["FF", "FT", "FD", "G"]
    for c in cols:
        if c not in df_players.columns:
            df_players[c] = 0
            
    chutes = df_players["FF"].sum() + df_players["FT"].sum() + df_players["FD"].sum() + df_players["G"].sum()
    chutes_gol = df_players["FD"].sum() + df_players["G"].sum()
    
    return chutes, chutes_gol

def calculate_team_phrases(df, team, is_home=None, num_matches=3):
    matches = get_team_matches(df, team, is_home=is_home, limit=num_matches)

    if matches.empty:
        return {
            "venceu": 0, "jogos": num_matches,
            "gols_marcados": 0, "media_gols_marcados": 0.0,
            "gols_sofridos": 0, "media_gols_sofridos": 0.0,
            "jogos_marcou": 0, "jogos_sofreu": 0,
            "media_chutes_conquistados": 0.0, "media_chutes_cedidos": 0.0,
            "media_chutes_gol_conquistados": 0.0, "media_chutes_gol_cedidos": 0.0,
            "ambas_marcam": 0
        }

    num_matches_found = len(matches)

    venceu = 0
    gols_marcados = 0
    gols_sofridos = 0
    jogos_marcou = 0
    jogos_sofreu = 0
    ambas_marcam = 0

    total_chutes_conquistados = 0
    total_chutes_cedidos = 0
    total_chutes_gol_conquistados = 0
    total_chutes_gol_cedidos = 0

    for _, match in matches.iterrows():
        match_date = match["DATA"]
        opponent = match["ADVERSÁRIO"]

        # --- PLACAR E GOLS ---
        tg, og = extract_match_score(df, match_date, team, opponent)

        if tg > og:
            venceu += 1

        gols_marcados += tg
        gols_sofridos += og

        if tg > 0:
            jogos_marcou += 1
        if og > 0:
            jogos_sofreu += 1

        if tg > 0 and og > 0:
            ambas_marcam += 1

        # --- CHUTES ---
        t_players = df[(df["DATA"] == match_date) & (df["TIME"] == team) & (df["ADVERSÁRIO"] == opponent)].copy()
        o_players = df[(df["DATA"] == match_date) & (df["TIME"] == opponent) & (df["ADVERSÁRIO"] == team)].copy()

        t_chutes, t_chutes_gol = extract_team_shots(t_players)
        o_chutes, o_chutes_gol = extract_team_shots(o_players)

        total_chutes_conquistados += t_chutes
        total_chutes_cedidos += o_chutes
        total_chutes_gol_conquistados += t_chutes_gol
        total_chutes_gol_cedidos += o_chutes_gol

    return {
        "venceu": venceu,
        "jogos": num_matches_found,
        "gols_marcados": gols_marcados,
        "media_gols_marcados": gols_marcados / num_matches_found,
        "gols_sofridos": gols_sofridos,
        "media_gols_sofridos": gols_sofridos / num_matches_found,
        "jogos_marcou": jogos_marcou,
        "jogos_sofreu": jogos_sofreu,
        "media_chutes_conquistados": total_chutes_conquistados / num_matches_found,
        "media_chutes_cedidos": total_chutes_cedidos / num_matches_found,
        "media_chutes_gol_conquistados": total_chutes_gol_conquistados / num_matches_found,
        "media_chutes_gol_cedidos": total_chutes_gol_cedidos / num_matches_found,
        "ambas_marcam": ambas_marcam
    }

def format_number(val):
    if float(val) == int(float(val)):
        return str(int(float(val)))
    return f"{val:.1f}".replace('.', ',')

def get_team_phrases(metrics):
    N = metrics['jogos']
    return [
        f"Venceu {metrics['venceu']} dos últimos {N} jogos",
        f"Marcou {format_number(metrics['gols_marcados'])} gols nos últimos {N} jogos",
        f"Média de {format_number(metrics['media_gols_marcados'])} gols marcados por jogo",
        f"Sofreu {format_number(metrics['gols_sofridos'])} gols nos últimos {N} jogos",
        f"Média de {format_number(metrics['media_gols_sofridos'])} gols sofridos por jogo",
        f"Marcou gols em {metrics['jogos_marcou']} dos últimos {N} jogos",
        f"Sofreu gols em {metrics['jogos_sofreu']} dos últimos {N} jogos",
        f"Média de {format_number(metrics['media_chutes_conquistados'])} chutes conquistados por jogo",
        f"Média de {format_number(metrics['media_chutes_cedidos'])} chutes cedidos por jogo",
        f"Média de {format_number(metrics['media_chutes_gol_conquistados'])} chutes a gol conquistados",
        f"Média de {format_number(metrics['media_chutes_gol_cedidos'])} chutes a gol cedidos",
        f"Ambas marcam SIM em {metrics['ambas_marcam']} dos últimos {N} jogos"
    ]

def get_match_sequence(df, team, is_home=None, num_matches=5):
    matches = get_team_matches(df, team, is_home=is_home, limit=num_matches)
    seq = []
    
    for _, match in matches.iterrows():
        match_date = match["DATA"]
        opponent = match["ADVERSÁRIO"]
        mando = match["MANDO"]
        
        tg, og = extract_match_score(df, match_date, team, opponent)
        
        if tg > og: result_class = "win"
        elif tg == og: result_class = "draw"
        else: result_class = "loss"
        
        date_str = pd.to_datetime(match_date).strftime("%d/%m")
        
        seq.append({
            "date": date_str,
            "mando": mando,
            "team_goals": int(tg),
            "opponent_goals": int(og),
            "opponent": opponent,
            "result": result_class
        })
    
    return seq

# ── Scout categories ──────────────────────────────────────────────────────────
_POS_SCOUTS = ['G','A','FT','SG','DP','DE','FD','FF','FS','DS','PS']
_NEG_SCOUTS = ['GC','CV','PP','CA','GS','FC','I','PC']

def _sv(v):
    """Safe float conversion: returns 0.0 for None/NaN (NaN is truthy in Python, so 'x or 0' fails)."""
    try:
        f = float(v)
        return 0.0 if f != f else f   # f != f is True only for NaN
    except (TypeError, ValueError):
        return 0.0

def get_result_sequence(df, team, is_home=None, num_matches=3):
    """Returns [oldest→newest] list of {code:'V'|'E'|'D', css:'win'|'draw'|'loss'}."""
    matches = get_team_matches(df, team, is_home=is_home, limit=num_matches)
    seq = []
    for _, match in matches.iterrows():
        tg, og = extract_match_score(df, match["DATA"], team, match["ADVERSÁRIO"])
        if tg > og:   code, css = "V", "win"
        elif tg == og: code, css = "E", "draw"
        else:          code, css = "D", "loss"
        seq.append({"code": code, "css": css})
    seq.reverse()   # matches came newest-first; we want oldest-first
    return seq


def get_top_players(df, team, is_home=None, num_matches=3):
    """Top 3 players by total Pts across the last num_matches games."""
    matches = get_team_matches(df, team, is_home=is_home, limit=num_matches)
    if matches.empty:
        return []

    rows_list = []
    for _, match in matches.iterrows():
        rows_list.append(
            df[(df["DATA"] == match["DATA"]) & (df["TIME"] == team) &
               (df["ADVERSÁRIO"] == match["ADVERSÁRIO"])].copy()
        )
    if not rows_list:
        return []
    players_df = pd.concat(rows_list, ignore_index=True)

    agg = {}
    name_col = "Nome2" if "Nome2" in players_df.columns else "NOME"
    for _, row in players_df.iterrows():
        nm = row.get(name_col, "")
        if not nm or (isinstance(nm, float) and np.isnan(nm)):
            continue
        nm = str(nm)
        if nm not in agg:
            agg[nm] = {"pts": 0.0, "bas": 0.0, "games": 0,
                       "sp": {s: 0.0 for s in _POS_SCOUTS},
                       "sn": {s: 0.0 for s in _NEG_SCOUTS}}
        agg[nm]["pts"]   += _sv(row.get("Pts",    0))
        agg[nm]["bas"]   += _sv(row.get("Básica", 0))
        agg[nm]["games"] += 1
        for s in _POS_SCOUTS:
            agg[nm]["sp"][s] += _sv(row.get(s, 0))
        for s in _NEG_SCOUTS:
            agg[nm]["sn"][s] += _sv(row.get(s, 0))

    result = []
    for nm, d in sorted(agg.items(), key=lambda x: x[1]["pts"], reverse=True)[:3]:
        n = max(d["games"], 1)
        result.append({
            "name":       nm,
            "total_pts":  round(d["pts"], 2),
            "media_pts":  round(d["pts"] / n, 2),
            "media_bas":  round(d["bas"] / n, 2),
            "scouts_pos": {s: v for s, v in d["sp"].items() if v > 0},
            "scouts_neg": {s: v for s, v in d["sn"].items() if v > 0},
        })
    return result


def get_comparison_stats(df, team, is_home=None, num_matches=3):
    """Returns {pontos, media_gm, media_gs, sg} for the comparison bar chart."""
    matches = get_team_matches(df, team, is_home=is_home, limit=num_matches)
    if matches.empty:
        return {"pontos": 0, "media_gm": 0.0, "media_gs": 0.0, "sg": 0}
    pontos = gm = gs = sg = 0
    n = len(matches)
    for _, match in matches.iterrows():
        tg, og = extract_match_score(df, match["DATA"], team, match["ADVERSÁRIO"])
        pontos += 3 if tg > og else (1 if tg == og else 0)
        gm += tg; gs += og
        t_rows = df[(df["DATA"] == match["DATA"]) & (df["TIME"] == team) &
                    (df["ADVERSÁRIO"] == match["ADVERSÁRIO"])]
        if "SG" in t_rows.columns and (t_rows["SG"].fillna(0) > 0).any():
            sg += 1
    return {"pontos": pontos, "media_gm": round(gm / n, 2),
            "media_gs": round(gs / n, 2), "sg": sg}
