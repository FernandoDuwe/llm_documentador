import os
import re

import utils.consts as consts
import utils.extractor as extractor
import utils.code_analyzer as code_analyzer
from langchain_core.documents import Document
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser


# ---------------------------------------------------------------------------
# Infraestrutura RAG (base vetorial, LLM, prompts)
# ---------------------------------------------------------------------------

def CreateVectorStore(prDocuments):
    """Recebe uma lista de Document (um por arquivo do repositório), quebra o
    conteúdo em chunks preservando os metadados (ex: caminho do arquivo de
    origem) e monta a base vetorial FAISS usada na recuperação (RAG).
    """
    vrTextSplitter = RecursiveCharacterTextSplitter(
        chunk_size=consts.CHUNK_SIZE,
        chunk_overlap=consts.CHUNK_OVERLAP,
    )
    vrChunks = vrTextSplitter.split_documents(prDocuments)

    # Certifique-se que o modelo de embeddings está baixado no Ollama
    vrEmbeddings = OllamaEmbeddings(
        model=consts.MODEL_TYPE_OLLAMA_EMBEDDINGS,
        base_url=consts.PATH_OLLAMA
    )

    if consts.USE_FAISS_CACHE and os.path.isdir(consts.PATH_FAISS_INDEX):
        try:
            return FAISS.load_local(
                consts.PATH_FAISS_INDEX,
                vrEmbeddings,
                allow_dangerous_deserialization=True,
            )
        except Exception as vrError:
            print(f"Falha ao carregar o índice FAISS em cache: {vrError}. Recriando...")

    vrVectorStore = FAISS.from_documents(vrChunks, vrEmbeddings)

    if consts.USE_FAISS_CACHE:
        os.makedirs(consts.PATH_FAISS_INDEX, exist_ok=True)
        vrVectorStore.save_local(consts.PATH_FAISS_INDEX)

    return vrVectorStore


def CreateLLM():
    return ChatOllama(
        model=consts.MODEL_TYPE_OLLAMA,
        temperature=consts.TEMPERATURE_LOW_CREATIVITY,
        top_p=consts.TOP_P,
        top_k=consts.TOP_K,
        base_url=consts.PATH_OLLAMA,
        # num_predict=consts.MAX_NEW_TOKENS_LONG
    )


def LoadPromptTemplate(prPromptFile=None):
    vrPromptFile = prPromptFile if prPromptFile is not None else consts.FILE_CONFIG_PROMPT

    with open(vrPromptFile, 'r', encoding='utf-8') as vrFile:
        vrPrompt = vrFile.read()

    return PromptTemplate.from_template(vrPrompt)


def GenerateArticleBody(prRetriever, prLLM, prPromptObj, prQuery):
    """Executa a cadeia RAG (recuperação + prompt + LLM) para uma única
    consulta e retorna o corpo (em Markdown) de UM artigo.
    """
    # --- ARQUITETURA LCEL ---
    # 1. Recupera trechos relevantes do repositório para o 'context' usando a query
    # 2. Passa a 'query' adiante
    # 3. Formata o prompt, envia ao LLM e extrai o texto
    vrChain = (
        {"context": prRetriever, "query": RunnablePassthrough()}
        | prPromptObj
        | prLLM
        | StrOutputParser()
    )

    vrResult = vrChain.invoke(prQuery).strip()
    return vrResult


def DiscoverFunctionalities(prRetriever, prLLM):
    """Usa o LLM (com contexto recuperado do repositório) para identificar as
    principais funcionalidades/módulos funcionais do sistema, usadas para
    agrupar os artigos de regras de negócio.
    """
    vrPromptObj = LoadPromptTemplate(consts.FILE_CONFIG_PROMPT_FUNCIONALIDADES)

    vrChain = (
        {"context": prRetriever}
        | vrPromptObj
        | prLLM
        | StrOutputParser()
    )

    vrRaw = vrChain.invoke(consts.QUERY_DESCOBRIR_FUNCIONALIDADES).strip()
    return _parse_list_response(vrRaw)


def _parse_list_response(prRaw):
    vrItems = []
    vrSeen = set()

    for vrLine in prRaw.splitlines():
        vrClean = vrLine.strip()
        vrClean = re.sub(r"^[\-\*•]\s*", "", vrClean)
        vrClean = re.sub(r"^\d+[\.\)]\s*", "", vrClean)
        vrClean = vrClean.strip(" \"'`")

        if not vrClean:
            continue

        vrKey = vrClean.lower()
        if vrKey in vrSeen:
            continue

        vrSeen.add(vrKey)
        vrItems.append(vrClean)

    return vrItems[:consts.MAX_FUNCIONALIDADES]


