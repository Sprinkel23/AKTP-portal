import ast
import json
import math
import operator
import re
from typing import Optional
from urllib.parse import quote

import httpx

from app.config import GEMINI_API_KEY, OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL


def extract_diagram_block(raw_text: str) -> tuple[str, Optional[dict]]:
    """Extract an optional <diagram>{...}</diagram> JSON block emitted by Gemini."""
    text = raw_text or ""
    match = re.search(r"<diagram>\s*(\{[\s\S]*?\})\s*</diagram>", text, flags=re.I)
    if not match:
        return text.strip(), None
    clean_text = (text[: match.start()] + text[match.end() :]).strip()
    try:
        parsed = json.loads(match.group(1))
        if isinstance(parsed, dict) and parsed.get("kind"):
            return clean_text, parsed
    except Exception:
        pass
    return clean_text or text.strip(), None


def infer_diagram_for_topic(q_text: str) -> Optional[dict]:
    """Infer an educational vector diagram spec when topic benefits from visualization or diagram is requested."""
    ql = (q_text or "").lower()

    if "photosynth" in ql or ("plant" in ql and ("food" in ql or "chlorophyll" in ql or "leaf" in ql)):
        return {
            "kind": "photosynthesis",
            "title": "Photosynthesis in Green Plants",
            "equation": "6CO2 + 6H2O + Sunlight -> C6H12O6 (Glucose) + 6O2",
        }
    if "water cycle" in ql or ("evaporat" in ql and "condens" in ql) or "precipitation" in ql:
        return {
            "kind": "water_cycle",
            "title": "The Water Cycle (Evaporation -> Condensation -> Precipitation)",
        }
    if "cell" in ql and any(w in ql for w in ("plant", "animal", "biology", "nucleus", "mitochondria", "organelle", "diagram")):
        return {
            "kind": "cell",
            "title": "Labeled Eukaryotic Cell Structure",
            "cell_type": "Plant Cell" if "plant" in ql else "Animal / Eukaryotic Cell",
        }
    if any(w in ql for w in ("circuit", "ohm", "current", "resistor", "voltage", "battery", "bulb")):
        return {
            "kind": "circuit",
            "title": "Simple DC Electric Circuit (Ohm's Law: V = I x R)",
        }
    if any(w in ql for w in ("atom", "electron", "proton", "neutron", "bohr", "shell", "nucleus")):
        return {
            "kind": "atom",
            "title": "Atomic Structure (Nucleus + K, L Electron Shells)",
        }
    if any(w in ql for w in ("reflect", "refract", "prism", "lens", "mirror", "incident ray", "optics", "snell")):
        return {
            "kind": "reflection",
            "title": "Law of Reflection & Optics Ray Diagram (angle i = angle r)",
        }
    if any(w in ql for w in ("pythagor", "trigonometr", "hypotenuse", "right triangle", "sin ", "cos ", "tan ")):
        return {
            "kind": "pythagoras",
            "title": "Right Triangle — Pythagoras Theorem (a² + b² = c²) & Trigonometry",
        }
    if "circle" in ql and any(w in ql for w in ("radius", "diameter", "chord", "tangent", "area", "circumference", "arc", "diagram", "explain")):
        return {
            "kind": "circle",
            "title": "Parts of a Circle (Center O, Radius r, Diameter d, Chord, Tangent)",
        }
    if any(w in ql for w in ("fraction", "numerator", "denominator", "shaded")):
        return {"kind": "fractions", "total_parts": 4, "shaded_parts": 3, "title": "Visual Fraction Model (3/4)"}
    if "clock" in ql and any(w in ql for w in ("time", "hour", "minute", "read", "draw", "diagram")):
        return {"kind": "clock", "hour": 3, "minute": 0, "title": "Analog Clock Time Diagram"}
    if "number line" in ql:
        return {"kind": "number_line", "start": 0, "end": 10, "jump_from": 2, "jump_to": 7, "title": "Number Line Jump"}
    if any(w in ql for w in ("diagram", "draw", "sketch", "chart", "flowchart", "mind map", "visual", "figure", "cycle")):
        topic_clean = re.sub(
            r"\b(draw|make|create|generate|show|give|with|me|a|an|the|neat|labeled|labelled|diagram|chart|flowchart|explain|please|for|of)\b",
            "",
            q_text,
            flags=re.I,
        ).strip(" :?.-")
        title = topic_clean.title()[:52] if topic_clean else "Concept Visual Diagram"
        return {
            "kind": "flowchart",
            "title": f"{title} — Key Concept Diagram",
            "nodes": [
                {"step": "1. Core Concept", "detail": title},
                {"step": "2. Key Mechanism / Rule", "detail": "Principle, Formula & Components"},
                {"step": "3. Real Example", "detail": "Solved Step-by-Step Application"},
                {"step": "4. Exam Point", "detail": "Definitions, Units & Summary"},
            ],
        }
    return None


