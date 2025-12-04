import os
import uvicorn

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "chat.settings")

    port = int(os.environ.get("PORT", 8000))

    uvicorn.run(
        "chat.asgi:application",
        host="0.0.0.0",
        port=port,
        lifespan="off",
    )
