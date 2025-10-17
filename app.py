import os
from flask import Flask, render_template, request, redirect, url_for, send_file, flash

# Import the modified generation functions
# NOTE: Ensure generator.py is in the same directory and contains run_generation/get_summary_data
from generator import run_generation, get_summary_data

# --- Flask Setup ---
app = Flask(__name__)
# Set a strong secret key for session management (required for flash messages)
app.secret_key = 'your_strong_and_unique_secret_key_here' 
app.config['OUTPUT_DIR'] = os.path.join(os.getcwd(), "GENERATED_PACKAGES")

# Global list of projects for the new entry page (index.html)
PROJECTS = [
    {'name': 'Allen Media Group (AMD)', 'logo': 'AMD.png', 'route': '/home'}, # Clickable link to generator
    {'name': 'Aha', 'logo': 'Aha.png', 'route': '#'},
    {'name': 'Gray Media', 'logo': 'Gray Media.png', 'route': '#'},
    {'name': 'TVNZ', 'logo': 'TVNZ.png', 'route': '#'},
    {'name': 'Telekom Malaysia', 'logo': 'Telekom Malaysia.png', 'route': '#'},
    {'name': 'Pilipinas LIVE', 'logo': 'Plive.png', 'route': '#'},
]

# Defined providers for the manual configuration form
AVAILABLE_PROVIDERS = {
    "others": ["localnow", "twc", "hbcugo"],
    "warnerbros": ["localnow"]
}

# --- ROUTES ---

@app.route('/', methods=['GET'])
def index():
    """Renders the main Project Hub selection page."""
    return render_template('index.html', projects=PROJECTS)


@app.route('/home', methods=['GET', 'POST'])
def generator_home():
    """Renders the mode selection page for the AMD generator."""
    if request.method == 'POST':
        mode = request.form.get('mode')
        if mode == 'default':
            return redirect(url_for('generate', mode='default'))
        elif mode == 'manual':
            return redirect(url_for('manual_config'))
        else:
            flash("Invalid mode selected.", 'danger')
            return redirect(url_for('generator_home')) 
    
    return render_template('home.html')

@app.route('/manual_config', methods=['GET', 'POST'])
def manual_config():
    """Renders the configuration page for manual mode."""
    # Note: The form POSTs directly to the 'generate' route
    return render_template('manual_config.html', providers=AVAILABLE_PROVIDERS)

@app.route('/generate', methods=['GET', 'POST'])
def generate():
    """Handles the configuration parsing, runs the generation script, and shows results."""
    zip_path = None
    
    if request.method == 'GET':
        # Default Mode Logic (called via GET redirect from generator_home)
        mode = request.args.get('mode')
        if mode == 'default':
            try:
                zip_path, message = run_generation('default')
            except FileNotFoundError as e:
                flash(f"Generation failed due to missing source files: {e}", 'danger')
                return redirect(url_for('generator_home'))
        else:
            flash("Generation mode not specified.", 'danger')
            return redirect(url_for('generator_home'))
    
    elif request.method == 'POST':
        # Manual Mode Logic (called via POST from manual_config.html)
        mode = request.form.get('mode')
        if mode == 'manual':
            manual_configs = {}
            
            # Reconstruct the manual config dictionary from form data
            for provider, products in AVAILABLE_PROVIDERS.items():
                manual_configs[provider] = {}
                for product in products:
                    product_config = {}
                    movie_count = request.form.get(f'{provider}_{product}_full_movie', '0')
                    episode_count = request.form.get(f'{provider}_{product}_full_episode', '0')
                    short_count = request.form.get(f'{provider}_{product}_short_video', '0')
                    
                    product_config['full_movie'] = movie_count
                    product_config['full_episode'] = episode_count
                    
                    if provider == "others" and product == "twc":
                        product_config['short_video'] = short_count
                    
                    manual_configs[provider][product] = product_config
            
            # Filter the configs to only include providers/products with counts > 0
            filtered_manual_configs = {}
            for provider, products in manual_configs.items():
                active_products = {}
                for product, counts in products.items():
                    # Check if any count for this product is greater than 0
                    if any(int(c) > 0 for c in counts.values()): 
                        active_products[product] = counts
                
                if active_products:
                    filtered_manual_configs[provider] = active_products
            
            if not filtered_manual_configs:
                flash("Please enter at least one content count in Manual Mode.", 'warning')
                return redirect(url_for('manual_config'))
            
            try:
                zip_path, message = run_generation('manual', filtered_manual_configs)
            except FileNotFoundError as e:
                flash(f"Generation failed due to missing source files: {e}", 'danger')
                return redirect(url_for('generator_home'))

    if not zip_path:
        # This catches the custom 'No files were generated' message from run_generation
        flash(f"Error during generation: {message}", 'danger') 
        return redirect(url_for('generator_home'))

    # If generation was successful, get summary data and show results
    content_summary, file_summary = get_summary_data()
    
    return render_template(
        'results.html', 
        zip_filename=os.path.basename(zip_path),
        content_summary=content_summary,
        file_summary=file_summary
    )

@app.route('/download/<path:filename>', methods=['GET'])
def download(filename):
    """Handles the ZIP file download."""
    # The ZIP file is created in the main working directory (project root)
    full_path = os.path.join(os.getcwd(), filename) 
    
    if os.path.exists(full_path):
        return send_file(full_path, as_attachment=True)
    else:
        flash("The generated package file was not found. It may have expired.", 'danger')
        return redirect(url_for('generator_home'))

if __name__ == '__main__':
    # Running locally in debug mode (development environment only)
    app.run(debug=True)