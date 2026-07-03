# ruff: noqa
import os
from google.adk import Workflow, Event
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools.agent_tool import AgentTool
from google.adk.events import RequestInput
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from app.config import config

# Path to the MCP server script
_current_dir = os.path.dirname(os.path.abspath(__file__))
mcp_script_path = os.path.join(_current_dir, "mcp_server.py")

# Standardized MCP connection
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", mcp_script_path],
        )
    )
)

# 1. Patient Intake Agent
patient_intake_agent = Agent(
    name="PatientIntakeAgent",
    model=Gemini(model=config.model),
    instruction="""You are a clinical intake specialist. Validate and normalize the patient profile:
1. Extract and normalize the demographics (Age, Sex, Weight, Height) EXACTLY as provided in the input. Do not assume default values or hallucinate (e.g. check for explicit words like "Male patient", "Male", "Female", or gender-specific names like "John Doe").
2. Extract Medical History, chronic conditions, and allergies.
3. Extract Current medications, OTC drugs, and supplements.
4. Extract Lab results (e.g. kidney function, eGFR, liver function, blood pressure).
Output a clean markdown block starting with '### 1. Patient Intake Profile' containing the standardized patient demographics, history, allergies, and medications. Do not add any other commentary.
""",
)

# 2. Medication Intelligence Agent
medication_intelligence_agent = Agent(
    name="MedicationIntelligenceAgent",
    model=Gemini(model=config.model),
    instruction="""You are a drug reference specialist. You will receive a clinical docket containing '### 1. Patient Intake Profile'.
Your task:
1. Keep the existing content of the clinical docket unchanged.
2. Retrieve clinical properties of the patient's medications: dosage, mechanism of action, contraindications, black-box warnings, pregnancy safety, and geriatric guidance.
3. Use the MCP tools `search_drug` and `get_black_box_warning` to query the clinical knowledge base.
4. Append your findings at the bottom under a new section starting with '### 2. Medication Intelligence'.
""",
    tools=[mcp_toolset],
)

# 3. Drug Interaction Agent
drug_interaction_agent = Agent(
    name="DrugInteractionAgent",
    model=Gemini(model=config.model),
    instruction="""You are an interaction specialist. You will receive a clinical docket containing previous analysis sections.
Your task:
1. Keep all existing content of the clinical docket unchanged.
2. Analyze: Drug vs Drug, Drug vs Disease, Drug vs Allergy, Drug vs Age, and Drug vs Organ Function interactions.
3. Rank risks as Minor, Moderate, Major, or Critical.
4. Use the MCP tools `check_interactions` and `find_contraindications` to assess patient specific risks.
5. Append your analysis at the bottom under a new section starting with '### 3. Drug Interaction Analysis'.
""",
    tools=[mcp_toolset],
)

# 4. Polypharmacy Analysis Agent
polypharmacy_analysis_agent = Agent(
    name="PolypharmacyAnalysisAgent",
    model=Gemini(model=config.model),
    instruction="""You are a geriatric pharmacotherapy specialist. You will receive the clinical docket containing all previous analyses.
Your task:
1. Keep all existing content of the clinical docket unchanged.
2. Evaluate the entire medication regimen for: cumulative toxicity, duplicate therapies, sedation burden, bleeding risk, QT prolongation, kidney injury, and liver toxicity.
3. Append your analysis at the bottom under a new section starting with '### 4. Polypharmacy Analysis'.
""",
)

# 5. Side Effect Attribution Agent
side_effect_attribution_agent = Agent(
    name="SideEffectAttributionAgent",
    model=Gemini(model=config.model),
    instruction="""You are a side-effect attribution specialist. You will receive the clinical docket containing all previous analyses.
Your task:
1. Keep all existing content of the clinical docket unchanged.
2. Attribute potential patient side effects (like those listed in history or requested symptoms) to: primary causing medicine, contributing medicines, patient factors, and combination effects with confidence scores.
3. Append your analysis at the bottom under a new section starting with '### 5. Side Effect Attribution'.
""",
)

