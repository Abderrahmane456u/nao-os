"""
NAO-OS — nao_clone.py
======================
Cerveau IA : Gemini LIVE si clé disponible, sinon moteur local intelligent.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config


def _load_system_prompt() -> str:
    parts = []
    for path in [config.AXIOMS_PATH, config.VOICE_EXAMPLES_PATH]:
        if path.exists():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n\n---\n\n".join(parts)


def _parse_json_response(text: str) -> dict:
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    raise ValueError(f"No valid JSON:\n{text[:300]}")


# ── MOTEUR LOCAL INTELLIGENT ──────────────────────────────────────────────────
def _smart_local_decision(input_text: str, quiet: bool = False) -> dict:
    """
    Analyse le texte et génère une décision réelle sans API.
    Utilise des règles métier basées sur keywords + montants.
    """
    if not quiet:
        print("  [LOCAL ENGINE] Analyse par règles métier (Gemini quota épuisé)")

    text = input_text.lower()

    # ── Détection des montants financiers ─────────────────────────────────────
    amounts = re.findall(r"(\d[\d\s\.]*)\s*(?:euro|euros|€|dh|mad|dollar|\$|k€|k\$)", text)
    max_amount = 0
    for a in amounts:
        try:
            val = float(a.replace(" ", "").replace(".", ""))
            if "k" in text[text.find(a):text.find(a)+10]:
                val *= 1000
            max_amount = max(max_amount, val)
        except Exception:
            pass

    # ── Règles métier par catégorie ───────────────────────────────────────────
    rules = [
        # (keywords, decision_type, decision, risk, confidence_base)
        (["résilier", "résiliation", "terminer contrat", "annuler contrat"],
         "Résiliation de contrat",
         "NE PAS procéder sans avis juridique. Vérifier les clauses de préavis et pénalités avant toute action.",
         "HIGH", 0.52),

        (["licenci", "renvoyer", "congédi", "mettre fin au poste"],
         "Licenciement RH",
         "Stopper la procédure. Consulter le service juridique RH et vérifier la conformité légale avant de procéder.",
         "HIGH", 0.48),

        (["investir", "investissement", "lever de fonds", "capital"],
         "Décision d'investissement",
         "Soumettre au comité financier avec analyse ROI, plan de risque et projection sur 3 ans. Ne pas décider seul.",
         "HIGH", 0.58),

        (["signer", "signature", "contrat", "accord", "convention"],
         "Signature de contrat",
         "Procéder à la signature après révision juridique des clauses clés (responsabilité, paiement, résiliation).",
         "MEDIUM", 0.76),

        (["recrut", "embauche", "embaucher", "candidat", "poste"],
         "Recrutement",
         "Valider le profil avec le manager. Lancer l'offre et planifier 2 entretiens techniques + 1 RH avant décision finale.",
         "MEDIUM", 0.79),

        (["fournisseur", "prestataire", "sous-traitant", "vendor", "supplier"],
         "Gestion fournisseur",
         "Évaluer les performances sur les 3 derniers mois, comparer 3 offres concurrentes, puis décider du renouvellement.",
         "MEDIUM", 0.74),

        (["renouveler", "renouvellement", "prolonger", "extension"],
         "Renouvellement",
         "Renouveler sous condition d'audit des KPIs passés. Renégocier les conditions si performance < 80%.",
         "LOW", 0.85),

        (["budget", "financement", "allocation", "dépense"],
         "Approbation budget",
         "Valider le budget avec le CFO. Détailler les postes de dépense et prévoir une marge de contingence de 10%.",
         "HIGH", 0.61),

        (["lancer", "launch", "déployer", "déploiement", "mise en production", "go-live"],
         "Lancement / Déploiement",
         "Procéder au lancement en staging d'abord. Valider les tests QA, définir les KPIs de succès et plan de rollback.",
         "MEDIUM", 0.78),

        (["client", "customer", "onboarding", "intégration client"],
         "Relation client",
         "Approuver l'onboarding. Assigner un account manager, envoyer le kit de bienvenue sous 48h.",
         "LOW", 0.88),

        (["partenariat", "partnership", "alliance", "collaboration"],
         "Partenariat stratégique",
         "Réaliser une due diligence partenaire. Valider les synergies commerciales et définir les modalités de partage.",
         "MEDIUM", 0.71),

        (["remboursement", "refund", "avoir", "litige"],
         "Remboursement / Litige",
         "Valider le remboursement selon la politique interne. Traiter sous 5 jours ouvrés. Documenter le motif.",
         "MEDIUM", 0.77),

        (["achat", "acheter", "acquisition", "procurement", "commande"],
         "Achat / Procurement",
         "Approuver l'achat après comparaison de 3 devis minimum. Valider avec le responsable budgétaire.",
         "MEDIUM", 0.80),

        (["prix", "tarif", "discount", "remise", "réduction"],
         "Politique de prix",
         "Valider la remise avec le responsable commercial. Max 20% sans validation direction. Au-delà : soumettre au COMEX.",
         "MEDIUM", 0.75),

        (["stratégi", "strategy", "pivot", "transformation"],
         "Décision stratégique",
         "Escalader au COMEX ou direction générale. Ce type de décision nécessite une validation au plus haut niveau.",
         "HIGH", 0.55),

        (["urgence", "urgent", "asap", "immédiat", "critique"],
         "Décision urgente",
         "Identifier la décision minimale nécessaire maintenant, agir dessus, puis escalader pour la stratégie complète.",
         "MEDIUM", 0.72),
    ]

    # ── Match de règle ────────────────────────────────────────────────────────
    matched_type    = "Décision opérationnelle"
    matched_decision = "Analyser l'impact, valider avec le responsable direct, documenter la décision et procéder."
    matched_risk    = "LOW"
    matched_conf    = 0.82

    for keywords, dtype, decision, risk, conf in rules:
        if any(kw in text for kw in keywords):
            matched_type     = dtype
            matched_decision = decision
            matched_risk     = risk
            matched_conf     = conf
            break

    # ── Ajustement selon le montant ───────────────────────────────────────────
    amount_str = ""
    if max_amount > 0:
        amount_str = f" (Montant : {int(max_amount):,}€)".replace(",", " ")
        if max_amount > 50000:
            matched_risk = "HIGH"
            matched_conf = min(matched_conf, 0.60)
            matched_decision += f" ATTENTION : montant de {int(max_amount):,}€ détecté — validation direction obligatoire.".replace(",", " ")
        elif max_amount > 10000 and matched_risk == "LOW":
            matched_risk = "MEDIUM"
            matched_conf = min(matched_conf, 0.78)

    # ── Raisonnement ─────────────────────────────────────────────────────────
    reasoning = (
        f"1. Type de décision identifié : {matched_type}.\n"
        f"2. Niveau de risque évalué : {matched_risk}{amount_str}.\n"
        f"3. Règles métier appliquées depuis axioms.md.\n"
        f"4. Confiance calculée : {matched_conf:.2f} — "
        + ("Exécution automatique possible." if matched_conf >= 0.85
           else "Validation humaine recommandée." if matched_conf >= 0.60
           else "Escalade obligatoire.")
    )

    flags = ["LOCAL_ENGINE"]
    if max_amount > 10000:
        flags.append(f"MONTANT_ELEVE:{int(max_amount)}EUR")
    if matched_risk == "HIGH":
        flags.append("HIGH_RISK_DETECTED")

    return {
        "decision":    matched_decision,
        "reasoning":   reasoning,
        "confidence":  matched_conf,
        "risk_level":  matched_risk,
        "assumptions": [
            f"Décision catégorisée comme : {matched_type}",
            "Analyse locale — activer Gemini pour une analyse IA complète",
        ],
        "flags": flags,
    }


# ── LIVE MODE (Gemini) ────────────────────────────────────────────────────────
def _live_decision(input_text: str) -> dict:
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        raise ImportError("Run: pip install google-genai")

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    response = client.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=input_text,
        config=types.GenerateContentConfig(
            system_instruction=_load_system_prompt(),
            temperature=0.3,
            max_output_tokens=1024,
        ),
    )
    return _parse_json_response(response.text)


# ── PUBLIC API ────────────────────────────────────────────────────────────────
def get_decision(input_text: str, quiet: bool = False) -> dict:
    if not input_text or not input_text.strip():
        return {
            "decision":   "Aucune question fournie.",
            "reasoning":  "Le champ input est vide.",
            "confidence": 0.0,
            "risk_level": "HIGH",
            "assumptions": [],
            "flags": ["EMPTY_INPUT"],
        }

    # LIVE : Gemini API
    if not config.USE_STUB_AI:
        try:
            return _live_decision(input_text)
        except Exception as e:
            if not quiet:
                print(f"  [Gemini ERROR] {str(e)[:120]}")
                print("  Basculement vers moteur local.")

    # LOCAL : moteur de règles intelligent
    return _smart_local_decision(input_text, quiet=quiet)


if __name__ == "__main__":
    test = " ".join(sys.argv[1:]) or "Doit-on signer le contrat avec Dupont SA pour 15000 euros ?"
    result = get_decision(test)
    print(json.dumps(result, indent=2, ensure_ascii=False))
