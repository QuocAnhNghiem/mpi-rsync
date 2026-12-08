#!/usr/bin/env python3
"""Run real 2-rank Open MPI demos of mpi_rsync and render 3 highlighted terminal PNGs."""

import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image

REPO_ROOT = Path("/home/kali/mpi-rsync")
SOURCE_DIR = REPO_ROOT / "source"
MPI_BIN = SOURCE_DIR / "bin" / "mpi_rsync"
SCREENSHOT_DIR = REPO_ROOT / "screenshot"
DEMO_ROOT = Path("/tmp/mpi_demo_run")

# Target PNG geometry: 1600 x 920 (fits slide left frame cleanly at high DPI)
IMG_W = 1600
IMG_H = 920
RENDER_DPI = 120  # CSS 96dpi @page -> 120dpi pdftoppm -> 2000x1150, resized or kept?
# Note: At RENDER_DPI=96, 1600px @ 96dpi -> exactly 1600x920px.
# Using RENDER_DPI=144 and downsampling or keeping 1600x920 directly via 96/120:
# Let's render at 192 dpi (3200x1840) and LANCZOS downsample or render at 96 dpi?
# Wait: LANCZOS from 2x (192 dpi) down to 1600x920 gives ultra-crisp subpixel antialiasing,
# or keeping 1600x920 directly at 96 dpi. Let's test and inspect visually!


THEMES = {
    "full": {
        "badge_label": "DEMO 1 · FULL MODE",
        "accent": "#3B82F6",
        "accent_bright": "#60A5FA",
        "accent_soft": "#93C5FD",
        "box_bg": "rgba(59, 130, 246, 0.10)",
        "box_border": "rgba(96, 165, 250, 0.55)",
        "pill_bg": "rgba(30, 64, 175, 0.42)",
        "pill_border": "rgba(96, 165, 250, 0.75)",
        "col_bg": "rgba(59, 130, 246, 0.24)",
    },
    "skip": {
        "badge_label": "DEMO 2 · SKIP MODE",
        "accent": "#10B981",
        "accent_bright": "#2DD4BF",
        "accent_soft": "#5EEAD4",
        "box_bg": "rgba(16, 185, 129, 0.10)",
        "box_border": "rgba(45, 212, 191, 0.55)",
        "pill_bg": "rgba(15, 118, 110, 0.42)",
        "pill_border": "rgba(45, 212, 191, 0.75)",
        "col_bg": "rgba(16, 185, 129, 0.24)",
    },
    "delta": {
        "badge_label": "DEMO 3 · DELTA MODE",
        "accent": "#F59E0B",
        "accent_bright": "#FB923C",
        "accent_soft": "#FDBA74",
        "box_bg": "rgba(245, 158, 11, 0.10)",
        "box_border": "rgba(251, 146, 60, 0.55)",
        "pill_bg": "rgba(180, 83, 9, 0.42)",
        "pill_border": "rgba(251, 146, 60, 0.75)",
        "col_bg": "rgba(245, 158, 11, 0.24)",
    },
}


def run_cmd(cmd, cwd):
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\n{proc.stdout}"
        )
    return proc.stdout


def parse_mpi_output(output_text):
    lines = [ln.rstrip("\n") for ln in output_text.splitlines() if ln.strip()]
    decision_lines = [ln for ln in lines if ln.startswith("mpi-rsync[")]
    header_idx = next(
        (i for i, ln in enumerate(lines) if ln.startswith("Rank") and "Verify errors" in ln),
        None,
    )
    if header_idx is None or header_idx + 1 >= len(lines):
        raise ValueError(f"Could not find summary table in output:\n{output_text}")
    header_line = lines[header_idx]
    row_line = lines[header_idx + 1]

    parts = row_line.split()
    if len(parts) != 10:
        raise ValueError(f"Unexpected summary row format ({len(parts)} cols): {row_line}")

    metrics = {
        "rank": int(parts[0]),
        "full": int(parts[1]),
        "delta": int(parts[2]),
        "skip": int(parts[3]),
        "deleted": int(parts[4]),
        "logical_bytes": int(parts[5]),
        "transferred_bytes": int(parts[6]),
        "saved_pct_str": parts[7],
        "saved_pct": None if parts[7] == "-" else float(parts[7]),
        "elapsed_ms": float(parts[8]),
        "verify_errors": int(parts[9]),
    }
    return {
        "decision_lines": decision_lines,
        "header_line": header_line,
        "row_line": row_line,
        "metrics": metrics,
        "raw": output_text,
    }