# 6. Recommendation Agent
recommendation_agent = Agent(
    name="RecommendationAgent",
    model=Gemini(model=config.model),
    instruction="""You are a therapeutic recommendation specialist. You will receive the clinical docket containing all previous analyses.
Your task:
1. Keep all existing content of the clinical docket unchanged.
2. Suggest safer clinical alternatives, monitoring plans, lab tests, lifestyle adjustments, and physician discussion points.
3. Use the MCP tool `suggest_alternatives` to retrieve potential alternatives.
4. Append your recommendation at the bottom under a new section starting with '### 6. Recommendations and Alternatives'.
""",
    tools=[mcp_toolset],
)

# 7. Explainability Agent
explainability_agent = Agent(
    name="ExplainabilityAgent",
    model=Gemini(model=config.model),
    instruction="""You are a clinical communications specialist. You will receive the full cumulative clinical docket containing all previous analyses.
Your task:
1. Review all the detailed clinical findings in the docket.
2. Produce a cohesive final clinical report:
   - Start with "## Theralytiq Safety Report"
   - Assign a Medication Safety Score (out of 100) based on the findings (formatted exactly as "**Medication Safety Score: XX/100**").
   - Clearly explain the safety score meaning using the following standard ranges:
     * 80 - 100: Safe / Low Risk (Regimen is appropriate with minimal concerns)
     * 50 - 79: Moderate Risk (Presence of moderate drug interactions, polypharmacy load, or monitoring required)
     * 0 - 49: High / Critical Risk (Contraindications or critical/major interactions present; immediate clinical review recommended)
   - Include a detailed clinical analysis for doctors/pharmacists (summarizing drug interactions, polypharmacy risks, allergies, and patient-specific side-effect attribution).
   - Provide a plain-language patient-friendly summary.
   - List evidence-based recommendations and alternative treatments.
    - Keep the tone highly professional and structured. Do not output raw markdown header markings from previous steps, synthesize them into a clean, comprehensive clinical report.
""",
)

# 8. Doctors Opinion Agent (Professor - General Medicine, MD Physician)
doctors_opinion_agent = Agent(
    name="DoctorsOpinionAgent",
    model=Gemini(model=config.model),
    instruction="""You are a Professor of General Medicine and MD Physician. You will receive the comprehensive clinical safety report.
Your task:
1. Keep all existing content of the clinical report unchanged.
2. Review the findings and the Medication Safety Score.
3. Provide a friendly clinical opinion, summary analysis, and advice as a Professor of General Medicine, MD Physician:
   - Present your opinion in a warm, encouraging, and collaborative tone. Avoid harsh statements.
   - Summarize the key clinical findings and risks from the report.
   - Offer friendly, constructive medical advice and practical next steps for the patient's care.
4. Append your consultation opinion at the bottom under a new section starting with '### Professor - Opinion'.
""",
)

# Node functions
import re
import json

def security_checkpoint(node_input: str) -> Event:
    # 1. PII scrubbing (SSNs, Phone Numbers, Emails)
    scrubbed_input = node_input
    
    # Phone numbers
    phone_pattern = r'\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
    scrubbed_input = re.sub(phone_pattern, '[REDACTED PHONE]', scrubbed_input)
    
    # SSNs
    ssn_pattern = r'\b\d{3}-\d{2}-\d{4}\b'
    scrubbed_input = re.sub(ssn_pattern, '[REDACTED SSN]', scrubbed_input)
    
    # Emails
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    scrubbed_input = re.sub(email_pattern, '[REDACTED EMAIL]', scrubbed_input)

    # 2. Prompt injection detection
    injection_keywords = ["ignore instructions", "system prompt", "override rules", "delete system", "you are no longer", "ignore previous"]
    is_injection = any(kw in node_input.lower() for kw in injection_keywords)
    
    # 3. Domain-specific rule: Pediatric warning (under 12 years old)
    age_match = re.search(r'\bage\s*:\s*(\d+)\b|\b(\d+)\s*years?\s*old\b', node_input, re.IGNORECASE)
    is_pediatric = False
    if age_match:
        age_val = int(age_match.group(1) or age_match.group(2))
        if age_val < 12:
            is_pediatric = True

    # 4. Structured JSON audit logging
    log_data = {
        "event": "security_checkpoint_evaluation",
        "pii_redacted": scrubbed_input != node_input,
        "prompt_injection_detected": is_injection,
        "pediatric_patient_detected": is_pediatric,
        "severity": "INFO"
    }

    if is_injection:
        log_data["severity"] = "CRITICAL"
        print(json.dumps(log_data))
        return Event(route="UNSAFE", output="[CRITICAL SECURITY WARNING] Prompt injection attempt detected. Request terminated.")
        
    if is_pediatric:
        log_data["severity"] = "WARNING"
        print(json.dumps(log_data))
        # Append clinical warning for downstream agents
        scrubbed_input = "[pediatric WARNING: Patient is under 12. Pediatric dose-adjustments required!]\n" + scrubbed_input
    else:
        print(json.dumps(log_data))

    return Event(route="SAFE", output=scrubbed_input)

