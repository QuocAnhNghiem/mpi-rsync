#!/usr/bin/env python3
"""Build a concise, editorial-styled PDF report for Topic 7 (mpi-rsync) using WeasyPrint."""

from pathlib import Path
import weasyprint

REPORT_DIR = Path("/home/kali/mpi-rsync/latex/report")
ASSETS_DIR = Path("/home/kali/mpi-rsync/presentation/assets")
SHOTS_DIR = Path("/home/kali/mpi-rsync/screenshot")
OUT_HTML = REPORT_DIR / "report.html"
OUT_PDF = Path("/home/kali/mpi-rsync/output/report.pdf")

CSS = """
@page {
  size: A4;
  margin: 18mm 16mm 17mm 16mm;
  @top-left {
    content: "USTH ICT  ·  Distributed Systems Midterm";
    font-family: 'Lato', sans-serif;
    font-size: 8.2pt;
    color: #57606D;
    white-space: nowrap;
  }
  @top-right {
    content: "Topic 7  ·  mpi-rsync";
    font-family: 'Noto Sans Mono', monospace;
    font-size: 8.2pt;
    font-weight: 700;
    color: #1E4D8C;
    white-space: nowrap;
  }
  @bottom-left {
    content: "Ref: rsync.samba.org  ·  Open MPI 5.0.11 / C99";
    font-family: 'Noto Sans Mono', monospace;
    font-size: 7.8pt;
    color: #57606D;
    white-space: nowrap;
  }
  @bottom-right {
    content: "Page " counter(page) " / " counter(pages);
    font-family: 'Lato', sans-serif;
    font-size: 8.2pt;
    font-weight: 700;
    color: #171A1F;
    white-space: nowrap;
  }
}

@page cover {
  margin: 14mm 16mm 14mm 16mm;
  @top-left { content: none; }
  @top-right { content: none; }
  @bottom-left { content: none; }
  @bottom-right { content: none; }
}

* { box-sizing: border-box; }
body {
  font-family: 'Lato', sans-serif;
  font-size: 9.6pt;
  line-height: 1.44;
  color: #171A1F;
  margin: 0;
  padding: 0;
}

/* Cover Page */
.cover-page {
  page: cover;
  page-break-after: always;
  display: flex;
  flex-direction: column;
}
.cover-rule {
  height: 3.5pt;
  background: linear-gradient(90deg, #1E4D8C 0%, #0F6E66 65%, #B85A2A 100%);
  border-radius: 2pt;
  margin-bottom: 10pt;
}
.cover-uni-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 18pt;
}
.uni-name { font-size: 11.2pt; font-weight: 700; color: #171A1F; }
.uni-dept { font-size: 9.2pt; color: #57606D; margin-top: 1.5pt; }
.pills { margin-bottom: 10pt; }
.pill {
  display: inline-block;
  padding: 2.5pt 7pt;
  border-radius: 3pt;
  font-family: 'Noto Sans Mono', monospace;
  font-size: 7.8pt;
  font-weight: 700;
  margin-right: 5pt;
  letter-spacing: 0.3px;
}
.p-cobalt { background: #EBF1F8; color: #1E4D8C; border: 0.6pt solid #1E4D8C; }
.p-teal   { background: #E8F4F2; color: #0F6E66; border: 0.6pt solid #0F6E66; }
.p-terra  { background: #FAEEE7; color: #B85A2A; border: 0.6pt solid #B85A2A; }
.p-stone  { background: #F1EEE5; color: #171A1F; border: 0.6pt solid #D8D3C6; }

.cover-title {
  font-family: 'Liberation Serif', serif;
  font-size: 26pt;
  line-height: 1.12;
  font-weight: 700;
  color: #171A1F;
  margin: 4pt 0 5pt 0;
}
.cover-project {
  font-family: 'Noto Sans Mono', monospace;
  font-size: 15pt;
  font-weight: 700;
  color: #0F6E66;
  margin-bottom: 7pt;
}
.cover-sub {
  font-size: 10.6pt;
  color: #57606D;
  line-height: 1.42;
  margin-bottom: 12pt;
}

.meta-box {
  background: #F9F7F2;
  border: 0.8pt solid #D8D3C6;
  border-radius: 5pt;
  padding: 9pt 12pt;
  margin-bottom: 10pt;
}
.meta-grid {
  width: 100%;
  border-collapse: collapse;
  margin: 0;
}
.meta-grid td {
  border: none;
  padding: 2.5pt 4pt;
  font-size: 9.2pt;
  background: transparent;
}

.stat-strip {
  display: flex;
  gap: 8pt;
  margin-bottom: 11pt;
}
.stat-card {
  flex: 1;
  background: #FFFFFF;
  border: 0.8pt solid #D8D3C6;
  border-top: 2.5pt solid #1E4D8C;
  border-radius: 4pt;
  padding: 7pt 9pt;
}
.stat-card.teal { border-top-color: #0F6E66; }
.stat-card.terra { border-top-color: #B85A2A; }
.stat-num { font-family: 'Noto Sans Mono', monospace; font-size: 12.5pt; font-weight: 700; color: #171A1F; }
.stat-lbl { font-size: 8.2pt; color: #57606D; margin-top: 2pt; }

.cover-section-lbl {
  font-family: 'Noto Sans Mono', monospace;
  font-size: 8.4pt;
  font-weight: 700;
  color: #1E4D8C;
  letter-spacing: 0.4px;
  margin: 8pt 0 5pt 0;
  text-transform: uppercase;
}

/* Headings */
h2 {
  font-family: 'Liberation Serif', serif;
  font-size: 14.2pt;
  color: #1E4D8C;
  margin: 12pt 0 5pt 0;
  padding-bottom: 3pt;
  border-bottom: 1.4pt solid #0F6E66;
  page-break-after: avoid;
  break-after: avoid;
}
h2:first-child { margin-top: 0; }
h3 {
  font-family: 'Lato', sans-serif;
  font-size: 10.6pt;
  font-weight: 700;
  color: #171A1F;
  margin: 8.5pt 0 3.5pt 0;
  page-break-after: avoid;
  break-after: avoid;
}
p { margin: 0 0 5.5pt 0; }
ul, ol { margin: 2pt 0 6pt 0; padding-left: 15pt; }
li { margin-bottom: 2.5pt; }
code {
  font-family: 'Noto Sans Mono', monospace;
  font-size: 8.3pt;
  background: #F1EEE5;
  color: #171A1F;
  padding: 0.6pt 3pt;
  border-radius: 2pt;
}

/* Callout & Card Boxes */
.box {
  border-radius: 4pt;
  padding: 7.5pt 10pt;
  margin: 5.5pt 0 7pt 0;
  page-break-inside: avoid;
  break-inside: avoid;
}
.b-ivory { background: #F9F7F2; border: 0.7pt solid #D8D3C6; }
.b-cobalt { background: #EBF1F8; border: 0.7pt solid #B8CCE4; border-left: 3pt solid #1E4D8C; }
.b-teal { background: #E8F4F2; border: 0.7pt solid #B6DAD5; border-left: 3pt solid #0F6E66; }
.b-terra { background: #FAEEE7; border: 0.7pt solid #E9C5B3; border-left: 3pt solid #B85A2A; }
.b-dark {
  background: #171A1F;
  color: #F5F3EC;
  border-left: 3pt solid #B85A2A;
}
.b-dark code { background: #262B34; color: #8DD3CB; }
.box-title {
  font-family: 'Noto Sans Mono', monospace;
  font-size: 8.2pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.35px;
  display: block;
  margin-bottom: 3pt;
}

/* Code snippet */
pre {
  background: #171A1F;
  color: #F5F3EC;
  font-family: 'Noto Sans Mono', monospace;
  font-size: 7.9pt;
  line-height: 1.38;
  padding: 7pt 9.5pt;
  border-radius: 4pt;
  margin: 5pt 0 7pt 0;
  white-space: pre-wrap;
  page-break-inside: avoid;
  break-inside: avoid;
}
.c-kw { color: #7EB3FF; font-weight: 700; }
.c-cm { color: #8DD3CB; font-style: italic; }

/* Tables */
table.std {
  width: 100%;
  border-collapse: collapse;
  margin: 4pt 0 7pt 0;
  font-size: 8.7pt;
  page-break-inside: avoid;
  break-inside: avoid;
}
table.std th {
  background: #171A1F;
  color: #F5F3EC;
  text-align: left;
  font-weight: 700;
  padding: 4.5pt 6.5pt;
  border: 0.6pt solid #171A1F;
  font-size: 8.3pt;
}
table.std td {
  padding: 4pt 6.5pt;
  border: 0.6pt solid #D8D3C6;
  vertical-align: top;
}
table.std tr:nth-child(even) td { background: #FAF9F5; }
table.std tr.hi td { background: #EBF1F8; }
table.std tr.hi-teal td { background: #E8F4F2; }
table.std tr.hi-terra td { background: #FAEEE7; }
table.std tr.tot td { background: #F1EEE5; font-weight: 700; }
.num { text-align: right; font-family: 'Noto Sans Mono', monospace; }

/* Grids (CSS Table layout reliable in WeasyPrint) */
.two-col {
  display: table;
  table-layout: fixed;
  border-collapse: separate;
  border-spacing: 8pt 0;
  margin: 4pt -8pt 6pt -8pt;
  width: calc(100% + 16pt);
  page-break-inside: avoid;
  break-inside: avoid;
}
.col-half { display: table-cell; width: 50%; vertical-align: top; }
.col-56 { display: table-cell; width: 59%; vertical-align: top; }
.col-44 { display: table-cell; width: 41%; vertical-align: top; }

.grid-3 {
  display: table;
  table-layout: fixed;
  border-collapse: separate;
  border-spacing: 7pt 0;
  margin: 3pt -7pt 6pt -7pt;
  width: calc(100% + 14pt);
  page-break-inside: avoid;
  break-inside: avoid;
}
.nowrap { white-space: nowrap; }
.g3-card {
  display: table-cell;
  width: 33.33%;
  vertical-align: top;
  background: #FFFFFF;
  border: 0.7pt solid #D8D3C6;
  border-top: 2.5pt solid #1E4D8C;
  border-radius: 4pt;
  padding: 6.5pt 8pt;
  font-size: 8.5pt;
}
.g3-card.teal { border-top-color: #0F6E66; }
.g3-card.terra { border-top-color: #B85A2A; }
.g3-head {
  font-family: 'Noto Sans Mono', monospace;
  font-size: 7.8pt;
  font-weight: 700;
  margin-bottom: 4pt;
  display: block;
}

.formula-box {
  background: #171A1F;
  color: #F5F3EC;
  border: 0.9pt solid #0F6E66;
  border-radius: 4pt;
  padding: 6.5pt 10pt;
  margin: 4.5pt 0 6pt 0;
  font-family: 'Noto Sans Mono', monospace;
  font-size: 8.8pt;
  line-height: 1.45;
  text-align: center;
  page-break-inside: avoid;
  break-inside: avoid;
}
.f-hl { color: #8DD3CB; font-weight: 700; }

.fig-wrap {
  background: #F9F7F2;
  border: 0.7pt solid #D8D3C6;
  border-radius: 4pt;
  padding: 6pt 8pt;
  margin: 5pt 0 7pt 0;
  text-align: center;
  page-break-inside: avoid;
  break-inside: avoid;
}
.fig-cap {
  font-size: 8.1pt;
  color: #57606D;
  margin-top: 3.5pt;
  text-align: left;
}

.demo-card {
  display: table-cell;
  width: 33.33%;
  vertical-align: top;
  background: #F9F7F2;
  border: 0.7pt solid #D8D3C6;
  border-radius: 4pt;
  padding: 5pt;
}
.demo-card img {
  width: 100%;
  height: auto;
  border-radius: 2.5pt;
  display: block;
  border: 0.5pt solid #D8D3C6;
}
.demo-cap {
  font-size: 7.8pt;
  line-height: 1.32;
  margin-top: 4pt;
  color: #171A1F;
}

.refs {
  font-size: 8.2pt;
  color: #57606D;
  line-height: 1.4;
  border-top: 0.6pt solid #D8D3C6;
  padding-top: 5pt;
  margin-top: 6pt;
}
"""

