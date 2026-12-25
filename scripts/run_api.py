import logging

import uvicorn
from app.config import Settings

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    settings = Settings.from_environment()
    uvicorn.run("app.main:app", host="127.0.0.1", port=settings.api_port, workers=1)
