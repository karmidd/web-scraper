import cloudscraper
from bs4 import BeautifulSoup
import time
import random
import json
import os
import csv
from datetime import datetime
import sys
import requests


class Scraper:
    """
    total_workers can be changed to the amount of workers you have running
    """
    def __init__(self, worker_id, total_workers=4, coordinator_url="YOUR_NGROK_URL_HERE"):
        self.worker_id = worker_id
        self.total_workers = total_workers
        self.coordinator_url = coordinator_url.rstrip('/')  # Remove trailing slash

        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]

        # Local files
        self.state_file = f"worker_{worker_id}_state.json"
        self.csv_file = f"worker_{worker_id}_results.csv"

        # Initialize CSV file with headers
        self.initialize_csv()

        # Test connection to coordinator
        self.test_coordinator_connection()

    def initialize_csv(self):
        """Initialize CSV file with headers if it doesn't exist"""
        if not os.path.exists(self.csv_file):
            headers = [
                #Add your own Header Values fitting to your CSV contents
                'Name', 'Image'
            ]
            try:
                with open(self.csv_file, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                self.log(f"📄 Initialized CSV file: {self.csv_file}")
            except Exception as e:
                self.log(f"❌ Failed to initialize CSV: {str(e)}")

    def test_coordinator_connection(self):
        """Test connection to the coordination server"""
        try:
            response = requests.get(f"{self.coordinator_url}/health", timeout=10)
            if response.status_code == 200:
                self.log("✅ Connected to coordination server successfully")
                return True
            else:
                self.log(f"⚠️ Coordination server responded with status {response.status_code}")
                return False
        except Exception as e:
            self.log(f"❌ Failed to connect to coordination server: {str(e)}")
            self.log(f"🔗 Make sure your ngrok URL is correct: {self.coordinator_url}")
            sys.exit(1)

    def log(self, message):
        """Logging with worker ID"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] WORKER-{self.worker_id}: {message}")

    def create_scraper(self):
        """Create scraper with random user agent"""
        scraper = cloudscraper.create_scraper()
        scraper.headers.update({
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Connection': 'keep-alive'
        })
        return scraper

    def load_state(self):
        """Load this worker's local state"""
        try:
            with open(self.state_file, "r") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"last_processed_index": -1, "total_scraped": 0}

    def save_state(self, state):
        """Save this worker's local state"""
        with open(self.state_file, "w") as f:
            json.dump(state, f)

    def get_global_state(self):
        """Get the current global state from coordination server"""
        try:
            response = requests.get(f"{self.coordinator_url}/state", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data.get('data', {})
            else:
                self.log(f"⚠️ Failed to get global state: HTTP {response.status_code}")
                return {}
        except Exception as e:
            self.log(f"❌ Error getting global state: {str(e)}")
            return {}

    def is_my_turn(self):
        """Check if it's this worker's turn via the coordination server"""
        try:
            response = requests.get(f"{self.coordinator_url}/my-turn/{self.worker_id}", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data.get('is_my_turn', False), data.get('global_last_processed_index', -1)
            else:
                self.log(f"⚠️ Failed to check turn: HTTP {response.status_code}")
                return False, -1
        except Exception as e:
            self.log(f"❌ Error checking turn: {str(e)}")
            return False, -1

    def wait_for_turn(self):
        """Wait until it's this worker's turn and get global progress"""
        while True:
            is_my_turn, global_progress = self.is_my_turn()
            if is_my_turn:
                self.log("🎯 It's my turn!")
                return global_progress

            # Get current state for better logging
            global_state = self.get_global_state()
            current_worker = global_state.get('current_worker', 'unknown')
            round_num = global_state.get('round', 'unknown')

            self.log(
                f"⏳ Waiting for my turn... (Currently: Worker {current_worker}, Round {round_num}, Global progress: {global_progress + 1})")
            time.sleep(15)  # Check every 15 seconds

    def pass_turn(self, last_processed_index=None, reason="completed"):
        """Pass turn to next worker with optional progress update"""
        try:
            payload = {
                "worker_id": self.worker_id,
                "reason": reason
            }

            # Include progress if provided
            if last_processed_index is not None:
                payload["last_processed_index"] = last_processed_index

            response = requests.post(f"{self.coordinator_url}/pass-turn",
                                     json=payload, timeout=10)

            if response.status_code == 200:
                data = response.json()
                new_state = data.get('new_state', {})
                new_worker = new_state.get('current_worker', 'unknown')
                round_num = new_state.get('round', 'unknown')
                global_progress = new_state.get('global_last_processed_index', -1)

                self.log(
                    f"🔄 Successfully passed turn to Worker {new_worker} (Round {round_num}) - Global progress: {global_progress + 1}")
                return True
            elif response.status_code == 403:
                self.log("⚠️ Not my turn to pass!")
                return False
            else:
                self.log(f"❌ Failed to pass turn: HTTP {response.status_code}")
                return False

        except Exception as e:
            self.log(f"❌ Error passing turn: {str(e)}")
            return False

    def update_progress(self, last_processed_index):
        """Update global progress without passing turn"""
        try:
            payload = {
                "worker_id": self.worker_id,
                "last_processed_index": last_processed_index
            }

            response = requests.post(f"{self.coordinator_url}/update-progress",
                                     json=payload, timeout=10)

            if response.status_code == 200:
                self.log(f"📊 Updated global progress to index {last_processed_index}")
                return True
            else:
                self.log(f"⚠️ Failed to update progress: HTTP {response.status_code}")
                return False

        except Exception as e:
            self.log(f"❌ Error updating progress: {str(e)}")
            return False

    """
    batch_size can be custom, depends on target website's request limits
    """

    def get_my_urls(self, all_urls, global_progress, batch_size=29):
        """Get URLs for this worker's current turn based on global progress"""
        start_index = global_progress + 1
        end_index = min(start_index + batch_size, len(all_urls))

        if start_index >= len(all_urls):
            return [], start_index, end_index

        my_urls = all_urls[start_index:end_index]
        return my_urls, start_index, end_index

    """
    Below are 2 example extractors, and how they should look like.
    Note that depending on the target website's HTML setup, the logic for
    these extractors would be different.
    class_'s value can be changed to the actual target HTML element's class (or className),
    or it can be removed entirely.
    """

    def extract_name(self, soup):
        """Extract name from soup object"""
        try:
            name_div = soup.find('div', class_='dummy-class')
            if name_div:
                h1 = name_div.find('h1')
                if h1:
                    return h1.get_text(strip=True)
            return "N/A"
        except Exception as e:
            self.log(f"Error extracting name: {e}")
            return "N/A"

    def extract_img(self, soup):
        """Extract image URL from specific div class"""
        try:
            container = soup.find('div', class_='dummy-class')
            if container:
                img_tag = container.find('img')
                if img_tag and img_tag.get('src'):
                    return img_tag['src']
            return 'N/A'
        except Exception as e:
            self.log(f"Error extracting image: {e}")
            return 'N/A'


    """
    The following is a debugging method used as a last resort
    when the extractors never manage to extract the target elements properly,
    even with correct logic and class_ value.
    
    What this function does is create a .html file that consists
    of the target elements (and potential urls related to their contents)
    -that aren't being extracted properly, so that they can be manually
    inspected further.
    
    (h4 is being used as the target element example here)
    """
    
    def debug_html_structure(self, soup, url):
        """Debug function to analyze HTML structure for h4"""
        self.log(f"🔍 Debugging HTML structure for: {url}")

        # Look for h4 elements
        h4_elements = soup.find_all("h4")
        self.log(f"Found {len(h4_elements)} h4 elements:")
        for i, h4 in enumerate(h4_elements):
            self.log(f"  H4 {i + 1}: '{h4.get_text(strip=True)}'")

            # Check what comes after each h4
            next_sibling = h4.find_next_sibling("div")
            if next_sibling:
                self.log(f"    Next div has {len(next_sibling.find_all('a'))} links")
                # Print first few links for debugging
                links = next_sibling.find_all("a")[:3]
                for j, link in enumerate(links):
                    href = link.get('href', 'no-href')
                    text = link.get_text(strip=True)
                    self.log(f"      Link {j + 1}: '{text}' -> {href}")

        # Look for all topic-related links
        all_topic_links = soup.find_all("a", href=lambda x: x and '/topic/' in x)
        self.log(f"Found {len(all_topic_links)} total topic links")

        # Save a sample of the HTML for manual inspection
        try:
            with open(f"debug_html_sample_{self.worker_id}.html", "w", encoding="utf-8") as f:
                f.write(str(soup))
            self.log(f"💾 Saved HTML sample to debug_html_sample_{self.worker_id}.html")
        except Exception as e:
            self.log(f"❌ Failed to save HTML sample: {e}")

    def scrape_single_website(self, url):
        """Scrape one URL and extract all website data"""
        try:
            self.log(f"🔍 Scraping website: {url}")

            scraper = self.create_scraper()
            time.sleep(random.uniform(1, 3))

            response = scraper.get(url, timeout=15)

            """
            It is recommended to terminate when reaching rate limits or when
            any other error is raised. However, if you wish to not terminate
            and keep switching turns (and then terminate manually), you can comment
            out the sys.exit lines, and uncomment the return lines below.
            """
            if response.status_code == 429:
                self.log("🚫 Hit rate limit (429) - stopping immediately")
                sys.exit("Terminating: Rate limited (429)")
                #return None, True  # None = no data, True = rate limited

            if response.status_code != 200:
                self.log(f"❌ Failed: HTTP {response.status_code}")
                sys.exit(f"Terminating: HTTP error {response.status_code}")
                #return None, False

            soup = BeautifulSoup(response.text, "html.parser")
            
            """
            The debug method can optionally be run here.
            Note that this would make it run on each URL being scraped,
            and might save only one HTML per scraper iteration.
            """
            #self.debug_html_structure(soup, url)

            # Extract all website data
            name = self.extract_name(soup)
            image = self.extract_img(soup)

            website_data = {
                'Name': name,
                'Image': image
            }

            self.log(f"✅ Successfully extracted data for: {name}")
            return website_data, False

        except Exception as e:
            self.log(f"❌ Error scraping {url}: {str(e)}")
            return None, False

    def save_to_csv(self, website_data):
        """Append website data to CSV file"""
        if not website_data:
            return

        try:
            with open(self.csv_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=website_data.keys())
                writer.writerow(website_data)
            self.log(f"💾 Saved website data to {self.csv_file}")
        except Exception as e:
            self.log(f"❌ Error saving to CSV: {str(e)}")

    def run_my_batch(self, all_urls, global_progress):
        """Run this worker's batch starting from global progress"""
        my_urls, start_index, end_index = self.get_my_urls(all_urls, global_progress)

        if not my_urls:
            self.log("🏁 No more URLs to process")
            return True, global_progress  # Finished, no progress change

        self.log(f"🎯 Processing website URLs {start_index + 1} to {end_index}")
        self.log(f"📋 Got {len(my_urls)} website URLs for this batch")
        self.log(f"🚀 Starting from global progress index {global_progress}")

        successful = 0
        current_index = start_index - 1  # Will be incremented before first use

        for i, url in enumerate(my_urls):
            current_index = start_index + i
            self.log(f"\n🔍 website {current_index + 1}/{len(all_urls)}")

            website_data, rate_limited = self.scrape_single_website(url)

            if rate_limited:
                self.log("🛑 Rate limited! Stopping this batch early and passing turn")
                # Pass turn with current progress and reason
                self.pass_turn(current_index - 1, "rate_limited")  # -1 because current URL failed
                return False, current_index - 1  # Not finished, return last successful index

            if website_data:
                self.save_to_csv(website_data)
                successful += 1

            # Update global progress after each URL (whether successful or not)
            self.update_progress(current_index)

            self.log(f"📊 Progress: {successful}/{i + 1} successful websites extracted")

            # Wait between requests
            if i < len(my_urls) - 1:
                wait_time = random.uniform(2, 5)
                time.sleep(wait_time)

        self.log(f"✅ Completed batch: {successful}/{len(my_urls)} successful websites")
        final_progress = start_index + len(my_urls) - 1
        finished = final_progress >= len(all_urls) - 1

        return finished, final_progress

    def run_distributed_scraper(self, input_file):
        """Main distributed scraper function"""
        # Load all website URLs
        try:
            with open(input_file, "r", encoding="utf-8") as f:
                all_urls = [line.strip() for line in f if line.strip()]
        except FileNotFoundError:
            self.log(f"❌ Input file '{input_file}' not found")
            return

        self.log(f"📋 Total website URLs to process: {len(all_urls)}")
        self.log(f"💾 My CSV output file: {self.csv_file}")
        self.log(f"🔗 Coordination server: {self.coordinator_url}")

        # Main loop
        while True:
            # Wait for my turn and get global progress
            global_progress = self.wait_for_turn()

            self.log(f"📊 Global progress when starting: {global_progress + 1} websites completed")

            # Check if we're already done
            if global_progress >= len(all_urls) - 1:
                self.log("🏁 All websites already processed!")
                break

            # Run my batch
            finished, final_progress = self.run_my_batch(all_urls, global_progress)

            if finished:
                self.log("🏁 All websites completed!")
                # Still pass turn to let other worker know we're done
                self.pass_turn(final_progress, "all_completed")
                break

            # Pass turn to next worker with final progress
            if not self.pass_turn(final_progress, "batch_completed"):
                self.log("⚠️ Failed to pass turn, waiting before retry...")
                time.sleep(30)
                continue

            # Wait before next turn check
            wait_time = random.uniform(30, 60)
            self.log(f"💤 Waiting {wait_time:.1f} seconds before next check...")
            time.sleep(wait_time)


if __name__ == "__main__":
    # Get worker ID and coordinator URL from command line arguments
    if len(sys.argv) < 2:
        print("Usage: python website_scraper.py <worker_id> [coordinator_url]")
        print("Example: python website_scraper.py 1 https://abc123.ngrok.io")
        sys.exit(1)

    try:
        worker_id = int(sys.argv[1])
        if worker_id < 1:
            print("Worker ID must be 1 or greater")
            sys.exit(1)
    except ValueError:
        print("Worker ID must be a number")
        sys.exit(1)

    # Get coordinator URL from command line or use default
    coordinator_url = sys.argv[2] if len(sys.argv) > 2 else "https://your-ngrok-url.ngrok.io"

    if coordinator_url == "https://your-ngrok-url.ngrok.io":
        print("⚠️  Please provide your actual ngrok URL!")
        print("Example: python website_scraper.py 1 https://abc123.ngrok.io")
        sys.exit(1)

    INPUT_FILE = "../Files/TXT/PLACEHOLDER.txt"

    scraper = Scraper(worker_id, coordinator_url=coordinator_url)
    scraper.run_distributed_scraper(INPUT_FILE)