def build_subject_answer(q_text: str) -> Optional[tuple[str, str, Optional[dict]]]:
    """Return structured ChatGPT-style subject explanation + bilingual Kannada note + optional diagram."""
    ql = (q_text or "").lower()
    diag = infer_diagram_for_topic(q_text)

    if diag and diag["kind"] == "photosynthesis":
        en = (
            "### Photosynthesis (Class 7–10 Biology)\n"
            "**Definition:** Photosynthesis is the process by which green plants, algae, and cyanobacteria synthesize glucose from **carbon dioxide ($CO_2$)** and **water ($H_2O$)** using **sunlight** trapped by **chlorophyll**.\n\n"
            "**Balanced Chemical Equation:**\n"
            "`6CO2 + 6H2O  --(Sunlight / Chlorophyll)-->  C6H12O6 (Glucose) + 6O2`\n\n"
            "**3 Main Steps:**\n"
            "1. **Light Absorption:** Chlorophyll in leaf chloroplasts absorbs light energy.\n"
            "2. **Photolysis of Water:** Water splits into hydrogen and releases **Oxygen ($O_2$)** through stomata.\n"
            "3. **Carbon Reduction:** $CO_2$ combines with hydrogen (Calvin Cycle) to form **Glucose**, stored as **Starch**.\n\n"
            "**Quick Exam Tip:** Always draw the labeled leaf + Sun + $CO_2$/$H_2O$/$O_2$ diagram above cleanly for full 3M/5M credit!"
        )
        kn = "ಹಸಿರು ಸಸ್ಯಗಳು ಸೂರ್ಯನ ಬೆಳಕು ಮತ್ತು ಕ್ಲೋರೋಫಿಲ್ ಸಹಾಯದಿಂದ ಇಂಗಾಲದ ಡೈಆಕ್ಸೈಡ್ (`CO2`) ಹಾಗೂ ನೀರಿನಿಂದ (`H2O`) ಗ್ಲೂಕೋಸ್ ಆಹಾರವನ್ನು ತಯಾರಿಸಿ ಆಮ್ಲಜನಕವನ್ನು (`O2`) ಬಿಡುಗಡೆ ಮಾಡುವ ಪ್ರಕ್ರಿಯೆಯೇ **ದ್ಯುತಿಸಂಶ್ಲೇಷಣೆ (Photosynthesis)**."
        return en, kn, diag

    if diag and diag["kind"] == "water_cycle":
        en = (
            "### The Water Cycle (Environmental Science / Geography)\n"
            "1. **Evaporation:** Heat from the Sun turns surface water in oceans, lakes & rivers into water vapor.\n"
            "2. **Transpiration:** Plants also release water vapor through leaf stomata.\n"
            "3. **Condensation:** Rising vapor cools at high altitudes and condenses into tiny droplets to form **clouds**.\n"
            "4. **Precipitation:** Heavy water droplets fall as **rain, snow, sleet, or hail**.\n"
            "5. **Collection / Runoff:** Water flows back into rivers, groundwater, and oceans to repeat the cycle."
        )
        kn = "**ಜಲಚಕ್ರ (Water Cycle):** ಸೂರ್ಯನ ಶಾಖದಿಂದ ನೀರು ಆವಿಯಾಗುವುದು (Evaporation), ಮೋಡಗಳಾಗಿ ಸಾಂದ್ರೀಕರಣಗೊಳ್ಳುವುದು (Condensation), ಮಳೆಯಾಗಿ ಬೀಳುವುದು (Precipitation) ಮತ್ತು ಮತ್ತೆ ಜಲಾಶಯಗಳನ್ನು ಸೇರುವ ನಿರಂತರ ಚಕ್ರ."
        return en, kn, diag

    if diag and diag["kind"] == "circuit":
        en = (
            "### Electric Circuit & Ohm's Law (Class 8–10 Physics)\n"
            "**Ohm's Law:** At constant temperature, current `I` flowing through a conductor is directly proportional to potential difference `V` across its ends:\n"
            "- **Formula:** `V = I × R`  |  `I = V / R`  |  `R = V / I`\n"
            "- **Power:** `P = V × I = I²R = V² / R` (Unit: **Watt (W)**)\n"
            "- **Series vs Parallel:** Series `R_eq = R1 + R2` (same current); Parallel `1/R_eq = 1/R1 + 1/R2` (same voltage).\n\n"
            "**Solved Example:** If `V = 12 V` and `R = 4 Ω`, then Current `I = 12 / 4 = 3 A`."
        )
        kn = "**ಓಮ್ ನಿಯಮ (`V = I × R`):** ಸ್ಥಿರ ತಾಪಮಾನದಲ್ಲಿ ವಾಹಕದ ಮೂಲಕ ಹರಿಯುವ ವಿದ್ಯುತ್ ಪ್ರವಾಹ (`I`) ಅದರ ಎರಡು ತುದಿಗಳ ನಡುವಿನ ವೋಲ್ಟೇಜ್ (`V`) ಗೆ ನೇರ ಅನುಪಾತದಲ್ಲಿರುತ್ತದೆ. ಘಟಕ: ವೋಲ್ಟ್ (`V`), ಆಂಪಿಯರ್ (`A`), ಓಮ್ (`Ω`)."
        return en, kn, diag

    if diag and diag["kind"] == "pythagoras":
        en = (
            "### Pythagoras Theorem & Right-Triangle Trigonometry (Mathematics)\n"
            "**Pythagoras Theorem:** In any right-angled triangle, the square of the **Hypotenuse (`c`)** equals the sum of squares of the **Base (`b`)** and **Height / Perpendicular (`a`)**:\n"
            "- **Formula:** `c² = a² + b²`  →  `c = √(a² + b²)`\n\n"
            "**Trigonometric Ratios (for angle θ):**\n"
            "- `sin θ = Opposite / Hypotenuse`\n"
            "- `cos θ = Adjacent / Hypotenuse`\n"
            "- `tan θ = Opposite / Adjacent = sin θ / cos θ`\n"
            "- **Key Identity:** `sin²θ + cos²θ = 1`\n\n"
            "**Example:** For `a = 3 cm`, `b = 4 cm` → `c = √(3² + 4²) = √25 = 5 cm`."
        )
        kn = "**ಪೈಥಾಗೊರಸ್ ಪ್ರಮೇಯ:** ಲಂಬಕೋನ ತ್ರಿಭುಜದಲ್ಲಿ ವಿಕರ್ಣದ ವರ್ಗವು ಉಳಿದೆರಡು ಬಾಹುಗಳ ವರ್ಗಗಳ ಮೊತ್ತಕ್ಕೆ ಸಮನಾಗಿರುತ್ತದೆ (`c² = a² + b²`)."
        return en, kn, diag

    if diag and diag["kind"] == "circle":
        en = (
            "### Circle Geometry — Key Terms & Formulas (Mathematics)\n"
            "- **Center (`O`):** Fixed point equidistant from all points on the circle.\n"
            "- **Radius (`r`):** Distance from center `O` to any point on the circle.\n"
            "- **Diameter (`d`):** Longest chord passing through center (`d = 2r`).\n"
            "- **Circumference:** `C = 2πr = πd`\n"
            "- **Area of Circle:** `A = πr²`\n"
            "- **Tangent Theorem:** A tangent touches the circle at exactly one point and is **perpendicular (90°)** to the radius at the point of contact."
        )
        kn = "**ವೃತ್ತ (Circle):** ಕೇಂದ್ರದಿಂದ ಸಮಾನ ದೂರದಲ್ಲಿರುವ ಬಿಂದುಗಳ ಸಮೂಹ. ಸುತ್ತಳತೆ `C = 2πr` ಮತ್ತು ವಿಸ್ತೀರ್ಣ `A = πr²`."
        return en, kn, diag

    if diag and diag["kind"] == "atom":
        en = (
            "### Atomic Structure — Protons, Neutrons & Electrons (Chemistry / Physics)\n"
            "- **Nucleus (Center):** Contains positively charged **Protons (`p⁺`)** and neutral **Neutrons (`n⁰`)**.\n"
            "- **Electron Shells (K, L, M...):** Negatively charged **Electrons (`e⁻`)** revolve in fixed orbits; max electrons per shell = `2n²` (`K=2, L=8, M=18`).\n"
            "- **Atomic Number (`Z`):** Number of protons (`= electrons` in neutral atom).\n"
            "- **Mass Number (`A`):** `Z + N` (Protons + Neutrons)."
        )
        kn = "**ಪರಮಾಣು ರಚನೆ:** ಪರಮಾಣುವಿನ ಕೇಂದ್ರದಲ್ಲಿ ಪ್ರೋಟಾನ್ (`+`) ಮತ್ತು ನ್ಯೂಟ್ರಾನ್ (`0`) ಗಳಿದ್ದು, ಹೊರ ಕವಚಗಳಲ್ಲಿ (K, L, M) ಎಲೆಕ್ಟ್ರಾನ್ (`-`) ಗಳು ಸುತ್ತುತ್ತವೆ."
        return en, kn, diag

    if diag and diag["kind"] == "cell":
        en = (
            "### Cell Structure & Organelles (Biology)\n"
            "- **Cell Membrane:** Selectively permeable outer boundary controlling entry/exit of materials (**Plant cells** also have a rigid **Cell Wall**).\n"
            "- **Nucleus:** Control center of the cell containing **DNA / Chromosomes**.\n"
            "- **Mitochondria:** Powerhouse of the cell — produces **ATP energy** via cellular respiration.\n"
            "- **Chloroplast (Plant Cells only):** Contains chlorophyll for photosynthesis.\n"
            "- **Vacuole:** Stores water, nutrients & cell sap."
        )
        kn = "**ಜೀವಕೋಶ ರಚನೆ (Cell):** ನ್ಯೂಕ್ಲಿಯಸ್ (ಕೇಂದ್ರ), ಮೈಟೋಕಾಂಡ್ರಿಯಾ (ಶಕ್ತಿ ಕೇಂದ್ರ), ಕೋಶಪೊರೆ ಮತ್ತು ಸಸ್ಯಕೋಶದಲ್ಲಿ ಕ್ಲೋರೋಪ್ಲಾಸ್ಟ್ ಹಾಗೂ ಕೋಶಭಿತ್ತಿ ಪ್ರಮುಖ ಭಾಗಗಳಾಗಿವೆ."
        return en, kn, diag

    if diag and diag["kind"] == "reflection":
        en = (
            "### Laws of Reflection & Ray Optics (Physics)\n"
            "1. **First Law:** Angle of incidence equals angle of reflection (**∠i = ∠r**).\n"
            "2. **Second Law:** The incident ray, the normal at the point of incidence, and the reflected ray all lie in the **same plane**.\n"
            "- **Mirror Formula:** `1/f = 1/v + 1/u` | **Magnification:** `m = -v / u`\n"
            "- **Refraction (Snell's Law):** `n1 · sin(i) = n2 · sin(r)`"
        )
        kn = "**ಬೆಳಕಿನ ಪ್ರತಿಫಲನದ ನಿಯಮಗಳು:** ಪತನ ಕೋನವು ಪ್ರತಿಫಲನ ಕೋನಕ್ಕೆ ಸಮವಾಗಿರುತ್ತದೆ (`∠i = ∠r`), ಮತ್ತು ಎಲ್ಲಾ ಕಿರಣಗಳು ಒಂದೇ ಸಮತಲದಲ್ಲಿರುತ್ತವೆ."
        return en, kn, diag

    if any(w in ql for w in ("quadratic", "discriminant", "b^2-4ac", "roots")):
        diag_q = {
            "kind": "flowchart",
            "title": "Quadratic Equation Solving Map (ax² + bx + c = 0)",
            "nodes": [
                {"step": "1. Standard Form", "detail": "ax² + bx + c = 0 (a ≠ 0)"},
                {"step": "2. Discriminant", "detail": "D = b² - 4ac"},
                {"step": "3. Formula", "detail": "x = (-b ± √D) / 2a"},
                {"step": "4. Nature of Roots", "detail": "D>0 Real Distinct | D=0 Equal"},
            ],
        }
        en = (
            "### Quadratic Equations & Formula (Class 10 Mathematics)\n"
            "**Standard Form:** `ax² + bx + c = 0` (`a ≠ 0`)\n"
            "**Quadratic Formula:** `x = ( -b ± √(b² - 4ac) ) / (2a)`\n\n"
            "**Discriminant (`D = b² - 4ac`):**\n"
            "- `D > 0` → Two **distinct real roots**\n"
            "- `D = 0` → Two **equal real roots** (`x = -b / 2a`)\n"
            "- `D < 0` → **No real roots** (complex roots)\n\n"
            "**Solved Example:** Solve `x² - 5x + 6 = 0` → `(x - 2)(x - 3) = 0` → `x = 2, 3`."
        )
        kn = "**ವರ್ಗ ಸಮೀಕರಣ (`ax² + bx + c = 0`):** ಸೂತ್ರ `x = (-b ± √(b² - 4ac)) / 2a`. ವಿವೇಚಕ `D = b² - 4ac` ಧನವಾಗಿದ್ದರೆ ಎರಡು ಭಿನ್ನ ನೈಜ ಮೂಲಗಳಿರುತ್ತವೆ."
        return en, kn, diag_q

    if any(w in ql for w in ("newton", "force", "momentum", "inertia", "motion", "velocity", "acceleration")):
        diag_n = {
            "kind": "flowchart",
            "title": "Newton's 3 Laws of Motion",
            "nodes": [
                {"step": "First Law (Inertia)", "detail": "Body stays at rest/uniform motion unless external force acts"},
                {"step": "Second Law (Force)", "detail": "F = m × a  (Rate of change of momentum)"},
                {"step": "Third Law (Action-Reaction)", "detail": "Every action has an equal & opposite reaction"},
            ],
        }
        en = (
            "### Newton's Laws of Motion (Class 9 Physics)\n"
            "1. **First Law (Inertia):** An object continues in its state of rest or uniform straight-line motion unless acted upon by an unbalanced external force.\n"
            "2. **Second Law (`F = ma`):** Force equals mass × acceleration (`1 Newton = 1 kg·m/s²`).\n"
            "3. **Third Law:** For every action force, there is an **equal and opposite reaction** force acting on two different bodies."
        )
        kn = "**ನ್ಯೂಟನ್‌ನ ಚಲನೆಯ ನಿಯಮಗಳು:** 1) ಜಡತ್ವದ ನಿಯಮ, 2) ಬಲದ ಸೂತ್ರ `F = m × a`, 3) ಪ್ರತಿಯೊಂದು ಕ್ರಿಯೆಗೂ ಸಮನಾದ ವಿರುದ್ಧ ಪ್ರತಿಕ್ರಿಯೆ ಇರುತ್ತದೆ."
        return en, kn, diag_n

    if any(w in ql for w in ("acid", "base", "ph ", "neutralization", "salt", "chemical reaction", "oxidat")):
        diag_c = {
            "kind": "flowchart",
            "title": "Acids, Bases & Neutralization Chart",
            "nodes": [
                {"step": "Acids (pH < 7)", "detail": "Produce H⁺ ions • Turn Blue Litmus Red (e.g. HCl, H2SO4)"},
                {"step": "Neutral (pH = 7)", "detail": "Pure Water / NaCl Salt"},
                {"step": "Bases (pH > 7)", "detail": "Produce OH⁻ ions • Turn Red Litmus Blue (e.g. NaOH)"},
            ],
        }
        en = (
            "### Acids, Bases, pH Scale & Chemical Reactions (Chemistry)\n"
            "- **Acids (`pH 0–6.9`):** Release `H⁺` ions in water; sour taste; turn blue litmus **red** (e.g., `HCl`, `H2SO4`).\n"
            "- **Bases (`pH 7.1–14`):** Release `OH⁻` ions; soapy feel; turn red litmus **blue** (e.g., `NaOH`, `KOH`).\n"
            "- **Neutralization:** `Acid + Base -> Salt + Water` (e.g., `HCl + NaOH -> NaCl + H2O`)."
        )
        kn = "**ಆಮ್ಲಗಳು ಮತ್ತು ಪ್ರತ್ಯಾಮ್ಲಗಳು:** ಆಮ್ಲಗಳು ನೀಲಿ ಲಿಟ್ಮಸ್ ಅನ್ನು ಕೆಂಪು ಮಾಡುತ್ತವೆ (`pH < 7`), ಪ್ರತ್ಯಾಮ್ಲಗಳು ಕೆಂಪು ಲಿಟ್ಮಸ್ ಅನ್ನು ನೀಲಿ ಮಾಡುತ್ತವೆ (`pH > 7`)."
        return en, kn, diag_c

    if any(w in ql for w in ("tense", "grammar", "noun", "verb", "adjective", "active voice", "passive voice", "essay", "letter")):
        diag_g = {
            "kind": "flowchart",
            "title": "English Grammar — 3 Main Tenses Map",
            "nodes": [
                {"step": "Present Tense", "detail": "Simple (V1/Vs) • Continuous (am/is/are+Ving) • Perfect (has/have+V3)"},
                {"step": "Past Tense", "detail": "Simple (V2) • Continuous (was/were+Ving) • Perfect (had+V3)"},
                {"step": "Future Tense", "detail": "Simple (will+V1) • Continuous (will be+Ving) • Perfect (will have+V3)"},
            ],
        }
        en = (
            "### English Grammar Mastery Guide\n"
            "- **Tenses:**\n"
            "  - *Simple Present:* Universal truths / habits (`She reads daily.`)\n"
            "  - *Present Continuous:* Action happening now (`is/are + V-ing`)\n"
            "  - *Simple Past:* Completed action (`V2`, e.g., `wrote, solved`)\n"
            "  - *Simple Future:* Upcoming action (`will + V1`)\n"
            "- **Active -> Passive Voice:** Object becomes Subject (`Active: The teacher praised Aarav` → `Passive: Aarav was praised by the teacher`)."
        )
        kn = "**ಇಂಗ್ಲಿಷ್ ವ್ಯಾಕರಣ (Tenses & Voice):** ವರ್ತಮಾನ (Present), ಭೂತ (Past) ಮತ್ತು ಭವಿಷ್ಯತ್ (Future) ಕಾಲಗಳ ನಿಯಮಗಳನ್ನು ಮೇಲಿನ ಚಾರ್ಟ್‌ನಲ್ಲಿ ಸುಲಭವಾಗಿ ನೋಡಬಹುದು."
        return en, kn, diag_g

    # Return None for open-ended queries so live LLM or Math/Wikipedia engines handle them cleanly first
    return None


