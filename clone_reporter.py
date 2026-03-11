import os
import re
import csv


def find_original_file_and_line(source_lines, start_line):
    """
    Identifica il file di provenienza e calcola la riga originale
    sottraendo l'offset dell'header nel file merged.
    """
    pattern = r"# ==== FILE: (.*) ===="
    for i in range(start_line, -1, -1):
        if i < len(source_lines):
            match = re.search(pattern, source_lines[i])
            if match:
                file_name = match.group(1)
                # La riga originale è la distanza dall'header FILE
                original_line = (start_line - i)
                return file_name, original_line
    return "Sorgente non identificata", start_line


def write_occurrence(report_file, loc, index, source_lines):
    """Scrive lo snippet con i riferimenti ai file e alle linee ORIGINALI."""
    f_name, s_line_orig = find_original_file_and_line(source_lines, loc["start"][0])
    _, e_line_orig = find_original_file_and_line(source_lines, loc["end"][0])

    report_file.write(f"    --- Occorrenza {index} | {f_name} (Linee {s_line_orig}-{e_line_orig}) ---\n")
    for i in range(loc["start"][0], loc["end"][0] + 1):
        if i < len(source_lines):
            report_file.write(f"    | {source_lines[i].rstrip()}\n")


def classify_clone(subtype):
    """Mappa il sottotipo AST nelle categorie scientifiche richieste."""
    st = subtype.lower()
    if st in ['resource', 'module', 'data']:
        return "Resource-Level Clones"
    elif st in ['variable', 'output']:
        return "Interface Clones"
    elif st in ['ingress', 'egress', 'statement', 'action', 'filter', 'lifecycle', 'tags']:
        return "Nested-Block Clones"
    else:
        return "Other"


