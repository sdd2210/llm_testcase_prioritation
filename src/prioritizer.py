from typing import List, Dict, Any

class TestPrioritizer:
    """
    Xếp hạng ưu tiên các Test Case ứng viên.
    Dựa trên kết quả từ Vector Database, ta thực hiện sắp xếp hoặc tính toán điểm (scoring).
    """

    def rank_tests(self, candidate_tests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Xếp hạng lại danh sách các Test Case ứng viên.

        Args:
            candidate_tests (List[Dict[str, Any]]): Danh sách test lấy từ VectorDB (kèm distance).

        Returns:
            List[Dict[str, Any]]: Danh sách đã được sắp xếp theo độ ưu tiên (giảm dần).
        """
        # Distance càng nhỏ (Cosine Similarity gần 1) thì độ ưu tiên càng cao.
        # Ta sắp xếp theo distance tăng dần.
        
        # Sắp xếp danh sách (ChromaDB đã mặc định sắp xếp nhưng ta làm rõ logic ở đây)
        ranked_list = sorted(candidate_tests, key=lambda x: x['distance'])

        # Gán nhãn priority cho người dùng dễ đọc
        for idx, test in enumerate(ranked_list):
            test['rank'] = idx + 1
            test['priority_score'] = 1 - test['distance'] # Chuyển distance sang score [0, 1]

        return ranked_list

if __name__ == "__main__":
    # Test nhanh
    prioritizer = TestPrioritizer()
    sample_results = [
        {"id": "T1", "distance": 0.45},
        {"id": "T2", "distance": 0.12},
        {"id": "T3", "distance": 0.89}
    ]
    ranked = prioritizer.rank_tests(sample_results)
    for r in ranked:
        print(f"Rank {r['rank']}: ID={r['id']}, Score={r['priority_score']:.4f}")
