import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import numpy as np
import warnings
import json
from bs4 import BeautifulSoup
import re
import time
from difflib import SequenceMatcher
import unicodedata
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.lib.formatters import DecimalFormatter
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import io
import base64

# Suppress warnings
warnings.filterwarnings('ignore')

# Enhanced fuzzy search and competitive analysis functions
def normalize_text(text):
    """Normalize text for better matching"""
    if not text:
        return ""
    
    # Remove accents and normalize unicode
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    
    # Convert to lowercase and remove extra spaces
    text = re.sub(r'\s+', ' ', text.lower().strip())
    
    # Remove common words that don't help in matching
    stop_words = ['mutual', 'fund', 'limited', 'ltd', 'pvt', 'private', 'asset', 'management', 'company']
    words = text.split()
    words = [word for word in words if word not in stop_words]
    
    return ' '.join(words)

def calculate_similarity(text1, text2):
    """Calculate similarity score between two texts"""
    normalized1 = normalize_text(text1)
    normalized2 = normalize_text(text2)
    
    # Use SequenceMatcher for fuzzy matching
    return SequenceMatcher(None, normalized1, normalized2).ratio()

def get_fund_category(scheme_name, fund_house):
    """Determine fund category based on scheme name"""
    scheme_lower = scheme_name.lower()
    
    categories = {
        'equity': ['equity', 'large cap', 'mid cap', 'small cap', 'multi cap', 'flexi cap', 'value', 'growth', 'dividend', 'sectoral', 'thematic'],
        'debt': ['debt', 'bond', 'gilt', 'liquid', 'ultra short', 'short term', 'medium term', 'long term', 'corporate bond', 'government'],
        'hybrid': ['hybrid', 'balanced', 'conservative', 'aggressive', 'dynamic', 'asset allocation'],
        'elss': ['elss', 'tax saver', 'tax saving'],
        'index': ['index', 'nifty', 'sensex', 'etf'],
        'international': ['international', 'global', 'overseas', 'foreign']
    }
    
    for category, keywords in categories.items():
        if any(keyword in scheme_lower for keyword in keywords):
            return category
    
    return 'other'

# Groww data scraping functions
def search_groww_mutual_funds_enhanced(fund_name, max_results=20):
    """Enhanced search for mutual funds with fuzzy matching and competitive analysis"""
    try:
        # Clean the fund name for search
        search_term = fund_name.strip()
        
        # Try multiple search variations for better results
        search_variations = [
            search_term,
            search_term.lower(),
            normalize_text(search_term)
        ]
        
        all_funds = []
        
        # Search using multiple variations
        for variation in search_variations:
            if variation:
                funds = search_groww_basic(variation)
                for fund in funds:
                    if fund not in all_funds:
                        fund['similarity_score'] = calculate_similarity(search_term, fund['scheme_name'])
                        fund['category'] = get_fund_category(fund['scheme_name'], fund.get('fund_house', ''))
                        all_funds.append(fund)
        
        # Sort by similarity score and keep top results
        all_funds.sort(key=lambda x: x.get('similarity_score', 0), reverse=True)
        
        # Filter funds with reasonable similarity (>0.3 for typo tolerance)
        good_matches = [fund for fund in all_funds if fund.get('similarity_score', 0) > 0.3]
        
        return good_matches[:max_results]
        
    except Exception as e:
        st.warning(f"Error in enhanced search for '{fund_name}': {str(e)}")
        return []

