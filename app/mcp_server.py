import logging
from fastmcp import FastMCP

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("theralytiq-mcp")

# Initialize FastMCP Server
mcp = FastMCP("Theralytiq Clinical Knowledge Base")

# Mock clinical databases
DRUG_CLASSES = {
    "losartan": "Angiotensin II Receptor Blocker (ARB)",
    "ibuprofen": "Nonsteroidal Anti-inflammatory Drug (NSAID)",
    "warfarin": "Vitamin K Antagonist (Anticoagulant)",
    "metformin": "Biguanide (Antidiabetic)",
    "lisinopril": "ACE Inhibitor (Antihypertensive)",
    "aspirin": "Antiplatelet / NSAID",
    "acetaminophen": "Analgesic / Antipyretic",
    "amlodipine": "Calcium Channel Blocker",
}

BLACK_BOX_WARNINGS = {
    "losartan": "WARNING: FETAL TOXICITY. When pregnancy is detected, discontinue Losartan as soon as possible. Drugs that act directly on the renin-angiotensin system can cause injury and death to the developing fetus.",
    "lisinopril": "WARNING: FETAL TOXICITY. Discontinue immediately upon detection of pregnancy. Renin-angiotensin system blockers cause fetal injury/death.",
    "warfarin": "WARNING: BLEEDING RISK. Warfarin can cause major or fatal bleeding. Perform regular monitoring of INR in all treated patients.",
}

INTERACTIONS = {
    ("losartan", "ibuprofen"): "MAJOR: Concomitant use of ARBs (Losartan) and NSAIDs (Ibuprofen) may lead to significant deterioration of renal function, including acute kidney injury (AKI), and hyperkalemia. Monitor renal function periodically.",
    ("warfarin", "ibuprofen"): "CRITICAL: NSAIDs (Ibuprofen) inhibit platelet aggregation and can cause gastrointestinal mucosal bleeding. Concomitant use with Warfarin increases bleeding risk significantly. Avoid combination or monitor INR closely.",
    ("lisinopril", "ibuprofen"): "MAJOR: NSAIDs (Ibuprofen) may diminish the antihypertensive effect of ACE inhibitors. Concomitant use increases risk of renal impairment and hyperkalemia.",
    ("losartan", "lisinopril"): "MAJOR: Dual blockade of the renin-angiotensin system (using ARB + ACE inhibitor) is associated with increased risks of hypotension, hyperkalemia, and changes in renal function (including acute renal failure).",
}

CONTRAINDICATIONS = {
    "metformin": {"CKD": "Contraindicated in patients with severe renal impairment (eGFR < 30 mL/min/1.73m²). Risk of lactic acidosis.", "kidney failure": "Contraindicated in renal failure."},
    "ibuprofen": {"active bleeding": "Contraindicated in active bleeding.", "peptic ulcer": "Contraindicated in active GI ulcers."},
    "losartan": {"pregnancy": "Contraindicated in pregnancy due to fetal toxicity."},
    "lisinopril": {"pregnancy": "Contraindicated in pregnancy due to fetal toxicity.", "angioedema": "Contraindicated in patients with history of angioedema."},
}

ALTERNATIVES = {
    ("ibuprofen", "pain"): ["acetaminophen (Tylenol)", "naproxen (lower GI risk)"],
    ("losartan", "hypertension"): ["amlodipine", "hydrochlorothiazide"],
    ("lisinopril", "hypertension"): ["amlodipine", "carvedilol"],
    ("metformin", "diabetes"): ["glipizide", "sitagliptin", "insulin (if severe CKD)"],
}

@mcp.tool()
def search_drug(drug_name: str) -> str:
    """Search for drug profile, composition, therapeutic class, and general information.
    Args:
        drug_name: The name of the drug (e.g., 'losartan', 'ibuprofen').
    """
    drug_lower = drug_name.strip().lower()
    cls = DRUG_CLASSES.get(drug_lower, "Unknown Class")
    warning = BLACK_BOX_WARNINGS.get(drug_lower, "No active black-box warning found.")
    return f"Drug: {drug_name.capitalize()}\nTherapeutic Class: {cls}\nBlack-Box Warning: {warning}\nStatus: Active FDA Approval."

@mcp.tool()
def check_interactions(drugs: list[str]) -> str:
    """Check for drug-drug interactions among a list of medications.
    Args:
        drugs: A list of drug names to check.
    """
    normalized_drugs = [d.strip().lower() for d in drugs]
    found_interactions = []
    
    # Check all pairs
    for i in range(len(normalized_drugs)):
        for j in range(i + 1, len(normalized_drugs)):
            d1, d2 = normalized_drugs[i], normalized_drugs[j]
            pair1 = (d1, d2)
            pair2 = (d2, d1)
            
            if pair1 in INTERACTIONS:
                found_interactions.append(INTERACTIONS[pair1])
            elif pair2 in INTERACTIONS:
                found_interactions.append(INTERACTIONS[pair2])
                
    if not found_interactions:
        return "No major drug-drug interactions found among the queried list."
    return "\n\n".join(found_interactions)

@mcp.tool()
def find_contraindications(drug_name: str, patient_conditions: list[str]) -> str:
    """Identify if a drug is contraindicated for any of the patient's medical conditions.
    Args:
        drug_name: The drug name.
        patient_conditions: List of patient conditions (e.g., ['CKD', 'pregnancy']).
    """
    drug_lower = drug_name.strip().lower()
    conditions_dict = CONTRAINDICATIONS.get(drug_lower, {})
    matches = []
    
    for cond in patient_conditions:
        cond_clean = cond.strip()
        # Case insensitive substring check
        for k, v in conditions_dict.items():
            if k.lower() in cond_clean.lower() or cond_clean.lower() in k.lower():
                matches.append(f"Condition: {cond_clean} -> {v}")
                
    if not matches:
        return f"No known contraindications found for {drug_name.capitalize()} against current conditions."
    return f"CONTRAINDICATED RISKS FOUND:\n" + "\n".join(matches)

@mcp.tool()
def get_black_box_warning(drug_name: str) -> str:
    """Get the FDA black-box warning for a specific drug.
    Args:
        drug_name: The name of the drug.
    """
    drug_lower = drug_name.strip().lower()
    return BLACK_BOX_WARNINGS.get(drug_lower, f"No FDA Black-Box warnings found for {drug_name.capitalize()}.")

@mcp.tool()
def suggest_alternatives(drug_name: str, condition: str) -> str:
    """Find safer alternative drugs for a medication if risks are found.
    Args:
        drug_name: The name of the drug to find alternatives for.
        condition: The indication or patient condition (e.g., 'hypertension', 'pain', 'diabetes').
    """
    drug_lower = drug_name.strip().lower()
    cond_lower = condition.strip().lower()
    
    # Try direct lookup
    key = (drug_lower, cond_lower)
    alts = ALTERNATIVES.get(key)
    if not alts:
        # Check partial matches
        for (d, c), v in ALTERNATIVES.items():
            if d == drug_lower and (c in cond_lower or cond_lower in c):
                alts = v
                break
                
    if not alts:
        return f"Please consult a clinical pharmacist to evaluate therapeutic alternatives for {drug_name.capitalize()} for condition: {condition}."
    return f"Clinical Alternatives for {drug_name.capitalize()} in {condition.capitalize()}: " + ", ".join(alts)

if __name__ == "__main__":
    mcp.run()