PROTO_SVG = """
<div class="fig-wrap">
  <div style="display:flex;gap:8pt;align-items:center;">
    <!-- Left SVG: Star Topology -->
    <div style="flex:0.35;">
      <svg viewBox="0 0 215 190" style="width:100%;height:auto;display:block;">
        <rect x="38" y="8" width="138" height="44" rx="5" fill="#EBF1F8" stroke="#1E4D8C" stroke-width="1.3"/>
        <text x="107" y="24" text-anchor="middle" font-family="Lato" font-size="10.5" font-weight="700" fill="#1E4D8C">Rank 0 · Sender</text>
        <text x="107" y="40" text-anchor="middle" font-family="Lato" font-size="8.8" fill="#171A1F">Manifest + SigTable + Encoder</text>

        <line x1="107" y1="52" x2="107" y2="75" stroke="#171A1F" stroke-width="1.2"/>
        <line x1="48" y1="75" x2="165" y2="75" stroke="#171A1F" stroke-width="1.2"/>
        <line x1="48" y1="75" x2="48" y2="100" stroke="#0F6E66" stroke-width="1.2"/>
        <polygon points="44,96 52,96 48,103" fill="#0F6E66"/>
        <line x1="165" y1="75" x2="165" y2="100" stroke="#0F6E66" stroke-width="1.2"/>
        <polygon points="161,96 169,96 165,103" fill="#0F6E66"/>
        <rect x="65" y="61" width="84" height="12" fill="#F9F7F2"/>
        <text x="107" y="70" text-anchor="middle" font-family="Noto Sans Mono" font-size="7.6" font-weight="700" fill="#57606D">MPI_Bcast + P2P</text>

        <rect x="6" y="104" width="90" height="44" rx="4" fill="#E8F4F2" stroke="#0F6E66" stroke-width="1.1"/>
        <text x="51" y="121" text-anchor="middle" font-family="Lato" font-size="9.5" font-weight="700" fill="#0F6E66">Rank 1 · Recv</text>
        <text x="51" y="136" text-anchor="middle" font-family="Lato" font-size="8.2" fill="#171A1F">Own basis &amp; rename</text>

        <rect x="118" y="104" width="91" height="44" rx="4" fill="#E8F4F2" stroke="#0F6E66" stroke-width="1.1"/>
        <text x="163" y="121" text-anchor="middle" font-family="Lato" font-size="9.5" font-weight="700" fill="#0F6E66">Rank N-1 · Recv</text>
        <text x="163" y="136" text-anchor="middle" font-family="Lato" font-size="8.2" fill="#171A1F">Independent (%r)</text>

        <text x="107" y="170" text-anchor="middle" font-family="Lato" font-size="8.5" font-weight="700" fill="#57606D">(a) Star Fan-Out Topology</text>
      </svg>
    </div>
    <!-- Right SVG: 4-Phase Sequence Diagram with Symmetric Barrier -->
    <div style="flex:0.65;border-left:0.7pt solid #D8D3C6;padding-left:8pt;">
      <svg viewBox="0 0 430 190" style="width:100%;height:auto;display:block;">
        <rect x="28" y="5" width="92" height="20" rx="3" fill="#1E4D8C"/>
        <text x="74" y="18" text-anchor="middle" font-family="Lato" font-size="9" font-weight="700" fill="#F5F3EC">Rank 0 (Sender)</text>
        <rect x="308" y="5" width="96" height="20" rx="3" fill="#0F6E66"/>
        <text x="356" y="18" text-anchor="middle" font-family="Lato" font-size="9" font-weight="700" fill="#F5F3EC">Rank r (Receiver)</text>

        <line x1="74" y1="25" x2="74" y2="173" stroke="#D8D3C6" stroke-width="1.1" stroke-dasharray="3,2"/>
        <line x1="356" y1="25" x2="356" y2="173" stroke="#D8D3C6" stroke-width="1.1" stroke-dasharray="3,2"/>

        <!-- 1. Bcast -->
        <text x="215" y="40" text-anchor="middle" font-family="Lato" font-size="8.3" font-weight="700" fill="#1E4D8C">Phase 1 · MPI_Bcast(SyncConfig + sorted Manifest)</text>
        <line x1="74" y1="44" x2="350" y2="44" stroke="#1E4D8C" stroke-width="1.3"/>
        <polygon points="348,41 356,44 348,47" fill="#1E4D8C"/>

        <!-- 2. Decision -->
        <text x="215" y="59" text-anchor="middle" font-family="Lato" font-size="8.3" font-weight="700" fill="#0F6E66">Phase 2 · File decision: SKIP / FULL / DELTA (TAG 30)</text>
        <line x1="80" y1="63" x2="356" y2="63" stroke="#0F6E66" stroke-width="1.3"/>
        <polygon points="82,60 74,63 82,66" fill="#0F6E66"/>

        <!-- 2b. Signatures -->
        <text x="215" y="78" text-anchor="middle" font-family="Lato" font-size="8.3" font-weight="700" fill="#B85A2A">If DELTA · BlockSig[] array of 4 KiB blocks (TAG 40)</text>
        <line x1="80" y1="82" x2="356" y2="82" stroke="#B85A2A" stroke-width="1.3"/>
        <polygon points="82,79 74,82 82,85" fill="#B85A2A"/>

        <!-- 3. Stream -->
        <text x="215" y="97" text-anchor="middle" font-family="Lato" font-size="8.3" font-weight="700" fill="#1E4D8C">Phase 3 · 64 KiB stream or MATCH/LITERAL/END + SHA-256</text>
        <line x1="74" y1="101" x2="350" y2="101" stroke="#1E4D8C" stroke-width="1.3"/>
        <polygon points="348,98 356,101 348,104" fill="#1E4D8C"/>

        <!-- 4. Verify -->
        <text x="215" y="116" text-anchor="middle" font-family="Lato" font-size="8.3" font-weight="700" fill="#0F6E66">Phase 4 · SHA-256 status -> atomic rename() (TAG 70)</text>
        <line x1="80" y1="120" x2="356" y2="120" stroke="#0F6E66" stroke-width="1.3"/>
        <polygon points="82,117 74,120 82,123" fill="#0F6E66"/>

        <!-- Local delete pill -->
        <rect x="266" y="125" width="112" height="13" rx="2.5" fill="#FAEEE7" stroke="#B85A2A" stroke-width="0.7"/>
        <text x="322" y="134" text-anchor="middle" font-family="Lato" font-size="7.6" font-weight="700" fill="#B85A2A">Local on Rank r: --delete</text>

        <!-- Symmetric horizontal Barrier bar -->
        <text x="190" y="146" text-anchor="middle" font-family="Lato" font-size="8.3" font-weight="700" fill="#171A1F">Collective · MPI_Barrier(MPI_COMM_WORLD)</text>
        <line x1="74" y1="150" x2="356" y2="150" stroke="#171A1F" stroke-width="1.2"/>
        <line x1="74" y1="153" x2="356" y2="153" stroke="#171A1F" stroke-width="1.2"/>
        <rect x="70" y="147" width="7" height="9" fill="#171A1F"/>
        <rect x="353" y="147" width="7" height="9" fill="#171A1F"/>

        <!-- Summary -->
        <text x="215" y="167" text-anchor="middle" font-family="Lato" font-size="8.1" font-weight="700" fill="#57606D">Summary · SyncStats counters &amp; elapsed ms (TAG 80)</text>
        <line x1="80" y1="171" x2="356" y2="171" stroke="#57606D" stroke-width="1.2"/>
        <polygon points="82,168 74,171 82,174" fill="#57606D"/>

        <text x="215" y="185" text-anchor="middle" font-family="Lato" font-size="8.5" font-weight="700" fill="#57606D">(b) Four-Phase Message Exchange &amp; Symmetric Barrier</text>
      </svg>
    </div>
  </div>
  <div class="fig-cap"><b>Figure 1:</b> Star fan-out topology and deadlock-free four-phase protocol (tags <code>10–80</code>). Optional <code>--delete</code> executes locally on Receiver <code>r</code> before both sides enter the symmetric <code>MPI_Barrier</code>.</div>
</div>
"""