def save_clone_report(output_dir, results, source_lines, min_lines, filename="clone_report.txt"):
    report_path = os.path.join(output_dir, filename)
    stats_csv_path = os.path.join(output_dir, "clone_statistics.csv")

    # --- 1. CALCOLO DENSITÀ LOC (Senza duplicati) ---
    total_project_lines = len(source_lines)
    duplicated_lines_set = set()

    def add_to_duplicated_set(loc):
        for line_idx in range(loc["start"][0], loc["end"][0] + 1):
            duplicated_lines_set.add(line_idx)

    # --- 2. DIVISIONE SPAZIALE (INTRA vs INTER MODULO) ---
    def split_t1_t2(data_dict):
        intra, inter = [], []
        for h, data in data_dict.items():
            for loc in data["locations"]:
                add_to_duplicated_set(loc)

            # Identifichiamo le directory di ogni istanza nel gruppo
            dirs = {os.path.dirname(find_original_file_and_line(source_lines, l["start"][0])[0])
                    for l in data["locations"]}

            if len(dirs) == 1:
                intra.append((h, data))
            else:
                inter.append((h, data))
        return intra, inter

    def split_t3(data_list):
        intra, inter = [], []
        for item in data_list:
            add_to_duplicated_set(item["loc1"])
            add_to_duplicated_set(item["loc2"])

            f1, _ = find_original_file_and_line(source_lines, item["loc1"]["start"][0])
            f2, _ = find_original_file_and_line(source_lines, item["loc2"]["start"][0])

            if os.path.dirname(f1) == os.path.dirname(f2):
                intra.append(item)
            else:
                inter.append(item)
        return intra, inter

    # Esecuzione divisioni
    intra_t1, inter_t1 = split_t1_t2(results.get("type1", {}))
    intra_t2, inter_t2 = split_t1_t2(results.get("type2", {}))
    intra_t3, inter_t3 = split_t3(results.get("type3", []))

    total_duplicated_lines = len(duplicated_lines_set)
    duplication_percentage = (total_duplicated_lines / total_project_lines * 100) if total_project_lines > 0 else 0

    # --- 3. GENERAZIONE CSV (Ogni riga = Un Gruppo) ---
    stats_rows = []

    # Helper per aggiungere gruppi T1 e T2
    def add_groups_to_rows(type_label, spatial_label, data_list):
        for h, data in data_list:
            # Prendiamo la lunghezza della prima istanza del gruppo (sono identiche per T1/T2)
            loc = data["locations"][0]
            lines = loc["end"][0] - loc["start"][0] + 1

            stats_rows.append({
                "Tipo di clone": type_label,
                "Categoria spaziale": spatial_label,
                "Classe di clone": classify_clone(data["subtype"]),
                "Istanze nel gruppo": len(data["locations"]),
                "Righe di codice": lines
            })

    # Helper per aggiungere coppie T3
    def add_t3_to_rows(spatial_label, data_list):
        for item in data_list:
            # Per il Tipo 3 riportiamo la lunghezza di una delle due istanze
            loc = item["loc1"]
            lines = loc["end"][0] - loc["start"][0] + 1

            stats_rows.append({
                "Tipo di clone": "TIPO 3",
                "Categoria spaziale": spatial_label,
                "Classe di clone": classify_clone(item["subtype"]),
                "Istanze nel gruppo": 2,  # Per T3 sono sempre coppie nel tuo analyze_clones
                "Righe di codice": lines
            })

    # Popolamento dati
    add_groups_to_rows("TIPO 1", "Intra-Modulo", intra_t1)
    add_groups_to_rows("TIPO 1", "Inter-Modulo", inter_t1)
    add_groups_to_rows("TIPO 2", "Intra-Modulo", intra_t2)
    add_groups_to_rows("TIPO 2", "Inter-Modulo", inter_t2)
    add_t3_to_rows("Intra-Modulo", intra_t3)
    add_t3_to_rows("Inter-Modulo", inter_t3)

    # Scrittura CSV
    fieldnames = ["Tipo di clone", "Categoria spaziale", "Classe di clone", "Istanze nel gruppo", "Righe di codice"]
    with open(stats_csv_path, "w", encoding="utf-8", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(stats_rows)

        # Righe finali di riepilogo
        csvfile.write("\n")
        csvfile.write(f"TOTAL_PROJECT_LINES,{total_project_lines}\n")
        csvfile.write(f"TOTAL_DUPLICATED_LINES,{total_duplicated_lines}\n")
        csvfile.write(f"DUPLICATION_PERCENTAGE,{round(duplication_percentage, 2)}%\n")

    # --- 4. SCRITTURA REPORT .TXT ---
    with open(report_path, "w", encoding="utf-8") as rf:
        rf.write("=" * 85 + "\n")
        rf.write("TERRAFORM CLONE DETECTION REPORT - JACCARD OPTIMIZED (T1, T2, T3)\n")
        rf.write(f"SOGLIA DIMENSIONE: Almeno {min_lines} righe\n")
        rf.write("=" * 85 + "\n\n")

        rf.write(">>> ANALISI DELLA DENSITÀ DI DUPLICAZIONE <<<\n")
        rf.write(f"  - Linee totali del progetto (LOC): {total_project_lines}\n")
        rf.write(f"  - Linee identificate come cloni:   {total_duplicated_lines}\n")
        rf.write(f"  - Percentuale di duplicazione:      {round(duplication_percentage, 2)}%\n\n")

        def print_t1_t2_details(type_label, spatial_label, data_list):
            rf.write(f"\n>>> {type_label} - {spatial_label} <<<\n" + "-" * 45 + "\n")
            if not data_list: rf.write("Nessun clone rilevato.\n"); return

            # Gruppaggio per categoria per il report testuale
            categories = ["Resource-Level Clones", "Interface Clones", "Nested-Block Clones", "Other"]
            for cat in categories:
                filtered = [x for x in data_list if classify_clone(x[1]["subtype"]) == cat]
                if filtered:
                    rf.write(f"\n--- {cat} ---\n")
                    for h, data in filtered:
                        rf.write(f"\n[!] Gruppo {data['subtype'].upper()} - Hash: {h[:12]}\n")
                        for i, loc in enumerate(data["locations"]):
                            write_occurrence(rf, loc, i + 1, source_lines)

        def print_t3_details(spatial_label, data_list):
            rf.write(f"\n>>> TIPO 3 (NEAR-MISS) - {spatial_label} <<<\n" + "-" * 45 + "\n")
            if not data_list: rf.write("Nessun clone rilevato.\n"); return

            categories = ["Resource-Level Clones", "Interface Clones", "Nested-Block Clones", "Other"]
            for cat in categories:
                filtered = [x for x in data_list if classify_clone(x["subtype"]) == cat]
                if filtered:
                    rf.write(f"\n--- {cat} ---\n")
                    for x in sorted(filtered, key=lambda val: val["similarity"], reverse=True):
                        rf.write(f"\n[!] Coppia {x['subtype'].upper()} - Similitudine Jaccard: {x['similarity']}%\n")
                        write_occurrence(rf, x["loc1"], 1, source_lines)
                        write_occurrence(rf, x["loc2"], 2, source_lines)

        print_t1_t2_details("TIPO 1", "[CLASSE: INTRA-MODULO]", intra_t1)
        print_t1_t2_details("TIPO 1", "[CLASSE: INTER-MODULO]", inter_t1)
        print_t1_t2_details("TIPO 2", "[CLASSE: INTRA-MODULO]", intra_t2)
        print_t1_t2_details("TIPO 2", "[CLASSE: INTER-MODULO]", inter_t2)
        print_t3_details("[CLASSE: INTRA-MODULO]", intra_t3)
        print_t3_details("[CLASSE: INTER-MODULO]", inter_t3)