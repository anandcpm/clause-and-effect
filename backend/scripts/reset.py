"""Wipe all runtime data (documents, vectors, chats, metrics, uploads) without re-seeding."""
from app.deps import get_container
from app.seeding import wipe_runtime_data

if __name__ == "__main__":
    c = get_container()
    wipe_runtime_data(c)
    print(f"Runtime data cleared in {c.settings.data_dir}")
