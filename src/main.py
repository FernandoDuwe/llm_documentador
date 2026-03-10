import os
import utils.consts as consts
import utils.extractor as extractor
import utils.models as models

def main():
    os.makedirs(consts.PATH_INPUT, exist_ok=True)
    os.makedirs(consts.PATH_OUTPUT, exist_ok=True)

    # Lendo o conteúdo dos arquivos de entrada
    vrPDFData = extractor.extract_pdf(consts.PATH_INPUT + "/analise_tecnica.pdf")
    vrTextData = extractor.extract_text(consts.PATH_INPUT + "/exemplo_codigo.py")

    # Processando
    vrResult = models.Execute(consts.PROMPT_USER, vrTextData, vrPDFData);

    # Salvando o resultado em um novo arquivo
    with open(consts.PATH_OUTPUT + "/result.md", "w") as vrFile:
        vrFile.write(vrResult)

if __name__ == "__main__":
    main()