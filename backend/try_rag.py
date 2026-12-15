import asyncio

from app.rag.chunking.text_chunker import chunk_text
from app.rag.embeddings.ollama_embedder import embed_texts
from app.rag.retrieval import vector_store

SAMPLE = """Acme Cash Services support handbook.

Error E210 means the card reader is not responding. Restart the terminal, check that the reader cable is firmly connected, and try again. If E210 appears twice, replace the reader.

Error E305 means the cash drawer is jammed. Open the drawer manually with the service key and remove any stuck notes.

Technician service hours are Monday to Friday, 08:00 to 17:00. Emergency call-outs outside these hours are charged at a higher rate and must be approved by a supervisor.

To reset a locked user account, a supervisor must open the admin panel, select the user, and choose Reset PIN.
"""


async def main():
    chunks = chunk_text(SAMPLE, 300, 50)
    print(f"Chunks: {len(chunks)}")

    vectors = await embed_texts(chunks)
    print(f"Vector size: {len(vectors[0])}")

    vector_store.delete_document("demo")
    vector_store.add_chunks("demo", "handbook.txt", chunks, vectors)

    for question in ["What does error E210 mean?", "When can I get a technician?"]:
        q_vec = (await embed_texts([question]))[0]
        hits = vector_store.search(q_vec, k=2, doc_ids=["demo"])
        print(f"\nQ: {question}")
        for h in hits:
            print(f"  distance={h['distance']:.3f} | {h['text'][:90]!r}")


asyncio.run(main())