def build_html() -> str:
    chart_uri = (ASSETS_DIR / "benchmark_chart.png").as_uri()
    d1_uri = (SHOTS_DIR / "demo_1_full.png").as_uri()
    d2_uri = (SHOTS_DIR / "demo_2_skip.png").as_uri()
    d3_uri = (SHOTS_DIR / "demo_3_delta.png").as_uri()

    template = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Topic 7 · mpi-rsync Midterm Report</title>
<style>{CSS}</style>
</head>
<body>

<!-- ==================== COVER PAGE ==================== -->
<div class="cover-page">
  <div class="cover-rule"></div>
  <div class="cover-uni-row">
    <div>
      <div class="uni-name">University of Science and Technology of Hanoi (USTH)</div>
      <div class="uni-dept">Department of Information and Communication Technology (ICT)</div>
    </div>
    <div style="text-align:right;">
      <span class="pill p-cobalt" style="margin-right:0;">TOPIC 7</span>
      <div style="font-size:8.2pt;color:#57606D;margin-top:3pt;">Distributed Systems Midterm</div>
    </div>
  </div>

  <div class="pills">
    <span class="pill p-cobalt">C99 + OPEN MPI 5.0.11</span>
    <span class="pill p-teal">RSYNC DELTA ALGORITHM</span>
    <span class="pill p-terra">ATOMIC COMMIT</span>
  </div>

  <div class="cover-title">File Synchronization Software over MPI</div>
  <div class="cover-project">mpi-rsync</div>
  <div class="cover-sub">
    A one-way file and nested-directory delta synchronizer written in strict C99 over MPI &mdash;
    cutting transferred payload by 93&ndash;98% using <i>O(1)</i> rolling checksums, built-in SHA-256 checks, and POSIX atomic <code>rename()</code>.
  </div>

  <div class="meta-box">
    <table class="meta-grid">
      <tr>
        <td style="width:52%;"><b>Course:</b> Distributed Systems Midterm Project</td>
        <td style="width:48%;"><b>Lecturer:</b> Tr&#7847;n Giang S&#417;n</td>
      </tr>
      <tr>
        <td><b>Design Reference:</b> <code>rsync.samba.org</code></td>
        <td><b>Compiler Check:</b> <code>mpicc -std=c99 -Werror</code> (0 warnings)</td>
      </tr>
      <tr>
        <td><b>Synchronization Scope:</b> 1 Sender (Rank 0) &rarr; N-1 Receivers</td>
        <td><b>Platform Tested:</b> Open MPI 5.0.11 &amp; Mock MPI harness</td>
      </tr>
    </table>
  </div>

  <div class="stat-strip">
    <div class="stat-card">
      <div class="stat-num">93.2% &ndash; 97.7%</div>
      <div class="stat-lbl">MPI payload saved (1&ndash;32 MiB, 1% &amp; 5% edit)</div>
    </div>
    <div class="stat-card teal">
      <div class="stat-num">11 / 11 Tests</div>
      <div class="stat-lbl">Integration scenarios verified via <code>cmp / diff -r</code></div>
    </div>
    <div class="stat-card terra">
      <div class="stat-num">30,292 B vs 1.05 MB</div>
      <div class="stat-lbl">Exact 1 MiB (1% edit) byte-budget match</div>
    </div>
  </div>

  <div class="box b-cobalt">
    <span class="box-title" style="color:#1E4D8C;">Executive Summary</span>
    Naively copying a large file after a tiny edit wastes network bandwidth. In <code>mpi-rsync</code>, Rank&nbsp;0 broadcasts a sorted manifest once, then each receiver inspects its own copy per file and picks <code>ACTION_SKIP</code> (matching metadata/hash), <code>ACTION_FULL</code> (missing/small file), or <code>ACTION_DELTA</code> (sending compact 44&nbsp;B signatures per 4&nbsp;KiB block). Rank&nbsp;0 locates matching blocks even when insertions shift offsets via an <i>O(1)</i> rolling checksum, confirms hits with FIPS SHA-256, and receivers commit atomically via temporary <code>mkstemp()</code> staging + <code>fsync()</code> + <code>rename()</code>.
  </div>

  <div class="cover-section-lbl">Project Team &amp; Module Ownership (6 Members &middot; Topic 7)</div>
  <table class="std">
    <thead>
      <tr>
        <th style="width:5%;">#</th>
        <th style="width:27%;">Full Name</th>
        <th style="width:14%;">Student ID</th>
        <th style="width:24%;">Owned Module</th>
        <th style="width:30%;">Defense Focus</th>
      </tr>
    </thead>
    <tbody>
      <tr class="hi">
        <td>1</td>
        <td><b>Nghi&ecirc;m Tr&#7885;ng Qu&#7889;c Anh</b> <small>(Leader)</small></td>
        <td><code>23BA14004</code></td>
        <td><code>app/main.c</code>, <code>protocol.h</code></td>
        <td>Problem framing, MPI vs RPC/Sockets, CLI</td>
      </tr>
      <tr>
        <td>2</td>
        <td><b>Nguy&#7877;n Trung Hi&#7871;u</b></td>
        <td><code>22BA13138</code></td>
        <td><code>net/mpi_io.c</code>, <code>app/sync.c</code></td>
        <td>4-phase protocol, tags &amp; deadlock rules</td>
      </tr>
      <tr>
        <td>3</td>
        <td><b>D&#432;&#417;ng &#272;&#236;nh Phong</b></td>
        <td><code>23BA14228</code></td>
        <td><code>algo/hash.c</code></td>
        <td>Skip/Full/Delta, <i>O(1)</i> rolling &amp; SHA-256</td>
      </tr>
      <tr>
        <td>4</td>
        <td><b>&#272;&#7863;ng Gia Ph&uacute;c</b></td>
        <td><code>23BA14231</code></td>
        <td><code>algo/delta.c</code></td>
        <td>1-byte sliding window &amp; file rebuild</td>
      </tr>
      <tr>
        <td>5</td>
        <td><b>Nguy&#7877;n Minh Quang</b></td>
        <td><code>23BA14243</code></td>
        <td><code>fs/files.c</code></td>
        <td>Manifest walk, <code>mkstemp</code>, atomic <code>rename</code></td>
      </tr>
      <tr>
        <td>6</td>
        <td><b>Nguy&#7877;n Ti&#7871;n &#272;&#7841;t</b></td>
        <td><code>22BA13066</code></td>
        <td><code>tests/</code>, Docker</td>
        <td>11 E2E scenarios, byte budget &amp; limits</td>
      </tr>
    </tbody>
  </table>
