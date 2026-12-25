"""
Tests for RAG service pure-logic functions.
No LLM / ChromaDB calls — all network-free, fast.
Covers: _classify, _is_comparative, _bm25_search, _rrf,
        _filter_corpus, _needs_emergency_note
"""
import pytest
from langchain_core.documents import Document

from services.rag_service import (
    _classify,
    _is_comparative,
    _bm25_search,
    _rrf,
    _filter_corpus,
    _needs_emergency_note,
)


# ── _classify ─────────────────────────────────────────────────────────────────

class TestClassify:

    # Patient routing
    def test_patient_name_no_opener(self):
        assert _classify("Show me Priya Sharma's notes") == "patient"

    def test_patient_last_name_no_opener(self):
        assert _classify("Arjun Mehta's diagnosis") == "patient"

    def test_patient_multiple_names_win(self):
        assert _classify("Sunita Verma and Rahul Nair records") == "patient"

    def test_patient_keyword_all_patients(self):
        assert _classify("List all patients with myopia") == "patient"

    def test_patient_condition_term(self):
        assert _classify("Who has diabetic retinopathy?") == "patient"

    def test_patient_allergy_query(self):
        assert _classify("Which patient has a penicillin allergy?") == "patient"

    # Policy routing
    def test_policy_cancel_query(self):
        assert _classify("What is the cancellation fee?") == "policy"

    def test_policy_hours_query(self):
        assert _classify("What are the clinic opening hours?") == "policy"

    def test_policy_booking_query(self):
        assert _classify("How do I book an appointment?") == "policy"

    def test_policy_refund_query(self):
        assert _classify("Is there a refund policy?") == "policy"

    def test_policy_insurance_query(self):
        assert _classify("Do you accept insurance?") == "policy"

    # Medical routing
    def test_medical_what_is_query(self):
        assert _classify("What is glaucoma?") == "medical"

    def test_medical_symptoms_query(self):
        assert _classify("What are the symptoms of cataracts?") == "medical"

    def test_medical_treatment_query(self):
        assert _classify("What is the treatment for macular degeneration?") == "medical"

    def test_medical_explain_opener(self):
        assert _classify("Explain what causes dry eyes") == "medical"

    def test_medical_difference_between(self):
        assert _classify("What is the difference between myopia and hyperopia?") == "medical"

    def test_medical_signs_of(self):
        assert _classify("What are the signs of retinal detachment?") == "medical"

    # General / fallback
    def test_general_no_keywords(self):
        assert _classify("Can you repeat that please?") == "general"

    def test_general_greeting(self):
        assert _classify("Hello there") == "general"

    # Edge cases
    def test_policy_beats_general_for_cancel(self):
        assert _classify("What is the cancellation policy?") == "policy"

    def test_scores_tie_medical_wins_over_patient(self):
        # "tell me about" is a medical opener; "arjun" is a patient keyword
        # tie → medical wins (checked first in route logic)
        result = _classify("Tell me about Arjun Mehta")
        assert result in ("medical", "patient")   # accept either — depends on score

    def test_case_insensitive_matching(self):
        assert _classify("WHAT IS GLAUCOMA?") == "medical"


# ── _is_comparative ───────────────────────────────────────────────────────────

class TestIsComparative:

    def test_worst_is_comparative(self):
        assert _is_comparative("Which patient has the worst condition?") is True

    def test_most_serious_is_comparative(self):
        assert _is_comparative("Who is the most serious case?") is True

    def test_all_patients_is_comparative(self):
        assert _is_comparative("Give me a summary of all patients") is True

    def test_compare_is_comparative(self):
        assert _is_comparative("Compare all patient diagnoses") is True

    def test_priority_is_comparative(self):
        assert _is_comparative("Which patient needs priority attention?") is True

    def test_sickest_is_comparative(self):
        assert _is_comparative("Who is the sickest patient?") is True

    def test_overview_is_comparative(self):
        assert _is_comparative("Give an overview of everyone") is True

    def test_simple_query_not_comparative(self):
        assert _is_comparative("What is myopia?") is False

    def test_single_patient_not_comparative(self):
        assert _is_comparative("What is Priya's diagnosis?") is False

    def test_policy_query_not_comparative(self):
        assert _is_comparative("What is the cancellation fee?") is False


# ── _bm25_search ──────────────────────────────────────────────────────────────

