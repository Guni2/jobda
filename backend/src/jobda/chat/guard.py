def filter_answer_ids(answer_ids: list[int], retrieved_ids: list[int]) -> list[int]:
    allowed = set(retrieved_ids)
    return list(dict.fromkeys(i for i in answer_ids if i in allowed))