# ---------------------------------------------------------------------------
# Utilitários de nomes de arquivo
# ---------------------------------------------------------------------------

def slugify(prText):
    vrText = (
        (prText or "item")
        .lower()
        .replace("ã", "a").replace("á", "a").replace("â", "a").replace("à", "a")
        .replace("é", "e").replace("ê", "e")
        .replace("í", "i")
        .replace("ó", "o").replace("ô", "o").replace("õ", "o")
        .replace("ú", "u")
        .replace("ç", "c")
    )
    vrText = re.sub(r"[^a-z0-9]+", "-", vrText).strip("-")
    return vrText or "item"


def _unique_filename(prUsedNames, prBaseSlug):
    vrCandidate = prBaseSlug
    vrCounter = 2

    while vrCandidate in prUsedNames:
        vrCandidate = f"{prBaseSlug}-{vrCounter}"
        vrCounter += 1

    prUsedNames.add(vrCandidate)
    return vrCandidate


def _load_article_format_template():
    vrTemplate = getattr(consts, "ARTICLE_FORMAT_TEMPLATE", None)
    if vrTemplate:
        return vrTemplate

    if os.path.exists(consts.FILE_CONFIG_ARTICLE_FORMAT):
        with open(consts.FILE_CONFIG_ARTICLE_FORMAT, "r", encoding="utf-8") as vrFile:
            return vrFile.read().strip("\n")

    return "# {titulo}\n\n{conteudo}\n"


def _render_article_content(prTitulo, prConteudo):
    vrTemplate = _load_article_format_template()
    return vrTemplate.format(titulo=prTitulo, conteudo=prConteudo)


def _write_article(prOutputDir, prFileName, prTitulo, prConteudo):
    os.makedirs(prOutputDir, exist_ok=True)
    vrFilePath = os.path.join(prOutputDir, prFileName)

    with open(vrFilePath, "w", encoding="utf-8") as vrFile:
        vrFile.write(_render_article_content(prTitulo, prConteudo))

    return vrFilePath


# ---------------------------------------------------------------------------
# Artigos gerais (visão geral, estrutura do código)
# ---------------------------------------------------------------------------

def _normalize_lines(prValue):
    if not prValue:
        return []

    if isinstance(prValue, (list, tuple, set)):
        return [str(v).strip() for v in prValue if str(v).strip()]

    return [vrLine.strip() for vrLine in str(prValue).splitlines() if vrLine.strip()]


def _resolve_general_sections(prSections=None):
    if prSections is not None:
        return prSections

    vrCustomThemes = _normalize_lines(consts.ARTICLE_THEMES)
    if vrCustomThemes:
        return [
            {
                "titulo": vrTema,
                "consulta": f"Descreva detalhadamente o tema '{vrTema}'.",
            }
            for vrTema in vrCustomThemes
        ]

    return consts.DOC_SECTIONS_GERAIS


def _resolve_functionalities(prFunctionalities=None):
    if prFunctionalities is not None:
        return _normalize_lines(prFunctionalities)

    vrCustomFunctionalities = _normalize_lines(consts.CUSTOM_FUNCTIONALITIES)
    if vrCustomFunctionalities:
        return vrCustomFunctionalities

    return None


def GenerateGeneralArticles(prRetriever, prLLM, prPromptObj, prOutputDir, prSections=None):
    vrSections = _resolve_general_sections(prSections)
    vrArticles = []

    for vrIndex, vrSection in enumerate(vrSections, start=1):
        vrTitulo = vrSection["titulo"]
        print(f"Gerando artigo geral: {vrTitulo}...")

        vrConteudo = GenerateArticleBody(prRetriever, prLLM, prPromptObj, vrSection["consulta"])
        vrFileName = f"{vrIndex:02d}-{slugify(vrTitulo)}.md"
        _write_article(prOutputDir, vrFileName, vrTitulo, vrConteudo)

        vrArticles.append({"titulo": vrTitulo, "caminho_relativo": vrFileName})

    return vrArticles


# ---------------------------------------------------------------------------
# Regras de negócio, agrupadas por funcionalidade
# ---------------------------------------------------------------------------