def search_groww_basic(search_term):
    """Basic Groww search function"""
    try:
        # Groww search API endpoint
        search_url = "https://groww.in/v1/api/search/derived/scheme"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json',
            'Referer': 'https://groww.in/mutual-funds'
        }
        
        params = {
            'q': search_term,
            'page': 0,
            'size': 50
        }
        
        response = requests.get(search_url, headers=headers, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            funds = []
            if 'content' in data:
                for item in data['content']:
                    if item.get('searchResultType') == 'SCHEME':
                        scheme_code = item.get('schemeCode')
                        scheme_name = item.get('schemeName', '')
                        fund_house = item.get('fundHouse', '')
                        nav = item.get('latestNAV')
                        
                        if scheme_code and scheme_name:
                            funds.append({
                                'scheme_code': scheme_code,
                                'scheme_name': scheme_name,
                                'fund_house': fund_house,
                                'nav': nav,
                                'groww_url': f"https://groww.in/mutual-funds/{scheme_code}"
                            })
            
            return funds
        else:
            return []
            
    except Exception as e:
        return []

def get_competitive_funds(primary_fund, all_search_results, max_competitors=5):
    """Find competitive funds in the same category"""
    if not primary_fund:
        return []
    
    primary_category = primary_fund.get('category', 'other')
    primary_fund_house = primary_fund.get('fund_house', '')
    
    competitors = []
    
    for fund in all_search_results:
        # Skip the primary fund itself
        if fund.get('scheme_code') == primary_fund.get('scheme_code'):
            continue
        
        # Find funds in same category but different fund house
        if (fund.get('category') == primary_category and 
            fund.get('fund_house', '') != primary_fund_house):
            competitors.append(fund)
    
    # Sort by similarity score and NAV performance
    competitors.sort(key=lambda x: x.get('similarity_score', 0), reverse=True)
    
    return competitors[:max_competitors]

def search_groww_mutual_funds(fund_name):
    """Legacy search function for compatibility"""
    try:
        search_term = fund_name.strip().lower()
        
        # Groww search API endpoint (discovered from their web app)
        search_url = "https://groww.in/v1/api/search/derived/scheme"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json',
            'Referer': 'https://groww.in/mutual-funds'
        }
        
        params = {
            'q': search_term,
            'page': 0,
            'size': 50
        }
        
        response = requests.get(search_url, headers=headers, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            
            funds = []
            if 'content' in data:
                for item in data['content']:
                    if item.get('searchResultType') == 'SCHEME':
                        scheme_code = item.get('schemeCode')
                        scheme_name = item.get('schemeName', '')
                        fund_house = item.get('fundHouse', '')
                        nav = item.get('latestNAV')
                        
                        if scheme_code and scheme_name:
                            funds.append({
                                'scheme_code': scheme_code,
                                'scheme_name': scheme_name,
                                'fund_house': fund_house,
                                'nav': nav,
                                'groww_url': f"https://groww.in/mutual-funds/{scheme_code}"
                            })
            
            return funds
        else:
            st.warning(f"Could not search Groww for '{fund_name}' (Status: {response.status_code})")
            return []
            
    except Exception as e:
        st.warning(f"Error searching Groww for '{fund_name}': {str(e)}")
        return []

def get_groww_fund_nav_history(scheme_code, days=730):
    """Get NAV history for a specific fund from Groww"""
    try:
        # Groww NAV history API endpoint
        nav_url = f"https://groww.in/v1/api/data/mf/scheme/v1/{scheme_code}/nav"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json',
            'Referer': f'https://groww.in/mutual-funds/{scheme_code}'
        }
        
        # Calculate date range for last 2 years
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        params = {
            'from_date': start_date.strftime('%Y-%m-%d'),
            'to_date': end_date.strftime('%Y-%m-%d')
        }
        
        response = requests.get(nav_url, headers=headers, params=params, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            
            nav_data = []
            if 'navList' in data:
                for nav_entry in data['navList']:
                    date_str = nav_entry.get('date')
                    nav_value = nav_entry.get('nav')
                    
                    if date_str and nav_value:
                        try:
                            date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                            nav_data.append({
                                'date': date_obj,
                                'nav': float(nav_value)
                            })
                        except (ValueError, TypeError):
                            continue
            
            return sorted(nav_data, key=lambda x: x['date'])
        else:
            st.warning(f"Could not get NAV history from Groww (Status: {response.status_code})")
            return []
            
    except Exception as e:
        st.warning(f"Error fetching NAV history from Groww: {str(e)}")
        return []

def create_performance_chart_for_pdf(funds_data, currency_option):
    """Create a matplotlib chart for PDF export"""
    plt.style.use('default')
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # Plot each fund's performance
    for symbol, fund_info in funds_data.items():
        if fund_info['metrics'] is not None:
            # Create a simple performance line (this is a simplified version)
            # In a real scenario, you'd need to access the actual NAV data
            dates = pd.date_range(start=datetime.now() - timedelta(days=730), 
                                end=datetime.now(), freq='D')
            # Simulate performance line based on return percentage
            return_pct = fund_info['metrics']['profit_loss_percent'] / 100
            performance = np.linspace(100, 100 * (1 + return_pct), len(dates))
            
            ax.plot(dates, performance, label=fund_info['name'][:30], linewidth=2)
    
    ax.set_title('Mutual Fund Performance - Last 2 Years', fontsize=16, fontweight='bold')
    ax.set_xlabel('Date', fontsize=12)
    
    currency_symbol = '₹' if 'INR' in currency_option else '$'
    ax.set_ylabel(f'Portfolio Value ({currency_symbol})', fontsize=12)
    
    ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    ax.grid(True, alpha=0.3)
    
    # Format dates on x-axis
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    plt.xticks(rotation=45)
    
    plt.tight_layout()
    
    # Save to bytes
    img_buffer = io.BytesIO()
    plt.savefig(img_buffer, format='png', dpi=300, bbox_inches='tight')
    img_buffer.seek(0)
    plt.close()
    
    return img_buffer

def test_pdf_generation():
    """Test basic PDF generation functionality"""
    try:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        elements = []
        styles = getSampleStyleSheet()
        
        title = Paragraph("Test PDF Report", styles['Title'])
        elements.append(title)
        elements.append(Spacer(1, 20))
        
        content = Paragraph("This is a test PDF to verify ReportLab functionality.", styles['Normal'])
        elements.append(content)
        
        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()
    except Exception as e:
        st.error(f"PDF Test failed: {str(e)}")
        return None

def generate_pdf_report(funds_data, investment_amount, currency_option, summary_df):
    """Generate a comprehensive PDF performance report"""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=72, leftMargin=72, 
                           topMargin=72, bottomMargin=18)
    
    # Container for the 'Flowable' objects
    elements = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=20,
        spaceAfter=30,
        alignment=1,  # Center alignment
        textColor=colors.darkblue
    )
    
    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.darkblue
    )
    
    # Title
    title = Paragraph("Indian Mutual Fund Performance Report", title_style)
    elements.append(title)
    elements.append(Spacer(1, 20))
    
    # Report metadata
    report_date = datetime.now().strftime("%B %d, %Y at %H:%M")
    currency_symbol = '₹' if 'INR' in currency_option else '$'
    
    metadata_text = f"""
    <b>Report Generated:</b> {report_date}<br/>
    <b>Analysis Period:</b> Last 2 Years<br/>
    <b>Investment Amount:</b> {currency_symbol}{investment_amount:,.2f}<br/>
    <b>Currency:</b> {currency_option}<br/>
    <b>Data Source:</b> Groww Platform
    """
    
    metadata = Paragraph(metadata_text, styles['Normal'])
    elements.append(metadata)
    elements.append(Spacer(1, 20))
    
    # Executive Summary
    elements.append(Paragraph("Executive Summary", header_style))
    
    valid_funds = [f for f in funds_data.values() if f['metrics'] is not None]
    total_funds = len(valid_funds)
    
    if valid_funds:
        total_profit_loss = sum(f['metrics']['profit_loss'] for f in valid_funds)
        avg_return = sum(f['metrics']['profit_loss_percent'] for f in valid_funds) / total_funds
        
        summary_text = f"""
        This report analyzes the performance of {total_funds} mutual fund(s) over the last 2 years.
        <br/><br/>
        <b>Key Highlights:</b><br/>
        • Total Portfolio Value: {currency_symbol}{(investment_amount * total_funds) + total_profit_loss:,.2f}<br/>
        • Total Profit/Loss: {currency_symbol}{total_profit_loss:,.2f}<br/>
        • Average Return: {avg_return:.2f}%<br/>
        • Analysis Period: {datetime.now() - timedelta(days=730)} to {datetime.now().date()}
        """
        
        summary = Paragraph(summary_text, styles['Normal'])
        elements.append(summary)
    else:
        no_data_text = "No valid fund data available for analysis."
        summary = Paragraph(no_data_text, styles['Normal'])
        elements.append(summary)
    
    elements.append(Spacer(1, 20))
    
    # Performance Table
    elements.append(Paragraph("Performance Summary", header_style))
    
    # Convert summary DataFrame to table data
    table_data = [list(summary_df.columns)]
    for index, row in summary_df.iterrows():
        table_data.append(list(row))
    
    # Create table
    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    
    elements.append(table)
    elements.append(Spacer(1, 20))
    
    # Individual Fund Analysis
    elements.append(Paragraph("Individual Fund Analysis", header_style))
    
    for symbol, fund_info in funds_data.items():
        if fund_info['metrics'] is not None:
            metrics = fund_info['metrics']
            
            fund_analysis = f"""
            <b>{fund_info['name']}</b><br/>
            <b>Symbol:</b> {symbol}<br/>
            <b>Initial NAV:</b> {currency_symbol}{metrics['initial_price']:.2f}<br/>
            <b>Current NAV:</b> {currency_symbol}{metrics['final_price']:.2f}<br/>
            <b>Profit/Loss:</b> {currency_symbol}{metrics['profit_loss']:.2f} ({metrics['profit_loss_percent']:.2f}%)<br/>
            <b>Volatility:</b> {metrics['volatility']:.2f}%<br/>
            """
            
            fund_para = Paragraph(fund_analysis, styles['Normal'])
            elements.append(fund_para)
            elements.append(Spacer(1, 12))
    
    # Footer
    elements.append(Spacer(1, 30))
    footer_text = """
    <i>This report was generated automatically using Indian mutual fund data from Groww Platform. 
    Past performance does not guarantee future results. Please consult with a financial advisor 
    before making investment decisions.</i>
    """
    footer = Paragraph(footer_text, styles['Italic'])
    elements.append(footer)
    
    # Build PDF
    try:
        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()
    except Exception as e:
        # If PDF building fails, create a simple text-based PDF
        st.error(f"Error building PDF: {str(e)}")
        
        # Create a minimal PDF as fallback
        buffer = io.BytesIO()
        simple_doc = SimpleDocTemplate(buffer, pagesize=A4)
        simple_elements = []
        styles = getSampleStyleSheet()
        
        # Add simple title and content
        title = Paragraph("Mutual Fund Performance Report", styles['Title'])
        simple_elements.append(title)
        simple_elements.append(Spacer(1, 20))
        
        content = Paragraph("This is a simplified report. Please try generating the full report again.", styles['Normal'])
        simple_elements.append(content)
        
        simple_doc.build(simple_elements)
        buffer.seek(0)
        return buffer.getvalue()