def build_generic_study_fallback(q_text: str) -> Optional[tuple[str, str, Optional[dict]]]:
    """Offline fallback structured study breakdown if neither live LLM nor Wikipedia returned a match."""
    ql = (q_text or "").lower().strip()
    diag = infer_diagram_for_topic(q_text)
    academic_signals = (
        "explain", "what is", "how does", "define", "formula", "solve", "derive", "difference between",
        "diagram", "draw", "sketch", "flowchart", "mind map", "example", "biology", "physics", "chemistry",
        "math", "history", "geography", "civics", "economics", "computer", "python", "science", "essay",
        "ukg", "lkg", "poem", "story", "questions", "notes", "summary",
    )
    if not diag and not any(sig in ql for sig in academic_signals):
        return None
    clean_topic = re.sub(
        r"\b(please|can you|explain|generate|create|draw|make|a|an|the|neat|diagram|for|of|with|about)\b",
        "",
        q_text,
        flags=re.I,
    ).strip(" ?.-:") or q_text
    if not diag:
        diag = {
            "kind": "flowchart",
            "title": f"{clean_topic.title()[:48]} — Study Concept Map",
            "nodes": [
                {"step": "1. Core Concept", "detail": clean_topic[:55]},
                {"step": "2. Key Rules / Principles", "detail": "Important definitions, laws & properties"},
                {"step": "3. Formula / Example", "detail": "Worked textbook illustration"},
                {"step": "4. Exam Check", "detail": "Remember units, keywords & neat labeling"},
            ],
        }
    en = (
        f"### {clean_topic.title()} — Structured Study Breakdown\n"
        f"- **Core Concept:** *{clean_topic}* is covered with step-by-step conceptual clarity and visual understanding.\n"
        "- **How to Master in Exams:**\n"
        "  1. State the exact **definition** or governing principle clearly first.\n"
        "  2. Write key **formulas / equations** cleanly inside a box (or draw the **neatly labeled diagram** shown above).\n"
        "  3. Support with one concise solved example or real-life application."
    )
    kn = (
        f"**{clean_topic}:** ಪರೀಕ್ಷೆಯಲ್ಲಿ ಪೂರ್ಣ ಅಂಕ ಪಡೆಯಲು ಸ್ಪಷ್ಟ ವ್ಯಾಖ್ಯಾನ, ಪ್ರಮುಖ ಸೂತ್ರಗಳು ಮತ್ತು ಮೇಲಿನ ಚಿತ್ರ/ಚಾರ್ಟ್‌ನೊಂದಿಗೆ ಹಂತ-ಹಂತವಾಗಿ ಉತ್ತರಿಸಿ."
    )
    return en, kn, diag