def GenerateBusinessRuleArticles(prRetriever, prLLM, prPromptObj, prOutputDir, prFunctionalities=None):
    if (not consts.GENERATE_ARTICLES_REGRAS_NEGOCIO):
        return []

    vrFuncionalidades = _resolve_functionalities(prFunctionalities)

    if vrFuncionalidades is None:
        print("Identificando as principais funcionalidades do sistema...")
        vrFuncionalidades = DiscoverFunctionalities(prRetriever, prLLM)

    if not vrFuncionalidades:
        print("Nenhuma funcionalidade foi identificada; artigos de regras de negócio não serão gerados.")
        return []

    vrUsedNames = set()
    vrArticles = []

    for vrFuncionalidade in vrFuncionalidades:
        print(f"Gerando artigo de regras de negócio: {vrFuncionalidade}...")

        vrQuery = consts.QUERY_REGRA_NEGOCIO_POR_FUNCIONALIDADE.format(funcionalidade=vrFuncionalidade)
        vrConteudo = GenerateArticleBody(prRetriever, prLLM, prPromptObj, vrQuery)

        vrSlug = _unique_filename(vrUsedNames, slugify(vrFuncionalidade))
        vrFileName = f"{vrSlug}.md"
        _write_article(prOutputDir, vrFileName, f"Regras de Negócio: {vrFuncionalidade}", vrConteudo)

        vrArticles.append({
            "titulo": vrFuncionalidade,
            "caminho_relativo": f"{os.path.basename(prOutputDir)}/{vrFileName}",
        })

    return vrArticles


# ---------------------------------------------------------------------------
# Exceções (um artigo por exceção encontrada)
# ---------------------------------------------------------------------------

def GenerateExceptionArticles(prDocuments, prRetriever, prLLM, prPromptObj, prOutputDir):
    if (not consts.GENERATE_ARTICLES_EXCECOES):
        return []

    print("Analisando o código em busca de exceções/erros...")
    vrGrouped = code_analyzer.find_exceptions(prDocuments)

    if not vrGrouped:
        print("Nenhuma exceção foi identificada; artigos de exceções não serão gerados.")
        return []

    vrItems = sorted(vrGrouped.items(), key=lambda vrItem: vrItem[0].lower())

    if len(vrItems) > consts.MAX_EXCECOES:
        print(f"{len(vrItems)} exceções encontradas; limitando aos {consts.MAX_EXCECOES} primeiros artigos.")
        vrItems = vrItems[:consts.MAX_EXCECOES]

    vrUsedNames = set()
    vrArticles = []

    for vrNome, vrOcorrencias in vrItems:
        print(f"Gerando artigo de exceção: {vrNome}...")

        vrOcorrenciasUnicas = sorted({
            f"{vrOcorrencia['arquivo']}:{vrOcorrencia['linha']} ({vrOcorrencia['tipo']})"
            for vrOcorrencia in vrOcorrencias
        })
        vrResumoOcorrencias = ", ".join(vrOcorrenciasUnicas[:15])

        vrQuery = consts.QUERY_EXCECAO.format(nome=vrNome, ocorrencias=vrResumoOcorrencias)
        vrAnalise = GenerateArticleBody(prRetriever, prLLM, prPromptObj, vrQuery)

        vrTabelaOcorrencias = "\n".join(
            f"| `{vrOcorrencia['arquivo']}` | {vrOcorrencia['linha']} | {vrOcorrencia['tipo']} |"
            for vrOcorrencia in sorted(vrOcorrencias, key=lambda vrO: (vrO['arquivo'], vrO['linha']))
        )

        vrConteudo = (
            "## Ocorrências no Código\n\n"
            "| Arquivo | Linha | Tipo |\n"
            "|---|---|---|\n"
            f"{vrTabelaOcorrencias}\n\n"
            "## Análise\n\n"
            f"{vrAnalise}\n"
        )

        vrSlug = _unique_filename(vrUsedNames, slugify(vrNome))
        vrFileName = f"{vrSlug}.md"
        _write_article(prOutputDir, vrFileName, vrNome, vrConteudo)

        vrArticles.append({
            "titulo": vrNome,
            "caminho_relativo": f"{os.path.basename(prOutputDir)}/{vrFileName}",
        })

    return vrArticles


# ---------------------------------------------------------------------------
# Classes (um artigo por classe encontrada)
# ---------------------------------------------------------------------------

