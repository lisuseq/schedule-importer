# schedule-importer

Simple Python app that scans a work schedule from a photo and imports it into Google Calendar.

## Overview

### Desktop

A clean interface that lets you:

- Choose the name of the worker whose schedule should be imported
- Choose which schedule (month) to import
- Choose the export mode:
  - **Google Calendar**: imports straight to your Google account
  - **ICS file**: a universal format supported by most calendar apps
- Choose the event color, with a 1:1 representation of the colors available in the selected mode

<p align="center">
  <img src="docs/Desktop_interface.png" alt="Desktop interface" width="480">
</p>

## How to run

### Desktop

From the project directory run:

```bash
python -m desktop.main
```
