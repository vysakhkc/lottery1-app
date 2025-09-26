import time
import os
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)

# --- Deployment Configuration (Updated for Hosting) ---
# Use environment variables for security, with local fallbacks
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'your_strong_secret_key')
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '1234')
# ----------------------------------------------------

# Sample data for fallback
SAMPLE_RESULTS = {
    'lottery_name': 'Love You Lottery',
    'date': '24/09/2025',
    'prize_1': [],
    'prize_2': [],
    'prize_3': [],
    'prize_4': [],
    'prize_5': [],
    'prize_6': [],
    'prize_7': [],
    'prize_8': [],
    'prize_9': []
}

results_data = {}

def scrape_results():
    """Scrapes the Kerala Lottery results, extracting place names for top prizes."""
    # Use a generic result page URL
    url = "https://govdotin.com/keralalottery/"
    headers = {'User-Agent': 'Mozilla/5.0'}

    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        results_container = soup.find('div', class_='result-container')
        if not results_container:
            return None

        scraped = {}
        # NOTE: Lottery name is hardcoded to "Love You" in index.html, 
        # but we scrape it here to keep the data structure consistent for manual updates.
        scraped['lottery_name'] = results_container.find('h1', class_='lottery-name').get_text(strip=True)
        scraped['date'] = results_container.find('p', class_='result-date').get_text(strip=True).replace('Date: ', '')

        for i in range(1, 10):
            prize_section = results_container.find('div', class_=f'prize-section prize-{i}')
            if prize_section:
                prize_numbers_list = prize_section.find('ul', class_='prize-numbers')
                if prize_numbers_list:
                    numbers = [li.get_text(strip=True) for li in prize_numbers_list.find_all('li')]

                    # Extract place name for first, second, and third prizes
                    if i <= 3:
                        # Assuming the website has a specific <p class="place"> element near the number
                        places = [p.get_text(strip=True) for p in prize_section.find_all('p', class_='place')]
                        if len(places) == len(numbers):
                            # Store numbers and places as tuples: [('DC389960', 'THRISSUR')]
                            scraped[f'prize_{i}'] = list(zip(numbers, places))
                        else:
                            # Fallback to just numbers if places cannot be extracted
                            scraped[f'prize_{i}'] = numbers
                    else:
                        # For other prizes, just store the numbers
                        scraped[f'prize_{i}'] = numbers
                else:
                    scraped[f'prize_{i}'] = []
            else:
                scraped[f'prize_{i}'] = []

        return scraped
    except Exception as e:
        print(f"Scraping error: {e}")
        return None

def update_results():
    """Scrapes results and falls back to manual data if scraping fails."""
    global results_data
    scraped = scrape_results()
    if scraped:
        results_data = scraped
    elif not results_data:
        results_data = SAMPLE_RESULTS

# Initial data load
update_results()

@app.route('/')
def index():
    return render_template('index.html', results=results_data)

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if 'logged_in' in session and session['logged_in']:
        return render_template('admin.html', results=results_data)
    else:
        if request.method == 'GET':
            return render_template('admin.html', login=True)
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
                session['logged_in'] = True
                return redirect(url_for('admin'))
            else:
                return render_template('admin.html', login=True, error='Invalid credentials')

@app.route('/update_prize', methods=['POST'])
def update_prize():
    if 'logged_in' not in session or not session['logged_in']:
        return 'Unauthorized', 401

    prize_index = request.form.get('prize_index')
    numbers_string = request.form.get('prize_numbers', '')

    numbers_list = [num.strip() for num in numbers_string.split() if num.strip()]

    # NOTE: Manual updates only support numbers (list of strings), 
    # not the (number, place) tuple structure of scraped data.
    try:
        prize_index_int = int(prize_index)
        # Apply 4-digit filtering for prize 4 and above for data consistency
        if prize_index_int >= 4:
            numbers_list = [num for num in numbers_list if len(num) == 4 and num.isdigit()]
    except (ValueError, TypeError):
        return 'Invalid prize index', 400

    unique_numbers = list(dict.fromkeys(numbers_list))

    global results_data
    results_data[f'prize_{prize_index}'] = unique_numbers

    return 'Updated', 200

@app.route('/update_metadata', methods=['POST'])
def update_metadata():
    if 'logged_in' not in session or not session['logged_in']:
        return 'Unauthorized', 401

    lottery_name = request.form.get('lotteryName')
    lottery_date = request.form.get('lotteryDate')

    global results_data
    if lottery_name:
        results_data['lottery_name'] = lottery_name
    if lottery_date:
        results_data['date'] = lottery_date

    return 'Updated', 200

@app.route('/trigger_scrape', methods=['POST'])
def trigger_scrape():
    if 'logged_in' not in session or not session['logged_in']:
        return 'Unauthorized', 401

    update_results()

    return 'Scraped', 200

if __name__ == '__main__':
    # Use 0.0.0.0 for Termux/Network access
    app.run(host='0.0.0.0', port=5000)