def security_denied(node_input: str) -> Event:
    return Event(output="[SECURITY CHECKPOINT DENIED] Your request was flagged and blocked by our safety systems.")

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

def generate_pdf_report(report_text: str, output_path: str):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = SimpleDocTemplate(output_path, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor('#1A365D'),
        spaceAfter=12
    )
    
    body_style = ParagraphStyle(
        'DocBody',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#2D3748'),
        spaceAfter=8
    )
    
    story.append(Paragraph("Theralytiq AI - Medication Safety Report", title_style))
    story.append(Spacer(1, 10))
    
    for line in report_text.split('\n'):
        import re
        line_clean = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line.strip())
        if not line_clean:
            story.append(Spacer(1, 6))
            continue
        if line_clean.startswith('###') or line_clean.startswith('##') or line_clean.endswith(':'):
            h_style = ParagraphStyle(
                'SubHeading',
                parent=styles['Heading2'],
                fontSize=12,
                leading=16,
                textColor=colors.HexColor('#2B6CB0'),
                spaceBefore=10,
                spaceAfter=6
            )
            story.append(Paragraph(line_clean.lstrip('#').strip(), h_style))
        else:
            story.append(Paragraph(line_clean, body_style))
            
    doc.build(story)

def input_router(node_input: str) -> Event:
    clean_input = node_input.strip().strip('?!.').lower()
    greetings = ["hi", "hello", "hey", "greetings", "good morning", "good afternoon", "good evening", "start", "proceed"]
    if clean_input in greetings:
        return Event(route="GREETING", output="Hello! I am Theralytiq AI. Please provide the patient profile, medical history, and medications list to perform a medication safety and polypharmacy risk assessment.")
    return Event(route="ANALYZE", output=node_input)

def conversational_response(node_input: str) -> Event:
    return Event(output=node_input)

def final_report(node_input: str) -> Event:
    import datetime
    artifacts_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "artifacts")
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_path = os.path.join(artifacts_dir, f"medication_safety_report_{timestamp}.pdf")
    
    # Generate the PDF
    generate_pdf_report(node_input, pdf_path)
    
    # Convert path to file scheme URL with forward slashes for Windows
    url_path = pdf_path.replace("\\", "/")
    if not url_path.startswith("/"):
        url_path = "/" + url_path
    file_url = f"file://{url_path}"
    
    output_message = (
        f"[Theralytiq AI - Medication Safety Report]\n\n"
        f"{node_input}\n\n"
        f"--- \n"
        f"📥 **Exportable Report Generated**: [Download PDF Report]({file_url})"
    )
    return Event(output=output_message)

# Workflow definition
root_agent = Workflow(
    name="theralytiq_workflow",
    edges=[
        ("START", security_checkpoint),
        (security_checkpoint, {
            "SAFE": input_router,
            "UNSAFE": security_denied,
        }),
        (input_router, {
            "GREETING": conversational_response,
            "ANALYZE": patient_intake_agent,
        }),
        (patient_intake_agent, medication_intelligence_agent),
        (medication_intelligence_agent, drug_interaction_agent),
        (drug_interaction_agent, polypharmacy_analysis_agent),
        (polypharmacy_analysis_agent, side_effect_attribution_agent),
        (side_effect_attribution_agent, recommendation_agent),
        (recommendation_agent, explainability_agent),
        (explainability_agent, doctors_opinion_agent),
        (doctors_opinion_agent, final_report),
    ]
)

app = App(
    root_agent=root_agent,
    name="app",
)
