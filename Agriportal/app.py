from Agriportal import create_app
import os
from flask import render_template

app = create_app()

@app.route('/')
def index():
    return render_template('index.html')

if __name__ == '__main__':
    # Ensure the static/images directory exists
    if not os.path.exists('Agriportal/static/images'):
        os.makedirs('Agriportal/static/images')
    app.run(debug=True)
