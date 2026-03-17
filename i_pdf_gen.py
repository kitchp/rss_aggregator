import json
import pandas as pd
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from datetime import datetime, timedelta
import os

def load_pdf_data():
    """Load the prepared PDF data from JSON files."""
    try:
        # Load priority brand overview (section 1)
        priority_brands = []
        try:
            with open('pdf_gen_data/priority_brand_overview.json', 'r') as f:
                content = f.read().strip()
                if content:  # Only process if file has content
                    for line in content.split('\n'):
                        if line.strip():
                            priority_brands.append(json.loads(line.strip()))
        except FileNotFoundError:
            print("⚠️  priority_brand_overview.json not found")
        except Exception as e:
            print(f"⚠️  Error reading priority_brand_overview.json: {e}")
        
        # Load brand overviews (sections 2 & 3)
        brand_overviews = []
        try:
            with open('pdf_gen_data/brand_overviews.json', 'r') as f:
                content = f.read().strip()
                if content:  # Only process if file has content
                    for line in content.split('\n'):
                        if line.strip():
                            brand_overviews.append(json.loads(line.strip()))
        except FileNotFoundError:
            print("⚠️  brand_overviews.json not found")
        except Exception as e:
            print(f"⚠️  Error reading brand_overviews.json: {e}")
        
        # Load source list for the sources section
        source_list = []
        try:
            with open('pdf_gen_data/source_list.json', 'r') as f:
                source_list = json.load(f)
        except FileNotFoundError:
            print("⚠️  source_list.json not found")
        except Exception as e:
            print(f"⚠️  Error reading source_list.json: {e}")
        
        return priority_brands, brand_overviews, source_list
        
    except Exception as e:
        print(f"Error loading PDF data: {e}")
        return [], [], []

def load_header_sources():
    """Load sources from filtered_emails.json for the header."""
    try:
        sources = set()
        with open('filtered_emails/filtered_emails.json', 'r') as f:
            filtered_data = json.load(f)
            for item in filtered_data:
                if 'source' in item:
                    sources.add(item['source'])
        
        return sorted(list(sources))
        
    except Exception as e:
        print(f"Error loading header sources: {e}")
        return []

def create_table_data(data):
    """Create table data for the specified columns."""
    table_data = [['Brand', 'Mention Type', 'Newsletter Name', 'Findings']]
    
    if not data:
        # If no data, add a row indicating no entries
        table_data.append(['No entries found', '', '', ''])
        return table_data
    
    for item in data:
        brand = item.get('brand_name', '')
        mention_type = item.get('mention_type', '')
        newsletter_name = item.get('newsletter_name', '')
        findings = item.get('final_findings', '')  # Use the original key
        
        # Wrap text for all columns
        wrapped_brand = wrap_text(brand, 20)  # Wrap at 20 characters for brand
        wrapped_mention_type = wrap_text(mention_type, 15)  # Wrap at 15 characters for mention type
        wrapped_newsletter_name = wrap_text(newsletter_name, 25)  # Wrap at 20 characters for newsletter name
        wrapped_findings = wrap_text(findings, 60)  # Wrap at 60 characters for findings
        
        table_data.append([wrapped_brand, wrapped_mention_type, wrapped_newsletter_name, wrapped_findings])
    
    return table_data

def wrap_text(text, width):
    """Wrap text to specified width."""
    if not text:
        return ""
    
    words = text.split()
    lines = []
    current_line = []
    
    for word in words:
        if len(' '.join(current_line + [word])) <= width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
    
    if current_line:
        lines.append(' '.join(current_line))
    
    return '\n'.join(lines)

def create_section_table(section_data, section_title, doc, styles):
    """Create a table for a specific section."""
    if not section_data:
        return None
    
    # Add section title
    title_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=12,
        textColor=colors.black,
        fontName='Helvetica-Bold',
        leftIndent=-5
    )
    title = Paragraph(section_title, title_style)
    
    # Create table data
    table_data = create_table_data(section_data)
    
    # Create table
    table = Table(table_data, colWidths=[1.3*inch, 1.2*inch, 1.5*inch, 3.5*inch])
    
    # Style the table
    table_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('WORDWRAP', (0, 0), (-1, -1), True),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),  # Make brand column (column 0) bold
    ])
    table.setStyle(table_style)
    
    return [title, table, Spacer(1, 20)]

