from flask import Flask, request, redirect, url_for, session, render_template_string, send_file, jsonify
import mysql.connector
from datetime import datetime, timedelta, date
import hashlib
import io
import csv
import sys
import traceback
import json
import random
import math
from decimal import Decimal

# ------------------ Flask App ---------------------
app = Flask(__name__)
app.secret_key = "my_secret_key_123"  # Session key

# ------------------ MySQL Config ------------------
DB_CONFIG = {
    "host": "localhost",
    "user": "root",         # <-- Replace with your MySQL username
    "password": "Admin@123",# <-- Replace with your MySQL password
    "database": "finance_tracker"
}

def test_database_connection():
    """Test database connection and print detailed info"""
    try:
        print("Testing database connection...")
        print(f"Host: {DB_CONFIG['host']}")
        print(f"User: {DB_CONFIG['user']}")
        print(f"Database: {DB_CONFIG['database']}")
        
        # First try to connect without specifying database
        conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"]
        )
        print("✓ Connected to MySQL server")
        
        cursor = conn.cursor()
        
        # Create database if it doesn't exist
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
        print(f"✓ Database '{DB_CONFIG['database']}' is ready")
        
        cursor.execute(f"USE {DB_CONFIG['database']}")
        
        # Create all tables
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(100),
                password VARCHAR(255) NOT NULL,
                phone VARCHAR(20),
                currency VARCHAR(10) DEFAULT 'INR',
                timezone VARCHAR(50) DEFAULT 'UTC',
                avatar_url VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                type ENUM('income', 'expense', 'transfer') NOT NULL,
                amount DECIMAL(15, 2) NOT NULL,
                category VARCHAR(100) NOT NULL,
                subcategory VARCHAR(100),
                description TEXT,
                tags VARCHAR(255),
                receipt_url VARCHAR(255),
                date DATE NOT NULL,
                location VARCHAR(255),
                account_name VARCHAR(100),
                is_recurring BOOLEAN DEFAULT FALSE,
                parent_transaction_id INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (parent_transaction_id) REFERENCES transactions(id) ON DELETE SET NULL
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                category VARCHAR(100) NOT NULL,
                amount DECIMAL(15, 2) NOT NULL,
                spent DECIMAL(15, 2) DEFAULT 0,
                period ENUM('weekly', 'monthly', 'yearly') DEFAULT 'monthly',
                start_date DATE NOT NULL,
                end_date DATE,
                alert_threshold DECIMAL(5, 2) DEFAULT 80,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS goals (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                name VARCHAR(200) NOT NULL,
                description TEXT,
                target_amount DECIMAL(15, 2) NOT NULL,
                current_amount DECIMAL(15, 2) DEFAULT 0,
                target_date DATE NOT NULL,
                priority ENUM('low', 'medium', 'high') DEFAULT 'medium',
                category VARCHAR(100),
                is_completed BOOLEAN DEFAULT FALSE,
                completion_date DATE,
                auto_contribute BOOLEAN DEFAULT FALSE,
                contribution_amount DECIMAL(15, 2),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS investments (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                name VARCHAR(200) NOT NULL,
                type ENUM('stocks', 'bonds', 'mutual_funds', 'real_estate', 'crypto', 'other') NOT NULL,
                symbol VARCHAR(50),
                quantity DECIMAL(15, 4),
                buy_price DECIMAL(15, 2),
                current_price DECIMAL(15, 2),
                buy_date DATE NOT NULL,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bills (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                name VARCHAR(200) NOT NULL,
                amount DECIMAL(15, 2) NOT NULL,
                due_date DATE NOT NULL,
                frequency ENUM('once', 'weekly', 'bi-weekly', 'monthly', 'quarterly', 'yearly') NOT NULL,
                category VARCHAR(100),
                is_paid BOOLEAN DEFAULT FALSE,
                paid_date DATE,
                auto_pay BOOLEAN DEFAULT FALSE,
                reminder_days INT DEFAULT 3,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                name VARCHAR(100) NOT NULL,
                type ENUM('checking', 'savings', 'credit_card', 'investment', 'loan', 'other') NOT NULL,
                balance DECIMAL(15, 2) DEFAULT 0,
                currency VARCHAR(10) DEFAULT 'INR',
                bank_name VARCHAR(100),
                account_number VARCHAR(100),
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                type ENUM('budget_alert', 'goal_reminder', 'bill_due', 'investment_alert', 'system') NOT NULL,
                title VARCHAR(200) NOT NULL,
                message TEXT NOT NULL,
                is_read BOOLEAN DEFAULT FALSE,
                priority ENUM('low', 'medium', 'high') DEFAULT 'medium',
                action_url VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        cursor.close()
        conn.close()
        
        print("✓ Database setup complete!")
        return True
        
    except mysql.connector.Error as err:
        print(f"✗ Database Error: {err}")
        print(f"Error Code: {err.errno}")
        print(f"SQLSTATE: {err.sqlstate}")
        return False
    except Exception as e:
        print(f"✗ Unexpected Error: {e}")
        traceback.print_exc()
        return False

def connect_db():
    """Connect to database with error handling"""
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as err:
        print(f"Database connection error: {err}")
        return None

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# ------------------ Advanced HTML Template ---------------------
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Advanced Personal Finance Tracker</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {
            --primary-color: #667eea;
            --secondary-color: #764ba2;
            --success-color: #28a745;
            --danger-color: #dc3545;
            --warning-color: #ffc107;
            --info-color: #17a2b8;
            --light-bg: #f8f9fa;
            --dark-bg: #2d3748;
            --light-text: #333;
            --dark-text: #f7fafc;
            --card-bg: rgba(255, 255, 255, 0.95);
            --shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
            --border-radius: 15px;
        }

        * { 
            margin: 0; 
            padding: 0; 
            box-sizing: border-box; 
        }

        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, var(--primary-color) 0%, var(--secondary-color) 100%);
            color: var(--light-text);
            min-height: 100vh;
            position: relative;
            overflow-x: hidden;
        }

        body.dark-mode {
            background: linear-gradient(135deg, #1a202c 0%, #2d3748 100%);
            color: var(--dark-text);
        }

        body.dark-mode .container,
        body.dark-mode .card,
        body.dark-mode .navbar {
            background: rgba(45, 55, 72, 0.95);
            color: var(--dark-text);
        }

        body.dark-mode input,
        body.dark-mode select,
        body.dark-mode textarea {
            background: rgba(26, 32, 44, 0.8);
            color: var(--dark-text);
            border-color: #4a5568;
        }

        body.dark-mode table {
            background: rgba(45, 55, 72, 0.95);
            color: var(--dark-text);
        }

        body.dark-mode th {
            background: linear-gradient(135deg, #4a5568 0%, #2d3748 100%);
        }

        body.dark-mode tr:hover {
            background: rgba(74, 85, 104, 0.3);
        }

        /* Animated background */
        body::before {
            content: "";
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100"><rect fill="rgba(255,255,255,0.03)" width="50" height="50"/><rect fill="rgba(255,255,255,0.03)" x="50" y="50" width="50" height="50"/></svg>');
            z-index: -1;
        }

        /* Navigation Bar */
        .navbar {
            background: var(--card-bg);
            backdrop-filter: blur(10px);
            padding: 15px 30px;
            box-shadow: var(--shadow);
            display: flex;
            justify-content: space-between;
            align-items: center;
            position: sticky;
            top: 0;
            z-index: 1000;
            transition: all 0.3s ease;
        }

        .navbar-brand {
            font-size: 24px;
            font-weight: 700;
            color: var(--primary-color);
            text-decoration: none;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .navbar-menu {
            display: flex;
            gap: 20px;
            align-items: center;
        }

        .navbar-item {
            color: var(--light-text);
            text-decoration: none;
            padding: 8px 15px;
            border-radius: 8px;
            transition: all 0.3s ease;
            position: relative;
        }

        .navbar-item:hover {
            background: rgba(102, 126, 234, 0.1);
            color: var(--primary-color);
        }

        .navbar-item.active {
            background: var(--primary-color);
            color: white;
        }

        .notification-badge {
            position: absolute;
            top: -5px;
            right: -5px;
            background: var(--danger-color);
            color: white;
            border-radius: 50%;
            width: 18px;
            height: 18px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 11px;
            font-weight: bold;
        }

        /* Dark Mode Toggle */
        .theme-toggle {
            background: rgba(255, 255, 255, 0.2);
            border: none;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            transition: all 0.3s ease;
        }

        .theme-toggle:hover {
            background: rgba(255, 255, 255, 0.3);
            transform: scale(1.1);
        }

        /* Main Container */
        .main-container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }

        /* Container */
        .container {
            background: var(--card-bg);
            backdrop-filter: blur(10px);
            border-radius: var(--border-radius);
            box-shadow: var(--shadow);
            padding: 30px;
            margin: 20px 0;
            animation: fadeInUp 0.6s ease-out;
            transition: all 0.3s ease;
        }

        .container:hover {
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(0, 0, 0, 0.15);
        }

        @keyframes fadeInUp {
            from {
                opacity: 0;
                transform: translateY(30px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        /* Typography */
        h1 {
            color: var(--primary-color);
            margin-bottom: 10px;
            font-size: 32px;
            font-weight: 700;
        }

        h2 {
            color: #333;
            margin-bottom: 25px;
            font-size: 24px;
        }

        h3 {
            color: var(--primary-color);
            margin-bottom: 15px;
            font-size: 20px;
        }

        /* Grid Layout */
        .grid {
            display: grid;
            gap: 20px;
        }

        .grid-2 {
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        }

        .grid-3 {
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
        }

        .grid-4 {
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        }

        /* Cards */
        .card {
            background: var(--card-bg);
            backdrop-filter: blur(10px);
            border-radius: var(--border-radius);
            padding: 25px;
            box-shadow: var(--shadow);
            transition: all 0.3s ease;
            animation: fadeInUp 0.6s ease-out;
        }

        .card:hover {
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(0, 0, 0, 0.15);
        }

        .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }

        .card-title {
            font-size: 18px;
            font-weight: 600;
            color: var(--primary-color);
        }

        .card-icon {
            font-size: 24px;
            color: var(--primary-color);
        }

        .card-value {
            font-size: 32px;
            font-weight: 700;
            color: #333;
            margin: 10px 0;
        }

        .card-change {
            font-size: 14px;
            display: flex;
            align-items: center;
            gap: 5px;
        }

        .positive {
            color: var(--success-color);
        }

        .negative {
            color: var(--danger-color);
        }

        /* Metric Cards */
        .metric-card {
            background: linear-gradient(135deg, var(--primary-color) 0%, var(--secondary-color) 100%);
            color: white;
            padding: 25px;
            border-radius: var(--border-radius);
            text-align: center;
        }

        .metric-value {
            font-size: 36px;
            font-weight: 700;
            margin: 10px 0;
        }

        .metric-label {
            font-size: 14px;
            opacity: 0.9;
        }

        /* Forms */
        .form-group {
            margin-bottom: 20px;
            text-align: left;
        }

        .form-group label {
            display: block;
            margin-bottom: 8px;
            font-weight: 500;
            color: #555;
        }

        .form-control {
            width: 100%;
            padding: 12px 15px;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            font-size: 16px;
            transition: all 0.3s ease;
            background: rgba(255, 255, 255, 0.9);
        }

        .form-control:focus {
            border-color: var(--primary-color);
            outline: none;
            box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
        }

        .input-group {
            position: relative;
            margin-bottom: 20px;
        }

        .input-group i {
            position: absolute;
            left: 15px;
            top: 50%;
            transform: translateY(-50%);
            color: var(--primary-color);
            z-index: 1;
        }

        .input-group .form-control {
            padding-left: 45px;
        }

        /* Buttons */
        .btn {
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s ease;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            gap: 8px;
        }

        .btn-primary {
            background: linear-gradient(135deg, var(--primary-color) 0%, var(--secondary-color) 100%);
            color: white;
        }

        .btn-success {
            background: var(--success-color);
            color: white;
        }

        .btn-danger {
            background: var(--danger-color);
            color: white;
        }

        .btn-warning {
            background: var(--warning-color);
            color: #333;
        }

        .btn-outline {
            background: transparent;
            border: 2px solid var(--primary-color);
            color: var(--primary-color);
        }

        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(0, 0, 0, 0.2);
        }

        .btn-sm {
            padding: 6px 12px;
            font-size: 14px;
        }

        /* Tables */
        .table-container {
            background: var(--card-bg);
            border-radius: var(--border-radius);
            padding: 20px;
            margin: 20px 0;
            box-shadow: var(--shadow);
            overflow-x: auto;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }

        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }

        th {
            background: linear-gradient(135deg, var(--primary-color) 0%, var(--secondary-color) 100%);
            color: white;
            font-weight: 600;
        }

        tr:hover {
            background: rgba(102, 126, 234, 0.05);
        }

        /* Progress Bars */
        .progress {
            width: 100%;
            height: 8px;
            background: #e0e0e0;
            border-radius: 4px;
            overflow: hidden;
            margin: 10px 0;
        }

        .progress-bar {
            height: 100%;
            background: var(--primary-color);
            transition: width 0.5s ease;
        }

        .progress-bar.success {
            background: var(--success-color);
        }

        .progress-bar.warning {
            background: var(--warning-color);
        }

        .progress-bar.danger {
            background: var(--danger-color);
        }

        /* Charts */
        .chart-container {
            position: relative;
            height: 300px;
            margin: 20px 0;
        }

        .chart-large {
            height: 400px;
        }

        /* Alerts */
        .alert {
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 20px;
            border-left: 4px solid;
        }

        .alert-success {
            background: #d4edda;
            color: #155724;
            border-color: var(--success-color);
        }

        .alert-danger {
            background: #f8d7da;
            color: #721c24;
            border-color: var(--danger-color);
        }

        .alert-warning {
            background: #fff3cd;
            color: #856404;
            border-color: var(--warning-color);
        }

        .alert-info {
            background: #d1ecf1;
            color: #0c5460;
            border-color: var(--info-color);
        }

        /* Insight Cards */
        .insight-card {
            border-left: 4px solid var(--info-color);
            background: rgba(23, 162, 184, 0.1);
            padding: 15px;
            margin: 10px 0;
            border-radius: 0 8px 8px 0;
        }

        /* Floating Action Button */
        .fab {
            position: fixed;
            bottom: 30px;
            right: 30px;
            width: 60px;
            height: 60px;
            background: var(--primary-color);
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 24px;
            cursor: pointer;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
            transition: all 0.3s ease;
            z-index: 1000;
        }

        .fab:hover {
            transform: scale(1.1);
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.4);
        }

        /* Responsive */
        @media (max-width: 768px) {
            .navbar-menu {
                flex-direction: column;
                gap: 10px;
            }
            
            .grid-2, .grid-3, .grid-4 {
                grid-template-columns: 1fr;
            }
            
            .container {
                padding: 20px;
                margin: 10px 0;
            }
        }
    </style>
</head>
<body>
    <!-- Navigation Bar -->
    <nav class="navbar">
        <a href="/dashboard" class="navbar-brand">
            <i class="fas fa-chart-line"></i>
            Advanced Finance Tracker
        </a>
        <div class="navbar-menu">
            <a href="/dashboard" class="navbar-item {% if page == 'dashboard' %}active{% endif %}">
                <i class="fas fa-home"></i> Dashboard
            </a>
            <a href="/transactions" class="navbar-item {% if page == 'transactions' %}active{% endif %}">
                <i class="fas fa-exchange-alt"></i> Transactions
            </a>
            <a href="/investments" class="navbar-item {% if page == 'investments' %}active{% endif %}">
                <i class="fas fa-chart-pie"></i> Investments
            </a>
            <a href="/bills" class="navbar-item {% if page == 'bills' %}active{% endif %}">
                <i class="fas fa-file-invoice"></i> Bills
            </a>
            <a href="/goals" class="navbar-item {% if page == 'goals' %}active{% endif %}">
                <i class="fas fa-bullseye"></i> Goals
            </a>
            <div class="navbar-item" style="position: relative;">
                <i class="fas fa-bell"></i>
                <span class="notification-badge">3</span>
            </div>
            <button class="theme-toggle" id="themeToggle">
                <i class="fas fa-moon" id="themeIcon"></i>
            </button>
            <a href="/logout" class="navbar-item">
                <i class="fas fa-sign-out-alt"></i>
            </a>
        </div>
    </nav>

    <!-- Main Content -->
    <div class="main-container">
        {% if page == 'login' %}
            <div class="container" style="max-width: 450px; margin: 50px auto;">
                <h1><i class="fas fa-chart-line"></i> Advanced Finance Tracker</h1>
                <h2><i class="fas fa-sign-in-alt"></i> Login</h2>
                {% if error %}
                <div class="alert alert-danger">{{ error }}</div>
                {% endif %}
                {% if message %}
                <div class="alert alert-success">{{ message }}</div>
                {% endif %}
                <form method="POST" action="/">
                    <div class="input-group">
                        <i class="fas fa-user"></i>
                        <input type="text" name="username" class="form-control" placeholder="Username" required>
                    </div>
                    <div class="input-group">
                        <i class="fas fa-lock"></i>
                        <input type="password" name="password" class="form-control" placeholder="Password" required>
                    </div>
                    <button type="submit" class="btn btn-primary" style="width: 100%;">
                        <i class="fas fa-sign-in-alt"></i> Login
                    </button>
                </form>
                <p style="margin-top: 20px;">Don't have an account? <a href="/register"><i class="fas fa-user-plus"></i> Register</a></p>
            </div>

        {% elif page == 'register' %}
            <div class="container" style="max-width: 500px; margin: 50px auto;">
                <h1><i class="fas fa-chart-line"></i> Advanced Finance Tracker</h1>
                <h2><i class="fas fa-user-plus"></i> Register</h2>
                {% if error %}
                <div class="alert alert-danger">{{ error }}</div>
                {% endif %}
                <form method="POST" action="/register">
                    <div class="input-group">
                        <i class="fas fa-user"></i>
                        <input type="text" name="username" class="form-control" placeholder="Username" required>
                    </div>
                    <div class="input-group">
                        <i class="fas fa-envelope"></i>
                        <input type="email" name="email" class="form-control" placeholder="Email">
                    </div>
                    <div class="input-group">
                        <i class="fas fa-lock"></i>
                        <input type="password" name="password" class="form-control" placeholder="Password" required>
                    </div>
                    <div class="input-group">
                        <i class="fas fa-lock"></i>
                        <input type="password" name="confirm_password" class="form-control" placeholder="Confirm Password" required>
                    </div>
                    <button type="submit" class="btn btn-primary" style="width: 100%;">
                        <i class="fas fa-user-plus"></i> Register
                    </button>
                </form>
                <p style="margin-top: 20px;"><a href="/"><i class="fas fa-arrow-left"></i> Back to Login</a></p>
            </div>

        {% elif page == 'dashboard' %}
            <h1 style="color: white; margin-bottom: 30px;">Welcome back, {{ username }}! <i class="fas fa-smile"></i></h1>
            
            <!-- Financial Overview -->
            <div class="grid grid-4">
                <div class="metric-card">
                    <div class="metric-label">Net Worth</div>
                    <div class="metric-value">₹{{ net_worth }}</div>
                    <div class="card-change positive">
                        <i class="fas fa-arrow-up"></i> {{ net_worth_change }}%
                    </div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Total Assets</div>
                        <div class="card-icon"><i class="fas fa-wallet"></i></div>
                    </div>
                    <div class="card-value">₹{{ total_assets }}</div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Total Liabilities</div>
                        <div class="card-icon"><i class="fas fa-credit-card"></i></div>
                    </div>
                    <div class="card-value">₹{{ total_liabilities }}</div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Savings Rate</div>
                        <div class="card-icon"><i class="fas fa-piggy-bank"></i></div>
                    </div>
                    <div class="card-value">{{ savings_rate }}%</div>
                    <div class="card-change {% if savings_rate >= 20 %}positive{% else %}negative{% endif %}">
                        <i class="fas fa-{% if savings_rate >= 20 %}check{% else %}exclamation{% endif %}"></i>
                        {% if savings_rate >= 20 %}Excellent{% else %}Needs Improvement{% endif %}
                    </div>
                </div>
            </div>

            <!-- AI Insights -->
            <div class="container">
                <h3><i class="fas fa-brain"></i> AI Financial Insights</h3>
                <div class="insight-card">
                    <strong>Spending Pattern:</strong> {{ insights.spending_pattern }}
                </div>
                <div class="insight-card">
                    <strong>Savings Opportunity:</strong> {{ insights.savings_opportunity }}
                </div>
                <div class="insight-card">
                    <strong>Investment Recommendation:</strong> {{ insights.investment_recommendation }}
                </div>
                <div class="insight-card">
                    <strong>Risk Assessment:</strong> {{ insights.risk_assessment }}
                </div>
            </div>

            <!-- Quick Actions -->
            <div class="grid grid-4">
                <a href="/add" class="card" style="text-decoration: none; color: inherit;">
                    <div class="card-icon"><i class="fas fa-plus-circle"></i></div>
                    <div class="card-title">Add Transaction</div>
                </a>
                <a href="/bills" class="card" style="text-decoration: none; color: inherit;">
                    <div class="card-icon"><i class="fas fa-file-invoice"></i></div>
                    <div class="card-title">Pay Bills</div>
                    <div class="badge">{{ pending_bills }}</div>
                </a>
                <a href="/investments" class="card" style="text-decoration: none; color: inherit;">
                    <div class="card-icon"><i class="fas fa-chart-line"></i></div>
                    <div class="card-title">Investments</div>
                    <div class="card-change positive">{{ investment_return }}%</div>
                </a>
                <a href="/goals" class="card" style="text-decoration: none; color: inherit;">
                    <div class="card-icon"><i class="fas fa-bullseye"></i></div>
                    <div class="card-title">Goals</div>
                    <div class="progress">
                        <div class="progress-bar" style="width: {{ goals_progress }}%"></div>
                    </div>
                </a>
            </div>

            <!-- Charts -->
            <div class="grid grid-2">
                <div class="card">
                    <h3>Net Worth Trend</h3>
                    <div class="chart-container chart-large">
                        <canvas id="netWorthChart"></canvas>
                    </div>
                </div>
                <div class="card">
                    <h3>Expense Breakdown</h3>
                    <div class="chart-container chart-large">
                        <canvas id="expenseChart"></canvas>
                    </div>
                </div>
            </div>

            <!-- Recent Transactions -->
            <div class="card">
                <div class="card-header">
                    <h3>Recent Transactions</h3>
                    <a href="/transactions" class="btn btn-outline btn-sm">View All</a>
                </div>
                <div class="table-container">
                    <table>
                        <tr>
                            <th>Date</th>
                            <th>Description</th>
                            <th>Category</th>
                            <th>Amount</th>
                        </tr>
                        {% for t in recent_transactions %}
                        <tr>
                            <td>{{ t.date }}</td>
                            <td>{{ t.description }}</td>
                            <td>{{ t.category }}</td>
                            <td class="{% if t.type == 'income' %}positive{% else %}negative{% endif %}">
                                {% if t.type == 'income' %}+{% endif %}₹{{ t.amount }}
                            </td>
                        </tr>
                        {% endfor %}
                    </table>
                </div>
            </div>

        {% elif page == 'transactions' %}
            <div class="container">
                <h2><i class="fas fa-exchange-alt"></i> Advanced Transaction Management</h2>
                
                <!-- Filters -->
                <div class="card">
                    <h3>Filters & Search</h3>
                    <form method="GET" action="/transactions" class="grid grid-3">
                        <div class="form-group">
                            <input type="text" name="search" class="form-control" placeholder="Search transactions..." value="{{ search }}">
                        </div>
                        <div class="form-group">
                            <input type="date" name="start_date" class="form-control" value="{{ start_date }}">
                        </div>
                        <div class="form-group">
                            <input type="date" name="end_date" class="form-control" value="{{ end_date }}">
                        </div>
                        <div class="form-group">
                            <select name="type" class="form-control">
                                <option value="">All Types</option>
                                <option value="income" {% if type == 'income' %}selected{% endif %}>Income</option>
                                <option value="expense" {% if type == 'expense' %}selected{% endif %}>Expense</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <button type="submit" class="btn btn-primary">
                                <i class="fas fa-search"></i> Search
                            </button>
                        </div>
                        <div class="form-group">
                            <a href="/export" class="btn btn-success">
                                <i class="fas fa-download"></i> Export
                            </a>
                        </div>
                    </form>
                </div>

                <!-- Quick Add -->
                <div class="card">
                    <h3>Quick Add Transaction</h3>
                    <form method="POST" action="/add" class="grid grid-4">
                        <div class="input-group">
                            <i class="fas fa-exchange-alt"></i>
                            <select name="type" class="form-control" required>
                                <option value="expense">Expense</option>
                                <option value="income">Income</option>
                            </select>
                        </div>
                        <div class="input-group">
                            <i class="fas fa-rupee-sign"></i>
                            <input type="number" name="amount" class="form-control" placeholder="Amount" step="0.01" required>
                        </div>
                        <div class="input-group">
                            <i class="fas fa-tag"></i>
                            <input type="text" name="category" class="form-control" placeholder="Category" required>
                        </div>
                        <div class="input-group">
                            <i class="fas fa-info-circle"></i>
                            <input type="text" name="description" class="form-control" placeholder="Description">
                        </div>
                        <div class="input-group">
                            <i class="fas fa-calendar"></i>
                            <input type="date" name="date" class="form-control" required>
                        </div>
                        <div class="form-group">
                            <button type="submit" class="btn btn-primary">
                                <i class="fas fa-plus"></i> Add
                            </button>
                        </div>
                    </form>
                </div>

                <!-- Transactions Table -->
                <div class="table-container">
                    <table>
                        <tr>
                            <th>Date</th>
                            <th>Description</th>
                            <th>Category</th>
                            <th>Amount</th>
                            <th>Actions</th>
                        </tr>
                        {% for t in transactions %}
                        <tr>
                            <td>{{ t.date }}</td>
                            <td>{{ t.description }}</td>
                            <td>{{ t.category }}</td>
                            <td class="{% if t.type == 'income' %}positive{% else %}negative{% endif %}">
                                {% if t.type == 'income' %}+{% endif %}₹{{ t.amount }}
                            </td>
                            <td>
                                <a href="/edit/{{ t.id }}" class="btn btn-sm btn-warning">
                                    <i class="fas fa-edit"></i>
                                </a>
                                <a href="/delete/{{ t.id }}" class="btn btn-sm btn-danger">
                                    <i class="fas fa-trash"></i>
                                </a>
                            </td>
                        </tr>
                        {% endfor %}
                    </table>
                </div>
            </div>

        {% elif page == 'investments' %}
            <div class="container">
                <h2><i class="fas fa-chart-pie"></i> Investment Portfolio</h2>
                
                <!-- Portfolio Summary -->
                <div class="grid grid-4">
                    <div class="metric-card">
                        <div class="metric-label">Total Investment</div>
                        <div class="metric-value">₹{{ total_investment }}</div>
                    </div>
                    <div class="card">
                        <div class="card-title">Current Value</div>
                        <div class="card-value">₹{{ current_value }}</div>
                        <div class="card-change positive">{{ total_return }}%</div>
                    </div>
                    <div class="card">
                        <div class="card-title">Today's Gain/Loss</div>
                        <div class="card-value {% if daily_change >= 0 %}positive{% else %}negative{% endif %}">
                            {% if daily_change >= 0 %}+{% endif %}₹{{ daily_change }}
                        </div>
                    </div>
                    <div class="card">
                        <div class="card-title">Diversification Score</div>
                        <div class="card-value">{{ diversification_score }}/100</div>
                    </div>
                </div>

                <!-- Add Investment -->
                <div class="card">
                    <h3>Add Investment</h3>
                    <form method="POST" action="/add-investment" class="grid grid-3">
                        <div class="form-group">
                            <label>Investment Name</label>
                            <input type="text" name="name" class="form-control" placeholder="e.g., Apple Inc." required>
                        </div>
                        <div class="form-group">
                            <label>Type</label>
                            <select name="type" class="form-control" required>
                                <option value="stocks">Stocks</option>
                                <option value="bonds">Bonds</option>
                                <option value="mutual_funds">Mutual Funds</option>
                                <option value="real_estate">Real Estate</option>
                                <option value="crypto">Cryptocurrency</option>
                                <option value="other">Other</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Symbol</label>
                            <input type="text" name="symbol" class="form-control" placeholder="e.g., AAPL">
                        </div>
                        <div class="form-group">
                            <label>Quantity</label>
                            <input type="number" name="quantity" class="form-control" step="0.001" required>
                        </div>
                        <div class="form-group">
                            <label>Buy Price</label>
                            <input type="number" name="buy_price" class="form-control" step="0.01" required>
                        </div>
                        <div class="form-group">
                            <label>Buy Date</label>
                            <input type="date" name="buy_date" class="form-control" required>
                        </div>
                        <div class="form-group">
                            <button type="submit" class="btn btn-primary">
                                <i class="fas fa-plus"></i> Add Investment
                            </button>
                        </div>
                    </form>
                </div>

                <!-- Portfolio Chart -->
                <div class="card">
                    <h3>Portfolio Performance</h3>
                    <div class="chart-container chart-large">
                        <canvas id="portfolioChart"></canvas>
                    </div>
                </div>

                <!-- Investments Table -->
                <div class="table-container">
                    <table>
                        <tr>
                            <th>Name</th>
                            <th>Type</th>
                            <th>Quantity</th>
                            <th>Buy Price</th>
                            <th>Current Price</th>
                            <th>Value</th>
                            <th>Gain/Loss</th>
                            <th>Return %</th>
                            <th>Actions</th>
                        </tr>
                        {% for inv in investments %}
                        <tr>
                            <td>{{ inv.name }}</td>
                            <td>{{ inv.type }}</td>
                            <td>{{ inv.quantity }}</td>
                            <td>₹{{ inv.buy_price }}</td>
                            <td>₹{{ inv.current_price }}</td>
                            <td>₹{{ inv.current_value }}</td>
                            <td class="{% if inv.gain_loss >= 0 %}positive{% else %}negative{% endif %}">
                                {% if inv.gain_loss >= 0 %}+{% endif %}₹{{ inv.gain_loss }}
                            </td>
                            <td class="{% if inv.return_pct >= 0 %}positive{% else %}negative{% endif %}">
                                {% if inv.return_pct >= 0 %}+{% endif %}{{ inv.return_pct }}%
                            </td>
                            <td>
                                <a href="/edit-investment/{{ inv.id }}" class="btn btn-sm btn-warning">
                                    <i class="fas fa-edit"></i>
                                </a>
                                <a href="/delete-investment/{{ inv.id }}" class="btn btn-sm btn-danger">
                                    <i class="fas fa-trash"></i>
                                </a>
                            </td>
                        </tr>
                        {% endfor %}
                    </table>
                </div>
            </div>

        {% elif page == 'bills' %}
            <div class="container">
                <h2><i class="fas fa-file-invoice"></i> Bill Management</h2>
                
                <!-- Upcoming Bills -->
                <div class="card">
                    <h3>Upcoming Bills</h3>
                    {% for bill in upcoming_bills %}
                    <div class="card" style="margin-bottom: 15px;">
                        <div class="card-header">
                            <div>
                                <strong>{{ bill.name }}</strong>
                                <div style="color: #666; font-size: 14px;">{{ bill.category }}</div>
                            </div>
                            <div style="text-align: right;">
                                <div style="font-size: 20px; font-weight: bold;">₹{{ bill.amount }}</div>
                                <div style="color: {% if bill.days_until <= 3 %}var(--danger-color){% else %}#666{% endif %};">
                                    Due in {{ bill.days_until }} days
                                </div>
                            </div>
                        </div>
                        <div class="progress">
                            <div class="progress-bar {% if bill.days_until <= 3 %}danger{% elif bill.days_until <= 7 %}warning{% else %}success{% endif %}" 
                                 style="width: {{ (7 - bill.days_until) / 7 * 100 }}%"></div>
                        </div>
                        <div style="margin-top: 10px;">
                            <a href="/pay-bill/{{ bill.id }}" class="btn btn-success btn-sm">
                                <i class="fas fa-check"></i> Mark Paid
                            </a>
                            <a href="/edit-bill/{{ bill.id }}" class="btn btn-warning btn-sm">
                                <i class="fas fa-edit"></i> Edit
                            </a>
                        </div>
                    </div>
                    {% endfor %}
                </div>

                <!-- Add Bill -->
                <div class="card">
                    <h3>Add New Bill</h3>
                    <form method="POST" action="/add-bill" class="grid grid-3">
                        <div class="form-group">
                            <label>Bill Name</label>
                            <input type="text" name="name" class="form-control" placeholder="e.g., Electricity Bill" required>
                        </div>
                        <div class="form-group">
                            <label>Amount</label>
                            <input type="number" name="amount" class="form-control" step="0.01" required>
                        </div>
                        <div class="form-group">
                            <label>Due Date</label>
                            <input type="date" name="due_date" class="form-control" required>
                        </div>
                        <div class="form-group">
                            <label>Frequency</label>
                            <select name="frequency" class="form-control" required>
                                <option value="once">Once</option>
                                <option value="weekly">Weekly</option>
                                <option value="bi-weekly">Bi-weekly</option>
                                <option value="monthly">Monthly</option>
                                <option value="quarterly">Quarterly</option>
                                <option value="yearly">Yearly</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Category</label>
                            <input type="text" name="category" class="form-control" placeholder="e.g., Utilities">
                        </div>
                        <div class="form-group">
                            <button type="submit" class="btn btn-primary">
                                <i class="fas fa-plus"></i> Add Bill
                            </button>
                        </div>
                    </form>
                </div>
            </div>

        {% elif page == 'goals' %}
            <div class="container">
                <h2><i class="fas fa-bullseye"></i> Financial Goals</h2>
                
                <!-- Goals Overview -->
                <div class="grid grid-3">
                    <div class="metric-card">
                        <div class="metric-label">Active Goals</div>
                        <div class="metric-value">{{ active_goals }}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">Completed Goals</div>
                        <div class="metric-value">{{ completed_goals }}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">Total Saved</div>
                        <div class="metric-value">₹{{ total_saved }}</div>
                    </div>
                </div>

                <!-- Add Goal -->
                <div class="card">
                    <h3>Create New Goal</h3>
                    <form method="POST" action="/add-goal" class="grid grid-2">
                        <div class="form-group">
                            <label>Goal Name</label>
                            <input type="text" name="goal_name" class="form-control" placeholder="e.g., Emergency Fund" required>
                        </div>
                        <div class="form-group">
                            <label>Target Amount</label>
                            <input type="number" name="target_amount" class="form-control" step="0.01" required>
                        </div>
                        <div class="form-group">
                            <label>Target Date</label>
                            <input type="date" name="target_date" class="form-control" required>
                        </div>
                        <div class="form-group">
                            <label>Priority</label>
                            <select name="priority" class="form-control">
                                <option value="low">Low</option>
                                <option value="medium">Medium</option>
                                <option value="high">High</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <button type="submit" class="btn btn-primary">
                                <i class="fas fa-plus"></i> Create Goal
                            </button>
                        </div>
                    </form>
                </div>

                <!-- Goals List -->
                <div class="card">
                    <h3>Your Goals</h3>
                    {% for goal in goals %}
                    <div class="card" style="margin-bottom: 15px;">
                        <div class="card-header">
                            <div>
                                <strong>{{ goal.name }}</strong>
                                <div style="color: #666; font-size: 14px;">{{ goal.category }}</div>
                            </div>
                            <div style="text-align: right;">
                                <div style="font-size: 20px; font-weight: bold;">₹{{ goal.current_amount }} / ₹{{ goal.target_amount }}</div>
                                <div style="color: #666;">Due: {{ goal.target_date }}</div>
                            </div>
                        </div>
                        <div class="progress">
                            <div class="progress-bar" style="width: {{ goal.percentage }}%"></div>
                        </div>
                        <div style="margin-top: 10px; display: flex; justify-content: space-between; align-items: center;">
                            <span>{{ goal.percentage }}% Complete</span>
                            <div>
                                <a href="/contribute-goal/{{ goal.id }}" class="btn btn-success btn-sm">
                                    <i class="fas fa-plus"></i> Contribute
                                </a>
                                <a href="/edit-goal/{{ goal.id }}" class="btn btn-warning btn-sm">
                                    <i class="fas fa-edit"></i>
                                </a>
                                <a href="/delete-goal/{{ goal.id }}" class="btn btn-danger btn-sm">
                                    <i class="fas fa-trash"></i>
                                </a>
                            </div>
                        </div>
                    </div>
                    {% endfor %}
                </div>
            </div>
        {% endif %}
    </div>

    <!-- Floating Action Button -->
    <div class="fab" onclick="showQuickAdd()">
        <i class="fas fa-plus"></i>
    </div>

    <script>
        // Dark Mode Toggle
        const themeToggle = document.getElementById('themeToggle');
        const themeIcon = document.getElementById('themeIcon');
        const body = document.body;
        
        const currentTheme = localStorage.getItem('theme') || 'light';
        if (currentTheme === 'dark') {
            body.classList.add('dark-mode');
            themeIcon.classList.remove('fa-moon');
            themeIcon.classList.add('fa-sun');
        }
        
        themeToggle.addEventListener('click', () => {
            body.classList.toggle('dark-mode');
            const isDarkMode = body.classList.contains('dark-mode');
            
            if (isDarkMode) {
                themeIcon.classList.remove('fa-moon');
                themeIcon.classList.add('fa-sun');
                localStorage.setItem('theme', 'dark');
            } else {
                themeIcon.classList.remove('fa-sun');
                themeIcon.classList.add('fa-moon');
                localStorage.setItem('theme', 'light');
            }
        });

        // Quick Add Modal
        function showQuickAdd() {
            alert('Quick Add Feature - Coming Soon!');
        }

        {% if page == 'dashboard' %}
        // Dashboard Charts
        const netWorthCtx = document.getElementById('netWorthChart').getContext('2d');
        new Chart(netWorthCtx, {
            type: 'line',
            data: {
                labels: {{ net_worth_labels|tojson }},
                datasets: [{
                    label: 'Net Worth',
                    data: {{ net_worth_data|tojson }},
                    borderColor: '#667eea',
                    backgroundColor: 'rgba(102, 126, 234, 0.1)',
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                }
            }
        });

        const expenseCtx = document.getElementById('expenseChart').getContext('2d');
        new Chart(expenseCtx, {
            type: 'doughnut',
            data: {
                labels: {{ expense_labels|tojson }},
                datasets: [{
                    data: {{ expense_data|tojson }},
                    backgroundColor: [
                        '#667eea', '#764ba2', '#28a745', '#dc3545', '#ffc107', '#17a2b8'
                    ]
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false
            }
        });
        {% endif %}

        {% if page == 'investments' %}
        // Portfolio Chart
        const portfolioCtx = document.getElementById('portfolioChart').getContext('2d');
        new Chart(portfolioCtx, {
            type: 'line',
            data: {
                labels: {{ portfolio_labels|tojson }},
                datasets: [{
                    label: 'Portfolio Value',
                    data: {{ portfolio_data|tojson }},
                    borderColor: '#28a745',
                    backgroundColor: 'rgba(40, 167, 69, 0.1)',
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false
            }
        });
        {% endif %}
    </script>
</body>
</html>
"""

# ------------------ Helper Functions ------------------
def calculate_financial_insights(user_id):
    """Generate AI-powered financial insights"""
    try:
        db = connect_db()
        if not db:
            return {}
        
        cursor = db.cursor(dictionary=True)
        
        # Get last 6 months of data
        six_months_ago = datetime.today() - timedelta(days=180)
        cursor.execute("""
            SELECT type, amount, category, DATE(date) as transaction_date
            FROM transactions
            WHERE user_id=%s AND date >= %s
            ORDER BY date DESC
        """, (user_id, six_months_ago))
        transactions = cursor.fetchall()
        
        if not transactions:
            return {
                'spending_pattern': 'Not enough data to analyze',
                'savings_opportunity': 'Start tracking your expenses',
                'investment_recommendation': 'Consider starting with low-risk investments',
                'risk_assessment': 'Unable to assess - insufficient data'
            }
        
        # Analyze spending patterns
        expenses = [t for t in transactions if t['type'] == 'expense']
        incomes = [t for t in transactions if t['type'] == 'income']
        
        total_expenses = sum(t['amount'] for t in expenses)
        total_income = sum(t['amount'] for t in incomes)
        
        # Find highest spending category
        category_spending = {}
        for t in expenses:
            category_spending[t['category']] = category_spending.get(t['category'], 0) + t['amount']
        
        highest_category = max(category_spending.items(), key=lambda x: x[1]) if category_spending else ('None', 0)
        
        # Calculate average daily spending
        avg_daily = total_expenses / 180 if expenses else 0
        
        insights = {
            'spending_pattern': f'Your highest spending is in {highest_category[0]} (₹{highest_category[1]:.2f})',
            'savings_opportunity': f'You could save ₹{avg_daily*30:.2f} monthly by reducing daily expenses by 20%',
            'investment_recommendation': 'Based on your income, consider investing 20% in diversified mutual funds',
            'risk_assessment': 'Low risk - Good emergency fund recommended'
        }
        
        cursor.close()
        db.close()
        return insights
    except Exception as e:
        print(f"Insights error: {e}")
        return {}

# ------------------ Routes ------------------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            username = request.form["username"]
            password = hash_password(request.form["password"])
            
            db = connect_db()
            if not db:
                return render_template_string(HTML_TEMPLATE, page="login", 
                                             error="Database connection failed")
            
            cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
            user = cursor.fetchone()
            cursor.close()
            db.close()
            
            if user:
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                return redirect(url_for("dashboard"))
            else:
                return render_template_string(HTML_TEMPLATE, page="login", 
                                             error="Invalid username or password")
        except Exception as e:
            print(f"Login error: {e}")
            traceback.print_exc()
            return render_template_string(HTML_TEMPLATE, page="login", 
                                         error="An error occurred during login")
    
    return render_template_string(HTML_TEMPLATE, page="login")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            username = request.form["username"]
            email = request.form.get("email", "")
            password = request.form["password"]
            confirm_password = request.form["confirm_password"]
            
            if password != confirm_password:
                return render_template_string(HTML_TEMPLATE, page="register", 
                                             error="Passwords do not match")
            
            hashed_password = hash_password(password)
            
            db = connect_db()
            if not db:
                return render_template_string(HTML_TEMPLATE, page="register", 
                                             error="Database connection failed")
            
            cursor = db.cursor()
            cursor.execute("""
                INSERT INTO users (username, email, password) 
                VALUES (%s, %s, %s)
            """, (username, email, hashed_password))
            db.commit()
            cursor.close()
            db.close()
            
            return render_template_string(HTML_TEMPLATE, page="login", 
                                         message="Registration successful! Please login.")
        except mysql.connector.IntegrityError:
            return render_template_string(HTML_TEMPLATE, page="register", 
                                         error="Username already exists")
        except Exception as e:
            print(f"Registration error: {e}")
            traceback.print_exc()
            return render_template_string(HTML_TEMPLATE, page="register", 
                                         error="An error occurred during registration")
    
    return render_template_string(HTML_TEMPLATE, page="register")

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        # Get comprehensive dashboard data
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor(dictionary=True)
        
        # Get net worth data
        cursor.execute("""
            SELECT COALESCE(SUM(CASE WHEN type='income' THEN amount ELSE -amount END), 0) as net_worth
            FROM transactions
            WHERE user_id=%s
        """, (session["user_id"],))
        net_worth_data = cursor.fetchone()
        net_worth = net_worth_data['net_worth'] if net_worth_data else 0
        
        # Get investment data
        cursor.execute("""
            SELECT COALESCE(SUM(quantity * current_price), 0) as current_value,
                   COALESCE(SUM(quantity * buy_price), 0) as total_cost
            FROM investments
            WHERE user_id=%s
        """, (session["user_id"],))
        investment_data = cursor.fetchone()
        
        # Get recent transactions
        cursor.execute("""
            SELECT * FROM transactions
            WHERE user_id=%s
            ORDER BY date DESC
            LIMIT 5
        """, (session["user_id"],))
        recent_transactions = cursor.fetchall()
        
        # Get goals progress
        cursor.execute("""
            SELECT COUNT(*) as total,
                   SUM(CASE WHEN is_completed=1 THEN 1 ELSE 0 END) as completed,
                   SUM(current_amount) as saved
            FROM goals
            WHERE user_id=%s
        """, (session["user_id"],))
        goals_data = cursor.fetchone()
        
        # Get bills
        cursor.execute("""
            SELECT COUNT(*) as pending
            FROM bills
            WHERE user_id=%s AND is_paid=0 AND due_date <= DATE_ADD(CURDATE(), INTERVAL 30 DAY)
        """, (session["user_id"],))
        bills_data = cursor.fetchone()
        
        # Get AI insights
        insights = calculate_financial_insights(session["user_id"])
        
        cursor.close()
        db.close()
        
        # Calculate metrics
        total_assets = net_worth + (investment_data['current_value'] if investment_data else 0)
        total_liabilities = 0  # Placeholder
        savings_rate = 25  # Placeholder calculation
        
        return render_template_string(HTML_TEMPLATE, page="dashboard",
                                     username=session["username"],
                                     net_worth=net_worth,
                                     total_assets=total_assets,
                                     total_liabilities=total_liabilities,
                                     savings_rate=savings_rate,
                                     net_worth_change=5.2,
                                     investment_return=12.5,
                                     pending_bills=bills_data['pending'] if bills_data else 0,
                                     goals_progress=65,
                                     insights=insights,
                                     recent_transactions=recent_transactions,
                                     net_worth_labels=['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
                                     net_worth_data=[10000, 12000, 11500, 13000, 14000, 15000],
                                     expense_labels=['Food', 'Transport', 'Shopping', 'Bills', 'Entertainment'],
                                     expense_data=[5000, 3000, 4000, 6000, 2000])
    except Exception as e:
        print(f"Dashboard error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/transactions", methods=["GET", "POST"])
def transactions():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        # Handle filters
        search = request.args.get("search", "")
        start_date = request.args.get("start_date", "")
        end_date = request.args.get("end_date", "")
        t_type = request.args.get("type", "")
        
        query = "SELECT * FROM transactions WHERE user_id=%s"
        params = [session["user_id"]]
        
        if search:
            query += " AND (description LIKE %s OR category LIKE %s)"
            params.extend([f"%{search}%", f"%{search}%"])
        if start_date:
            query += " AND date >= %s"
            params.append(start_date)
        if end_date:
            query += " AND date <= %s"
            params.append(end_date)
        if t_type:
            query += " AND type = %s"
            params.append(t_type)
        
        query += " ORDER BY date DESC"
        
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor(dictionary=True)
        cursor.execute(query, tuple(params))
        data = cursor.fetchall()
        cursor.close()
        db.close()
        
        return render_template_string(HTML_TEMPLATE, page="transactions",
                                     transactions=data,
                                     search=search,
                                     start_date=start_date,
                                     end_date=end_date,
                                     type=t_type)
    except Exception as e:
        print(f"Transactions error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/add", methods=["POST"])
def add_transaction():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        t_type = request.form["type"]
        amount = float(request.form["amount"])
        category = request.form["category"]
        description = request.form.get("description", "")
        date = request.form["date"]
        
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO transactions (user_id, type, amount, category, description, date)
            VALUES (%s, %s, %s, %s, %s)
        """, (session["user_id"], t_type, amount, category, description, date))
        db.commit()
        cursor.close()
        db.close()
        
        return redirect(url_for("transactions"))
    except Exception as e:
        print(f"Add transaction error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/edit/<int:txn_id>", methods=["GET", "POST"])
def edit_transaction(txn_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor(dictionary=True)
        
        if request.method == "POST":
            t_type = request.form["type"]
            amount = float(request.form["amount"])
            category = request.form["category"]
            description = request.form.get("description", "")
            date = request.form["date"]
            
            cursor.execute("""
                UPDATE transactions SET type=%s, amount=%s, category=%s, description=%s, date=%s
                WHERE id=%s AND user_id=%s
            """, (t_type, amount, category, description, date, txn_id, session["user_id"]))
            db.commit()
            cursor.close()
            db.close()
            return redirect(url_for("transactions"))
        else:
            cursor.execute("SELECT * FROM transactions WHERE id=%s AND user_id=%s", 
                          (txn_id, session["user_id"]))
            transaction = cursor.fetchone()
            cursor.close()
            db.close()
            return render_template_string(HTML_TEMPLATE, page="edit", transaction=transaction)
    except Exception as e:
        print(f"Edit transaction error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/delete/<int:txn_id>")
def delete_transaction(txn_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor()
        cursor.execute("DELETE FROM transactions WHERE id=%s AND user_id=%s", 
                      (txn_id, session["user_id"]))
        db.commit()
        cursor.close()
        db.close()
        return redirect(url_for("transactions"))
    except Exception as e:
        print(f"Delete transaction error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/investments")
def investments():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor(dictionary=True)
        
        # Get investment summary
        cursor.execute("""
            SELECT *, quantity * current_price as current_value,
                   (current_price - buy_price) * quantity as gain_loss,
                   ((current_price - buy_price) / buy_price * 100) as return_pct
            FROM investments
            WHERE user_id=%s
            ORDER BY current_value DESC
        """, (session["user_id"],))
        investments = cursor.fetchall()
        
        # Calculate totals
        total_investment = sum(inv['quantity'] * inv['buy_price'] for inv in investments)
        current_value = sum(inv['current_value'] for inv in investments)
        total_return = ((current_value - total_investment) / total_investment * 100) if total_investment > 0 else 0
        daily_change = 500  # Placeholder
        
        cursor.close()
        db.close()
        
        return render_template_string(HTML_TEMPLATE, page="investments",
                                     investments=investments,
                                     total_investment=total_investment,
                                     current_value=current_value,
                                     total_return=total_return,
                                     daily_change=daily_change,
                                     diversification_score=75,
                                     portfolio_labels=['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
                                     portfolio_data=[10000, 12000, 11500, 13000, 14000, 15000])
    except Exception as e:
        print(f"Investments error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/bills")
def bills():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor(dictionary=True)
        
        # Get upcoming bills
        cursor.execute("""
            SELECT *, DATEDIFF(due_date, CURDATE()) as days_until
            FROM bills
            WHERE user_id=%s AND is_paid=0 AND due_date >= CURDATE()
            ORDER BY due_date ASC
            LIMIT 10
        """, (session["user_id"],))
        bills = cursor.fetchall()
        
        cursor.close()
        db.close()
        
        return render_template_string(HTML_TEMPLATE, page="bills", upcoming_bills=bills)
    except Exception as e:
        print(f"Bills error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/goals")
def goals():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor(dictionary=True)
        
        # Get goals summary
        cursor.execute("""
            SELECT COUNT(*) as total,
                   SUM(CASE WHEN is_completed=1 THEN 1 ELSE 0 END) as completed,
                   SUM(current_amount) as saved
            FROM goals
            WHERE user_id=%s
        """, (session["user_id"],))
        goals_summary = cursor.fetchone()
        
        # Get all goals
        cursor.execute("""
            SELECT * FROM goals
            WHERE user_id=%s
            ORDER BY target_date ASC
        """, (session["user_id"],))
        goals = cursor.fetchall()
        
        # Calculate percentage for each goal
        for goal in goals:
            goal['percentage'] = round((goal['current_amount'] / goal['target_amount'] * 100) if goal['target_amount'] > 0 else 0, 1)
        
        cursor.close()
        db.close()
        
        return render_template_string(HTML_TEMPLATE, page="goals",
                                     goals=goals,
                                     active_goals=goals_summary['total'] if goals_summary else 0,
                                     completed_goals=goals_summary['completed'] if goals_summary else 0,
                                     total_saved=goals_summary['saved'] if goals_summary else 0)
    except Exception as e:
        print(f"Goals error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/export")
def export_csv():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    try:
        db = connect_db()
        if not db:
            return "Database connection failed", 500
        
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM transactions WHERE user_id=%s ORDER BY date DESC", 
                      (session["user_id"],))
        data = cursor.fetchall()
        cursor.close()
        db.close()
        
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
        output.seek(0)
        
        return send_file(io.BytesIO(output.getvalue().encode()), mimetype="text/csv",
                         as_attachment=True, download_name="transactions.csv")
    except Exception as e:
        print(f"Export error: {e}")
        traceback.print_exc()
        return "An error occurred", 500

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------- Error Handlers ----------
@app.errorhandler(500)
def internal_error(error):
    print(f"500 Error: {error}")
    traceback.print_exc()
    return "Internal server error. Check console for details.", 500

@app.errorhandler(404)
def not_found_error(error):
    return "Page not found", 404

# ---------- Main ----------
if __name__ == "__main__":
    print("=" * 60)
    print("Advanced Personal Finance Tracker")
    print("=" * 60)
    
    # Test database connection first
    if test_database_connection():
        print("\n✓ Database is ready!")
        print("\nStarting application...")
        print("Open your browser and go to: http://localhost:5000")
        print("\nPress Ctrl+C to stop the server")
        print("=" * 60)
        
        app.run(debug=True, host='0.0.0.0', port=5000)
    else:
        print("\n✗ Database setup failed!")
        print("\nPlease check:")
        print("1. MySQL is running")
        print("2. Database credentials")
        print("3. Database 'finance_tracker' exists")