def format_decision_line_html(line, theme_key):
    # Example: "mpi-rsync[1]: delta ./demo_dst/dataset.bin"
    m = re.match(r"^(mpi-rsync\[\d+\]:\s+)(full|skip|delta)(\s+.*)$", line)
    if not m:
        return html.escape(line)
    prefix, mode, path = m.groups()
    mode_colors = {
        "full": ("#60A5FA", "rgba(59, 130, 246, 0.22)"),
        "skip": ("#2DD4BF", "rgba(16, 185, 129, 0.22)"),
        "delta": ("#FB923C", "rgba(245, 158, 11, 0.24)"),
    }
    fg, bg = mode_colors[mode]
    return (
        f'<span class="muted-prefix">{html.escape(prefix)}</span>'
        f'<span class="mode-token" style="color:{fg};background:{bg};">{html.escape(mode)}</span>'
        f'<span class="path-token">{html.escape(path)}</span>'
    )


def highlight_summary_line(line, col_bg, accent_bright, is_header=False):
    """Wrap specific fixed-width column slices with highlight styling without shifting widths.

    Column boundaries from source/app/sync.c:
      Rank:          [0:5]
      Full:          [6:12]
      Delta:         [13:19]
      Skip:          [20:26]
      Deleted:       [27:34]
      Logical bytes: [35:49]
      MPI xfer:      [50:71]
      Saved (%):     [72:91]
      Elapsed (ms):  [92:106]
      Verify errors: [107:120]
    """
    if len(line) < 120:
        line = line.ljust(120)

    # Highlight spans: (start, end, style_class)
    # 1) Full/Delta/Skip [8:26]  (starts cleanly at 'Full', ends at 'Skip')
    # 2) MPI transferred bytes [50:71]
    # 3) Bandwidth saved (%) [72:91]
    # 4) Verify errors [107:120]
    spans = [
        (8, 26, "hl-counts"),
        (50, 71, "hl-xfer"),
        (72, 91, "hl-saved"),
        (107, 120, "hl-verify"),
    ]
    out = []
    pos = 0
    for s, e, cls in spans:
        if pos < s:
            out.append(html.escape(line[pos:s]))
        seg = html.escape(line[s:e])
        if cls == "hl-verify":
            color = "#34D399" if not is_header else "#6EE7B7"
            bg = "rgba(16, 185, 129, 0.22)"
            bdr = "#10B981"
        else:
            color = accent_bright if not is_header else "#F8FAFC"
            bg = col_bg
            bdr = accent_bright
        style = (
            f"background:{bg};color:{color};"
            f"box-shadow:inset 0 -2px 0 {bdr};border-radius:3px;"
        )
        out.append(f'<span style="{style}">{seg}</span>')
        pos = e
    if pos < len(line):
        out.append(html.escape(line[pos:]))
    return "".join(out)


def highlight_cmd_html(cmd_str, accent_bright):
    # Highlight flags like -v and --checksum in accent color without changing text
    escaped = html.escape(cmd_str)
    for flag in ["--checksum", "-v", "--oversubscribe -np 2"]:
        esc_flag = html.escape(flag)
        escaped = escaped.replace(
            esc_flag,
            f'<span style="color:{accent_bright};font-weight:700;">{esc_flag}</span>',
        )
    return escaped