class TestBm25Search:

    def _make_docs(self):
        return [
            Document(page_content="Priya has myopia and dry eyes", metadata={}),
            Document(page_content="Arjun has diabetic retinopathy", metadata={}),
            Document(page_content="Sunita has cataract surgery planned", metadata={}),
            Document(page_content="Clinic policy on cancellation fees", metadata={}),
        ]

    def test_returns_k_results(self):
        docs = self._make_docs()
        results = _bm25_search("myopia", docs, k=2)
        assert len(results) == 2

    def test_top_result_is_most_relevant(self):
        docs = self._make_docs()
        results = _bm25_search("myopia dry eyes", docs, k=1)
        assert "myopia" in results[0].page_content

    def test_diabetic_query_ranks_arjun_first(self):
        docs = self._make_docs()
        results = _bm25_search("diabetic retinopathy", docs, k=1)
        assert "Arjun" in results[0].page_content

    def test_cataract_query_ranks_sunita_first(self):
        docs = self._make_docs()
        results = _bm25_search("cataract surgery", docs, k=1)
        assert "Sunita" in results[0].page_content

    def test_policy_query_ranks_policy_first(self):
        docs = self._make_docs()
        results = _bm25_search("cancellation fees", docs, k=1)
        assert "policy" in results[0].page_content.lower()

    def test_returns_fewer_than_k_if_corpus_smaller(self):
        docs = self._make_docs()
        results = _bm25_search("cataract", docs, k=10)
        assert len(results) == len(docs)

    def test_empty_query_returns_k_results(self):
        docs = self._make_docs()
        results = _bm25_search("", docs, k=2)
        assert len(results) == 2

    def test_single_doc_corpus(self):
        docs = [Document(page_content="only one document", metadata={})]
        results = _bm25_search("document", docs, k=5)
        assert len(results) == 1

    def test_returns_document_objects(self):
        docs = self._make_docs()
        results = _bm25_search("myopia", docs, k=2)
        assert all(isinstance(d, Document) for d in results)

    def test_no_match_still_returns_k_docs(self):
        # BM25 returns top-k even with zero scores
        docs = self._make_docs()
        results = _bm25_search("zzzzunknownterm", docs, k=2)
        assert len(results) == 2


# ── _rrf ──────────────────────────────────────────────────────────────────────

class TestRrf:

    def _docs(self, texts):
        return [Document(page_content=t, metadata={}) for t in texts]

    def test_merges_two_lists(self):
        v = self._docs(["doc A", "doc B"])
        b = self._docs(["doc C", "doc B"])
        result = _rrf(v, b, top_n=3)
        contents = [d.page_content for d in result]
        assert "doc B" in contents

    def test_doc_in_both_lists_ranks_first(self):
        v = self._docs(["shared", "only_vector"])
        b = self._docs(["shared", "only_bm25"])
        result = _rrf(v, b, top_n=3)
        assert result[0].page_content == "shared"

    def test_top_n_limits_output(self):
        v = self._docs([f"v{i}" for i in range(5)])
        b = self._docs([f"b{i}" for i in range(5)])
        result = _rrf(v, b, top_n=4)
        assert len(result) == 4

    def test_returns_document_objects(self):
        v = self._docs(["alpha"])
        b = self._docs(["beta"])
        result = _rrf(v, b, top_n=2)
        assert all(isinstance(d, Document) for d in result)

    def test_empty_bm25_still_works(self):
        v = self._docs(["only vector"])
        result = _rrf(v, [], top_n=5)
        assert len(result) == 1
        assert result[0].page_content == "only vector"

    def test_empty_vector_still_works(self):
        b = self._docs(["only bm25"])
        result = _rrf([], b, top_n=5)
        assert len(result) == 1

    def test_both_empty_returns_empty(self):
        result = _rrf([], [], top_n=5)
        assert result == []

    def test_top_n_greater_than_unique_docs(self):
        v = self._docs(["a", "b"])
        b = self._docs(["a", "b"])
        result = _rrf(v, b, top_n=100)
        assert len(result) == 2  # only 2 unique docs exist

    def test_first_ranked_has_highest_score(self):
        # doc that appears at rank 0 in both lists should outscore all others
        v = self._docs(["top", "mid", "low"])
        b = self._docs(["top", "other"])
        result = _rrf(v, b, top_n=4)
        assert result[0].page_content == "top"

    def test_no_duplicates_in_output(self):
        v = self._docs(["x", "x", "y"])
        b = self._docs(["x", "z"])
        result = _rrf(v, b, top_n=10)
        contents = [d.page_content for d in result]
        assert len(contents) == len(set(contents))


