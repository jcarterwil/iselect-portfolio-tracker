#!/usr/bin/env python3
"""
iSelect Portfolio Tracker
Created by Wilson - Your AI Employee
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
import sqlite3
import os
import requests
from datetime import datetime
import json

app = Flask(__name__)

# Configuration
DATABASE = 'portfolio.db'
BRAVE_API_KEY = os.getenv('BRAVE_API_KEY', '')

def init_db():
    """Initialize the database with portfolio companies table"""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            website TEXT,
            sector TEXT,
            stage TEXT,
            investment_date DATE,
            investment_amount DECIMAL,
            current_valuation DECIMAL,
            ceo TEXT,
            employee_count INTEGER,
            revenue_run_rate DECIMAL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS news (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER,
            title TEXT,
            url TEXT,
            summary TEXT,
            published_date DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (company_id) REFERENCES companies (id)
        )
    ''')
    
    conn.commit()
    conn.close()

def get_company_news(company_name):
    """Fetch news for a company using Brave Search API"""
    if not BRAVE_API_KEY:
        return []
    
    try:
        url = "https://api.search.brave.com/res/v1/web/search"
        headers = {"X-Subscription-Token": BRAVE_API_KEY}
        params = {
            "q": f'"{company_name}" funding OR acquisition OR revenue OR growth',
            "count": 5,
            "freshness": "pm"  # past month
        }
        
        response = requests.get(url, headers=headers, params=params)
        if response.status_code == 200:
            data = response.json()
            return data.get('web', {}).get('results', [])
    except Exception as e:
        print(f"News fetch error: {e}")
    
    return []

@app.route('/')
def dashboard():
    """Main dashboard showing portfolio overview"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT *, 
               (current_valuation - investment_amount) as unrealized_gain
        FROM companies 
        ORDER BY investment_date DESC
    ''')
    
    companies = cursor.fetchall()
    conn.close()
    
    # Calculate portfolio metrics
    total_invested = sum(c['investment_amount'] or 0 for c in companies)
    total_valuation = sum(c['current_valuation'] or 0 for c in companies)
    total_gain = total_valuation - total_invested
    
    metrics = {
        'total_companies': len(companies),
        'total_invested': total_invested,
        'total_valuation': total_valuation,
        'total_gain': total_gain,
        'roi_percentage': (total_gain / total_invested * 100) if total_invested > 0 else 0
    }
    
    return render_template('dashboard.html', companies=companies, metrics=metrics)

@app.route('/company/<int:company_id>')
def company_detail(company_id):
    """Detailed view of a specific company"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM companies WHERE id = ?', (company_id,))
    company = cursor.fetchone()
    
    cursor.execute('SELECT * FROM news WHERE company_id = ? ORDER BY published_date DESC', (company_id,))
    news = cursor.fetchall()
    
    conn.close()
    
    if not company:
        return "Company not found", 404
    
    return render_template('company.html', company=company, news=news)

@app.route('/add_company', methods=['GET', 'POST'])
def add_company():
    """Add a new portfolio company"""
    if request.method == 'POST':
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO companies (name, description, website, sector, stage, 
                                 investment_date, investment_amount, current_valuation, 
                                 ceo, employee_count, revenue_run_rate, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            request.form['name'],
            request.form['description'],
            request.form['website'],
            request.form['sector'],
            request.form['stage'],
            request.form['investment_date'],
            float(request.form['investment_amount']) if request.form['investment_amount'] else None,
            float(request.form['current_valuation']) if request.form['current_valuation'] else None,
            request.form['ceo'],
            int(request.form['employee_count']) if request.form['employee_count'] else None,
            float(request.form['revenue_run_rate']) if request.form['revenue_run_rate'] else None,
            request.form['notes']
        ))
        
        conn.commit()
        conn.close()
        
        return redirect(url_for('dashboard'))
    
    return render_template('add_company.html')

@app.route('/api/refresh_news/<int:company_id>', methods=['POST'])
def refresh_news(company_id):
    """Refresh news for a specific company"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute('SELECT name FROM companies WHERE id = ?', (company_id,))
    company = cursor.fetchone()
    
    if not company:
        return jsonify({'error': 'Company not found'}), 404
    
    # Fetch fresh news
    news_items = get_company_news(company['name'])
    
    # Store in database
    for item in news_items:
        cursor.execute('''
            INSERT OR IGNORE INTO news (company_id, title, url, summary, published_date)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            company_id,
            item.get('title', ''),
            item.get('url', ''),
            item.get('description', ''),
            datetime.now().date()
        ))
    
    conn.commit()
    conn.close()
    
    return jsonify({'status': 'success', 'count': len(news_items)})

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)