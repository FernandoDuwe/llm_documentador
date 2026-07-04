"""Análise estática (best-effort) do código-fonte do repositório.

Para Python, usa o módulo `ast` da biblioteca padrão, o que permite extrair com
precisão classes, atributos, métodos e exceções lançadas/tratadas/definidas.

Para as demais linguagens suportadas (JS/TS, Java, C#, PHP, Ruby, Go, Dart, C/C++),
usa heurísticas baseadas em expressões regulares. Essas heurísticas são um "melhor
esforço": encontram a maioria dos casos comuns, mas podem não capturar 100% dos
casos (ex: declarações que ocupam múltiplas linhas).
"""

import ast
import re

import utils.consts as consts

_EXCEPTION_BASE_PATTERN = re.compile(r"(Exception|Error)\b")

_CLASS_REGEX_PATTERNS = {
    ".js": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".jsx": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".ts": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".tsx": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".vue": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".java": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".kt": re.compile(r"\bclass\s+(\w+)(?:\s*:\s*(\w+))?"),
    ".scala": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".cs": re.compile(r"\bclass\s+(\w+)(?:\s*:\s*(\w+))?"),
    ".vb": re.compile(r"\bClass\s+(\w+)"),
    ".php": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".rb": re.compile(r"\bclass\s+(\w+)(?:\s*<\s*(\w+))?"),
    ".dart": re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+(\w+))?"),
    ".go": re.compile(r"\btype\s+(\w+)\s+struct\b"),
    ".rs": re.compile(r"\bstruct\s+(\w+)"),
    ".cpp": re.compile(r"\bclass\s+(\w+)"),
    ".hpp": re.compile(r"\bclass\s+(\w+)"),
    ".h": re.compile(r"\bclass\s+(\w+)"),
    ".cc": re.compile(r"\bclass\s+(\w+)"),
    ".c": None,  # C não possui classes
}

_GENERIC_EXCEPTION_LINE_PATTERNS = [
    (re.compile(r"\bthrow\s+new\s+(\w+)"), "lançada"),
    (re.compile(r"\bthrow\s+(\w+)\("), "lançada"),
    (re.compile(r"\bcatch\s*\(\s*(?:const\s+|final\s+)?(\w+)"), "tratada"),
    (re.compile(r"\brescue\s+(?:=>\s*)?(\w+)"), "tratada"),
    (re.compile(r"\bexcept\s+(\w+)"), "tratada"),
    (re.compile(r"\braise\s+(\w+)"), "lançada"),
    (re.compile(r"\bpanic\(\s*(?:errors\.New|fmt\.Errorf)?\(?\"?(\w+)"), "lançada"),
]

_GENERIC_EXCEPTION_CLASS_PATTERN = re.compile(
    r"class\s+(\w+)\s*(?:\([^)]*\)|extends\s+\w+|:\s*\w+)?[^\n{;]*\b(\w*(?:Exception|Error))\b"
)


# ---------------------------------------------------------------------------
# Classes
# ---------------------------------------------------------------------------

def find_classes(prDocuments):
    """Percorre os Documents do repositório e retorna uma lista de dicts, um
    por classe encontrada, no formato:
    {nome, arquivo, linha, bases, docstring, atributos, metodos, linguagem}
    """
    vrClasses = []

    for vrDoc in prDocuments:
        vrRelativePath = vrDoc.metadata.get("source", "desconhecido")
        vrExtension = vrDoc.metadata.get("extension", "")

        if vrExtension == ".py":
            vrClasses.extend(_extract_python_classes(vrDoc.page_content, vrRelativePath))
        elif _CLASS_REGEX_PATTERNS.get(vrExtension):
            vrClasses.extend(_extract_generic_classes(vrDoc.page_content, vrRelativePath, vrExtension))

    return vrClasses


def _ast_expr_to_name(prExpr):
    try:
        return ast.unparse(prExpr)
    except Exception:
        return getattr(prExpr, "id", str(prExpr))