def get_fund_data_from_groww_with_comparison(fund_name):
    """Main function to get fund data from Groww with competitive analysis"""
    # Enhanced search for the fund
    all_search_results = search_groww_mutual_funds_enhanced(fund_name)
    
    if not all_search_results:
        # Fallback to MFAPI.in if Groww search fails
        st.info(f"Searching alternative sources for '{fund_name}'...")
        
        # Use existing MFAPI functions as fallback
        matches = search_indian_mutual_funds(fund_name)
        if matches:
            best_match = matches[0]
            scheme_code = best_match['schemeCode']
            fund_data = get_fund_historical_data(scheme_code)
            
            if fund_data:
                # Convert to our expected format
                nav_data = []
                for entry in fund_data['data']:
                    try:
                        date_obj = datetime.strptime(entry['date'], '%d-%m-%Y')
                        nav_data.append({
                            'date': date_obj,
                            'nav': float(entry['nav'])
                        })
                    except (ValueError, TypeError):
                        continue
                
                if nav_data:
                    df = pd.DataFrame(nav_data)
                    df['date'] = pd.to_datetime(df['date'])
                    df = df.sort_values('date').reset_index(drop=True)
                    
                    return {
                        'name': best_match['schemeName'],
                        'fund_house': best_match.get('fundHouse', 'N/A'),
                        'data': df,
                        'current_nav': df['nav'].iloc[-1] if not df.empty else None,
                        'source': 'MFAPI.in',
                        'competitors': [],
                        'category': 'other'
                    }
        
        return None
    
    # Use the best match as primary fund
    primary_fund = all_search_results[0]
    scheme_code = primary_fund['scheme_code']
    
    # Display search results and competitive analysis
    with st.expander(f"🔍 Search Results for '{fund_name}' (Found {len(all_search_results)} matches)", expanded=True):
        st.success(f"Primary match: **{primary_fund['scheme_name']}** ({primary_fund.get('fund_house', 'N/A')}) - {primary_fund.get('similarity_score', 0)*100:.1f}% match")
        
        # Show alternative matches if available
        if len(all_search_results) > 1:
            st.markdown("**Similar Funds Found:**")
            for i, fund in enumerate(all_search_results[1:6], 1):  # Show top 5 alternatives
                match_percent = fund.get('similarity_score', 0) * 100
                st.write(f"{i}. {fund['scheme_name']} ({fund.get('fund_house', 'N/A')}) - {match_percent:.1f}% match")
    
    # Get competitive funds
    competitors = get_competitive_funds(primary_fund, all_search_results)
    
    if competitors:
        with st.expander(f"🏆 Competitive Funds in {primary_fund.get('category', 'same').title()} Category", expanded=False):
            st.markdown("**Similar funds from other fund houses:**")
            for i, comp in enumerate(competitors, 1):
                st.write(f"{i}. **{comp['scheme_name']}** ({comp.get('fund_house', 'N/A')})")
                if comp.get('nav'):
                    st.write(f"   Current NAV: ₹{comp['nav']}")
    
    # Get NAV history for primary fund
    nav_history = get_groww_fund_nav_history(scheme_code)
    
    if not nav_history:
        st.warning(f"Could not get NAV history for {primary_fund['scheme_name']}")
        return None
    
    # Convert to DataFrame
    df = pd.DataFrame(nav_history)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date').reset_index(drop=True)
    
    return {
        'name': primary_fund['scheme_name'],
        'fund_house': primary_fund.get('fund_house', 'N/A'),
        'data': df,
        'current_nav': primary_fund.get('nav', df['nav'].iloc[-1] if not df.empty else None),
        'source': 'Groww',
        'competitors': competitors,
        'category': primary_fund.get('category', 'other'),
        'similarity_score': primary_fund.get('similarity_score', 0)
    }

def get_fund_data_from_groww(fund_name):
    """Main function to get fund data from Groww"""
    # Search for the fund
    funds = search_groww_basic(fund_name)
    
    if not funds:
        # Fallback to MFAPI.in if Groww search fails
        st.info(f"Searching alternative sources for '{fund_name}'...")
        
        # Use existing MFAPI functions as fallback
        matches = search_indian_mutual_funds(fund_name)
        if matches:
            best_match = matches[0]
            scheme_code = best_match['schemeCode']
            fund_data = get_fund_historical_data(scheme_code)
            
            if fund_data:
                # Convert to our expected format
                nav_data = []
                for entry in fund_data['data']:
                    try:
                        date_obj = datetime.strptime(entry['date'], '%d-%m-%Y')
                        nav_data.append({
                            'date': date_obj,
                            'nav': float(entry['nav'])
                        })
                    except (ValueError, TypeError):
                        continue
                
                if nav_data:
                    df = pd.DataFrame(nav_data)
                    df['date'] = pd.to_datetime(df['date'])
                    df = df.sort_values('date').reset_index(drop=True)
                    
                    return {
                        'name': best_match['schemeName'],
                        'fund_house': best_match.get('fundHouse', 'N/A'),
                        'data': df,
                        'current_nav': df['nav'].iloc[-1] if not df.empty else None,
                        'source': 'MFAPI.in'
                    }
        
        return None
    
    # Use the first (most relevant) result
    selected_fund = funds[0]
    scheme_code = selected_fund['scheme_code']
    
    st.info(f"Found on Groww: {selected_fund['scheme_name']} ({selected_fund['fund_house']})")
    
    # Get NAV history
    nav_history = get_groww_fund_nav_history(scheme_code)
    
    if not nav_history:
        st.warning(f"Could not get NAV history for {selected_fund['scheme_name']}")
        return None
    
    # Convert to DataFrame
    df = pd.DataFrame(nav_history)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date').reset_index(drop=True)
    
    return {
        'name': selected_fund['scheme_name'],
        'fund_house': selected_fund['fund_house'],
        'data': df,
        'current_nav': selected_fund.get('nav', df['nav'].iloc[-1] if not df.empty else None),
        'source': 'Groww'
    }