</div>

<!-- ==================== SECTION 1 ==================== -->
<h2>1. Problem Statement, Scope &amp; Transport Choice</h2>

<h3>1.1 Why Copying Whole Files Wastes Bandwidth</h3>
<p>Suppose Rank&nbsp;0 (Sender) holds an updated 1&nbsp;MiB file where only <b>4 bytes</b> were inserted at offset&nbsp;0, while Rank&nbsp;1 (Receiver) still holds the original copy. A standard copy resends all <b>1,048,580 bytes</b> across the network, even though 99.99% of bytes already exist on the receiver (merely shifted by 4 bytes). Using <code>mpi-rsync</code>, the receiver cuts its old basis into <b>4&nbsp;KiB blocks</b> and sends compact 44-byte IDs to Rank&nbsp;0. Rank&nbsp;0 scans the new file with a sliding window, reuses every matched block by index, and sends only changed bytes plus match commands &mdash; cutting payload by <b>93&ndash;98%</b>.</p>

<h3>1.2 Project Scope</h3>
<p>Rank&nbsp;0 synchronizes either a single file or a nested folder tree <b>one way</b> to <i>N</i>&minus;1 destinations (<code>N &ge; 2</code>). The codebase is 100% C99 over MPI with self-contained SHA-256 (zero OpenSSL dependency), preserves permission bits (<code>0777</code>) and modification times (<code>mtime_sec</code>), and supports flags <code>-b N</code> (256&ndash;65,536&nbsp;B block size), <code>--checksum</code>, <code>--full-only</code>, <code>--delete</code>, <code>--dry-run</code>, <code>-v</code>, and per-rank output templates (<code>%r</code>). Symbolic links, FIFOs, and special devices are skipped cleanly with a warning.</p>

