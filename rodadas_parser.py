import re

def parse_rodadas(filepath="input/RODADAS_BRASILEIRAO_2026.txt"):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Separa por rodadas usando expressão regular
    rodadas = re.split(r'(Rodada \d+ .*)', content)
    
    rounds_data = {}
    current_round = None
    
    for part in rodadas:
        part = part.strip()
        if not part:
            continue
            
        if part.startswith("Rodada"):
            current_round = part
            rounds_data[current_round] = []
        else:
            if current_round is None:
                continue
                
            # Extrai os jogos
            lines = part.split("\n")
            for line in lines:
                line = line.strip()
                if " x " in line:
                    teams = line.split(" x ")
                    if len(teams) == 2:
                        home, away = teams[0].strip(), teams[1].strip()
                        rounds_data[current_round].append((home, away))
                        
    return rounds_data