# Page configuration
st.set_page_config(
    page_title="Indian Mutual Fund Performance Tracker",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Title and description
st.title("📈 Indian Mutual Fund Performance Tracker")
st.markdown("Track and analyze Indian mutual fund performance with live data from Groww platform over the last 2 years")

# Sidebar for input
st.sidebar.header("Fund Selection")
st.sidebar.markdown("🔍 Smart Search: Enter fund names with typos - we'll find similar funds!")
st.sidebar.markdown("Examples: 'icici prudential', 'hdfcc', 'kotak mahidra equity'")

# Currency selection
currency_option = st.sidebar.selectbox(
    "Display Currency",
    ["INR (₹)", "USD ($)"],
    index=0,
    help="Choose currency for price display"
)

# Input for mutual fund symbols
fund_input = st.sidebar.text_area(
    "Fund Names (Smart Search)",
    placeholder="Enter fund names, even with typos:\nicici prudential\nhdfcc equity\nkotak mahidra\nnippon india small cap\nsbi bluechip",
    height=150
)

# Investment amount input
currency_symbol = "₹" if "INR" in currency_option else "$"
default_amount = 500000.0 if "INR" in currency_option else 10000.0
step_amount = 1000.0 if "INR" in currency_option else 100.0

investment_amount = st.sidebar.number_input(
    f"Initial Investment Amount ({currency_symbol})",
    min_value=1.0,
    value=default_amount,
    step=step_amount,
    help="Enter the amount you invested in each fund"
)

# Date range (fixed to 2 years)
end_date = datetime.now()
start_date = end_date - timedelta(days=730)  # Approximately 2 years

st.sidebar.markdown(f"**Analysis Period:** {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")

@st.cache_data(ttl=3600)  # Cache for 1 hour
def get_usd_to_inr_rate():
    """
    Get current USD to INR exchange rate
    """
    try:
        # Using a free exchange rate API
        response = requests.get("https://api.exchangerate-api.com/v4/latest/USD", timeout=5)
        if response.status_code == 200:
            data = response.json()
            return data['rates'].get('INR', 83.0)  # Default fallback rate
        else:
            return 83.0  # Fallback rate
    except:
        return 83.0  # Fallback rate if API fails

def convert_currency(amount, currency_option):
    """
    Convert amount based on currency selection
    Indian mutual fund NAVs are already in INR, so we convert to USD if needed
    """
    if "USD" in currency_option:
        usd_to_inr = get_usd_to_inr_rate()
        return amount / usd_to_inr, "$", usd_to_inr
    else:
        return amount, "₹", 1.0

def format_currency(amount, currency_option):
    """
    Format currency with appropriate symbol and formatting
    """
    converted_amount, symbol, rate = convert_currency(amount, currency_option)
    if "INR" in currency_option:
        return f"{symbol}{converted_amount:,.0f}"
    else:
        return f"{symbol}{converted_amount:,.2f}"

@st.cache_data(ttl=86400)  # Cache for 24 hours
def get_all_indian_mutual_funds():
    """
    Get all Indian mutual funds from MFAPI.in
    """
    try:
        response = requests.get("https://api.mfapi.in/mf", timeout=30)
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Failed to fetch fund list: HTTP {response.status_code}")
            return []
    except Exception as e:
        st.error(f"Error fetching Indian mutual funds: {str(e)}")
        return []

def search_indian_mutual_funds(fund_name):
    """
    Search for Indian mutual funds by name using MFAPI.in
    """
    all_funds = get_all_indian_mutual_funds()
    if not all_funds:
        return []
    
    fund_name_upper = fund_name.upper()
    matches = []
    
    # Search for exact and partial matches
    for fund in all_funds:
        scheme_name = fund.get('schemeName', '').upper()
        fund_house = fund.get('fundHouse', '').upper()
        
        # Calculate match score
        score = 0
        
        # Exact match in scheme name gets highest score
        if fund_name_upper in scheme_name:
            score += 100
        
        # Match in fund house name
        if any(word in fund_house for word in fund_name_upper.split()):
            score += 50
        
        # Partial matches
        fund_words = fund_name_upper.split()
        for word in fund_words:
            if len(word) > 3 and word in scheme_name:
                score += 20
        
        if score > 0:
            fund['match_score'] = score
            matches.append(fund)
    
    # Sort by match score and return top matches
    matches.sort(key=lambda x: x['match_score'], reverse=True)
    return matches[:10]  # Return top 10 matches

def get_fund_historical_data(scheme_code):
    """
    Get historical NAV data for a specific mutual fund
    """
    try:
        url = f"https://api.mfapi.in/mf/{scheme_code}"
        response = requests.get(url, timeout=30)
        
        if response.status_code == 200:
            return response.json()
        else:
            return None
    except Exception as e:
        st.error(f"Error fetching fund data: {str(e)}")
        return None





def convert_mf_data_to_dataframe(fund_data, start_date, end_date):
    """
    Convert mutual fund API data to pandas DataFrame compatible with existing functions
    """
    if not fund_data or 'data' not in fund_data:
        return None
    
    # Convert NAV data to DataFrame
    nav_data = fund_data['data']
    
    # Filter data for the specified date range
    filtered_data = []
    for entry in nav_data:
        entry_date = pd.to_datetime(entry['date'])
        if start_date <= entry_date <= end_date:
            filtered_data.append({
                'Date': entry_date,
                'NAV': float(entry['nav'])
            })
    
    if not filtered_data:
        return None
    
    # Create DataFrame
    df = pd.DataFrame(filtered_data)
    df = df.sort_values('Date')
    df.set_index('Date', inplace=True)
    
    # Create columns compatible with yfinance format
    df['Close'] = df['NAV']
    df['Open'] = df['NAV']  # For mutual funds, open = close
    df['High'] = df['NAV']
    df['Low'] = df['NAV']
    df['Volume'] = 0  # Mutual funds don't have volume
    
    return df

def fetch_fund_data(symbol, start_date, end_date):
    """
    Fetch Indian mutual fund data using MFAPI.in
    """
    try:
        # Check if this looks like a fund name rather than a ticker
        if len(symbol) > 5 and (' ' in symbol or 'FUND' in symbol.upper() or 'MUTUAL' in symbol.upper()):
            # Search for Indian mutual funds
            st.write(f"🔍 Searching Indian mutual funds for: '{symbol}'")
            
            matches = search_indian_mutual_funds(symbol)
            
            if not matches:
                return None, f"No Indian mutual funds found matching '{symbol}'. Try using the complete fund house name like 'ICICI Prudential' or 'HDFC'."
            
            # Show search results and use the best match
            best_match = matches[0]
            scheme_code = best_match['schemeCode']
            scheme_name = best_match['schemeName']
            fund_house = best_match['fundHouse']
            
            st.success(f"✅ Found: {scheme_name} ({fund_house})")
            
            # Get historical data
            fund_data = get_fund_historical_data(scheme_code)
            
            if fund_data:
                # Convert to DataFrame format
                df = convert_mf_data_to_dataframe(fund_data, start_date, end_date)
                
                if df is not None and not df.empty:
                    return df, f"{scheme_name} ({fund_house})"
                else:
                    return None, f"No data available for '{scheme_name}' in the specified date range."
            else:
                return None, f"Failed to fetch data for '{scheme_name}'"
        
        # For direct scheme codes (numeric), try to fetch directly
        elif symbol.isdigit():
            st.write(f"🔍 Fetching data for scheme code: {symbol}")
            fund_data = get_fund_historical_data(symbol)
            
            if fund_data:
                df = convert_mf_data_to_dataframe(fund_data, start_date, end_date)
                if df is not None and not df.empty:
                    meta = fund_data.get('meta', {})
                    fund_name = meta.get('scheme_name', f"Scheme {symbol}")
                    return df, fund_name
                else:
                    return None, f"No data available for scheme code {symbol} in the specified date range."
            else:
                return None, f"Invalid scheme code: {symbol}"
        
        # Fallback: Try to search as partial name
        else:
            matches = search_indian_mutual_funds(symbol)
            if matches:
                best_match = matches[0]
                scheme_code = best_match['schemeCode']
                scheme_name = best_match['schemeName']
                
                fund_data = get_fund_historical_data(scheme_code)
                if fund_data:
                    df = convert_mf_data_to_dataframe(fund_data, start_date, end_date)
                    if df is not None and not df.empty:
                        return df, scheme_name
            
            return None, f"Could not find Indian mutual fund data for '{symbol}'. Try using complete fund house names like 'ICICI Prudential Mutual Fund'."
    
    except Exception as e:
        return None, f"Error fetching Indian mutual fund data: {str(e)}"

def calculate_performance_metrics(data, investment_amount, currency_option):
    """
    Calculate performance metrics for Indian mutual funds
    """
    if data is None or data.empty:
        return None
    
    # For Indian mutual funds, NAV is already in INR
    # Convert investment amount to INR if it's in USD
    if "USD" in currency_option:
        usd_to_inr = get_usd_to_inr_rate()
        investment_amount_inr = investment_amount * usd_to_inr
    else:
        investment_amount_inr = investment_amount
    
    # Get initial and final NAV (in INR)
    initial_nav = data['Close'].iloc[0]
    final_nav = data['Close'].iloc[-1]
    
    # Calculate units purchased (for mutual funds)
    units_purchased = investment_amount_inr / initial_nav
    
    # Calculate current value (in INR)
    current_value_inr = units_purchased * final_nav
    
    # Calculate profit/loss (in INR)
    profit_loss_inr = current_value_inr - investment_amount_inr
    profit_loss_percent = (profit_loss_inr / investment_amount_inr) * 100
    
    # Calculate additional metrics
    max_nav = data['Close'].max()
    min_nav = data['Close'].min()
    volatility = data['Close'].pct_change().std() * np.sqrt(252) * 100  # Annualized volatility
    
    # Calculate rolling returns
    data['Daily_Return'] = data['Close'].pct_change()
    data['Cumulative_Return'] = (1 + data['Daily_Return']).cumprod() - 1
    
    return {
        'initial_price': initial_nav,
        'final_price': final_nav,
        'shares_purchased': units_purchased,
        'current_value': current_value_inr,
        'profit_loss': profit_loss_inr,
        'profit_loss_percent': profit_loss_percent,
        'max_price': max_nav,
        'min_price': min_nav,
        'volatility': volatility,
        'data_with_returns': data,
        'investment_amount_inr': investment_amount_inr
    }

def create_performance_chart(funds_data, currency_option):
    """
    Create interactive performance chart for Indian mutual funds
    """
    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=('NAV Performance Over Time', 'Cumulative Returns'),
        vertical_spacing=0.08,
        row_heights=[0.6, 0.4]
    )
    
    colors = px.colors.qualitative.Set1
    currency_symbol = "₹" if "INR" in currency_option else "$"
    
    for i, (symbol, fund_info) in enumerate(funds_data.items()):
        if fund_info['metrics'] is None:
            continue
            
        data = fund_info['metrics']['data_with_returns'].copy()
        color = colors[i % len(colors)]
        
        # Indian mutual fund NAVs are already in INR
        # Convert to USD if needed
        if "USD" in currency_option:
            usd_to_inr = get_usd_to_inr_rate()
            data['Close_Display'] = data['Close'] / usd_to_inr
        else:
            data['Close_Display'] = data['Close']
        
        # NAV chart
        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=data['Close_Display'],
                mode='lines',
                name=f"{symbol} - NAV",
                line=dict(color=color, width=2),
                hovertemplate=f"<b>{symbol}</b><br>" +
                             "Date: %{x}<br>" +
                             f"NAV: {currency_symbol}%{{y:,.2f}}<extra></extra>"
            ),
            row=1, col=1
        )
        
        # Cumulative returns chart
        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=data['Cumulative_Return'] * 100,
                mode='lines',
                name=f"{symbol} - Returns",
                line=dict(color=color, width=2, dash='dot'),
                hovertemplate=f"<b>{symbol}</b><br>" +
                             "Date: %{x}<br>" +
                             "Return: %{y:.2f}%<extra></extra>",
                showlegend=False
            ),
            row=2, col=1
        )
    
    # Update layout
    fig.update_layout(
        height=700,
        title_text="Indian Mutual Fund Performance Analysis",
        title_x=0.5,
        hovermode='x unified',
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        )
    )
    
    # Update axes
    fig.update_xaxes(title_text="Date", row=2, col=1)
    fig.update_yaxes(title_text=f"NAV ({currency_symbol})", row=1, col=1)
    fig.update_yaxes(title_text="Cumulative Return (%)", row=2, col=1)
    
    return fig

