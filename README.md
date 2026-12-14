# ComplainTrack

ComplainTrack is a local command-line application that turns customer complaint documents into structured case data, a customer email draft, and an internal case summary. It uses an OpenAI or Google Gemini chat model. Generated emails are drafts for human review; the application does not send them.

## What it does

For each supported input document, the application:

1. Extracts and normalizes its text.
2. Uses a language model to extract case facts into a validated Pydantic schema.
3. Generates a customer email draft and an internal case summary from the source and extracted facts.
4. Saves per-document artifacts and one consolidated CSV report.

Documents are processed concurrently according to `MAX_WORKERS`. Within each document, email and summary generation can run concurrently. Report rows remain in sorted input filename order.

### Processing architecture

```mermaid
flowchart LR
    A[TXT, PDF, DOCX files] --> B[Discover and extract text]
    B --> C[LLM structured extraction]
    C --> D[Validate with Pydantic]
    D --> E[Structured JSON]
    D --> F[Customer email draft]
    D --> G[Internal case summary]
    B --> F
    B --> G
    D --> H[Batch result row]
    E --> H
    F --> H
    G --> H
    H --> I[final_report.csv]
```

Extraction runs first. The email and summary tasks then run independently in parallel, each grounded in the original text and validated case facts. The batch workflow collects their outcomes into the report.

## Project structure

```text
ComplainTrack/
├── complain_track/                 # Application package
│   ├── __main__.py                 # Enables `python -m complain_track`
│   ├── cli.py                      # Command-line arguments and exit codes
│   ├── config.py                   # Environment, model settings, and output paths
│   ├── docs_process.py             # Processing of one document
│   ├── ingestion.py                # Input discovery and TXT/PDF/DOCX text extraction
│   ├── llm_client.py               # OpenAI/Gemini clients and structured model tasks
│   ├── logging_config.py           # Console and rotating file logging
│   ├── models.py                   # Pydantic data models and enums
│   ├── outputs.py                  # JSON, Markdown, error, and CSV writers
│   ├── prompts.py                  # Extraction, email, and summary prompts
│   └── workflow.py                 # Batch orchestration
├── data/                           # Input documents (TXT, PDF, DOCX)
├── output/                         # Generated artifacts; created/updated at runtime
├── tests/                          # Unit tests for ingestion, outputs, and processing
├── config.json                     # Default provider and model settings
├── .env.example                    # Environment variable template
├── .gitignore                      # Excludes local secrets and generated files
├── pyproject.toml                  # Package metadata and dependencies
└── README.md
```

The sample inputs in `data/` include two text complaints, one Word complaint, and one PDF complaint. They use fictional customer details.

## Requirements

- Python 3.11 or newer
- An API key for the provider you select: OpenAI or Google Gemini
- Internet access when making model requests

## Installation

From the project root, create and activate a virtual environment, then install the package and development tools:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

The editable install provides the `complain-track` command. You can also run the package with `python -m complain_track`.

## Configuration

Copy `.env.example` to `.env` and replace the placeholder value with the API key for the provider you intend to use. Set only the selected provider's key. `.env` is ignored by Git; keep real credentials out of source control.

The default provider and model parameters are in `config.json`. It currently selects Gemini. Change its top-level `provider` to `openai` to use the OpenAI defaults. The selected provider must have a corresponding object in the JSON file.

Configuration precedence is:

- **Provider:** `--provider`, then `LLM_PROVIDER`, then `config.json`.
- **Model:** `--model`, then `OPENAI_MODEL` or `GEMINI_MODEL`, then the selected provider's `model` in `config.json`.
- **Temperature and output tokens:** `LLM_TEMPERATURE` and `MAX_OUTPUT_TOKENS`, then the selected provider's values in `config.json`.
- **Other runtime settings:** environment values, then the documented defaults below.