<h3>1.3 Mapping to Distributed Systems &amp; Why MPI</h3>
<p>Core course mechanisms appear directly in the design: <b>Communication</b> via explicit typed MPI messages, <b>Naming</b> via relative manifest paths across heterogeneous filesystems, <b>Coordination</b> via per-file decisions and a collective barrier, and <b>Consistency</b> via local per-file atomic renames.</p>

<table class="std">
  <thead>
    <tr>
      <th style="width:18%;">Transport</th>
      <th style="width:32%;">Addressing &amp; Abstraction</th>
      <th style="width:50%;">Trade-off for Topic 7</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><b>TCP Socket</b></td>
      <td>Unstructured byte stream (IP:port)</td>
      <td>Requires manual message framing, partial read/write loops, and multi-peer connection handling.</td>
    </tr>
    <tr>
      <td><b>RPC</b></td>
      <td>Remote procedure calls</td>
      <td>Clean for short control calls, but bulk binary file streaming relies on external framework support.</td>
    </tr>
    <tr class="hi">
      <td><b>MPI (Chosen)</b></td>
      <td><b>Ranked peers + message tags</b></td>
      <td><b>Launches multi-node ranks automatically, isolates phases by tag, and shares metadata via one-shot <code>MPI_Bcast</code>.</b></td>
    </tr>
  </tbody>
</table>

<!-- ==================== SECTION 2 ==================== -->
<h2>2. System Architecture &amp; Four-Phase MPI Protocol</h2>

<h3>2.1 Clean Four-Module Structure (<code>source/</code>)</h3>
<table class="std">
  <thead>
    <tr>
      <th style="width:18%;">Module</th>
      <th style="width:27%;">Source Files</th>
      <th style="width:55%;">Core Responsibility</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>source/app/</code></td>
      <td><code>main.c</code>, <code>protocol.h</code>, <code>sync.c</code></td>
      <td>CLI parsing, <code>%r</code> expansion, wire tags/structs, sender &amp; receiver state machines.</td>
    </tr>
    <tr>
      <td><code>source/algo/</code></td>
      <td><code>hash.c</code>, <code>delta.c</code></td>
      <td><i>O(1)</i> rolling Adler-32, built-in FIPS SHA-256, SigTable lookup, streaming delta encoder.</td>
    </tr>
    <tr>
      <td><code>source/net/</code></td>
      <td><code>mpi_io.c</code></td>
      <td>Chunked <code>MPI_Send</code>/<code>MPI_Recv</code>/<code>MPI_Bcast</code> wrappers + exact payload byte accounting.</td>
    </tr>
    <tr>
      <td><code>source/fs/</code></td>
      <td><code>files.c</code></td>
      <td>Sorted manifest scan, exclusive <code>mkstemp()</code>, <code>fsync()</code>, atomic <code>rename()</code>, deepest-first <code>--delete</code>.</td>
    </tr>
  </tbody>
</table>

<h3>2.2 Star Fan-Out &amp; Four-Phase Synchronization</h3>
<ol>
  <li><b>Phase 1 &mdash; Metadata Broadcast:</b> Rank&nbsp;0 scans and sorts the source tree, then broadcasts <code>SyncConfig</code> and the sorted <code>ManifestEntry[]</code> array to all ranks in one <code>MPI_Bcast</code>.</li>
  <li><b>Phase 2 &mdash; Per-File Decision:</b> Each receiver independently checks its local basis and replies with <code>SKIP</code>, <code>FULL</code>, or <code>DELTA</code> (plus its <code>BlockSig[]</code> array if delta is chosen).</li>
  <li><b>Phase 3 &mdash; Data Transfer:</b> Rank&nbsp;0 streams raw 64&nbsp;KiB chunks (<code>FULL</code>) or <code>MATCH</code>/<code>LITERAL</code>/<code>END</code> instructions (<code>DELTA</code>), followed by the reference SHA-256 digest. Skipped files transfer zero file bytes.</li>
  <li><b>Phase 4 &mdash; Commit, Local Cleanup &amp; Barrier:</b> Receiver verifies SHA-256, reports <code>TAG_VERIFY</code>, and atomically swaps via <code>rename()</code>. If <code>--delete</code> is enabled (with 0 verify errors), Receiver deletes stale entries <i>locally</i> before all ranks synchronize at <code>MPI_Barrier(MPI_COMM_WORLD)</code> and send <code>SyncStats</code>.</li>
</ol>

{PROTO_SVG}

<h3>2.3 Wire Contract &amp; Deadlock Prevention</h3>
<div class="box b-dark">
  <span class="box-title" style="color:#F2A379;">Key Rule: Do MPI Tags Prevent Deadlock?</span>
  No. Tags (<code>10–80</code>) only label message types. If Receiver sends <code>ACTION_FULL</code> while Sender calls <code>MPI_Recv</code> expecting <code>BlockSig[]</code>, both hang forever. Deadlock safety comes strictly from symmetrical branching on <code>ACTION_*</code> and identical collective call order (<code>MPI_Bcast</code>, <code>MPI_Barrier</code>).
</div>

<table class="std">
  <thead>
    <tr>
      <th style="width:7%;">Tag</th>
      <th style="width:20%;">Identifier</th>
      <th style="width:22%;">Wire Direction &amp; Payload</th>
      <th style="width:17%;">Struct (Bytes)</th>
      <th style="width:34%;">Fixed-Width Fields (Raw <code>MPI_BYTE</code>)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="num">10</td><td><code>TAG_CONFIG</code></td><td>Turn signal (config via Bcast)</td>
      <td><code>SyncConfig</code> (28 B)</td><td><code>7&times;u32</code>: <code>block_size</code>, flags, <code>is_single_file</code></td>
    </tr>
    <tr>
      <td class="num">20</td><td><code>TAG_MANIFEST</code></td><td>Reserved (sent via Bcast)</td>
      <td><code>ManifestEntry</code> (568 B)</td><td><code>rel_path[512]</code>, <code>is_dir</code>, <code>mode</code>, <code>size</code>, <code>mtime</code>, <code>sha256[32]</code></td>
    </tr>
    <tr>
      <td class="num">30</td><td><code>TAG_DECISION</code></td><td>R&rarr;S: <code>SKIP/FULL/DELTA</code></td>
      <td><code>BlockSig</code> (44 B)</td><td><code>u32 idx, len, weak</code> + <code>u8 sha256[32]</code></td>
    </tr>
    <tr>
      <td class="num">40</td><td><code>TAG_SIGNATURES</code></td><td>R&rarr;S: Count + <code>BlockSig[]</code></td>
      <td><code>DeltaOpHeader</code> (8 B)</td><td><code>u32 op_type</code> (MATCH/LITERAL/END) + <code>u32 value</code></td>
    </tr>
    <tr>
      <td class="num">50&ndash;60</td><td><code>TAG_FULL/DELTA</code></td><td>S&rarr;R: 64&nbsp;KiB chunks / ops</td>
      <td><code>SyncStats</code></td><td>Rank, file counters, bytes sent/recv, <code>elapsed_sec</code></td>
    </tr>
    <tr>
      <td class="num">70&ndash;80</td><td><code>TAG_VERIFY/STATS</code></td><td>R&rarr;S: SHA-256 OK &amp; stats</td>
      <td><code>Assumption</code></td><td>Raw structs require matching cluster endianness/ABI</td>
    </tr>
  </tbody>
