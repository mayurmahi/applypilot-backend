import chromadb
from chromadb.utils import embedding_functions

chroma_client = chromadb.PersistentClient(path="./chroma_data")

embedding_fn = embedding_functions.DefaultEmbeddingFunction()

resume_collection = chroma_client.get_or_create_collection(
    name="resume_chunks",
    embedding_function=embedding_fn
)

def add_resume_chunks(user_id: int, chunks: list[str]):
    ids = [f"user_{user_id}_chunk_{i}" for i in range(len(chunks))]
    metadatas = [{"user_id": str(user_id)} for _ in chunks]
    resume_collection.add(
        documents=chunks,
        ids=ids,
        metadatas=metadatas
    )

def search_resume_chunks(user_id: int, query: str, n_results: int = 5):
    results = resume_collection.query(
        query_texts=[query],
        n_results=n_results,
        where={"user_id": str(user_id)}
    )
    return results["documents"][0] if results["documents"] else []

def delete_user_chunks(user_id: int):
    resume_collection.delete(where={"user_id": str(user_id)})