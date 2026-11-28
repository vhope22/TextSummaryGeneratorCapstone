"""Local development entry point. Do not use Flask's dev server in production."""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=False)
