"""Cyberdeck dark retro-green TUI theme for the Freeside installer."""

from __future__ import annotations

CYBERDECK_CSS = """
/* ── Freeside Cyberdeck Theme ─────────────────────────────────────── */

Screen {
    background: #0a0f0a;
    color: #00e040;
}

/* Header / footer */
Header {
    background: #0d1a0d;
    color: #00ff41;
    text-style: bold;
    border-bottom: solid #1a4a1a;
}

Footer {
    background: #0d1a0d;
    color: #00cc33;
    border-top: solid #1a4a1a;
}

/* Buttons */
Button {
    background: #0d2a0d;
    color: #00ff41;
    border: solid #1a5a1a;
}

Button:hover {
    background: #1a4a1a;
    color: #39ff14;
    border: solid #00ff41;
}

Button:focus {
    background: #003811;
    color: #39ff14;
    border: double #00ff41;
    text-style: bold;
}

Button.-primary {
    background: #003300;
    color: #00ff41;
    border: solid #00cc33;
    text-style: bold;
}

Button.-primary:hover {
    background: #004400;
    border: solid #00ff41;
}

Button.-primary:focus {
    background: #005511;
    color: #ffffff;
    border: double #00ff41;
    text-style: bold;
}

/* Input fields */
Input {
    background: #060f06;
    color: #00e040;
    border: solid #1a3a1a;
}

Input:focus {
    background: #0d2a0d;
    border: double #00ff41;
    color: #39ff14;
    text-style: bold;
}

/* Checkbox & Radio Buttons */
Checkbox {
    background: #060f06;
    color: #00e040;
    padding: 0 1;
}

Checkbox:focus {
    background: #0d2a0d;
    color: #39ff14;
    text-style: bold;
}

RadioButton {
    background: #060f06;
    color: #00e040;
}

RadioButton:focus {
    background: #0d2a0d;
    color: #39ff14;
    text-style: bold;
}

RadioSet {
    border: solid #1a3a1a;
    background: #060f06;
}

RadioSet:focus {
    border: double #00ff41;
}

/* Labels */
Label {
    color: #00cc33;
}

/* DataTable */
DataTable {
    background: #060f06;
    color: #00e040;
}

DataTable > .datatable--header {
    background: #0d2a0d;
    color: #00ff41;
    text-style: bold;
}

DataTable > .datatable--cursor {
    background: #00ff41;
    color: #051405;
    text-style: bold;
}

DataTable:focus > .datatable--cursor {
    background: #39ff14;
    color: #000000;
    text-style: bold;
}

DataTable > .datatable--even-row {
    background: #060f06;
}

DataTable > .datatable--odd-row {
    background: #080f08;
}

/* Select / OptionList */
Select {
    background: #060f06;
    border: solid #1a3a1a;
}

Select:focus {
    border: double #00ff41;
    background: #0d2a0d;
}

OptionList {
    background: #060f06;
    color: #00e040;
    border: solid #1a3a1a;
}

OptionList > .option-list--option-highlighted {
    background: #00ff41;
    color: #051405;
    text-style: bold;
}

OptionList:focus > .option-list--option-highlighted {
    background: #39ff14;
    color: #000000;
    text-style: bold;
}

/* Switch */
Switch {
    background: #060f06;
}

Switch.-on {
    color: #00ff41;
}

/* Containers */
Horizontal, Vertical, Container {
    background: #0a0f0a;
}

/* Static text / log panels */
Static {
    color: #00e040;
    background: #0a0f0a;
}

RichLog {
    background: #060f06;
    color: #00cc33;
    border: solid #1a3a1a;
}

RichLog:focus {
    border: double #00ff41;
}

/* Progress bars */
ProgressBar {
    color: #00ff41;
    background: #0d1a0d;
    height: 1;
}

ProgressBar > .bar--complete {
    color: #39ff14;
    background: #00ff41;
}

ProgressBar > .bar--bar {
    color: #00ff41;
    background: #0d2a0d;
}

/* Rule / separators */
Rule {
    color: #1a4a1a;
}

/* Amber warning tones */
.warning {
    color: #ffbf00;
}

.error {
    color: #ff4040;
}

.accent {
    color: #00d4ff;
}

.dim {
    color: #005520;
}

"""
