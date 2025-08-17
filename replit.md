# Mutual Fund Performance Tracker

## Overview

A Streamlit-based web application for tracking and visualizing mutual fund performance over the last 2 years. The application allows users to input multiple mutual fund symbols, specify investment amounts, and view comprehensive profit/loss analysis with interactive charts. Features PDF report generation, smart fuzzy search with typo tolerance, and competitive fund analysis within categories. Built for individual investors who want to monitor their mutual fund portfolio performance with intelligent search capabilities, competitive insights, and exportable reports.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

**Frontend Framework**: Streamlit-based single-page application with a sidebar for user inputs and main content area for data visualization.

**Data Visualization**: Plotly integration for interactive charts including:
- Line charts for performance tracking
- Subplots for comparative analysis  
- Express charts for quick visualizations
- In-depth comparison charts with normalized NAV performance
- Risk vs Return scatter plots with Sharpe ratio calculations
- Rolling 30-day returns analysis for momentum tracking
- Fund correlation matrix heatmaps for diversification insights

**Data Processing**: Pandas and NumPy for financial data manipulation and analysis calculations.

**Application Structure**: 
- Monolithic architecture with all logic in a single Python file
- Real-time data fetching and processing
- Responsive layout with wide page configuration
- Sidebar-based navigation for fund selection and parameters

**Data Flow**:
1. User inputs mutual fund symbols via text area
2. Investment amount specified through number input
3. Fixed 2-year analysis period (730 days from current date)
4. Real-time data fetching triggers visualization updates

**UI/UX Design**:
- Wide layout for better chart visibility
- Expandable sidebar for input controls
- Warning suppression for cleaner user experience
- Professional styling with financial market icons
- Tabbed interface for organized comparison viewing
- Session state management for PDF generation and downloads

## External Dependencies

**Financial Data Provider**: Groww Platform API integration for real-time Indian mutual fund data including live NAV, historical performance, and comprehensive fund search. Primary source with MFAPI.in/AMFI fallback for maximum coverage of 1000+ Indian mutual fund schemes. Replaced Yahoo Finance and MFAPI.in to provide direct access to Groww's authentic financial data.

**Visualization Libraries**:
- Plotly Graph Objects for advanced interactive charts
- Plotly Express for simplified chart creation
- Plotly Subplots for multi-panel visualizations

**Core Python Libraries**:
- Streamlit for web application framework
- Pandas for data manipulation and analysis
- NumPy for numerical computations
- DateTime for date range calculations and time-based operations

**Report Generation Libraries**:
- ReportLab for PDF document creation and formatting
- Matplotlib for static chart generation in PDF reports
- IO libraries for buffer management and file handling

**System Libraries**: Warnings module for error handling and user experience optimization.