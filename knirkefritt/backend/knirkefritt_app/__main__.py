import logging
import os

import uvicorn


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper(),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run("knirkefritt_app.main:app", host="0.0.0.0",
                port=int(os.environ.get("PORT", "8099")), proxy_headers=True)


if __name__ == "__main__":
    main()
