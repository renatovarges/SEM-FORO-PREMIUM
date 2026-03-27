import streamlit as st
import pandas as pd
import streamlit.components.v1 as components

import importlib
import data_processor as dp
import rodadas_parser as rp
import renderer as rnd

importlib.reload(dp)
importlib.reload(rnd)
importlib.reload(rp)

st.set_page_config(page_title="Semáforo Premium", layout="wide")

st.title("🚦 SEMÁFORO PREMIUM")

# --- INITIAL SETUP & SIDEBAR ---
if "rounds_data" not in st.session_state:
    st.session_state.rounds_data = rp.parse_rodadas()
    
# Upload Spreadsheet
st.sidebar.header("1. Carga de Dados")
uploaded_file = st.sidebar.file_uploader("Suba a planilha (Scouts Pós ...)", type=["xlsx"])

if uploaded_file is not None:
    if "raw_data" not in st.session_state or st.sidebar.button("Recarregar Dados"):
        with st.spinner("Processando planilha e aplicando a 'Regra de Ouro' (Cronologia)..."):
            st.session_state.raw_data = dp.load_data(uploaded_file)
            st.sidebar.success("Dados carregados com sucesso!")

# Filters
st.sidebar.header("2. Filtros Globais")

n_jogos = st.sidebar.number_input("Analisar últimos N jogos (X):", min_value=1, max_value=38, value=3)
filtro_mando = st.sidebar.selectbox("Filtro de Mando:", ["Por Mando", "Todos os Jogos"])
is_mando_filter = True if filtro_mando == "Por Mando" else False

st.sidebar.header("3. Seleção da Partida")
selected_round_key = st.sidebar.selectbox("Selecione a Rodada:", list(st.session_state.rounds_data.keys()), format_func=lambda x: str(x).split(' (')[0])

matches_in_round = st.session_state.rounds_data[selected_round_key]
match_strs = [f"{m[0]} x {m[1]}" for m in matches_in_round]
selected_match_str = st.sidebar.selectbox("Partida:", match_strs)

# --- CONFIGURAÇÃO DA ARTE ---
st.header(f"Arte: {selected_match_str}")
team_home, team_away = selected_match_str.split(" x ")

col1, col2 = st.columns(2)
with col1:
    cor_arte = st.selectbox("Cor do Jogo (Classificação):", ["Verde", "Amarelo", "Vermelho"])
with col2:
    placar_ref = st.text_input("Placar de Referência (Ex: 2x1)", value="2x1")


if "raw_data" in st.session_state:
    df = st.session_state.raw_data
    
    st.subheader("Extraindo e Processando Frases...")
    
    # HOME
    home_metrics = dp.calculate_team_phrases(df, team_home, is_home=True if is_mando_filter else None, num_matches=n_jogos)
    home_phrases = dp.get_team_phrases(home_metrics)
    
    # AWAY
    away_metrics = dp.calculate_team_phrases(df, team_away, is_home=False if is_mando_filter else None, num_matches=n_jogos)
    away_phrases = dp.get_team_phrases(away_metrics)
    
    # SEQUENCES (match list)
    home_seq = dp.get_match_sequence(df, team_home, is_home=True if is_mando_filter else None, num_matches=n_jogos)
    away_seq = dp.get_match_sequence(df, team_away, is_home=False if is_mando_filter else None, num_matches=n_jogos)
    
    # NEW: result V/E/D circles
    home_result_seq = dp.get_result_sequence(df, team_home, is_home=True if is_mando_filter else None, num_matches=n_jogos)
    away_result_seq = dp.get_result_sequence(df, team_away, is_home=False if is_mando_filter else None, num_matches=n_jogos)
    
    # NEW: top 3 players
    top_home = dp.get_top_players(df, team_home, is_home=True if is_mando_filter else None, num_matches=n_jogos)
    top_away = dp.get_top_players(df, team_away, is_home=False if is_mando_filter else None, num_matches=n_jogos)
    
    # NEW: comparison stats
    comp_home = dp.get_comparison_stats(df, team_home, is_home=True if is_mando_filter else None, num_matches=n_jogos)
    comp_away = dp.get_comparison_stats(df, team_away, is_home=False if is_mando_filter else None, num_matches=n_jogos)
    
    match_info = selected_round_key.split(' (')[0].upper()
    
    html_content = rnd.generate_html(
        match_info=match_info,
        placar_ref=placar_ref,
        team_home=team_home,
        team_away=team_away,
        color_theme=cor_arte,
        data_home=home_phrases,
        data_away=away_phrases,
        seq_home=home_seq,
        seq_away=away_seq,
        is_mando_filter=is_mando_filter,
        num_matches=n_jogos,
        seq_result_home=home_result_seq,
        seq_result_away=away_result_seq,
        top_home=top_home,
        top_away=top_away,
        comp_home=comp_home,
        comp_away=comp_away,
    )
    
    st.subheader("Preview da Arte")
    
    CANVAS_H = rnd.CANVAS_H

    script_injection = f"""
        <script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
        <button id="btnDl" style="position:fixed; top:20px; right:20px; z-index:9999; font-size:40px; padding:20px; background:#000; color:#FFF; cursor:pointer; border: 2px solid white; border-radius: 10px; box-shadow: 2px 2px 10px rgba(0,0,0,0.5);">&#11015;&#65039; BAIXAR ARTE PNG</button>
        
        <script>
            document.body.style.transform = "scale(0.35)";
            document.body.style.transformOrigin = "top left";
            
            document.getElementById('btnDl').addEventListener('click', function() {{
                this.style.display = 'none';
                document.body.style.transform = "none";
                document.documentElement.style.overflow = "visible";
                document.body.style.overflow = "visible";
                window.scrollTo(0, 0);
                
                setTimeout(() => {{
                    var W = document.body.scrollWidth || 1920;
                    var H = document.body.scrollHeight || {CANVAS_H};
                    html2canvas(document.body, {{
                        scale: 2, useCORS: true,
                        width: W, height: H,
                        x: 0, y: 0, scrollX: 0, scrollY: 0
                    }}).then(function(canvas) {{
                        var link = document.createElement('a');
                        link.download = 'Semaforo_{team_home}_x_{team_away}.png';
                        link.href = canvas.toDataURL('image/png');
                        link.click();
                        
                        document.documentElement.style.overflow = "";
                        document.body.style.overflow = "hidden";
                        document.body.style.transform = "scale(0.35)";
                        document.getElementById('btnDl').style.display = 'block';
                    }});
                }}, 400);
            }});
        </script>
    </body>
    """
    html_content_with_button = html_content.replace('</body>', script_injection)
    
    components.html(html_content_with_button, height=1050, width=800, scrolling=True)
else:
    st.info("👈 Faça o upload da planilha na barra lateral para começar a gerar as artes.")

