import tree_sitter_hcl
from tree_sitter import Language, Parser

def parse_tf_file_to_ast(file_path):
    # Otteniamo il linguaggio HCL
    HCL_LANGUAGE = Language(tree_sitter_hcl.language())

    # NUOVA VERSIONE: Il linguaggio si passa direttamente al Parser
    parser = Parser(HCL_LANGUAGE)

    with open(file_path, "rb") as f:
        tree = parser.parse(f.read())

    def node_to_dict(node):
        return {
            "type": node.type,
            "value": node.text.decode("utf-8") if len(node.children) == 0 else "",
            "range": {
                "start": (node.start_point[0], node.start_point[1]),
                "end": (node.end_point[0], node.end_point[1])
            },
            "children": [node_to_dict(c) for c in node.children]
        }

    return node_to_dict(tree.root_node)


def get_normalized_ast(node, is_label=False, label_index=0, is_value=False):
    new_node = {
        "type": node["type"],
        "value": str(node["value"]).strip(),
        "range": node["range"],
        "children": []
    }

    node_type = node.get("type", "")

    # 1. Anonimizzazione Label (Nomi istanze)
    if is_label and label_index > 1:
        new_node["value"] = "ANON_NAME"

    # 2. Anonimizzazione Valori (Identificatori, stringhe, riferimenti)
    # Copriamo ogni possibile variazione di valore in HCL
    literals = [
        "string_lit", "numeric_lit", "bool_lit", "number",
        "template_literal", "identifier", "variable_expr",
        "attribute_access", "relative_traversal_expr"
    ]

    if is_value or node_type in literals:
        # Se il nodo ha dei figli (es: un'espressione complessa),
        # i suoi figli verranno anonimizzati ricorsivamente.
        # Se è una foglia, lo anonimizziamo qui.
        if not node.get("children"):
            new_node["value"] = "ANON_VALUE"

    if "children" in node:
        for i, child in enumerate(node["children"]):
            is_header = (node_type == "block")
            # In HCL l'attributo è: [chiave, =, valore] -> i=2 è il valore
            is_val = (node_type == "attribute" and i > 0)
            new_node["children"].append(get_normalized_ast(child, is_header, i, is_val))

    return new_node