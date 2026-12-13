"""Beta 133 (300#154): lint de imports mortos sem dependencia nova.

Percorre os modulos do app com AST e falha se um import de nivel de
modulo nao e usado (nome, atributo ou string de rota/global). Roda no
CI e local: python scripts/check_dead_imports.py
"""
import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = ["app.py", "xadrez.py"] + [
    str(p.relative_to(ROOT))
    for folder in ("blueprints", "core")
    for p in sorted((ROOT / folder).glob("*.py")) if p.name != "__init__.py"  # re-export
]


def dead_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported = {}
    for node in tree.body:  # so nivel de modulo; import local e do autor
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported[(alias.asname or alias.name).split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name != "*" and alias.name != "annotations":
                    imported[alias.asname or alias.name] = node.lineno
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    strings = " ".join(
        n.value for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str))
    return [(name, line) for name, line in sorted(imported.items())
            if name not in used and name not in strings]


def main():
    failures = []
    for rel in FILES:
        for name, line in dead_imports(ROOT / rel):
            failures.append(f"{rel}:{line}: import morto {name}")
    if failures:
        print("\n".join(failures))
        return 1
    print(f"imports ok ({len(FILES)} arquivos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
