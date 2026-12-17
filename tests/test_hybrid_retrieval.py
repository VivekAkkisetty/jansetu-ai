from backend.retrieval.bm25 import BM25Index, tokenize
from backend.retrieval.hybrid import rrf_fuse


def test_tokenize_normalises_numbers_and_drops_stopwords():
    assert tokenize("Pension of Rs.10,000 or MORE") == ["pension", "rs", "10000", "more"]
    assert tokenize("రైతు భరోసా") == ["రైతు", "భరోసా"]


def test_bm25_prefers_rare_exact_terms():
    idx = BM25Index(["farmers get income support", "ekyc by otp or biometric", "farmers land records"])
    assert idx.top_k("ekyc otp", 1)[0][0] == 1
    assert idx.top_k("passport", 3) == []  # no overlap -> nothing returned


def test_rrf_rewards_agreement_between_retrievers():
    fused = rrf_fuse([["a", "b", "c"], ["b", "d"]], k=3)
    assert fused[0][0] == "b"  # ranked by both lists
    assert {cid for cid, _ in fused} <= {"a", "b", "c", "d"}