def create_in_depth_comparison_chart(funds_data, currency_option):
    """
    Create comprehensive comparison charts with multiple metrics
    """
    # Filter out funds with no data
    valid_funds = {k: v for k, v in funds_data.items() if v['metrics'] is not None}
    
    if len(valid_funds) < 2:
        st.warning("Need at least 2 valid funds for in-depth comparison")
        return None
    
    # Create subplots: 2x2 grid
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=(
            'NAV Normalized Comparison (%)', 'Volatility vs Returns', 
            'Rolling 30-Day Returns', 'Risk-Return Profile'
        ),
        specs=[[{"secondary_y": False}, {"secondary_y": False}],
               [{"secondary_y": False}, {"secondary_y": False}]]
    )
    
    colors = px.colors.qualitative.Set1
    currency_symbol = "₹" if "INR" in currency_option else "$"
    
    # Prepare data for comparison
    comparison_data = []
    rolling_returns_data = {}
    
    for i, (symbol, fund_info) in enumerate(valid_funds.items()):
        metrics = fund_info['metrics']
        data = metrics['data_with_returns'].copy()
        color = colors[i % len(colors)]
        
        # Convert currency if needed
        if "USD" in currency_option:
            usd_to_inr = get_usd_to_inr_rate()
            data['Close_Display'] = data['Close'] / usd_to_inr
        else:
            data['Close_Display'] = data['Close']
        
        # 1. Normalized NAV comparison (starting from 100)
        normalized_nav = (data['Close_Display'] / data['Close_Display'].iloc[0]) * 100
        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=normalized_nav,
                mode='lines',
                name=f"{symbol}",
                line=dict(color=color, width=2),
                hovertemplate=f"<b>{symbol}</b><br>Date: %{{x}}<br>Normalized: %{{y:.2f}}%<extra></extra>"
            ),
            row=1, col=1
        )
        
        # Store data for other charts
        comparison_data.append({
            'symbol': symbol,
            'returns': metrics['profit_loss_percent'],
            'volatility': metrics['volatility'],
            'color': color,
            'sharpe_ratio': metrics['profit_loss_percent'] / metrics['volatility'] if metrics['volatility'] > 0 else 0
        })
        
        # 3. Rolling 30-day returns
        rolling_returns = data['Close_Display'].pct_change(30).rolling(window=30).mean() * 100
        rolling_returns_data[symbol] = {
            'dates': data.index,
            'returns': rolling_returns,
            'color': color
        }
    
    # 2. Volatility vs Returns scatter plot
    for fund in comparison_data:
        fig.add_trace(
            go.Scatter(
                x=[fund['volatility']],
                y=[fund['returns']],
                mode='markers+text',
                text=[fund['symbol']],
                textposition="top center",
                marker=dict(size=15, color=fund['color']),
                name=f"{fund['symbol']} Risk-Return",
                hovertemplate=f"<b>{fund['symbol']}</b><br>Volatility: %{{x:.2f}}%<br>Returns: %{{y:.2f}}%<br>Sharpe Ratio: {fund['sharpe_ratio']:.2f}<extra></extra>",
                showlegend=False
            ),
            row=1, col=2
        )
    
    # 3. Rolling returns
    for symbol, data in rolling_returns_data.items():
        fig.add_trace(
            go.Scatter(
                x=data['dates'],
                y=data['returns'],
                mode='lines',
                name=f"{symbol} Rolling",
                line=dict(color=data['color'], width=1.5),
                hovertemplate=f"<b>{symbol}</b><br>Date: %{{x}}<br>30-Day Return: %{{y:.2f}}%<extra></extra>",
                showlegend=False
            ),
            row=2, col=1
        )
    
    # 4. Risk-Return Profile (bar chart)
    symbols = [fund['symbol'] for fund in comparison_data]
    returns = [fund['returns'] for fund in comparison_data]
    volatilities = [fund['volatility'] for fund in comparison_data]
    colors_list = [fund['color'] for fund in comparison_data]
    
    fig.add_trace(
        go.Bar(
            x=symbols,
            y=returns,
            name='Returns %',
            marker_color=colors_list,
            hovertemplate="<b>%{x}</b><br>Returns: %{y:.2f}%<extra></extra>",
            showlegend=False
        ),
        row=2, col=2
    )
    
    # Update layout
    fig.update_layout(
        height=800,
        title_text="In-Depth Fund Comparison Analysis",
        title_x=0.5,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.1,
            xanchor="center",
            x=0.5
        )
    )
    
    # Update axes labels
    fig.update_xaxes(title_text="Date", row=1, col=1)
    fig.update_yaxes(title_text="Normalized NAV (%)", row=1, col=1)
    
    fig.update_xaxes(title_text="Volatility (%)", row=1, col=2)
    fig.update_yaxes(title_text="Total Returns (%)", row=1, col=2)
    
    fig.update_xaxes(title_text="Date", row=2, col=1)
    fig.update_yaxes(title_text="Rolling 30-Day Returns (%)", row=2, col=1)
    
    fig.update_xaxes(title_text="Funds", row=2, col=2)
    fig.update_yaxes(title_text="Returns (%)", row=2, col=2)
    
    return fig