def call_live_llm(
    settings,
    *,
    sys_prompt: str,
    history: list[dict],
    user_prompt: str,
) -> tuple[Optional[str], Optional[str]]:
    """
    Route AI chat requests to OpenAI / ChatGPT, Groq, OpenRouter, or Google Gemini
    whenever an admin-configured DB key or server env key is present.
    """
    openai_key = (getattr(settings, "openai_api_key", None) or OPENAI_API_KEY or "").strip()
    if openai_key:
        try:
            if openai_key.startswith("gsk_"):
                url = "https://api.groq.com/openai/v1/chat/completions"
                default_model = "llama-3.3-70b-versatile"
            elif openai_key.startswith("sk-or-"):
                url = "https://openrouter.ai/api/v1/chat/completions"
                default_model = "openai/gpt-4o-mini"
            else:
                url = f"{OPENAI_BASE_URL.rstrip('/')}/chat/completions"
                default_model = OPENAI_MODEL or "gpt-4o-mini"
            model_name = (getattr(settings, "openai_model", None) or "").strip() or default_model
            messages = [{"role": "system", "content": sys_prompt}]
            for h in (history or [])[-6:]:
                h_txt = str(h.get("text") or "").strip()
                if not h_txt:
                    continue
                h_role = "assistant" if str(h.get("role") or "").lower() in {"assistant", "model", "bot"} else "user"
                messages.append({"role": h_role, "content": h_txt[:1200]})
            messages.append({"role": "user", "content": user_prompt})
            r = httpx.post(
                url,
                headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                json={"model": model_name, "messages": messages, "temperature": 0.45, "max_tokens": 1200},
                timeout=18.0,
            )
            if r.status_code == 200:
                choices = r.json().get("choices") or []
                txt = (choices[0].get("message", {}).get("content") or "").strip() if choices else ""
                if txt:
                    return txt, "CHATGPT_LIVE"
        except Exception:
            pass

    gemini_key = (getattr(settings, "gemini_api_key", None) or GEMINI_API_KEY or "").strip()
    if gemini_key:
        try:
            gemini_contents = []
            for h in (history or [])[-6:]:
                h_txt = str(h.get("text") or "").strip()
                if not h_txt:
                    continue
                h_role = "model" if str(h.get("role") or "").lower() in {"assistant", "model", "bot"} else "user"
                gemini_contents.append({"role": h_role, "parts": [{"text": h_txt[:1200]}]})
            gemini_contents.append({"role": "user", "parts": [{"text": user_prompt}]})
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}",
                json={
                    "systemInstruction": {"parts": [{"text": sys_prompt}]},
                    "contents": gemini_contents,
                    "generationConfig": {"temperature": 0.45, "maxOutputTokens": 1200},
                },
                timeout=14.0,
            )
            if r.status_code == 200:
                cands = r.json().get("candidates") or []
                parts = cands[0].get("content", {}).get("parts", []) if cands else []
                txt = "".join(p.get("text", "") for p in parts).strip()
                if txt:
                    return txt, "GEMINI_CHATGPT_LIVE"
        except Exception:
            pass

    return None, None


