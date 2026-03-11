import os

MERGED_FILE = "merged.tf"


def merge_tf_files(directory, output_file=None):
    """
    Unisce ricorsivamente tutti i file .tf della cartella e delle sottocartelle.
    """
    if output_file is None:
        output_file = os.path.join(directory, MERGED_FILE)

    tf_files_found = []

    # os.walk attraversa l'intero albero delle cartelle
    for root, dirs, files in os.walk(directory):
        # Escludiamo eventuali cartelle di risultati o di sistema (.terraform, etc.)
        if "CloneDetectionResults" in root or ".terraform" in root:
            continue

        for file in files:
            if file.endswith(".tf"):
                full_path = os.path.join(root, file)
                tf_files_found.append(full_path)

    if not tf_files_found:
        print("Nessun file .tf trovato nel progetto.")
        return None

    # Ordiniamo per mantenere una consistenza nell'unione
    tf_files_found.sort()

    with open(output_file, "w", encoding="utf-8") as outf:
        for file_path in tf_files_found:
            # Otteniamo un percorso relativo per rendere il report piÃ¹ pulito
            rel_path = os.path.relpath(file_path, directory)
            with open(file_path, "r", encoding="utf-8") as inf:
                outf.write(f"\n# ==== FILE: {rel_path} ====\n")
                outf.write(inf.read() + "\n")

    print(f"File unificato creato con {len(tf_files_found)} file: {output_file}")
    return output_file