def create_source_list(source_list, doc, styles):
    """Create a simple list for the source list."""
    if not source_list:
        return None
    
    # Add section title
    title_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading1'],
        fontSize=14,
        spaceAfter=5,
        textColor=colors.black,
        leftIndent=0
    )
    title = Paragraph("Monitored Newsletters", title_style)
    
    # Create list items
    list_items = []
    for source in sorted(source_list):
        list_style = ParagraphStyle(
            'ListItem',
            parent=styles['Normal'],
            fontSize=7.5, 
            spaceAfter=5,
            leftIndent=20,
            fontName='Helvetica-Oblique'
        )
        list_item = Paragraph(f"• {source}", list_style)
        list_items.append(list_item)
    
    return [title] + list_items + [Spacer(1, 20)]

def generate_pdf_report():
    """Generate the PDF report from prepared data."""
    print("Loading prepared PDF data...")
    priority_brands, brand_overviews, source_list = load_pdf_data()
    
    if not priority_brands and not brand_overviews:
        print("No data found!")
        return
    
    print(f"Loaded data:")
    print(f"   Priority brands: {len(priority_brands)}")
    print(f"   Brand overviews: {len(brand_overviews)}")
    print(f"   Sources: {len(source_list)}")
    
    # Create PDF document
    output_file = f"reports/brand_mentions_report_{datetime.now().strftime('%Y-%m-%d')}.pdf"
    os.makedirs('reports', exist_ok=True)
    
    doc = SimpleDocTemplate(output_file, pagesize=A4)
    styles = getSampleStyleSheet()
    
    # Add page numbers
    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica', 9)
        page_num = canvas.getPageNumber()
        text = f"Page {page_num}"
        canvas.drawRightString(doc.pagesize[0] - 30, 30, text)
        canvas.restoreState()
    
    doc.build = lambda story: SimpleDocTemplate.build(doc, story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    
    # Build the story
    story = []
    
    # Add title
    title_style = ParagraphStyle(
        'MainTitle',
        parent=styles['Heading1'],
        fontSize=20,
        spaceAfter=30,
        alignment=1,  # Center alignment
        textColor=colors.darkblue
    )
    title = Paragraph("Newsletter Mentions Report (RSS Aggregator)", title_style)
    story.append(title)
    
    # Get date range (current week)
    today = datetime.now()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    start_date = monday.strftime('%Y-%m-%d')
    end_date = sunday.strftime('%Y-%m-%d')
    
    # Add date range
    date_style = ParagraphStyle(
        'Date',
        parent=styles['Normal'],
        fontSize=12,
        spaceAfter=5,
        alignment=1
    )
    date_text = Paragraph(f"Date Range: {start_date} to {end_date}", date_style)
    story.append(date_text)
    
    # Load header sources from filtered_emails.json
    header_sources = load_header_sources()
    
    # Add sources
    sources_text = f"Sources: {', '.join(header_sources)}"
    sources_style = ParagraphStyle(
        'Sources',
        parent=styles['Normal'],
        fontSize=12,
        spaceAfter=10,
        alignment=1
    )
    sources = Paragraph(sources_text, sources_style)
    story.append(sources)
    story.append(Spacer(1, 20))
    
    # Add summary statistics
    summary_text = f"""
    <b>Summary:</b><br/>
    Priority brands: {len(priority_brands)}<br/>
    Other brand mentions: {len(brand_overviews)}<br/>
    Total newsletters monitored: {len(source_list)}
    """
    
    summary_style = ParagraphStyle(
        'Summary',
        parent=styles['Normal'],
        fontSize=9,
        spaceAfter=10,
        alignment=1,  # Center alignment
        leftIndent=20
    )
    summary = Paragraph(summary_text, summary_style)
    story.append(summary)
    story.append(Spacer(1, 20))
    
    # Add Section 1: Priority Brands
    if priority_brands:
        print("Processing priority brands...")
        section_elements = create_section_table(
            priority_brands, 
            "Priority Brands", 
            doc, 
            styles
        )
        if section_elements:
            story.extend(section_elements)
            story.append(PageBreak())
    
    # Add Section 2: Brand Overviews
    if brand_overviews:
        print("Processing brand overviews...")
        section_elements = create_section_table(
            brand_overviews, 
            "Brand Mentions", 
            doc, 
            styles
        )
        if section_elements:
            story.extend(section_elements)
            story.append(PageBreak())
    
    # Add Section 3: Source List
    if source_list:
        print("Processing source list...")
        source_elements = create_source_list(source_list, doc, styles)
        if source_elements:
            story.extend(source_elements)
    
    # Build PDF
    print("Generating PDF...")
    doc.build(story)
    
    print(f"PDF report generated successfully!")
    print(f"   Output: {output_file}")
    print(f"   Priority brands: {len(priority_brands)}")
    print(f"   Brand overviews: {len(brand_overviews)}")
    print(f"   Sources: {len(source_list)}")

if __name__ == "__main__":
    generate_pdf_report() 