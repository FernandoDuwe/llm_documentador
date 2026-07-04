# llm_documentador

Ferramenta que lê um repositório de código-fonte e gera, automaticamente, uma documentação
técnica em Markdown — voltada a desenvolvedores, analistas de negócio e analistas de sistemas.
A documentação é dividida em vários artigos independentes, um por tópico:

- Visão geral e arquitetura do sistema;
- Estrutura do código e componentes;
- Regras de negócio, agrupadas por funcionalidade;
- Um artigo para cada exceção/erro encontrado no código;
- Um artigo para cada classe encontrada (atributos, métodos e propósito).

## Instalação

A aplicação rodará em um container Docker, sendo necessarío o seguinte comando para instalação

Instalar a imagem do Python e as dependências necessárias

```sh
docker compose up -d
```

## Ollama - Baixando o modelo correspondente

O modelo Ollama rodará localmente, para isso, o modelo deve ser baixado no container:

```sh
docker exec -it ollama ollama pull nomic-embed-text

docker exec -it ollama ollama pull qwen2.5-coder:0.5b
```

## Uso - Documentando um repositório

1. Disponibilize o repositório a ser documentado em uma das formas abaixo:
   - Copie o código para a pasta `input/repository` deste projeto (padrão); ou
   - Defina a variável de ambiente `REPO_PATH` apontando para o caminho do repositório; ou
   - Informe o caminho como argumento na execução (veja abaixo).

2. (Opcional) Coloque um documento complementar de análise técnica/regras de negócio em
   `input/analise_tecnica.pdf`. Se existir, seu conteúdo é incorporado como contexto extra.

3. Execute a geração da documentação dentro do container:

```sh
docker exec -it python_app python src/main.py
# ou, informando explicitamente o caminho do repositório dentro do container:
docker exec -it python_app python src/main.py /app/input/repository
```

4. O resultado é gerado na pasta `output/documentacao/`, com um artigo Markdown por tópico:

```
output/documentacao/
├── README.md                              # índice com links para todos os artigos
├── 01-visao-geral-e-arquitetura.md
├── 02-estrutura-do-codigo-e-componentes.md
├── regras-de-negocio/
│   ├── <funcionalidade-1>.md
│   └── <funcionalidade-2>.md
├── excecoes/
│   ├── <excecao-1>.md
│   └── <excecao-2>.md
└── classes/
    ├── <classe-1>.md
    └── <classe-2>.md
```

- **Regras de negócio**: as funcionalidades do sistema são identificadas automaticamente pelo
  modelo e cada uma vira um artigo próprio, agrupando as regras de negócio relacionadas a ela.
- **Exceções**: o código é analisado estaticamente (AST para Python; heurísticas para outras
  linguagens) para localizar exceções lançadas, tratadas e definidas; cada exceção encontrada
  vira um artigo com suas ocorrências (arquivo/linha) e uma análise de causa/impacto.
- **Classes**: cada classe encontrada no código vira um artigo com seus atributos, métodos
  (parâmetros, se é assíncrono, exceções que pode lançar) e uma análise do seu propósito.

> Extensões de arquivo lidas, diretórios ignorados (`.git`, `node_modules`, `venv` etc.), limites
> de artigos gerados por categoria e demais parâmetros podem ser customizados em
> `src/utils/consts.py`. Os textos dos prompts enviados ao modelo podem ser ajustados em
> `config/prompt.txt` (artigos) e `config/prompt_funcionalidades.txt` (descoberta de
> funcionalidades para agrupar regras de negócio).
