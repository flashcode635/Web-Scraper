import requests
import json
from langdetect import detect, LangDetectException
import re
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import datetime
today = datetime.date.today()
start_date = today.isoformat()
end_date = (today + datetime.timedelta(days=7)).isoformat()
class SydneyEventsScraper:
    BASE_URL = "https://www.sydney.com/api/product-list-data/11906"
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/json',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Charset': 'utf-8',
        'Connection': 'keep-alive'
    }
    NON_LATIN_PATTERN = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf\u0400-\u04ff\u0600-\u06ff]')
    
    def __init__(self):
        self.session = self._create_session()
    
    @staticmethod
    def _create_session() -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=5,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=1, pool_maxsize=1)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session
    
    @staticmethod
    def is_english(text: str) -> bool:
        if not text or len(text.strip()) < 3:
            return False
        if SydneyEventsScraper.NON_LATIN_PATTERN.search(text):
            return False
        try:
            return detect(text) == 'en'
        except LangDetectException:
            return False
    
    def fetch_events(self, start_date= start_date, end_date = end_date) -> dict | None:
        params = {
            'start_date': start_date,
            'end_date': end_date,
            'categories': 'EVENT',
            'classification': 'EVTFOOD',
            'region': 'Sydney',
            'language': 'en',
            'lang': 'en',
            'locale': 'en_AU',
            'content_language': 'en'
        }
        
        try:
            response = self.session.get(
                self.BASE_URL, 
                params=params, 
                headers=self.HEADERS, 
                timeout=(10, 30)
            )
            response.raise_for_status()
            return response.json()
        except requests.Timeout:
            print("ERROR: Request timeout - server not responding")
            return None
        except requests.RequestException as e:
            print(f"ERROR: {e}")
            return None
        except json.JSONDecodeError:
            print("ERROR: Invalid JSON response")
            return None
    
    def parse_events(self, api_data: dict) -> list:
        if not api_data or 'results' not in api_data:
            return []
        
        events = []
        for item in api_data['results']:
            title = item.get('title', '').strip()
            desc = item.get('description', '').strip()
            
            if not (self.is_english(title) and self.is_english(desc[:300] if desc else '')):
                continue
            
            event = {
                'type': 'Event' if item.get('event_dates') else 'Venue',
                'title': title,
                'description': desc,
                'date': item.get('event_dates', ''),
                'location': item.get('field_geo_physical_address', ''),
                'url': 'https://www.sydney.com' + item.get('url', ''),
                'image': item.get('media', [{}])[0].get('server_path_2048', '') if item.get('media') else '',
                'classification': item.get('classifications', [{}])[0].get('title', '') if item.get('classifications') else ''
            }
            events.append(event)
        
        return events
    
    def run(self, output_file: str = 'sydney_events_english.json') -> None:
        api_data = self.fetch_events()
        if not api_data:
            print("TERMINATED: API request failed")
            return
        
        events = self.parse_events(api_data)
        
        if events:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(events, f, indent=2, ensure_ascii=False)
            
            print(f"SUCCESS: {len(events)} English events saved")
            print(f"Events: {sum(1 for e in events if e['type'] == 'Event')}")
            print(f"Venues: {sum(1 for e in events if e['type'] == 'Venue')}")
        else:
            print("ERROR: CONTEXT_INSUFFICIENT - No English events found")
        
        self.session.close()


if __name__ == "__main__":
    SydneyEventsScraper().run()
