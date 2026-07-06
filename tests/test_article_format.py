import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

sys.modules.setdefault("pymupdf4llm", types.SimpleNamespace(to_markdown=lambda *_args, **_kwargs: ""))


class _PromptTemplate:
    def __init__(self, template):
        self.template = template

    @classmethod
    def from_template(cls, template):
        return cls(template)


class _RunnablePassthrough:
    pass


class _StrOutputParser:
    pass


class _Document:
    def __init__(self, page_content="", metadata=None):
        self.page_content = page_content
        self.metadata = metadata or {}


class _RecursiveCharacterTextSplitter:
    def __init__(self, *args, **kwargs):
        pass

    def split_documents(self, documents):
        return documents


class _FAISS:
    @classmethod
    def load_local(cls, *args, **kwargs):
        raise RuntimeError("not implemented")

    @classmethod
    def from_documents(cls, documents, embeddings):
        return cls()


class _ChatOllama:
    def __init__(self, *args, **kwargs):
        pass


class _OllamaEmbeddings:
    def __init__(self, *args, **kwargs):
        pass


langchain_core = types.ModuleType("langchain_core")
langchain_core_documents = types.ModuleType("langchain_core.documents")
langchain_core_documents.Document = _Document
langchain_core_prompts = types.ModuleType("langchain_core.prompts")
langchain_core_prompts.PromptTemplate = _PromptTemplate
langchain_core_runnables = types.ModuleType("langchain_core.runnables")
langchain_core_runnables.RunnablePassthrough = _RunnablePassthrough
langchain_core_output_parsers = types.ModuleType("langchain_core.output_parsers")
langchain_core_output_parsers.StrOutputParser = _StrOutputParser
sys.modules.setdefault("langchain_core", langchain_core)
sys.modules.setdefault("langchain_core.documents", langchain_core_documents)
sys.modules.setdefault("langchain_core.prompts", langchain_core_prompts)
sys.modules.setdefault("langchain_core.runnables", langchain_core_runnables)
sys.modules.setdefault("langchain_core.output_parsers", langchain_core_output_parsers)

langchain_ollama = types.ModuleType("langchain_ollama")
langchain_ollama.ChatOllama = _ChatOllama
langchain_ollama.OllamaEmbeddings = _OllamaEmbeddings
sys.modules.setdefault("langchain_ollama", langchain_ollama)

langchain_community = types.ModuleType("langchain_community")
langchain_community_vectorstores = types.ModuleType("langchain_community.vectorstores")
langchain_community_vectorstores.FAISS = _FAISS
sys.modules.setdefault("langchain_community", langchain_community)
sys.modules.setdefault("langchain_community.vectorstores", langchain_community_vectorstores)

langchain_text_splitters = types.ModuleType("langchain_text_splitters")
langchain_text_splitters.RecursiveCharacterTextSplitter = _RecursiveCharacterTextSplitter
sys.modules.setdefault("langchain_text_splitters", langchain_text_splitters)

import utils.models as models


class ArticleFormatTests(unittest.TestCase):
    def test_write_article_uses_configured_template(self):
        with patch.object(models.consts, "ARTICLE_FORMAT_TEMPLATE", "# {titulo}\n\n## Resumo\n\n{conteudo}\n"):
            with tempfile.TemporaryDirectory() as tmp_dir:
                output_path = models._write_article(tmp_dir, "sample.md", "Meu Título", "Texto de exemplo")
                with open(output_path, encoding="utf-8") as handle:
                    content = handle.read()

        self.assertEqual(content, "# Meu Título\n\n## Resumo\n\nTexto de exemplo\n")

    def test_resolve_custom_sections_from_env(self):
        with patch.object(models.consts, "ARTICLE_THEMES", "Tema A\nTema B"):
            sections = models._resolve_general_sections()

        self.assertEqual(
            sections,
            [
                {"titulo": "Tema A", "consulta": "Descreva detalhadamente o tema 'Tema A'."},
                {"titulo": "Tema B", "consulta": "Descreva detalhadamente o tema 'Tema B'."},
            ],
        )

    def test_resolve_custom_functionalities_from_env(self):
        with patch.object(models.consts, "CUSTOM_FUNCTIONALITIES", "Cadastro\nPagamento"):
            functionalities = models._resolve_functionalities(None)

        self.assertEqual(functionalities, ["Cadastro", "Pagamento"])

    def test_read_functionalities_from_config_file(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as handle:
            handle.write("Cadastro\nPagamento\n")
            temp_path = handle.name

        try:
            self.assertEqual(models.consts._read_optional_config_text(temp_path), "Cadastro\nPagamento")
        finally:
            os.remove(temp_path)

    def test_read_functionalities_from_blank_config_file_returns_none(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as handle:
            handle.write("\n\n")
            temp_path = handle.name

        try:
            self.assertIsNone(models.consts._read_optional_config_text(temp_path))
        finally:
            os.remove(temp_path)


if __name__ == "__main__":
    unittest.main()