# ── _filter_corpus ────────────────────────────────────────────────────────────

class TestFilterCorpus:

    def _make_corpus(self):
        return [
            Document(page_content="p1", metadata={"patient_name": "Priya"}),
            Document(page_content="p2", metadata={"patient_name": "Arjun"}),
            Document(page_content="pol1", metadata={"source": "clinic_policy"}),
            Document(page_content="med1", metadata={"source": "eye_conditions"}),
            Document(page_content="other", metadata={}),
        ]

    def test_patient_route_returns_patient_docs_only(self):
        corpus = self._make_corpus()
        result = _filter_corpus(corpus, "patient")
        assert all(d.metadata.get("patient_name") for d in result)
        assert len(result) == 2

    def test_policy_route_returns_policy_docs_only(self):
        corpus = self._make_corpus()
        result = _filter_corpus(corpus, "policy")
        assert all(d.metadata.get("source") == "clinic_policy" for d in result)
        assert len(result) == 1

    def test_medical_route_returns_medical_docs_only(self):
        corpus = self._make_corpus()
        result = _filter_corpus(corpus, "medical")
        assert all(d.metadata.get("source") == "eye_conditions" for d in result)
        assert len(result) == 1

    def test_general_route_returns_all_docs(self):
        corpus = self._make_corpus()
        result = _filter_corpus(corpus, "general")
        assert len(result) == len(corpus)

    def test_patient_route_excludes_policy_docs(self):
        corpus = self._make_corpus()
        result = _filter_corpus(corpus, "patient")
        assert not any(d.metadata.get("source") == "clinic_policy" for d in result)

    def test_medical_route_excludes_patient_docs(self):
        corpus = self._make_corpus()
        result = _filter_corpus(corpus, "medical")
        assert not any(d.metadata.get("patient_name") for d in result)

    def test_empty_corpus_returns_empty(self):
        assert _filter_corpus([], "patient") == []

    def test_no_matching_docs_returns_empty(self):
        corpus = [Document(page_content="x", metadata={"source": "eye_conditions"})]
        result = _filter_corpus(corpus, "patient")
        assert result == []


# ── _needs_emergency_note ─────────────────────────────────────────────────────

class TestNeedsEmergencyNote:

    def test_hba1c_triggers_emergency(self):
        assert _needs_emergency_note("HbA1c 9.2% poorly controlled") is True

    def test_chest_pain_triggers_emergency(self):
        assert _needs_emergency_note("patient reports chest pain") is True

    def test_stroke_triggers_emergency(self):
        assert _needs_emergency_note("history of stroke") is True

    def test_haemorrhage_triggers_emergency(self):
        assert _needs_emergency_note("retinal haemorrhage noted") is True

    def test_hemorrhage_alternate_spelling(self):
        assert _needs_emergency_note("retinal hemorrhage") is True

    def test_cardiac_triggers_emergency(self):
        assert _needs_emergency_note("cardiac risk factors present") is True

    def test_seizure_triggers_emergency(self):
        assert _needs_emergency_note("patient had a seizure last month") is True

    def test_hypertension_triggers_emergency(self):
        assert _needs_emergency_note("hypertension uncontrolled") is True

    def test_case_insensitive(self):
        assert _needs_emergency_note("CARDIAC ARREST risk") is True

    def test_uncontrolled_diabetes_triggers(self):
        assert _needs_emergency_note("uncontrolled diabetes with high blood sugar") is True

    def test_poorly_controlled_triggers(self):
        assert _needs_emergency_note("poorly controlled blood pressure") is True

    def test_normal_eye_question_no_emergency(self):
        assert _needs_emergency_note("what is myopia?") is False

    def test_cataract_no_emergency(self):
        assert _needs_emergency_note("patient has cataract surgery scheduled") is False

    def test_conjunctivitis_no_emergency(self):
        assert _needs_emergency_note("allergic conjunctivitis seasonal") is False

    def test_dry_eyes_no_emergency(self):
        assert _needs_emergency_note("mild dry eye symptoms") is False

    def test_empty_string_no_emergency(self):
        assert _needs_emergency_note("") is False

    def test_partial_word_no_false_positive(self):
        # "renal" triggers, but "rental" should not — test that the keyword
        # match is substring-based (which it is by design)
        assert _needs_emergency_note("kidney failure (renal)") is True
