import os
import utils.consts as consts
import utils.extractor as extractor

def main():
    os.makedirs(consts.PATH_INPUT, exist_ok=True)
    os.makedirs(consts.PATH_OUTPUT, exist_ok=True)

    vrPDFData = extractor.extract_data_from_pdf(consts.PATH_INPUT)
    vrTextData = extractor.extract_data_from_text(consts.PATH_INPUT)

if __name__ == "__main__":
    main()