_SAFE_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}
_SAFE_UNARYOPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _safe_eval_ast(node, x_val: Optional[float] = None) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval_ast(node.body, x_val)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id == "x" and x_val is not None:
        return float(x_val)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARYOPS:
        return _SAFE_UNARYOPS[type(node.op)](_safe_eval_ast(node.operand, x_val))
    if isinstance(node, ast.BinOp):
        left = _safe_eval_ast(node.left, x_val)
        right = _safe_eval_ast(node.right, x_val)
        if isinstance(node.op, ast.Pow):
            if abs(right) > 6 or abs(left) > 1e6:
                raise ValueError("Exponent or base too large")
            return left ** right
        if type(node.op) in _SAFE_BINOPS:
            return _SAFE_BINOPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sqrt" and len(node.args) == 1:
        val = _safe_eval_ast(node.args[0], x_val)
        if val < 0:
            raise ValueError("Negative sqrt")
        return math.sqrt(val)
    raise ValueError("Unsupported math syntax")


def _normalize_math_expr(expr: str) -> str:
    s = expr.replace("^", "**").replace("×", "*").replace("÷", "/").replace("−", "-")
    s = re.sub(r"(\d)\s*([xX\(])", r"\1*\2", s)
    s = re.sub(r"([xX\)])\s*(\()", r"\1*\2", s)
    s = re.sub(r"\)\s*(\d|[xX])", r")*\1", s)
    return s.replace("X", "x")


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-8:
        return str(int(round(val)))
    return f"{val:.4f}".rstrip("0").rstrip(".")


