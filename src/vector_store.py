import chromadb
from chromadb.utils import embedding_functions
from typing import List, Dict, Any, Optional
import os

class TestVectorDB:
    """
    Quản lý Vector Database cho các Test Case hiện có.
    Sử dụng ChromaDB để lưu trữ và tìm kiếm theo nội dung mã nguồn (Dense Retrieval).
    """

    def __init__(self, persist_directory: str = "./data/chroma_db"):
        """
        Khởi tạo connection tới ChromaDB.

        Args:
            persist_directory (str): Thư mục lưu trữ database.
        """
        self.client = chromadb.PersistentClient(path=persist_directory)
        
        # Sử dụng mô hình embedding mặc định của Chroma (sentence-transformers/all-MiniLM-L6-v2)
        # Hoặc có thể cấu hình OpenAI embedding tại đây.
        self.collection = self.client.get_or_create_collection(
            name="test_cases",
            metadata={"hnsw:space": "cosine"} # Sử dụng Cosine Similarity cho mã nguồn
        )

    def clear_db(self):
        """
        Xoá toàn bộ dữ liệu hiện có trong Collection.
        Nên dùng khi bạn muốn Index một dự án hoàn toàn mới.
        """
        try:
            self.client.delete_collection(name="test_cases")
            self.collection = self.client.get_or_create_collection(
                name="test_cases",
                metadata={"hnsw:space": "cosine"}
            )
        except Exception as e:
            print(f"Lỗi khi xoá DB: {e}")

    def index_existing_tests(self, tests_data: List[Dict[str, str]]):
        """
        Thêm các Test Case hiện có vào cơ sở dữ liệu.

        Args:
            tests_data (List[Dict[str, str]]): Danh sách các dict chứa 'id', 'code', 'file_path'.
        """
        ids = [t['id'] for t in tests_data]
        documents = [t['code'] for t in tests_data]
        metadatas = [{"file_path": t['file_path']} for t in tests_data]

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas
        )

    def search_similar_tests(self, proxy_test_code: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Tìm kiếm các Test Case có độ tương đồng cao nhất với Proxy Test.

        Args:
            proxy_test_code (str): Mã nguồn của Proxy Test (do LLM sinh ra).
            top_k (int): Số lượng kết quả muốn lấy.

        Returns:
            List[Dict[str, Any]]: Danh sách các Test Case tương đồng kèm theo điểm số (distance).
        """
        results = self.collection.query(
            query_texts=[proxy_test_code],
            n_results=top_k
        )

        # Format lại kết quả
        formatted_results = []
        if results['ids']:
            for i in range(len(results['ids'][0])):
                formatted_results.append({
                    "id": results['ids'][0][i],
                    "code": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "distance": results['distances'][0][i]
                })
        
        return formatted_results

if __name__ == "__main__":
    # Test nhanh (Giả định chroma đã cài đặt)
    try:
        db = TestVectorDB("./data/test_db")
        sample_tests = [
            {"id": "test_1", "code": "def test_login_success(): ...", "file_path": "tests/auth.py"},
            {"id": "test_2", "code": "def test_add_item_to_cart(): ...", "file_path": "tests/cart.py"}
        ]
        db.index_existing_tests(sample_tests)
        
        query = "def test_user_authentication(): pass"
        results = db.search_similar_tests(query, top_k=2)
        print("Search Results:")
        for r in results:
            print(f"- ID: {r['id']}, Distance: {r['distance']}")
    except Exception as e:
        print(f"Error: {e}")
