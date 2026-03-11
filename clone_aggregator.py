import os
import csv
import statistics
import tkinter as tk
from tkinter import filedialog
import matplotlib.pyplot as plt

# Mappatura globale con le etichette ESATTE trovate nel tuo CSV
COLOR_MAP = {
    # Classe di clone (Tassonomia)
    "Resource-Level Clones": "#8dd3c7",  # Verde acqua
    "Nested-Block Clones": "#ffffb3",  # Giallino
    "Interface Clones": "#bebada",  # Lilla
    "Other": "#d9d9d9",  # Grigio

    # Tipo di clone (Maiuscolo come nel CSV)
    "TIPO 1": "#fb8072",  # Rosso corallo
    "TIPO 2": "#80b1d3",  # Azzurro
    "TIPO 3": "#fdb462",  # Arancio

    # Categoria Spaziale (Case-sensitive come nel CSV)
    "Intra-Modulo": "#ccebc5",  # Verde mela
    "Inter-Modulo": "#fccde5",  # Rosa

    # Lunghezza (Righe)
    "3-5 righe": "#fdb462",
    "6-10 righe": "#bc80bd",
    "Più di 10 righe": "#b3de69",

    # Fasce di percentuale duplicazione
    "0-10%": "#8dd3c7",
    "10-20%": "#ffffb3",
    "20-30%": "#bebada",
    "30-40%": "#fb8072",
    "40-50%": "#80b1d3",
    ">50%": "#fdb462"
}


def generate_pie_chart(data_dict, title, filename, output_dir, threshold_pct=0, sort_by_value=True):
    if not data_dict:
        return

    total = sum(data_dict.values())
    threshold_value = total * threshold_pct

    main_items = []
    other_val = 0

    for label, val in data_dict.items():
        if (threshold_pct > 0 and val < threshold_value) or label == "Other":
            other_val += val
        else:
            main_items.append((label, val))

    if sort_by_value:
        main_items.sort(key=lambda x: x[1], reverse=True)

    if other_val > 0:
        main_items.append(("Other", other_val))

    labels = [i[0] for i in main_items]
    values = [i[1] for i in main_items]

    # Recupero colori: se l'etichetta non è nella mappa, usa un colore di default
    colors = [COLOR_MAP.get(l, plt.cm.Set3.colors[i % 12]) for i, l in enumerate(labels)]

    def make_autopct(values):
        def my_autopct(pct):
            total = sum(values)
            val = int(round(pct * total / 100.0))
            return f'{pct:.1f}%\n({val:d})'

        return my_autopct

    plt.figure(figsize=(10, 7))
    plt.pie(
        values,
        labels=labels,
        autopct=make_autopct(values),
        startangle=140,
        colors=colors,
        textprops={'fontsize': 10}
    )
    plt.title(title, fontsize=14, pad=20)
    plt.axis('equal')

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, filename))
    plt.close()


