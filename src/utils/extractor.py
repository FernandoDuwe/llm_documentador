import os

import pymupdf4llm
from langchain_core.documents import Document

import utils.consts as consts


def extract_pdf(prFilePath):
    vrPDF = pymupdf4llm.to_markdown(prFilePath)
    return vrPDF


def extract_text(prFilePath):
    with open(prFilePath, 'r', encoding="utf-8") as file:
        vrText = file.read()

    return vrText


def _is_probably_binary(prFilePath, prSampleSize=2048):
    """Heurística simples: se houver byte nulo na amostra inicial, trata como binário."""
    try:
        with open(prFilePath, 'rb') as vrFile:
            vrSample = vrFile.read(prSampleSize)
        return b"\x00" in vrSample
    except OSError:
        return True


def _should_skip_dir(prDirName, prExcludeDirs):
    return prDirName in prExcludeDirs or prDirName.startswith(".")


def _should_include_file(prFileName, prExtensions, prExcludeFiles):
    if prFileName in prExcludeFiles:
        return False

    vrExtension = os.path.splitext(prFileName)[1].lower()
    return vrExtension in prExtensions


def extract_repository(
    prRepoPath,
    prExtensions=None,
    prExcludeDirs=None,
    prExcludeFiles=None,
    prMaxFileSizeKb=None,
):
    """Percorre recursivamente um repositório de código e retorna uma lista de
    Document (langchain), um por arquivo, com o conteúdo do arquivo e metadados
    (caminho relativo e extensão). Arquivos binários, muito grandes ou em
    diretórios ignorados (ex: .git, node_modules, venv) não são incluídos.
    """
    if not os.path.isdir(prRepoPath):
        raise FileNotFoundError(f"Repositório não encontrado: {prRepoPath}")

    vrExtensions = prExtensions if prExtensions is not None else consts.CODE_FILE_EXTENSIONS
    vrExcludeDirs = prExcludeDirs if prExcludeDirs is not None else consts.EXCLUDE_DIRS
    vrExcludeFiles = prExcludeFiles if prExcludeFiles is not None else consts.EXCLUDE_FILES
    vrMaxFileSizeKb = prMaxFileSizeKb if prMaxFileSizeKb is not None else consts.MAX_FILE_SIZE_KB
    vrMaxFileSizeBytes = vrMaxFileSizeKb * 1024

    vrDocuments = []

    for vrRoot, vrDirs, vrFiles in os.walk(prRepoPath):
        vrDirs[:] = [vrDir for vrDir in vrDirs if not _should_skip_dir(vrDir, vrExcludeDirs)]

        for vrFileName in sorted(vrFiles):
            if not _should_include_file(vrFileName, vrExtensions, vrExcludeFiles):
                continue

            vrFullPath = os.path.join(vrRoot, vrFileName)

            try:
                if os.path.getsize(vrFullPath) > vrMaxFileSizeBytes:
                    continue
            except OSError:
                continue

            if _is_probably_binary(vrFullPath):
                continue

            try:
                with open(vrFullPath, 'r', encoding='utf-8', errors='ignore') as vrFile:
                    vrContent = vrFile.read()
            except OSError:
                continue

            if not vrContent.strip():
                continue

            vrRelativePath = os.path.relpath(vrFullPath, prRepoPath).replace(os.sep, "/")

            vrDocuments.append(
                Document(
                    page_content=vrContent,
                    metadata={
                        "source": vrRelativePath,
                        "extension": os.path.splitext(vrFileName)[1].lower(),
                    },
                )
            )

    return vrDocuments


def generate_repository_tree(prRepoPath, prExcludeDirs=None):
    """Gera uma representação em árvore (texto) da estrutura de pastas/arquivos
    do repositório, para ser incluída como referência na documentação gerada.
    """
    vrExcludeDirs = prExcludeDirs if prExcludeDirs is not None else consts.EXCLUDE_DIRS

    vrLines = [os.path.basename(os.path.normpath(prRepoPath)) or prRepoPath]

    def vrWalk(prCurrentPath, prPrefix):
        try:
            vrEntries = sorted(os.listdir(prCurrentPath))
        except OSError:
            return

        vrEntries = [
            vrEntry for vrEntry in vrEntries
            if not (os.path.isdir(os.path.join(prCurrentPath, vrEntry)) and _should_skip_dir(vrEntry, vrExcludeDirs))
        ]

        for vrIndex, vrEntry in enumerate(vrEntries):
            vrIsLast = vrIndex == len(vrEntries) - 1
            vrConnector = "└── " if vrIsLast else "├── "
            vrEntryPath = os.path.join(prCurrentPath, vrEntry)

            vrLines.append(f"{prPrefix}{vrConnector}{vrEntry}")

            if os.path.isdir(vrEntryPath):
                vrExtension = "    " if vrIsLast else "│   "
                vrWalk(vrEntryPath, prPrefix + vrExtension)

    vrWalk(prRepoPath, "")

    return "\n".join(vrLines)
