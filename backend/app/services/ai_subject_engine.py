import json
import re
from typing import Optional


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

    # If user explicitly asked a subject/concept question or asked to generate/draw a diagram on any topic
    academic_signals = (
        "explain", "what is", "how does", "define", "formula", "solve", "derive", "difference between",
        "diagram", "draw", "sketch", "flowchart", "mind map", "example", "biology", "physics", "chemistry",
        "math", "history", "geography", "civics", "economics", "computer", "python", "science", "essay",
        "ukg", "lkg", "poem", "story", "questions", "notes", "summary",
    )
    if diag or any(sig in ql for sig in academic_signals):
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
            f"- **Core Concept:** *{clean_topic}* is covered under AK Tuition's curriculum with step-by-step conceptual clarity and visual understanding.\n"
            "- **How to Master in Exams:**\n"
            "  1. State the exact **definition** or governing principle clearly first.\n"
            "  2. Write key **formulas / equations** cleanly inside a box (or draw a **neatly labeled diagram** shown above).\n"
            "  3. Support with one concise solved example or real-life application.\n\n"
            "*(Tip: Ask a specific formula or question like `'Solve x^2 - 5x + 6 = 0'`, `'Draw photosynthesis diagram'`, or `'Explain Ohm's Law'` for complete worked solutions!)*"
        )
        kn = (
            f"**{clean_topic}:** ಪರೀಕ್ಷೆಯಲ್ಲಿ ಪೂರ್ಣ ಅಂಕ ಪಡೆಯಲು ಸ್ಪಷ್ಟ ವ್ಯಾಖ್ಯಾನ, ಪ್ರಮುಖ ಸೂತ್ರಗಳು ಮತ್ತು ಮೇಲಿನ ಚಿತ್ರ/ಚಾರ್ಟ್‌ನೊಂದಿಗೆ ಹಂತ-ಹಂತವಾಗಿ ಉತ್ತರಿಸಿ. "
            "ನಿರ್ದಿಷ್ಟ ಪ್ರಶ್ನೆ ಅಥವಾ ಸಮೀಕರಣವನ್ನು ಕೇಳಿದರೆ ಪೂರ್ಣ ವಿವರಣೆಯನ್ನು ನೀಡಲಾಗುತ್ತದೆ."
        )
        return en, kn, diag

    return None