def _extract_python_classes(prSourceCode, prRelativePath):
    vrClasses = []

    try:
        vrTree = ast.parse(prSourceCode)
    except (SyntaxError, ValueError):
        return vrClasses

    for vrNode in ast.walk(vrTree):
        if not isinstance(vrNode, ast.ClassDef):
            continue

        vrClasses.append({
            "nome": vrNode.name,
            "arquivo": prRelativePath,
            "linha": vrNode.lineno,
            "bases": [_ast_expr_to_name(vrBase) for vrBase in vrNode.bases],
            "docstring": ast.get_docstring(vrNode),
            "atributos": _extract_python_attributes(vrNode),
            "metodos": _extract_python_methods(vrNode),
            "linguagem": "python",
        })

    return vrClasses


def _extract_python_attributes(prClassNode):
    vrAttributes = {}

    for vrItem in prClassNode.body:
        if isinstance(vrItem, ast.Assign):
            for vrTarget in vrItem.targets:
                if isinstance(vrTarget, ast.Name):
                    vrAttributes.setdefault(vrTarget.id, "atributo de classe")

        elif isinstance(vrItem, ast.AnnAssign) and isinstance(vrItem.target, ast.Name):
            vrTypeHint = _ast_expr_to_name(vrItem.annotation) if vrItem.annotation else ""
            vrAttributes.setdefault(
                vrItem.target.id,
                f"atributo de classe ({vrTypeHint})" if vrTypeHint else "atributo de classe",
            )

        elif isinstance(vrItem, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for vrSubNode in ast.walk(vrItem):
                if not isinstance(vrSubNode, ast.Assign):
                    continue
                for vrTarget in vrSubNode.targets:
                    if (
                        isinstance(vrTarget, ast.Attribute)
                        and isinstance(vrTarget.value, ast.Name)
                        and vrTarget.value.id == "self"
                    ):
                        vrAttributes.setdefault(vrTarget.attr, "atributo de instância")

    return [{"nome": vrNome, "descricao": vrDescricao} for vrNome, vrDescricao in vrAttributes.items()]


def _extract_python_methods(prClassNode):
    vrMethods = []

    for vrItem in prClassNode.body:
        if not isinstance(vrItem, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        vrParams = [vrArg.arg for vrArg in vrItem.args.args if vrArg.arg != "self"]

        vrRaises = sorted({
            _ast_expr_to_name(vrRaiseNode.exc.func if isinstance(vrRaiseNode.exc, ast.Call) else vrRaiseNode.exc)
            for vrRaiseNode in ast.walk(vrItem)
            if isinstance(vrRaiseNode, ast.Raise) and vrRaiseNode.exc is not None
        })

        vrMethods.append({
            "nome": vrItem.name,
            "parametros": vrParams,
            "docstring": ast.get_docstring(vrItem),
            "decoradores": [_ast_expr_to_name(vrDec) for vrDec in vrItem.decorator_list],
            "excecoes": vrRaises,
            "assincrono": isinstance(vrItem, ast.AsyncFunctionDef),
        })

    return vrMethods


def _extract_generic_classes(prSourceCode, prRelativePath, prExtension):
    vrPattern = _CLASS_REGEX_PATTERNS[prExtension]
    vrClasses = []

    for vrIndex, vrLine in enumerate(prSourceCode.splitlines(), start=1):
        vrMatch = vrPattern.search(vrLine)
        if not vrMatch:
            continue

        vrNome = vrMatch.group(1)
        vrBase = vrMatch.group(2) if vrMatch.lastindex and vrMatch.lastindex >= 2 else None

        vrClasses.append({
            "nome": vrNome,
            "arquivo": prRelativePath,
            "linha": vrIndex,
            "bases": [vrBase] if vrBase else [],
            "docstring": None,
            "atributos": [],
            "metodos": [],
            "linguagem": prExtension.lstrip("."),
        })

    return vrClasses


# ---------------------------------------------------------------------------
# Exceções
# ---------------------------------------------------------------------------

def find_exceptions(prDocuments):
    """Percorre os Documents do repositório e retorna um dict agrupando as
    ocorrências de exceções pelo nome do tipo de exceção:
    {"MinhaExcecao": [{"tipo": "lançada"|"tratada"|"definida", "arquivo":..., "linha":...}, ...]}
    """
    vrGrouped = {}

    for vrDoc in prDocuments:
        vrRelativePath = vrDoc.metadata.get("source", "desconhecido")
        vrExtension = vrDoc.metadata.get("extension", "")

        if vrExtension == ".py":
            vrOccurrences = _extract_python_exceptions(vrDoc.page_content, vrRelativePath)
        elif vrExtension in consts.CODE_ANALYSIS_EXTENSIONS:
            vrOccurrences = _extract_generic_exceptions(vrDoc.page_content, vrRelativePath)
        else:
            vrOccurrences = []

        for vrOcorrencia in vrOccurrences:
            vrNome = vrOcorrencia["nome"]
            if not vrNome or not vrNome[0].isalpha():
                continue
            vrGrouped.setdefault(vrNome, []).append(vrOcorrencia)

    return vrGrouped


def _extract_python_exceptions(prSourceCode, prRelativePath):
    vrOccurrences = []

    try:
        vrTree = ast.parse(prSourceCode)
    except (SyntaxError, ValueError):
        return vrOccurrences

    for vrNode in ast.walk(vrTree):
        if isinstance(vrNode, ast.ClassDef):
            vrBases = [_ast_expr_to_name(vrBase) for vrBase in vrNode.bases]
            if any(_EXCEPTION_BASE_PATTERN.search(vrBase) for vrBase in vrBases):
                vrOccurrences.append({
                    "nome": vrNode.name,
                    "tipo": "definida",
                    "arquivo": prRelativePath,
                    "linha": vrNode.lineno,
                })

        elif isinstance(vrNode, ast.Raise) and vrNode.exc is not None:
            vrExpr = vrNode.exc.func if isinstance(vrNode.exc, ast.Call) else vrNode.exc
            vrNome = _ast_expr_to_name(vrExpr).split(".")[-1]
            vrOccurrences.append({
                "nome": vrNome,
                "tipo": "lançada",
                "arquivo": prRelativePath,
                "linha": vrNode.lineno,
            })

        elif isinstance(vrNode, ast.ExceptHandler) and vrNode.type is not None:
            vrTypes = vrNode.type.elts if isinstance(vrNode.type, ast.Tuple) else [vrNode.type]
            for vrTypeExpr in vrTypes:
                vrNome = _ast_expr_to_name(vrTypeExpr).split(".")[-1]
                vrOccurrences.append({
                    "nome": vrNome,
                    "tipo": "tratada",
                    "arquivo": prRelativePath,
                    "linha": vrNode.lineno,
                })

    return vrOccurrences


def _extract_generic_exceptions(prSourceCode, prRelativePath):
    vrOccurrences = []

    for vrIndex, vrLine in enumerate(prSourceCode.splitlines(), start=1):
        for vrPattern, vrTipo in _GENERIC_EXCEPTION_LINE_PATTERNS:
            for vrMatch in vrPattern.finditer(vrLine):
                vrOccurrences.append({
                    "nome": vrMatch.group(1),
                    "tipo": vrTipo,
                    "arquivo": prRelativePath,
                    "linha": vrIndex,
                })

        vrClassMatch = _GENERIC_EXCEPTION_CLASS_PATTERN.search(vrLine)
        if vrClassMatch:
            vrOccurrences.append({
                "nome": vrClassMatch.group(1),
                "tipo": "definida",
                "arquivo": prRelativePath,
                "linha": vrIndex,
            })

    return vrOccurrences
