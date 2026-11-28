"""
TruthLens AI - Enterprise Dark Theme Stylesheet
================================================
Design Direction: Linear, Perplexity, and Enterprise Research Systems.
Color Palette:
- Main background: #0B0B0C
- Secondary background: #121214
- Card background: #18181B
- Primary text: #F5F5F5
- Secondary text: #A1A1AA
- Borders: #29292E
- Success: subtle green (#34D399 / #062E1E)
- Warning: subtle amber (#FBBF24 / #2D1C04)
- Error: subtle red (#F87171 / #2E0808)
"""

def get_theme_css(theme: str = "dark") -> str:
    """
    Returns the enterprise dark mode CSS stylesheet.
    Maintains clean, accessible, linear-style aesthetics with zero neon/purple effects.
    """
    bg_main = "#0B0B0C"
    bg_sec = "#121214"
    bg_card = "#18181B"
    text_primary = "#F5F5F5"
    text_secondary = "#A1A1AA"
    text_muted = "#71717A"
    border_color = "#29292E"
    border_subtle = "#202024"

    return f"""
<style>
/* Clean Enterprise Fonts */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

/* Reset and Streamlit Chrome Sanitization */
#MainMenu {{ visibility: hidden !important; }}
header {{ visibility: hidden !important; }}
footer {{ visibility: hidden !important; }}
.stDeployButton {{ display: none !important; }}
[data-testid="stToolbar"] {{ display: none !important; }}
[data-testid="stDecoration"] {{ display: none !important; }}
[data-testid="stStatusWidget"] {{ display: none !important; }}

/* Canvas Base */
html, body, [class*="css"], .stApp {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
    background-color: {bg_main} !important;
    color: {text_primary} !important;
    -webkit-font-smoothing: antialiased;
}}

.stApp {{
    background-color: {bg_main} !important;
}}

/* Sidebar Styling for Research History */
section[data-testid="stSidebar"] {{
    background-color: {bg_sec} !important;
    border-right: 1px solid {border_color} !important;
}}

section[data-testid="stSidebar"] .block-container {{
    padding: 1.5rem 1rem !important;
}}

/* Content Container */
.block-container {{
    max-width: 980px !important;
    padding-top: 1.5rem !important;
    padding-bottom: 4rem !important;
    margin: 0 auto !important;
}}

/* Top Navigation Bar */
.navbar-container {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.75rem 0 1.25rem 0;
    border-bottom: 1px solid {border_color};
    margin-bottom: 2rem;
}}

.navbar-brand {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
}}

.navbar-brand-icon {{
    display: flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    background: #27272A;
    border: 1px solid #3F3F46;
    border-radius: 6px;
    color: #F5F5F5;
}}

.navbar-brand-name {{
    font-size: 0.95rem;
    font-weight: 600;
    letter-spacing: -0.01em;
    color: {text_primary};
}}

.navbar-tag {{
    font-size: 0.7rem;
    font-weight: 500;
    font-family: 'JetBrains Mono', monospace;
    background: #202024;
    color: {text_secondary};
    border: 1px solid {border_color};
    border-radius: 4px;
    padding: 0.15rem 0.45rem;
}}

.navbar-actions {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
}}

.navbar-pill {{
    font-size: 0.75rem;
    font-weight: 500;
    color: {text_muted};
    background: {bg_card};
    border: 1px solid {border_color};
    padding: 0.25rem 0.65rem;
    border-radius: 6px;
    font-family: 'JetBrains Mono', monospace;
}}

/* Hero Section */
.hero-wrapper {{
    padding: 1rem 0 2rem 0;
    text-align: left;
}}

.hero-heading {{
    font-size: 2.25rem;
    font-weight: 700;
    letter-spacing: -0.03em;
    color: {text_primary};
    line-height: 1.2;
    margin: 0 0 0.5rem 0;
}}

.hero-subtitle {{
    font-size: 1.05rem;
    color: {text_secondary};
    line-height: 1.5;
    max-width: 680px;
    margin: 0;
    font-weight: 400;
}}

/* Input Box Styling */
[data-testid="stTextArea"] textarea {{
    background-color: {bg_sec} !important;
    border: 1px solid {border_color} !important;
    border-radius: 8px !important;
    color: {text_primary} !important;
    font-size: 0.98rem !important;
    line-height: 1.55 !important;
    padding: 1rem !important;
    box-shadow: none !important;
    transition: border-color 0.15s ease !important;
}}

[data-testid="stTextArea"] textarea:focus {{
    border-color: #52525B !important;
    outline: none !important;
}}

[data-testid="stTextArea"] textarea::placeholder {{
    color: {text_muted} !important;
}}

/* Button Overrides */
.stButton > button[kind="primary"] {{
    background-color: #F4F4F5 !important;
    color: #09090B !important;
    border: 1px solid #E4E4E7 !important;
    border-radius: 6px !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    padding: 0.55rem 1.25rem !important;
    box-shadow: 0 1px 2px rgba(0,0,0,0.2) !important;
    transition: all 0.15s ease !important;
}}

.stButton > button[kind="primary"]:hover {{
    background-color: #E4E4E7 !important;
    border-color: #D4D4D8 !important;
}}

.stButton > button:not([kind="primary"]) {{
    background-color: {bg_card} !important;
    border: 1px solid {border_color} !important;
    color: {text_secondary} !important;
    border-radius: 6px !important;
    font-size: 0.84rem !important;
    font-weight: 500 !important;
    padding: 0.5rem 1rem !important;
    transition: all 0.15s ease !important;
}}

.stButton > button:not([kind="primary"]):hover {{
    background-color: #222226 !important;
    border-color: #3F3F46 !important;
    color: {text_primary} !important;
}}

/* Enterprise Agent Progress Grid */
.agent-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.75rem;
    margin: 1.5rem 0;
}}

@media (max-width: 768px) {{
    .agent-grid {{
        grid-template-columns: repeat(2, 1fr);
    }}
}}

@media (max-width: 480px) {{
    .agent-grid {{
        grid-template-columns: 1fr;
    }}
}}

.agent-card {{
    background: {bg_card};
    border: 1px solid {border_color};
    border-radius: 6px;
    padding: 0.85rem;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 105px;
}}

.agent-card.status-running {{
    border-color: #38BDF8;
    background: #0C1929;
}}

.agent-card.status-completed {{
    border-color: #065F46;
    background: #061B14;
}}

.agent-card.status-failed {{
    border-color: #7F1D1D;
    background: #1C0A0A;
}}

.agent-card.status-pending {{
    opacity: 0.65;
}}

.agent-card-header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.35rem;
}}

.agent-name {{
    font-size: 0.82rem;
    font-weight: 600;
    color: {text_primary};
}}

.agent-status-tag {{
    font-size: 0.68rem;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
    padding: 0.12rem 0.4rem;
    border-radius: 4px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}}

.tag-pending {{
    background: #202024;
    color: {text_muted};
    border: 1px solid {border_color};
}}

.tag-running {{
    background: #082F49;
    color: #38BDF8;
    border: 1px solid #0369A1;
}}

.tag-completed {{
    background: #062E1E;
    color: #34D399;
    border: 1px solid #064E3B;
}}

.tag-failed {{
    background: #2E0808;
    color: #F87171;
    border: 1px solid #7F1D1D;
}}

.agent-desc {{
    font-size: 0.74rem;
    color: {text_secondary};
    line-height: 1.4;
}}

/* Cards & Layout */
.card-section {{
    background: {bg_card};
    border: 1px solid {border_color};
    border-radius: 6px;
    padding: 1.25rem;
    margin-bottom: 1rem;
}}

.section-label {{
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: {text_muted};
    font-family: 'JetBrains Mono', monospace;
    margin-bottom: 0.45rem;
}}

/* Verdict Card */
.verdict-box {{
    background: {bg_card};
    border: 1px solid {border_color};
    border-radius: 6px;
    padding: 1.25rem;
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 1rem;
}}

.verdict-left {{
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
}}

.verdict-tag {{
    display: inline-block;
    padding: 0.35rem 0.85rem;
    font-size: 0.92rem;
    font-weight: 700;
    border-radius: 4px;
    letter-spacing: 0.02em;
    font-family: 'JetBrains Mono', monospace;
}}

.verdict-tag.true {{
    background: #062E1E;
    color: #34D399;
    border: 1px solid #064E3B;
}}

.verdict-tag.false {{
    background: #2E0808;
    color: #F87171;
    border: 1px solid #7F1D1D;
}}

.verdict-tag.mixed {{
    background: #2D1C04;
    color: #FBBF24;
    border: 1px solid #78350F;
}}

.verdict-tag.unverified {{
    background: #202024;
    color: {text_secondary};
    border: 1px solid {border_color};
}}

.verdict-score {{
    display: flex;
    align-items: baseline;
    gap: 0.4rem;
}}

.score-num {{
    font-size: 1.6rem;
    font-weight: 700;
    color: {text_primary};
    font-family: 'JetBrains Mono', monospace;
}}

.score-lbl {{
    font-size: 0.75rem;
    color: {text_muted};
    font-family: 'JetBrains Mono', monospace;
}}

/* Multi-Factor Confidence Grid */
.factor-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.65rem;
    margin: 0.85rem 0;
}}

@media (max-width: 640px) {{
    .factor-grid {{
        grid-template-columns: repeat(2, 1fr);
    }}
}}

.factor-item {{
    background: {bg_sec};
    border: 1px solid {border_subtle};
    border-radius: 4px;
    padding: 0.65rem 0.75rem;
}}

.factor-header {{
    font-size: 0.68rem;
    font-weight: 500;
    color: {text_muted};
    font-family: 'JetBrains Mono', monospace;
    text-transform: uppercase;
}}

.factor-val {{
    font-size: 1.1rem;
    font-weight: 700;
    color: {text_primary};
    font-family: 'JetBrains Mono', monospace;
    margin-top: 0.2rem;
}}

.factor-desc {{
    font-size: 0.68rem;
    color: {text_secondary};
    margin-top: 0.15rem;
}}

/* Evidence Items */
.evidence-entry {{
    background: {bg_sec};
    border: 1px solid {border_color};
    border-radius: 6px;
    padding: 1rem;
    margin-bottom: 0.65rem;
}}

.evidence-entry.supporting {{
    border-left: 3px solid #059669;
}}

.evidence-entry.opposing {{
    border-left: 3px solid #DC2626;
}}

.evidence-entry.context {{
    border-left: 3px solid #52525B;
}}

.evidence-title {{
    font-size: 0.9rem;
    font-weight: 600;
    color: {text_primary};
    text-decoration: none;
}}

.evidence-title:hover {{
    color: #38BDF8;
    text-decoration: underline;
}}

.evidence-meta {{
    font-size: 0.72rem;
    font-family: 'JetBrains Mono', monospace;
    color: {text_muted};
    margin: 0.3rem 0 0.5rem 0;
    display: flex;
    align-items: center;
    gap: 0.6rem;
    flex-wrap: wrap;
}}

.evidence-meta a {{
    color: {text_secondary};
    text-decoration: underline;
}}

.evidence-meta a:hover {{
    color: #38BDF8;
}}

.badge-trust {{
    color: #34D399;
    background: #062E1E;
    border: 1px solid #064E3B;
    padding: 0.05rem 0.35rem;
    border-radius: 3px;
    font-size: 0.66rem;
    font-weight: 600;
}}

.evidence-snippet {{
    font-size: 0.84rem;
    color: #D4D4D8;
    line-height: 1.5;
}}

/* Subclaim Card */
.subclaim-entry {{
    background: {bg_sec};
    border: 1px solid {border_color};
    border-radius: 6px;
    padding: 1rem;
    margin-bottom: 0.75rem;
}}

/* References List */
.ref-row {{
    background: {bg_sec};
    border: 1px solid {border_subtle};
    border-radius: 4px;
    padding: 0.65rem 0.85rem;
    margin-bottom: 0.45rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 0.82rem;
}}

.ref-row a {{
    color: {text_primary};
    text-decoration: none;
    font-weight: 500;
}}

.ref-row a:hover {{
    color: #38BDF8;
    text-decoration: underline;
}}

/* Terminal Logs */
.terminal-console {{
    background: #08080A;
    border: 1px solid {border_color};
    border-radius: 6px;
    padding: 0.85rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    color: #A1A1AA;
    line-height: 1.6;
    max-height: 280px;
    overflow-y: auto;
}}

/* Streamlit Tabs Customization */
.stTabs [data-baseweb="tab-list"] {{
    gap: 0.25rem;
    border-bottom: 1px solid {border_color} !important;
    background: transparent !important;
}}

.stTabs [data-baseweb="tab"] {{
    background: transparent !important;
    color: {text_muted} !important;
    font-weight: 500 !important;
    font-size: 0.86rem !important;
    padding: 0.5rem 0.85rem !important;
    border-radius: 0 !important;
    border: none !important;
}}

.stTabs [data-baseweb="tab"]:hover {{
    color: {text_primary} !important;
}}

.stTabs [aria-selected="true"] {{
    color: {text_primary} !important;
    border-bottom: 2px solid #F5F5F5 !important;
}}

/* History Sidebar Items */
.history-item {{
    background: {bg_card};
    border: 1px solid {border_color};
    border-radius: 6px;
    padding: 0.65rem 0.75rem;
    margin-bottom: 0.5rem;
    transition: border-color 0.15s ease;
}}

.history-item:hover {{
    border-color: #3F3F46;
}}

.history-query {{
    font-size: 0.8rem;
    font-weight: 500;
    color: {text_primary};
    line-height: 1.35;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}

.history-meta {{
    font-size: 0.68rem;
    color: {text_muted};
    font-family: 'JetBrains Mono', monospace;
    margin-top: 0.25rem;
}}
</style>
"""

DARK_THEME_CSS = get_theme_css("dark")
LIGHT_THEME_CSS = get_theme_css("dark")

__all__ = ["get_theme_css", "DARK_THEME_CSS", "LIGHT_THEME_CSS"]
