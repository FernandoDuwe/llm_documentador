import os

MODEL_TYPE_OLLAMA = "qwen2.5-coder:1.5b" # "qwen2.5-coder:7b"
MODEL_TYPE_OLLAMA_EMBEDDINGS = "nomic-embed-text"

# Files de prompt
FILE_CONFIG_PROMPT = "./config/prompt.txt"
FILE_CONFIG_PROMPT_FUNCIONALIDADES = "./config/prompt_funcionalidades.txt"
FILE_CONFIG_ARTICLE_FORMAT = "./config/article_format.txt"
FILE_CONFIG_CUSTOM_FUNCTIONALITIES = "./config/functionalidades.txt"

# Template usado para escrever cada artigo Markdown.
# Pode ser sobrescrito por variável de ambiente ARTICLE_FORMAT_TEMPLATE.
ARTICLE_FORMAT_TEMPLATE = os.environ.get("ARTICLE_FORMAT_TEMPLATE")


def _read_optional_config_text(prFilePath):
    if not prFilePath or not os.path.exists(prFilePath):
        return None

    with open(prFilePath, "r", encoding="utf-8") as vrFile:
        vrContent = vrFile.read().strip()

    return vrContent or None

# Path
PATH_INPUT = "./input"
PATH_OUTPUT = "./output"
PATH_OLLAMA = "http://ollama:11434"
PATH_FAISS_INDEX = os.environ.get("FAISS_INDEX_PATH", PATH_OUTPUT + "/faiss_index")
USE_FAISS_CACHE = os.environ.get("USE_FAISS_CACHE", "true").lower() in {"1", "true", "yes", "on"}

# Repositório de código a ser documentado.
# Pode ser sobrescrito por variável de ambiente REPO_PATH ou por argumento de linha de comando
# (ex: `python src/main.py /caminho/para/o/repositorio`).
PATH_REPO_DEFAULT = os.environ.get("REPO_PATH", PATH_INPUT + "/repository")

# Arquivo opcional com análise técnica/regras de negócio complementares.
# Se existir, seu conteúdo é incorporado como contexto adicional na base de conhecimento.
FILE_ANALISE_TECNICA = PATH_INPUT + "/analise_tecnica.pdf"

# Pasta com a documentação consolidada do repositório (um artigo Markdown por tópico)
PATH_OUTPUT_ARTICLES = PATH_OUTPUT + "/documentacao"
PATH_OUTPUT_REGRAS_NEGOCIO = PATH_OUTPUT_ARTICLES + "/regras-de-negocio"
PATH_OUTPUT_EXCECOES = PATH_OUTPUT_ARTICLES + "/excecoes"
PATH_OUTPUT_CLASSES = PATH_OUTPUT_ARTICLES + "/classes"
FILE_OUTPUT_INDEX = PATH_OUTPUT_ARTICLES + "/README.md"

# Extensões de arquivos de código/config consideradas na leitura do repositório
CODE_FILE_EXTENSIONS = {
    ".py", ".pyw",
    ".js", ".jsx", ".ts", ".tsx", ".vue",
    ".java", ".kt", ".scala",
    ".cs", ".vb",
    ".go", ".rs",
    ".rb", ".php",
    ".c", ".h", ".cpp", ".hpp", ".cc",
    ".sql", ".pls", ".plsql",
    ".html", ".css", ".scss",
    ".json", ".yml", ".yaml", ".xml",
    ".sh", ".bat", ".ps1",
    ".md",
    ".dart"
}

# Extensões consideradas "código executável" para fins de análise estática de
# classes/exceções (fora deste conjunto, ex: .json/.md/.sql, não faz sentido buscar classes)
CODE_ANALYSIS_EXTENSIONS = {
    ".py", ".pyw",
    ".js", ".jsx", ".ts", ".tsx", ".vue",
    ".java", ".kt", ".scala",
    ".cs", ".vb",
    ".go", ".rs",
    ".rb", ".php",
    ".c", ".h", ".cpp", ".hpp", ".cc",
    ".dart",
}

# Diretórios ignorados durante a leitura do repositório
EXCLUDE_DIRS = {
    ".git", ".svn", ".hg",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "node_modules", "bower_components",
    "venv", ".venv", "env", ".env",
    "dist", "build", "target", "bin", "obj",
    ".idea", ".vscode",
    "output", "input",
}

# Arquivos individuais ignorados (lockfiles, binários gerados, etc.)
EXCLUDE_FILES = {
    "package-lock.json", "yarn.lock", "poetry.lock", "Pipfile.lock",
}

# Tamanho máximo (KB) de arquivo considerado - arquivos maiores são ignorados
# (normalmente indicam dados gerados/minificados e não código relevante para documentação)
MAX_FILE_SIZE_KB = 512

# Quantidade de trechos (chunks) recuperados da base vetorial por artigo gerado
RETRIEVER_K = 8