def build_terminal_html(
    theme_key,
    context_blocks,
    cmd_str,
    parsed,
    diff_cmd_str,
    diff_out_str,
    callout_1_text,
    callout_2_text,
    callout_3_text,
):
    t = THEMES[theme_key]
    m = parsed["metrics"]

    context_html_lines = []
    for blk in context_blocks:
        context_html_lines.append(
            f'<div class="term-line"><span class="prompt">$</span> '
            f'<span class="cmd-muted">{html.escape(blk["cmd"])}</span></div>'
        )
        for out_ln in blk["out"].splitlines():
            context_html_lines.append(
                f'<div class="term-line out-muted">{html.escape(out_ln)}</div>'
            )

    decision_html = "\n".join(
        f'<div class="term-line">{format_decision_line_html(ln, theme_key)}</div>'
        for ln in parsed["decision_lines"]
    )

    hdr_html = highlight_summary_line(
        parsed["header_line"], t["col_bg"], t["accent_bright"], is_header=True
    )
    row_html = highlight_summary_line(
        parsed["row_line"], t["col_bg"], t["accent_bright"], is_header=False
    )

    diff_lines_html = "\n".join(
        f'<div class="term-line diff-ok">{html.escape(ln)}</div>'
        for ln in diff_out_str.splitlines()
        if ln.strip()
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  @page {{
    size: {IMG_W}px {IMG_H}px;
    margin: 0;
  }}
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}
  html, body {{
    width: {IMG_W}px;
    height: {IMG_H}px;
    overflow: hidden;
    background: #14181F;
    font-family: 'Noto Sans Mono', 'DejaVu Sans Mono', monospace;
    color: #E5E7EB;
    -webkit-font-smoothing: antialiased;
  }}
  .window {{
    width: {IMG_W}px;
    height: {IMG_H}px;
    background: #14181F;
    display: flex;
    flex-direction: column;
    border: 2px solid #262E3B;
  }}
  .titlebar {{
    height: 58px;
    background: #1B212B;
    border-bottom: 1px solid #2A3342;
    padding: 0 28px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-shrink: 0;
  }}
  .tb-left {{
    display: flex;
    align-items: center;
    gap: 18px;
  }}
  .dots {{
    display: flex;
    gap: 9px;
  }}
  .dot {{
    width: 13px;
    height: 13px;
    border-radius: 50%;
  }}
  .tb-title {{
    font-family: 'Lato', sans-serif;
    font-size: 17px;
    font-weight: 600;
    color: #9CA3AF;
    letter-spacing: 0.2px;
  }}
  .tb-title strong {{
    color: #E5E7EB;
    font-weight: 700;
  }}
  .mode-badge {{
    font-family: 'Noto Sans Mono', monospace;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.8px;
    color: {t["accent_bright"]};
    background: {t["box_bg"]};
    border: 1.5px solid {t["box_border"]};
    padding: 6px 16px;
    border-radius: 999px;
  }}

  .body {{
    flex: 1;
    padding: 26px 42px 22px 42px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  .context-zone {{
    padding: 4px 18px;
    border-left: 3px solid #2C3545;
  }}
  .term-line {{
    font-family: 'Noto Sans Mono', monospace;
    font-size: 19.5px;
    line-height: 1.50;
    white-space: pre;
  }}
  .prompt {{
    color: #34D399;
    font-weight: 700;
  }}
  .cmd-muted {{
    color: #CBD5E1;
  }}
  .cmd-main {{
    color: #F8FAFC;
    font-weight: 600;
  }}
  .out-muted {{
    color: #8B95A5;
  }}
  .muted-prefix {{
    color: #9CA3AF;
  }}
  .mode-token {{
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 4px;
  }}
  .path-token {{
    color: #F1F5F9;
  }}

  /* Highlighted Callout Zones */
  .hl-box {{
    background: {t["box_bg"]};
    border: 2px solid {t["box_border"]};
    border-left: 6px solid {t["accent"]};
    border-radius: 10px;
    padding: 15px 22px;
    position: relative;
  }}
  .hl-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
  }}
  .hl-content {{
    min-width: 0;
  }}

  /* Callout Pill + Badge */
  .callout-pill {{
    display: inline-flex;
    align-items: center;
    gap: 11px;
    background: {t["pill_bg"]};
    border: 1.5px solid {t["pill_border"]};
    border-radius: 999px;
    padding: 7px 18px 7px 9px;
    flex-shrink: 0;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28);
  }}
  .callout-num {{
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: {t["accent"]};
    color: #0B0F17;
    font-family: 'Lato', sans-serif;
    font-size: 16px;
    font-weight: 900;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .callout-text {{
    font-family: 'Lato', sans-serif;
    font-size: 16.5px;
    font-weight: 700;
    color: #F8FAFC;
    white-space: nowrap;
    letter-spacing: 0.15px;
  }}
  .callout-arrow {{
    font-family: 'Lato', sans-serif;
    font-size: 16px;
    font-weight: 900;
    color: {t["accent_soft"]};
    margin-right: -2px;
  }}

  /* Box 3 Summary Table + diff verification */
  .summary-box {{
    padding: 16px 22px 16px 22px;
  }}
  .summary-hdr {{
    font-family: 'Noto Sans Mono', monospace;
    font-size: 19px;
    line-height: 1.55;
    color: #CBD5E1;
    font-weight: 700;
    white-space: pre;
  }}
  .summary-row {{
    font-family: 'Noto Sans Mono', monospace;
    font-size: 19px;
    line-height: 1.60;
    color: #F8FAFC;
    font-weight: 600;
    white-space: pre;
    margin-top: 2px;
  }}
  .summary-divider {{
    border-top: 1px dashed rgba(148, 163, 184, 0.30);
    margin: 13px 0 12px 0;
  }}
  .diff-ok {{
    color: #34D399;
    font-weight: 700;
  }}

  /* Bottom Status Bar */
  .statusbar {{
    height: 42px;
    background: #191F29;
    border-top: 1px solid #262E3B;
    padding: 0 28px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-family: 'Lato', sans-serif;
    font-size: 14.5px;
    color: #9CA3AF;
    flex-shrink: 0;
  }}
  .sb-chip {{
    font-family: 'Noto Sans Mono', monospace;
    font-size: 13.5px;
    color: {t["accent_soft"]};
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid #2C3545;
    padding: 3px 10px;
    border-radius: 5px;
  }}
</style>
</head>
<body>
<div class="window">
  <div class="titlebar">
    <div class="tb-left">
      <div class="dots">
        <span class="dot" style="background:#EF4444;"></span>
        <span class="dot" style="background:#F59E0B;"></span>
        <span class="dot" style="background:#10B981;"></span>
      </div>
      <div class="tb-title"><strong>kali@kali</strong>:/tmp/mpi_demo_run &mdash; Open MPI (2 ranks)</div>
    </div>
    <div class="mode-badge">{t["badge_label"]}</div>
  </div>

  <div class="body">
    <div class="context-zone">
      {"".join(context_html_lines)}
    </div>

    <div class="hl-box">
      <div class="hl-row">
        <div class="hl-content">
          <div class="term-line"><span class="prompt">$</span> <span class="cmd-main">{highlight_cmd_html(cmd_str, t["accent_bright"])}</span></div>
        </div>
        <div class="callout-pill">
          <span class="callout-num">1</span>
          <span class="callout-arrow">&larr;</span>
          <span class="callout-text">{html.escape(callout_1_text)}</span>
        </div>
      </div>
    </div>

    <div class="hl-box">
      <div class="hl-row">
        <div class="hl-content">
          {decision_html}
        </div>
        <div class="callout-pill">
          <span class="callout-num">2</span>
          <span class="callout-arrow">&larr;</span>
          <span class="callout-text">{html.escape(callout_2_text)}</span>
        </div>
      </div>
    </div>

    <div class="hl-box summary-box">
      <div class="summary-hdr">{hdr_html}</div>
      <div class="summary-row">{row_html}</div>
      <div class="summary-divider"></div>
      <div class="hl-row">
        <div class="hl-content">
          <div class="term-line"><span class="prompt">$</span> <span class="cmd-main">{html.escape(diff_cmd_str)}</span></div>
          {diff_lines_html}
        </div>
        <div class="callout-pill">
          <span class="callout-num">3</span>
          <span class="callout-arrow">&larr;</span>
          <span class="callout-text">{html.escape(callout_3_text)}</span>
        </div>
      </div>
    </div>
  </div>

  <div class="statusbar">
    <div><span class="sb-chip">mpi_rsync</span>&nbsp;&nbsp;Rank 0 (Sender) &rarr; Rank 1 (Receiver) &middot; 4,096 B blocks &middot; Adler-32 + SHA-256</div>
    <div>Elapsed: <strong style="color:#E5E7EB;">{m["elapsed_ms"]:.3f} ms</strong> &middot; Verify errors: <strong style="color:#34D399;">{m["verify_errors"]}</strong></div>
  </div>
</div>
</body>
</html>
"""


def render_html_to_png(html_str, out_png, tmp_dir, stem):
    html_path = tmp_dir / f"{stem}.html"
    pdf_path = tmp_dir / f"{stem}.pdf"
    ppm_prefix = tmp_dir / f"{stem}_raw"
    raw_png = tmp_dir / f"{stem}_raw.png"

    html_path.write_text(html_str, encoding="utf-8")

    subprocess.run(
        [
            "chromium",
            "--headless",
            "--no-sandbox",
            "--disable-gpu",
            "--allow-file-access-from-files",
            f"--print-to-pdf={pdf_path}",
            "--no-pdf-header-footer",
            f"file://{html_path}",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Render PDF at 192 dpi (2x of 96 dpi) and downsample with LANCZOS to 1600x920
    # for ultra-crisp anti-aliased terminal typography
    subprocess.run(
        ["pdftoppm", "-png", "-r", "192", "-singlefile", str(pdf_path), str(ppm_prefix)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    with Image.open(raw_png) as im:
        resized = im.convert("RGBA").resize((IMG_W, IMG_H), Image.Resampling.LANCZOS)
        resized.save(out_png, format="PNG", optimize=True)


def main():
    if not MPI_BIN.exists():
        run_cmd(["make", "-C", str(SOURCE_DIR)], REPO_ROOT)
    if not MPI_BIN.exists():
        raise FileNotFoundError(f"Missing binary: {MPI_BIN}")

    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    if DEMO_ROOT.exists():
        shutil.rmtree(DEMO_ROOT)
    DEMO_ROOT.mkdir(parents=True, exist_ok=True)

    try:
        src_dir = DEMO_ROOT / "demo_src"
        src_dir.mkdir()
        (DEMO_ROOT / "bin").symlink_to(SOURCE_DIR / "bin")

        # Setup 1 MiB random dataset + readme.txt
        run_cmd(
            [
                "dd",
                "if=/dev/urandom",
                "of=./demo_src/dataset.bin",
                "bs=1048576",
                "count=1",
                "status=none",
            ],
            DEMO_ROOT,
        )
        (src_dir / "readme.txt").write_text(
            "USTH Distributed Systems - Topic 7 Demo\n", encoding="utf-8"
        )

        ls_src_1 = run_cmd(["ls", "-lh", "./demo_src"], DEMO_ROOT).rstrip("\n")

        # --- Demo 1: FULL ---
        cmd1_args = [
            "mpirun",
            "--oversubscribe",
            "-np",
            "2",
            "./bin/mpi_rsync",
            "-v",
            "./demo_src",
            "./demo_dst",
        ]
        cmd1_str = " ".join(cmd1_args)
        out1 = run_cmd(cmd1_args, DEMO_ROOT)
        diff_cmd = 'diff -r ./demo_src ./demo_dst && echo "OK"'
        diff1 = run_cmd(["sh", "-c", diff_cmd], DEMO_ROOT)
        p1 = parse_mpi_output(out1)
        m1 = p1["metrics"]
        assert m1["full"] == 2 and m1["delta"] == 0 and m1["skip"] == 0 and m1["verify_errors"] == 0

        # Ensure mtime separation is clean before Demo 2
        ls_dst_2 = run_cmd(["ls", "-lh", "./demo_dst"], DEMO_ROOT).rstrip("\n")

        # --- Demo 2: SKIP ---
        cmd2_args = [
            "mpirun",
            "--oversubscribe",
            "-np",
            "2",
            "./bin/mpi_rsync",
            "-v",
            "./demo_src",
            "./demo_dst",
        ]
        cmd2_str = " ".join(cmd2_args)
        out2 = run_cmd(cmd2_args, DEMO_ROOT)
        diff2 = run_cmd(["sh", "-c", diff_cmd], DEMO_ROOT)
        p2 = parse_mpi_output(out2)
        m2 = p2["metrics"]
        assert (
            m2["full"] == 0
            and m2["delta"] == 0
            and m2["skip"] == 2
            and (m2["saved_pct"] or 0.0) > 99.0
            and m2["verify_errors"] == 0
        )

        # --- Demo 3: DELTA (modify 1% in the middle of dataset.bin) ---
        dd_cmd = "dd if=/dev/urandom of=./demo_src/dataset.bin bs=10485 count=1 seek=50 conv=notrunc status=none"
        run_cmd(["sh", "-c", dd_cmd], DEMO_ROOT)
        ls_src_3 = run_cmd(["ls", "-lh", "./demo_src"], DEMO_ROOT).rstrip("\n")

        cmd3_args = [
            "mpirun",
            "--oversubscribe",
            "-np",
            "2",
            "./bin/mpi_rsync",
            "--checksum",
            "-v",
            "./demo_src",
            "./demo_dst",
        ]
        cmd3_str = " ".join(cmd3_args)
        out3 = run_cmd(cmd3_args, DEMO_ROOT)
        diff3 = run_cmd(["sh", "-c", diff_cmd], DEMO_ROOT)
        p3 = parse_mpi_output(out3)
        m3 = p3["metrics"]
        assert (
            m3["full"] == 0
            and m3["delta"] == 1
            and m3["skip"] == 1
            and (m3["saved_pct"] or 0.0) > 90.0
            and m3["verify_errors"] == 0
        )

        render_dir = DEMO_ROOT / "_render"
        render_dir.mkdir()

        # Render Demo 1
        html1 = build_terminal_html(
            theme_key="full",
            context_blocks=[{"cmd": "ls -lh ./demo_src", "out": ls_src_1}],
            cmd_str=cmd1_str,
            parsed=p1,
            diff_cmd_str=diff_cmd,
            diff_out_str=diff1,
            callout_1_text="Launch 2 MPI ranks (-v, new dst)",
            callout_2_text="Both files sent in FULL",
            callout_3_text=f"{m1['full']} Full · {m1['transferred_bytes']:,} B sent · 0 errors · diff OK",
        )
        out_png1 = SCREENSHOT_DIR / "demo_1_full.png"
        render_html_to_png(html1, out_png1, render_dir, "demo_1_full")

        # Render Demo 2
        html2 = build_terminal_html(
            theme_key="skip",
            context_blocks=[{"cmd": "ls -lh ./demo_dst", "out": ls_dst_2}],
            cmd_str=cmd2_str,
            parsed=p2,
            diff_cmd_str=diff_cmd,
            diff_out_str=diff2,
            callout_1_text="Re-run exact cmd (unchanged)",
            callout_2_text="Both files SKIPPED (size+mtime)",
            callout_3_text=f"{m2['skip']} Skip · {m2['transferred_bytes']:,} B · {m2['saved_pct']:.2f}% saved · diff OK",
        )
        out_png2 = SCREENSHOT_DIR / "demo_2_skip.png"
        render_html_to_png(html2, out_png2, render_dir, "demo_2_skip")

        # Render Demo 3
        html3 = build_terminal_html(
            theme_key="delta",
            context_blocks=[
                {"cmd": dd_cmd, "out": ""},
                {"cmd": "ls -lh ./demo_src", "out": ls_src_3},
            ],
            cmd_str=cmd3_str,
            parsed=p3,
            diff_cmd_str=diff_cmd,
            diff_out_str=diff3,
            callout_1_text="--checksum forces SHA-256 check",
            callout_2_text="dataset.bin DELTA · readme.txt SKIP",
            callout_3_text=f"{m3['delta']} Delta, {m3['skip']} Skip · {m3['transferred_bytes']:,} B · {m3['saved_pct']:.2f}% saved · diff OK",
        )
        out_png3 = SCREENSHOT_DIR / "demo_3_delta.png"
        render_html_to_png(html3, out_png3, render_dir, "demo_3_delta")

        report = {
            "demo_1_full": {"png": str(out_png1), **p1},
            "demo_2_skip": {"png": str(out_png2), **p2},
            "demo_3_delta": {"png": str(out_png3), **p3},
        }
        print(json.dumps(report, indent=2))
    finally:
        if DEMO_ROOT.exists():
            shutil.rmtree(DEMO_ROOT)


if __name__ == "__main__":
    main()