def create_correlation_heatmap(funds_data):
    """
    Create correlation heatmap between funds
    """
    valid_funds = {k: v for k, v in funds_data.items() if v['metrics'] is not None}
    
    if len(valid_funds) < 2:
        return None
    
    # Prepare correlation data
    correlation_data = {}
    
    for symbol, fund_info in valid_funds.items():
        metrics = fund_info['metrics']
        data = metrics['data_with_returns']
        correlation_data[symbol] = data['Close'].pct_change().dropna()
    
    # Create correlation DataFrame
    correlation_df = pd.DataFrame(correlation_data)
    correlation_matrix = correlation_df.corr()
    
    # Create heatmap
    fig = go.Figure(data=go.Heatmap(
        z=correlation_matrix.values,
        x=correlation_matrix.columns,
        y=correlation_matrix.index,
        colorscale='RdBu',
        zmid=0,
        text=np.round(correlation_matrix.values, 2),
        texttemplate="%{text}",
        textfont={"size": 12},
        hovertemplate="<b>%{x} vs %{y}</b><br>Correlation: %{z:.3f}<extra></extra>"
    ))
    
    fig.update_layout(
        title="Fund Correlation Matrix",
        title_x=0.5,
        height=400,
        xaxis_title="",
        yaxis_title=""
    )
    
    return fig

