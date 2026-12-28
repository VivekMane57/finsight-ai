import hashlib
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()


class EmbeddingService:
    """Semantic embeddings from an Azure OpenAI embedding deployment."""

    client = None
    BATCH_SIZE = 100
    WORKERS = 6  # batches sent at the same time
    CACHE_DIR = "vectorstore/embedding_cache"

    @staticmethod
    def _client():
        if EmbeddingService.client is None:
            EmbeddingService.client = AzureOpenAI(
                api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
                api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
                max_retries=8,  # waits and retries when the rate limit is hit
            )
        return EmbeddingService.client

    @staticmethod
    def _deployment():
        deployment = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
        if not deployment:
            raise ValueError("Set AZURE_OPENAI_EMBEDDING_DEPLOYMENT in .env")
        return deployment

    @staticmethod
    def _encode(texts):
        deployment = EmbeddingService._deployment()
        client = EmbeddingService._client()
        size = EmbeddingService.BATCH_SIZE
        batches = [texts[i:i + size] for i in range(0, len(texts), size)]

        def embed(batch):
            response = client.embeddings.create(model=deployment, input=batch)
            return [item.embedding for item in response.data]

        vectors = []
        with ThreadPoolExecutor(max_workers=EmbeddingService.WORKERS) as pool:
            # map() returns results in the same order as the batches.
            for result in pool.map(embed, batches):
                vectors.extend(result)
                print(f"Embedded {len(vectors)}/{len(texts)} passages", flush=True)

        return np.array(vectors, dtype="float32")

    @staticmethod
    def create_embeddings(chunks):
        chunks = list(chunks)
        os.makedirs(EmbeddingService.CACHE_DIR, exist_ok=True)

        # Same passages and same model give the same vectors, so reuse them.
        key = hashlib.sha256(
            "\0".join([EmbeddingService._deployment(), *chunks]).encode("utf-8", "replace")
        ).hexdigest()
        path = os.path.join(EmbeddingService.CACHE_DIR, f"{key}.npy")

        if os.path.exists(path):
            print("Embeddings loaded from cache", flush=True)
            return np.load(path)

        vectors = EmbeddingService._encode(chunks)
        np.save(path, vectors)
        return vectors

    @staticmethod
    def create_query_embedding(query):
        return EmbeddingService._encode([query])