import requests
import json
from langdetect import detect, LangDetectException
import re

class SydneyEventsScraper:
    def __init__(self):
        self.base_url = "https://www.sydney.com/api/product-list-data/11906"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'en-US,en;q=0.9'
        }
        
    def is_english(self, text):
        """Detect if text is English using langdetect"""
        if not text or len(text.strip()) < 3:
            return False
        try:
            return detect(text) == 'en'
        except LangDetectException:
            return False
    
    def contains_non_latin(self, text):
        """Check for non-Latin characters (CJK, Arabic, Cyrillic)"""
        if not text:
            return False
        return bool(re.search(r'[\u4e00-\u9fff\u3400-\u4dbf\u0400-\u04ff\u0600-\u06ff]', text))
    
    def is_valid_english_event(self, item):
        """Multi-layer validation for English content"""
        title = item.get('title', '')
        description = item.get('description', '')
        
        # Layer 1: Reject obvious non-Latin scripts
        if self.contains_non_latin(title) or self.contains_non_latin(description):
            return False
        
        # Layer 2: Language detection on title (primary filter)
        if title and not self.is_english(title):
            return False
        
        # Layer 3: Language detection on description (secondary filter)
        if description and len(description) > 50:
            desc_sample = description[:300]  # Check first 300 chars
            if not self.is_english(desc_sample):
                return False
        
        return True
    
    def fetch_events(self, start_date='2026-03-05', end_date='2026-03-12'):
        """Fetch events from API with English filtering"""
        params = {
            'start_date': start_date,
            'end_date': end_date,
            'categories': 'EVENT',
            'classification': 'EVTFOOD',
            'region': 'Sydney',
            'language': 'en',
            'lang': 'en'
        }
        
        try:
            print("Fetching events from API...")
            response = requests.get(self.base_url, params=params, headers=self.headers, timeout=10)
            print(f"Status Code: {response.status_code}")
            
            if response.status_code != 200:
                print(f"ERROR: API returned status {response.status_code}")
                return None
            
            data = response.json()
            print(f"API returned {len(data.get('results', []))} total items")
            
            return data
            
        except requests.exceptions.RequestException as e:
            print(f"ERROR: Request failed - {e}")
            return None
        except json.JSONDecodeError as e:
            print(f"ERROR: Invalid JSON response - {e}")
            return None
    
    def parse_events(self, api_data):
        """Parse and filter events for English content only"""
        if not api_data or 'results' not in api_data:
            print("ERROR: No results in API response")
            return []
        
        events = []
        filtered_count = 0
        
        for item in api_data['results']:
            # Pre-filter: Check if English before processing
            if not self.is_valid_english_event(item):
                filtered_count += 1
                continue
            
            # Process events with event_dates
            if item.get('event_dates'):
                event = {
                    'type': 'Event',
                    'title': item.get('title', '').strip(),
                    'description': item.get('description', '').strip(),
                    'date': item.get('event_dates', ''),
                    'location': item.get('field_geo_physical_address', ''),
                    'url': 'https://www.sydney.com' + item.get('url', ''),
                    'image': item.get('media', [{}])[0].get('server_path_2048', '') if item.get('media') else '',
                    'classification': item.get('classifications', [{}])[0].get('title', '') if item.get('classifications') else ''
                }
                events.append(event)
            
            # Process venues/restaurants
            else:
                venue = {
                    'type': 'Venue',
                    'title': item.get('title', '').strip(),
                    'description': item.get('description', '').strip(),
                    'location': item.get('field_geo_physical_address', ''),
                    'url': 'https://www.sydney.com' + item.get('url', ''),
                    'image': item.get('media', [{}])[0].get('server_path_2048', '') if item.get('media') else '',
                    'classification': item.get('classifications', [{}])[0].get('title', '') if item.get('classifications') else ''
                }
                events.append(venue)
        
        print(f"Filtered out {filtered_count} non-English items")
        print(f"Kept {len(events)} English items")
        
        return events
    
    def save_results(self, events, filename='sydney_events_english.json'):
        """Save filtered English events to JSON"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(events, f, indent=2, ensure_ascii=False)
            print(f"Saved {len(events)} English events to {filename}")
            return True
        except Exception as e:
            print(f"ERROR: Failed to save file - {e}")
            return False
    
    def run(self):
        """Main execution workflow"""
        print("=" * 60)
        print("Sydney Events Scraper - English Only")
        print("=" * 60)
        
        # Fetch data
        api_data = self.fetch_events()
        if not api_data:
            return
        
        # Parse and filter
        english_events = self.parse_events(api_data)
        
        # Save results
        if english_events:
            self.save_results(english_events)
            
            # Display summary
            print("\n" + "=" * 60)
            print("SUMMARY")
            print("=" * 60)
            print(f"Total English events found: {len(english_events)}")
            print(f"Events: {sum(1 for e in english_events if e['type'] == 'Event')}")
            print(f"Venues: {sum(1 for e in english_events if e['type'] == 'Venue')}")
            
            # Show first 3 titles as sample
            print("\nSample titles:")
            for event in english_events[:3]:
                print(f"  - {event['title']}")
        else:
            print("WARNING: No English events found")


if __name__ == "__main__":
    scraper = SydneyEventsScraper()
    scraper.run()