def display_performance_summary(funds_data, investment_amount, currency_option):
    """
    Display performance summary table
    """
    summary_data = []
    
    for symbol, fund_info in funds_data.items():
        if fund_info['metrics'] is None:
            summary_data.append({
                'Symbol': symbol,
                'Fund Name': 'Error',
                'Initial Price': 'N/A',
                'Current Price': 'N/A',
                'Profit/Loss': 'N/A',
                'Return %': 'N/A',
                'Volatility %': 'N/A'
            })
        else:
            metrics = fund_info['metrics']
            summary_data.append({
                'Symbol': symbol,
                'Fund Name': fund_info['name'][:30] + '...' if len(fund_info['name']) > 30 else fund_info['name'],
                'Initial Price': format_currency(metrics['initial_price'], currency_option),
                'Current Price': format_currency(metrics['final_price'], currency_option),
                'Profit/Loss': format_currency(metrics['profit_loss'], currency_option),
                'Return %': f"{metrics['profit_loss_percent']:.2f}%",
                'Volatility %': f"{metrics['volatility']:.2f}%"
            })
    
    return pd.DataFrame(summary_data)

# Main application logic
if st.sidebar.button("Analyze Funds", type="primary"):
    if fund_input.strip():
        # Parse fund symbols
        fund_symbols = [symbol.strip().upper() for symbol in fund_input.strip().split('\n') if symbol.strip()]
        
        if fund_symbols:
            # Initialize progress bar
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            funds_data = {}
            total_funds = len(fund_symbols)
            
            # Fetch data for each fund
            for i, symbol in enumerate(fund_symbols):
                status_text.text(f"Fetching data for {symbol} from Groww...")
                progress_bar.progress((i + 1) / total_funds)
                
                # Use enhanced Groww integration with competitive analysis
                fund_result = get_fund_data_from_groww_with_comparison(symbol.lower())
                
                if fund_result and fund_result['data'] is not None:
                    # Convert Groww data format to the expected format for metrics calculation
                    df = fund_result['data'].copy()
                    df.set_index('date', inplace=True)
                    df['Close'] = df['nav']
                    df['Open'] = df['nav']
                    df['High'] = df['nav']
                    df['Low'] = df['nav']
                    df['Volume'] = 0
                    
                    metrics = calculate_performance_metrics(df, investment_amount, currency_option)
                    funds_data[symbol] = {
                        'name': f"{fund_result['name']} ({fund_result['fund_house']}) - {fund_result['source']}",
                        'metrics': metrics
                    }
                else:
                    st.error(f"Could not fetch data for '{symbol}' from Groww or fallback sources")
                    funds_data[symbol] = {
                        'name': 'Error',
                        'metrics': None
                    }
            
            # Clear progress indicators
            progress_bar.empty()
            status_text.empty()
            
            # Display results if we have valid data
            valid_funds = [symbol for symbol, data in funds_data.items() if data['metrics'] is not None]
            
            if valid_funds:
                st.success(f"Successfully analyzed {len(valid_funds)} fund(s)")
                
                # Display exchange rate info if using INR
                if "INR" in currency_option:
                    usd_to_inr = get_usd_to_inr_rate()
                    st.info(f"💱 Current exchange rate: 1 USD = ₹{usd_to_inr:.2f}")
                
                # Create and display performance chart
                st.subheader("📊 Performance Visualization")
                fig = create_performance_chart(funds_data, currency_option)
                st.plotly_chart(fig, use_container_width=True)
                
                # Add in-depth comparison section
                if len([f for f in funds_data.values() if f['metrics'] is not None]) >= 2:
                    st.markdown("---")
                    st.subheader("🔍 In-Depth Fund Comparison")
                    
                    # Create tabs for different comparison views
                    tab1, tab2, tab3 = st.tabs(["📊 Multi-Metric Analysis", "🌡️ Correlation Matrix", "📈 Performance Summary"])
                    
                    with tab1:
                        st.markdown("**Comprehensive comparison across multiple financial metrics:**")
                        comparison_chart = create_in_depth_comparison_chart(funds_data, currency_option)
                        if comparison_chart:
                            st.plotly_chart(comparison_chart, use_container_width=True)
                        
                        # Additional insights
                        st.markdown("**Chart Explanation:**")
                        st.markdown("""
                        - **Top Left**: Shows normalized NAV performance (all funds start at 100%)
                        - **Top Right**: Risk vs Return scatter plot (higher right = better performance)
                        - **Bottom Left**: Rolling 30-day returns showing momentum changes
                        - **Bottom Right**: Direct comparison of total returns across funds
                        """)
                    
                    with tab2:
                        st.markdown("**Fund correlation analysis - how similarly do funds move:**")
                        correlation_chart = create_correlation_heatmap(funds_data)
                        if correlation_chart:
                            st.plotly_chart(correlation_chart, use_container_width=True)
                            st.markdown("""
                            **Understanding Correlation:**
                            - **1.0** (Dark Red): Funds move identically
                            - **0.0** (White): No correlation
                            - **-1.0** (Dark Blue): Funds move in opposite directions
                            - Values closer to 0 indicate better diversification
                            """)
                    
                    with tab3:
                        st.markdown("**Detailed performance metrics for each fund:**")
                        summary_df = display_performance_summary(funds_data, investment_amount, currency_option)
                        
                        # Color code the dataframe
                        def color_profit_loss(val):
                            if val == 'N/A':
                                return ''
                            try:
                                # Extract numeric value
                                if '%' in val:
                                    num_val = float(val.replace('%', ''))
                                elif '$' in val or '₹' in val:
                                    num_val = float(val.replace('$', '').replace('₹', '').replace(',', ''))
                                else:
                                    return ''
                                
                                if num_val > 0:
                                    return 'color: green'
                                elif num_val < 0:
                                    return 'color: red'
                                else:
                                    return 'color: gray'
                            except:
                                return ''
                        
                        # Apply styling to profit/loss columns
                        styled_df = summary_df.style.applymap(color_profit_loss, subset=['Profit/Loss', 'Return %'])
                        st.dataframe(styled_df, use_container_width=True)
                else:
                    # Display performance summary for single fund
                    st.subheader("📋 Performance Summary")
                    summary_df = display_performance_summary(funds_data, investment_amount, currency_option)
                    
                    # Color code the dataframe
                    def color_profit_loss(val):
                        if val == 'N/A':
                            return ''
                        try:
                            # Extract numeric value
                            if '%' in val:
                                num_val = float(val.replace('%', ''))
                            elif '$' in val or '₹' in val:
                                num_val = float(val.replace('$', '').replace('₹', '').replace(',', ''))
                            else:
                                return ''
                            
                            if num_val > 0:
                                return 'color: green'
                            elif num_val < 0:
                                return 'color: red'
                            else:
                                return 'color: gray'
                        except:
                            return ''
                    
                    # Apply styling to profit/loss columns
                    styled_df = summary_df.style.applymap(color_profit_loss, subset=['Profit/Loss', 'Return %'])
                    st.dataframe(styled_df, use_container_width=True)
                
                # PDF Export Section
                st.markdown("---")
                st.subheader("📄 Export Report")
                
                col1, col2 = st.columns([2, 1])
                with col1:
                    st.markdown("Generate a comprehensive PDF report with performance analysis, charts, and detailed metrics for all funds.")
                
                with col2:
                    # Use session state to manage PDF generation
                    if 'pdf_generated' not in st.session_state:
                        st.session_state.pdf_generated = False
                        st.session_state.pdf_data = None
                        st.session_state.pdf_filename = None
                    
                    # Test PDF generation first
                    if st.button("🧪 Test PDF", type="secondary", use_container_width=True):
                        try:
                            with st.spinner("Testing PDF generation..."):
                                test_pdf = test_pdf_generation()
                                if test_pdf:
                                    st.success("PDF generation test successful!")
                                    st.download_button(
                                        label="Download Test PDF",
                                        data=test_pdf,
                                        file_name="test_report.pdf",
                                        mime="application/pdf"
                                    )
                                else:
                                    st.error("PDF generation test failed!")
                        except Exception as e:
                            st.error(f"Test failed: {str(e)}")
                    
                    if st.button("📄 Generate PDF Report", type="primary", use_container_width=True):
                        try:
                            with st.spinner("Generating PDF report..."):
                                # Get the summary_df 
                                summary_df = display_performance_summary(funds_data, investment_amount, currency_option)
                                
                                # Debug info
                                st.info(f"Processing {len(funds_data)} funds for PDF...")
                                
                                pdf_data = generate_pdf_report(funds_data, investment_amount, currency_option, summary_df)
                                
                                if pdf_data:
                                    # Store in session state
                                    current_time = datetime.now().strftime("%Y%m%d_%H%M%S")
                                    filename = f"mutual_fund_report_{current_time}.pdf"
                                    
                                    st.session_state.pdf_generated = True
                                    st.session_state.pdf_data = pdf_data
                                    st.session_state.pdf_filename = filename
                                    
                                    st.success("PDF report generated successfully!")
                                else:
                                    st.error("Failed to generate PDF - no data returned")
                                
                        except Exception as e:
                            st.error(f"Error generating PDF: {str(e)}")
                            import traceback
                            st.error(f"Details: {traceback.format_exc()}")
                    
                    # Show download button if PDF is generated
                    if st.session_state.pdf_generated and st.session_state.pdf_data:
                        st.download_button(
                            label="⬇️ Download PDF Report",
                            data=st.session_state.pdf_data,
                            file_name=st.session_state.pdf_filename,
                            mime="application/pdf",
                            type="primary",
                            use_container_width=True
                        )
                
                # Display detailed metrics for each fund
                st.subheader("📈 Detailed Analysis")
                
                for symbol, fund_info in funds_data.items():
                    if fund_info['metrics'] is not None:
                        metrics = fund_info['metrics']
                        
                        with st.expander(f"{symbol} - {fund_info['name']}", expanded=False):
                            col1, col2, col3, col4 = st.columns(4)
                            
                            with col1:
                                st.metric(
                                    "Investment Value",
                                    format_currency(metrics['current_value'], currency_option),
                                    format_currency(metrics['profit_loss'], currency_option)
                                )
                            
                            with col2:
                                st.metric(
                                    "Total Return",
                                    f"{metrics['profit_loss_percent']:.2f}%"
                                )
                            
                            with col3:
                                st.metric(
                                    "Shares Owned",
                                    f"{metrics['shares_purchased']:.4f}"
                                )
                            
                            with col4:
                                st.metric(
                                    "Volatility",
                                    f"{metrics['volatility']:.2f}%"
                                )
                            
                            # Additional details
                            st.markdown("**Price Range:**")
                            col1, col2 = st.columns(2)
                            with col1:
                                st.write(f"Highest: {format_currency(metrics['max_price'], currency_option)}")
                            with col2:
                                st.write(f"Lowest: {format_currency(metrics['min_price'], currency_option)}")
                
            else:
                st.error("No valid fund data could be retrieved. Please check your symbols and try again.")
        else:
            st.warning("Please enter at least one fund symbol.")
    else:
        st.warning("Please enter fund symbols to analyze.")