def GenerateClassArticles(prDocuments, prRetriever, prLLM, prPromptObj, prOutputDir):
    if (not consts.GENERATE_ARTICLES_CLASSES):
        return []

    print("Analisando o código em busca de classes...")
    vrClasses = code_analyzer.find_classes(prDocuments)

    if not vrClasses:
        print("Nenhuma classe foi identificada; artigos de classes não serão gerados.")
        return []

    if len(vrClasses) > consts.MAX_CLASSES:
        print(f"{len(vrClasses)} classes encontradas; limitando aos {consts.MAX_CLASSES} primeiros artigos.")
        vrClasses = vrClasses[:consts.MAX_CLASSES]

    vrUsedNames = set()
    vrArticles = []

    for vrClasse in vrClasses:
        vrNome = vrClasse["nome"]
        vrArquivo = vrClasse["arquivo"]
        print(f"Gerando artigo de classe: {vrNome} ({vrArquivo})...")

        vrQuery = consts.QUERY_CLASSE.format(nome=vrNome, arquivo=vrArquivo)
        vrAnalise = GenerateArticleBody(prRetriever, prLLM, prPromptObj, vrQuery)

        vrConteudo = _build_class_article_body(vrClasse, vrAnalise)

        vrSlug = _unique_filename(vrUsedNames, slugify(vrNome))
        vrFileName = f"{vrSlug}.md"
        _write_article(prOutputDir, vrFileName, vrNome, vrConteudo)

        vrArticles.append({
            "titulo": f"{vrNome} ({vrArquivo})",
            "caminho_relativo": f"{os.path.basename(prOutputDir)}/{vrFileName}",
        })

    return vrArticles


def _build_class_article_body(prClasse, prAnalise):
    vrPartes = []

    vrHeranca = ", ".join(prClasse["bases"]) if prClasse["bases"] else "—"
    vrPartes.append("## Localização\n")
    vrPartes.append(f"- **Arquivo**: `{prClasse['arquivo']}` (linha {prClasse['linha']})")
    vrPartes.append(f"- **Linguagem**: {prClasse['linguagem']}")
    vrPartes.append(f"- **Herança/Interfaces**: {vrHeranca}\n")

    if prClasse.get("docstring"):
        vrPartes.append("## Descrição no Código\n")
        vrPartes.append(f"{prClasse['docstring']}\n")

    vrPartes.append("## Atributos\n")
    if prClasse["atributos"]:
        vrPartes.append("| Atributo | Tipo/Origem |")
        vrPartes.append("|---|---|")
        for vrAtributo in prClasse["atributos"]:
            vrPartes.append(f"| `{vrAtributo['nome']}` | {vrAtributo['descricao']} |")
        vrPartes.append("")
    else:
        vrPartes.append(
            "Não foi possível extrair estaticamente os atributos desta classe. "
            "Consulte a análise abaixo, gerada a partir do código-fonte.\n"
        )

    vrPartes.append("## Métodos\n")
    if prClasse["metodos"]:
        vrPartes.append("| Método | Parâmetros | Assíncrono | Exceções que pode lançar |")
        vrPartes.append("|---|---|---|---|")
        for vrMetodo in prClasse["metodos"]:
            vrParametros = ", ".join(vrMetodo["parametros"]) if vrMetodo["parametros"] else "—"
            vrAssincrono = "Sim" if vrMetodo["assincrono"] else "Não"
            vrExcecoes = ", ".join(vrMetodo["excecoes"]) if vrMetodo["excecoes"] else "—"
            vrPartes.append(f"| `{vrMetodo['nome']}` | {vrParametros} | {vrAssincrono} | {vrExcecoes} |")
        vrPartes.append("")
    else:
        vrPartes.append(
            "Não foi possível extrair estaticamente os métodos desta classe. "
            "Consulte a análise abaixo, gerada a partir do código-fonte.\n"
        )

    vrPartes.append("## Análise: Propósito e Comportamento\n")
    vrPartes.append(f"{prAnalise}\n")

    return "\n".join(vrPartes)


# ---------------------------------------------------------------------------
# Índice / orquestração principal
# ---------------------------------------------------------------------------

def GenerateIndex(prOutputDir, prRepoName, prTree, prGeneralArticles, prBusinessRuleArticles, prExceptionArticles, prClassArticles):
    vrPartes = [
        f"# Documentação Técnica do Repositório: {prRepoName}\n",
        (
            "> Documentação gerada automaticamente a partir da análise do código-fonte. "
            "Cada tópico abaixo é um artigo Markdown independente, destinado a "
            "desenvolvedores, analistas de negócio e analistas de sistemas.\n"
        ),
        "## Estrutura de Arquivos\n",
        f"```\n{prTree}\n```\n",
    ]

    def vrAddSecao(prTituloSecao, prArtigos):
        vrPartes.append(f"## {prTituloSecao}\n")
        if not prArtigos:
            vrPartes.append("_Nenhum artigo gerado nesta categoria._\n")
            return
        for vrArtigo in prArtigos:
            vrPartes.append(f"- [{vrArtigo['titulo']}]({vrArtigo['caminho_relativo']})")
        vrPartes.append("")

    vrAddSecao("Visão Geral e Arquitetura", prGeneralArticles)
    vrAddSecao("Regras de Negócio (por Funcionalidade)", prBusinessRuleArticles)
    vrAddSecao("Exceções e Erros", prExceptionArticles)
    vrAddSecao("Classes", prClassArticles)

    vrConteudo = "\n".join(vrPartes)

    os.makedirs(prOutputDir, exist_ok=True)
    vrFilePath = os.path.join(prOutputDir, "README.md")

    with open(vrFilePath, "w", encoding="utf-8") as vrFile:
        vrFile.write(vrConteudo)

    return vrFilePath