# Tamanho/sobreposição dos chunks usados na indexação vetorial do repositório
CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200

# Limites de segurança para evitar geração descontrolada de artigos em repositórios muito grandes
MAX_FUNCIONALIDADES = 12
MAX_EXCECOES = 60
MAX_CLASSES = 100

# Artigos "gerais" da documentação técnica (um arquivo Markdown por item desta lista).
# Cada item dispara uma consulta própria à base vetorial (RAG), permitindo que o
# modelo produza um conteúdo focado mesmo com uma janela de contexto pequena.
# Pode ser sobrescrito por variável de ambiente ARTICLE_THEMES (lista de temas, um por linha).
ARTICLE_THEMES = os.environ.get("ARTICLE_THEMES", "")
DOC_SECTIONS_GERAIS = [
    {
        "titulo": "Visão Geral e Arquitetura",
        "consulta": (
            "Descreva a visão geral do projeto: qual problema ele resolve, quais tecnologias, "
            "frameworks e linguagens são utilizados, e como os módulos/camadas se organizam e se "
            "comunicam (arquitetura). Inclua um diagrama Mermaid representando a arquitetura, se possível."
        ),
    },
    {
        "titulo": "Estrutura do Código e Componentes",
        "consulta": (
            "Detalhe tecnicamente os principais módulos, classes, funções e/ou endpoints do código: "
            "a responsabilidade de cada um, principais parâmetros de entrada e saída, e o fluxo de "
            "execução entre eles. Escreva para desenvolvedores e analistas de sistemas."
        ),
    },
]

# Funcionalidades personalizadas fornecidas pelo usuário ou por configuração.
# Cada funcionalidade deve estar listada em uma linha do arquivo de configuração.
# Se o arquivo estiver ausente ou em branco, esta variável fica como None.
CUSTOM_FUNCTIONALITIES = _read_optional_config_text(FILE_CONFIG_CUSTOM_FUNCTIONALITIES)

# Consulta usada para descobrir, via RAG, o contexto geral do repositório antes de
# pedir ao modelo para listar as principais funcionalidades/módulos funcionais.
QUERY_DESCOBRIR_FUNCIONALIDADES = (
    "Principais funcionalidades, módulos funcionais e regras de negócio do sistema."
)

# Template de consulta usada para gerar o artigo de regras de negócio de UMA funcionalidade
QUERY_REGRA_NEGOCIO_POR_FUNCIONALIDADE = (
    "Escreva um artigo detalhado sobre a funcionalidade \"{funcionalidade}\" voltado a analistas "
    "de sistemas e desenvolvedores. Explique a regra de negócio em questão, incluindo validações, "
    "cálculos, condições, fluxos de decisão e workflows relacionados, detalhando também a "
    "implementação no código, os principais pontos de entrada/saída, os módulos ou funções "
    "envolvidos e onde essa regra é disparada no sistema. Separe a descrição em quatro seções: "
    "1) Visão Geral, 2) Regras de Negócio, 3) Detalhes de Implementação, 4) Pontos de Disparo e Fluxos."
)

# Template de consulta usada para gerar o artigo de UMA exceção específica
QUERY_EXCECAO = (
    "Explique a exceção/erro \"{nome}\" encontrada no código (ocorrências conhecidas: "
    "{ocorrencias}). Descreva em que situação ela ocorre, como é tratada ou reportada, "
    "e qual o impacto para o usuário final ou para o sistema. Separe a descrição em três seções: 1) Visão Geral, 2) Condições de Ocorrência, 3) Tratamento e Impacto. "
)

# Template de consulta usada para gerar o artigo de UMA classe específica
QUERY_CLASSE = (
    "Explique o propósito e o funcionamento da classe \"{nome}\" (definida em {arquivo}): "
    "qual sua responsabilidade no sistema, como ela é utilizada, e o racional de negócio "
    "por trás do seu comportamento, caso aplicável. Separe a descrição em três seções: 1) Visão Geral, 2) Responsabilidades, 3) Fluxos e Workflows onde a classe é utilizada. "
)

# Temperature
TEMPERATURE_LOW_CREATIVITY = 0.1  # temperatura baixa = baixa criatividade do modelo
TEMPERATURE_BALANCED = 0.5  # temperatura equilibrada para melhor qualidade

# Generation parameters
MAX_NEW_TOKENS_SHORT = 512  # Para respostas curtas
MAX_NEW_TOKENS_MEDIUM = 1024  # Para respostas médias
MAX_NEW_TOKENS_LONG = 2048  # Para respostas longas
TOP_P = 0.5  # Para diversidade controlada nas respostas
TOP_K = 50  # Limita tokens a considerar

# Flags de geração de artigos
GENERATE_ARTICLES_REGRAS_NEGOCIO = True
GENERATE_ARTICLES_EXCECOES = False
GENERATE_ARTICLES_CLASSES = False