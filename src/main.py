import os
import sys

import utils.consts as consts
import utils.extractor as extractor
import utils.models as models


def resolve_repo_path():
    """O caminho do repositório a documentar pode ser informado como argumento
    de linha de comando (`python src/main.py /caminho/do/repo`), pela variável
    de ambiente REPO_PATH, ou, na ausência de ambos, assume-se `./input/repository`.
    """
    if len(sys.argv) > 1:
        return sys.argv[1]

    return consts.PATH_REPO_DEFAULT


def main():
    os.makedirs(consts.PATH_INPUT, exist_ok=True)
    os.makedirs(consts.PATH_OUTPUT, exist_ok=True)

    vrRepoPath = resolve_repo_path()

    if not os.path.isdir(vrRepoPath):
        print(
            f"Repositório não encontrado em '{vrRepoPath}'.\n"
            "Coloque o código a ser documentado em './input/repository', informe o caminho "
            "como argumento (`python src/main.py /caminho/do/repositorio`) ou defina a "
            "variável de ambiente REPO_PATH."
        )
        sys.exit(1)

    # Contexto complementar opcional (ex: análise técnica/regras de negócio em PDF)
    vrExtraContext = None
    if os.path.exists(consts.FILE_ANALISE_TECNICA):
        print(f"Análise técnica complementar encontrada: {consts.FILE_ANALISE_TECNICA}")
        vrExtraContext = extractor.extract_pdf(consts.FILE_ANALISE_TECNICA)

    models.GenerateRepositoryDocumentation(
        vrRepoPath,
        consts.PATH_OUTPUT_ARTICLES,
        prExtraContextText=vrExtraContext,
    )


if __name__ == "__main__":
    main()
