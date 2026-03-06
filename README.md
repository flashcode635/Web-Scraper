# Sydney Events Scraper

A Python web scraper for extracting food & drink events from Sydney.com API.

## Features

- Scrapes Sydney food & drink events via official API
- Language detection and filtering
- JSON output with structured data
- Handles multiple languages (English, German, Korean, Chinese, Japanese)

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```python
python final_scraper.py
```

## Output Files

- `all_events_with_language.json` - All events with detected languages
- `english_events_only.json` - English events only
- `raw_api_response.json` - Raw API response for debugging

## Data Structure

Each event contains:
- `title` - Event name
- `description` - Event description  
- `date` - Event dates
- `location` - GPS coordinates
- `url` - Full event URL
- `image` - Event image URL
- `classification` - Event category
- `type` - Event or Venue
- `detected_language` - Detected content language

## Language Detection

Automatically detects content language based on:
- Character patterns (Korean: 한글, Chinese: 中文, Japanese: 日本語)
- Non-ASCII character ratio
- German umlauts (ÄÖÜäöüß)

## API Parameters

- `start_date` - Event start date filter
- `end_date` - Event end date filter  
- `categories` - EVENT
- `classification` - EVTFOOD (Food & Drink)
- `region` - Sydney

## Notes

- API returns localized content based on IP/location
- Uses multiple fallback methods to force English content
- Includes both events and venues/restaurants
- Rate limiting recommended for production use
