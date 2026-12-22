import os

from . import create_app

app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.environ.get("ROADGUARD_HOST", "127.0.0.1"),
        port=int(os.environ.get("ROADGUARD_PORT", "5000")),
        debug=app.config["DEBUG"],
    )
