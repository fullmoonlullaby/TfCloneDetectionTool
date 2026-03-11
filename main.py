import os
import json
import tkinter as tk
from tkinter import filedialog, simpledialog

from merger import merge_tf_files
from ast_parser import parse_tf_file_to_ast, get_normalized_ast
from clone_detector import analyze_clones
from clone_reporter import save_clone_report


def process_single_project(project_path, threshold, sim_decimal, similarity_int):
    """Esegue la pipeline completa su una singola cartella progetto."""
    project_name = os.path.basename(project_path)
    print(f"\n>>> ELABORAZIONE PROGETTO: {project_name} <<<")

    # Creazione cartella risultati dentro il progetto
    results_dir = os.path.join(project_path, "CloneDetectionResults")
    if not os.path.exists(results_dir):
        os.makedirs(results_dir)

    # 1. Merge (Isolato alla cartella del progetto)
    print(f"[{project_name}] 1. Merge dei file .tf...")
    merged_path = merge_tf_files(project_path, output_file=os.path.join(results_dir, "merged.tf"))

    if not merged_path or not os.path.exists(merged_path):
        print(f"[{project_name}] Nessun file trovato, salto il progetto.")
        return

    # 2. Generazione AST
    print(f"[{project_name}] 2. Generazione AST...")
    ast_raw = parse_tf_file_to_ast(merged_path)
    ast_anon = get_normalized_ast(ast_raw)

    # 3. Salvataggio Debug
    with open(os.path.join(results_dir, "ast_raw.json"), "w", encoding="utf-8") as f:
        json.dump(ast_raw, f, indent=2, ensure_ascii=False)
    with open(os.path.join(results_dir, "ast_anon.json"), "w", encoding="utf-8") as f:
        json.dump(ast_anon, f, indent=2, ensure_ascii=False)

    # 4. Analisi dei Cloni
    print(f"[{project_name}] 3. Analisi cloni (T1, T2, T3)...")
    results = analyze_clones(ast_raw, ast_anon, min_lines=threshold, similarity_threshold=sim_decimal)

    # 5. Report e CSV
    print(f"[{project_name}] 4. Generazione report e statistiche...")
    with open(merged_path, "r", encoding="utf-8") as f:
        source_lines = f.readlines()

    save_clone_report(results_dir, results, source_lines, threshold)
    print(f"[{project_name}] Completato.")


def main():
    root = tk.Tk()
    root.withdraw()

    # Selezione della cartella radice che contiene i vari progetti
    parent_dir = filedialog.askdirectory(title="Seleziona la cartella contenente i progetti Terraform")
    if not parent_dir:
        return

    # Input soglie (una volta sola per tutti i progetti)
    threshold = simpledialog.askinteger("Soglia Cloni", "Minimo righe per blocco:", initialvalue=3, minvalue=1)
    similarity = simpledialog.askinteger("SimilaritÃ T3", "Soglia Near-Miss (50-99%):", initialvalue=85)
    sim_decimal = similarity / 100.0

    # Otteniamo la lista delle sottocartelle di primo livello
    # Escludiamo file e cartelle nascoste
    subdirectories = [os.path.join(parent_dir, d) for d in os.listdir(parent_dir)
                      if os.path.isdir(os.path.join(parent_dir, d)) and not d.startswith('.')]

    if not subdirectories:
        print("Nessuna sottocartella trovata nella directory selezionata.")
        return

    print(f"Trovati {len(subdirectories)} potenziali progetti.")

    for project_dir in subdirectories:
        try:
            process_single_project(project_dir, threshold, sim_decimal, similarity)
        except Exception as e:
            print(f"Errore durante l'elaborazione di {os.path.basename(project_dir)}: {e}")

    print("\n" + "=" * 50)
    print("BATCH PROCESSING COMPLETATO!")
    print("Ora puoi usare 'clone_aggregator.py' sulla cartella radice per i grafici.")
    print("=" * 50)


if __name__ == "__main__":
    main()