</table>

<!-- ==================== SECTION 3 ==================== -->
<h2>3. Core Algorithms &amp; Atomic Safety</h2>

<h3>3.1 Receiver Decision Logic (<code>choose_action</code>)</h3>
<table class="std">
  <thead>
    <tr>
      <th style="width:20%;">Decision Mode</th>
      <th style="width:43%;">Trigger Condition on Receiver</th>
      <th style="width:37%;">Network Payload Cost</th>
    </tr>
  </thead>
  <tbody>
    <tr class="hi-teal">
      <td><b><code>ACTION_SKIP</code></b></td>
      <td>Local size &amp; <code>mtime_sec</code> match (or SHA-256 with <code>--checksum</code>)</td>
      <td><b>0 file bytes</b>; restores mode bits if drifted.</td>
    </tr>
    <tr class="hi">
      <td><b><code>ACTION_FULL</code></b></td>
      <td>Destination missing, <code>--full-only</code>, or file size &lt; <code>2*block_size</code></td>
      <td>Streams entire source file in 64&nbsp;KiB chunks.</td>
    </tr>
    <tr class="hi-terra">
      <td><b><code>ACTION_DELTA</code></b></td>
      <td>Basis &amp; source both &ge; <code>2*block_size</code> (8&nbsp;KiB) and differ</td>
      <td>Sends 44&nbsp;B/block signatures &rarr; streams changed ops only.</td>
    </tr>
  </tbody>
</table>

<h3>3.2 Two-Level Checksum &amp; O(1) Sliding Window</h3>
<p>To recover reusable blocks even when insertions shift offsets, <code>mpi-rsync</code> pairs a fast 32-bit <b>Adler-32 variant</b> (<i>M</i> = 2<sup>16</sup> = 65,536) with a <b>built-in FIPS 180-4 SHA-256</b> check. When sliding the <i>L</i>-byte window 1&nbsp;byte forward (dropping <i>x</i><sub>out</sub>, adding <i>x</i><sub>in</sub>), updating components (<i>a</i>, <i>b</i>) costs strictly <b>constant <i>O(1)</i> time</b> regardless of <i>L</i>:</p>