def solve_math_query(q_text: str) -> Optional[tuple[str, str, Optional[dict]]]:
    """Safe AST solver for arithmetic, percentages, linear equations, and quadratic equations."""
    raw = (q_text or "").strip()
    if not raw or len(raw) > 180:
        return None

    # 1) Percentage query: "15% of 200"
    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", raw, flags=re.I)
    if pct_match:
        pct = float(pct_match.group(1))
        whole = float(pct_match.group(2))
        ans = (pct / 100.0) * whole
        ans_s = _fmt_num(ans)
        en = (
            f"### Percentage Solution\n"
            f"- **Question:** `{_fmt_num(pct)}% of {_fmt_num(whole)}`\n"
            f"- **Step 1:** Convert percentage to fraction: `{_fmt_num(pct)} / 100 = {_fmt_num(pct / 100.0)}`\n"
            f"- **Step 2:** Multiply by `{_fmt_num(whole)}`: `({_fmt_num(pct)} / 100) × {_fmt_num(whole)} =` **`{ans_s}`**"
        )
        kn = f"**ಶೇಕಡಾವಾರು ಉತ್ತರ:** `{_fmt_num(pct)}%` ರಷ್ಟು `{_fmt_num(whole)}` = **`{ans_s}`**"
        return en, kn, None

    # Strip natural-language lead-in phrases
    cleaned = re.sub(
        r"^(please|can you|solve|calculate|compute|evaluate|simplify|find(?: the value of)?|what is|how much is)\s+",
        "",
        raw,
        flags=re.I,
    ).strip(" ?.")
    cleaned = re.sub(r"^value of\s+", "", cleaned, flags=re.I).strip(" ?.")

    # 2) Linear or Quadratic equation in variable x (e.g. "2x + 5 = 15", "x^2 - 7x + 12 = 0")
    if "=" in cleaned and re.search(r"[xX]", cleaned):
        parts = cleaned.split("=")
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            try:
                lhs_node = ast.parse(_normalize_math_expr(parts[0].strip()), mode="eval")
                rhs_node = ast.parse(_normalize_math_expr(parts[1].strip()), mode="eval")

                def f(xv: float) -> float:
                    return _safe_eval_ast(lhs_node, xv) - _safe_eval_ast(rhs_node, xv)

                c = f(0.0)
                f1 = f(1.0)
                fm1 = f(-1.0)
                a = (f1 + fm1 - 2.0 * c) / 2.0
                b = (f1 - fm1) / 2.0
                # Confirm expression is linear or quadratic (degree <= 2)
                if abs(f(2.0) - (4.0 * a + 2.0 * b + c)) < 1e-6:
                    if abs(a) < 1e-9 and abs(b) > 1e-9:
                        root = -c / b
                        r_s = _fmt_num(root)
                        en = (
                            f"### Step-by-Step Linear Equation Solution\n"
                            f"- **Given Equation:** `{cleaned}`\n"
                            f"- **Standard Form:** `{_fmt_num(b)}x + ({_fmt_num(c)}) = 0`\n"
                            f"- **Isolate `x`:** `{_fmt_num(b)}x = {_fmt_num(-c)}`  →  `x = {_fmt_num(-c)} / {_fmt_num(b)}`\n"
                            f"- **Final Answer:** **`x = {r_s}`**"
                        )
                        kn = f"**ಸಮೀಕರಣದ ಉತ್ತರ:** `{cleaned}` → **`x = {r_s}`**"
                        diag = {
                            "kind": "flowchart",
                            "title": f"Solving {cleaned[:32]}",
                            "nodes": [
                                {"step": "1. Given Equation", "detail": cleaned},
                                {"step": "2. Standard Form", "detail": f"{_fmt_num(b)}x = {_fmt_num(-c)}"},
                                {"step": "3. Solution", "detail": f"x = {r_s}"},
                            ],
                        }
                        return en, kn, diag
                    if abs(a) >= 1e-9:
                        disc = b * b - 4.0 * a * c
                        en_lines = [
                            "### Step-by-Step Quadratic Equation Solution",
                            f"- **Given Equation:** `{cleaned}`",
                            f"- **Coefficients:** `a = {_fmt_num(a)}`, `b = {_fmt_num(b)}`, `c = {_fmt_num(c)}`",
                            f"- **Discriminant (`D = b² - 4ac`):** `({_fmt_num(b)})² - 4({_fmt_num(a)})({_fmt_num(c)}) =` **`{_fmt_num(disc)}`**",
                        ]
                        if disc >= 0:
                            r1 = (-b + math.sqrt(disc)) / (2.0 * a)
                            r2 = (-b - math.sqrt(disc)) / (2.0 * a)
                            r1_s, r2_s = _fmt_num(r1), _fmt_num(r2)
                            if abs(r1 - r2) < 1e-8:
                                en_lines.append(f"- **Equal Real Root:** **`x = {r1_s}`**")
                                kn = f"**ವರ್ಗ ಸಮೀಕರಣದ ಉತ್ತರ:** `{cleaned}` → **`x = {r1_s}`**"
                            else:
                                en_lines.append(f"- **Quadratic Formula (`x = (-b ± √D) / 2a`):** **`x = {r1_s}`** or **`x = {r2_s}`**")
                                kn = f"**ವರ್ಗ ಸಮೀಕರಣದ ಮೂಲಗಳು:** `{cleaned}` → **`x = {r1_s}, {r2_s}`**"
                            diag = {
                                "kind": "flowchart",
                                "title": f"Quadratic Roots: {cleaned[:30]}",
                                "nodes": [
                                    {"step": "1. Coefficients", "detail": f"a={_fmt_num(a)}, b={_fmt_num(b)}, c={_fmt_num(c)}"},
                                    {"step": "2. Discriminant (b²-4ac)", "detail": f"D = {_fmt_num(disc)}"},
                                    {"step": "3. Real Roots", "detail": f"x = {r1_s}" if abs(r1 - r2) < 1e-8 else f"x = {r1_s}, {r2_s}"},
                                ],
                            }
                            return "\n".join(en_lines), kn, diag
                        real_p = -b / (2.0 * a)
                        imag_p = math.sqrt(-disc) / abs(2.0 * a)
                        en_lines.append(f"- **Complex Roots (`D < 0`):** **`x = {_fmt_num(real_p)} ± {_fmt_num(imag_p)}i`**")
                        kn = f"**ಸಂಕೀರ್ಣ ಮೂಲಗಳು:** **`x = {_fmt_num(real_p)} ± {_fmt_num(imag_p)}i`**"
                        return "\n".join(en_lines), kn, None
            except Exception:
                pass

    # 3) Pure arithmetic expression (require at least one operator so dates/words aren't misparsed)
    if re.fullmatch(r"[\d\s\+\-\*/\^\(\)\.×÷−sqrt]+", cleaned, flags=re.I) and any(op in cleaned for op in ("+", "*", "/", "^", "×", "÷", "sqrt", "(", " - ")):
        try:
            norm = _normalize_math_expr(cleaned)
            tree = ast.parse(norm, mode="eval")
            val = _safe_eval_ast(tree, None)
            ans_s = _fmt_num(val)
            en = (
                f"### Math Calculation\n"
                f"- **Expression:** `{cleaned}`\n"
                f"- **Answer:** **`{ans_s}`**"
            )
            kn = f"**ಗಣಿತದ ಉತ್ತರ:** `{cleaned}` = **`{ans_s}`**"
            return en, kn, None
        except Exception:
            pass
    return None