def GenerateRepositoryDocumentation(prRepoPath, prOutputDir, prExtraContextText=None, prThemes=None, prFunctionalities=None):
    """Ponto de entrada principal: lê todo o código-fonte do repositório em
    `prRepoPath`, monta uma base de conhecimento (RAG) e gera múltiplos
    artigos Markdown, um por tópico:
      - Visão geral e arquitetura / estrutura do código (artigos gerais);
      - Um artigo de regras de negócio por funcionalidade identificada;
      - Um artigo por exceção/erro encontrado no código;
      - Um artigo por classe encontrada no código (atributos, métodos, propósito).
    Um índice (README.md) é gerado em `prOutputDir` linkando todos os artigos.
    """
    print(f"Lendo repositório: {prRepoPath}")
    vrRepoDocuments = extractor.extract_repository(prRepoPath)

    if not vrRepoDocuments:
        raise ValueError(
            f"Nenhum arquivo de código suportado foi encontrado em '{prRepoPath}'. "
            "Verifique o caminho informado e as extensões configuradas em consts.CODE_FILE_EXTENSIONS."
        )

    print(f"{len(vrRepoDocuments)} arquivo(s) encontrado(s) e serão analisados.")

    vrIndexDocuments = vrRepoDocuments
    if prExtraContextText:
        vrIndexDocuments = vrRepoDocuments + [
            Document(page_content=prExtraContextText, metadata={"source": "analise_tecnica.pdf"})
        ]

    print("Gerando embeddings e montando a base vetorial (RAG)...")
    vrVectorStore = CreateVectorStore(vrIndexDocuments)
    vrRetriever = vrVectorStore.as_retriever(search_kwargs={"k": consts.RETRIEVER_K})

    vrLLM = CreateLLM()
    vrPromptObj = LoadPromptTemplate()

    vrRepoName = os.path.basename(os.path.normpath(prRepoPath)) or prRepoPath
    vrTree = extractor.generate_repository_tree(prRepoPath)

    os.makedirs(prOutputDir, exist_ok=True)
    vrPathRegras = os.path.join(prOutputDir, "regras-de-negocio")
    vrPathExcecoes = os.path.join(prOutputDir, "excecoes")
    vrPathClasses = os.path.join(prOutputDir, "classes")

    vrGeneralArticles = GenerateGeneralArticles(
        vrRetriever,
        vrLLM,
        vrPromptObj,
        prOutputDir,
        prSections=_resolve_general_sections(prThemes),
    )
    vrBusinessRuleArticles = GenerateBusinessRuleArticles(
        vrRetriever,
        vrLLM,
        vrPromptObj,
        vrPathRegras,
        prFunctionalities=prFunctionalities if prFunctionalities is not None else consts.CUSTOM_FUNCTIONALITIES,
    )

    vrExceptionArticles = GenerateExceptionArticles(vrRepoDocuments, vrRetriever, vrLLM, vrPromptObj, vrPathExcecoes)
    vrClassArticles = GenerateClassArticles(vrRepoDocuments, vrRetriever, vrLLM, vrPromptObj, vrPathClasses)

    vrIndexPath = GenerateIndex(
        prOutputDir,
        vrRepoName,
        vrTree,
        vrGeneralArticles,
        vrBusinessRuleArticles,
        vrExceptionArticles,
        vrClassArticles,
    )

    vrTotal = len(vrGeneralArticles) + len(vrBusinessRuleArticles) + len(vrExceptionArticles) + len(vrClassArticles)
    print(
        f"\nDocumentação gerada em: {prOutputDir}\n"
        f"  - Índice: {vrIndexPath}\n"
        f"  - Artigos gerais: {len(vrGeneralArticles)}\n"
        f"  - Regras de negócio: {len(vrBusinessRuleArticles)}\n"
        f"  - Exceções: {len(vrExceptionArticles)}\n"
        f"  - Classes: {len(vrClassArticles)}\n"
        f"  - Total de artigos: {vrTotal}"
    )

    return prOutputDir
