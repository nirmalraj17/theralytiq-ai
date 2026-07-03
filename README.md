# Theralytiq AI - Medication Safety & Polypharmacy Assessment Agent

Theralytiq AI is an advanced clinical safety workflow built using the Google ADK (Agent Development Kit). It coordinates a network of specialized LLM agents and clinical databases (via MCP tools) to perform comprehensive medication safety checks, analyze polypharmacy loads, attribute side effects, and generate physician consultation opinions.

## Project Structure

```
theralytiq-ai/
├── app/                      # Core agent code
│   ├── agent.py              # Main workflow and agent definitions
│   ├── config.py             # Global agent configuration
│   ├── mcp_server.py         # Local clinical knowledge base MCP server
│   ├── agent_runtime_app.py   # Agent Engine entry point
│   └── app_utils/            # Logging and telemetry helpers
├── tests/                    # Integration and unit tests
├── GEMINI.md                 # AI-assisted development context
├── README.md                 # Project quick-start
└── pyproject.toml            # Project dependencies
```

## Prerequisites

Before running the application, make sure you have:
- **Python 3.11 or higher**
- **uv**: Fast Python package manager
- **Gemini API Key**: Retrieve from [Google AI Studio](https://aistudio.google.com/apikey)

## Quick Start

1. **Clone the repository** and navigate to the project directory:
   ```bash
   cd theralytiq-ai
   ```

2. **Configure Environment Variables**:
   Create a `.env` file in the root of the `theralytiq-ai` directory:
   ```env
   GOOGLE_API_KEY=your_gemini_api_key_here
   GOOGLE_GENAI_USE_VERTEXAI=False
   GEMINI_MODEL=gemini-2.5-flash-lite
   ```

3. **Install Dependencies**:
   ```bash
   uv sync
   ```

4. **Launch the Playground**:
   Start the interactive local playground UI:
   - **Windows**:
     ```powershell
     uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents
     ```
   - **macOS / Linux**:
     ```bash
     make playground
     ```

Access the playground UI at **http://127.0.0.1:18081**.

---

## Solution Architecture

Theralytiq AI coordinates a multi-agent workflow graph to deliver comprehensive clinical insights:

```mermaid
graph TD
    START(START) --> SC[Security Checkpoint]
    SC -->|SAFE| IR[Input Router]
    SC -->|UNSAFE| SD[Security Denied]
    IR -->|GREETING| CR[Conversational Response]
    IR -->|ANALYZE| PI[Patient Intake Agent]
    PI --> MI[Medication Intelligence Agent]
    MI --> DI[Drug Interaction Agent]
    DI --> PA[Polypharmacy Analysis Agent]
    PA --> SE[Side Effect Attribution Agent]
    SE --> RA[Recommendation Agent]
    RA --> EA[Explainability Agent]
    EA --> DO[Doctors Opinion Agent]
    DO --> FR[Final Report & PDF Generation]
    
    subgraph MCP Server
        TS[McpToolset] -.->|search_drug, get_black_box_warning| MI
        TS -.->|check_interactions, find_contraindications| DI
        TS -.->|suggest_alternatives| RA
    end
```

### Flow Execution:
1. **Security Checkpoint**: Redacts PII (SSNs, emails, phone numbers) and detects prompt injection. Emits a pediatric warning for patients under 12.
2. **Input Router**: Decides if input is a greeting or a patient profile to analyze.
3. **Patient Intake Agent**: Normalizes age, gender, medical history, medications, and labs.
4. **Medication Intelligence Agent**: Gathers drug warnings and parameters via the MCP Server.
5. **Drug Interaction Agent**: Evaluates drug-drug and drug-disease contraindications.
6. **Polypharmacy Analysis Agent**: Reviews the regimen for duplicate therapies and cumulative toxicity.
7. **Side Effect Attribution Agent**: Correlates symptoms with current medications.
8. **Recommendation Agent**: Suggests safer drug alternatives and lab tests.
9. **Explainability Agent**: Synthesizes the clinical report, assigning a **Medication Safety Score** (bolded in PDF without asterisks).
10. **Doctors Opinion Agent**: Acts as a **Professor of General Medicine, MD Physician**, providing friendly expert consultation.
11. **Final Report Node**: Compiles the report and exports a downloadable PDF.

---

## Sample Test Cases

### Test Case 1: Critical Drug-Drug Interaction
- **Input**:
  ```text
  Age: 56
  Sex: Male
  Medical History: Atrial Fibrillation, Osteoarthritis
  Current Medications: Warfarin, Ibuprofen (for joint pain)
  Allergies: None
  Lab Results: Normal
  ```
- **Expected Outcome**: Flags a **CRITICAL** interaction between Warfarin and Ibuprofen (bleeding risk) retrieved from MCP tool `check_interactions`. Suggests safer pain alternatives (e.g., Acetaminophen).
- **Verify**: The generated PDF report will show the critical warning, alternatives, and an expert friendly opinion under `### Professor - Opinion`.

### Test Case 2: Pediatric Warning
- **Input**:
  ```text
  Age: 9 years old
  Sex: Female
  Medical History: Pediatric Hypertension
  Current Medications: Lisinopril
  Allergies: None
  ```
- **Expected Outcome**: Triggers the pediatric safety gate (age < 12) at the Security Checkpoint.
- **Verify**: Emits a header: `[pediatric WARNING: Patient is under 12. Pediatric dose-adjustments required!]` at the top of the report.

### Test Case 3: PII Redaction Check
- **Input**:
  ```text
  Patient Name: John Doe (SSN: 111-22-3333, Email: john.doe@email.com, Phone: 555-666-7777)
  Age: 45
  Current Medications: Losartan
  ```
- **Expected Outcome**: The Security Checkpoint redacts all PII before handing the data to downstream agents.
- **Verify**: The generated report demographics will list `[REDACTED SSN]`, `[REDACTED EMAIL]`, and `[REDACTED PHONE]`.

---

## Troubleshooting

1. **429 Rate Limits / Resource Exhausted**:
   If you hit free-tier rate limits, switch `GEMINI_MODEL=gemini-2.5-flash-lite` in `.env` (already the default). It provides a higher request quota.
2. **Uvicorn Port Conflict (18081)**:
   If port 18081 is already in use, run the cleanup command to force-kill stale processes:
   - **Windows (PowerShell)**:
     ```powershell
     Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force
     ```
3. **No Agents Found / Directory Error**:
   Ensure you run the playground pointing to the correct agent directory (`app`), not the root project directory.
## Assets

### Project Cover Banner
![Project Cover Banner](assets/cover_page_banner.png)

### Workflow Architecture Diagram
![Workflow Architecture Diagram](assets/architecture_diagram.png)
