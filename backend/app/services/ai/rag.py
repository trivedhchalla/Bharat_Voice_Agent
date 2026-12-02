from app.core.database import schemes_collection
from app.services.ai.gemini import gemini_client
import re
import json

class RAGService:

    def _rule_based_eligible(self, profile: dict, scheme: dict) -> tuple[bool, int, str]:
        """
        Zero-LLM eligibility check. Returns (eligible, confidence, reason).
        Checks occupation, state, income, caste against scheme eligibility_criteria text.
        """
        criteria = (scheme.get("eligibility_criteria") or "").lower()
        title = (scheme.get("title") or "").lower()

        if not criteria and not title:
            return True, 50, "No eligibility criteria specified — assumed eligible."

        score = 0
        reasons = []

        occupation = (profile.get("occupation") or "").lower()
        state = (profile.get("state") or "").lower()
        caste = (profile.get("caste_category") or "").lower()
        income = profile.get("annual_income")

        # --- Occupation match ---
        OCC_KEYWORDS = {
            "farmer": ["farmer", "agriculture", "farming", "kisan", "rythu", "cultivat"],
            "student": ["student", "scholar", "education", "academic", "school", "college"],
            "labourer": ["labour", "worker", "labourer", "laborer", "migrant"],
            "unemployed": ["unemployed", "job seeker", "youth"],
            "business": ["business", "entrepreneur", "self-employ", "msme", "trader"],
            "government employee": ["government", "govt", "employee", "service"],
            "teacher": ["teacher", "educator", "professor"],
            "driver": ["driver", "transport"],
        }
        if occupation:
            occ_keys = OCC_KEYWORDS.get(occupation, [occupation])
            matched = any(k in criteria or k in title for k in occ_keys)
            is_all = "all" in criteria or "everyone" in criteria or "any" in criteria
            if matched or is_all:
                score += 40
                reasons.append(f"Occupation '{occupation}' matches")
            else:
                # Check if scheme explicitly excludes this occupation
                return False, 10, f"Scheme appears targeted at a different occupation than '{occupation}'"

        # --- State match ---
        if state:
            state_words = state.split()
            state_match = any(w in criteria or w in title for w in state_words if len(w) > 3)
            is_national = any(k in criteria for k in ["national", "all states", "india", "central", "bharath"])
            if state_match or is_national or not state_words:
                score += 25
                reasons.append(f"State '{state}' eligible")
            else:
                score += 5  # don't hard-reject on state, scheme may be national

        # --- Caste / category match ---
        if caste:
            CASTE_KEYS = {
                "sc": ["sc", "scheduled caste", "dalit"],
                "st": ["st", "scheduled tribe", "tribal", "adivasi"],
                "obc": ["obc", "backward class", "backward community"],
                "general": ["general", "open", "all categories", "unreserved", "oc"],
            }
            caste_keys = CASTE_KEYS.get(caste.lower(), [caste.lower()])
            caste_match = any(k in criteria for k in caste_keys)
            is_all_caste = any(k in criteria for k in ["all caste", "all category", "any category", "regardless"])
            if caste_match or is_all_caste:
                score += 20
                reasons.append(f"Caste category '{caste}' qualifies")
            # soft penalty — don't hard reject

        # --- Income match ---
        if income:
            income_limits = re.findall(r'(\d[\d,\.]*)\s*(?:lakh|lakhs|lac|rs\.?|rupees?)', criteria)
            for limit_str in income_limits:
                try:
                    limit_val = float(limit_str.replace(",", ""))
                    if limit_val < 1000:  # assume it's in lakhs
                        limit_val *= 100000
                    if income <= limit_val:
                        score += 15
                        reasons.append(f"Income {income} within limit")
                    else:
                        score -= 10
                        reasons.append(f"Income may exceed limit of {limit_val}")
                except Exception:
                    pass

        if score <= 0:
            score = 30  # neutral — give benefit of doubt

        eligible = score >= 30
        confidence = min(score, 100)
        reason = "; ".join(reasons) if reasons else "Potentially eligible based on profile"
        return eligible, confidence, reason

    async def _generate_keywords_rule_based(self, profile: dict) -> str:
        """Build search keywords from profile without LLM."""
        terms = []
        if profile.get("occupation"):
            terms.append(profile["occupation"].lower())
        if profile.get("state"):
            terms.append(profile["state"].lower())
        if profile.get("caste_category"):
            terms.append(profile["caste_category"])
        if profile.get("education"):
            terms.append(profile["education"].lower())
        # Generic terms
        terms += ["scheme", "subsidy", "government"]
        return " ".join(terms)

    async def discover_schemes(self, profile: dict) -> list[dict]:
        """
        Discovers relevant schemes for a user profile.
        Uses LLM for keyword generation + eligibility if available,
        falls back to rule-based keyword search + rule-based eligibility.
        """
        try:
            # 1. Generate keywords (try LLM, fallback to rule-based)
            keywords = []
            try:
                keywords = await gemini_client.generate_keywords(profile)
            except Exception:
                pass

            if keywords:
                search_query = " ".join(keywords)
            else:
                search_query = await self._generate_keywords_rule_based(profile)

            print(f"RAG search query: '{search_query}'")

            # 2. Fetch candidates via MongoDB text search
            candidates = []
            if search_query.strip():
                cursor = schemes_collection.find(
                    {"$text": {"$search": search_query}},
                    {"score": {"$meta": "textScore"}}
                ).sort([("score", {"$meta": "textScore"})]).limit(10)
                async for doc in cursor:
                    doc["_id"] = str(doc["_id"])
                    candidates.append(doc)

            # Fallback: pull all schemes
            if not candidates:
                print("No text index matches. Falling back to full scan.")
                cursor = schemes_collection.find().limit(15)
                async for doc in cursor:
                    doc["_id"] = str(doc["_id"])
                    candidates.append(doc)

            print(f"Found {len(candidates)} candidate schemes for evaluation.")

            # 3. Evaluate eligibility — try LLM first, fall back to rule-based
            evaluations = []
            try:
                evaluations = await gemini_client.evaluate_multiple_eligibility(profile, candidates)
            except Exception:
                pass

            if evaluations:
                eval_map = {str(e.get("id")): e for e in evaluations if e.get("eligible")}
            else:
                # Rule-based fallback
                print("Using rule-based eligibility evaluation.")
                eval_map = {}
                for candidate in candidates:
                    cand_id = str(candidate.get("id"))
                    eligible, confidence, reason = self._rule_based_eligible(profile, candidate)
                    if eligible:
                        eval_map[cand_id] = {
                            "id": cand_id,
                            "eligible": True,
                            "confidence": confidence,
                            "reason": reason
                        }

            eligible_schemes = []
            for candidate in candidates:
                cand_id = str(candidate.get("id"))
                if cand_id in eval_map:
                    evaluation = eval_map[cand_id]
                    eligible_schemes.append({
                        "id": candidate.get("id"),
                        "title": candidate.get("title"),
                        "description": candidate.get("description"),
                        "benefits": candidate.get("benefits"),
                        "required_documents": candidate.get("required_documents", []),
                        "application_deadline": candidate.get("application_deadline", "Open"),
                        "source_url": candidate.get("source_url", ""),
                        "eligibility_reason": evaluation.get("reason", "Eligible"),
                        "confidence": evaluation.get("confidence", 50)
                    })

            eligible_schemes.sort(key=lambda x: x["confidence"], reverse=True)
            print(f"Returning {len(eligible_schemes)} eligible schemes.")
            return eligible_schemes

        except Exception as e:
            print("Error in RAG discover_schemes:", e)
            return []

rag_service = RAGService()
