"""Freeside OS dark TUI theme aligned with docs/reference/visual_identity.md."""

from __future__ import annotations

CYBERDECK_CSS = """
/* ── Freeside OS Visual Identity Theme ────────────────────────────── */

Screen {
    background: #090c14;
    color: #e8ecf4;
}

/* Header / footer */
Header {
    background: #0d1220;
    color: #47e5ff;
    text-style: bold;
    border-bottom: solid #1f293d;
}

Footer {
    background: #0d1220;
    color: #98a6bd;
    border-top: solid #1f293d;
}

/* Shared wizard layout */
.screen-body {
    padding: 1 2;
    width: 100%;
    height: 1fr;
    align-horizontal: center;
    background: #090c14;
}

.wizard-container {
    max-width: 92;
    width: 100%;
    height: auto;
    background: #090c14;
}

.section-card {
    background: #101522;
    border: round #1f293d;
    padding: 1 2;
    margin-bottom: 1;
    height: auto;
}

.section-title {
    color: #9b72ff;
    text-style: bold;
    margin-bottom: 1;
    background: transparent;
}

.field-label {
    color: #98a6bd;
    margin-top: 1;
    background: transparent;
}

.field-hint {
    color: #98a6bd;
    background: transparent;
}

.error-banner {
    color: #f87171;
    text-style: bold;
    margin: 0 0 1 0;
    height: auto;
    background: transparent;
}

.status-banner {
    color: #4ade80;
    margin: 0 0 1 0;
    height: auto;
    background: transparent;
}

.action-bar {
    dock: bottom;
    height: auto;
    padding: 1 2;
    background: #0d1220;
    border-top: solid #1f293d;
    align: left middle;
}

.action-spacer {
    width: 1fr;
    height: 1;
    background: transparent;
}

/* Buttons */
Button {
    background: #141b2c;
    color: #e8ecf4;
    border: solid #2c3a56;
    margin-right: 1;
}

Button:hover {
    background: #1a243a;
    color: #47e5ff;
    border: solid #47e5ff;
}

Button:focus {
    background: #1a243a;
    color: #f5f8ff;
    border: double #47e5ff;
    text-style: bold;
}

Button.-primary {
    background: #102a3a;
    color: #47e5ff;
    border: solid #47e5ff;
    text-style: bold;
    margin-right: 0;
}

Button.-primary:hover {
    background: #17364d;
    color: #f5f8ff;
    border: solid #9b72ff;
}

Button.-primary:focus {
    background: #1c3e56;
    color: #f5f8ff;
    border: double #f042d4;
    text-style: bold;
}

Button:disabled {
    background: #0d1220;
    color: #4e5d78;
    border: solid #182032;
}

/* Input fields */
Input {
    background: #0c101b;
    color: #e8ecf4;
    border: solid #1f293d;
}

Input:focus {
    background: #0d1220;
    border: double #47e5ff;
    color: #f5f8ff;
}

/* Checkbox & Radio Buttons */
Checkbox {
    background: #0c101b;
    color: #e8ecf4;
    border: tall #1f293d;
    padding: 0 1;
    margin-top: 1;
}

Checkbox:focus {
    background: #141b2c;
    color: #47e5ff;
    border: tall #47e5ff;
    text-style: bold;
}

RadioSet {
    border: solid #1f293d;
    background: #0c101b;
    padding: 0 1;
}

RadioSet:focus {
    border: double #47e5ff;
}

RadioButton {
    background: transparent;
    color: #e8ecf4;
}

RadioButton:focus {
    color: #47e5ff;
    text-style: bold;
}

/* Labels & Static */
Label {
    color: #98a6bd;
    background: transparent;
}

Static {
    color: #e8ecf4;
    background: transparent;
}

/* DataTable */
DataTable {
    background: #0c101b;
    color: #e8ecf4;
    border: solid #1f293d;
}

DataTable > .datatable--header {
    background: #141b2c;
    color: #9b72ff;
    text-style: bold;
}

DataTable > .datatable--cursor {
    background: #47e5ff;
    color: #090c14;
    text-style: bold;
}

DataTable:focus > .datatable--cursor {
    background: #47e5ff;
    color: #090c14;
    text-style: bold;
}

DataTable > .datatable--even-row {
    background: #0c101b;
}

DataTable > .datatable--odd-row {
    background: #0d1220;
}

/* RichLog */
RichLog {
    background: #0c101b;
    color: #d6e2f5;
    border: solid #1f293d;
    padding: 0 1;
}

RichLog:focus {
    border: double #47e5ff;
}

/* ProgressBar */
ProgressBar {
    color: #47e5ff;
    background: #0c101b;
    height: 1;
    margin: 1 0;
}

ProgressBar > .bar--complete {
    color: #4ade80;
    background: #47e5ff;
}

ProgressBar > .bar--bar {
    color: #9b72ff;
    background: #141b2c;
}

Rule {
    color: #182032;
}
"""
