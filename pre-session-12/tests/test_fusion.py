from app.retrieval.fusion import reciprocal_rank_fusion


def test_items_present_in_both_rankings_win():
    assert reciprocal_rank_fusion([[1, 2, 3], [3, 4]])[0] == 3
    assert reciprocal_rank_fusion([[1, 2], []]) == [1, 2]