# Help section in sidebar
with st.sidebar:
    st.markdown("---")
    st.markdown("### 🔍 Help")
    st.markdown("""
    **How to use:**
    1. Enter fund company names or scheme names
    2. Set your investment amount in INR or USD
    3. Click 'Analyze Funds' to get real data
    
    **Supported Fund Companies:**
    - ICICI Prudential Mutual Fund
    - HDFC Mutual Fund  
    - Kotak Mahindra Mutual Fund
    - Nippon India Mutual Fund
    - Aditya Birla Sun Life Mutual Fund
    - SBI Mutual Fund
    - Axis Mutual Fund
    - And 1000+ other Indian mutual funds
    
    **Data Source:**
    - Real Indian mutual fund data from Groww platform
    - Live NAV data and historical performance
    - Comprehensive fund search across 1000+ schemes
    - Fallback to AMFI/MFAPI.in when needed
    
    **Smart Search Features:**
    - Typo-tolerant search (e.g., 'hdfcc' finds 'HDFC')
    - Fuzzy matching for fund names and companies
    - Multiple similar fund suggestions per search
    - Competitive analysis within same category
    - Category-wise fund comparison and ranking
    
    **Analysis Features:**
    - Real-time NAV data from Groww platform
    - 2-year historical performance tracking
    - Generate PDF reports with comprehensive analysis
    - Export detailed performance reports for offline use
    - Competitive fund recommendations by category
    """)

# Footer
st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: gray;'>"
    "📊 Indian Mutual Fund Performance Tracker | Data provided by Groww Platform"
    "</div>",
    unsafe_allow_html=True
)