<div class="formula-box">
  <span class="f-hl">a' = (a &minus; x_out + x_in) mod 2<sup>16</sup></span> &nbsp;&nbsp;|&nbsp;&nbsp;
  <span class="f-hl">b' = (b &minus; L&middot;x_out + a') mod 2<sup>16</sup></span><br/>
  <span style="color:#B3BAC4;font-size:8.2pt;">Packed 32-bit weak digest: &nbsp;<code>s = (b' &lt;&lt; 16) | a'</code></span>
</div>

<p><b>Intuitive Trace:</b> If Receiver holds 4-byte blocks <code>ABCD</code> (Block&nbsp;0) and <code>EFGH</code> (Block&nbsp;1), and Sender inserts <code>"xy"</code> to get <code>xyABCDEFGH</code>: sliding at <code>"xyAB"</code> misses (&rarr; queue <code>'x'</code>); <code>"yABC"</code> misses (&rarr; queue <code>'y'</code>); <code>"ABCD"</code> matches Block&nbsp;0 (weak hit + SHA-256 match) &rarr; flush literal <code>"xy"</code>, emit <code>MATCH(0)</code>, and jump 4&nbsp;bytes to match <code>EFGH</code> (<code>MATCH(1)</code>). A bounded streaming buffer (<code>2&times;64 KiB + B + 1</code> bytes) keeps encoder RAM constant regardless of file size.</p>

<pre><span class="c-cm">/* algo/hash.c: O(1) rolling update (uint16_t cast reduces modulo 2^16 = 65536) */</span>
<span class="c-kw">void</span> rolling_slide(RollingChecksum *rc, uint8_t out_b, uint8_t in_b) {
    rc-&gt;a = (uint16_t)((uint32_t)rc-&gt;a - out_b + in_b);
    rc-&gt;b = (uint16_t)((uint32_t)rc-&gt;b - rc-&gt;window_len * out_b + rc-&gt;a);
}
<span class="c-cm">/* algo/delta.c: core match-or-slide loop inside delta_encode_file() */</span>
<span class="c-kw">if</span> (sigtable_lookup(tbl, rolling_digest(&amp;rolling), cur, win, &amp;idx)) {
    <span class="c-kw">if</span> (pending) emit_op(emit, ctx, DELTA_OP_LITERAL, pending, cur - pending);
    pending = 0; emit_op(emit, ctx, DELTA_OP_MATCH, idx, NULL);
    pos += win; have_window = 0;  <span class="c-cm">/* jump entire matched block */</span>
} <span class="c-kw">else</span> {
    rolling_slide(&amp;rolling, cur[0], cur[win]); ++pos; ++pending;
}</pre>

<h3>3.3 Atomic File Publication &amp; Honest Boundaries</h3>
<div class="box b-teal">
  <span class="box-title" style="color:#0F6E66;">4-Step Atomic Publication Pipeline (fs/files.c &amp; app/sync.c)</span>
  <b>1. Stage Draft:</b> Open exclusive temporary file <code>.mpi_rsync_tmp_&lt;rank&gt;_XXXXXX</code> via <code>mkstemp()</code> inside the destination directory (same filesystem).<br/>
  <b>2. Flush &amp; Verify SHA-256:</b> Stream full/delta output, call <code>fsync()</code>, and check SHA-256 against Sender's digest.<br/>
  <b>3. Stay Safe on Error:</b> Any mismatch unlinks the draft and keeps the old file intact (also suppresses <code>--delete</code>).<br/>
  <b>4. Instant Atomic Swap:</b> Restore <code>0777</code> mode/timestamps and call POSIX <code>rename(tmp, dst)</code>.
</div>
<p><b>Safety Limits:</b> Dir-vs-file path conflicts refuse overwrite unless <code>--delete</code> is given (and even then, the new file passes SHA-256 verification <i>before</i> removing the old directory). Atomicity is strictly <b>per file</b> (not a multi-file transaction); any fatal rank error invokes fail-stop <code>MPI_Abort</code>, allowing safe recovery by simply re-running (committed files fast-skip).</p>

<!-- ==================== SECTION 4 ==================== -->
<h2>4. Verification, Benchmarks &amp; Live Demonstrations</h2>

<h3>4.1 Build Commands &amp; 11 Integration Scenarios</h3>
<p>All binaries compile cleanly with <code>cd source &amp;&amp; make</code> (<code>mpicc -std=c99 -Wall -Wextra -Werror</code>) and pass unit checks (<code>make test-unit</code>: FIPS SHA-256 vectors, every-offset rolling verification, 7 round-trips up to 600&nbsp;KiB, weak-collision rejection, manifest sort) plus <b>11 end-to-end tests</b> under both Open&nbsp;MPI&nbsp;5.0.11 (<code>make test-mpi</code>) and Mock MPI (<code>make test-local</code>):</p>

<div class="grid-3">
  <div class="g3-card">
    <span class="g3-head" style="color:#1E4D8C;">CLUSTER 1 &middot; BASIC (01&ndash;03)</span>
    <b>01 Single file:</b> Missing dst created; <code>cmp</code> equal.<br/>
    <b>02 Nested tree:</b> Empty dir, 0&nbsp;B, 1&nbsp;MiB &amp; mode <code>751</code> kept.<br/>
    <b>03 Re-sync:</b> Second run reports <code>3 SKIP, 0 FULL, 0 DELTA</code>.
  </div>
  <div class="g3-card terra">
    <span class="g3-head" style="color:#B85A2A;">CLUSTER 2 &middot; DELTA (04&ndash;05, 09)</span>
    <b>04 1% middle edit:</b> 2&nbsp;MiB (<code>--checksum</code>) saves &gt;90%.<br/>
    <b>05 200&nbsp;B prepend:</b> Sliding window saves &gt;85% shifted.<br/>
    <b>09 300&nbsp;KiB prepend:</b> Streams literals &gt;64&nbsp;KiB buffer.
  </div>
  <div class="g3-card teal">
    <span class="g3-head" style="color:#0F6E66;">CLUSTER 3 &middot; MULTI-RANK (06&ndash;08, 10&ndash;11)</span>
    <b>06 <code>--delete</code>:</b> Deletes extra files deepest-first.<br/>
    <b>07&ndash;08 3 ranks (<code>--dry-run</code>/<code>%r</code>):</b> Rank&nbsp;1 FULL + Rank&nbsp;2 DELTA.<br/>
    <b>10&ndash;11 Conflicts &amp; symlink:</b> Verified swap; symlinks skipped.
  </div>
</div>

<h3>4.2 Quantitative Benchmark &amp; Exact Byte Accounting</h3>
<p>Measured with 2 ranks on a single Linux host (AMD Ryzen&nbsp;7 5800HS, Open&nbsp;MPI&nbsp;5.0.11 shared memory, <i>B</i> = 4096&nbsp;B, median of 5 runs via <code>MPI_Wtime</code> with <code>--checksum</code>), delta mode consistently saves <b>93.22%&ndash;97.73%</b> of MPI payload (Figure&nbsp;2, Tables&nbsp;4&ndash;5).</p>

<div class="fig-wrap">
  <img src="{chart_uri}" style="width:98%;display:block;margin:0 auto;" alt="Benchmark Charts"/>
  <div class="fig-cap"><b>Figure 2:</b> MPI payload reduction (left, MiB) vs. wall-clock time on shared memory (right, ms) for 1% middle edits.</div>
</div>

<div class="two-col">
  <div class="col-56">
    <table class="std" style="font-size:8.1pt;">
      <thead>
        <tr>
          <th>Size</th><th>Edit</th><th class="num">Full (B)</th><th class="num">Delta (B)</th><th class="num">Saved</th><th class="num">Full ms</th><th class="num">Delta ms</th>
        </tr>
      </thead>
      <tbody>
        <tr><td class="nowrap">1 MiB</td><td>1%</td><td class="num">1,049,184</td><td class="num">30,292</td><td class="num">97.11%</td><td class="num">14.4</td><td class="num">22.1</td></tr>
        <tr><td class="nowrap">1 MiB</td><td>5%</td><td class="num">1,049,184</td><td class="num">71,172</td><td class="num">93.22%</td><td class="num">14.2</td><td class="num">23.1</td></tr>
        <tr><td class="nowrap">4 MiB</td><td>1%</td><td class="num">4,194,912</td><td class="num">102,932</td><td class="num">97.55%</td><td class="num">37.8</td><td class="num">72.4</td></tr>
        <tr><td class="nowrap">4 MiB</td><td>5%</td><td class="num">4,194,912</td><td class="num">266,476</td><td class="num">93.65%</td><td class="num">38.3</td><td class="num">75.6</td></tr>
        <tr><td class="nowrap">8 MiB</td><td>1%</td><td class="num">8,389,216</td><td class="num">197,068</td><td class="num">97.65%</td><td class="num">72.6</td><td class="num">141.0</td></tr>
        <tr><td class="nowrap">8 MiB</td><td>5%</td><td class="num">8,389,216</td><td class="num">532,324</td><td class="num">93.65%</td><td class="num">72.7</td><td class="num">147.0</td></tr>
        <tr><td class="nowrap">32 MiB</td><td>1%</td><td class="num">33,555,040</td><td class="num">761,868</td><td class="num">97.73%</td><td class="num">281.6</td><td class="num">569.2</td></tr>
        <tr><td class="nowrap">32 MiB</td><td>5%</td><td class="num">33,555,040</td><td class="num">2,102,892</td><td class="num">93.73%</td><td class="num">281.3</td><td class="num">607.2</td></tr>
      </tbody>
    </table>
  </div>
  <div class="col-44">
    <table class="std" style="font-size:8.1pt;">
      <thead>
        <tr><th>1 MiB (1% Edit) Message Item</th><th class="num">Bytes</th></tr>
      </thead>
      <tbody>
        <tr><td>Bcast: Config (28) + Count (4) + Manifest (568)</td><td class="num">600</td></tr>
        <tr><td><code>TAG_DECISION</code> (4 B) + <code>TAG_VERIFY</code> (4 B)</td><td class="num">8</td></tr>
        <tr><td>Signatures: 4 B count + 256 &times; 44 B <code>BlockSig</code></td><td class="num">11,268</td></tr>
        <tr><td>252 <code>MATCH</code> instructions (&times; 8 B)</td><td class="num">2,016</td></tr>
        <tr><td>1 <code>LITERAL</code> hdr (8 B) + 4 &times; 4096 B changed</td><td class="num">16,392</td></tr>
        <tr><td><code>DELTA_OP_END</code> header</td><td class="num">8</td></tr>
        <tr class="tot"><td>Total Delta (vs 1,049,184 B Full = -97.11%)</td><td class="num">30,292</td></tr>
      </tbody>
    </table>
  </div>
</div>

<div class="box b-ivory">
  <span class="box-title" style="color:#1E4D8C;">Why Is Delta ~2x Slower in ms on Shared Memory vs Faster on LAN?</span>
  On a single laptop, shared memory moves multi-GB/s, so saving 32.8&nbsp;MiB saves negligible transfer time while basis hashing and SHA-256 scanning add CPU work (~569&nbsp;ms vs 282&nbsp;ms). Over a 100&nbsp;Mbit/s LAN (&approx;12.5&nbsp;MB/s), however, transmitting 33.6&nbsp;MB takes ~2.7&nbsp;s versus ~0.06&nbsp;s for 0.76&nbsp;MB delta &mdash; network savings dominate. Note that sparse edits hitting every 4&nbsp;KiB block break all matches.
</div>

<h3>4.3 Verified Live Terminal Runs (Open MPI 5.0.11)</h3>
<div class="grid-3">
  <div class="demo-card">
    <img src="{d1_uri}" alt="Demo 1 FULL"/>
    <div class="demo-cap"><b>(a) Demo 1 &mdash; FULL:</b> Empty target sends both files completely: <b>1,049,800&nbsp;B MPI</b> in 15.724&nbsp;ms, <code>diff -r OK</code>.</div>
  </div>
  <div class="demo-card">
    <img src="{d2_uri}" alt="Demo 2 SKIP"/>
    <div class="demo-cap"><b>(b) Demo 2 &mdash; SKIP:</b> Unchanged re-run sends zero file data: <b>1,176&nbsp;B MPI (99.89% saved)</b> in 9.717&nbsp;ms.</div>
  </div>
  <div class="demo-card">
    <img src="{d3_uri}" alt="Demo 3 DELTA"/>
    <div class="demo-cap"><b>(c) Demo 3 &mdash; DELTA:</b> 1% mid-edit (<code>--checksum</code>) sends only delta + headers: <b>30,864&nbsp;B MPI (97.06% saved)</b> in 23.942&nbsp;ms.</div>
  </div>
</div>

<!-- ==================== SECTION 5 ==================== -->
<h2>5. Honest Limitations, Future Work &amp; Conclusion</h2>

<div class="two-col">
  <div class="col-half b-terra" style="border-radius:4pt;padding:7.5pt 10pt;">
    <span class="box-title" style="color:#B85A2A;">Honest Current Limitations</span>
    <ol style="margin-bottom:0;font-size:8.8pt;">
      <li><b>Sequential receivers:</b> Rank&nbsp;0 serves Rank <code>1..N-1</code> one by one (wall time grows linearly in <i>N</i>).</li>
      <li><b>Raw <code>MPI_BYTE</code> structs:</b> Assumes identical node ABI/endianness across processes.</li>
      <li><b>Single-host measurements:</b> 2-node Docker SSH is configured, but physical LAN timing is pending.</li>
      <li><b>Fail-stop &amp; RAM table:</b> Fatal errors call <code>MPI_Abort</code>; signatures stay in RAM (44&nbsp;B / 4&nbsp;KiB); skips symlinks/ACLs.</li>
    </ol>
  </div>
  <div class="col-half b-teal" style="border-radius:4pt;padding:7.5pt 10pt;">
    <span class="box-title" style="color:#0F6E66;">Future Improvements (Roadmap)</span>
    <ol style="margin-bottom:0;font-size:8.8pt;">
      <li><b>Non-blocking fan-out:</b> Overlap multi-receiver streams via <code>MPI_Isend</code> / <code>MPI_Irecv</code>.</li>
      <li><b>Portable wire types:</b> Replace raw structs with <b>MPI Derived Datatypes</b> for heterogeneous clusters.</li>
      <li><b>2-host LAN benchmarks:</b> Measure over real Ethernet with <code>docker/hostfile</code> &amp; tune block size <i>B</i>.</li>
      <li><b>Crash checkpoints:</b> Resumable delta chunk tracking plus parent-directory <code>fsync()</code>.</li>
    </ol>
  </div>
</div>

<h3>5.1 Quick Reproduction Commands</h3>
<pre style="margin-bottom:5pt;padding:6pt 9pt;"><span class="c-cm"># 1. Build C99 binary &amp; run all Unit + 11 Open MPI Integration Tests:</span>
cd source &amp;&amp; make &amp;&amp; make test-unit &amp;&amp; make test-mpi
<span class="c-cm"># 2. Multi-receiver run or 2-node Docker cluster:</span>
mpirun -np 3 ./bin/mpi_rsync -v src/ /tmp/dst_%r
docker compose -f docker/docker-compose.yml up -d --build &amp;&amp; mpirun -np 2 --hostfile docker/hostfile ./bin/mpi_rsync /data/source /data/replica</pre>

<div class="box b-dark" style="margin-top:5pt;margin-bottom:5pt;">
  <span class="box-title" style="color:#8DD3CB;">Conclusion</span>
  <code>mpi-rsync</code> cleanly bridges <code>rsync</code>'s delta transfer algorithm with MPI collective and point-to-point primitives in strict C99. Combining <code>MPI_Bcast</code> manifest sharing, constant-time <i>O(1)</i> Adler-32 sliding search, FIPS SHA-256 verification, and atomic POSIX <code>rename()</code>, it cuts network payload by <b>93.2%&ndash;97.7%</b> across 1&ndash;32&nbsp;MiB files with <b>11/11 verified end-to-end scenarios</b>.
</div>

<div class="refs">
  <b>References:</b>
  <b>[1]</b> A.&nbsp;Tridgell &amp; P.&nbsp;Mackerras, <i>The rsync algorithm</i>, ANU Tech Report TR-CS-96-05, 1996 (<code>rsync.samba.org</code>). &nbsp;
  <b>[2]</b> MPI Forum, <i>MPI Standard v3.1</i>, 2015. &nbsp;
  <b>[3]</b> A.&nbsp;S.&nbsp;Tanenbaum &amp; M.&nbsp;van Steen, <i>Distributed Systems</i>, 2nd ed., 2007. &nbsp;
  <b>[4]</b> USTH ICT Dept., <i>Distributed Systems Lecture Slides</i> (Lecturer: Tr&#7847;n Giang S&#417;n).
</div>

</body>
</html>
"""
    return (
        template.replace("{CSS}", CSS)
        .replace("{PROTO_SVG}", PROTO_SVG)
        .replace("{chart_uri}", chart_uri)
        .replace("{d1_uri}", d1_uri)
        .replace("{d2_uri}", d2_uri)
        .replace("{d3_uri}", d3_uri)
    )


def main() -> None:
    html_str = build_html()
    OUT_HTML.write_text(html_str, encoding="utf-8")
    weasyprint.HTML(string=html_str, base_url=str(REPORT_DIR)).write_pdf(str(OUT_PDF))
    size_bytes = OUT_PDF.stat().st_size
    print(f"HTML written: {OUT_HTML}")
    print(f"PDF written:  {OUT_PDF} ({size_bytes / 1024:.1f} KB, {size_bytes} bytes)")


if __name__ == "__main__":
    main()