| Variable | Default | Description |
| --- | --- | --- |
| `OPENAI_API_KEY` | — | Required when using OpenAI. |
| `GOOGLE_API_KEY` | — | Required when using Gemini. |
| `LLM_PROVIDER` | `gemini` (from `config.json`) | Provider selection: `openai` or `gemini`. |
| `OPENAI_MODEL` | `gpt-4o-mini` (from `config.json`) | OpenAI model override. |
| `GEMINI_MODEL` | `gemini-2.5-flash` (from `config.json`) | Gemini model override. |
| `LLM_TEMPERATURE` | Provider setting in `config.json` | Model temperature, from `0` to `2`. |
| `MAX_OUTPUT_TOKENS` | Provider setting in `config.json` | Maximum response tokens; must be at least `1`. |
| `MAX_DOCUMENT_CHARS` | `40000` | Maximum extracted characters sent for each source; must be at least `1000`. |
| `MAX_WORKERS` | `2` | Maximum number of input documents processed at once; must be at least `1`. |
| `LOG_LEVEL` | `INFO` | Python logging level, such as `DEBUG`, `INFO`, or `WARNING`. |
| `COMPLAIN_TRACK_CONFIG` | Project `config.json` | Optional path to an alternate model configuration JSON file. |

Variables already set in the shell take precedence over `.env`. The project `.env` and default `config.json` are located relative to the installed package, so launching the command from another working directory does not change which defaults are loaded. Relative `--input`, `--output`, and `COMPLAIN_TRACK_CONFIG` paths are interpreted from the current working directory.

## Running a batch

Place supported documents directly inside an input directory. By default, the application reads `data/` and writes to `output/`:

```powershell
complain-track
```

Choose different folders or override the provider/model for one run:

```powershell
complain-track --input .\incoming --output .\results --provider openai --model gpt-4o-mini
```

The same options are available through the module entry point:

```powershell
python -m complain_track --input .\incoming --output .\results
```

Run `complain-track --help` to see all command-line options.

The command returns exit code `0` when the batch completes (including when some documents are partial), `1` when every discovered document fails, and `2` when setup, input-folder validation, or an unexpected batch error prevents normal completion.

### Supported documents and limitations

The application reads `.txt`, `.pdf`, and `.docx` files located directly in the input directory; it does not search subdirectories. Text files are read as UTF-8, with Windows-1252 as a fallback. Word paragraphs and table cells are included. PDF extraction reads embedded text only; scanned or image-only PDFs need OCR before use. Unsupported files are skipped and logged.

When extracted text is longer than `MAX_DOCUMENT_CHARS`, the text is truncated before it is sent to the model. The `source_truncated` report field identifies truncated inputs. The model can make mistakes, so review extracted facts and generated content against the original document before using them.

## Output files

The output directory is created as needed:

```text
output/
├── final_report.csv              # One row per supported input document
├── structured_data/              # Validated extraction JSON
├── customer_emails/              # Customer email drafts in Markdown
├── case_summaries/               # Internal case summaries in Markdown
├── errors/                       # Concise per-document or per-task errors
└── logs/
    └── complain_track.log        # Rotating application log
```

Per-document output names include a short digest to avoid filename collisions. Each run refreshes outputs for the documents it processes; prior artifacts for those inputs are removed before processing, so failed generations do not leave old drafts that look current. Artifacts for documents absent from a later run are left in place.

`final_report.csv` includes the source filename, processing status, extracted customer and case fields, the truncation flag, artifact paths, and any concise error message. Status is `success` when extraction and both generated outputs succeed, `partial` when extraction succeeds but one or both generated outputs fail, and `failed` when the input cannot be extracted or structured extraction fails. The CSV is written with a UTF-8 BOM for compatibility with spreadsheet applications.

## Technology

- **Python 3.11+** and setuptools for the package and CLI.
- **LangChain Core** for prompt composition and model interfaces.
- **LangChain OpenAI** and **LangChain Google GenAI** for provider integrations.
- **Pydantic 2** for validating structured case extraction, email drafts, summaries, and report rows.
- **pypdf** for PDF text extraction and **python-docx** for Word document text extraction.
- **python-dotenv** for loading local `.env` configuration.
- Python standard library modules for concurrent processing, logging, JSON, Markdown, and CSV output.

## Development

Install the development extra (included in the installation command above) for Ruff and pytest. Run linting with:

```powershell
ruff check .
```

Run the test suite with:

```powershell
pytest
```

The repository does not currently include test files. Add tests under `tests/` as the project grows; until then, pytest may report that it collected no tests.
