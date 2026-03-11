import hashlib
from collections import Counter


def get_signature(node):
    """
    Genera una firma basata esclusivamente su Tipo e Valore del nodo.
    Restituisce una stringa di token separati da '|'.
    """
    ignored = ["\n", "comment", "punctuation", "{", "}", "=", "[", "]", "(", ")", ","]
    node_type = node.get("type", "")

    if node_type in ignored:
        return ""

    # Leggiamo il valore (ANON_VALUE se l'albero è già stato anonimizzato)
    node_val = str(node.get("value", "")).strip()
    parts = [f"{node_type}:{node_val}"]

    if "children" in node:
        for child in node["children"]:
            child_sig = get_signature(child)
            if child_sig:
                parts.append(child_sig)

    return "|".join(parts)


def analyze_clones(ast_raw, ast_anon, min_lines=3, similarity_threshold=0.85):
    stats = {"type1": {}, "type2": {}, "type3": []}
    all_blocks = []

    def walk(n_raw, n_anon):
        if n_raw["type"] == "block":
            lines = n_raw["range"]["end"][0] - n_raw["range"]["start"][0] + 1
            if lines >= min_lines:
                subtype = n_raw["children"][0]["value"] if n_raw["children"] else "block"

                # Firma RAW per Tipo 1 (identici)
                sig_t1 = get_signature(n_raw)
                # Firma ANON per Tipo 2 e 3 (strutturali)
                sig_t2 = get_signature(n_anon)

                h1 = hashlib.md5(sig_t1.encode()).hexdigest()
                h2 = hashlib.md5(sig_t2.encode()).hexdigest()

                # Prepariamo già il Counter per il Tipo 3 per non ricalcolarlo dopo
                token_list = sig_t2.split('|')

                all_blocks.append({
                    "subtype": subtype,
                    "h1": h1,
                    "h2": h2,
                    "sig_t2": sig_t2,  # Manteniamo la stringa originale per debug
                    "tokens_c": Counter(token_list),  # Counter per Jaccard
                    "token_count": len(token_list),  # Numero totale di token
                    "range": n_raw["range"]
                })

        if "children" in n_raw:
            for i in range(len(n_raw["children"])):
                walk(n_raw["children"][i], n_anon["children"][i])

    walk(ast_raw, ast_anon)

    # --- 1. IDENTIFICAZIONE TIPO 1 (Hash identici su codice RAW) ---
    t1_groups = {}
    for i, b in enumerate(all_blocks):
        t1_groups.setdefault(b["h1"], []).append(i)

    t1_indices = set()
    for h1, indices in t1_groups.items():
        if len(indices) > 1:
            stats["type1"][h1] = {
                "subtype": all_blocks[indices[0]]["subtype"],
                "locations": [all_blocks[idx]["range"] for idx in indices]
            }
            for idx in indices: t1_indices.add(idx)

    # --- 2. IDENTIFICAZIONE TIPO 2 (Hash identici su codice ANON) ---
    t2_groups = {}
    for i, b in enumerate(all_blocks):
        t2_groups.setdefault(b["h2"], []).append(i)

    t2_indices = set()
    for h2, indices in t2_groups.items():
        if len(indices) > 1:
            # Verifichiamo che non sia già stato catalogato come T1
            curr_locs = sorted([str(all_blocks[idx]["range"]) for idx in indices])
            is_t1 = any(sorted([str(l) for l in d["locations"]]) == curr_locs
                        for d in stats["type1"].values())

            if not is_t1:
                stats["type2"][h2] = {
                    "subtype": all_blocks[indices[0]]["subtype"],
                    "locations": [all_blocks[idx]["range"] for idx in indices]
                }
                for idx in indices: t2_indices.add(idx)

    # --- 3. IDENTIFICAZIONE TIPO 3 (Jaccard Similarity) ---
    # Consideriamo solo i blocchi che non sono già cloni perfetti (T1 o T2)
    remaining = [i for i in range(len(all_blocks)) if i not in t1_indices and i not in t2_indices]

    for i in range(len(remaining)):
        idx1 = remaining[i]
        b1 = all_blocks[idx1]
        c1 = b1["tokens_c"]
        size1 = b1["token_count"]

        for j in range(i + 1, len(remaining)):
            idx2 = remaining[j]
            b2 = all_blocks[idx2]

            # Confrontiamo solo blocchi dello stesso sottotipo (es. "if" con "if")
            if b1["subtype"] == b2["subtype"]:
                c2 = b2["tokens_c"]
                size2 = b2["token_count"]

                # Filtro di lunghezza: se troppo diversi, Jaccard non potrà mai essere alto
                if min(size1, size2) / max(size1, size2) < similarity_threshold:
                    continue

                # Calcolo Jaccard (Multiset intersection / Multiset union)
                intersection = sum((c1 & c2).values())
                union = sum((c1 | c2).values())
                sim = intersection / union if union > 0 else 0

                if sim >= similarity_threshold:
                    stats["type3"].append({
                        "subtype": b1["subtype"],
                        "similarity": round(sim * 100, 2),
                        "loc1": b1["range"],
                        "loc2": b2["range"]
                    })

    return stats