def lookup_wikipedia_answer(q_text: str) -> Optional[tuple[str, str, Optional[dict]]]:
    """
    Answer open-ended general knowledge, science, history, geography, and conceptual questions
    using live Wikipedia Search + Summary REST API when no LLM key is configured.
    """
    raw = (q_text or "").strip()
    if len(raw) < 3:
        return None
    ql = raw.lower().strip(" ?!.,")
    if ql in {"hi", "hello", "hey", "hii", "ok", "okay", "thanks", "thank you", "bye", "good morning", "good evening", "good afternoon"}:
        return None

    topic = re.sub(
        r"^(please\s+|can you\s+|could you\s+)?"
        r"(tell me about|explain|what is(?: a| an| the)?|what are|who is|who was|where is|when did|define|"
        r"give me(?: information| details| notes)?(?: on| about)?|write(?: a)?(?: short)?(?: note| essay)?(?: on| about)?|"
        r"draw(?: a)?(?: neat)? diagram(?: of| for)?|generate(?: a)? diagram(?: of| for)?)\s+",
        "",
        raw,
        flags=re.I,
    ).strip(" ?!.,:")
    topic = re.sub(r"\s+", " ", topic).strip()
    if len(topic) < 2:
        topic = raw.strip(" ?!.,:")

    headers = {"User-Agent": "AKTPPortalBot/1.0 (contact@aktuition.edu)"}
    try:
        search_resp = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": topic, "srlimit": 3, "format": "json", "utf8": "1"},
            headers=headers,
            timeout=4.5,
        )
        if search_resp.status_code != 200:
            return None
        hits = ((search_resp.json().get("query") or {}).get("search")) or []
        if not hits:
            return None
        chosen = hits[0]
        if "disambiguation" in (chosen.get("snippet") or "").lower() and len(hits) > 1:
            chosen = hits[1]
        title = chosen.get("title") or topic

        sum_resp = httpx.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title, safe='')}",
            headers=headers,
            timeout=4.5,
        )
        if sum_resp.status_code != 200:
            return None
        sdata = sum_resp.json()
        extract = (sdata.get("extract") or "").strip()
        if not extract:
            return None
        desc = (sdata.get("description") or "").strip()
        # Split first 3 clean sentences into ChatGPT-style key points
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", extract) if s.strip()]
        lead = sentences[0] if sentences else extract[:280]
        bullets = sentences[1:4]

        en_lines = [f"### {title}"]
        if desc:
            en_lines.append(f"*{desc.capitalize()}*\n")
        en_lines.append(lead)
        if bullets:
            en_lines.append("\n**Key Takeaways:**")
            for b in bullets:
                en_lines.append(f"- {b}")
        en_lines.append(f"\n*(Verified Knowledge Summary — ask follow-up questions anytime or connect an OpenAI/Gemini API key in Admin Settings for conversational tutoring.)*")

        kn = (
            f"### {title}\n"
            f"- **ಸಂಕ್ಷಿಪ್ತ ಮಾಹಿತಿ:** {lead}\n"
            "*(ಹೆಚ್ಚಿನ ವಿವರ ಅಥವಾ ಪ್ರಶ್ನೆಗಳಿದ್ದರೆ ಇಲ್ಲಿಯೇ ಕೇಳಿ.)*"
        )
        diag = infer_diagram_for_topic(q_text)
        if not diag and (any(w in ql for w in ("diagram", "chart", "flowchart", "cycle", "process", "explain", "how")) or bullets):
            nodes = [{"step": "1. Overview", "detail": (desc or title)[:58]}]
            for idx, b in enumerate(bullets[:3], start=2):
                nodes.append({"step": f"{idx}. Key Fact", "detail": b[:78] + ("..." if len(b) > 78 else "")})
            if len(nodes) < 3:
                nodes.append({"step": f"{len(nodes) + 1}. Key Takeaway", "detail": lead[:78] + ("..." if len(lead) > 78 else "")})
            if len(nodes) < 3:
                nodes.append({"step": "3. Exam Check", "detail": "Revise key definitions & draw neat labeled points"})
            diag = {"kind": "flowchart", "title": f"{title[:44]} — Concept Map", "nodes": nodes}
        return "\n".join(en_lines), kn, diag
    except Exception:
        return None
