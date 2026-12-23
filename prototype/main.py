"""Start the OEE dashboard: python main.py"""

import uvicorn

from oee.api import create_app
from oee.data import connect

if __name__ == "__main__":
    print("OEE dashboard: http://localhost:8000")
    uvicorn.run(create_app(connect()), host="127.0.0.1", port=8000, log_level="warning")