def aggregate_clones(results_dir, output_file="aggregated_clones.csv"):
    aggregated_data = []
    project_summary_data = []
    all_duplication_percentages = []

    dist_tipo, dist_classe, dist_spaziale = {}, {}, {}
    dist_righe = {"3-5 righe": 0, "6-10 righe": 0, "Più di 10 righe": 0}
    filt_tipo, filt_classe, filt_spaziale = {}, {}, {}

    dist_progetti_perc = {
        "0-10%": 0, "10-20%": 0, "20-30%": 0, "30-40%": 0, "40-50%": 0, ">50%": 0
    }

    fieldnames_agg = ["Project", "Tipo di clone", "Categoria spaziale", "Classe di clone", "Istanze nel gruppo",
                      "Righe di codice"]
    fieldnames_summary = ["Project", "Linee di codice", "Linee di codice duplicato", "Percentuale di codice duplicato"]

    for root, dirs, files in os.walk(results_dir):
        if "clone_statistics.csv" in files:
            rel_path = os.path.relpath(root, results_dir)
            project_name = rel_path.split(os.sep)[0]
            if project_name == ".": project_name = os.path.basename(results_dir)

            file_path = os.path.join(root, "clone_statistics.csv")
            proj_loc, proj_dup_loc, proj_perc = 0, 0, 0.0

            with open(file_path, "r", encoding="utf-8") as f:
                content = f.readlines()
                f.seek(0)
                reader = csv.DictReader(
                    filter(lambda l: "," in l and "TOTAL_" not in l and "DUPLICATION_" not in l, content))

                for row in reader:
                    tipo, spaziale, classe = row["Tipo di clone"], row["Categoria spaziale"], row["Classe di clone"]
                    istanze, righe = int(row["Istanze nel gruppo"]), int(row["Righe di codice"])

                    aggregated_data.append({
                        "Project": project_name, "Tipo di clone": tipo, "Categoria spaziale": spaziale,
                        "Classe di clone": classe, "Istanze nel gruppo": istanze, "Righe di codice": righe
                    })

                    dist_tipo[tipo] = dist_tipo.get(tipo, 0) + istanze
                    dist_spaziale[spaziale] = dist_spaziale.get(spaziale, 0) + istanze
                    dist_classe[classe] = dist_classe.get(classe, 0) + istanze

                    if 3 <= righe <= 5:
                        dist_righe["3-5 righe"] += istanze
                    elif 6 <= righe <= 10:
                        dist_righe["6-10 righe"] += istanze
                    elif righe > 10:
                        dist_righe["Più di 10 righe"] += istanze

                    if righe > 5:
                        filt_tipo[tipo] = filt_tipo.get(tipo, 0) + istanze
                        filt_spaziale[spaziale] = filt_spaziale.get(spaziale, 0) + istanze
                        filt_classe[classe] = filt_classe.get(classe, 0) + istanze

                for line in content:
                    if "TOTAL_PROJECT_LINES" in line:
                        proj_loc = int(line.split(",")[1].strip())
                    elif "TOTAL_DUPLICATED_LINES" in line:
                        proj_dup_loc = int(line.split(",")[1].strip())
                    elif "DUPLICATION_PERCENTAGE" in line:
                        try:
                            proj_perc = float(line.split(",")[1].replace("%", "").strip())
                            all_duplication_percentages.append(proj_perc)
                        except:
                            continue

            project_summary_data.append(
                {"Project": project_name, "Linee di codice": proj_loc, "Linee di codice duplicato": proj_dup_loc,
                 "Percentuale di codice duplicato": f"{proj_perc}%"})

            if proj_perc <= 10:
                dist_progetti_perc["0-10%"] += 1
            elif proj_perc <= 20:
                dist_progetti_perc["10-20%"] += 1
            elif proj_perc <= 30:
                dist_progetti_perc["20-30%"] += 1
            elif proj_perc <= 40:
                dist_progetti_perc["30-40%"] += 1
            elif proj_perc <= 50:
                dist_progetti_perc["40-50%"] += 1
            else:
                dist_progetti_perc[">50%"] += 1

    if not aggregated_data:
        print("Nessun dato trovato.")
        return

    # --- SCRITTURA CSV ---
    avg_duplication = statistics.mean(all_duplication_percentages) if all_duplication_percentages else 0
    avg_lines = statistics.mean([d["Righe di codice"] for d in aggregated_data])
    output_path = os.path.join(results_dir, output_file)
    with open(output_path, "w", encoding="utf-8", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames_agg)
        writer.writeheader()
        writer.writerows(aggregated_data)
        writer.writerow({"Project": "MEDIA_GLOBALE_DUPLICAZIONE", "Tipo di clone": f"{round(avg_duplication, 2)}%"})
        writer.writerow({"Project": "MEDIA_RIGHE_PER_GRUPPO", "Tipo di clone": f"{round(avg_lines, 2)} LOC"})

    summary_path = os.path.join(results_dir, "projects_summary.csv")
    with open(summary_path, "w", encoding="utf-8", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames_summary)
        writer.writeheader()
        writer.writerows(project_summary_data)

    # --- GENERAZIONE GRAFICI ---
    generate_pie_chart(dist_tipo, "Distribuzione per Tipo", "distribuzione_tipo_pie.png", results_dir)
    generate_pie_chart(dist_classe, "Distribuzione per Tassonomia", "distribuzione_classe_pie.png", results_dir)
    generate_pie_chart(dist_spaziale, "Distribuzione Spaziale", "distribuzione_spaziale_pie.png", results_dir)

    dist_righe_final = {k: v for k, v in dist_righe.items() if v > 0}
    generate_pie_chart(dist_righe_final, "Distribuzione per Lunghezza", "distribuzione_righe_pie.png", results_dir)

    generate_pie_chart(filt_tipo, "Distribuzione per Tipo (>5 righe)", "distribuzione_tipo_filtered.png", results_dir)
    generate_pie_chart(filt_classe, "Distribuzione per Tassonomia (>5 righe)", "distribuzione_classe_filtered.png",
                       results_dir)
    generate_pie_chart(filt_spaziale, "Distribuzione Spaziale (>5 righe)", "distribuzione_spaziale_filtered.png",
                       results_dir)

    dist_progetti_final = {k: v for k, v in dist_progetti_perc.items() if v > 0}
    generate_pie_chart(dist_progetti_final, "Distribuzione progetti per % di Codice Duplicato",
                       "distribuzione_progetti_duplicazione_pie.png", results_dir, sort_by_value=False)

    print(f"\n[OK] Aggregazione completata!")


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    cartella = filedialog.askdirectory(title="Seleziona la cartella dei risultati")
    if cartella: aggregate_clones(cartella)