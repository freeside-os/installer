"""Cyberdeck dark TUI theme for the Freeside installer."""

from __future__ import annotations

CYBERDECK_CSS = """
/* ── Freeside Cyberdeck Theme ─────────────────────────────────────── */

Screen {
    background: #0b1014;
    color: #e2ecf5;
}

/* Header / footer */
Header {
    background: #0e151b;
    color: #00e5a0;
    text-style: bold;
    border-bottom: solid #243442;
}

Footer {
    background: #0e151b;
    color: #9fb3c8;
    border-top: solid #243442;
}

/* Shared wizard layout */
.screen-body {
    padding: 1 2;
    width: 100%;
    height: 1fr;
    align-horizontal: center;
    background: #0b1014;
}

.wizard-container {
    max-width: 92;
    width: 100%;
    height: auto;
    background: #0b1014;
}

.section-card {
    background: #11181f;
    border: round #243442;
    padding: 1 2;
    margin-bottom: 1;
    height: auto;
}

.section-title {
    color: #38bdf8;
    text-style: bold;
    margin-bottom: 1;
    background: transparent;
}

.field-label {
    color: #9fb3c8;
    margin-top: 1;
    background: transparent;
}

.field-hint {
    color: #7b93a8;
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
    color: #34d399;
    margin: 0 0 1 0;
    height: auto;
    background: transparent;
}

.action-bar {
    dock: bottom;
    height: auto;
    padding: 1 2;
    background: #0e151b;
    border-top: solid #243442;
    align: left middle;
}

.action-spacer {
    width: 1fr;
    height: 1;
    background: transparent;
}

/* Buttons */
Button {
    background: #16202a;
    color: #e2ecf5;
    border: solid #2c4052;
    margin-right: 1;
}

Button:hover {
    background: #1d2b38;
    color: #00e5a0;
    border: solid #00e5a0;
}

Button:focus {
    background: #1a2d3a;
    color: #ffffff;
    border: double #00e5a0;
    text-style: bold;
}

Button.-primary {
    background: #064e3b;
    color: #00e5a0;
    border: solid #00e5a0;
    text-style: bold;
    margin-right: 0;
}

Button.-primary:hover {
    background: #047857;
    color: #ffffff;
    border: solid #34d399;
}

Button.-primary:focus {
    background: #059669;
    color: #ffffff;
    border: double #34d399;
    text-style: bold;
}

Button:disabled {
    background: #0f161d;
    color: #4b6175;
    border: solid #1c2833;
}

/* Input fields */
Input {
    background: #080c10;
    color: #e2ecf5;
    border: solid #243442;
}

Input:focus {
    background: #0b1218;
    border: double #00e5a0;
    color: #ffffff;
}

/* Checkbox & Radio Buttons */
Checkbox {
    background: #080c10;
    color: #e2ecf5;
    padding: 0 1;
    margin-top: 1;
}

Checkbox:focus {
    background: #16202a;
    color: #00e5a0;
    text-style: bold;
}

RadioSet {
    border: solid #243442;
    background: #080c10;
    padding: 0 1;
}

RadioSet:focus {
    border: double #00e5a0;
}

RadioButton {
    background: transparent;
    color: #e2ecf5;
}

RadioButton:focus {
    color: #00e5a0;
    text-style: bold;
}

/* Labels & Static */
Label {
    color: #9fb3c8;
    background: transparent;
}

Static {
    color: #e2ecf5;
    background: transparent;
}

/* DataTable */
DataTable {
    background: #080c10;
    color: #e2ecf5;
    border: solid #243442;
}

DataTable > .datatable--header {
    background: #16202a;
    color: #38bdf8;
    text-style: bold;
}

DataTable > .datatable--cursor {
    background: #00e5a0;
    color: #080c10;
    text-style: bold;
}

DataTable:focus > .datatable--cursor {
    background: #34d399;
    color: #050a08;
    text-style: bold;
}

DataTable > .datatable--even-row {
    background: #080c10;
}

DataTable > .datatable--odd-row {
    background: #0c1218;
}

/* RichLog */
RichLog {
    background: #080c10;
    color: #cbd5e1;
    border: solid #243442;
    padding: 0 1;
}

RichLog:focus {
    border: double #00e5a0;
}

/* ProgressBar */
ProgressBar {
    color: #00e5a0;
    background: #080c10;
    height: 1;
    margin: 1 0;
}

ProgressBar > .bar--complete {
    color: #34d399;
    background: #00e5a0;
}

ProgressBar > .bar--bar {
    color: #00e5a0;
    background: #16202a;
}

Rule {
    color: #243442;
}
"""
